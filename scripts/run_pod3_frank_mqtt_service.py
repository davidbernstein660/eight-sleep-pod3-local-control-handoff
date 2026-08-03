#!/usr/bin/env python3
"""Unprivileged MQTT/Home Assistant adapter for finite-lease Frank control.

The adapter is a thin translator.  It cannot choose lease duration, touch
UART/I2C, start services, read Pod identity, or suppress the independent
watchdog.  Broker loss clears every renewal intent and positively attempts a
confirmed stop-all; if that attempt fails, non-renewal and the watchdog remain
the safety path.
"""

from __future__ import annotations

import collections
import os
import signal
import sys
import threading
import time
from typing import Callable, Final

from pod3_frank_control_ipc import ControlRequest
from pod3_frank_local_control import Side
from pod3_frank_mqtt_contract import (
    LEVELS_PER_STEP,
    SIDES,
    Command,
    FrankMqttContractError,
    command_topics,
    discovery_messages,
    parse_command,
    state_messages,
    topic_map,
)
from pod3_frank_mqtt_platform import (
    FrankMqttPlatformError,
    MqttDeploymentConfig,
    control_request,
    load_deployment_config,
    require_running_service_identity,
)
import pod3_mqtt5_control as mqtt_codec
from pod3_mqtt5_control_transport import (
    ControlMqttClient,
    MqttControlConnectionLost,
    MqttControlProtocolError,
    MqttControlTimeout,
    MqttControlTransportError,
)


STATUS_INTERVAL_SECONDS: Final = 5.0
RENEWAL_INTERVAL_SECONDS: Final = 30.0
SET_SPACING_SECONDS: Final = 5.0
PRIME_RENEWAL_INTERVAL_SECONDS: Final = 10.0
PRIME_SPACING_SECONDS: Final = 5.0
# Fixed rejections the privileged service can answer without any native
# exchange, plus every native failure class the service reports only after
# a positively confirmed recovery stop.  They drop only the offending
# intent; they are never treated as control unavailability.  The two tokens
# excluded below mean actuator state is unknown and the service is about to
# fail closed, so unavailability is the truthful presentation.
SOFT_REJECTIONS: Final = frozenset(
    {
        "prime-active",
        "native-stop-confirmed",
        "prime-session-limit",
        "rate-limited",
        "recovering",
        "thermal-active",
    }
)
HARD_NATIVE_REJECTIONS: Final = frozenset(
    {"native-recovery-failed", "native-failed"}
)
# Rejections that mean "not now" rather than "not allowed": the owner's
# intent is retained and re-applied on the next cycle.  Every other soft
# rejection is a genuine conflict and drops the offending intent.
RETRYABLE_REJECTIONS: Final = frozenset({"rate-limited", "recovering"})
LOOP_RECEIVE_SECONDS: Final = 0.5
PING_RESPONSE_SECONDS: Final = 3.5
MAX_RECENT_PACKET_IDENTIFIERS: Final = 32
RECONNECT_BACKOFF_SECONDS: Final = (1.0, 2.0, 4.0, 8.0, 16.0, 30.0)


class FrankMqttServiceError(RuntimeError):
    """The MQTT adapter could not preserve its fixed safety boundary."""


