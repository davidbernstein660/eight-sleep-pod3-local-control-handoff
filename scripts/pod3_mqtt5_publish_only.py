#!/usr/bin/env python3
"""Minimal MQTT 5 packet codec for the Pod telemetry publisher.

The outbound packet surface is deliberately limited to CONNECT, QoS-1
PUBLISH, PINGREQ, and DISCONNECT.  The inbound surface accepts only CONNACK,
PUBACK, PINGRESP, and DISCONNECT.  Application-topic delivery is unsupported.

This module has no socket, file, credential-loading, UART, or retry code.
"""

from typing import Optional, Tuple


MAX_VARIABLE_BYTE_INTEGER = 268435455
MAX_MQTT_PACKET_BYTES = 8192

PACKET_TYPE_CONNACK = 2
PACKET_TYPE_PUBLISH = 3
PACKET_TYPE_PUBACK = 4
PACKET_TYPE_PINGRESP = 13
PACKET_TYPE_DISCONNECT = 14

REASON_SUCCESS = 0x00
REASON_NO_MATCHING_SUBSCRIBERS = 0x10

PROPERTY_SESSION_EXPIRY_INTERVAL = 0x11
PROPERTY_SERVER_KEEP_ALIVE = 0x13
PROPERTY_SERVER_REFERENCE = 0x1C
PROPERTY_REASON_STRING = 0x1F
PROPERTY_RECEIVE_MAXIMUM = 0x21
PROPERTY_TOPIC_ALIAS_MAXIMUM = 0x22
PROPERTY_MAXIMUM_QOS = 0x24
PROPERTY_RETAIN_AVAILABLE = 0x25
PROPERTY_USER_PROPERTY = 0x26
PROPERTY_MAXIMUM_PACKET_SIZE = 0x27
PROPERTY_WILDCARD_SUBSCRIPTION_AVAILABLE = 0x28
PROPERTY_SUBSCRIPTION_IDENTIFIER_AVAILABLE = 0x29
PROPERTY_SHARED_SUBSCRIPTION_AVAILABLE = 0x2A

PROPERTY_TYPE_BYTE = "byte"
PROPERTY_TYPE_TWO_BYTE = "two-byte"
PROPERTY_TYPE_FOUR_BYTE = "four-byte"
PROPERTY_TYPE_UTF8 = "utf8"
PROPERTY_TYPE_UTF8_PAIR = "utf8-pair"

CONNACK_PROPERTY_TYPES = {
    PROPERTY_SESSION_EXPIRY_INTERVAL: PROPERTY_TYPE_FOUR_BYTE,
    PROPERTY_SERVER_KEEP_ALIVE: PROPERTY_TYPE_TWO_BYTE,
    PROPERTY_REASON_STRING: PROPERTY_TYPE_UTF8,
    PROPERTY_RECEIVE_MAXIMUM: PROPERTY_TYPE_TWO_BYTE,
    PROPERTY_TOPIC_ALIAS_MAXIMUM: PROPERTY_TYPE_TWO_BYTE,
    PROPERTY_MAXIMUM_QOS: PROPERTY_TYPE_BYTE,
    PROPERTY_RETAIN_AVAILABLE: PROPERTY_TYPE_BYTE,
    PROPERTY_USER_PROPERTY: PROPERTY_TYPE_UTF8_PAIR,
    PROPERTY_MAXIMUM_PACKET_SIZE: PROPERTY_TYPE_FOUR_BYTE,
    PROPERTY_WILDCARD_SUBSCRIPTION_AVAILABLE: PROPERTY_TYPE_BYTE,
    PROPERTY_SUBSCRIPTION_IDENTIFIER_AVAILABLE: PROPERTY_TYPE_BYTE,
    PROPERTY_SHARED_SUBSCRIPTION_AVAILABLE: PROPERTY_TYPE_BYTE,
}

PUBACK_PROPERTY_TYPES = {
    PROPERTY_REASON_STRING: PROPERTY_TYPE_UTF8,
    PROPERTY_USER_PROPERTY: PROPERTY_TYPE_UTF8_PAIR,
}

DISCONNECT_PROPERTY_TYPES = {
    PROPERTY_REASON_STRING: PROPERTY_TYPE_UTF8,
    PROPERTY_USER_PROPERTY: PROPERTY_TYPE_UTF8_PAIR,
    PROPERTY_SERVER_REFERENCE: PROPERTY_TYPE_UTF8,
}

REPEATABLE_PROPERTIES = frozenset((PROPERTY_USER_PROPERTY,))


class MqttCodecError(RuntimeError):
    """Malformed, unsupported, or rejected MQTT protocol data."""


