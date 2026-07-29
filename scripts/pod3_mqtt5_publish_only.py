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


class MqttCodecError(RuntimeError):
    """Malformed, unsupported, or rejected MQTT protocol data."""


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


def _validate_mqtt_utf8(value: str, label: str) -> bytes:
    if not isinstance(value, str):
        raise TypeError("{} must be text".format(label))
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("{} is not valid UTF-8".format(label)) from exc
    if not encoded or len(encoded) > 65535:
        raise ValueError("{} UTF-8 length is invalid".format(label))
    for character in value:
        codepoint = ord(character)
        if (
            codepoint == 0
            or 0xD800 <= codepoint <= 0xDFFF
            or 0x0001 <= codepoint <= 0x001F
            or 0x007F <= codepoint <= 0x009F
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


def _validate_property_suffix(body: bytes, offset: int) -> None:
    property_length, property_offset = decode_variable_byte_integer(
        body,
        offset,
    )
    if property_offset + property_length != len(body):
        raise MqttCodecError("MQTT property length does not reconcile")


def parse_connack(raw: bytes) -> None:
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
    _validate_property_suffix(body, 2)
    if reason_code != REASON_SUCCESS:
        raise MqttCodecError(
            "CONNACK rejected with reason 0x{:02x}".format(reason_code)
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
        _validate_property_suffix(body, 3)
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
    _validate_property_suffix(body, 1)
    return reason_code
