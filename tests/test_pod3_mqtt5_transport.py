#!/usr/bin/env python3
"""Host-only tests for the bounded publish-only MQTT transport."""

import importlib.util
import pathlib
import socket
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

SOURCE = SCRIPTS / "pod3_mqtt5_transport.py"
SPEC = importlib.util.spec_from_file_location("pod3_mqtt5_transport", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load MQTT transport")
TRANSPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TRANSPORT)
PRIVATE_TEST_IPV4 = ".".join(("10", "23", "45", "67"))


def connack(properties: bytes = b"") -> bytes:
    body = (
        b"\x00\x00"
        + TRANSPORT.mqtt.encode_variable_byte_integer(len(properties))
        + properties
    )
    return (
        b"\x20"
        + TRANSPORT.mqtt.encode_variable_byte_integer(len(body))
        + body
    )


class FakeSocket:
    def __init__(
        self,
        responses=(),
        fail_send_number=None,
        timeout_when_empty=False,
    ):
        self.responses = bytearray(b"".join(responses))
        self.fail_send_number = fail_send_number
        self.timeout_when_empty = timeout_when_empty
        self.send_count = 0
        self.sent = []
        self.timeouts = []
        self.connected_address = None
        self.closed = False
        self.shutdown_called = False

    def settimeout(self, value):
        self.timeouts.append(value)

    def connect(self, address):
        self.connected_address = address

    def sendall(self, payload):
        self.send_count += 1
        if self.fail_send_number == self.send_count:
            raise socket.timeout()
        self.sent.append(payload)

    def recv(self, byte_count):
        if not self.responses:
            if self.timeout_when_empty:
                raise socket.timeout()
            return b""
        chunk = bytes(self.responses[:byte_count])
        del self.responses[:byte_count]
        return chunk

    def shutdown(self, _how):
        self.shutdown_called = True

    def close(self):
        self.closed = True


class Factory:
    def __init__(self, fake):
        self.fake = fake
        self.calls = []

    def __call__(self, family, kind):
        self.calls.append((family, kind))
        return self.fake


class PacketReceiveTests(unittest.TestCase):
    def test_fragmented_packet_is_reassembled_with_deadline(self):
        fake = FakeSocket((b"\x20\x03\x00\x00\x00",))
        packet = TRANSPORT.receive_one_packet(fake, 20.0, lambda: 10.0)
        self.assertEqual(packet, b"\x20\x03\x00\x00\x00")
        self.assertTrue(all(timeout == 10.0 for timeout in fake.timeouts))

    def test_oversized_and_closed_transport_fail(self):
        oversized = FakeSocket((b"\x20\x80\x40",))
        with self.assertRaisesRegex(
            TRANSPORT.MqttTransportError,
            "exceeds local bound",
        ):
            TRANSPORT.receive_one_packet(
                oversized,
                20.0,
                lambda: 10.0,
            )

        closed = FakeSocket()
        with self.assertRaisesRegex(
            TRANSPORT.MqttTransportError,
            "closed",
        ):
            TRANSPORT.receive_one_packet(closed, 20.0, lambda: 10.0)