class ConnackSettings:
    """Negotiated server limits needed by the publish-only transport."""

    __slots__ = (
        "maximum_packet_size",
        "receive_maximum",
        "server_keep_alive_seconds",
    )

    def __init__(
        self,
        maximum_packet_size: Optional[int],
        receive_maximum: int,
        server_keep_alive_seconds: Optional[int],
    ):
        self.maximum_packet_size = maximum_packet_size
        self.receive_maximum = receive_maximum
        self.server_keep_alive_seconds = server_keep_alive_seconds


def encode_variable_byte_integer(value: int) -> bytes:
    if (
        type(value) is not int
        or not 0 <= value <= MAX_VARIABLE_BYTE_INTEGER
    ):
        raise ValueError("MQTT variable-byte integer is out of range")
    encoded = bytearray()
    while True:
        digit = value % 128
        value //= 128
        if value:
            digit |= 0x80
        encoded.append(digit)
        if not value:
            return bytes(encoded)


def decode_variable_byte_integer(
    raw: bytes,
    offset: int = 0,
) -> Tuple[int, int]:
    if not isinstance(raw, bytes):
        raise TypeError("MQTT bytes must be bytes")
    if type(offset) is not int or offset < 0:
        raise ValueError("MQTT offset is invalid")
    multiplier = 1
    value = 0
    start = offset
    for _ in range(4):
        if offset >= len(raw):
            raise MqttCodecError("truncated MQTT variable-byte integer")
        digit = raw[offset]
        offset += 1
        value += (digit & 0x7F) * multiplier
        if not digit & 0x80:
            encoded = encode_variable_byte_integer(value)
            if raw[start:offset] != encoded:
                raise MqttCodecError(
                    "non-minimal MQTT variable-byte integer"
                )
            return value, offset
        multiplier *= 128
    raise MqttCodecError("MQTT variable-byte integer exceeds four bytes")


def _validate_mqtt_utf8(
    value: str,
    label: str,
    allow_empty: bool = False,
) -> bytes:
    if not isinstance(value, str):
        raise TypeError("{} must be text".format(label))
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("{} is not valid UTF-8".format(label)) from exc
    if (not encoded and not allow_empty) or len(encoded) > 65535:
        raise ValueError("{} UTF-8 length is invalid".format(label))
    for character in value:
        codepoint = ord(character)
        if (
            codepoint == 0
            or 0xD800 <= codepoint <= 0xDFFF
            or 0x0001 <= codepoint <= 0x001F
            or 0x007F <= codepoint <= 0x009F
            or 0xFDD0 <= codepoint <= 0xFDEF
            or (codepoint & 0xFFFF) in (0xFFFE, 0xFFFF)
        ):
            raise ValueError("{} contains a forbidden code point".format(label))
    return encoded


def _utf8_field(value: str, label: str) -> bytes:
    encoded = _validate_mqtt_utf8(value, label)
    return len(encoded).to_bytes(2, "big") + encoded


def _binary_field(value: bytes, label: str) -> bytes:
    if not isinstance(value, bytes):
        raise TypeError("{} must be bytes".format(label))
    if not value or len(value) > 65535:
        raise ValueError("{} binary length is invalid".format(label))
    return len(value).to_bytes(2, "big") + value


def _fixed_packet(first_byte: int, body: bytes) -> bytes:
    if type(first_byte) is not int or not 0 <= first_byte <= 255:
        raise ValueError("MQTT fixed-header byte is invalid")
    if not isinstance(body, bytes):
        raise TypeError("MQTT packet body must be bytes")
    packet = bytes([first_byte]) + encode_variable_byte_integer(len(body)) + body
    if len(packet) > MAX_MQTT_PACKET_BYTES:
        raise ValueError("MQTT packet exceeds the reviewed local bound")
    return packet


def build_connect(
    client_id: str,
    username: str,
    password: bytes,
    will_topic: str,
    keep_alive_seconds: int = 60,
) -> bytes:
    if (
        type(keep_alive_seconds) is not int
        or not 1 <= keep_alive_seconds <= 65535
    ):
        raise ValueError("MQTT keep-alive is invalid")

    # Username, password, retained QoS-1 Will, Will present, clean start.
    connect_flags = 0x80 | 0x40 | 0x20 | 0x08 | 0x04 | 0x02
    connect_properties = b"\x11\x00\x00\x00\x00"  # Session Expiry = 0.
    variable_header = (
        _utf8_field("MQTT", "protocol name")
        + b"\x05"
        + bytes([connect_flags])
        + keep_alive_seconds.to_bytes(2, "big")
        + encode_variable_byte_integer(len(connect_properties))
        + connect_properties
    )
    payload = (
        _utf8_field(client_id, "client ID")
        + b"\x00"  # Zero-length Will Properties.
        + _utf8_field(will_topic, "Will topic")
        + _binary_field(b"offline", "Will payload")
        + _utf8_field(username, "username")
        + _binary_field(password, "password")
    )
    return _fixed_packet(0x10, variable_header + payload)


