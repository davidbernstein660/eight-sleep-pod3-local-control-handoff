#!/usr/bin/env python3

from __future__ import annotations

import ast
import importlib.util
import pathlib
import socket
import sys
import threading
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "pod3_frank_local_control.py"
SPEC = importlib.util.spec_from_file_location("pod3_frank_local_control", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
control = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = control
SPEC.loader.exec_module(control)


STATUS_TEXT = (
    "tgHeatLevelR = 20\n"
    "tgHeatLevelL = -40\n"
    "heatTimeL = 1200\n"
    "heatLevelL = -38\n"
    "heatTimeR = 0\n"
    "heatLevelR = 17\n"
    "sensorLabel = private-device-label\n"
    "waterLevel = true\n"
    "priming = false\n"
    'settings = "BF61760162676C190190626772190190626C6200FF"'
).encode("ascii")


def replace_status_line(payload: bytes, key: str, value: str) -> bytes:
    lines = payload.decode("ascii").splitlines()
    prefix = f"{key} = "
    return "\n".join(
        f"{prefix}{value}" if line.startswith(prefix) else line for line in lines
    ).encode("ascii")


def add_status_extensions(payload: bytes, count: int) -> bytes:
    extensions = [
        "futureField{} = bounded-value-{}".format(index, index).encode("ascii")
        for index in range(count)
    ]
    return b"\n".join([payload, *extensions])


class FakeFrank:
    def __init__(self, responses: list[bytes | None]) -> None:
        self.client, self.server = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        self.responses = list(responses)
        self.requests: list[bytes] = []
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        buffer = bytearray()
        try:
            while self.responses:
                chunk = self.server.recv(1024)
                if not chunk:
                    return
                buffer.extend(chunk)
                while control.MESSAGE_SEPARATOR in buffer and self.responses:
                    end = buffer.index(control.MESSAGE_SEPARATOR)
                    request = bytes(buffer[: end + 2])
                    del buffer[: end + 2]
                    self.requests.append(request)
                    response = self.responses.pop(0)
                    if response is None:
                        return
                    self.server.sendall(response + control.MESSAGE_SEPARATOR)
        finally:
            self.server.close()

    def close(self) -> None:
        self.client.close()
        self.thread.join(timeout=1)


class CloseAfterRequestFrank:
    """Receive one complete request, then lose the response/socket."""

    def __init__(self) -> None:
        self.client, self.server = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        self.request: bytes | None = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        buffer = bytearray()
        try:
            while control.MESSAGE_SEPARATOR not in buffer:
                chunk = self.server.recv(1024)
                if not chunk:
                    return
                buffer.extend(chunk)
            end = buffer.index(control.MESSAGE_SEPARATOR)
            self.request = bytes(buffer[: end + 2])
        finally:
            self.server.close()

    def close(self) -> None:
        self.client.close()
        self.thread.join(timeout=1)


class RequestEncodingTests(unittest.TestCase):
    def test_target_module_parses_as_python39_and_defers_annotations(
        self,
    ) -> None:
        source = MODULE_PATH.read_text(encoding="utf-8")
        tree = ast.parse(
            source,
            filename=str(MODULE_PATH),
            feature_version=(3, 9),
        )
        future_names = {
            alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            and node.module == "__future__"
            for alias in node.names
        }
        self.assertIn("annotations", future_names)

    def test_exact_documented_request_bytes(self) -> None:
        self.assertEqual(control.status_request(), b"14\n\n")
        self.assertEqual(
            control.duration_request(control.Side.LEFT, 900),
            b"9\n900\n\n",
        )
        self.assertEqual(
            control.duration_request(control.Side.RIGHT, 0),
            b"10\n0\n\n",
        )
        self.assertEqual(
            control.level_request(control.Side.LEFT, -40),
            b"11\n-40\n\n",
        )
        self.assertEqual(
            control.level_request(control.Side.RIGHT, 100),
            b"12\n100\n\n",
        )
        self.assertEqual(control.prime_start_request(), b"13\n\n")
        self.assertEqual(control.prime_stop_request(), b"18\n\n")

    def test_bool_and_out_of_range_arguments_are_rejected(self) -> None:
        for value in (True, -1, 901):
            with self.subTest(duration=value):
                with self.assertRaises((TypeError, ValueError)):
                    control.duration_request(control.Side.LEFT, value)
        for value in (True, -101, 101):
            with self.subTest(level=value):
                with self.assertRaises((TypeError, ValueError)):
                    control.level_request(control.Side.RIGHT, value)

    def test_no_generic_public_command_builder_exists(self) -> None:
        public_names = {name for name in vars(control) if not name.startswith("_")}
        self.assertNotIn("encode_command", public_names)
        self.assertNotIn("request", public_names)
        self.assertNotIn("set_temp_request", public_names)


class PlanTests(unittest.TestCase):
    def test_side_level_plan_fails_toward_off_and_uses_finite_lease(
        self,
    ) -> None:
        plan = control.side_level_plan(
            control.Side.LEFT,
            -53,
            900,
        )
        self.assertEqual(
            plan.requests,
            (b"9\n0\n\n", b"11\n-53\n\n", b"9\n900\n\n"),
        )
        self.assertEqual(plan.deadline_seconds, 900)

    def test_side_level_plan_rejects_non_integer_and_out_of_range_levels(
        self,
    ) -> None:
        for value in (True, -101, 101, -53.0):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    control.side_level_plan(
                        control.Side.LEFT,
                        value,
                        900,
                    )

    def test_side_level_plan_rejects_a_lease_above_release_one_ceiling(
        self,
    ) -> None:
        for value in (True, 0, 901, 900.0):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    control.side_level_plan(
                        control.Side.LEFT,
                        -53,
                        value,
                    )

    def test_all_stop_plan_has_only_three_exact_negative_commands(self) -> None:
        self.assertEqual(
            control.all_stop_plan().requests,
            (b"18\n\n", b"9\n0\n\n", b"10\n0\n\n"),
        )

    def test_prime_plan_is_bounded(self) -> None:
        plan = control.bounded_prime_plan(30)
        self.assertEqual(plan.requests, (b"13\n\n", b"18\n\n"))
        self.assertEqual(plan.deadline_seconds, 30)
        for value in (True, 0, 121):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    control.bounded_prime_plan(value)


class StatusParserTests(unittest.TestCase):
    def test_valid_state_is_parsed_without_retaining_label(self) -> None:
        status = control.parse_status_response(STATUS_TEXT)
        self.assertEqual(status.target_level_left, -40)
        self.assertEqual(status.current_level_right, 17)
        self.assertEqual(status.seconds_remaining_left, 1200)
        self.assertTrue(status.water_level_ok)
        self.assertFalse(status.priming)
        self.assertTrue(status.sensor_label_present)
        self.assertNotIn("private-device-label", repr(status))

    def test_one_leading_frame_newline_is_ignored_but_two_are_rejected(
        self,
    ) -> None:
        status = control.parse_status_response(b"\n" + STATUS_TEXT)
        self.assertEqual(status.target_level_left, -40)
        with self.assertRaises(control.FrankProtocolError) as raised:
            control.parse_status_response(b"\n\n" + STATUS_TEXT)
        self.assertEqual(
            raised.exception.reason,
            "response-line-empty-leading",
        )

    def test_quoted_settings_are_normalized_to_upper_hex(self) -> None:
        payload = replace_status_line(STATUS_TEXT, "settings", '"a1626c6200"')
        self.assertEqual(
            control.parse_status_response(payload).settings_hex,
            "A1626C6200",
        )

    def test_malformed_states_fail_closed(self) -> None:
        mutations = {
            "duplicate": STATUS_TEXT + b"\nwaterLevel = false",
            "bad_bool": replace_status_line(STATUS_TEXT, "priming", "1"),
            "level_range": replace_status_line(STATUS_TEXT, "heatLevelL", "-101"),
            "leading_zero": replace_status_line(STATUS_TEXT, "heatTimeL", "012"),
            "bad_settings": replace_status_line(STATUS_TEXT, "settings", '"xyz"'),
            "bom": b"\xef\xbb\xbf" + STATUS_TEXT,
            "nul": STATUS_TEXT + b"\x00",
            "invalid_utf8": STATUS_TEXT + b"\xff",
            "oversized": b"x" * (control.MAX_RESPONSE_BYTES + 1),
        }
        for name, payload in mutations.items():
            with self.subTest(name=name):
                with self.assertRaises(control.FrankProtocolError):
                    control.parse_status_response(payload)

    def test_bounded_extension_fields_are_validated_then_suppressed(
        self,
    ) -> None:
        extended = add_status_extensions(STATUS_TEXT, 53)
        extended += b"\nserialNumber = PRIVATE-SERIAL"
        self.assertEqual(
            len(extended.splitlines()),
            control.MAX_STATUS_LINES,
        )

        status = control.parse_status_response(extended)
        self.assertEqual(status.target_level_left, -40)
        self.assertFalse(hasattr(status, "serialNumber"))
        self.assertNotIn("serialNumber", repr(status))
        self.assertNotIn("PRIVATE-SERIAL", repr(status))

        for expected, payload in (
            (
                "status-key-duplicate",
                add_status_extensions(STATUS_TEXT, 1)
                + b"\nfutureField0 = second-value",
            ),
            (
                "status-key-shape",
                STATUS_TEXT + b"\nfuture-field = value",
            ),
            (
                "boolean-format",
                replace_status_line(extended, "priming", "1"),
            ),
        ):
            with self.subTest(expected=expected):
                with self.assertRaises(control.FrankProtocolError) as raised:
                    control.parse_status_response(payload)
                self.assertEqual(raised.exception.reason, expected)

    def test_each_rejection_has_a_fixed_identity_free_reason(self) -> None:
        mutations = {
            "status-key-duplicate": STATUS_TEXT + b"\nwaterLevel = false",
            "extension-value-size": STATUS_TEXT
            + b"\nfutureField = "
            + b"x" * (control.MAX_EXTENSION_VALUE_BYTES + 1),
            "boolean-format": replace_status_line(STATUS_TEXT, "priming", "1"),
            "integer-range": replace_status_line(
                STATUS_TEXT,
                "heatLevelL",
                "-101",
            ),
            "integer-format": replace_status_line(
                STATUS_TEXT,
                "heatTimeL",
                "012",
            ),
            "settings-hex": replace_status_line(
                STATUS_TEXT,
                "settings",
                '"xyz0"',
            ),
            "settings-shape": replace_status_line(
                STATUS_TEXT,
                "settings",
                '"abc"',
            ),
            "response-bom": b"\xef\xbb\xbf" + STATUS_TEXT,
            "response-forbidden-byte": STATUS_TEXT + b"\x00",
            "response-utf8": STATUS_TEXT + b"\xff",
            "response-size": b"x" * (control.MAX_RESPONSE_BYTES + 1),
            "response-line-count-high": b"\n".join(
                "boundedKey{} = value".format(index).encode("ascii")
                for index in range(control.MAX_STATUS_LINES + 1)
            ),
            "response-line-empty-leading": b"\n\n" + STATUS_TEXT,
            "response-line-empty-trailing": STATUS_TEXT + b"\n",
            "response-line-empty-interior": STATUS_TEXT.replace(
                b"\nwaterLevel = true",
                b"\n\nwaterLevel = true",
            ),
            "status-line-delimiter": STATUS_TEXT.replace(
                b"waterLevel = true",
                b"waterLevel=true",
            ),
            "status-key-shape": STATUS_TEXT.replace(
                b"waterLevel = true",
                b"water-Level = true",
            ),
            "status-key-missing": b"\n".join(
                line
                for line in STATUS_TEXT.splitlines()
                if not line.startswith(b"waterLevel = ")
            ),
            "optional-value-size": STATUS_TEXT
            + b"\ndoubleTap = "
            + b"x" * 513,
            "sensor-label-shape": replace_status_line(
                STATUS_TEXT,
                "sensorLabel",
                "private\x01label",
            ),
        }
        self.assertEqual(
            set(mutations),
            control.PROTOCOL_ERROR_REASONS - {"response-frame-size"},
        )
        for expected, payload in mutations.items():
            with self.subTest(expected=expected):
                with self.assertRaises(control.FrankProtocolError) as raised:
                    control.parse_status_response(payload)
                self.assertEqual(raised.exception.reason, expected)
                self.assertEqual(str(raised.exception), expected)
                self.assertNotIn("private", str(raised.exception))

    def test_protocol_reason_constructor_rejects_arbitrary_text(self) -> None:
        with self.assertRaisesRegex(ValueError, "fixed allowlist"):
            control.FrankProtocolError("private-payload-value")


class ImmutableRecordTests(unittest.TestCase):
    def test_status_and_plan_are_slot_only_immutable_value_records(self) -> None:
        status = control.parse_status_response(STATUS_TEXT)
        same_status = control.parse_status_response(STATUS_TEXT)
        plan = control.side_level_plan(control.Side.LEFT, -53, 900)
        same_plan = control.side_level_plan(control.Side.LEFT, -53, 900)

        for record, field, replacement in (
            (status, "target_level_left", 0),
            (plan, "name", "changed"),
        ):
            with self.subTest(type=type(record).__name__):
                self.assertFalse(hasattr(record, "__dict__"))
                with self.assertRaisesRegex(AttributeError, "immutable"):
                    setattr(record, field, replacement)
                with self.assertRaisesRegex(AttributeError, "immutable"):
                    delattr(record, field)

        self.assertEqual(status, same_status)
        self.assertEqual(hash(status), hash(same_status))
        self.assertEqual(plan, same_plan)
        self.assertEqual(hash(plan), hash(same_plan))
        self.assertIn("target_level_left=-40", repr(status))
        self.assertNotIn("private-device-label", repr(status))


class SessionTests(unittest.TestCase):
    def test_every_complete_response_gets_the_reference_settle_delay(
        self,
    ) -> None:
        fake = FakeFrank([b"opaque-control-ack", STATUS_TEXT])
        delays: list[float] = []
        try:
            session = control.FrankSession(fake.client)
            with mock.patch.object(
                control.time,
                "sleep",
                side_effect=delays.append,
            ):
                session.send_control(
                    control.level_request(control.Side.LEFT, -40)
                )
                session.get_status()
            self.assertEqual(
                delays,
                [
                    control.RESPONSE_SETTLE_SECONDS,
                    control.RESPONSE_SETTLE_SECONDS,
                ],
            )
            self.assertEqual(control.RESPONSE_SETTLE_SECONDS, 0.010)
            self.assertEqual(
                fake.requests,
                [b"11\n-40\n\n", b"14\n\n"],
            )
        finally:
            fake.close()

    def test_repeated_newline_terminated_frames_do_not_leak_separator_bytes(
        self,
    ) -> None:
        extended = add_status_extensions(STATUS_TEXT, 7)
        self.assertGreater(
            len(extended.splitlines()),
            16,
        )
        fake = FakeFrank([extended + b"\n", extended + b"\n"])
        try:
            session = control.FrankSession(fake.client)
            first = session.get_status()
            second = session.get_status()
            self.assertEqual(first.target_level_left, -40)
            self.assertEqual(second.target_level_left, -40)
            self.assertEqual(fake.requests, [b"14\n\n", b"14\n\n"])
        finally:
            fake.close()

    def test_unix_session_discards_control_ack_and_parses_status(self) -> None:
        fake = FakeFrank([b"opaque-control-ack", STATUS_TEXT])
        try:
            session = control.FrankSession(fake.client)
            self.assertIsNone(
                session.send_control(control.level_request(control.Side.LEFT, -40))
            )
            status = session.get_status()
            self.assertEqual(status.target_level_left, -40)
            self.assertEqual(fake.requests, [b"11\n-40\n\n", b"14\n\n"])
        finally:
            fake.close()

    def test_public_session_api_cannot_return_raw_status_identity(self) -> None:
        private_status = replace_status_line(
            STATUS_TEXT,
            "sensorLabel",
            "PRIVATE-SERIAL",
        )
        fake = FakeFrank([private_status])
        try:
            session = control.FrankSession(fake.client)
            self.assertFalse(hasattr(session, "exchange"))
            status = session.get_status()
            self.assertTrue(status.sensor_label_present)
            self.assertNotIn("PRIVATE-SERIAL", repr(status))
        finally:
            fake.close()

    def test_non_unix_socket_is_rejected(self) -> None:
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self.assertRaises(ValueError):
                control.FrankSession(connection)
        finally:
            connection.close()

    def test_oversized_response_closes_session(self) -> None:
        fake = FakeFrank([b"x" * (control.MAX_RESPONSE_BYTES + 1)])
        try:
            session = control.FrankSession(fake.client)
            with self.assertRaises(control.FrankProtocolError) as raised:
                session.send_control(control.level_request(control.Side.LEFT, 0))
            self.assertEqual(raised.exception.reason, "response-frame-size")
            self.assertTrue(session.closed)
        finally:
            fake.close()

    def test_session_rejects_arbitrary_or_noncanonical_commands(self) -> None:
        fake = FakeFrank([])
        try:
            session = control.FrankSession(fake.client)
            invalid_requests = (
                b"1\n68\n\n",
                b"3\n\n",
                b"4\n\n",
                b"8\nA0\n\n",
                b"9\n901\n\n",
                b"9\n00\n\n",
                b"11\n101\n\n",
                b"13\nunexpected\n\n",
                b"14\n\n14\n\n",
                b"\xff\n\n",
            )
            for request in invalid_requests:
                with self.subTest(request=request):
                    with self.assertRaises((TypeError, ValueError)):
                        session.send_control(request)
            self.assertFalse(session.closed)
        finally:
            fake.close()


class ControllerTests(unittest.TestCase):
    def test_set_level_sends_off_level_lease_then_verifies(self) -> None:
        confirming = replace_status_line(STATUS_TEXT, "tgHeatLevelL", "-53")
        confirming = replace_status_line(confirming, "heatTimeL", "899")
        fake = FakeFrank([b"ok", b"ok", b"ok", confirming])
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(lambda: session)
            status = controller.set_side_level(
                control.Side.LEFT,
                -53,
                900,
            )
            self.assertEqual(status.target_level_left, -53)
            self.assertEqual(
                fake.requests,
                [
                    b"9\n0\n\n",
                    b"11\n-53\n\n",
                    b"9\n900\n\n",
                    b"14\n\n",
                ],
            )
        finally:
            fake.close()

    def test_lost_stop_ack_is_accepted_only_after_fresh_zero_status(
        self,
    ) -> None:
        first = CloseAfterRequestFrank()
        stopped = replace_status_line(STATUS_TEXT, "heatTimeL", "0")
        replacement = FakeFrank([stopped])
        first_session = control.FrankSession(first.client)
        replacement_session = control.FrankSession(replacement.client)

        def provide_session() -> control.FrankSession:
            if not first_session.closed:
                return first_session
            return replacement_session

        try:
            controller = control.FrankController(provide_session)
            status = controller.stop_side(control.Side.LEFT)
            self.assertEqual(status.seconds_remaining_left, 0)
            self.assertEqual(first.request, b"9\n0\n\n")
            self.assertEqual(replacement.requests, [b"14\n\n"])
        finally:
            first.close()
            replacement.close()

    def test_control_error_is_reraised_only_after_recovery_stop_confirmation(
        self,
    ) -> None:
        first = FakeFrank([b"ok", b"ok", None])
        stopped = replace_status_line(STATUS_TEXT, "heatTimeL", "0")
        replacement = FakeFrank([b"stop-accepted", stopped])
        first_session = control.FrankSession(first.client)
        replacement_session = control.FrankSession(replacement.client)

        def provide_session() -> control.FrankSession:
            if not first_session.closed:
                return first_session
            return replacement_session

        try:
            controller = control.FrankController(provide_session)
            with self.assertRaises(control.FrankTransportError):
                controller.set_side_level(
                    control.Side.LEFT,
                    -53,
                    900,
                )
            self.assertEqual(
                first.requests,
                [b"9\n0\n\n", b"11\n-53\n\n", b"9\n900\n\n"],
            )
            self.assertEqual(
                replacement.requests,
                [b"9\n0\n\n", b"14\n\n"],
            )
        finally:
            first.close()
            replacement.close()

    def test_control_error_escalates_when_recovery_stop_is_not_confirmed(
        self,
    ) -> None:
        first = FakeFrank([b"ok", b"ok", None])
        replacement = FakeFrank([b"stop-accepted", STATUS_TEXT])
        first_session = control.FrankSession(first.client)
        replacement_session = control.FrankSession(replacement.client)

        def provide_session() -> control.FrankSession:
            if not first_session.closed:
                return first_session
            return replacement_session

        try:
            controller = control.FrankController(provide_session)
            with self.assertRaisesRegex(
                control.FrankControlError,
                "stop could not be confirmed after a control failure",
            ):
                controller.set_side_level(
                    control.Side.LEFT,
                    -53,
                    900,
                )
            self.assertEqual(
                first.requests,
                [b"9\n0\n\n", b"11\n-53\n\n", b"9\n900\n\n"],
            )
            self.assertEqual(
                replacement.requests,
                [b"9\n0\n\n", b"14\n\n"],
            )
        finally:
            first.close()
            replacement.close()

    def test_failed_lease_confirmation_performs_and_confirms_recovery_stop(
        self,
    ) -> None:
        unconfirmed = replace_status_line(
            STATUS_TEXT,
            "heatTimeL",
            "899",
        )
        stopped = replace_status_line(unconfirmed, "heatTimeL", "0")
        fake = FakeFrank(
            [
                b"ok",
                b"ok",
                b"ok",
                unconfirmed,
                unconfirmed,
                unconfirmed,
                b"stop-accepted",
                stopped,
            ]
        )
        waits: list[float] = []
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=waits.append,
            )
            with self.assertRaisesRegex(
                control.FrankControlError,
                "stop was confirmed",
            ):
                controller.set_side_level(
                    control.Side.LEFT,
                    -53,
                    900,
                )
            self.assertEqual(
                fake.requests,
                [
                    b"9\n0\n\n",
                    b"11\n-53\n\n",
                    b"9\n900\n\n",
                    b"14\n\n",
                    b"14\n\n",
                    b"14\n\n",
                    b"9\n0\n\n",
                    b"14\n\n",
                ],
            )
            self.assertEqual(
                waits,
                [control.CONFIRM_SETTLE_WAIT_SECONDS]
                * control.CONFIRM_SETTLE_ATTEMPTS,
            )
        finally:
            fake.close()

    def test_lagging_confirmation_settles_within_the_bounded_window(
        self,
    ) -> None:
        stale = replace_status_line(STATUS_TEXT, "tgHeatLevelL", "0")
        stale = replace_status_line(stale, "heatTimeL", "0")
        confirming = replace_status_line(STATUS_TEXT, "tgHeatLevelL", "-53")
        confirming = replace_status_line(confirming, "heatTimeL", "899")
        fake = FakeFrank([b"ok", b"ok", b"ok", stale, confirming])
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            status = controller.set_side_level(
                control.Side.LEFT,
                -53,
                900,
            )
            self.assertEqual(status.target_level_left, -53)
            self.assertEqual(
                fake.requests,
                [
                    b"9\n0\n\n",
                    b"11\n-53\n\n",
                    b"9\n900\n\n",
                    b"14\n\n",
                    b"14\n\n",
                ],
            )
        finally:
            fake.close()

    def test_failed_lease_confirmation_escalates_if_stop_stays_active(
        self,
    ) -> None:
        unconfirmed = replace_status_line(
            STATUS_TEXT,
            "heatTimeL",
            "899",
        )
        fake = FakeFrank(
            [
                b"ok",
                b"ok",
                b"ok",
                unconfirmed,
                unconfirmed,
                unconfirmed,
                b"stop-accepted",
                unconfirmed,
            ]
        )
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            with self.assertRaisesRegex(
                control.FrankControlError,
                "stop could not be confirmed after failed lease confirmation",
            ):
                controller.set_side_level(
                    control.Side.LEFT,
                    -53,
                    900,
                )
        finally:
            fake.close()

    def test_successful_set_reports_each_fixed_stage_once(self) -> None:
        confirming = replace_status_line(STATUS_TEXT, "tgHeatLevelL", "-53")
        confirming = replace_status_line(confirming, "heatTimeL", "899")
        fake = FakeFrank([b"ok", b"ok", b"ok", confirming])
        stages: list[str] = []
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(lambda: session)
            controller.set_side_level(
                control.Side.LEFT,
                -53,
                900,
                on_stage=stages.append,
            )
            self.assertEqual(stages, list(control.SET_STAGES))
        finally:
            fake.close()

    def test_failed_exchange_leaves_exact_stage_and_transport_reason(
        self,
    ) -> None:
        first = FakeFrank([b"ok", b"ok", None])
        stopped = replace_status_line(STATUS_TEXT, "heatTimeL", "0")
        replacement = FakeFrank([b"stop-accepted", stopped])
        first_session = control.FrankSession(first.client)
        replacement_session = control.FrankSession(replacement.client)

        def provide_session() -> control.FrankSession:
            if not first_session.closed:
                return first_session
            return replacement_session

        stages: list[str] = []
        try:
            controller = control.FrankController(provide_session)
            with self.assertRaises(control.FrankTransportError) as caught:
                controller.set_side_level(
                    control.Side.LEFT,
                    -53,
                    900,
                    on_stage=stages.append,
                )
            self.assertEqual(stages, ["duration-zero", "level", "lease"])
            self.assertEqual(caught.exception.reason, "closed")
        finally:
            first.close()
            replacement.close()

    def test_unanswered_exchange_is_classified_timeout(self) -> None:
        client, server = socket.socketpair(
            socket.AF_UNIX,
            socket.SOCK_STREAM,
        )
        try:
            session = control.FrankSession(client, timeout_seconds=0.05)
            with self.assertRaises(control.FrankTransportError) as caught:
                session.get_status()
            self.assertEqual(caught.exception.reason, "timeout")
            self.assertTrue(session.closed)
        finally:
            server.close()

    def test_transport_reason_allowlist_is_fixed(self) -> None:
        self.assertEqual(control.FrankTransportError("x").reason, "io")
        with self.assertRaises(ValueError):
            control.FrankTransportError("x", reason="identity-bearing")

    def test_recovery_outcomes_use_typed_control_errors(self) -> None:
        first = FakeFrank([b"ok", b"ok", None])
        replacement = FakeFrank([b"stop-accepted", STATUS_TEXT])
        first_session = control.FrankSession(first.client)
        replacement_session = control.FrankSession(replacement.client)

        def provide_session() -> control.FrankSession:
            if not first_session.closed:
                return first_session
            return replacement_session

        try:
            controller = control.FrankController(provide_session)
            with self.assertRaises(control.FrankRecoveryUnconfirmedError):
                controller.set_side_level(control.Side.LEFT, -53, 900)
        finally:
            first.close()
            replacement.close()

        unconfirmed = replace_status_line(STATUS_TEXT, "heatTimeL", "899")
        stopped = replace_status_line(unconfirmed, "heatTimeL", "0")
        fake = FakeFrank(
            [
                b"ok",
                b"ok",
                b"ok",
                unconfirmed,
                unconfirmed,
                unconfirmed,
                b"stop-accepted",
                stopped,
            ]
        )
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            with self.assertRaises(
                control.FrankLeaseNotConfirmedError
            ) as caught:
                controller.set_side_level(control.Side.LEFT, -53, 900)
            self.assertEqual(caught.exception.mismatch, "level")
        finally:
            fake.close()

    def test_begin_prime_confirms_flag_and_reports_stages(self) -> None:
        priming = replace_status_line(STATUS_TEXT, "priming", "true")
        priming = replace_status_line(priming, "heatTimeL", "0")
        fake = FakeFrank([b"ok", priming])
        stages: list[str] = []
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            status = controller.begin_prime(on_stage=stages.append)
            self.assertTrue(status.priming)
            self.assertEqual(stages, list(control.PRIME_STAGES))
            self.assertEqual(fake.requests, [b"13\n\n", b"14\n\n"])
        finally:
            fake.close()

    def test_begin_prime_settles_a_lagging_priming_flag(self) -> None:
        idle = replace_status_line(STATUS_TEXT, "heatTimeL", "0")
        priming = replace_status_line(idle, "priming", "true")
        fake = FakeFrank([b"ok", idle, priming])
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            status = controller.begin_prime()
            self.assertTrue(status.priming)
            self.assertEqual(
                fake.requests,
                [b"13\n\n", b"14\n\n", b"14\n\n"],
            )
        finally:
            fake.close()

    def test_unconfirmed_prime_recovers_with_all_stop_then_types_error(
        self,
    ) -> None:
        idle = replace_status_line(STATUS_TEXT, "heatTimeL", "0")
        fake = FakeFrank(
            [
                b"ok",
                idle,
                idle,
                idle,
                b"ok",
                b"ok",
                b"ok",
                idle,
            ]
        )
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            with self.assertRaises(control.FrankPrimeNotConfirmedError):
                controller.begin_prime()
            self.assertEqual(
                fake.requests,
                [
                    b"13\n\n",
                    b"14\n\n",
                    b"14\n\n",
                    b"14\n\n",
                    b"18\n\n",
                    b"9\n0\n\n",
                    b"10\n0\n\n",
                    b"14\n\n",
                ],
            )
        finally:
            fake.close()

    def test_all_stop_settles_a_lagging_prime_flag(self) -> None:
        priming = replace_status_line(STATUS_TEXT, "priming", "true")
        priming = replace_status_line(priming, "heatTimeL", "0")
        stopped = replace_status_line(priming, "priming", "false")
        fake = FakeFrank([b"ok", b"ok", b"ok", priming, stopped])
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(
                lambda: session,
                wait=lambda _seconds: None,
            )
            status = controller.stop_all()
            self.assertFalse(status.priming)
            self.assertEqual(
                fake.requests,
                [b"18\n\n", b"9\n0\n\n", b"10\n0\n\n", b"14\n\n", b"14\n\n"],
            )
        finally:
            fake.close()

    def test_bounded_prime_always_sends_stop(self) -> None:
        fake = FakeFrank([b"ok", b"ok", STATUS_TEXT])
        calls: list[float] = []
        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(lambda: session)
            status = controller.run_bounded_prime(30, wait=calls.append)
            self.assertFalse(status.priming)
            self.assertEqual(calls, [30.0])
            self.assertEqual(fake.requests, [b"13\n\n", b"18\n\n", b"14\n\n"])
        finally:
            fake.close()

    def test_bounded_prime_sends_stop_when_wait_raises(self) -> None:
        fake = FakeFrank([b"ok", b"ok"])

        def fail_wait(_seconds: float) -> None:
            raise RuntimeError("operator interruption")

        try:
            session = control.FrankSession(fake.client)
            controller = control.FrankController(lambda: session)
            with self.assertRaisesRegex(RuntimeError, "operator interruption"):
                controller.run_bounded_prime(20, wait=fail_wait)
            self.assertEqual(fake.requests, [b"13\n\n", b"18\n\n"])
        finally:
            fake.close()

    def test_lost_prime_start_ack_cancels_on_replacement_connection(self) -> None:
        first = CloseAfterRequestFrank()
        replacement = FakeFrank([b"cancel-accepted"])
        first_session = control.FrankSession(first.client)
        replacement_session = control.FrankSession(replacement.client)

        def provide_session() -> control.FrankSession:
            if not first_session.closed:
                return first_session
            return replacement_session

        try:
            controller = control.FrankController(provide_session)
            with self.assertRaises(control.FrankTransportError):
                controller.run_bounded_prime(20, wait=lambda _seconds: None)
            self.assertEqual(first.request, b"13\n\n")
            self.assertEqual(replacement.requests, [b"18\n\n"])
        finally:
            first.close()
            replacement.close()


class CapabilityBoundaryTests(unittest.TestCase):
    def test_module_has_no_live_or_firmware_authority(self) -> None:
        text = MODULE_PATH.read_text(encoding="utf-8")
        forbidden = (
            "async_publish",
            "async_subscribe",
            "mqtt.",
            "/dev/tty",
            "termios",
            "os.write",
            "subprocess",
            "systemctl",
            "firmware-frozen",
            "firmware-sensor",
            "frankenfirmware",
            "AF_INET",
            "SOCK_DGRAM",
            "http://",
            "https://",
        )
        for needle in forbidden:
            with self.subTest(needle=needle):
                self.assertNotIn(needle, text)

    def test_only_reviewed_command_numbers_appear_as_command_constants(self) -> None:
        constants = {
            name: value
            for name, value in vars(control).items()
            if name.startswith("_COMMAND_")
        }
        self.assertEqual(set(constants.values()), {9, 10, 11, 12, 13, 14, 18})


if __name__ == "__main__":
    unittest.main()
