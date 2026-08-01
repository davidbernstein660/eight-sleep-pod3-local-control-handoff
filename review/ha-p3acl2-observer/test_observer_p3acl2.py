from __future__ import annotations

import contextlib
import importlib.util
import io
import pathlib
import resource
import stat
import tempfile
import unittest
from unittest import mock


SOURCE = pathlib.Path(__file__).with_name("observer_p3acl2.py")
SPEC = importlib.util.spec_from_file_location("observer_p3acl2", SOURCE)
assert SPEC is not None and SPEC.loader is not None
observer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(observer)

NONCE = "0123456789abcdef"
READ_TOPICS = tuple(f"synthetic/read/{index}" for index in range(4))
WRITE_TOPICS = tuple(f"synthetic/write/{index}" for index in range(23))


def ordinary_payload(index: int) -> bytes:
    if index in observer.DISCOVERY_WRITE_INDICES:
        return b""
    return (
        b"P3ACL2:"
        + NONCE.encode("ascii")
        + b":W:"
        + f"{index:02d}".encode("ascii")
    )


def barrier_payload() -> bytes:
    return b"P3ACL2:" + NONCE.encode("ascii") + b":B:W23-A04"


def new_protocol():
    disposition = observer.ObserverDisposition()
    protocol = observer.P3Acl2Protocol(
        disposition,
        READ_TOPICS,
        WRITE_TOPICS,
    )
    return disposition, protocol


def deliver_ordinary(protocol, *, skip: frozenset[int] = frozenset()) -> None:
    for index in range(1, 23):
        if index not in skip:
            protocol.observe(
                (
                    WRITE_TOPICS[index],
                    ordinary_payload(index),
                    False,
                )
            )


def deliver_barrier(protocol) -> None:
    protocol.observe(
        (
            WRITE_TOPICS[observer.BARRIER_WRITE_INDEX],
            barrier_payload(),
            False,
        )
    )


class FakePublisher:
    def __init__(self, fail_after: int | None = None) -> None:
        self.published: list[tuple[str, bytes]] = []
        self.fail_after = fail_after

    def publish(self, topic: str, payload: bytes) -> None:
        if self.fail_after is not None and len(self.published) >= self.fail_after:
            raise observer.ObserverFailure("broker")
        self.published.append((topic, payload))


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class DeadlineClient:
    def __init__(self, clock: FakeClock, publication) -> None:
        self.clock = clock
        self.publication = publication
        self.waits: list[float] = []
        self.keepalives = 0

    def receive(self, timeout: float):
        self.waits.append(timeout)
        if self.publication is not None:
            publication = self.publication
            self.publication = None
            self.clock.now += 0.01
            return publication
        self.clock.now += timeout
        return None

    def keepalive(self) -> None:
        self.keepalives += 1


