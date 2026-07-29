#!/usr/bin/env python3
"""Bounded telemetry-only runtime coordinator for Pod 3.

The UART reader and MQTT publisher run in separate threads.  The reader owns
the parser and never waits for network activity.  The publisher consumes only
overwrite-only latest-state slots plus one prompt-event slot, so broker delay
cannot create a replay queue or starve the UART.

This source is deliberately nondeployable.  ``RUNTIME_DEPLOYMENT_APPROVED``,
the temperature envelope, and the numeric service identity must all be
reviewed and enabled in later source before fixed initialization can touch a
deployment file, UART, or socket.
"""

import os
import signal
import sys
import threading
import time
from typing import Callable, Dict, Optional, Sequence, Tuple

import pod3_mqtt5_transport as mqtt_transport
import pod3_telemetry_bridge_core as core
import pod3_telemetry_platform as platform


RUNTIME_DEPLOYMENT_APPROVED = False

UART_POLL_SECONDS = 0.05
PUBLISHER_IDLE_SECONDS = 0.10
READER_STOP_WAIT_SECONDS = 2.0
READER_START_SECONDS = 2.0
THREAD_JOIN_SECONDS = 30.0

LINK_STALE_SECONDS = 30.0
TEMPERATURE_STALE_SECONDS = 35.0
LINK_HEARTBEAT_SECONDS = 10.0
BRIDGE_HEARTBEAT_SECONDS = 30.0
APPLICATION_HEARTBEAT_SECONDS = 30.0
STATUS_COALESCE_SECONDS = 1.0
EVENT_PUBLISH_DEADLINE_SECONDS = 2.0
SCHEDULER_EXECUTION_MARGIN_SECONDS = 1.0
LINK_LOWER_PRIORITY_ADMISSION_SECONDS = (
    LINK_HEARTBEAT_SECONDS
    - mqtt_transport.PUBACK_DEADLINE_SECONDS
    - (2.0 * mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS)
    - SCHEDULER_EXECUTION_MARGIN_SECONDS
)
LINK_HEARTBEAT_RELEASE_SECONDS = (
    LINK_HEARTBEAT_SECONDS
    - mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
    - SCHEDULER_EXECUTION_MARGIN_SECONDS
)
STATUS_HEARTBEAT_SECONDS = {
    "status_bridge": BRIDGE_HEARTBEAT_SECONDS,
    "status_link": LINK_HEARTBEAT_SECONDS,
    "status_application": APPLICATION_HEARTBEAT_SECONDS,
}
MAX_LINK_WITH_LOWER_SERVICE_SECONDS = (
    (2.0 * mqtt_transport.PUBACK_DEADLINE_SECONDS)
    + (2.0 * mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS)
    + SCHEDULER_EXECUTION_MARGIN_SECONDS
)
NON_LINK_HEARTBEAT_RELEASE_SECONDS = (
    min(BRIDGE_HEARTBEAT_SECONDS, APPLICATION_HEARTBEAT_SECONDS)
    - (2.0 * MAX_LINK_WITH_LOWER_SERVICE_SECONDS)
)
STATUS_HEARTBEAT_RELEASE_SECONDS = {
    "status_bridge": NON_LINK_HEARTBEAT_RELEASE_SECONDS,
    "status_link": LINK_HEARTBEAT_RELEASE_SECONDS,
    "status_application": NON_LINK_HEARTBEAT_RELEASE_SECONDS,
}

RECONNECT_BACKOFF_SECONDS = (1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 60.0)
BACKOFF_JITTER_FRACTION = 0.10

AVAILABILITY_KEYS = frozenset(
    (
        "availability_bridge",
        "availability_link",
        "availability_temperature",
    )
)
STATE_SLOT_KEYS = frozenset(
    (
        "availability_bridge",
        "availability_link",
        "availability_temperature",
        "status_bridge",
        "status_link",
        "status_application",
        "telemetry_temperatures",
    )
)
EVENT_SLOT_KEY = "event_diagnostic"


class TelemetryRuntimeError(RuntimeError):
    """A fail-closed runtime lifecycle or scheduling error."""


class PublishItem:
    """One immutable publication admitted to a bounded in-memory slot."""

    __slots__ = (
        "admitted_monotonic",
        "dependency",
        "event",
        "generation",
        "key",
        "label",
        "negative",
        "payload",
        "retain",
        "token",
        "topic",
    )

    def __init__(
        self,
        key: str,
        topic: str,
        payload: bytes,
        retain: bool,
        generation: int,
        token: int,
        admitted_monotonic: float,
        *,
        dependency: Optional[Tuple[str, int]] = None,
        event: bool = False,
        label: str = "",
        negative: bool = False,
    ):
        if not isinstance(key, str) or not isinstance(topic, str):
            raise TypeError("publish key and topic must be text")
        if not isinstance(payload, bytes) or not 1 <= len(payload) <= 2048:
            raise ValueError("publish payload is outside the wire bound")
        if type(retain) is not bool or type(event) is not bool:
            raise TypeError("publish flags must be Boolean")
        if type(negative) is not bool:
            raise TypeError("publish polarity must be Boolean")
        if (
            type(generation) is not int
            or generation < 1
            or type(token) is not int
            or token < 1
        ):
            raise ValueError("publish generation or token is invalid")
        if dependency is not None and (
            not isinstance(dependency, tuple)
            or len(dependency) != 2
            or not isinstance(dependency[0], str)
            or type(dependency[1]) is not int
            or dependency[1] < 1
        ):
            raise ValueError("publish dependency is invalid")
        self.key = key
        self.topic = topic
        self.payload = payload
        self.retain = retain
        self.generation = generation
        self.token = token
        self.admitted_monotonic = admitted_monotonic
        self.dependency = dependency
        self.event = event
        self.label = label
        self.negative = negative


