#!/usr/bin/env python3
"""Bounded MQTT 5 codec for the unprivileged Frank control adapter.

This is intentionally separate from the historical publish-only telemetry
codec.  It adds only exact-topic SUBSCRIBE and bounded QoS-0/QoS-1 command
delivery; wildcard subscriptions and QoS 2 are absent.
"""

from __future__ import annotations

from typing import Final

import pod3_mqtt5_publish_only as base


MAX_MQTT_PACKET_BYTES: Final = base.MAX_MQTT_PACKET_BYTES
MAX_COMMAND_TOPIC_BYTES: Final = 192
MAX_COMMAND_PAYLOAD_BYTES: Final = 64
PACKET_TYPE_PUBLISH: Final = 3
PACKET_TYPE_PUBACK: Final = 4
PACKET_TYPE_SUBACK: Final = 9
PACKET_TYPE_PINGRESP: Final = 13
PACKET_TYPE_DISCONNECT: Final = 14
REASON_GRANTED_QOS_0: Final = 0x00
REASON_GRANTED_QOS_1: Final = 0x01


class MqttControlCodecError(RuntimeError):
    """Malformed or unsupported data crossed the MQTT control boundary."""


class InboundPublish:
    __slots__ = (
        "duplicate",
        "packet_identifier",
        "payload",
        "qos",
        "retain",
        "topic",
    )

    def __init__(
        self,
        *,
        topic: str,
        payload: bytes,
        qos: int,
        retain: bool,
        duplicate: bool,
        packet_identifier: int | None,
    ) -> None:
        self.topic = topic
        self.payload = payload
        self.qos = qos
        self.retain = retain
        self.duplicate = duplicate
        self.packet_identifier = packet_identifier


def build_connect(
    client_id: str,
    username: str,
    password: bytes,
    will_topic: str,
    keep_alive_seconds: int = 30,
) -> bytes:
    return base.build_connect(
        client_id,
        username,
        password,
        will_topic,
        keep_alive_seconds,
    )


def parse_connack(raw: bytes):
    return base.parse_connack(raw)


def build_qos1_publish(
    topic: str,
    payload: bytes,
    packet_identifier: int,
    retain: bool,
) -> bytes:
    return base.build_qos1_publish(
        topic,
        payload,
        packet_identifier,
        retain,
    )


def build_qos0_publish(
    topic: str,
    payload: bytes,
    *,
    retain: bool = False,
) -> bytes:
    if type(payload) is not bytes or not payload:
        raise ValueError("empty MQTT application payload is forbidden")
    if type(retain) is not bool:
        raise TypeError("MQTT retain flag must be Boolean")
    if "+" in topic or "#" in topic:
        raise ValueError("MQTT publish topic contains a wildcard")
    body = (
        base._utf8_field(topic, "publish topic")
        + b"\x00"
        + payload
    )
    return base._fixed_packet(0x30 | int(retain), body)


def build_subscribe(
    packet_identifier: int,
    topics: tuple[str, ...],
) -> bytes:
    if (
        type(packet_identifier) is not int
        or not 1 <= packet_identifier <= 65535
    ):
        raise ValueError("MQTT packet identifier is invalid")
    if (
        type(topics) is not tuple
        or not 1 <= len(topics) <= 8
        or len(set(topics)) != len(topics)
    ):
        raise ValueError("MQTT subscription topic set is invalid")
    payload = bytearray()
    for topic in topics:
        if (
            type(topic) is not str
            or "+" in topic
            or "#" in topic
            or len(topic.encode("utf-8")) > MAX_COMMAND_TOPIC_BYTES
        ):
            raise ValueError("MQTT subscription topic is invalid")
        payload.extend(base._utf8_field(topic, "subscription topic"))
        # Maximum QoS 1, No Local, and Retain As Published.  The final flag is
        # load-bearing: without it a broker clears RETAIN on the first live
        # delivery, preventing the application boundary from rejecting a
        # retained command until its later replay.
        payload.append(0x0D)
    body = (
        packet_identifier.to_bytes(2, "big")
        + b"\x00"
        + bytes(payload)
    )
    return base._fixed_packet(0x82, body)


