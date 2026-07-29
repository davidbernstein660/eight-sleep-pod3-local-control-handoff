#!/usr/bin/env python3
"""Bounded plain-TCP transport for the publish-only MQTT 5 codec.

The production path accepts an RFC1918 numeric IPv4 broker address, avoiding
both accidental public-WAN destinations and an unbounded DNS lookup during
the ten-second connect-through-CONNACK deadline.
TLS is intentionally absent until target ``ssl`` support, certificate name
validation, CA deployment, and time synchronization are separately proven.
"""

import socket
import time
from typing import Callable, Optional

import pod3_mqtt5_publish_only as mqtt


CONNECT_DEADLINE_SECONDS = 10.0
PUBLISH_HANDOFF_DEADLINE_SECONDS = 0.5
PUBACK_DEADLINE_SECONDS = 3.5
KEEP_ALIVE_SECONDS = 60
PLAIN_MQTT_PORT = 1883
MAX_INBOUND_PACKET_BYTES = mqtt.MAX_MQTT_PACKET_BYTES


class MqttTransportError(RuntimeError):
    """A bounded transport or protocol failure with no secret detail."""


class MqttConnectTimeout(MqttTransportError):
    """Connect-through-CONNACK exceeded its complete deadline."""


class MqttPubackTimeout(MqttTransportError):
    """A QoS-1 publish did not receive its bounded acknowledgement."""


class MqttProtocolError(MqttTransportError):
    """The broker sent a syntactically or semantically invalid MQTT packet."""


class MqttConnectionLost(MqttTransportError):
    """The TCP transport failed or closed outside a deadline expiry."""


class MqttPublishHandoffTimeout(MqttConnectionLost):
    """A publish packet was not handed to the socket within its bound."""


class MqttPingrespTimeout(MqttConnectionLost):
    """A keepalive request did not receive its bounded response."""