class AdapterCoordinator:
    """Own latest-only commands, renewal cadence, and confirmed state."""

    def __init__(
        self,
        node_id: str,
        *,
        expected_gid: int,
        request: Callable[[ControlRequest], dict[str, object]],
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if type(expected_gid) is not int or expected_gid <= 0:
            raise ValueError("expected adapter group is invalid")
        if not callable(request) or not callable(monotonic):
            raise TypeError("coordinator dependencies must be callable")
        self.node_id = node_id
        self.topics = topic_map(node_id)
        self.expected_gid = expected_gid
        self._request = request
        self._monotonic = monotonic
        self._desired = {side: None for side in SIDES}
        self._pending = {side: None for side in SIDES}
        self._renew_at = {side: None for side in SIDES}
        self._last_set_at = None
        self._prime_desired = False
        self._prime_renew_at = None
        self._last_prime_at = None
        self._next_status_at = 0.0
        self._recent_identifiers = collections.deque()
        self._recent_identifier_set = set()

    @property
    def has_renewal_intent(self) -> bool:
        return self._prime_desired or any(
            value is not None for value in self._desired.values()
        )

    @property
    def prime_expected(self) -> bool:
        return self._prime_desired

    def clear_renewal_intent(self) -> None:
        for side in SIDES:
            self._desired[side] = None
            self._pending[side] = None
            self._renew_at[side] = None
        self._prime_desired = False
        self._prime_renew_at = None

    def mark_control_unavailable(self) -> None:
        """Hold the owner's intent across a privileged-control transient.

        Losing the control socket is not the same as losing owner
        oversight: the broker is still connected, so the setpoint remains
        the owner's current instruction and is re-applied as soon as
        control returns.  Actuation stays bounded meanwhile because the
        MCU lease expires without renewal.  Broker loss still clears every
        intent through ``clear_renewal_intent``.
        """

        for side in SIDES:
            self._pending[side] = None
            self._renew_at[side] = None
        self._prime_renew_at = None
        self._next_status_at = self._monotonic() + STATUS_INTERVAL_SECONDS

    def _side(self, side: str) -> Side:
        return Side(side)

    def status(self) -> dict[str, object]:
        response = self._request(ControlRequest("status"))
        self._require_success(response)
        self._reconcile(response)
        self._next_status_at = self._monotonic() + STATUS_INTERVAL_SECONDS
        return response

    def stop_side(self, side: str) -> dict[str, object]:
        self._desired[side] = None
        self._pending[side] = None
        self._renew_at[side] = None
        response = self._request(
            ControlRequest("stop", side=self._side(side))
        )
        self._require_success(response)
        self._reconcile(response)
        return response

    def stop_all(self) -> dict[str, object]:
        self.clear_renewal_intent()
        response = self._request(ControlRequest("stop-all"))
        self._require_success(response)
        self._reconcile(response)
        return response

    def admit_command(
        self,
        command: Command,
    ) -> dict[str, object] | None:
        if not isinstance(command, Command):
            raise TypeError("command must be a Command")
        if command.kind == "prime":
            if command.mode == "on":
                self._prime_desired = True
                self._prime_renew_at = None
                return None
            self._prime_desired = False
            self._prime_renew_at = None
            return self.stop_all()
        if command.kind == "mode":
            if command.mode == "off":
                return self.stop_side(command.side)
            # "auto" is deliberately non-actuating.  A fresh temperature
            # or level command is required before any finite lease begins.
            return None
        native = self._native_target(command)
        if native == 0:
            # Native zero is a stop however the owner expressed it.  An
            # active zero lease is not equivalent to stopped: it renews a
            # real MCU lease, arms the watchdog as active, blocks prime,
            # and reports auto/idle while commanding no direction — and
            # neither command 14 nor any available telemetry proves
            # whether circulation continues.  This runs before the prime
            # guard so a stop is honored exactly as ``mode: off`` is.
            return self.stop_side(command.side)
        if self._prime_desired:
            # Thermal targets are dropped while the owner primes; the
            # privileged service would reject them as prime-active anyway.
            return None
        # One stock-scale step is ten native levels; the climate entity
        # commands native levels directly.
        self._pending[command.side] = native
        return None

    @staticmethod
    def _native_target(command: Command) -> int:
        if command.kind == "level":
            return command.level * LEVELS_PER_STEP
        return command.level

    def process_due(self) -> list[dict[str, object]]:
        now = self._monotonic()
        results = []
        if now >= self._next_status_at:
            results.append(self.status())
            now = self._monotonic()
        if self._prime_desired:
            due = self._prime_renew_at is None or now >= self._prime_renew_at
            spaced = (
                self._last_prime_at is None
                or now - self._last_prime_at >= PRIME_SPACING_SECONDS
            )
            if due and spaced:
                response = self._request(ControlRequest("prime"))
                self._last_prime_at = self._monotonic()
                if self._soft_rejected(response):
                    if self._retryable_rejection(response):
                        # The service is reconciling its own state; hold the
                        # owner's intent and try again on the next cycle.
                        self._prime_renew_at = None
                    else:
                        self._prime_desired = False
                        self._prime_renew_at = None
                else:
                    self._require_success(response)
                    self._prime_renew_at = (
                        self._monotonic() + PRIME_RENEWAL_INTERVAL_SECONDS
                    )
                    self._reconcile(response)
                    results.append(response)
            return results
        candidate = None
        # A due renewal always wins over new chatter.  If that side also has
        # a newer pending target, the newer target satisfies the same slot.
        due_renewals = [
            (due, side)
            for side, due in self._renew_at.items()
            if (
                self._desired[side] is not None
                and due is not None
                and now >= due
            )
        ]
        if due_renewals:
            _due, side = min(due_renewals)
            level = (
                self._desired[side]
                if self._pending[side] is None
                else self._pending[side]
            )
            candidate = (side, level)
        for side in SIDES:
            if candidate is None and self._pending[side] is not None:
                candidate = (side, self._pending[side])
                break
        if candidate is None:
            return results
        if (
            self._last_set_at is not None
            and now - self._last_set_at < SET_SPACING_SECONDS
        ):
            return results
        side, level = candidate
        response = self._request(
            ControlRequest(
                "set",
                side=self._side(side),
                level=level,
            )
        )
        if self._soft_rejected(response):
            self._last_set_at = self._monotonic()
            if not self._retryable_rejection(response):
                self._desired[side] = None
                self._pending[side] = None
                self._renew_at[side] = None
            elif self._desired[side] is None:
                # A first set that was deferred rather than refused keeps
                # its target pending so the next cycle re-applies it.
                self._pending[side] = level
            return results
        self._require_success(response)
        confirmed_at = self._monotonic()
        self._last_set_at = confirmed_at
        self._desired[side] = level
        self._pending[side] = None
        self._renew_at[side] = confirmed_at + RENEWAL_INTERVAL_SECONDS
        self._reconcile(response)
        results.append(response)
        return results

    def next_due_in(self) -> float:
        now = self._monotonic()
        deadlines = [self._next_status_at]
        if self._prime_desired:
            earliest = (
                now
                if self._last_prime_at is None
                else self._last_prime_at + PRIME_SPACING_SECONDS
            )
            deadlines.append(
                earliest
                if self._prime_renew_at is None
                else max(earliest, self._prime_renew_at)
            )
        if any(value is not None for value in self._pending.values()):
            deadlines.append(
                now
                if self._last_set_at is None
                else self._last_set_at + SET_SPACING_SECONDS
            )
        deadlines.extend(
            due
            for side, due in self._renew_at.items()
            if self._desired[side] is not None and due is not None
        )
        return max(0.0, min(deadlines) - now)

    def is_qos1_duplicate(
        self,
        packet_identifier: int,
        duplicate: bool,
    ) -> bool:
        if (
            type(packet_identifier) is not int
            or not 1 <= packet_identifier <= 65535
            or type(duplicate) is not bool
        ):
            raise ValueError("MQTT packet identity is invalid")
        if duplicate and packet_identifier in self._recent_identifier_set:
            return True
        if packet_identifier not in self._recent_identifier_set:
            self._recent_identifiers.append(packet_identifier)
            self._recent_identifier_set.add(packet_identifier)
            while (
                len(self._recent_identifiers)
                > MAX_RECENT_PACKET_IDENTIFIERS
            ):
                removed = self._recent_identifiers.popleft()
                self._recent_identifier_set.remove(removed)
        return False

    @staticmethod
    def _require_success(response: dict[str, object]) -> None:
        if type(response) is not dict or response.get("result") != "ok":
            raise FrankMqttServiceError(
                "privileged control request was not confirmed"
            )

    @staticmethod
    def _retryable_rejection(response: dict[str, object]) -> bool:
        return (
            type(response) is dict
            and response.get("error") in RETRYABLE_REJECTIONS
        )

    @staticmethod
    def _soft_rejected(response: dict[str, object]) -> bool:
        if type(response) is not dict or response.get("result") != "error":
            return False
        error = response.get("error")
        if error in SOFT_REJECTIONS:
            return True
        return (
            type(error) is str
            and error.startswith("native-")
            and error not in HARD_NATIVE_REJECTIONS
        )

    def _reconcile(self, response: dict[str, object]) -> None:
        if (
            self._prime_desired
            and self._prime_renew_at is not None
            and response.get("priming") is False
        ):
            # A confirmed prime later reported not-priming: the privileged
            # service or MCU ended it, so renewal intent is dropped rather
            # than restarted.
            self._prime_desired = False
            self._prime_renew_at = None
        for side in SIDES:
            desired = self._desired[side]
            if desired is None:
                continue
            remaining = response["seconds_remaining_{}".format(side)]
            target = response["target_level_{}".format(side)]
            if remaining <= 0 or target != desired:
                self._desired[side] = None
                self._renew_at[side] = None


def _publish_status(
    client: ControlMqttClient,
    coordinator: AdapterCoordinator,
    status: dict[str, object],
) -> None:
    messages = state_messages(
        coordinator.node_id,
        status,
        prime_expected=coordinator.prime_expected,
    )
    for topic, payload in messages:
        client.publish_state(topic, payload)
    client.publish_state(
        coordinator.topics["availability"],
        b"online",
        retain=True,
    )


def _publish_offline(
    client: ControlMqttClient,
    coordinator: AdapterCoordinator,
) -> None:
    if client.connected:
        client.publish_state(
            coordinator.topics["availability"],
            b"offline",
            retain=True,
        )


def _handle_packet(
    client: ControlMqttClient,
    coordinator: AdapterCoordinator,
    packet: bytes,
) -> bool:
    kind = mqtt_codec.packet_type(packet)
    if kind == mqtt_codec.PACKET_TYPE_PINGRESP:
        mqtt_codec.parse_pingresp(packet)
        return True
    if kind == mqtt_codec.PACKET_TYPE_DISCONNECT:
        mqtt_codec.parse_server_disconnect(packet)
        raise MqttControlConnectionLost("broker sent DISCONNECT")
    if kind != mqtt_codec.PACKET_TYPE_PUBLISH:
        raise MqttControlProtocolError(
            "broker sent an unexpected MQTT packet"
        )
    try:
        publication = mqtt_codec.parse_inbound_publish(packet)
    except mqtt_codec.MqttControlCodecError:
        # An unparseable application payload — an empty publication used to
        # clear a retained command topic is the common case — drops only
        # itself.  MQTT packets are self-delimited, so ignoring one cannot
        # desynchronize the stream, and a command that cannot be read must
        # never stop the owner's bed.
        return False
    duplicate = False
    if publication.qos == 1:
        if publication.packet_identifier is None:
            raise MqttControlProtocolError(
                "QoS-1 command lacks a packet identifier"
            )
        duplicate = coordinator.is_qos1_duplicate(
            publication.packet_identifier,
            publication.duplicate,
        )
        client.acknowledge(publication.packet_identifier)
    if publication.retain or duplicate:
        return False
    try:
        command = parse_command(
            coordinator.node_id,
            publication.topic,
            publication.payload,
        )
    except FrankMqttContractError:
        # One malformed or out-of-contract command drops only that message.
        # It was already acknowledged above, so the broker will not redeliver
        # it, and every other entity keeps working: a rejected payload must
        # never tear down the session and stop the owner's bed.
        return False
    try:
        status = coordinator.admit_command(command)
    except (FrankMqttPlatformError, FrankMqttServiceError):
        # The privileged control boundary failed for this command.  Present
        # unavailability honestly and keep serving; the owner's intent is
        # retained and re-applied when control returns.
        coordinator.mark_control_unavailable()
        _publish_offline(client, coordinator)
        return False
    if status is not None:
        _publish_status(client, coordinator, status)
    return False


def _safe_stop_all(coordinator: AdapterCoordinator) -> None:
    coordinator.clear_renewal_intent()
    try:
        coordinator.stop_all()
    except (FrankMqttPlatformError, FrankMqttServiceError, OSError):
        pass


def _run_connected(
    client: ControlMqttClient,
    coordinator: AdapterCoordinator,
    config: MqttDeploymentConfig,
    stop_event: threading.Event,
) -> None:
    client.connect(
        config.broker_host,
        config.broker_port,
        "eight_local_{}_control".format(config.node_id),
        config.username,
        config.password,
        coordinator.topics["availability"],
    )
    for topic, payload in discovery_messages(config.node_id):
        client.publish_retained(topic, payload)
    client.subscribe(tuple(sorted(command_topics(config.node_id))))
    coordinator.clear_renewal_intent()
    try:
        _publish_status(client, coordinator, coordinator.status())
    except (FrankMqttPlatformError, FrankMqttServiceError):
        coordinator.mark_control_unavailable()
        _publish_offline(client, coordinator)

    ping_interval = max(5.0, client.server_keep_alive_seconds / 2.0)
    next_ping = time.monotonic() + ping_interval
    ping_deadline = None
    while not stop_event.is_set():
        try:
            for status in coordinator.process_due():
                _publish_status(client, coordinator, status)
                next_ping = time.monotonic() + ping_interval
        except (FrankMqttPlatformError, FrankMqttServiceError):
            coordinator.mark_control_unavailable()
            _publish_offline(client, coordinator)
        now = time.monotonic()
        if ping_deadline is not None and now >= ping_deadline:
            raise MqttControlTimeout("MQTT PINGRESP timed out")
        if ping_deadline is None and now >= next_ping:
            client.send_ping()
            ping_deadline = now + PING_RESPONSE_SECONDS
        wait = min(
            LOOP_RECEIVE_SECONDS,
            max(0.01, coordinator.next_due_in()),
        )
        packet = client.receive(wait)
        if packet is None:
            continue
        ping_received = _handle_packet(client, coordinator, packet)
        if ping_received:
            if ping_deadline is None:
                raise MqttControlProtocolError(
                    "unsolicited PINGRESP is forbidden"
                )
            ping_deadline = None
        next_ping = time.monotonic() + ping_interval


def _run_service(
    config: MqttDeploymentConfig,
    expected_gid: int,
    stop_event: threading.Event,
    *,
    client_factory: Callable[[], ControlMqttClient] = ControlMqttClient,
    request_function: Callable[..., dict[str, object]] = control_request,
) -> None:
    coordinator = AdapterCoordinator(
        config.node_id,
        expected_gid=expected_gid,
        request=lambda request: request_function(
            request,
            expected_client_gid=expected_gid,
        ),
    )
    failure_index = 0
    while not stop_event.is_set():
        client = client_factory()
        try:
            _run_connected(client, coordinator, config, stop_event)
            failure_index = 0
        except (
            FrankMqttContractError,
            FrankMqttPlatformError,
            FrankMqttServiceError,
            MqttControlTransportError,
            mqtt_codec.MqttControlCodecError,
        ):
            failure_index += 1
        finally:
            _safe_stop_all(coordinator)
            try:
                _publish_offline(client, coordinator)
            except MqttControlTransportError:
                pass
            client.graceful_disconnect()
        if not stop_event.is_set():
            delay = RECONNECT_BACKOFF_SECONDS[
                min(failure_index - 1, len(RECONNECT_BACKOFF_SECONDS) - 1)
            ]
            stop_event.wait(delay)


def main() -> int:
    if len(sys.argv) != 1:
        print("FRANK_MQTT_ERROR=service-arguments", file=sys.stderr)
        return 64
    try:
        _uid, gid = require_running_service_identity()
        config = load_deployment_config(expected_gid=gid)
    except FrankMqttPlatformError:
        print("FRANK_MQTT_FATAL=platform-boundary", file=sys.stderr)
        return 1
    stop_event = threading.Event()

    def request_stop(_signal_number, _frame) -> None:
        stop_event.set()

    signal.signal(signal.SIGHUP, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    try:
        _run_service(config, gid, stop_event)
    except BaseException:
        print("FRANK_MQTT_FATAL=adapter-boundary", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