class P3Acl2ObserverTests(unittest.TestCase):
    def assert_delivery_replaces_arming(
        self,
        publication,
        *,
        expected_reason: str,
    ):
        disposition, protocol = new_protocol()
        clock = FakeClock()
        client = DeadlineClient(clock, publication)

        observer._collect_inbound(
            client,
            protocol,
            monotonic=clock,
            arming_timeout=900.0,
            active_timeout=4.0,
            quiet_seconds=0.5,
        )

        self.assertTrue(protocol.run_started)
        self.assertEqual(disposition.reason, expected_reason)
        self.assertLess(clock.now, 5.0)
        self.assertLess(sum(client.waits), 10.0)
        return disposition

    def test_invalid_execution_token_has_zero_boundary_side_effects(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            disposition_path = pathlib.Path(directory) / "disposition"
            with (
                mock.patch.object(observer.resource, "setrlimit") as setrlimit,
                mock.patch.object(observer.resource, "getrlimit") as getrlimit,
                mock.patch.object(observer.os, "geteuid") as geteuid,
                mock.patch.object(
                    observer, "_atomic_retain_disposition"
                ) as persist,
                mock.patch.object(
                    observer, "_require_root_only_regular"
                ) as file_read,
                mock.patch.object(
                    observer, "_run_observer_session"
                ) as session,
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                result = observer.main(
                    [observer.sys.argv[0], "--invalid-token"],
                    disposition_path=disposition_path,
                )

            self.assertEqual(result, 64)
            self.assertEqual(output.getvalue(), "")
            setrlimit.assert_not_called()
            getrlimit.assert_not_called()
            geteuid.assert_not_called()
            persist.assert_not_called()
            file_read.assert_not_called()
            session.assert_not_called()
            self.assertFalse(disposition_path.exists())

    def test_authorized_run_prearms_before_network_and_replaces_stale_pass(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            disposition_path = pathlib.Path(directory) / "disposition"
            stale = observer.ObserverDisposition()
            stale.nonce_learned = True
            stale.write_barrier_delivered = True
            stale.allowed_write_delivered = 23
            stale.empty_discovery_delivered = 8
            stale.reversed_published = 23
            stale.allowed_read_published = 4
            stale.succeed()
            disposition_path.write_text(
                "\n".join(stale.lines()) + "\n",
                encoding="ascii",
            )
            disposition_path.chmod(0o600)
            self.assertIn(
                "HA_MQTT_ACL_OBSERVER_STATUS=pass",
                disposition_path.read_text(encoding="ascii"),
            )

            events = []

            def persist(disposition, path):
                events.append("persist")
                path.write_text(
                    "\n".join(disposition.lines()) + "\n",
                    encoding="ascii",
                )
                path.chmod(0o600)

            def session(_disposition):
                events.append("session")
                prearmed = disposition_path.read_text(encoding="ascii")
                self.assertEqual(len(prearmed.splitlines()), 10)
                self.assertIn(
                    "HA_MQTT_ACL_OBSERVER_STATUS=failed",
                    prearmed,
                )
                self.assertIn(
                    "HA_MQTT_ACL_OBSERVER_REASON=boundary",
                    prearmed,
                )
                self.assertNotIn(
                    "HA_MQTT_ACL_OBSERVER_STATUS=pass",
                    prearmed,
                )
                raise observer.ObserverFailure("broker")

            def set_core(*_args):
                events.append("core-set")

            def get_core(*_args):
                events.append("core-get")
                return (0, 0)

            def get_euid():
                events.append("euid")
                return 0

            with (
                mock.patch.object(
                    observer.resource,
                    "setrlimit",
                    side_effect=set_core,
                ),
                mock.patch.object(
                    observer.resource,
                    "getrlimit",
                    side_effect=get_core,
                ),
                mock.patch.object(
                    observer.os,
                    "geteuid",
                    side_effect=get_euid,
                ),
                mock.patch.object(
                    observer,
                    "_atomic_retain_disposition",
                    side_effect=persist,
                ),
                mock.patch.object(
                    observer,
                    "_run_observer_session",
                    side_effect=session,
                ),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                result = observer.main(
                    [observer.sys.argv[0], observer.EXECUTE_TOKEN],
                    disposition_path=disposition_path,
                )

            self.assertEqual(result, 1)
            first_persist = events.index("persist")
            session_index = events.index("session")
            last_persist = len(events) - 1 - events[::-1].index("persist")
            self.assertEqual(events[:3], ["core-set", "core-get", "euid"])
            self.assertEqual(events.count("persist"), 2)
            self.assertLess(first_persist, session_index)
            self.assertLess(session_index, last_persist)
            final = disposition_path.read_text(encoding="ascii")
            self.assertIn("HA_MQTT_ACL_OBSERVER_REASON=broker", final)
            self.assertEqual(len(final.splitlines()), 10)
            self.assertEqual(len(output.getvalue().splitlines()), 10)

    def test_non_root_authorized_run_cannot_persist_or_start_network(
        self,
    ) -> None:
        with (
            mock.patch.object(observer.resource, "setrlimit"),
            mock.patch.object(
                observer.resource,
                "getrlimit",
                return_value=(0, 0),
            ),
            mock.patch.object(observer.os, "geteuid", return_value=1000),
            mock.patch.object(
                observer, "_atomic_retain_disposition"
            ) as persist,
            mock.patch.object(
                observer, "_run_observer_session"
            ) as session,
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            result = observer.main(
                [observer.sys.argv[0], observer.EXECUTE_TOKEN]
            )

        self.assertEqual(result, 1)
        persist.assert_not_called()
        session.assert_not_called()
        self.assertEqual(len(output.getvalue().splitlines()), 10)
        self.assertIn(
            "HA_MQTT_ACL_OBSERVER_REASON=boundary",
            output.getvalue(),
        )

    def test_first_valid_ordinary_message_replaces_arming_with_active_deadline(
        self,
    ) -> None:
        disposition, protocol = new_protocol()
        clock = FakeClock()
        client = DeadlineClient(
            clock,
            (
                WRITE_TOPICS[1],
                ordinary_payload(1),
                False,
            ),
        )

        observer._collect_inbound(
            client,
            protocol,
            monotonic=clock,
            arming_timeout=900.0,
            active_timeout=4.0,
            quiet_seconds=0.5,
        )

        self.assertTrue(protocol.run_started)
        self.assertTrue(disposition.nonce_learned)
        self.assertFalse(disposition.write_barrier_delivered)
        self.assertEqual(disposition.allowed_write_delivered, 1)
        self.assertEqual(disposition.reason, "missing")
        self.assertLess(clock.now, 5.0)
        self.assertLess(sum(client.waits), 10.0)

    def test_denied_write_delivery_replaces_arming_with_active_deadline(
        self,
    ) -> None:
        disposition = self.assert_delivery_replaces_arming(
            (
                READ_TOPICS[0],
                b"P3ACL2:" + NONCE.encode("ascii") + b":X:00",
                False,
            ),
            expected_reason="unexpected",
        )

        self.assertEqual(disposition.denied_write_delivered, 1)
        self.assertEqual(disposition.allowed_write_delivered, 0)

    def test_malformed_allowed_write_replaces_arming_with_active_deadline(
        self,
    ) -> None:
        disposition = self.assert_delivery_replaces_arming(
            (WRITE_TOPICS[1], b"malformed", False),
            expected_reason="malformed",
        )

        self.assertEqual(disposition.allowed_write_delivered, 1)
        self.assertFalse(disposition.nonce_learned)

    def test_retained_delivery_replaces_arming_with_active_deadline(
        self,
    ) -> None:
        disposition = self.assert_delivery_replaces_arming(
            (
                WRITE_TOPICS[1],
                ordinary_payload(1),
                True,
            ),
            expected_reason="retained",
        )

        self.assertEqual(disposition.retained_delivered, 1)
        self.assertEqual(disposition.allowed_write_delivered, 1)

    def test_empty_discovery_delivery_replaces_arming_with_active_deadline(
        self,
    ) -> None:
        disposition = self.assert_delivery_replaces_arming(
            (
                WRITE_TOPICS[min(observer.DISCOVERY_WRITE_INDICES)],
                b"",
                False,
            ),
            expected_reason="missing",
        )

        self.assertEqual(disposition.allowed_write_delivered, 1)
        self.assertEqual(disposition.empty_discovery_delivered, 1)
        self.assertFalse(disposition.nonce_learned)

    def test_root_only_input_reader_rejects_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            target = root / "input"
            target.write_bytes(b"synthetic")
            target.chmod(0o600)
            link = root / "link"
            link.symlink_to(target)

            with self.assertRaises(observer.ObserverFailure) as caught:
                observer._require_root_only_regular(link)
            self.assertEqual(caught.exception.reason, "boundary")

    def test_complete_barrier_sequence_waits_for_quiet_then_reports_all_fields(
        self,
    ) -> None:
        disposition, protocol = new_protocol()
        deliver_ordinary(protocol)

        self.assertFalse(protocol.can_publish_responses)
        deliver_barrier(protocol)
        self.assertTrue(disposition.write_barrier_delivered)
        self.assertFalse(protocol.can_publish_responses)

        protocol.finish_inbound(timed_out=False)
        self.assertTrue(protocol.can_publish_responses)

        client = FakePublisher()
        observer._send_responses(client, protocol)
        protocol.finish_success()

        self.assertEqual(len(client.published), 27)
        self.assertEqual(
            [topic for topic, _payload in client.published[:23]],
            list(WRITE_TOPICS),
        )
        self.assertEqual(
            [topic for topic, _payload in client.published[23:]],
            list(READ_TOPICS),
        )
        self.assertEqual(
            {
                index
                for index, (_topic, payload) in enumerate(
                    client.published[:23]
                )
                if payload == b""
            },
            set(observer.DISCOVERY_WRITE_INDICES),
        )
        self.assertEqual(
            (
                disposition.nonce_learned,
                disposition.write_barrier_delivered,
                disposition.allowed_write_delivered,
                disposition.denied_write_delivered,
                disposition.retained_delivered,
                disposition.empty_discovery_delivered,
                disposition.reversed_published,
                disposition.allowed_read_published,
                disposition.status,
                disposition.reason,
            ),
            (True, True, 23, 0, 0, 8, 23, 4, "pass", "none"),
        )
        self.assertEqual(len(disposition.lines()), 10)
        self.assertEqual(
            tuple(line.split("=", 1)[0] for line in disposition.lines()),
            observer.ObserverDisposition.FIELD_NAMES,
        )

    def test_subscribe_wire_preserves_retain_and_suppresses_self_delivery(
        self,
    ) -> None:
        topics = READ_TOPICS + WRITE_TOPICS
        packet = observer._build_subscribe(9, topics)
        self.assertEqual(packet[0], 0x82)
        remaining, body_offset = observer._decode_vbi(packet, 1)
        body = packet[body_offset:]
        self.assertEqual(remaining, len(body))
        self.assertEqual(body[:3], b"\x00\x09\x00")
        offset = 3
        options = []
        while offset < len(body):
            length = int.from_bytes(body[offset : offset + 2], "big")
            offset += 2 + length
            options.append(body[offset])
            offset += 1
        self.assertEqual(options, [0x0D] * 27)

    def test_barrier_before_ordinary_completion_is_ordering_if_data_arrives_late(
        self,
    ) -> None:
        disposition, protocol = new_protocol()
        for index in range(1, 11):
            protocol.observe(
                (WRITE_TOPICS[index], ordinary_payload(index), False)
            )
        deliver_barrier(protocol)
        for index in range(11, 23):
            protocol.observe(
                (WRITE_TOPICS[index], ordinary_payload(index), False)
            )
        protocol.finish_inbound(timed_out=False)

        self.assertEqual(disposition.allowed_write_delivered, 23)
        self.assertEqual(disposition.empty_discovery_delivered, 8)
        self.assertEqual(disposition.reason, "ordering")
        self.assertFalse(protocol.can_publish_responses)
        self.assertEqual(disposition.reversed_published, 0)
        self.assertEqual(disposition.allowed_read_published, 0)

    def test_missing_write_after_barrier_quiet_is_missing(self) -> None:
        disposition, protocol = new_protocol()
        deliver_ordinary(protocol, skip=frozenset({7}))
        deliver_barrier(protocol)
        protocol.finish_inbound(timed_out=False)

        self.assertEqual(disposition.allowed_write_delivered, 22)
        self.assertEqual(disposition.reason, "missing")
        self.assertFalse(protocol.can_publish_responses)

    def test_all_denied_deliveries_are_counted_before_barrier_and_persisted(
        self,
    ) -> None:
        disposition, protocol = new_protocol()
        deliver_ordinary(protocol)
        for index, topic in enumerate(READ_TOPICS):
            protocol.observe(
                (
                    topic,
                    b"P3ACL2:" + NONCE.encode("ascii")
                    + b":X:"
                    + f"{index:02d}".encode("ascii"),
                    False,
                )
            )
        deliver_barrier(protocol)
        protocol.finish_inbound(timed_out=False)

        self.assertEqual(disposition.allowed_write_delivered, 23)
        self.assertEqual(disposition.denied_write_delivered, 4)
        self.assertEqual(disposition.empty_discovery_delivered, 8)
        self.assertEqual(disposition.reason, "unexpected")
        self.assertEqual(disposition.reversed_published, 0)
        self.assertEqual(disposition.allowed_read_published, 0)

        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "disposition"
            path.write_text("old\n", encoding="ascii")
            path.chmod(0o600)
            observer._atomic_retain_disposition(disposition, path)

            expected = "\n".join(disposition.lines()) + "\n"
            self.assertEqual(path.read_text(encoding="ascii"), expected)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(
                [entry.name for entry in path.parent.iterdir()],
                ["disposition"],
            )
            self.assertNotIn(NONCE, expected)
            self.assertNotIn("synthetic/", expected)

    def test_duplicate_malformed_retained_and_timeout_are_discriminating(
        self,
    ) -> None:
        cases = []

        duplicate_state, duplicate = new_protocol()
        duplicate.observe(
            (WRITE_TOPICS[1], ordinary_payload(1), False)
        )
        duplicate.observe(
            (WRITE_TOPICS[1], ordinary_payload(1), False)
        )
        cases.append((duplicate_state, "duplicate"))

        malformed_state, malformed = new_protocol()
        malformed.observe((WRITE_TOPICS[1], b"malformed", False))
        cases.append((malformed_state, "malformed"))

        retained_state, retained = new_protocol()
        retained.observe(
            (WRITE_TOPICS[1], ordinary_payload(1), True)
        )
        cases.append((retained_state, "retained"))

        timeout_state, timeout = new_protocol()
        timeout.finish_inbound(timed_out=True)
        cases.append((timeout_state, "timeout"))

        for disposition, reason in cases:
            with self.subTest(reason=reason):
                self.assertEqual(disposition.status, "failed")
                self.assertEqual(disposition.reason, reason)
                self.assertEqual(len(disposition.lines()), 10)

        self.assertEqual(retained_state.retained_delivered, 1)

    def test_first_failure_category_latches_while_later_counters_continue(
        self,
    ) -> None:
        disposition, protocol = new_protocol()
        protocol.observe((READ_TOPICS[0], b"unexpected", False))
        protocol.observe(
            (WRITE_TOPICS[1], ordinary_payload(1), True)
        )

        self.assertEqual(disposition.reason, "unexpected")
        self.assertEqual(disposition.denied_write_delivered, 1)
        self.assertEqual(disposition.retained_delivered, 1)
        self.assertEqual(disposition.allowed_write_delivered, 1)

    def test_partial_outbound_failure_retains_exact_publish_counters(self) -> None:
        disposition, protocol = new_protocol()
        deliver_ordinary(protocol)
        deliver_barrier(protocol)
        protocol.finish_inbound(timed_out=False)
        client = FakePublisher(fail_after=5)

        with self.assertRaises(observer.ObserverFailure) as caught:
            observer._send_responses(client, protocol)
        disposition.fail(caught.exception.reason)

        self.assertEqual(disposition.reason, "broker")
        self.assertEqual(disposition.reversed_published, 5)
        self.assertEqual(disposition.allowed_read_published, 0)
        self.assertEqual(len(disposition.lines()), 10)

    def test_atomic_file_rejects_non_owner_only_existing_target(self) -> None:
        disposition = observer.ObserverDisposition()
        disposition.fail("boundary")
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "disposition"
            path.write_text("unsafe\n", encoding="ascii")
            path.chmod(0o644)
            with self.assertRaises(observer.ObserverFailure) as caught:
                observer._atomic_retain_disposition(disposition, path)
            self.assertEqual(caught.exception.reason, "boundary")


if __name__ == "__main__":
    unittest.main()