def validate_numeric_ipv4(value: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 15:
        raise ValueError("broker host must be a numeric IPv4 address")
    try:
        packed = socket.inet_pton(socket.AF_INET, value)
    except OSError as exc:
        raise ValueError("broker host must be a numeric IPv4 address") from exc
    normalized = socket.inet_ntop(socket.AF_INET, packed)
    if normalized != value:
        raise ValueError("broker IPv4 address is not canonical")
    octets = tuple(packed)
    is_private = (
        octets[0] == 10
        or (octets[0] == 172 and 16 <= octets[1] <= 31)
        or (octets[0] == 192 and octets[1] == 168)
    )
    if not is_private:
        raise ValueError("broker host must be RFC1918 private IPv4")
    return value


def _remaining(deadline: float, monotonic: Callable[[], float]) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise socket.timeout()
    return remaining


def _recv_exact(
    connection,
    byte_count: int,
    deadline: float,
    monotonic: Callable[[], float],
) -> bytes:
    if type(byte_count) is not int or byte_count < 0:
        raise ValueError("receive byte count is invalid")
    received = bytearray()
    while len(received) < byte_count:
        connection.settimeout(_remaining(deadline, monotonic))
        chunk = connection.recv(byte_count - len(received))
        if not chunk:
            raise MqttConnectionLost("broker closed the MQTT transport")
        received.extend(chunk)
    return bytes(received)


def receive_one_packet(
    connection,
    deadline: float,
    monotonic: Callable[[], float] = time.monotonic,
) -> bytes:
    fixed = _recv_exact(connection, 1, deadline, monotonic)
    remaining_encoded = bytearray()
    for _ in range(4):
        digit = _recv_exact(connection, 1, deadline, monotonic)
        remaining_encoded.extend(digit)
        if not digit[0] & 0x80:
            break
    else:
        raise MqttProtocolError(
            "broker sent an oversized remaining-length field"
        )
    try:
        remaining, consumed = mqtt.decode_variable_byte_integer(
            bytes(remaining_encoded)
        )
    except mqtt.MqttCodecError as exc:
        raise MqttProtocolError(
            "broker sent malformed MQTT length"
        ) from exc
    if consumed != len(remaining_encoded):
        raise MqttProtocolError("broker MQTT length did not reconcile")
    packet_size = 1 + len(remaining_encoded) + remaining
    if packet_size > MAX_INBOUND_PACKET_BYTES:
        raise MqttProtocolError("broker MQTT packet exceeds local bound")
    body = _recv_exact(connection, remaining, deadline, monotonic)
    return fixed + bytes(remaining_encoded) + body


class PublishOnlyMqttClient:
    """One clean-session connection with at most one QoS-1 publish in flight."""

    __slots__ = (
        "_connection",
        "_monotonic",
        "_next_packet_identifier",
        "_server_keep_alive_seconds",
        "_server_maximum_packet_bytes",
        "_socket_factory",
    )

    def __init__(
        self,
        socket_factory: Callable = socket.socket,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self._socket_factory = socket_factory
        self._monotonic = monotonic
        self._connection = None
        self._next_packet_identifier = 1
        self._server_keep_alive_seconds = None
        self._server_maximum_packet_bytes = None

    @property
    def connected(self) -> bool:
        return self._connection is not None

    @property
    def server_keep_alive_seconds(self):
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
            raise MqttTransportError("MQTT client is already connected")
        address = validate_numeric_ipv4(broker_ipv4)
        if type(broker_port) is not int or broker_port != PLAIN_MQTT_PORT:
            raise ValueError(
                "plain broker port must be exact reviewed port 1883"
            )
        connect_packet = mqtt.build_connect(
            client_id,
            username,
            password,
            will_topic,
            keep_alive_seconds=KEEP_ALIVE_SECONDS,
        )
        deadline = self._monotonic() + CONNECT_DEADLINE_SECONDS
        connection = None
        try:
            connection = self._socket_factory(
                socket.AF_INET,
                socket.SOCK_STREAM,
            )
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.connect((address, broker_port))
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.sendall(connect_packet)
            response = receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
            settings = mqtt.parse_connack(response)
        except socket.timeout as exc:
            if connection is not None:
                _close_quietly(connection)
            raise MqttConnectTimeout(
                "MQTT connect-through-CONNACK timed out"
            ) from exc
        except (mqtt.MqttCodecError, MqttProtocolError) as exc:
            if connection is not None:
                _close_quietly(connection)
            raise MqttProtocolError(
                "MQTT connect-through-CONNACK failed (protocol)"
            ) from exc
        except (OSError, MqttConnectionLost) as exc:
            if connection is not None:
                _close_quietly(connection)
            raise MqttConnectionLost(
                "MQTT connect-through-CONNACK failed (transport)"
            ) from exc
        self._connection = connection
        self._next_packet_identifier = 1
        self._server_keep_alive_seconds = (
            KEEP_ALIVE_SECONDS
            if settings.server_keep_alive_seconds is None
            else settings.server_keep_alive_seconds
        )
        self._server_maximum_packet_bytes = settings.maximum_packet_size

    def publish(
        self,
        topic: str,
        payload: bytes,
        retain: bool,
        on_sent: Optional[Callable[[float], None]] = None,
    ) -> int:
        if on_sent is not None and not callable(on_sent):
            raise TypeError("MQTT sent callback is not callable")
        connection = self._require_connection()
        packet_identifier = self._next_packet_identifier
        packet = mqtt.build_qos1_publish(
            topic,
            payload,
            packet_identifier,
            retain,
        )
        self._require_server_packet_size(packet)
        handoff_deadline = (
            self._monotonic() + PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        try:
            connection.settimeout(
                _remaining(handoff_deadline, self._monotonic)
            )
            connection.sendall(packet)
            handoff_completed = self._monotonic()
            if handoff_completed > handoff_deadline:
                raise socket.timeout()
        except socket.timeout as exc:
            self.abort()
            raise MqttPublishHandoffTimeout(
                "MQTT publish socket handoff timed out"
            ) from exc
        except OSError as exc:
            self.abort()
            raise MqttConnectionLost(
                "MQTT publish transport failed"
            ) from exc
        deadline = handoff_completed + PUBACK_DEADLINE_SECONDS
        if on_sent is not None:
            on_sent(handoff_completed)
        try:
            response = receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
            if self._monotonic() > deadline:
                raise socket.timeout()
            reason = mqtt.parse_puback(response, packet_identifier)
        except socket.timeout as exc:
            self.abort()
            raise MqttPubackTimeout("MQTT PUBACK timed out") from exc
        except (mqtt.MqttCodecError, MqttProtocolError) as exc:
            self.abort()
            raise MqttProtocolError("MQTT publish protocol failed") from exc
        except (OSError, MqttConnectionLost) as exc:
            self.abort()
            raise MqttConnectionLost("MQTT publish transport failed") from exc
        self._next_packet_identifier = (
            1 if packet_identifier == 65535 else packet_identifier + 1
        )
        return reason

    def ping(self) -> None:
        connection = self._require_connection()
        packet = mqtt.build_pingreq()
        self._require_server_packet_size(packet)
        deadline = self._monotonic() + PUBACK_DEADLINE_SECONDS
        try:
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.sendall(packet)
            response = receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
            mqtt.parse_pingresp(response)
        except socket.timeout as exc:
            self.abort()
            raise MqttPingrespTimeout("MQTT PINGRESP timed out") from exc
        except (mqtt.MqttCodecError, MqttProtocolError) as exc:
            self.abort()
            raise MqttProtocolError("MQTT ping protocol failed") from exc
        except (OSError, MqttConnectionLost) as exc:
            self.abort()
            raise MqttConnectionLost("MQTT ping transport failed") from exc

    def graceful_disconnect(self) -> None:
        connection = self._connection
        self._connection = None
        maximum_packet_bytes = self._server_maximum_packet_bytes
        self._clear_negotiated_settings()
        if connection is None:
            return
        try:
            packet = mqtt.build_disconnect()
            if (
                maximum_packet_bytes is not None
                and len(packet) > maximum_packet_bytes
            ):
                raise MqttProtocolError(
                    "MQTT packet exceeds broker maximum"
                )
            connection.settimeout(PUBACK_DEADLINE_SECONDS)
            connection.sendall(packet)
        except (OSError, socket.timeout, MqttTransportError):
            pass
        finally:
            _close_quietly(connection)

    def abort(self) -> None:
        connection = self._connection
        self._connection = None
        self._clear_negotiated_settings()
        if connection is not None:
            _close_quietly(connection)

    def _require_connection(self):
        if self._connection is None:
            raise MqttTransportError("MQTT client is not connected")
        return self._connection

    def _require_server_packet_size(self, packet: bytes) -> None:
        maximum = self._server_maximum_packet_bytes
        if maximum is not None and len(packet) > maximum:
            self.abort()
            raise MqttProtocolError("MQTT packet exceeds broker maximum")

    def _clear_negotiated_settings(self) -> None:
        self._server_keep_alive_seconds = None
        self._server_maximum_packet_bytes = None


def _close_quietly(connection) -> None:
    try:
        connection.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        connection.close()
    except OSError:
        pass