def parse_suback(
    raw: bytes,
    expected_packet_identifier: int,
    expected_topic_count: int,
) -> tuple[int, ...]:
    if (
        type(expected_packet_identifier) is not int
        or not 1 <= expected_packet_identifier <= 65535
        or type(expected_topic_count) is not int
        or not 1 <= expected_topic_count <= 8
    ):
        raise ValueError("expected SUBACK metadata is invalid")
    try:
        packet_type, flags, body = base.split_complete_packet(raw)
        if packet_type != PACKET_TYPE_SUBACK or flags != 0:
            raise MqttControlCodecError(
                "expected exact SUBACK fixed header"
            )
        if len(body) < 4:
            raise MqttControlCodecError("SUBACK body is truncated")
        packet_identifier = int.from_bytes(body[:2], "big")
        if packet_identifier != expected_packet_identifier:
            raise MqttControlCodecError(
                "SUBACK packet identifier mismatch"
            )
        property_length, offset = base.decode_variable_byte_integer(body, 2)
        end = offset + property_length
        if end > len(body):
            raise MqttControlCodecError(
                "SUBACK property length does not reconcile"
            )
        if property_length:
            # Reason String and User Property are harmless but deliberately
            # excluded so broker-controlled text never crosses this layer.
            raise MqttControlCodecError(
                "SUBACK properties are unsupported"
            )
        reasons = tuple(body[end:])
        if len(reasons) != expected_topic_count:
            raise MqttControlCodecError(
                "SUBACK reason count does not reconcile"
            )
        if any(
            reason not in {REASON_GRANTED_QOS_0, REASON_GRANTED_QOS_1}
            for reason in reasons
        ):
            raise MqttControlCodecError(
                "SUBACK did not grant the bounded subscription"
            )
        return reasons
    except base.MqttCodecError as error:
        raise MqttControlCodecError("SUBACK is malformed") from error


def build_puback(packet_identifier: int) -> bytes:
    if (
        type(packet_identifier) is not int
        or not 1 <= packet_identifier <= 65535
    ):
        raise ValueError("MQTT packet identifier is invalid")
    return b"\x40\x02" + packet_identifier.to_bytes(2, "big")


def parse_puback(raw: bytes, expected_packet_identifier: int) -> int:
    try:
        return base.parse_puback(raw, expected_packet_identifier)
    except base.MqttCodecError as error:
        raise MqttControlCodecError("PUBACK is malformed") from error


def parse_inbound_publish(raw: bytes) -> InboundPublish:
    try:
        packet_type, flags, body = base.split_complete_packet(raw)
        if packet_type != PACKET_TYPE_PUBLISH:
            raise MqttControlCodecError("expected an MQTT PUBLISH")
        duplicate = bool(flags & 0x08)
        qos = (flags >> 1) & 0x03
        retain = bool(flags & 0x01)
        if qos not in {0, 1} or (qos == 0 and duplicate):
            raise MqttControlCodecError(
                "inbound PUBLISH QoS flags are invalid"
            )
        topic_length = int.from_bytes(body[:2], "big") if len(body) >= 2 else -1
        topic_end = 2 + topic_length
        if (
            topic_length < 1
            or topic_length > MAX_COMMAND_TOPIC_BYTES
            or topic_end > len(body)
        ):
            raise MqttControlCodecError(
                "inbound PUBLISH topic length is invalid"
            )
        topic = body[2:topic_end].decode("utf-8", errors="strict")
        base._validate_mqtt_utf8(topic, "inbound PUBLISH topic")
        if "+" in topic or "#" in topic:
            raise MqttControlCodecError(
                "inbound PUBLISH topic contains a wildcard"
            )
        offset = topic_end
        packet_identifier = None
        if qos == 1:
            if offset + 2 > len(body):
                raise MqttControlCodecError(
                    "inbound PUBLISH packet identifier is truncated"
                )
            packet_identifier = int.from_bytes(body[offset:offset + 2], "big")
            offset += 2
            if packet_identifier == 0:
                raise MqttControlCodecError(
                    "inbound PUBLISH packet identifier is zero"
                )
        property_length, property_offset = (
            base.decode_variable_byte_integer(body, offset)
        )
        payload_offset = property_offset + property_length
        if payload_offset > len(body):
            raise MqttControlCodecError(
                "inbound PUBLISH property length does not reconcile"
            )
        if property_length:
            raise MqttControlCodecError(
                "inbound PUBLISH properties are unsupported"
            )
        payload = body[payload_offset:]
        if not 1 <= len(payload) <= MAX_COMMAND_PAYLOAD_BYTES:
            raise MqttControlCodecError(
                "inbound PUBLISH payload is outside the fixed bound"
            )
        return InboundPublish(
            topic=topic,
            payload=payload,
            qos=qos,
            retain=retain,
            duplicate=duplicate,
            packet_identifier=packet_identifier,
        )
    except (UnicodeError, ValueError, base.MqttCodecError) as error:
        if isinstance(error, MqttControlCodecError):
            raise
        raise MqttControlCodecError("inbound PUBLISH is malformed") from error


def build_pingreq() -> bytes:
    return base.build_pingreq()


def parse_pingresp(raw: bytes) -> None:
    try:
        base.parse_pingresp(raw)
    except base.MqttCodecError as error:
        raise MqttControlCodecError("PINGRESP is malformed") from error


def build_disconnect() -> bytes:
    return base.build_disconnect()


def parse_server_disconnect(raw: bytes):
    try:
        return base.parse_server_disconnect(raw)
    except base.MqttCodecError as error:
        raise MqttControlCodecError("DISCONNECT is malformed") from error


def packet_type(raw: bytes) -> int:
    try:
        kind, _flags, _body = base.split_complete_packet(raw)
        return kind
    except base.MqttCodecError as error:
        raise MqttControlCodecError("MQTT packet is malformed") from error