class PublishClientTests(unittest.TestCase):
    def make_client(self, fake):
        return TRANSPORT.PublishOnlyMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: 100.0,
        )

    def connect(self, client):
        client.connect(
            PRIVATE_TEST_IPV4,
            1883,
            "eight_sleep_test_telemetry",
            "telemetry-user",
            b"not-a-real-password",
            "eight_sleep/test/v1/availability/bridge",
        )

    def test_connect_and_publish_use_exact_response_sequence(self):
        fake = FakeSocket(
            (
                b"\x20\x03\x00\x00\x00",
                b"\x40\x02\x00\x01",
                b"\x40\x02\x00\x02",
            )
        )
        client = self.make_client(fake)
        self.connect(client)
        self.assertTrue(client.connected)
        self.assertEqual(fake.connected_address, (PRIVATE_TEST_IPV4, 1883))

        first_reason = client.publish(
            "eight_sleep/test/v1/availability/link",
            b"offline",
            True,
        )
        second_reason = client.publish(
            "eight_sleep/test/v1/status/link",
            b'{"state":"synchronizing"}',
            False,
        )
        self.assertEqual(first_reason, 0)
        self.assertEqual(second_reason, 0)
        self.assertEqual(len(fake.sent), 3)
        self.assertEqual(fake.sent[0][0], 0x10)
        self.assertEqual(fake.sent[1][0], 0x33)
        self.assertEqual(fake.sent[2][0], 0x32)

    def test_sent_callback_runs_after_send_and_before_puback_receive(self):
        fake = FakeSocket(
            (
                b"\x20\x03\x00\x00\x00",
                b"\x40\x02\x00\x01",
            )
        )
        clock = [100.0]
        client = TRANSPORT.PublishOnlyMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: clock[0],
        )
        self.connect(client)
        boundaries = []

        def sent(handoff_completed):
            boundaries.append(
                (
                    fake.send_count,
                    len(fake.responses),
                    fake.timeouts[-1],
                    handoff_completed,
                )
            )
            clock[0] += 2.0

        client.publish(
            "eight_sleep/test/v1/status/link",
            b"{}",
            False,
            on_sent=sent,
        )

        self.assertEqual(
            boundaries,
            [
                (
                    2,
                    4,
                    TRANSPORT.PUBLISH_HANDOFF_DEADLINE_SECONDS,
                    100.0,
                )
            ],
        )
        self.assertEqual(
            fake.timeouts[-1],
            TRANSPORT.PUBACK_DEADLINE_SECONDS - 2.0,
        )
        with self.assertRaises(TypeError):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
                on_sent=True,
            )

    def test_connack_keepalive_and_packet_maximum_are_enforced(self):
        properties = b"\x13\x00\x1e" + b"\x27\x00\x00\x00\x0a"
        fake = FakeSocket((connack(properties),))
        client = self.make_client(fake)
        self.connect(client)
        self.assertEqual(client.server_keep_alive_seconds, 30)

        with self.assertRaisesRegex(
            TRANSPORT.MqttTransportError,
            "broker maximum",
        ):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )
        self.assertEqual(len(fake.sent), 1)
        self.assertFalse(client.connected)
        self.assertIsNone(client.server_keep_alive_seconds)
        self.assertTrue(fake.closed)

    def test_incompatible_connack_aborts_before_connection_is_exposed(self):
        fake = FakeSocket((connack(b"\x24\x00"),))
        client = self.make_client(fake)
        with self.assertRaisesRegex(
            TRANSPORT.MqttTransportError,
            "CONNACK failed",
        ):
            self.connect(client)
        self.assertFalse(client.connected)
        self.assertTrue(fake.closed)

    def test_plain_transport_rejects_every_non_1883_port_before_socket(self):
        for port in (1, 1884, 8883, 65535, True):
            with self.subTest(port=port):
                fake = FakeSocket()
                factory = Factory(fake)
                client = TRANSPORT.PublishOnlyMqttClient(
                    socket_factory=factory,
                    monotonic=lambda: 100.0,
                )
                with self.assertRaisesRegex(ValueError, "port 1883"):
                    client.connect(
                        PRIVATE_TEST_IPV4,
                        port,
                        "eight_sleep_test_telemetry",
                        "telemetry-user",
                        b"not-a-real-password",
                        "eight_sleep/test/v1/availability/bridge",
                    )
                self.assertEqual(factory.calls, [])

    def test_unexpected_inbound_application_packet_aborts_connection(self):
        inbound_publish = b"\x30\x03\x00\x01x"
        fake = FakeSocket((b"\x20\x03\x00\x00\x00", inbound_publish))
        client = self.make_client(fake)
        self.connect(client)
        with self.assertRaisesRegex(
            TRANSPORT.MqttProtocolError,
            "protocol failed",
        ):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )
        self.assertFalse(client.connected)
        self.assertTrue(fake.closed)

    def test_protocol_and_transport_failures_are_distinguished(self):
        malformed = FakeSocket(
            (
                b"\x20\x03\x00\x00\x00",
                b"\x40\x80\x80\x80\x80\x01",
            )
        )
        client = self.make_client(malformed)
        self.connect(client)
        with self.assertRaises(TRANSPORT.MqttProtocolError):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )

        closed = FakeSocket((b"\x20\x03\x00\x00\x00",))
        client = self.make_client(closed)
        self.connect(client)
        with self.assertRaises(TRANSPORT.MqttConnectionLost):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )

    def test_puback_timeout_aborts_and_contains_no_secret_or_address(self):
        fake = FakeSocket(
            (b"\x20\x03\x00\x00\x00",),
            timeout_when_empty=True,
        )
        client = self.make_client(fake)
        self.connect(client)
        with self.assertRaises(TRANSPORT.MqttPubackTimeout) as raised:
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )
        message = str(raised.exception)
        self.assertNotIn("not-a-real-password", message)
        self.assertNotIn(PRIVATE_TEST_IPV4, message)
        self.assertFalse(client.connected)

    def test_publish_handoff_timeout_is_transport_loss(self):
        fake = FakeSocket(
            (b"\x20\x03\x00\x00\x00",),
            fail_send_number=2,
        )
        client = self.make_client(fake)
        self.connect(client)
        with self.assertRaises(
            TRANSPORT.MqttPublishHandoffTimeout
        ) as caught:
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )
        self.assertIsInstance(
            caught.exception,
            TRANSPORT.MqttConnectionLost,
        )
        self.assertNotIsInstance(
            caught.exception,
            TRANSPORT.MqttPubackTimeout,
        )
        self.assertEqual(
            fake.timeouts[-1],
            TRANSPORT.PUBLISH_HANDOFF_DEADLINE_SECONDS,
        )
        self.assertFalse(client.connected)

    def test_late_successful_handoff_return_is_rejected(self):
        clock = [100.0]

        class LateSuccessSocket(FakeSocket):
            def sendall(self, payload):
                super().sendall(payload)
                if self.send_count == 2:
                    clock[0] += (
                        TRANSPORT.PUBLISH_HANDOFF_DEADLINE_SECONDS
                        + 0.01
                    )

        fake = LateSuccessSocket(
            (
                b"\x20\x03\x00\x00\x00",
                b"\x40\x02\x00\x01",
            )
        )
        client = TRANSPORT.PublishOnlyMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: clock[0],
        )
        self.connect(client)
        callback_count = []

        with self.assertRaises(TRANSPORT.MqttPublishHandoffTimeout):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
                on_sent=lambda handoff_completed: callback_count.append(
                    handoff_completed
                ),
            )

        self.assertEqual(callback_count, [])
        self.assertFalse(client.connected)

    def test_late_successful_puback_return_is_rejected(self):
        clock = [100.0]

        class LatePubackSocket(FakeSocket):
            def recv(self, byte_count):
                chunk = super().recv(byte_count)
                if self.send_count == 2 and chunk:
                    clock[0] += (
                        TRANSPORT.PUBACK_DEADLINE_SECONDS + 0.01
                    )
                return chunk

        fake = LatePubackSocket(
            (
                b"\x20\x03\x00\x00\x00",
                b"\x40\x02\x00\x01",
            )
        )
        client = TRANSPORT.PublishOnlyMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: clock[0],
        )
        self.connect(client)

        with self.assertRaises(TRANSPORT.MqttPubackTimeout):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
            )

        self.assertFalse(client.connected)

    def test_one_handoff_timestamp_anchors_callback_and_puback_deadline(self):
        clock = [100.0]
        callback_timestamps = []

        class PausedAfterHandoffSocket(FakeSocket):
            def sendall(self, payload):
                super().sendall(payload)
                if self.send_count == 2:
                    clock[0] = 100.5

            def recv(self, byte_count):
                chunk = super().recv(byte_count)
                if self.send_count == 2 and chunk:
                    clock[0] = 105.4
                return chunk

        def sent(handoff_completed):
            callback_timestamps.append(handoff_completed)
            clock[0] = 102.5

        fake = PausedAfterHandoffSocket(
            (
                b"\x20\x03\x00\x00\x00",
                b"\x40\x02\x00\x01",
            )
        )
        client = TRANSPORT.PublishOnlyMqttClient(
            socket_factory=Factory(fake),
            monotonic=lambda: clock[0],
        )
        self.connect(client)

        with self.assertRaises(TRANSPORT.MqttPubackTimeout):
            client.publish(
                "eight_sleep/test/v1/status/link",
                b"{}",
                False,
                on_sent=sent,
            )

        self.assertEqual(callback_timestamps, [100.5])
        self.assertFalse(client.connected)

    def test_pingresp_timeout_is_transport_loss_not_puback_timeout(self):
        fake = FakeSocket(
            (b"\x20\x03\x00\x00\x00",),
            fail_send_number=2,
        )
        client = self.make_client(fake)
        self.connect(client)
        with self.assertRaises(TRANSPORT.MqttPingrespTimeout) as caught:
            client.ping()
        self.assertIsInstance(
            caught.exception,
            TRANSPORT.MqttConnectionLost,
        )
        self.assertNotIsInstance(
            caught.exception,
            TRANSPORT.MqttPubackTimeout,
        )
        self.assertFalse(client.connected)

    def test_connect_timeout_closes_partial_connection(self):
        fake = FakeSocket(fail_send_number=1)
        client = self.make_client(fake)
        with self.assertRaises(TRANSPORT.MqttConnectTimeout):
            self.connect(client)
        self.assertFalse(client.connected)
        self.assertTrue(fake.closed)

    def test_graceful_disconnect_sends_exact_packet_and_is_idempotent(self):
        fake = FakeSocket((b"\x20\x03\x00\x00\x00",))
        client = self.make_client(fake)
        self.connect(client)
        client.graceful_disconnect()
        client.graceful_disconnect()
        self.assertEqual(fake.sent[-1], b"\xe0\x00")
        self.assertTrue(fake.closed)
        self.assertFalse(client.connected)

    def test_ipv4_validation_is_numeric_canonical_and_dns_free(self):
        self.assertEqual(
            TRANSPORT.validate_numeric_ipv4(PRIVATE_TEST_IPV4),
            PRIVATE_TEST_IPV4,
        )
        for invalid in (
            "broker.local",
            "192.000.002.010",
            "192.0.2.999",
            "192.0.2.10",
            "8.8.8.8",
            "",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    TRANSPORT.validate_numeric_ipv4(invalid)


class CapabilityTests(unittest.TestCase):
    def test_source_has_no_subscription_uart_process_or_tls_surface(self):
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "subscribe",
            "SUBSCRIBE",
            "0x82",
            "os.write(",
            "termios",
            "ttymxc",
            "subprocess",
            "import ssl",
            "SSLContext",
            "create_connection",
            "getaddrinfo",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_source_has_fixed_complete_deadlines(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertIn("CONNECT_DEADLINE_SECONDS = 10.0", text)
        self.assertIn(
            "PUBLISH_HANDOFF_DEADLINE_SECONDS = 0.5",
            text,
        )
        self.assertIn("PUBACK_DEADLINE_SECONDS = 3.5", text)
        self.assertIn("socket.inet_pton", text)


if __name__ == "__main__":
    unittest.main()
