#!/usr/bin/env python3
"""Bounded plain-TCP MQTT 5 transport for the Frank control adapter."""

from __future__ import annotations

import socket
import time
from typing import Callable, Final

import pod3_mqtt5_control as mqtt
import pod3_mqtt5_transport as base_transport


CONNECT_DEADLINE_SECONDS: Final = 10.0
HANDOFF_DEADLINE_SECONDS: Final = 0.5
ACK_DEADLINE_SECONDS: Final = 3.5
KEEP_ALIVE_SECONDS: Final = 30
PLAIN_MQTT_PORT: Final = 1883


class MqttControlTransportError(RuntimeError):
    """A bounded MQTT control transport failed without secret detail."""


class MqttControlTimeout(MqttControlTransportError):
    """A bounded MQTT operation exceeded its deadline."""


class MqttControlProtocolError(MqttControlTransportError):
    """The broker sent an unsupported or malformed packet."""


class MqttControlConnectionLost(MqttControlTransportError):
    """The broker transport closed or failed."""


def _remaining(deadline: float, monotonic: Callable[[], float]) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise socket.timeout()
    return remaining


class ControlMqttClient:
    """One clean MQTT session with exact subscriptions and bounded I/O."""

    __slots__ = (
        "_connection",
        "_maximum_packet_bytes",
        "_monotonic",
        "_next_packet_identifier",
        "_server_keep_alive_seconds",
        "_socket_factory",
    )

    def __init__(
        self,
        socket_factory: Callable = socket.socket,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._socket_factory = socket_factory
        self._monotonic = monotonic
        self._connection = None
        self._maximum_packet_bytes = None
        self._next_packet_identifier = 1
        self._server_keep_alive_seconds = None

    @property
    def connected(self) -> bool:
        return self._connection is not None

    @property
    def server_keep_alive_seconds(self) -> int:
        if self._server_keep_alive_seconds is None:
            raise MqttControlTransportError("MQTT client is not connected")
        return self._server_keep_alive_seconds

    def connect(
        self,
        broker_ipv4: str,
        broker_port: int,
        client_id: str,
        username: str,
        password: bytes,
        will_topic: str,
    ) -> None:
        if self._connection is not None:
            raise MqttControlTransportError("MQTT client is already connected")
        try:
            address = base_transport.validate_numeric_ipv4(broker_ipv4)
        except ValueError as error:
            raise MqttControlTransportError(
                "broker address is outside the fixed boundary"
            ) from error
        if type(broker_port) is not int or broker_port != PLAIN_MQTT_PORT:
            raise MqttControlTransportError(
                "broker port is outside the fixed boundary"
            )
        packet = mqtt.build_connect(
            client_id,
            username,
            password,
            will_topic,
            KEEP_ALIVE_SECONDS,
        )
        deadline = self._monotonic() + CONNECT_DEADLINE_SECONDS
        connection = None
        try:
            connection = self._socket_factory(socket.AF_INET, socket.SOCK_STREAM)
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.connect((address, broker_port))
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.sendall(packet)
            response = base_transport.receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
            settings = mqtt.parse_connack(response)
        except socket.timeout as error:
            _close_quietly(connection)
            raise MqttControlTimeout(
                "MQTT connect-through-CONNACK timed out"
            ) from error
        except base_transport.MqttProtocolError as error:
            _close_quietly(connection)
            raise MqttControlProtocolError(
                "MQTT CONNACK framing was rejected"
            ) from error
        except (OSError, base_transport.MqttConnectionLost) as error:
            _close_quietly(connection)
            raise MqttControlConnectionLost(
                "MQTT connect-through-CONNACK transport failed"
            ) from error
        except (
            mqtt.MqttControlCodecError,
            base_transport.mqtt.MqttCodecError,
        ) as error:
            _close_quietly(connection)
            raise MqttControlProtocolError(
                "MQTT CONNACK was rejected"
            ) from error
        self._connection = connection
        self._maximum_packet_bytes = settings.maximum_packet_size
        self._server_keep_alive_seconds = (
            KEEP_ALIVE_SECONDS
            if settings.server_keep_alive_seconds is None
            else settings.server_keep_alive_seconds
        )
        self._next_packet_identifier = 1

    def publish_retained(self, topic: str, payload: bytes) -> None:
        identifier = self._take_packet_identifier()
        packet = mqtt.build_qos1_publish(topic, payload, identifier, True)
        self._send(packet)
        deadline = self._monotonic() + ACK_DEADLINE_SECONDS
        try:
            response = self._receive_until(deadline)
            mqtt.parse_puback(response, identifier)
        except socket.timeout as error:
            self.abort()
            raise MqttControlTimeout("MQTT PUBACK timed out") from error
        except mqtt.MqttControlCodecError as error:
            self.abort()
            raise MqttControlProtocolError(
                "MQTT PUBACK was malformed"
            ) from error

    def subscribe(self, topics: tuple[str, ...]) -> None:
        identifier = self._take_packet_identifier()
        packet = mqtt.build_subscribe(identifier, topics)
        self._send(packet)
        deadline = self._monotonic() + ACK_DEADLINE_SECONDS
        try:
            response = self._receive_until(deadline)
            mqtt.parse_suback(response, identifier, len(topics))
        except socket.timeout as error:
            self.abort()
            raise MqttControlTimeout("MQTT SUBACK timed out") from error
        except mqtt.MqttControlCodecError as error:
            self.abort()
            raise MqttControlProtocolError(
                "MQTT SUBACK was malformed"
            ) from error

    def publish_state(
        self,
        topic: str,
        payload: bytes,
        *,
        retain: bool = False,
    ) -> None:
        self._send(
            mqtt.build_qos0_publish(topic, payload, retain=retain)
        )

    def receive(self, timeout_seconds: float) -> bytes | None:
        if (
            not isinstance(timeout_seconds, (int, float))
            or isinstance(timeout_seconds, bool)
            or not 0 < timeout_seconds <= ACK_DEADLINE_SECONDS
        ):
            raise ValueError("MQTT receive timeout is invalid")
        deadline = self._monotonic() + float(timeout_seconds)
        try:
            return self._receive_until(deadline)
        except socket.timeout:
            return None

    def acknowledge(self, packet_identifier: int) -> None:
        self._send(mqtt.build_puback(packet_identifier))

    def send_ping(self) -> None:
        self._send(mqtt.build_pingreq())

    def graceful_disconnect(self) -> None:
        connection = self._connection
        self._connection = None
        self._clear()
        if connection is None:
            return
        try:
            connection.settimeout(HANDOFF_DEADLINE_SECONDS)
            connection.sendall(mqtt.build_disconnect())
        except (OSError, socket.timeout):
            pass
        finally:
            _close_quietly(connection)

    def abort(self) -> None:
        connection = self._connection
        self._connection = None
        self._clear()
        _close_quietly(connection)

    def _require_connection(self):
        if self._connection is None:
            raise MqttControlTransportError("MQTT client is not connected")
        return self._connection

    def _require_packet_size(self, packet: bytes) -> None:
        maximum = self._maximum_packet_bytes
        if maximum is not None and len(packet) > maximum:
            self.abort()
            raise MqttControlProtocolError(
                "outbound MQTT packet exceeds broker maximum"
            )

    def _send(self, packet: bytes) -> None:
        connection = self._require_connection()
        self._require_packet_size(packet)
        deadline = self._monotonic() + HANDOFF_DEADLINE_SECONDS
        try:
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.sendall(packet)
            if self._monotonic() > deadline:
                raise socket.timeout()
        except socket.timeout as error:
            self.abort()
            raise MqttControlTimeout(
                "MQTT packet handoff timed out"
            ) from error
        except OSError as error:
            self.abort()
            raise MqttControlConnectionLost(
                "MQTT packet handoff failed"
            ) from error

    def _receive_until(self, deadline: float) -> bytes:
        connection = self._require_connection()
        try:
            return base_transport.receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
        except socket.timeout:
            raise
        except base_transport.MqttProtocolError as error:
            self.abort()
            raise MqttControlProtocolError(
                "inbound MQTT packet was malformed"
            ) from error
        except (
            OSError,
            base_transport.MqttConnectionLost,
        ) as error:
            self.abort()
            raise MqttControlConnectionLost(
                "MQTT receive failed"
            ) from error

    def _take_packet_identifier(self) -> int:
        identifier = self._next_packet_identifier
        self._next_packet_identifier = (
            1 if identifier == 65535 else identifier + 1
        )
        return identifier

    def _clear(self) -> None:
        self._maximum_packet_bytes = None
        self._server_keep_alive_seconds = None


def _close_quietly(connection) -> None:
    if connection is None:
        return
    try:
        connection.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        connection.close()
    except OSError:
        pass