class LatestPublishSlots:
    """Seven overwrite slots and one non-overwriting prompt-event slot."""

    __slots__ = ("_allowed", "_items")

    def __init__(self, allowed_keys: Sequence[str]):
        allowed = frozenset(allowed_keys)
        if allowed != STATE_SLOT_KEYS | frozenset((EVENT_SLOT_KEY,)):
            raise ValueError("publish slot key set is not the contract")
        self._allowed = allowed
        self._items: Dict[str, PublishItem] = {}

    def put(self, item: PublishItem) -> bool:
        if not isinstance(item, PublishItem) or item.key not in self._allowed:
            raise ValueError("publish item is outside the slot contract")
        if item.event:
            if item.key != EVENT_SLOT_KEY:
                raise ValueError("event item uses a state slot")
            if item.key in self._items:
                return False
        elif item.key == EVENT_SLOT_KEY:
            raise ValueError("event slot requires an event item")
        self._items[item.key] = item
        return True

    def clear(self, key: str) -> None:
        self._items.pop(key, None)

    def take(self, key: str) -> Optional[PublishItem]:
        return self._items.pop(key, None)

    def get(self, key: str) -> Optional[PublishItem]:
        return self._items.get(key)

    def reset(self) -> int:
        dropped_events = int(EVENT_SLOT_KEY in self._items)
        self._items.clear()
        return dropped_events

    def expire_event(self, now: float, generation: int) -> int:
        item = self._items.get(EVENT_SLOT_KEY)
        if item is None:
            return 0
        if (
            item.generation != generation
            or now - item.admitted_monotonic
            >= EVENT_PUBLISH_DEADLINE_SECONDS
        ):
            del self._items[EVENT_SLOT_KEY]
            return 1
        return 0

    @property
    def keys(self):
        return frozenset(self._items)


def compute_backoff_seconds(failure_index: int, jitter_word: int) -> float:
    """Return a capped backoff with deterministic bounded jitter input."""
    if type(failure_index) is not int or failure_index < 0:
        raise ValueError("failure index is invalid")
    if type(jitter_word) is not int or not 0 <= jitter_word <= 65535:
        raise ValueError("jitter word is invalid")
    base = RECONNECT_BACKOFF_SECONDS[
        min(failure_index, len(RECONNECT_BACKOFF_SECONDS) - 1)
    ]
    normalized = jitter_word / 65535.0
    factor = (
        1.0
        - BACKOFF_JITTER_FRACTION
        + (2.0 * BACKOFF_JITTER_FRACTION * normalized)
    )
    return min(RECONNECT_BACKOFF_SECONDS[-1], base * factor)


def _system_jitter_word() -> int:
    return int.from_bytes(os.urandom(2), "big")


def keepalive_ping_interval(server_keep_alive_seconds) -> Optional[float]:
    if (
        type(server_keep_alive_seconds) is not int
        or not 0 <= server_keep_alive_seconds <= 65535
    ):
        raise ValueError("server keepalive is invalid")
    if server_keep_alive_seconds == 0:
        return None
    return max(
        PUBLISHER_IDLE_SECONDS,
        server_keep_alive_seconds / 2.0,
    )


