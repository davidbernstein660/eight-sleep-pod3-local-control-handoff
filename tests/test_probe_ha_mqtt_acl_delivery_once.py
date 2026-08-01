#!/usr/bin/env python3
"""Tests for the one-use HA Mosquitto ACL delivery probe."""

from __future__ import annotations

import ast
import pathlib
import socket
import sys
import threading
import time
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import probe_ha_mqtt_acl_delivery_once as probe  # noqa: E402


NONCE = "0123456789abcdef"


class FakeClient:
    def __init__(self, inventory, publications=None):
        self.inventory = inventory
        self.publications = list(
            self.allowed_publications()
            if publications is None
            else publications
        )
        self.published = []
        self.subscribed = None
        self.connected = None
        self.graceful = False
        self.aborted = False

    def allowed_publications(self):
        return [
            probe.ReceivedPublish(
                topic,
                probe.expected_read_payload(NONCE, index),
                False,
            )
            for index, topic in enumerate(self.inventory.read_topics)
        ] + [None]

    def connect(self, host, password, client_id):
        self.connected = (host, password, client_id)

    def subscribe(self, topics):
        self.subscribed = topics
        return (0x01,) * 4 + (0x87,) * 23

    def publish_nonretained(self, topic, payload):
        self.published.append((topic, payload, False))

    def receive(self, _timeout):
        return self.publications.pop(0) if self.publications else None

    def graceful_disconnect(self):
        self.graceful = True

    def abort(self):
        self.aborted = True


class ConnectedSocket:
    """Make one socketpair endpoint look like an unconnected TCP socket."""

    def __init__(self, connection):
        self.connection = connection
        self.address = None

    def connect(self, address):
        self.address = address

    def __getattr__(self, name):
        return getattr(self.connection, name)