def build_qos1_publish(
    topic: str,
    payload: bytes,
    packet_identifier: int,
    retain: bool,
) -> bytes:
    if (
        type(packet_identifier) is not int
        or not 1 <= packet_identifier <= 65535
    ):
        raise ValueError("MQTT packet identifier is invalid")
    if not isinstance(payload, bytes):
        raise TypeError("MQTT application payload must be bytes")
    if not payload:
        raise ValueError("empty MQTT application payload is forbidden")
    if type(retain) is not bool:
        raise TypeError("MQTT retain flag must be Boolean")
    if "+" in topic or "#" in topic:
        raise ValueError("MQTT publish topic contains a wildcard")
    variable_header = (
        _utf8_field(topic, "publish topic")
        + packet_identifier.to_bytes(2, "big")
        + b"\x00"  # Zero-length PUBLISH Properties.
    )
    first_byte = 0x32 | (0x01 if retain else 0x00)
    return _fixed_packet(first_byte, variable_header + payload)


def build_pingreq() -> bytes:
    return b"\xc0\x00"


def build_disconnect() -> bytes:
    return b"\xe0\x00"


def split_complete_packet(raw: bytes) -> Tuple[int, int, bytes]:
    if not isinstance(raw, bytes) or len(raw) < 2:
        raise MqttCodecError("MQTT packet is truncated")
    if len(raw) > MAX_MQTT_PACKET_BYTES:
        raise MqttCodecError("MQTT packet exceeds the reviewed local bound")
    first_byte = raw[0]
    remaining_length, body_offset = decode_variable_byte_integer(raw, 1)
    if body_offset + remaining_length != len(raw):
        raise MqttCodecError("MQTT packet length does not reconcile")
    return first_byte >> 4, first_byte & 0x0F, raw[body_offset:]


def _property_suffix(body: bytes, offset: int) -> bytes:
    property_length, property_offset = decode_variable_byte_integer(
        body,
        offset,
    )
    if property_offset + property_length != len(body):
        raise MqttCodecError("MQTT property length does not reconcile")
    return body[property_offset:]


def _take_integer(raw: bytes, offset: int, byte_count: int):
    end = offset + byte_count
    if end > len(raw):
        raise MqttCodecError("truncated MQTT property value")
    return int.from_bytes(raw[offset:end], "big"), end


def _take_utf8(raw: bytes, offset: int):
    length, value_offset = _take_integer(raw, offset, 2)
    end = value_offset + length
    if end > len(raw):
        raise MqttCodecError("truncated MQTT UTF-8 property")
    try:
        value = raw[value_offset:end].decode("utf-8", errors="strict")
        _validate_mqtt_utf8(
            value,
            "inbound MQTT property",
            allow_empty=True,
        )
    except (UnicodeDecodeError, ValueError) as exc:
        raise MqttCodecError("invalid MQTT UTF-8 property") from exc
    return value, end


def _parse_properties(raw: bytes, property_types) -> dict:
    values = {}
    offset = 0
    while offset < len(raw):
        property_identifier, offset = decode_variable_byte_integer(
            raw,
            offset,
        )
        property_type = property_types.get(property_identifier)
        if property_type is None:
            raise MqttCodecError(
                "unsupported MQTT property 0x{:02x}".format(
                    property_identifier
                )
            )
        if (
            property_identifier in values
            and property_identifier not in REPEATABLE_PROPERTIES
        ):
            raise MqttCodecError("duplicate singleton MQTT property")
        if property_type == PROPERTY_TYPE_BYTE:
            value, offset = _take_integer(raw, offset, 1)
        elif property_type == PROPERTY_TYPE_TWO_BYTE:
            value, offset = _take_integer(raw, offset, 2)
        elif property_type == PROPERTY_TYPE_FOUR_BYTE:
            value, offset = _take_integer(raw, offset, 4)
        elif property_type == PROPERTY_TYPE_UTF8:
            value, offset = _take_utf8(raw, offset)
        elif property_type == PROPERTY_TYPE_UTF8_PAIR:
            first, offset = _take_utf8(raw, offset)
            second, offset = _take_utf8(raw, offset)
            value = (first, second)
        else:
            raise AssertionError("unknown local MQTT property type")
        values.setdefault(property_identifier, []).append(value)
    return values


def _one_property(properties, identifier: int, default=None):
    values = properties.get(identifier)
    if values is None:
        return default
    if len(values) != 1:
        raise MqttCodecError("singleton MQTT property count is invalid")
    return values[0]


def _require_boolean_property(properties, identifier: int) -> Optional[int]:
    value = _one_property(properties, identifier)
    if value is not None and value not in (0, 1):
        raise MqttCodecError("MQTT Boolean property is not 0 or 1")
    return value