class RuntimeCoordinator:
    """Thread-safe ephemeral state and bounded publication scheduling."""

    __slots__ = (
        "_acked_tokens",
        "_application_queued",
        "_bridge_running_acked",
        "_condition",
        "_fatal_reason",
        "_generation",
        "_in_flight",
        "_in_flight_started",
        "_last_enqueued",
        "_last_bridge_state",
        "_last_link_state",
        "_last_publish_started",
        "_last_temperature_quality",
        "_link_availability_intent",
        "_lock",
        "_monotonic",
        "_parser",
        "_publisher_ready",
        "_queued_temperature_frame",
        "_slots",
        "_state",
        "_status_deadlines",
        "_temperature_availability_intent",
        "_token",
        "_topics",
    )

    def __init__(
        self,
        node_id: str,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        if not callable(monotonic):
            raise TypeError("monotonic clock must be callable")
        self._monotonic = monotonic
        self._topics = core.topic_map(node_id)
        self._state = core.TelemetryState()
        self._parser = core.FrozenFrameStream()
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._slots = LatestPublishSlots(tuple(self._topics))
        self._generation = 0
        self._token = 0
        self._publisher_ready = False
        self._bridge_running_acked = False
        self._in_flight: Optional[PublishItem] = None
        self._in_flight_started = False
        self._fatal_reason: Optional[str] = None
        self._acked_tokens: Dict[str, int] = {}
        self._last_enqueued: Dict[str, float] = {}
        self._last_publish_started: Dict[str, float] = {}
        self._status_deadlines: Dict[str, float] = {}
        self._last_bridge_state: Optional[str] = None
        self._last_link_state: Optional[str] = None
        self._last_temperature_quality: Optional[str] = None
        self._link_availability_intent: Optional[str] = None
        self._temperature_availability_intent: Optional[str] = None
        self._queued_temperature_frame: Optional[int] = None
        self._application_queued = False

    @property
    def topics(self) -> Dict[str, str]:
        return dict(self._topics)

    @property
    def fatal_reason(self) -> Optional[str]:
        with self._lock:
            return self._fatal_reason

    def wake(self) -> None:
        with self._condition:
            self._condition.notify_all()

    def begin_connection(self, now: Optional[float] = None):
        """Begin one post-CONNACK generation and return its fixed preamble."""
        observed_at = self._now(now)
        with self._condition:
            self._require_not_fatal_locked()
            self._drop_pending_event_locked()
            self._slots.reset()
            self._state.begin_mqtt_connection(monotonic_now=observed_at)
            self._generation = self._state.connection_seq
            self._publisher_ready = False
            self._bridge_running_acked = False
            self._in_flight = None
            self._in_flight_started = False
            self._acked_tokens.clear()
            self._last_enqueued.clear()
            self._last_publish_started.clear()
            self._status_deadlines.clear()
            self._last_bridge_state = "starting"
            self._last_link_state = "synchronizing"
            self._last_temperature_quality = "not_observed"
            self._link_availability_intent = "offline"
            self._temperature_availability_intent = "offline"
            self._queued_temperature_frame = None
            self._application_queued = False

            items = (
                self._new_item_locked(
                    "availability_link",
                    b"offline",
                    True,
                    observed_at,
                    label="startup_link_offline",
                    negative=True,
                ),
                self._new_item_locked(
                    "availability_temperature",
                    b"offline",
                    True,
                    observed_at,
                    label="startup_temperature_offline",
                    negative=True,
                ),
                self._new_item_locked(
                    "status_bridge",
                    self._state.bridge_status(
                        "starting",
                        monotonic_now=observed_at,
                    ),
                    False,
                    observed_at,
                    label="bridge_starting",
                ),
                self._new_item_locked(
                    "availability_bridge",
                    b"online",
                    True,
                    observed_at,
                    label="startup_bridge_online",
                ),
                self._new_item_locked(
                    "status_link",
                    self._state.link_status(
                        "synchronizing",
                        monotonic_now=observed_at,
                    ),
                    False,
                    observed_at,
                    label="link_synchronizing",
                ),
            )
            self._condition.notify_all()
            return items

    def finish_connection_startup(self, now: Optional[float] = None) -> None:
        observed_at = self._now(now)
        with self._condition:
            self._require_not_fatal_locked()
            if self._generation != self._state.connection_seq:
                raise TelemetryRuntimeError("connection generation mismatch")
            self._publisher_ready = True
            self._schedule_current_locked(observed_at, force=False)
            self._condition.notify_all()

    def feed_uart(self, chunk: bytes, now: Optional[float] = None) -> int:
        """Consume UART bytes without performing or awaiting network work."""
        observed_at = self._now(now)
        with self._condition:
            self._require_not_fatal_locked()
            try:
                frames = self._parser.feed(chunk)
            except core.FrameCrcError:
                self._record_uart_fatal_locked("crc")
                self._condition.notify_all()
                raise
            except (core.FrameShapeError, core.SynchronizationError):
                self._record_uart_fatal_locked("shape")
                self._condition.notify_all()
                raise

            accepted_count = 0
            for frame in frames:
                try:
                    observation = core.decode_application_frame(
                        frame,
                        self._state.temperature_policy,
                    )
                    self._state.accept(
                        observation,
                        monotonic_now=observed_at,
                    )
                except core.FrameShapeError:
                    self._record_uart_fatal_locked("shape")
                    self._condition.notify_all()
                    raise
                accepted_count += 1
                if observation.kind == "diagnostic_event":
                    self._admit_event_locked(observation, observed_at)
            if accepted_count:
                self._schedule_current_locked(observed_at, force=False)
                self._condition.notify_all()
        return accepted_count

    def tick(self, now: Optional[float] = None) -> None:
        observed_at = self._now(now)
        with self._condition:
            if self._fatal_reason is not None:
                return
            self._schedule_current_locked(observed_at, force=False)
            self._condition.notify_all()

    def next_publish(self, now: Optional[float] = None):
        observed_at = self._now(now)
        with self._condition:
            if (
                not self._publisher_ready
                or self._generation < 1
                or self._in_flight is not None
            ):
                return None
            if self._slots.expire_event(observed_at, self._generation):
                self._state.record_diagnostic_event_drop()
                self._queue_bridge_locked(
                    self._desired_bridge_state_locked(),
                    observed_at,
                    force=True,
                )
            self._schedule_current_locked(observed_at, force=False)
            self._ensure_link_heartbeat_reservation_locked(observed_at)
            items = [
                item
                for item in (
                    self._slots.get(key)
                    for key in tuple(self._slots.keys)
                )
                if item is not None
                and item.generation == self._generation
            ]
            negative = sorted(
                (item for item in items if item.negative),
                key=lambda item: item.key,
            )
            if negative:
                return self._take_for_publish_locked(negative[0].key)

            bridge = self._slots.get("status_bridge")
            if (
                bridge is not None
                and bridge.generation == self._generation
                and bridge.label == "bridge_running"
                and not self._bridge_running_acked
            ):
                # Preserve bridge-before-healthy-link ordering without letting
                # the first running/PUBACK/link chain consume the protected
                # tail of the preceding synchronizing-link cadence.
                if self._startup_bridge_needs_link_barrier_locked(
                    observed_at
                ):
                    self._queue_startup_link_barrier_locked(observed_at)
                    return self._take_for_publish_locked("status_link")
                return self._take_for_publish_locked("status_bridge")

            status_items = []
            for key in (
                "status_link",
                "status_bridge",
                "status_application",
            ):
                item = self._slots.get(key)
                if item is None or item.generation != self._generation:
                    continue
                if not self._bridge_running_acked and key != "status_bridge":
                    if not (
                        key == "status_link"
                        and item.label == "link_synchronizing"
                    ):
                        continue
                status_items.append(item)
            selected_status = (
                None
                if not status_items
                else min(
                    status_items,
                    key=self._status_deadline_locked,
                )
            )
            link_availability = self._slots.get("availability_link")
            pending_link = self._slots.get("status_link")
            if self._link_lower_priority_blocked_locked(observed_at):
                if (
                    pending_link is not None
                    and pending_link in status_items
                ):
                    return self._take_for_publish_locked("status_link")
                if items:
                    self._queue_link_heartbeat_locked(observed_at)
                    return self._take_for_publish_locked("status_link")
                return None
            if (
                pending_link is not None
                and pending_link in status_items
                and link_availability is not None
                and link_availability.dependency
                == ("status_link", pending_link.token)
            ):
                return self._take_for_publish_locked("status_link")
            if (
                link_availability is not None
                and link_availability.generation == self._generation
                and link_availability.dependency is not None
            ):
                dependency_key, dependency_token = (
                    link_availability.dependency
                )
                if self._acked_tokens.get(dependency_key) == dependency_token:
                    return self._take_for_publish_locked(
                        "availability_link"
                    )

            if selected_status is not None:
                return self._take_for_publish_locked(selected_status.key)

            event = self._slots.get(EVENT_SLOT_KEY)
            if (
                event is not None
                and event.generation == self._generation
                and self._bridge_running_acked
            ):
                return self._take_for_publish_locked(EVENT_SLOT_KEY)

            for key in (
                "telemetry_temperatures",
                "availability_temperature",
            ):
                item = self._slots.get(key)
                if item is None or item.generation != self._generation:
                    continue
                if item.dependency is not None:
                    dependency_key, dependency_token = item.dependency
                    if self._acked_tokens.get(dependency_key) != (
                        dependency_token
                    ):
                        continue
                return self._take_for_publish_locked(key)
            return None

    def auxiliary_network_allowed(
        self,
        now: Optional[float] = None,
    ) -> bool:
        """Allow keepalive only outside the protected link-handoff tail."""
        observed_at = self._now(now)
        with self._condition:
            return (
                self._publisher_ready
                and self._generation >= 1
                and self._in_flight is None
                and not self._link_lower_priority_blocked_locked(
                    observed_at
                )
            )

    def publish_started(
        self,
        item: PublishItem,
        now: Optional[float] = None,
    ) -> None:
        """Record a preamble/shutdown-independent network handoff boundary."""
        observed_at = self._now(now)
        with self._condition:
            if item.generation != self._generation:
                return
            if self._in_flight is None:
                self._in_flight = item
                self._in_flight_started = False
            elif self._in_flight.token != item.token:
                raise TelemetryRuntimeError(
                    "more than one MQTT publication is in flight"
                )
            self._last_publish_started[item.key] = observed_at
            if item.key in STATUS_HEARTBEAT_SECONDS:
                self._status_deadlines[item.key] = (
                    observed_at + STATUS_HEARTBEAT_SECONDS[item.key]
                )
            self._in_flight_started = True

    def publish_succeeded(
        self,
        item: PublishItem,
        now: Optional[float] = None,
    ) -> None:
        observed_at = self._now(now)
        with self._condition:
            if item.generation != self._generation:
                return
            if self._in_flight is not None:
                if self._in_flight.token != item.token:
                    raise TelemetryRuntimeError(
                        "MQTT acknowledgement did not match in-flight item"
                    )
                started = self._in_flight_started
                self._in_flight = None
                self._in_flight_started = False
            else:
                started = False
            if not started:
                self._last_publish_started[item.key] = observed_at
                if item.key in STATUS_HEARTBEAT_SECONDS:
                    self._status_deadlines[item.key] = (
                        observed_at + STATUS_HEARTBEAT_SECONDS[item.key]
                    )
            self._acked_tokens[item.key] = item.token
            if item.key == "status_bridge" and item.label == "bridge_running":
                self._bridge_running_acked = True
            self._condition.notify_all()

    def record_network_fault(
        self,
        fault_kind: str,
        in_flight: Optional[PublishItem] = None,
    ) -> None:
        with self._condition:
            self._state.record_broker_fault(fault_kind)
            if in_flight is not None and in_flight.event:
                self._state.record_diagnostic_event_drop()
            self._drop_pending_event_locked()
            self._slots.reset()
            self._publisher_ready = False
            self._bridge_running_acked = False
            self._in_flight = None
            self._in_flight_started = False
            self._acked_tokens.clear()
            self._last_enqueued.clear()
            self._last_publish_started.clear()
            self._status_deadlines.clear()
            self._last_bridge_state = None
            self._link_availability_intent = None
            self._temperature_availability_intent = None
            self._condition.notify_all()

    def build_shutdown_sequence(
        self,
        *,
        fatal: bool,
        now: Optional[float] = None,
    ):
        observed_at = self._now(now)
        with self._condition:
            if self._state.connection_seq < 1:
                return ()
            self._drop_pending_event_locked()
            self._slots.reset()
            self._publisher_ready = False
            items = [
                self._new_item_locked(
                    "availability_temperature",
                    b"offline",
                    True,
                    observed_at,
                    label="shutdown_temperature_offline",
                    negative=True,
                ),
                self._new_item_locked(
                    "availability_link",
                    b"offline",
                    True,
                    observed_at,
                    label="shutdown_link_offline",
                    negative=True,
                ),
            ]
            if fatal:
                items.extend(
                    (
                        self._new_item_locked(
                            "status_bridge",
                            self._state.bridge_status(
                                "fault",
                                monotonic_now=observed_at,
                            ),
                            False,
                            observed_at,
                            label="bridge_fault",
                        ),
                        self._new_item_locked(
                            "status_link",
                            self._state.link_status(
                                "fault",
                                monotonic_now=observed_at,
                            ),
                            False,
                            observed_at,
                            label="link_fault",
                        ),
                    )
                )
            else:
                items.append(
                    self._new_item_locked(
                        "status_bridge",
                        self._state.bridge_status(
                            "stopping",
                            monotonic_now=observed_at,
                        ),
                        False,
                        observed_at,
                        label="bridge_stopping",
                    )
                )
            items.append(
                self._new_item_locked(
                    "availability_bridge",
                    b"offline",
                    True,
                    observed_at,
                    label="shutdown_bridge_offline",
                    negative=True,
                )
            )
            return tuple(items)

    def mark_internal_fatal(self, reason: str) -> None:
        if not isinstance(reason, str) or not reason:
            raise ValueError("fatal reason is invalid")
        with self._condition:
            if self._fatal_reason is None:
                self._fatal_reason = reason
            self._condition.notify_all()

    def wait_for_work(self, timeout: float) -> None:
        if timeout < 0:
            raise ValueError("wait timeout is invalid")
        with self._condition:
            self._condition.wait(timeout)

    def publisher_wait_timeout(
        self,
        maximum: float,
        now: Optional[float] = None,
    ) -> float:
        """Bound an idle wait by the next status or event deadline."""
        if type(maximum) not in (int, float) or maximum <= 0:
            raise ValueError("maximum wait is invalid")
        observed_at = self._now(now)
        with self._condition:
            if (
                not self._publisher_ready
                or self._generation < 1
                or self._in_flight is not None
            ):
                return float(maximum)
            deadlines = []
            for key, release in STATUS_HEARTBEAT_RELEASE_SECONDS.items():
                started = self._last_publish_started.get(key)
                if started is not None:
                    deadlines.append(started + release)
            event = self._slots.get(EVENT_SLOT_KEY)
            if (
                event is not None
                and event.generation == self._generation
            ):
                deadlines.append(
                    event.admitted_monotonic
                    + EVENT_PUBLISH_DEADLINE_SECONDS
                )
            if not deadlines:
                return float(maximum)
            return max(
                0.0,
                min(float(maximum), min(deadlines) - observed_at),
            )

    def snapshot(self) -> Dict:
        with self._lock:
            return {
                "session_id": self._state.session_id,
                "frame_seq": self._state.frame_seq,
                "connection_seq": self._state.connection_seq,
                "cutoff_frame_seq": self._state.cutoff_frame_seq,
                "broker_fault_total": self._state.broker_fault_total,
                "last_broker_fault": self._state.last_broker_fault,
                "diagnostic_event_drop_total": (
                    self._state.diagnostic_event_drop_total
                ),
                "dropped_diagnostic_total": (
                    self._state.dropped_diagnostic_total
                ),
                "publisher_ready": self._publisher_ready,
                "bridge_running_acked": self._bridge_running_acked,
                "in_flight_key": (
                    None
                    if self._in_flight is None
                    else self._in_flight.key
                ),
                "fatal_reason": self._fatal_reason,
                "slot_keys": tuple(sorted(self._slots.keys)),
            }

    def _now(self, supplied: Optional[float]) -> float:
        value = self._monotonic() if supplied is None else supplied
        if not isinstance(value, (int, float)):
            raise TypeError("monotonic time is invalid")
        return float(value)

    def _require_not_fatal_locked(self) -> None:
        if self._fatal_reason is not None:
            raise TelemetryRuntimeError("runtime is already terminal")

    def _next_token_locked(self) -> int:
        if self._token >= core.UINT64_MAX:
            self._fatal_reason = "publish_token_exhausted"
            raise TelemetryRuntimeError("publish token exhausted")
        self._token += 1
        return self._token

    def _new_item_locked(
        self,
        key: str,
        payload: bytes,
        retain: bool,
        now: float,
        *,
        dependency: Optional[Tuple[str, int]] = None,
        event: bool = False,
        label: str = "",
        negative: bool = False,
    ) -> PublishItem:
        if key not in self._topics:
            raise TelemetryRuntimeError("publish topic key is not exact")
        return PublishItem(
            key,
            self._topics[key],
            payload,
            retain,
            self._generation,
            self._next_token_locked(),
            now,
            dependency=dependency,
            event=event,
            label=label,
            negative=negative,
        )

    def _put_locked(self, item: PublishItem) -> bool:
        accepted = self._slots.put(item)
        if accepted:
            self._last_enqueued[item.key] = item.admitted_monotonic
            if (
                item.key in STATUS_HEARTBEAT_SECONDS
                and item.key not in self._status_deadlines
            ):
                started = self._last_publish_started.get(item.key)
                basis = (
                    item.admitted_monotonic
                    if started is None
                    else started
                )
                self._status_deadlines[item.key] = (
                    basis + STATUS_HEARTBEAT_SECONDS[item.key]
                )
        return accepted

    def _take_for_publish_locked(
        self,
        key: str,
    ) -> Optional[PublishItem]:
        if self._in_flight is not None:
            raise TelemetryRuntimeError(
                "more than one MQTT publication is in flight"
            )
        item = self._slots.take(key)
        if item is None:
            return None
        self._in_flight = item
        self._in_flight_started = False
        return item

    def _record_uart_fatal_locked(self, fault_kind: str) -> None:
        if self._fatal_reason is not None:
            return
        self._state.record_uart_fault(fault_kind)
        self._fatal_reason = "uart_{}".format(fault_kind)
        self._state.last_temperature = None
        self._temperature_availability_intent = "offline"
        self._link_availability_intent = "offline"

    def _drop_pending_event_locked(self) -> None:
        item = self._slots.get(EVENT_SLOT_KEY)
        if item is not None:
            self._slots.clear(EVENT_SLOT_KEY)
            self._state.record_diagnostic_event_drop()

    def _admit_event_locked(self, observation, now: float) -> None:
        if (
            not self._publisher_ready
            or observation.frame_seq <= self._state.cutoff_frame_seq
        ):
            self._state.record_diagnostic_event_drop()
            return
        payload = self._state.diagnostic_event(observation)
        if payload is None:
            self._state.record_diagnostic_event_drop()
            return
        item = self._new_item_locked(
            EVENT_SLOT_KEY,
            payload,
            False,
            now,
            event=True,
            label="diagnostic_event",
        )
        if not self._put_locked(item):
            self._state.record_diagnostic_event_drop()
            self._queue_bridge_locked(
                self._desired_bridge_state_locked(),
                now,
                force=True,
            )

    def _schedule_current_locked(self, now: float, force: bool) -> None:
        if not self._publisher_ready or self._state.connection_seq < 1:
            return
        frame_age = self._age_seconds_locked(
            self._state.last_frame_monotonic,
            now,
        )
        post_cutoff = self._state.frame_seq > self._state.cutoff_frame_seq
        bridge_state = "running" if post_cutoff else "starting"
        self._queue_bridge_locked(bridge_state, now, force=force)

        if not post_cutoff:
            link_state = "synchronizing"
        elif frame_age is None or frame_age >= LINK_STALE_SECONDS:
            link_state = "stale"
        else:
            link_state = "healthy"

        temperature_quality = self._current_temperature_quality_locked(now)
        if link_state != "healthy" and temperature_quality == "valid":
            temperature_quality = "unavailable"
        link_changed = link_state != self._last_link_state
        temperature_changed = (
            temperature_quality != self._last_temperature_quality
        )
        link_due = self._heartbeat_due_locked(
            "status_link",
            LINK_HEARTBEAT_SECONDS,
            now,
        )
        if force or link_changed or temperature_changed or link_due:
            self._queue_link_locked(
                link_state,
                temperature_quality,
                now,
                force=(force or link_changed or temperature_changed),
            )

        if (
            link_state == "healthy"
            and temperature_quality == "valid"
            and self._state.last_temperature_frame_seq is not None
            and self._state.last_temperature_frame_seq
            != self._queued_temperature_frame
        ):
            self._queue_temperature_locked(now)
        elif temperature_quality != "valid":
            self._slots.clear("telemetry_temperatures")
            self._queued_temperature_frame = None
            self._queue_temperature_availability_locked(
                "offline",
                now,
            )

        application_due = self._heartbeat_due_locked(
            "status_application",
            APPLICATION_HEARTBEAT_SECONDS,
            now,
        )
        if force or not self._application_queued or application_due:
            self._queue_application_locked(now, force=force)

        self._last_link_state = link_state
        self._last_temperature_quality = temperature_quality

    def _queue_bridge_locked(
        self,
        bridge_state: str,
        now: float,
        force: bool,
    ) -> None:
        if bridge_state not in ("starting", "running"):
            raise ValueError("scheduled bridge state is invalid")
        changed = bridge_state != self._last_bridge_state
        due = self._heartbeat_due_locked(
            "status_bridge",
            BRIDGE_HEARTBEAT_SECONDS,
            now,
        )
        if not force and not changed and not due:
            return
        if not self._coalesce_allows_locked("status_bridge", now, force):
            return
        payload = self._state.bridge_status(
            bridge_state,
            monotonic_now=now,
        )
        self._put_locked(
            self._new_item_locked(
                "status_bridge",
                payload,
                False,
                now,
                label="bridge_{}".format(bridge_state),
            )
        )
        self._last_bridge_state = bridge_state

    def _queue_link_locked(
        self,
        link_state: str,
        temperature_quality: str,
        now: float,
        force: bool,
    ) -> None:
        if not self._coalesce_allows_locked("status_link", now, force):
            return
        payload = self._state.link_status(link_state, monotonic_now=now)
        item = self._new_item_locked(
            "status_link",
            payload,
            False,
            now,
            label="link_{}".format(link_state),
        )
        self._put_locked(item)
        if link_state == "healthy":
            pending_availability = self._slots.get("availability_link")
            if (
                self._link_availability_intent != "online"
                or (
                    pending_availability is not None
                    and pending_availability.payload == b"online"
                )
            ):
                self._put_locked(
                    self._new_item_locked(
                        "availability_link",
                        b"online",
                        True,
                        now,
                        dependency=("status_link", item.token),
                        label="link_online",
                    )
                )
                self._link_availability_intent = "online"
        else:
            self._queue_link_availability_locked("offline", now)
        if temperature_quality != "valid":
            self._queue_temperature_availability_locked("offline", now)

    def _queue_application_locked(self, now: float, force: bool) -> None:
        if not self._coalesce_allows_locked(
            "status_application",
            now,
            force,
        ):
            return
        payload = self._state.application_status()
        if payload is None:
            return
        self._put_locked(
            self._new_item_locked(
                "status_application",
                payload,
                False,
                now,
                label="application_observed",
            )
        )
        self._application_queued = True

    def _queue_temperature_locked(self, now: float) -> None:
        payload = self._state.temperature_payload(monotonic_now=now)
        if payload is None:
            self._queue_temperature_availability_locked("offline", now)
            return
        item = self._new_item_locked(
            "telemetry_temperatures",
            payload,
            False,
            now,
            label="temperature_valid",
        )
        self._put_locked(item)
        self._put_locked(
            self._new_item_locked(
                "availability_temperature",
                b"online",
                True,
                now,
                dependency=("telemetry_temperatures", item.token),
                label="temperature_online",
            )
        )
        self._queued_temperature_frame = (
            self._state.last_temperature_frame_seq
        )
        self._temperature_availability_intent = "online"

    def _queue_link_availability_locked(
        self,
        value: str,
        now: float,
    ) -> None:
        if value != "offline":
            raise ValueError("only negative link availability is direct")
        if self._link_availability_intent == value:
            return
        self._put_locked(
            self._new_item_locked(
                "availability_link",
                b"offline",
                True,
                now,
                label="link_offline",
                negative=True,
            )
        )
        self._link_availability_intent = value

    def _queue_temperature_availability_locked(
        self,
        value: str,
        now: float,
    ) -> None:
        if value != "offline":
            raise ValueError(
                "only negative temperature availability is direct"
            )
        if self._temperature_availability_intent == value:
            return
        self._slots.clear("telemetry_temperatures")
        self._put_locked(
            self._new_item_locked(
                "availability_temperature",
                b"offline",
                True,
                now,
                label="temperature_offline",
                negative=True,
            )
        )
        self._temperature_availability_intent = value

    def _current_temperature_quality_locked(self, now: float) -> str:
        if (
            self._state.last_temperature_frame_seq is None
            or self._state.last_temperature_frame_seq
            <= self._state.cutoff_frame_seq
        ):
            return "not_observed"
        quality = self._state.temperature_quality
        age = self._age_seconds_locked(
            self._state.last_temperature_monotonic,
            now,
        )
        if quality == "valid" and (
            age is None or age >= TEMPERATURE_STALE_SECONDS
        ):
            return "unavailable"
        return quality

    def _desired_bridge_state_locked(self) -> str:
        if self._state.frame_seq > self._state.cutoff_frame_seq:
            return "running"
        return "starting"

    def _heartbeat_due_locked(
        self,
        key: str,
        interval: float,
        now: float,
    ) -> bool:
        if self._in_flight is not None and self._in_flight.key == key:
            return False
        started = self._last_publish_started.get(key)
        release = STATUS_HEARTBEAT_RELEASE_SECONDS.get(key, interval)
        return started is None or now - started >= max(
            STATUS_COALESCE_SECONDS,
            release,
        )

    def _ensure_link_heartbeat_reservation_locked(self, now: float) -> None:
        """Release link heartbeat with one bounded handoff still available."""
        if (
            self._in_flight is not None
            and self._in_flight.key == "status_link"
        ):
            return
        started = self._last_publish_started.get("status_link")
        if started is None:
            return
        if now - started < LINK_HEARTBEAT_RELEASE_SECONDS:
            return
        current = self._slots.get("status_link")
        if current is not None and current.generation == self._generation:
            return
        self._queue_link_heartbeat_locked(now)

    def _queue_link_heartbeat_locked(self, now: float) -> None:
        link_state = self._last_link_state or "synchronizing"
        temperature_quality = (
            self._last_temperature_quality or "not_observed"
        )
        self._queue_link_locked(
            link_state,
            temperature_quality,
            now,
            force=True,
        )

    def _queue_startup_link_barrier_locked(self, now: float) -> None:
        """Refresh unavailable link evidence before a long startup chain."""
        # The fixed preamble has already acknowledged both retained
        # dependent gates offline.  No positive dependent publication can
        # precede the first bridge-running ACK, so discard unsent positive
        # slots instead of spending cadence on redundant offline packets.
        self._slots.clear("availability_link")
        self._slots.clear("availability_temperature")
        self._slots.clear("telemetry_temperatures")
        self._link_availability_intent = "offline"
        self._temperature_availability_intent = "offline"
        self._queued_temperature_frame = None
        self._queue_link_locked(
            "synchronizing",
            "unavailable",
            now,
            force=True,
        )
        self._last_link_state = "synchronizing"
        self._last_temperature_quality = "unavailable"

    def _link_lower_priority_blocked_locked(self, now: float) -> bool:
        """Withhold work that could consume the next link-handoff budget."""
        started = self._last_publish_started.get("status_link")
        return (
            started is not None
            and now - started >= LINK_LOWER_PRIORITY_ADMISSION_SECONDS
        )

    def _startup_bridge_needs_link_barrier_locked(
        self,
        now: float,
    ) -> bool:
        """Protect startup while permitting the exact schedulable boundary.

        Equality plus the complete execution allowance reaches, but does not
        exceed, the cadence.  Blocking equality could make an acknowledged
        barrier reinsert itself on every publisher iteration.
        """
        started = self._last_publish_started.get("status_link")
        return (
            started is not None
            and now - started > LINK_LOWER_PRIORITY_ADMISSION_SECONDS
        )

    def _status_deadline_locked(self, item: PublishItem) -> float:
        deadline = self._status_deadlines.get(item.key)
        if deadline is None:
            raise TelemetryRuntimeError(
                "status publication has no service deadline"
            )
        return deadline

    def _coalesce_allows_locked(
        self,
        key: str,
        now: float,
        force: bool,
    ) -> bool:
        if force:
            return True
        enqueued = self._last_enqueued.get(key)
        return (
            enqueued is None
            or now - enqueued >= STATUS_COALESCE_SECONDS
        )

    @staticmethod
    def _age_seconds_locked(
        observed_at: Optional[float],
        now: float,
    ) -> Optional[float]:
        if observed_at is None:
            return None
        return max(0.0, now - observed_at)


def classify_network_fault(exc: BaseException) -> str:
    if isinstance(exc, mqtt_transport.MqttConnectTimeout):
        return "connect_timeout"
    if isinstance(exc, mqtt_transport.MqttPubackTimeout):
        return "puback_timeout"
    if isinstance(exc, mqtt_transport.MqttProtocolError):
        return "protocol_error"
    return "transport_lost"


class TelemetryRuntimeService:
    """Own the reader/publisher threads and exact shutdown ordering."""

    __slots__ = (
        "_backoff_waiter",
        "_cleanup_failed",
        "_client_factory",
        "_config",
        "_coordinator",
        "_jitter_word",
        "_monotonic",
        "_publisher_done",
        "_reader_done",
        "_reader_started",
        "_running",
        "_stop",
        "_uart",
    )

    def __init__(
        self,
        config: platform.DeploymentConfig,
        uart: platform.FrozenUart,
        coordinator: RuntimeCoordinator,
        *,
        client_factory: Callable = mqtt_transport.PublishOnlyMqttClient,
        monotonic: Callable[[], float] = time.monotonic,
        jitter_word: Callable[[], int] = _system_jitter_word,
        backoff_waiter: Optional[Callable[[float], bool]] = None,
    ):
        if not isinstance(config, platform.DeploymentConfig):
            raise TypeError("deployment config object is invalid")
        if not isinstance(uart, platform.FrozenUart):
            raise TypeError("Frozen UART object is invalid")
        if not isinstance(coordinator, RuntimeCoordinator):
            raise TypeError("runtime coordinator object is invalid")
        for callback in (client_factory, monotonic, jitter_word):
            if not callable(callback):
                raise TypeError("runtime callback is not callable")
        self._config = config
        self._uart = uart
        self._coordinator = coordinator
        self._client_factory = client_factory
        self._monotonic = monotonic
        self._jitter_word = jitter_word
        self._stop = threading.Event()
        self._reader_started = threading.Event()
        self._reader_done = threading.Event()
        self._publisher_done = threading.Event()
        self._running = False
        self._cleanup_failed = False
        self._backoff_waiter = (
            self._stop.wait if backoff_waiter is None else backoff_waiter
        )

    def request_stop(self) -> None:
        self._stop.set()
        self._coordinator.wake()

    def run(self) -> int:
        if self._running:
            raise TelemetryRuntimeError("runtime service already ran")
        self._running = True
        try:
            require_runtime_execution_identity()
        except Exception:
            try:
                self._uart.restore_and_close()
            except Exception:
                pass
            return 1
        reader = threading.Thread(
            target=self._reader_loop,
            name="pod3-telemetry-uart-reader",
            daemon=True,
        )
        publisher = threading.Thread(
            target=self._publisher_loop,
            name="pod3-telemetry-mqtt-publisher",
            daemon=True,
        )
        try:
            reader.start()
            if not self._reader_started.wait(READER_START_SECONDS):
                self._coordinator.mark_internal_fatal(
                    "uart_reader_did_not_start"
                )
                self.request_stop()
                reader.join(READER_STOP_WAIT_SECONDS)
                if self._uart.descriptor is not None:
                    self._uart.restore_and_close()
                return 1
            publisher.start()
        except Exception:
            self.request_stop()
            reader.join(READER_STOP_WAIT_SECONDS)
            if self._uart.descriptor is not None:
                self._uart.restore_and_close()
            return 1
        while not self._stop.wait(PUBLISHER_IDLE_SECONDS):
            if not reader.is_alive() or not publisher.is_alive():
                self._coordinator.mark_internal_fatal(
                    "runtime_thread_exited"
                )
                self.request_stop()
                break
        reader.join(THREAD_JOIN_SECONDS)
        publisher.join(THREAD_JOIN_SECONDS)
        if reader.is_alive() or publisher.is_alive():
            self._cleanup_failed = True
        if self._uart.descriptor is not None:
            try:
                self._uart.restore_and_close()
            except Exception:
                self._cleanup_failed = True
        return int(
            self._cleanup_failed
            or self._coordinator.fatal_reason is not None
        )

    def _reader_loop(self) -> None:
        try:
            while not self._stop.is_set():
                chunk = self._uart.read(core.MAX_FEED_CHUNK_BYTES)
                now = self._monotonic()
                if chunk:
                    self._coordinator.feed_uart(chunk, now=now)
                self._coordinator.tick(now=now)
                if self._coordinator.fatal_reason is not None:
                    self.request_stop()
                    break
                self._reader_started.set()
                self._stop.wait(UART_POLL_SECONDS)
        except (core.TelemetryCoreError, platform.PlatformError):
            if self._coordinator.fatal_reason is None:
                self._coordinator.mark_internal_fatal("uart_io")
            self.request_stop()
        except Exception:
            self._coordinator.mark_internal_fatal("reader_internal")
            self.request_stop()
        finally:
            self._reader_done.set()

    def _publisher_loop(self) -> None:
        client = None
        failure_index = 0
        in_flight = None
        last_network_activity = None
        try:
            while not self._stop.is_set():
                client = self._client_factory()
                try:
                    client.connect(
                        self._config.broker_host,
                        self._config.broker_port,
                        "eight_sleep_{}_telemetry".format(
                            self._config.node_id
                        ),
                        self._config.username,
                        self._config.password,
                        self._coordinator.topics[
                            "availability_bridge"
                        ],
                    )
                    last_network_activity = self._monotonic()
                    preamble = self._coordinator.begin_connection(
                        now=self._monotonic()
                    )
                    for in_flight in preamble:
                        if self._stop.is_set():
                            break
                        client.publish(
                            in_flight.topic,
                            in_flight.payload,
                            in_flight.retain,
                            on_sent=lambda handoff_completed, item=in_flight: (
                                self._coordinator.publish_started(
                                    item,
                                    now=handoff_completed,
                                )
                            ),
                        )
                        self._coordinator.publish_succeeded(
                            in_flight,
                            now=self._monotonic(),
                        )
                        last_network_activity = self._monotonic()
                    in_flight = None
                    if self._stop.is_set():
                        break
                    self._coordinator.finish_connection_startup(
                        now=self._monotonic()
                    )
                    failure_index = 0

                    while (
                        not self._stop.is_set()
                        and self._coordinator.fatal_reason is None
                    ):
                        in_flight = self._coordinator.next_publish(
                            now=self._monotonic()
                        )
                        if in_flight is None:
                            now = self._monotonic()
                            ping_interval = keepalive_ping_interval(
                                client.server_keep_alive_seconds
                            )
                            if (
                                ping_interval is not None
                                and last_network_activity is not None
                                and now - last_network_activity
                                >= ping_interval
                                and self._coordinator.auxiliary_network_allowed(
                                    now
                                )
                            ):
                                client.ping()
                                last_network_activity = self._monotonic()
                                continue
                            self._coordinator.wait_for_work(
                                self._coordinator.publisher_wait_timeout(
                                    PUBLISHER_IDLE_SECONDS,
                                    now=now,
                                )
                            )
                            continue
                        client.publish(
                            in_flight.topic,
                            in_flight.payload,
                            in_flight.retain,
                            on_sent=lambda handoff_completed, item=in_flight: (
                                self._coordinator.publish_started(
                                    item,
                                    now=handoff_completed,
                                )
                            ),
                        )
                        self._coordinator.publish_succeeded(
                            in_flight,
                            now=self._monotonic(),
                        )
                        last_network_activity = self._monotonic()
                        in_flight = None
                except mqtt_transport.MqttTransportError as exc:
                    client.abort()
                    self._coordinator.record_network_fault(
                        classify_network_fault(exc),
                        in_flight=in_flight,
                    )
                    in_flight = None
                    client = None
                    last_network_activity = None
                    if self._stop.is_set():
                        break
                    delay = compute_backoff_seconds(
                        failure_index,
                        self._jitter_word(),
                    )
                    failure_index += 1
                    if self._backoff_waiter(delay):
                        break
                except Exception:
                    if client is not None:
                        client.abort()
                    self._coordinator.mark_internal_fatal(
                        "publisher_internal"
                    )
                    self.request_stop()
                    break
            if client is not None and client.connected:
                self._shutdown_connected(client)
        finally:
            self._reader_done.wait(READER_STOP_WAIT_SECONDS)
            try:
                self._uart.restore_and_close()
            except Exception:
                self._cleanup_failed = True
            if client is not None and client.connected:
                client.graceful_disconnect()
            self._publisher_done.set()

    def _shutdown_connected(self, client) -> None:
        try:
            sequence = self._coordinator.build_shutdown_sequence(
                fatal=self._coordinator.fatal_reason is not None,
                now=self._monotonic(),
            )
            if not sequence:
                raise TelemetryRuntimeError(
                    "connected shutdown has no negative sequence"
                )
            for item in sequence:
                client.publish(item.topic, item.payload, item.retain)
        except Exception:
            client.abort()
            self._cleanup_failed = True


def require_runtime_deployment_approved() -> None:
    if RUNTIME_DEPLOYMENT_APPROVED is not True:
        raise TelemetryRuntimeError(
            "runtime deployment is not source-approved"
        )
    if core.TEMPERATURE_ENVELOPE_APPROVED is not True:
        raise TelemetryRuntimeError(
            "temperature envelope is not source-approved"
        )


def require_runtime_execution_identity() -> Tuple[int, int]:
    """Re-prove the reviewed non-root identity before thread/network startup."""
    require_runtime_deployment_approved()
    uid, gid = platform.require_service_identity_selected()
    if (
        os.getuid() != uid
        or os.geteuid() != uid
        or os.getgid() != gid
        or os.getegid() != gid
        or os.getgroups()
        or uid == 0
        or gid == 0
    ):
        raise TelemetryRuntimeError(
            "runtime service identity proof failed"
        )
    return uid, gid


def initialize_fixed_service() -> TelemetryRuntimeService:
    """Perform fixed privileged initialization before any network object."""
    require_runtime_deployment_approved()
    uid, gid = platform.require_service_identity_selected()
    config = platform.load_fixed_deployment_config()
    uart = platform.open_fixed_read_only_uart()
    try:
        platform.drop_privileges_permanently(uid, gid)
        coordinator = RuntimeCoordinator(config.node_id)
        return TelemetryRuntimeService(config, uart, coordinator)
    except BaseException:
        uart.restore_and_close()
        raise


def main() -> int:
    if len(sys.argv) != 1:
        return 64
    try:
        service = initialize_fixed_service()
    except Exception:
        return 1

    def request_stop(_signum, _frame):
        service.request_stop()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    return service.run()


if __name__ == "__main__":
    raise SystemExit(main())