class AclDeliveryProbeTests(unittest.TestCase):
    def setUp(self):
        self.inventory = probe.load_inventory()

    def test_inventory_is_exact_and_all_outbound_probes_are_nonretained(self):
        client = FakeClient(self.inventory)
        result = probe.exercise_acl(client, self.inventory, NONCE)
        self.assertEqual(
            client.subscribed,
            self.inventory.read_topics + self.inventory.write_topics,
        )
        self.assertEqual(len(client.published), 27)
        self.assertTrue(all(not retained for _t, _p, retained in client.published))
        barrier_topic = probe.contract.topic_map(probe.NODE_ID)["availability"]
        self.assertEqual(
            [topic for topic, _payload, _retain in client.published[:22]],
            [
                topic
                for topic in self.inventory.write_topics
                if topic != barrier_topic
            ],
        )
        self.assertEqual(
            {topic for topic, _payload, _retain in client.published[22:26]},
            set(self.inventory.read_topics),
        )
        self.assertEqual(
            client.published[26],
            (
                probe.contract.topic_map(probe.NODE_ID)["availability"],
                probe.write_barrier_payload(NONCE),
                False,
            ),
        )
        discovery = {
            topic
            for topic, role in self.inventory.write_entries
            if role == "discovery"
        }
        self.assertEqual(
            {
                topic
                for topic, payload, _retain in client.published
                if payload == b""
            },
            discovery,
        )
        self.assertEqual(
            (
                result.allowed_reads,
                result.denied_reads,
                result.allowed_writes,
                result.denied_writes,
            ),
            (4, 0, 23, 4),
        )

    def test_wire_packets_have_no_will_or_retained_publish_path(self):
        connect = probe.build_connect_no_will(
            "eight_local_pod3_acl_probe_" + NONCE,
            b"synthetic-keepass-password-123",
        )
        packet_type, flags, body = probe.mqtt.base.split_complete_packet(
            connect
        )
        self.assertEqual((packet_type, flags), (1, 0))
        self.assertTrue(body.startswith(b"\x00\x04MQTT\x05\xc2"))
        self.assertNotIn(b"offline", body)

        publish = probe.build_nonretained_publish(
            self.inventory.write_topics[-1],
            b"",
        )
        self.assertEqual(
            probe.mqtt.base.split_complete_packet(publish)[:2],
            (3, 0),
        )
        parsed, identifier = probe.parse_publish(publish)
        self.assertEqual(parsed.payload, b"")
        self.assertFalse(parsed.retain)
        self.assertIsNone(identifier)

    def test_subscribe_carries_exact_options_and_accepts_denied_reasons(self):
        topics = self.inventory.read_topics + self.inventory.write_topics
        packet = probe.build_subscribe(1, topics)
        packet_type, flags, body = probe.mqtt.base.split_complete_packet(
            packet
        )
        self.assertEqual((packet_type, flags), (8, 2))
        self.assertEqual(body[:3], b"\x00\x01\x00")
        offset = 3
        decoded = []
        while offset < len(body):
            length = int.from_bytes(body[offset:offset + 2], "big")
            offset += 2
            decoded.append(
                body[offset:offset + length].decode("utf-8")
            )
            offset += length
            self.assertEqual(body[offset], 0x0D)
            offset += 1
        self.assertEqual(tuple(decoded), topics)

        reasons = (0x01,) * 4 + (0x87,) * 23
        suback_body = b"\x00\x01\x00" + bytes(reasons)
        suback = (
            b"\x90"
            + probe.mqtt.base.encode_variable_byte_integer(
                len(suback_body)
            )
            + suback_body
        )
        self.assertEqual(probe.parse_suback(suback, 1, 27), reasons)

    def test_real_client_wire_round_trip_uses_delivery_attestation(self):
        client_end, broker_end = socket.socketpair()
        wrapped = ConnectedSocket(client_end)
        errors = []
        received_topics = []

        def server():
            try:
                broker_end.settimeout(2.0)
                connect = probe.base_transport.receive_one_packet(
                    broker_end, time.monotonic() + 2.0
                )
                _kind, _flags, body = probe.mqtt.base.split_complete_packet(
                    connect
                )
                self.assertEqual(body[7], 0xC2)
                broker_end.sendall(b"\x20\x03\x00\x00\x00")

                subscribe = probe.base_transport.receive_one_packet(
                    broker_end, time.monotonic() + 2.0
                )
                self.assertEqual(
                    probe.mqtt.base.split_complete_packet(subscribe)[:2],
                    (8, 2),
                )
                reasons = (0x01,) * 4 + (0x87,) * 23
                suback_body = b"\x00\x01\x00" + bytes(reasons)
                broker_end.sendall(
                    b"\x90"
                    + probe.mqtt.base.encode_variable_byte_integer(
                        len(suback_body)
                    )
                    + suback_body
                )

                nonce = None
                for _index in range(27):
                    raw = probe.base_transport.receive_one_packet(
                        broker_end, time.monotonic() + 2.0
                    )
                    publication, identifier = probe.parse_publish(raw)
                    self.assertIsNone(identifier)
                    self.assertFalse(publication.retain)
                    received_topics.append(publication.topic)
                    if publication.payload and nonce is None:
                        nonce = publication.payload.decode().split(":")[1]
                self.assertEqual(nonce, NONCE)

                for index, topic in enumerate(self.inventory.read_topics):
                    broker_end.sendall(
                        probe.build_nonretained_publish(
                            topic,
                            probe.expected_read_payload(NONCE, index),
                        )
                    )
                disconnect = probe.base_transport.receive_one_packet(
                    broker_end, time.monotonic() + 2.0
                )
                self.assertEqual(
                    probe.mqtt.base.split_complete_packet(disconnect)[:2],
                    (14, 0),
                )
            except BaseException as error:  # test thread must report failures
                errors.append(error)
            finally:
                broker_end.close()

        worker = threading.Thread(target=server)
        worker.start()
        client = probe.AclProbeClient(
            socket_factory=lambda _family, _kind: wrapped
        )
        try:
            client.connect(
                "192.168.37.2",
                b"synthetic-keepass-password-123",
                "eight_local_pod3_acl_probe_" + NONCE,
            )
            with mock.patch.object(probe, "QUIET_SECONDS", 0.01):
                result = probe.exercise_acl(
                    client, self.inventory, NONCE
                )
            client.graceful_disconnect()
        finally:
            client.abort()
            worker.join(timeout=3.0)
        self.assertFalse(worker.is_alive())
        if errors:
            raise errors[0]
        self.assertEqual(result.allowed_reads, 4)
        self.assertEqual(
            set(received_topics),
            set(self.inventory.read_topics)
            | set(self.inventory.write_topics),
        )

    def test_denied_read_delivery_and_retained_delivery_fail(self):
        denied = probe.ReceivedPublish(
            self.inventory.write_topics[0],
            b"not-disclosed",
            False,
        )
        retained = probe.ReceivedPublish(
            self.inventory.read_topics[0],
            probe.expected_read_payload(NONCE, 0),
            True,
        )
        for publication, reason in (
            (denied, "read-unexpected"),
            (retained, "read-retained"),
        ):
            with self.subTest(reason=reason):
                client = FakeClient(self.inventory, [publication])
                with self.assertRaisesRegex(
                    probe.AclProbeError, "HA MQTT ACL probe failed"
                ) as caught:
                    probe.exercise_acl(client, self.inventory, NONCE)
                self.assertEqual(caught.exception.reason, reason)

    def test_missing_or_false_independent_attestation_cannot_pass(self):
        good = FakeClient(self.inventory).allowed_publications()[:3]
        false_attestation = probe.ReceivedPublish(
            self.inventory.read_topics[3],
            probe._prefix(NONCE) + b":R:03:W22-X01-R0",
            False,
        )
        client = FakeClient(self.inventory, good + [false_attestation])
        with self.assertRaises(probe.AclProbeError) as caught:
            probe.exercise_acl(client, self.inventory, NONCE)
        self.assertEqual(caught.exception.reason, "read-payload")

    def test_allowed_write_barrier_follows_all_denied_write_attempts(self):
        client = FakeClient(self.inventory)
        probe.exercise_acl(client, self.inventory, NONCE)
        barrier_topic = probe.contract.topic_map(probe.NODE_ID)["availability"]

        self.assertNotIn(
            barrier_topic,
            [topic for topic, _payload, _retained in client.published[:26]],
        )
        self.assertEqual(
            [
                topic
                for topic, _payload, _retained in client.published[22:26]
            ],
            list(self.inventory.read_topics),
        )
        self.assertEqual(
            client.published[26],
            (
                barrier_topic,
                b"P3ACL2:" + NONCE.encode("ascii") + b":B:W23-A04",
                False,
            ),
        )

    def test_failure_reasons_distinguish_timeout_and_delivery_shape(self):
        cases = (
            (
                probe.ReceivedPublish(
                    self.inventory.read_topics[0],
                    probe.expected_read_payload(NONCE, 0),
                    False,
                ),
                probe.ReceivedPublish(
                    self.inventory.read_topics[0],
                    probe.expected_read_payload(NONCE, 0),
                    False,
                ),
                "read-duplicate",
            ),
            (
                probe.ReceivedPublish(
                    self.inventory.read_topics[0],
                    b"wrong",
                    False,
                ),
                None,
                "read-payload",
            ),
        )
        for first, second, reason in cases:
            with self.subTest(reason=reason):
                publications = [first]
                if second is not None:
                    publications.append(second)
                client = FakeClient(self.inventory, publications)
                with self.assertRaises(probe.AclProbeError) as caught:
                    probe.exercise_acl(client, self.inventory, NONCE)
                self.assertEqual(caught.exception.reason, reason)

        client = FakeClient(self.inventory, [])
        ticks = iter((0.0, 31.0))
        with self.assertRaises(probe.AclProbeError) as caught:
            probe.exercise_acl(
                client,
                self.inventory,
                NONCE,
                monotonic=lambda: next(ticks),
            )
        self.assertEqual(caught.exception.reason, "read-timeout")

    def test_argument_gate_precedes_prompt_manifest_and_network(self):
        calls = []

        def forbidden_prompt(_message):
            calls.append("prompt")
            raise AssertionError

        def forbidden_client():
            calls.append("client")
            raise AssertionError

        output = []
        result = probe.main(
            ["probe"],
            prompt=forbidden_prompt,
            client_factory=forbidden_client,
            output=output.append,
        )
        self.assertEqual(result, 64)
        self.assertEqual(calls, [])
        self.assertEqual(
            output,
            [
                "HA_MQTT_ACL_PROBE_STATUS=failed",
                "HA_MQTT_ACL_PROBE_REASON=arguments",
            ],
        )

    def test_failure_output_uses_only_fixed_identity_free_reasons(self):
        reasons = (
            "boundary",
            "broker",
            "input",
            "manifest",
            "read-duplicate",
            "read-payload",
            "read-quiet",
            "read-retained",
            "read-timeout",
            "read-unexpected",
            "subscribe-timeout",
            "subscription",
        )
        for reason in reasons:
            with self.subTest(reason=reason):
                probe.AclProbeError(reason)
                output = []
                self.assertEqual(probe._emit_failure(reason, output.append), 1)
                self.assertEqual(
                    output,
                    [
                        "HA_MQTT_ACL_PROBE_STATUS=failed",
                        "HA_MQTT_ACL_PROBE_REASON=" + reason,
                    ],
                )
        with self.assertRaises(ValueError):
            probe.AclProbeError("topic-or-payload-derived-value")

    def test_success_output_is_fixed_and_contains_no_inputs_or_nonce(self):
        client = FakeClient(self.inventory)
        prompts = iter(
            (
                "192.168.37.2",
                "synthetic-keepass-password-123",
                "synthetic-keepass-password-123",
            )
        )
        output = []
        result = probe.main(
            ["probe", probe.EXECUTE_TOKEN],
            prompt=lambda _message: next(prompts),
            client_factory=lambda: client,
            nonce_factory=lambda _count: NONCE,
            output=output.append,
        )
        self.assertEqual(result, 0)
        self.assertTrue(client.graceful)
        rendered = "\n".join(output)
        self.assertNotIn("192.168", rendered)
        self.assertNotIn("synthetic", rendered)
        self.assertNotIn(NONCE, rendered)
        self.assertEqual(
            output,
            [
                "HA_MQTT_ACL_PROBE_ALLOWED_READ_DELIVERED=4",
                "HA_MQTT_ACL_PROBE_DENIED_READ_DELIVERED=0",
                "HA_MQTT_ACL_PROBE_ALLOWED_WRITE_ATTESTED=23",
                "HA_MQTT_ACL_PROBE_DENIED_WRITE_ATTESTED=4",
                "HA_MQTT_ACL_PROBE_RETAINED_DELIVERED=0",
                "HA_MQTT_ACL_PROBE_STATUS=pass",
            ],
        )

    def test_hidden_input_bounds_match_commissioning_contract(self):
        cases = (
            ("short", "short"),
            ("x" * 20, "y" * 20),
            ("x" * 129, "x" * 129),
            ("x" * 19 + "\n", "x" * 19 + "\n"),
            ("€" * 128, "€" * 128),
        )
        for password, confirmation in cases:
            with self.subTest(length=len(password)):
                prompts = iter(
                    ("192.168.37.2", password, confirmation)
                )
                with self.assertRaises(probe.AclProbeError) as caught:
                    probe._hidden_inputs(lambda _message: next(prompts))
                self.assertEqual(caught.exception.reason, "input")

    def test_source_is_python39_and_has_no_file_or_retained_write_path(self):
        source_path = SCRIPTS / "probe_ha_mqtt_acl_delivery_once.py"
        source = source_path.read_text(encoding="utf-8")
        ast.parse(source, filename=str(source_path), feature_version=(3, 9))
        self.assertIn("from __future__ import annotations", source)
        self.assertNotIn("publish_retained", source)
        self.assertNotIn("credentials.json", source)
        self.assertNotIn("config.json", source)
        self.assertNotIn("open(", source)
        self.assertNotIn("write_text", source)
        self.assertNotIn("write_bytes", source)
        self.assertIn("build_connect_no_will", source)


if __name__ == "__main__":
    unittest.main()
