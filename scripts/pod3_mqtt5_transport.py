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
PUBACK_DEADLINE_SECONDS = 5.0
MAX_INBOUND_PACKET_BYTES = mqtt.MAX_MQTT_PACKET_BYTES


class MqttTransportError(RuntimeError):
    """A bounded transport or protocol failure with no secret detail."""


class MqttConnectTimeout(MqttTransportError):
    """Connect-through-CONNACK exceeded its complete deadline."""


class MqttPubackTimeout(MqttTransportError):
    """A QoS-1 publish did not receive its bounded acknowledgement."""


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
            raise MqttTransportError("broker closed the MQTT transport")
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
        raise MqttTransportError(
            "broker sent an oversized remaining-length field"
        )
    try:
        remaining, consumed = mqtt.decode_variable_byte_integer(
            bytes(remaining_encoded)
        )
    except mqtt.MqttCodecError as exc:
        raise MqttTransportError("broker sent malformed MQTT length") from exc
    if consumed != len(remaining_encoded):
        raise MqttTransportError("broker MQTT length did not reconcile")
    packet_size = 1 + len(remaining_encoded) + remaining
    if packet_size > MAX_INBOUND_PACKET_BYTES:
        raise MqttTransportError("broker MQTT packet exceeds local bound")
    body = _recv_exact(connection, remaining, deadline, monotonic)
    return fixed + bytes(remaining_encoded) + body


class PublishOnlyMqttClient:
    """One clean-session connection with at most one QoS-1 publish in flight."""

    __slots__ = (
        "_connection",
        "_monotonic",
        "_next_packet_identifier",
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

    @property
    def connected(self) -> bool:
        return self._connection is not None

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
        if type(broker_port) is not int or not 1 <= broker_port <= 65535:
            raise ValueError("broker port is invalid")
        connect_packet = mqtt.build_connect(
            client_id,
            username,
            password,
            will_topic,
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
            mqtt.parse_connack(response)
        except socket.timeout as exc:
            if connection is not None:
                _close_quietly(connection)
            raise MqttConnectTimeout(
                "MQTT connect-through-CONNACK timed out"
            ) from exc
        except (OSError, mqtt.MqttCodecError, MqttTransportError) as exc:
            if connection is not None:
                _close_quietly(connection)
            raise MqttTransportError(
                "MQTT connect-through-CONNACK failed"
            ) from exc
        self._connection = connection
        self._next_packet_identifier = 1

    def publish(self, topic: str, payload: bytes, retain: bool) -> int:
        connection = self._require_connection()
        packet_identifier = self._next_packet_identifier
        packet = mqtt.build_qos1_publish(
            topic,
            payload,
            packet_identifier,
            retain,
        )
        deadline = self._monotonic() + PUBACK_DEADLINE_SECONDS
        try:
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.sendall(packet)
            response = receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
            reason = mqtt.parse_puback(response, packet_identifier)
        except socket.timeout as exc:
            self.abort()
            raise MqttPubackTimeout("MQTT PUBACK timed out") from exc
        except (OSError, mqtt.MqttCodecError, MqttTransportError) as exc:
            self.abort()
            raise MqttTransportError("MQTT publish failed") from exc
        self._next_packet_identifier = (
            1 if packet_identifier == 65535 else packet_identifier + 1
        )
        return reason

    def ping(self) -> None:
        connection = self._require_connection()
        deadline = self._monotonic() + PUBACK_DEADLINE_SECONDS
        try:
            connection.settimeout(_remaining(deadline, self._monotonic))
            connection.sendall(mqtt.build_pingreq())
            response = receive_one_packet(
                connection,
                deadline,
                self._monotonic,
            )
            mqtt.parse_pingresp(response)
        except socket.timeout as exc:
            self.abort()
            raise MqttPubackTimeout("MQTT PINGRESP timed out") from exc
        except (OSError, mqtt.MqttCodecError, MqttTransportError) as exc:
            self.abort()
            raise MqttTransportError("MQTT ping failed") from exc

    def graceful_disconnect(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is None:
            return
        try:
            connection.settimeout(PUBACK_DEADLINE_SECONDS)
            connection.sendall(mqtt.build_disconnect())
        except (OSError, socket.timeout):
            pass
        finally:
            _close_quietly(connection)

    def abort(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is not None:
            _close_quietly(connection)

    def _require_connection(self):
        if self._connection is None:
            raise MqttTransportError("MQTT client is not connected")
        return self._connection


def _close_quietly(connection) -> None:
    try:
        connection.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        connection.close()
    except OSError:
        pass
