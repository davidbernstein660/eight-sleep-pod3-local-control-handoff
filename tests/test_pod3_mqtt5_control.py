#!/usr/bin/env python3
"""Host-only tests for bounded bidirectional MQTT control packets."""

from __future__ import annotations

import pathlib
import socket
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pod3_mqtt5_control as mqtt  # noqa: E402
import pod3_mqtt5_control_transport as transport  # noqa: E402


PRIVATE_IPV4 = ".".join(("10", "23", "45", "67"))


def connack() -> bytes:
    return b"\x20\x03\x00\x00\x00"


def puback(identifier: int) -> bytes:
    return b"\x40\x02" + identifier.to_bytes(2, "big")


def suback(identifier: int, count: int = 4) -> bytes:
    body = identifier.to_bytes(2, "big") + b"\x00" + b"\x01" * count
    return b"\x90" + mqtt.base.encode_variable_byte_integer(len(body)) + body


def inbound_publish(
    topic: str,
    payload: bytes,
    *,
    qos: int = 1,
    retain: bool = False,
    duplicate: bool = False,
    identifier: int = 7,
    properties: bytes = b"",
) -> bytes:
    body = mqtt.base._utf8_field(topic, "topic")
    if qos == 1:
        body += identifier.to_bytes(2, "big")
    body += mqtt.base.encode_variable_byte_integer(len(properties))
    body += properties + payload
    flags = (int(duplicate) << 3) | (qos << 1) | int(retain)
    return mqtt.base._fixed_packet(0x30 | flags, body)


class FakeSocket:
    def __init__(self, responses=()):
        self.responses = bytearray(b"".join(responses))
        self.sent = []
        self.timeouts = []
        self.address = None
        self.closed = False

    def settimeout(self, value):
        self.timeouts.append(value)

    def connect(self, address):
        self.address = address

    def sendall(self, packet):
        self.sent.append(packet)

    def recv(self, count):
        if not self.responses:
            raise socket.timeout()
        result = bytes(self.responses[:count])
        del self.responses[:count]
        return result

    def shutdown(self, _how):
        pass

    def close(self):
        self.closed = True


class Factory:
    def __init__(self, fake):
        self.fake = fake
        self.calls = []

    def __call__(self, family, kind):
        self.calls.append((family, kind))
        return self.fake


class CodecTests(unittest.TestCase):
    def test_subscribe_is_exact_topic_qos1_no_local_retain_visible(self) -> None:
        topics = (
            "eight_sleep/pod/v1/control/left/command/mode",
            "eight_sleep/pod/v1/control/left/command/temperature",
        )
        packet = mqtt.build_subscribe(9, topics)
        packet_type, flags, body = mqtt.base.split_complete_packet(packet)
        self.assertEqual((packet_type, flags), (8, 2))
        self.assertEqual(body[:3], b"\x00\x09\x00")
        offset = 3
        subscription_options = []
        decoded_topics = []
        while offset < len(body):
            topic_length = int.from_bytes(body[offset:offset + 2], "big")
            topic_start = offset + 2
            topic_end = topic_start + topic_length
            decoded_topics.append(body[topic_start:topic_end].decode("utf-8"))
            subscription_options.append(body[topic_end])
            offset = topic_end + 1
        self.assertEqual(tuple(decoded_topics), topics)
        # QoS 1 | No Local | Retain As Published.  The last property ensures
        # a live retained command remains recognizable and rejectable.
        self.assertEqual(subscription_options, [0x0D, 0x0D])
        self.assertEqual(mqtt.parse_suback(suback(9, 2), 9, 2), (1, 1))
        for invalid in (
            ("eight_sleep/+/command",),
            ("eight_sleep/#",),
            ("same", "same"),
            (),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    mqtt.build_subscribe(1, invalid)

    def test_inbound_publish_bounds_qos_and_properties(self) -> None:
        topic = "eight_sleep/pod/v1/control/left/command/mode"
        publication = mqtt.parse_inbound_publish(
            inbound_publish(topic, b"off", retain=True, duplicate=True)
        )
        self.assertEqual(publication.topic, topic)
        self.assertEqual(publication.payload, b"off")
        self.assertTrue(publication.retain)
        self.assertTrue(publication.duplicate)
        self.assertEqual(publication.packet_identifier, 7)
        self.assertEqual(mqtt.build_puback(7), b"\x40\x02\x00\x07")
        for packet in (
            inbound_publish(topic, b"off", qos=2),
            inbound_publish(topic, b"off", properties=b"\x01\x01"),
            inbound_publish(topic, b"x" * 65),
            inbound_publish(topic, b"", qos=0),
        ):
            with self.subTest(packet=packet):
                with self.assertRaises(mqtt.MqttControlCodecError):
                    mqtt.parse_inbound_publish(packet)

    def test_qos0_state_publish_has_no_packet_identifier(self) -> None:
        packet = mqtt.build_qos0_publish(
            "eight_sleep/pod/v1/control/availability",
            b"online",
            retain=True,
        )
        packet_type, flags, body = mqtt.base.split_complete_packet(packet)
        self.assertEqual((packet_type, flags), (3, 1))
        self.assertTrue(body.endswith(b"\x00online"))


class TransportTests(unittest.TestCase):
    def test_connect_discovery_subscribe_state_receive_and_ack(self) -> None:
        command_topic = (
            "eight_sleep/pod/v1/control/left/command/temperature"
        )
        fake = FakeSocket(
            (
                connack(),
                puback(1),
                suback(2, 1),
                inbound_publish(command_topic, b"80.0", identifier=19),
            )
        )
        client = transport.ControlMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: 100.0,
        )
        client.connect(
            PRIVATE_IPV4,
            1883,
            "eight_local_pod_control",
            "user",
            b"not-a-real-password",
            "eight_sleep/pod/v1/control/availability",
        )
        client.publish_retained("homeassistant/climate/pod/config", b"{}")
        client.subscribe((command_topic,))
        client.publish_state(
            "eight_sleep/pod/v1/control/availability",
            b"online",
            retain=True,
        )
        packet = client.receive(0.5)
        self.assertIsNotNone(packet)
        publication = mqtt.parse_inbound_publish(packet)
        client.acknowledge(publication.packet_identifier)
        self.assertEqual(fake.address, (PRIVATE_IPV4, 1883))
        self.assertEqual(
            [item[0] >> 4 for item in fake.sent],
            [1, 3, 8, 3, 4],
        )
        self.assertEqual(fake.sent[3][0] & 0x0F, 1)

    def test_timeout_and_protocol_error_abort_without_secret_detail(self) -> None:
        fake = FakeSocket((connack(),))
        client = transport.ControlMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: 100.0,
        )
        client.connect(
            PRIVATE_IPV4,
            1883,
            "eight_local_pod_control",
            "user",
            b"not-a-real-password",
            "eight_sleep/pod/v1/control/availability",
        )
        with self.assertRaises(transport.MqttControlTimeout) as caught:
            client.publish_retained(
                "homeassistant/climate/pod/config",
                b"{}",
            )
        self.assertNotIn("password", str(caught.exception))
        self.assertNotIn(PRIVATE_IPV4, str(caught.exception))
        self.assertFalse(client.connected)


if __name__ == "__main__":
    unittest.main()
