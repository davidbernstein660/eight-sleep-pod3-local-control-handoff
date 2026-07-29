#!/usr/bin/env python3
"""Host-only tests for the minimal publish-only MQTT 5 packet codec."""

import importlib.util
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "pod3_mqtt5_publish_only.py"
SPEC = importlib.util.spec_from_file_location("pod3_mqtt5_codec", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load MQTT 5 packet codec")
MQTT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MQTT)


class VariableIntegerTests(unittest.TestCase):
    def test_specification_boundary_encodings(self):
        examples = {
            0: "00",
            127: "7f",
            128: "8001",
            16383: "ff7f",
            16384: "808001",
            2097151: "ffff7f",
            2097152: "80808001",
            268435455: "ffffff7f",
        }
        for value, expected_hex in examples.items():
            with self.subTest(value=value):
                encoded = MQTT.encode_variable_byte_integer(value)
                self.assertEqual(encoded.hex(), expected_hex)
                self.assertEqual(
                    MQTT.decode_variable_byte_integer(encoded),
                    (value, len(encoded)),
                )

    def test_nonminimal_truncated_and_oversized_encodings_fail(self):
        for raw in (
            b"\x80\x00",
            b"\x80",
            b"\xff\xff\xff\xff\x01",
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(MQTT.MqttCodecError):
                    MQTT.decode_variable_byte_integer(raw)

    def test_out_of_range_encode_fails(self):
        for value in (-1, MQTT.MAX_VARIABLE_BYTE_INTEGER + 1, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    MQTT.encode_variable_byte_integer(value)


class OutboundPacketTests(unittest.TestCase):
    def test_connect_is_mqtt5_clean_start_with_qos1_retained_will(self):
        packet = MQTT.build_connect(
            "eight_sleep_pod3_local_01_telemetry",
            "pod3-telemetry",
            b"example-secret-not-for-git",
            "eight_sleep/pod3_local_01/v1/availability/bridge",
        )
        packet_type, flags, body = MQTT.split_complete_packet(packet)
        self.assertEqual((packet_type, flags), (1, 0))
        self.assertTrue(body.startswith(b"\x00\x04MQTT\x05\xee\x00\x3c"))
        self.assertIn(b"\x11\x00\x00\x00\x00", body)
        self.assertIn(
            b"eight_sleep/pod3_local_01/v1/availability/bridge",
            body,
        )
        self.assertIn(b"offline", body)

    def test_connect_has_zero_session_expiry_and_zero_will_delay(self):
        packet = MQTT.build_connect(
            "client",
            "user",
            b"password",
            "base/availability/bridge",
            keep_alive_seconds=30,
        )
        _, _, body = MQTT.split_complete_packet(packet)
        protocol_prefix = b"\x00\x04MQTT\x05\xee\x00\x1e"
        self.assertTrue(body.startswith(protocol_prefix))
        remainder = body[len(protocol_prefix) :]
        self.assertTrue(remainder.startswith(b"\x05\x11\x00\x00\x00\x00"))
        # Client ID follows CONNECT properties; its next byte is the
        # zero-length Will Properties field.
        client_marker = b"\x00\x06client"
        client_offset = remainder.index(client_marker)
        self.assertEqual(
            remainder[client_offset + len(client_marker)],
            0,
        )

    def test_qos1_publish_flags_topic_identifier_and_properties(self):
        packet = MQTT.build_qos1_publish(
            "eight_sleep/pod/v1/status/link",
            b'{"state":"healthy"}',
            packet_identifier=0x1234,
            retain=False,
        )
        packet_type, flags, body = MQTT.split_complete_packet(packet)
        self.assertEqual((packet_type, flags), (3, 2))
        topic = b"eight_sleep/pod/v1/status/link"
        self.assertTrue(
            body.startswith(
                len(topic).to_bytes(2, "big")
                + topic
                + b"\x12\x34\x00"
            )
        )
        self.assertTrue(body.endswith(b'{"state":"healthy"}'))

        retained = MQTT.build_qos1_publish(
            "eight_sleep/pod/v1/availability/link",
            b"offline",
            packet_identifier=1,
            retain=True,
        )
        self.assertEqual(MQTT.split_complete_packet(retained)[:2], (3, 3))

    def test_publish_rejects_wildcards_empty_payload_and_bad_identifier(self):
        for topic, payload, packet_id in (
            ("base/+", b"x", 1),
            ("base/#", b"x", 1),
            ("base/status", b"", 1),
            ("base/status", b"x", 0),
        ):
            with self.subTest(
                topic=topic,
                payload=payload,
                packet_id=packet_id,
            ):
                with self.assertRaises(ValueError):
                    MQTT.build_qos1_publish(
                        topic,
                        payload,
                        packet_id,
                        False,
                    )

    def test_ping_and_disconnect_are_exact_minimal_packets(self):
        self.assertEqual(MQTT.build_pingreq(), b"\xc0\x00")
        self.assertEqual(MQTT.build_disconnect(), b"\xe0\x00")


class InboundPacketTests(unittest.TestCase):
    def test_connack_requires_success_clean_session_and_exact_length(self):
        MQTT.parse_connack(b"\x20\x03\x00\x00\x00")
        for packet in (
            b"\x20\x03\x01\x00\x00",
            b"\x20\x03\x00\x87\x00",
            b"\x21\x03\x00\x00\x00",
            b"\x20\x04\x00\x00\x00",
        ):
            with self.subTest(packet=packet):
                with self.assertRaises(MQTT.MqttCodecError):
                    MQTT.parse_connack(packet)

    def test_puback_accepts_minimal_and_no_subscriber_success(self):
        self.assertEqual(
            MQTT.parse_puback(b"\x40\x02\x12\x34", 0x1234),
            MQTT.REASON_SUCCESS,
        )
        self.assertEqual(
            MQTT.parse_puback(b"\x40\x03\x12\x34\x10", 0x1234),
            MQTT.REASON_NO_MATCHING_SUBSCRIBERS,
        )
        self.assertEqual(
            MQTT.parse_puback(b"\x40\x04\x12\x34\x00\x00", 0x1234),
            MQTT.REASON_SUCCESS,
        )

    def test_puback_rejects_mismatch_failure_and_bad_properties(self):
        for packet in (
            b"\x40\x02\x12\x35",
            b"\x40\x03\x12\x34\x80",
            b"\x40\x05\x12\x34\x10\x02\x1f",
        ):
            with self.subTest(packet=packet):
                with self.assertRaises(MQTT.MqttCodecError):
                    MQTT.parse_puback(packet, 0x1234)

    def test_pingresp_and_server_disconnect_are_bounded(self):
        MQTT.parse_pingresp(b"\xd0\x00")
        self.assertEqual(
            MQTT.parse_server_disconnect(b"\xe0\x00"),
            MQTT.REASON_SUCCESS,
        )
        self.assertEqual(MQTT.parse_server_disconnect(b"\xe0\x01\x8e"), 0x8E)
        with self.assertRaises(MQTT.MqttCodecError):
            MQTT.parse_pingresp(b"\xd0\x01\x00")


class CapabilityTests(unittest.TestCase):
    def test_codec_source_has_no_runtime_or_inbound_application_surface(self):
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "import socket",
            "socket.",
            "import ssl",
            "import subprocess",
            "os.write(",
            "termios",
            "ttymxc",
            "build_sub",
            "PACKET_TYPE_SUB",
            "0x82",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_codec_source_has_no_unavailable_dataclasses_module(self):
        self.assertNotIn(
            "dataclasses",
            SOURCE.read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