def parse_connack(raw: bytes) -> ConnackSettings:
    packet_type, flags, body = split_complete_packet(raw)
    if packet_type != PACKET_TYPE_CONNACK or flags != 0:
        raise MqttCodecError("expected exact CONNACK fixed header")
    if len(body) < 3:
        raise MqttCodecError("CONNACK body is truncated")
    acknowledge_flags = body[0]
    reason_code = body[1]
    if acknowledge_flags & 0xFE:
        raise MqttCodecError("CONNACK acknowledge flags are malformed")
    if acknowledge_flags & 0x01:
        raise MqttCodecError("clean-start CONNACK resumed a session")
    properties = _parse_properties(
        _property_suffix(body, 2),
        CONNACK_PROPERTY_TYPES,
    )
    if reason_code != REASON_SUCCESS:
        raise MqttCodecError(
            "CONNACK rejected with reason 0x{:02x}".format(reason_code)
        )

    session_expiry = _one_property(
        properties,
        PROPERTY_SESSION_EXPIRY_INTERVAL,
        0,
    )
    if session_expiry != 0:
        raise MqttCodecError("CONNACK changed the stateless session expiry")

    receive_maximum = _one_property(
        properties,
        PROPERTY_RECEIVE_MAXIMUM,
        65535,
    )
    if receive_maximum == 0:
        raise MqttCodecError("CONNACK Receive Maximum is zero")

    maximum_qos = _require_boolean_property(
        properties,
        PROPERTY_MAXIMUM_QOS,
    )
    if maximum_qos == 0:
        raise MqttCodecError("broker does not permit required QoS 1")

    retain_available = _require_boolean_property(
        properties,
        PROPERTY_RETAIN_AVAILABLE,
    )
    if retain_available == 0:
        raise MqttCodecError("broker does not permit required retained data")

    for identifier in (
        PROPERTY_WILDCARD_SUBSCRIPTION_AVAILABLE,
        PROPERTY_SUBSCRIPTION_IDENTIFIER_AVAILABLE,
        PROPERTY_SHARED_SUBSCRIPTION_AVAILABLE,
    ):
        _require_boolean_property(properties, identifier)

    maximum_packet_size = _one_property(
        properties,
        PROPERTY_MAXIMUM_PACKET_SIZE,
    )
    if maximum_packet_size is not None and maximum_packet_size < 2:
        raise MqttCodecError(
            "broker Maximum Packet Size cannot carry a control packet"
        )

    server_keep_alive = _one_property(
        properties,
        PROPERTY_SERVER_KEEP_ALIVE,
    )
    return ConnackSettings(
        maximum_packet_size,
        receive_maximum,
        server_keep_alive,
    )


def parse_puback(raw: bytes, expected_packet_identifier: int) -> int:
    if (
        type(expected_packet_identifier) is not int
        or not 1 <= expected_packet_identifier <= 65535
    ):
        raise ValueError("expected packet identifier is invalid")
    packet_type, flags, body = split_complete_packet(raw)
    if packet_type != PACKET_TYPE_PUBACK or flags != 0:
        raise MqttCodecError("expected exact PUBACK fixed header")
    if len(body) < 2:
        raise MqttCodecError("PUBACK body is truncated")
    packet_identifier = int.from_bytes(body[:2], "big")
    if packet_identifier != expected_packet_identifier:
        raise MqttCodecError("PUBACK packet identifier mismatch")
    if len(body) == 2:
        return REASON_SUCCESS
    reason_code = body[2]
    if len(body) > 3:
        _parse_properties(
            _property_suffix(body, 3),
            PUBACK_PROPERTY_TYPES,
        )
    if reason_code >= 0x80:
        raise MqttCodecError(
            "PUBACK failed with reason 0x{:02x}".format(reason_code)
        )
    if reason_code not in (
        REASON_SUCCESS,
        REASON_NO_MATCHING_SUBSCRIBERS,
    ):
        raise MqttCodecError(
            "PUBACK success reason is unsupported: 0x{:02x}".format(
                reason_code
            )
        )
    return reason_code


def parse_pingresp(raw: bytes) -> None:
    packet_type, flags, body = split_complete_packet(raw)
    if (
        packet_type != PACKET_TYPE_PINGRESP
        or flags != 0
        or body
    ):
        raise MqttCodecError("expected exact PINGRESP")


def parse_server_disconnect(raw: bytes) -> Optional[int]:
    packet_type, flags, body = split_complete_packet(raw)
    if packet_type != PACKET_TYPE_DISCONNECT or flags != 0:
        raise MqttCodecError("expected exact server DISCONNECT")
    if not body:
        return REASON_SUCCESS
    reason_code = body[0]
    if len(body) == 1:
        return reason_code
    _parse_properties(
        _property_suffix(body, 1),
        DISCONNECT_PROPERTY_TYPES,
    )
    return reason_code
