#!/usr/bin/env python3
"""Host-only tests for the one-shot bounded Frozen prime helper."""

import binascii
import errno
import hashlib
import importlib.util
import io
import os
import pathlib
import pty
import select
import subprocess
import sys
import termios
import threading
import time
import unittest
from unittest import mock


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    path = REPO_ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load {}".format(relative))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PRIME = load(
    "pod3_bounded_prime",
    "scripts/prime_pod3_frozen_bounded_once.py",
)
CHECKER = load(
    "pod3_bounded_prime_checker",
    "scripts/check_pod3_frozen_bounded_prime.py",
)
FAILURE_CHECKER = load(
    "pod3_bounded_prime_failure_checker",
    "scripts/check_pod3_frozen_prime_failure.py",
)
REAL_RESET_FALLBACK = PRIME._assert_frozen_reset_hold
RESET_EVIDENCE = (
    PRIME.RESET_HOLD.EXPECTED_PRE_STATE
    + PRIME.RESET_HOLD.EXPECTED_LATCH_STATE
    + PRIME.RESET_HOLD.EXPECTED_FINAL_STATE
)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes((len(payload),)) + payload + crc.to_bytes(2, "big")


def inactive_stream() -> bytes:
    return framed(b"\x41\x0a\x15\x0a\x10\x0a\x20\x09\x01") + framed(
        b"\x53\x00\x01\x00\x00\x00\x00\x00\x00"
    )


def active_stream() -> bytes:
    return framed(b"\x54" + (b"\x00" * 21)) + framed(
        b"\x53\x01\x01\x00\x00\x00\x00\x00\x00"
    )


def acknowledged_active_stream() -> bytes:
    return framed(PRIME.PRIME_ACK_PAYLOAD) + active_stream()


def acknowledged_inactive_stream() -> bytes:
    return framed(PRIME.PRIME_ACK_PAYLOAD) + framed(
        b"\x53\x00\x01\x00\x00\x00\x00\x00\x00"
    )


def success_evidence():
    pre = inactive_stream()
    during = acknowledged_active_stream()
    post = acknowledged_inactive_stream()
    raw = pre + during + post
    start = len(pre)
    cancel = len(pre) + len(during)
    metadata = dict(CHECKER.FIXED_METADATA)
    metadata.update(CHECKER.PRESTART_FIXED_METADATA)
    metadata.update(
        {
            "P0B_PRESTART_MONOTONIC_DEADLINE_NS": "1000000000000",
            "P0B_PRESTART_EXPECTED_CANCEL_UTC": (
                "2026-07-30T00:10:00Z"
            ),
            "P0B_INTERRUPTED_SIGNAL": "0",
            "P0B_ELAPSED_MS": "120100",
            "P0B_RAW_BYTES": str(len(raw)),
            "P0B_RAW_SHA256": hashlib.sha256(raw).hexdigest(),
            "P0B_START_BOUNDARY_OFFSET": str(start),
            "P0B_CANCEL_BOUNDARY_OFFSET": str(cancel),
            "P0B_TERMIOS_BEFORE_SHA256": "1" * 64,
            "P0B_TERMIOS_AFTER_SHA256": "1" * 64,
        }
    )
    return metadata, raw, start, cancel


def emit_acknowledged_handoff(deadline: float) -> None:
    with mock.patch.object(
        PRIME,
        "_await_operator_visibility_ack",
    ):
        PRIME._emit_prestart_handoff(deadline)


class BoundedPrimeTests(unittest.TestCase):
    def setUp(self):
        PRIME._pending_signal = None
        reset_patcher = mock.patch.object(
            PRIME,
            "_assert_frozen_reset_hold",
            side_effect=PRIME.PrimeError(
                "synthetic reset fallback unavailable"
            ),
        )
        self.reset_fallback = reset_patcher.start()
        self.addCleanup(reset_patcher.stop)

    def _run_corrupt_sequence(
        self,
        corruption: bytes,
        recovery_tail: bytes,
        *,
        tail_delay: float = 0.0,
        recovery_seconds: float = 0.15,
        cancel_response: bytes = b"",
    ):
        master, slave = pty.openpty()
        observed = []
        emulator_errors = []

        def emulator():
            try:
                time.sleep(0.01)
                os.write(master, inactive_stream())
                start = os.read(master, 4096)
                observed.append(start)
                if start != PRIME.PRIME_START_FRAME:
                    return
                os.write(master, acknowledged_active_stream())
                time.sleep(0.02)
                os.write(master, corruption)
                if tail_delay:
                    time.sleep(tail_delay)
                if recovery_tail:
                    os.write(master, recovery_tail)
                readable, _, _ = select.select(
                    [master],
                    [],
                    [],
                    recovery_seconds + 0.4,
                )
                if not readable:
                    return
                cancel = os.read(master, 4096)
                observed.append(cancel)
                if cancel == PRIME.PRIME_CANCEL_FRAME:
                    os.write(
                        master,
                        cancel_response
                        if cancel_response
                        else acknowledged_inactive_stream(),
                    )
            except OSError as exc:
                if exc.errno not in (errno.EBADF, errno.EIO):
                    emulator_errors.append(exc)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 1.0),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(PRIME, "POLL_SECONDS", 0.005),
                mock.patch.object(
                    PRIME,
                    "APPLICATION_RECOVERY_SECONDS",
                    recovery_seconds,
                ),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            thread.join(timeout=1.0)
            self.assertFalse(thread.is_alive())
            self.assertEqual(emulator_errors, [])
            return caught.exception, observed
        finally:
            os.close(slave)
            os.close(master)

    def test_literals_and_hashes_are_exact(self):
        self.assertEqual(PRIME.PRIME_INTERVAL_SECONDS, 120.0)
        self.assertEqual(PRIME.PRIME_START_FRAME, bytes.fromhex("7e0152b62b"))
        self.assertEqual(
            PRIME.PRIME_CANCEL_FRAME,
            bytes.fromhex("7e025201fc3c"),
        )
        self.assertEqual(
            hashlib.sha256(PRIME.PRIME_START_FRAME).hexdigest(),
            PRIME.PRIME_START_FRAME_SHA256,
        )
        self.assertEqual(
            hashlib.sha256(PRIME.PRIME_CANCEL_FRAME).hexdigest(),
            PRIME.PRIME_CANCEL_FRAME_SHA256,
        )
        for frame in (PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME):
            payload = frame[2:-2]
            self.assertEqual(
                int.from_bytes(frame[-2:], "big"),
                binascii.crc_hqx(payload, 0x1D0F),
            )

    def test_prestart_handoff_flushes_before_start_write(self):
        master, slave = pty.openpty()
        events = []
        observed = []
        handoff_stream = io.StringIO()
        real_write = os.write

        class RecordingStream(io.StringIO):
            def flush(self):
                events.append("handoff-flush")
                return super().flush()

        handoff_stream = RecordingStream()

        def timing_handoff(deadline):
            events.append("handoff-enter")
            with (
                mock.patch.object(PRIME.sys, "stderr", handoff_stream),
                mock.patch.object(
                    PRIME,
                    "PRIME_INTERVAL_SECONDS",
                    120.0,
                ),
            ):
                emit_acknowledged_handoff(deadline)
            events.append("handoff-return")

        def tracked_write(descriptor, data):
            if descriptor == slave and data == PRIME.PRIME_START_FRAME:
                events.append("start-write")
            return real_write(descriptor, data)

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            start = os.read(master, 4096)
            observed.append(start)
            if start != PRIME.PRIME_START_FRAME:
                return
            real_write(master, acknowledged_active_stream())
            cancel = os.read(master, 4096)
            observed.append(cancel)
            if cancel == PRIME.PRIME_CANCEL_FRAME:
                real_write(master, acknowledged_inactive_stream())

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(PRIME.os, "write", side_effect=tracked_write),
            ):
                result = PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=timing_handoff,
                )
            thread.join(timeout=1.0)
            self.assertFalse(thread.is_alive())
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertTrue(result.observed_inactive_after_cancel)
            self.assertLess(
                events.index("handoff-flush"),
                events.index("handoff-return"),
            )
            self.assertLess(
                events.index("handoff-return"),
                events.index("start-write"),
            )
            metadata = {}
            for line in handoff_stream.getvalue().splitlines():
                key, separator, value = line.partition("=")
                self.assertEqual(separator, "=")
                metadata[key] = value
            CHECKER.validate_prestart_handoff(metadata)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_prestart_output_failure_prevents_start_write(self):
        master, slave = pty.openpty()
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            readable, _, _ = select.select([master], [], [], 0.3)
            if readable:
                observed.append(os.read(master, 4096))

        def output_failure(_deadline):
            raise OSError("operator timing output failed")

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "POLL_SECONDS", 0.005),
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "operator timing output failed",
                ) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=output_failure,
                    )
            thread.join(timeout=1.0)
            self.assertFalse(thread.is_alive())
            self.assertEqual(observed, [])
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertEqual(caught.exception.start_write_bytes, 0)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertFalse(caught.exception.cancel_required)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_operator_visibility_ack_is_exact_and_deadline_bound(self):
        read_descriptor, write_descriptor = os.pipe()

        class PipeInput:
            @staticmethod
            def fileno():
                return read_descriptor

        deadline = time.monotonic() + 120.0
        try:
            os.write(write_descriptor, PRIME._operator_ack_bytes(deadline))
            os.close(write_descriptor)
            write_descriptor = -1
            with mock.patch.object(PRIME.sys, "stdin", PipeInput()):
                PRIME._await_operator_visibility_ack(deadline)
        finally:
            if write_descriptor >= 0:
                os.close(write_descriptor)
            os.close(read_descriptor)

    def test_wrong_operator_visibility_ack_prevents_start(self):
        read_descriptor, write_descriptor = os.pipe()

        class PipeInput:
            @staticmethod
            def fileno():
                return read_descriptor

        deadline = time.monotonic() + 120.0
        wrong = b"P0B_OPERATOR_VISIBLE_ACK=1\n"
        try:
            os.write(write_descriptor, wrong)
            os.close(write_descriptor)
            write_descriptor = -1
            with (
                mock.patch.object(PRIME.sys, "stdin", PipeInput()),
                self.assertRaisesRegex(
                    PRIME.PrimeError,
                    "mismatch|EOF",
                ),
            ):
                PRIME._await_operator_visibility_ack(deadline)
        finally:
            if write_descriptor >= 0:
                os.close(write_descriptor)
            os.close(read_descriptor)

    def test_signal_raised_by_handoff_is_rechecked_before_start(self):
        master, slave = pty.openpty()
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            readable, _, _ = select.select([master], [], [], 0.3)
            if readable:
                observed.append(os.read(master, 4096))

        def signal_handoff(_deadline):
            PRIME._pending_signal = 15

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                self.assertRaises(PRIME.PrimeRunError) as caught,
            ):
                PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=signal_handoff,
                )
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertFalse(caught.exception.cancel_required)
            self.assertEqual(caught.exception.signum, 15)
            self.assertEqual(observed, [])
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_frames_during_handoff_are_rejected_before_start_boundary(self):
        master, slave = pty.openpty()
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            readable, _, _ = select.select([master], [], [], 0.3)
            if readable:
                observed.append(os.read(master, 4096))

        def stale_handoff(_deadline):
            os.write(master, acknowledged_active_stream())

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "stale prime acknowledgement",
                ) as caught,
            ):
                PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=stale_handoff,
                )
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertEqual(caught.exception.start_boundary_offset, 0)
            self.assertFalse(caught.exception.cancel_required)
            self.assertEqual(observed, [])
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_prestart_handoff_metadata_is_all_or_nothing(self):
        metadata, raw, _start, _cancel = success_evidence()
        metadata.update(CHECKER.PRESTART_FIXED_METADATA)
        metadata["P0B_PRESTART_MONOTONIC_DEADLINE_NS"] = "123456789"
        metadata.pop("P0B_PRESTART_EXPECTED_CANCEL_UTC")
        serialized = "".join(
            "{}={}\n".format(key, metadata[key])
            for key in sorted(metadata)
        ).encode("ascii")
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "metadata key set mismatch",
        ):
            CHECKER._parse_metadata(serialized)
        self.assertTrue(raw)

    def test_expected_cancel_utc_is_anchored_to_monotonic_deadline(self):
        metadata = dict(
            PRIME._prestart_handoff_metadata(
                1000.0,
                wall_time=100.0,
                monotonic_now=880.0,
            )
        )
        self.assertEqual(
            metadata["P0B_PRESTART_EXPECTED_CANCEL_UTC"],
            "1970-01-01T00:03:40Z",
        )
        self.assertEqual(
            metadata["P0B_PRESTART_MONOTONIC_DEADLINE_NS"],
            "1000000000000",
        )

    def test_reservoir_abort_action_is_exact_and_load_bearing(self):
        metadata = dict(
            PRIME._prestart_handoff_metadata(
                1000.0,
                wall_time=100.0,
                monotonic_now=400.0,
            )
        )
        metadata["P0B_PRESTART_OPERATOR_ACK_RECEIVED"] = "yes"
        self.assertEqual(
            metadata["P0B_PRESTART_RESERVOIR_ABORT_ACTION"],
            PRIME.RESERVOIR_ABORT_ACTION,
        )
        CHECKER.validate_prestart_handoff(metadata)
        metadata["P0B_PRESTART_RESERVOIR_ABORT_ACTION"] = (
            "WATCH_RESERVOIR"
        )
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "P0B_PRESTART_RESERVOIR_ABORT_ACTION mismatch",
        ):
            CHECKER.validate_prestart_handoff(metadata)

    def test_source_has_only_two_literal_write_surfaces(self):
        text = (
            REPO_ROOT / "scripts/prime_pod3_frozen_bounded_once.py"
        ).read_text(encoding="utf-8")
        self.assertEqual(text.count("os.write("), 2)
        self.assertIn(
            "os.write(descriptor, PRIME_START_FRAME)",
            text,
        )
        self.assertIn(
            "os.write(descriptor, PRIME_CANCEL_FRAME)",
            text,
        )
        for forbidden in (
            "fromhex(",
            "encode_command",
            "argparse",
            "subprocess",
            "ctypes",
            "/dev/i2c",
            "systemctl",
            "tcflush",
            "tcsendbreak",
            "\\x40",
        ):
            self.assertNotIn(forbidden, text)
        self.assertIn("len(sys.argv) != 1", text)
        self.assertIn(
            "timing_handoff=_emit_prestart_handoff",
            text,
        )
        self.assertIn(
            '"hold_pod3_frozen_reset_once.py"',
            text,
        )
        guard_text = (
            REPO_ROOT / "scripts/pod3_frozen_uart_read_guard.py"
        ).read_text(encoding="utf-8")
        self.assertNotIn("os.write(", guard_text)
        self.assertNotIn("\\x40", guard_text)
        self.assertNotIn("DISABLE_FRAMES", guard_text)
        self.assertFalse(hasattr(PRIME.GUARD, "_disable_once_on_fd"))

    def test_independent_checker_accepts_exact_ordered_evidence(self):
        metadata, raw, start, cancel = success_evidence()
        parsed = CHECKER._parse_metadata(
            "".join(
                "{}={}\n".format(key, metadata[key])
                for key in sorted(metadata)
            ).encode("ascii")
        )
        self.assertEqual(
            CHECKER.validate_mechanical(parsed, raw),
            (start, cancel),
        )
        report = CHECKER.classify_protocol(raw, start, cancel)
        self.assertEqual(
            report["P0B_PROTOCOL_OUTCOME"],
            "bounded-prime-and-stop-confirmed",
        )
        self.assertEqual(report["P0B_START_ACK_COUNT"], "1")
        self.assertEqual(report["P0B_CANCEL_ACK_COUNT"], "1")

    def test_checker_rejects_boundary_ambiguous_stop_evidence(self):
        pre = inactive_stream()
        during = acknowledged_active_stream()
        inactive = framed(b"\x53\x00\x01\x00\x00\x00\x00\x00\x00")
        cancel_ack = framed(PRIME.PRIME_ACK_PAYLOAD)
        # The inactive frame starts before the declared cancel boundary and
        # finishes before the genuine post-cancel acknowledgement.
        raw = pre + during + inactive + cancel_ack
        start = len(pre)
        cancel = len(pre) + len(during) + 3
        with self.assertRaisesRegex(
            CHECKER.ProtocolError,
            "after cancel acknowledgement",
        ):
            CHECKER.classify_protocol(raw, start, cancel)

    def test_checker_rejects_status_before_corresponding_ack(self):
        pre = inactive_stream()
        active = active_stream()
        ack = framed(PRIME.PRIME_ACK_PAYLOAD)
        inactive = framed(b"\x53\x00\x01\x00\x00\x00\x00\x00\x00")

        raw = pre + active + ack + ack + inactive
        start = len(pre)
        cancel = len(pre) + len(active) + len(ack)
        with self.assertRaisesRegex(
            CHECKER.ProtocolError,
            "after start acknowledgement",
        ):
            CHECKER.classify_protocol(raw, start, cancel)

        during = ack + active
        raw = pre + during + inactive + ack
        cancel = len(pre) + len(during)
        with self.assertRaisesRegex(
            CHECKER.ProtocolError,
            "after cancel acknowledgement",
        ):
            CHECKER.classify_protocol(raw, start, cancel)

    def test_failed_run_emits_ascii_hash_bound_raw_evidence(self):
        pre = inactive_stream()
        during = acknowledged_active_stream() + b"\x00" + active_stream()
        post = acknowledged_inactive_stream()
        raw = pre + during + post
        start = len(pre)
        cancel = len(pre) + len(during)
        failure = PRIME.PrimeRunError(
            "stream \N{EM DASH} corrupt",
            start_write_calls=1,
            start_write_bytes=5,
            cancel_write_calls=1,
            cancel_write_bytes=6,
            cancel_required=True,
            cancel_confirmed=True,
            data=raw,
            start_boundary_offset=start,
            cancel_boundary_offset=cancel,
            observed_active=True,
            elapsed_ms=1234,
            termios_before_sha256="1" * 64,
            termios_after_sha256="1" * 64,
        )

        class FakeStdout:
            def __init__(self):
                self.buffer = io.BytesIO()

        stdout = FakeStdout()
        stderr = io.StringIO()

        def fail_after_handoff():
            emit_acknowledged_handoff(time.monotonic() + 120.0)
            raise failure

        with (
            mock.patch.object(
                PRIME,
                "_open_and_prime_fixed_frozen",
                side_effect=fail_after_handoff,
            ),
            mock.patch.object(
                PRIME,
                "_install_signal_handlers",
                return_value={"saved": "handlers"},
            ),
            mock.patch.object(PRIME, "_restore_signal_handlers"),
            mock.patch.object(PRIME.sys, "argv", ["prime-helper"]),
            mock.patch.object(PRIME.sys, "stdout", stdout),
            mock.patch.object(PRIME.sys, "stderr", stderr),
        ):
            self.assertEqual(PRIME.main(), 1)

        metadata_bytes = stderr.getvalue().encode("ascii")
        self.assertEqual(stdout.buffer.getvalue(), raw)
        metadata = FAILURE_CHECKER.parse_metadata(metadata_bytes)
        report = FAILURE_CHECKER.verify_failure(metadata, raw)
        self.assertEqual(
            report["P0B_FAILURE_EVIDENCE_STATUS"],
            "verified",
        )
        self.assertEqual(
            report["P0B_FAILURE_CANCEL_CONFIRMED"],
            "yes",
        )
        self.assertNotIn("P0B_ACCEPTANCE_STATUS", report)
        with self.assertRaises(CHECKER.AcceptanceError):
            CHECKER._parse_metadata(metadata_bytes)

        altered = raw[:-1] + bytes((raw[-1] ^ 0x01,))
        with self.assertRaisesRegex(
            FAILURE_CHECKER.FailureEvidenceError,
            "SHA-256 mismatch",
        ):
            FAILURE_CHECKER.verify_failure(metadata, altered)

    def test_reset_adapter_requires_exact_r0_readback_and_metadata(self):
        metadata = {
            "R0_STATUS": "success",
            "R0_DATA_WRITE_TRANSACTIONS": "2",
            "R0_PORT1_REGISTER_DATA_WRITE_BYTES": "0",
            "R0_RESET_FINAL": "output-low-held",
            "R0_COMM_FINAL": "output-low-enabled",
            "R0_FINAL_STATE": (
                PRIME.RESET_HOLD.EXPECTED_FINAL_STATE.hex()
            ),
        }
        result = mock.Mock(raw=RESET_EVIDENCE)
        with mock.patch.object(
            PRIME.RESET_HOLD,
            "_hold_fixed_frozen_reset",
            return_value=(result, metadata),
        ) as hold:
            self.assertEqual(REAL_RESET_FALLBACK(), RESET_EVIDENCE)
        hold.assert_called_once_with()

        bad_result = mock.Mock(raw=RESET_EVIDENCE[:-1] + b"\x00")
        with (
            mock.patch.object(
                PRIME.RESET_HOLD,
                "_hold_fixed_frozen_reset",
                return_value=(bad_result, metadata),
            ),
            self.assertRaisesRegex(
                PRIME.PrimeError,
                "not the exact R-0 state",
            ),
        ):
            REAL_RESET_FALLBACK()

    def test_reset_confirmed_failure_evidence_verifies_independently(self):
        pre = inactive_stream()
        raw = pre + acknowledged_active_stream() + b"\x00"
        failure = PRIME.PrimeRunError(
            "framing lost; AUTOMATIC PCAL P0_0 RESET HOLD CONFIRMED",
            start_write_calls=1,
            start_write_bytes=5,
            cancel_write_calls=0,
            cancel_write_bytes=0,
            cancel_required=True,
            cancel_confirmed=False,
            data=raw,
            start_boundary_offset=len(pre),
            cancel_boundary_offset=0,
            observed_active=True,
            elapsed_ms=1000,
            termios_before_sha256="1" * 64,
            termios_after_sha256="1" * 64,
            reset_required=True,
            reset_fallback_calls=1,
            reset_confirmed=True,
            reset_evidence=RESET_EVIDENCE,
        )
        stderr = io.StringIO()
        with mock.patch.object(PRIME.sys, "stderr", stderr):
            emit_acknowledged_handoff(time.monotonic() + 120.0)
            PRIME._print_failure(failure)
        metadata = FAILURE_CHECKER.parse_metadata(
            stderr.getvalue().encode("ascii")
        )
        report = FAILURE_CHECKER.verify_failure(metadata, raw)
        self.assertEqual(report["P0B_FAILURE_RESET_CONFIRMED"], "yes")
        self.assertEqual(report["P0B_FAILURE_STOP_CONFIRMED"], "yes")
        self.assertNotIn("REMOVE POD POWER", metadata["P0B_ERROR"])

        altered = dict(metadata)
        altered["P0B_RESET_EVIDENCE_HEX"] = (
            RESET_EVIDENCE[:-1] + b"\x00"
        ).hex()
        altered["P0B_RESET_EVIDENCE_SHA256"] = hashlib.sha256(
            RESET_EVIDENCE[:-1] + b"\x00"
        ).hexdigest()
        with self.assertRaisesRegex(
            FAILURE_CHECKER.FailureEvidenceError,
            "exact held-reset sequence",
        ):
            FAILURE_CHECKER.verify_failure(altered, raw)

    def test_started_failure_without_timing_handoff_is_rejected(self):
        raw = inactive_stream() + acknowledged_active_stream()
        failure = PRIME.PrimeRunError(
            "synthetic post-start failure",
            start_write_calls=1,
            start_write_bytes=5,
            cancel_write_calls=0,
            cancel_write_bytes=0,
            cancel_required=True,
            cancel_confirmed=False,
            data=raw,
            start_boundary_offset=len(inactive_stream()),
            cancel_boundary_offset=0,
            observed_active=True,
            elapsed_ms=100,
            termios_before_sha256="1" * 64,
            termios_after_sha256="1" * 64,
        )
        stderr = io.StringIO()
        with mock.patch.object(PRIME.sys, "stderr", stderr):
            PRIME._print_failure(failure)
        metadata = FAILURE_CHECKER.parse_metadata(
            stderr.getvalue().encode("ascii")
        )
        with self.assertRaisesRegex(
            FAILURE_CHECKER.FailureEvidenceError,
            "lacks the complete pre-start timing handoff",
        ):
            FAILURE_CHECKER.verify_failure(metadata, raw)

    def test_ack_failure_can_preserve_complete_offered_handoff(self):
        failure = PRIME.PrimeRunError(
            "operator-visible timing acknowledgement reached EOF",
            start_write_calls=0,
            start_write_bytes=0,
            cancel_write_calls=0,
            cancel_write_bytes=0,
            cancel_required=False,
            cancel_confirmed=False,
            data=b"",
            start_boundary_offset=0,
            cancel_boundary_offset=0,
            elapsed_ms=1,
            termios_before_sha256="1" * 64,
            termios_after_sha256="1" * 64,
        )
        stderr = io.StringIO()
        deadline = time.monotonic() + 120.0
        for key, value in PRIME._prestart_handoff_metadata(deadline):
            stderr.write("{}={}\n".format(key, value))
        with mock.patch.object(PRIME.sys, "stderr", stderr):
            PRIME._print_failure(failure)
        metadata = FAILURE_CHECKER.parse_metadata(
            stderr.getvalue().encode("ascii")
        )
        self.assertNotIn(
            "P0B_PRESTART_OPERATOR_ACK_RECEIVED",
            metadata,
        )
        self.assertEqual(metadata["P0B_START_WRITE_CALLS"], "0")

    def test_descriptor_close_failure_preserves_prior_run_evidence(self):
        raw = inactive_stream() + b"\x00" + active_stream()
        original = PRIME.PrimeRunError(
            "stream failed",
            start_write_calls=1,
            start_write_bytes=5,
            cancel_write_calls=1,
            cancel_write_bytes=6,
            cancel_required=True,
            cancel_confirmed=False,
            data=raw,
            start_boundary_offset=len(inactive_stream()),
            cancel_boundary_offset=len(raw),
            observed_active=True,
            elapsed_ms=4321,
            termios_before_sha256="1" * 64,
            termios_after_sha256="2" * 64,
        )
        device_stat = mock.Mock(st_rdev=123)
        opened_stat = mock.Mock(
            st_mode=PRIME.stat.S_IFCHR,
            st_rdev=123,
        )

        def fixed_fcntl(_descriptor, operation):
            if operation == PRIME.fcntl.F_GETFL:
                return os.O_RDWR
            if operation == PRIME.fcntl.F_GETFD:
                return PRIME.fcntl.FD_CLOEXEC
            raise AssertionError("unexpected fcntl operation")

        with (
            mock.patch.object(
                PRIME.GUARD,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(PRIME.GUARD, "_require_exclusive_owner"),
            mock.patch.object(PRIME.os, "open", return_value=17),
            mock.patch.object(PRIME.os, "fstat", return_value=opened_stat),
            mock.patch.object(
                PRIME.fcntl,
                "fcntl",
                side_effect=fixed_fcntl,
            ),
            mock.patch.object(
                PRIME,
                "_prime_once_on_fd",
                side_effect=original,
            ),
            mock.patch.object(
                PRIME.os,
                "close",
                side_effect=OSError(errno.EIO, "close failed"),
            ),
        ):
            with self.assertRaises(PRIME.PrimeRunError) as caught:
                PRIME._open_and_prime_fixed_frozen()
        wrapped = caught.exception
        self.assertIn("close also failed", str(wrapped))
        self.assertEqual(wrapped.data, raw)
        self.assertEqual(
            wrapped.start_boundary_offset,
            original.start_boundary_offset,
        )
        self.assertEqual(
            wrapped.cancel_boundary_offset,
            original.cancel_boundary_offset,
        )
        self.assertEqual(wrapped.elapsed_ms, 4321)
        self.assertEqual(wrapped.termios_before_sha256, "1" * 64)
        self.assertEqual(wrapped.termios_after_sha256, "2" * 64)

    def test_cli_rejects_arguments_before_platform_access(self):
        completed = subprocess.run(
            [
                sys.executable,
                str(
                    REPO_ROOT
                    / "scripts/prime_pod3_frozen_bounded_once.py"
                ),
                "--seconds",
                "999",
            ],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(completed.returncode, 64)
        self.assertEqual(completed.stdout, b"")
        self.assertIn(b"P0B_START_WRITE_CALLS=0", completed.stderr)
        self.assertIn(b"P0B_CANCEL_WRITE_CALLS=0", completed.stderr)

    def test_signal_after_attribution_cutoff_cannot_change_evidence(self):
        metadata, raw, start, cancel = success_evidence()
        result = PRIME.PrimeResult(
            data=raw,
            start_boundary_offset=start,
            cancel_boundary_offset=cancel,
            observed_active=True,
            observed_inactive_after_cancel=True,
            start_write_calls=1,
            start_write_bytes=5,
            cancel_write_calls=1,
            cancel_write_bytes=6,
            interrupted_signum=None,
            elapsed_ms=120100,
            termios_before_sha256="1" * 64,
            termios_after_sha256="1" * 64,
        )

        class SignalInjectingBuffer(io.BytesIO):
            def write(self, data):
                PRIME._pending_signal = 15
                return super().write(data)

        class FakeStdout:
            def __init__(self):
                self.buffer = SignalInjectingBuffer()

        stdout = FakeStdout()
        stderr = io.StringIO()

        def succeed_after_handoff():
            emit_acknowledged_handoff(time.monotonic() + 120.0)
            return result

        with (
            mock.patch.object(
                PRIME,
                "_open_and_prime_fixed_frozen",
                side_effect=succeed_after_handoff,
            ),
            mock.patch.object(
                PRIME,
                "_install_signal_handlers",
                return_value={"saved": "handlers"},
            ),
            mock.patch.object(
                PRIME,
                "_restore_signal_handlers",
            ) as restore,
            mock.patch.object(PRIME.sys, "argv", ["prime-helper"]),
            mock.patch.object(PRIME.sys, "stdout", stdout),
            mock.patch.object(PRIME.sys, "stderr", stderr),
        ):
            self.assertEqual(PRIME.main(), 0)
        restore.assert_called_once_with({"saved": "handlers"})
        emitted = CHECKER._parse_metadata(stderr.getvalue().encode("ascii"))
        self.assertEqual(emitted["P0B_INTERRUPTED_SIGNAL"], "0")
        evidence = stdout.buffer.getvalue()
        start_seen, cancel_seen = CHECKER.validate_mechanical(
            emitted,
            evidence,
        )
        report = CHECKER.classify_protocol(
            evidence,
            start_seen,
            cancel_seen,
        )
        self.assertEqual(report["P0B_ACCEPTANCE_STATUS"], "pass")
        self.assertEqual(PRIME._pending_signal, 15)

    def test_inactive_active_cancel_inactive_happy_path(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            for expected, response in (
                (PRIME.PRIME_START_FRAME, acknowledged_active_stream()),
                (
                    PRIME.PRIME_CANCEL_FRAME,
                    acknowledged_inactive_stream(),
                ),
            ):
                received = bytearray()
                deadline = time.monotonic() + 1.0
                while len(received) < len(expected):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return
                    readable, _, _ = select.select(
                        [master], [], [], remaining
                    )
                    if not readable:
                        return
                    try:
                        received.extend(os.read(master, 4096))
                    except OSError as exc:
                        if exc.errno != errno.EIO:
                            raise
                observed.append(bytes(received))
                os.write(master, response)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.12),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(
                    PRIME,
                    "APPLICATION_FRESHNESS_SECONDS",
                    0.2,
                ),
            ):
                result = PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=lambda _deadline: None,
                )
            thread.join(timeout=1.0)
            self.assertFalse(thread.is_alive())
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertTrue(result.observed_active)
            self.assertTrue(result.observed_inactive_after_cancel)
            self.assertEqual(result.start_write_calls, 1)
            self.assertEqual(result.start_write_bytes, 5)
            self.assertEqual(result.cancel_write_calls, 1)
            self.assertEqual(result.cancel_write_bytes, 6)
            self.assertEqual(termios.tcgetattr(slave), before)
            self.reset_fallback.assert_not_called()
        finally:
            os.close(slave)
            os.close(master)

    def test_termios_restore_failure_preserves_raw_and_write_evidence(self):
        master, slave = pty.openpty()
        real_tcsetattr = termios.tcsetattr
        set_calls = 0

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            for expected, response in (
                (PRIME.PRIME_START_FRAME, acknowledged_active_stream()),
                (
                    PRIME.PRIME_CANCEL_FRAME,
                    acknowledged_inactive_stream(),
                ),
            ):
                received = os.read(master, 4096)
                if received != expected:
                    return
                os.write(master, response)

        def fail_only_restore(descriptor, when, attributes):
            nonlocal set_calls
            set_calls += 1
            if set_calls == 2:
                raise OSError(errno.EIO, "restore failed")
            return real_tcsetattr(descriptor, when, attributes)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(
                    PRIME.termios,
                    "tcsetattr",
                    side_effect=fail_only_restore,
                ),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            failure = caught.exception
            self.assertEqual(set_calls, 2)
            self.assertTrue(failure.cancel_confirmed)
            self.assertEqual(failure.start_write_bytes, 5)
            self.assertEqual(failure.cancel_write_bytes, 6)
            self.assertGreater(len(failure.data), 0)
            self.assertGreater(failure.start_boundary_offset, 0)
            self.assertGreater(
                failure.cancel_boundary_offset,
                failure.start_boundary_offset,
            )
            self.assertRegex(
                failure.termios_before_sha256,
                r"^[0-9a-f]{64}$",
            )
            self.assertEqual(failure.termios_after_sha256, "")
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_start_write_failure_still_attempts_exact_cancel_once(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        real_write = os.write
        calls = []

        def feeder():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            time.sleep(0.04)
            real_write(
                master,
                acknowledged_inactive_stream(),
            )

        def fixed_write(_descriptor, data):
            calls.append(data)
            if data == PRIME.PRIME_START_FRAME:
                raise OSError(errno.EIO, "ambiguous start write")
            return len(data)

        thread = threading.Thread(target=feeder)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.08),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    side_effect=fixed_write,
                ),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(
                calls,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertEqual(caught.exception.start_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_bytes, 6)
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_exception_immediately_after_start_still_reaches_cancel(self):
        master, slave = pty.openpty()
        real_write = os.write
        real_monotonic = time.monotonic
        calls = []
        start_returned = False
        injected = False

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            for expected, response in (
                (PRIME.PRIME_START_FRAME, acknowledged_active_stream()),
                (PRIME.PRIME_CANCEL_FRAME, acknowledged_inactive_stream()),
            ):
                try:
                    received = os.read(master, 4096)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        return
                    raise
                if received != expected:
                    return
                real_write(master, response)

        def fixed_write(descriptor, data):
            nonlocal start_returned
            calls.append(data)
            written = real_write(descriptor, data)
            if data == PRIME.PRIME_START_FRAME:
                start_returned = True
            return written

        def faulting_monotonic():
            nonlocal injected
            if start_returned and not injected:
                injected = True
                raise RuntimeError("post-start clock fault")
            return real_monotonic()

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.2),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    side_effect=fixed_write,
                ),
                mock.patch.object(
                    PRIME.time,
                    "monotonic",
                    side_effect=faulting_monotonic,
                ),
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "post-start clock fault",
                ) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertTrue(injected)
            self.assertEqual(
                calls,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertEqual(caught.exception.start_write_bytes, 5)
            self.assertEqual(caught.exception.cancel_write_bytes, 6)
            self.assertTrue(caught.exception.cancel_confirmed)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_ambiguous_start_without_post_start_traffic_withholds_cancel(self):
        master, slave = pty.openpty()
        real_write = os.write
        calls = []
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(master, inactive_stream()),
            )
        )
        feeder.start()

        def ambiguous_start(_descriptor, data):
            calls.append(data)
            raise OSError(errno.EIO, "ambiguous start write")

        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.06),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    side_effect=ambiguous_start,
                ),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(calls, [PRIME.PRIME_START_FRAME])
            self.assertEqual(caught.exception.start_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertIn(
                "fresh post-start application evidence was not observed",
                str(caught.exception),
            )
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_framing_loss_zero_cancel_asserts_reset_once(self):
        events = []
        real_tcsetattr = termios.tcsetattr

        def tracked_tcsetattr(descriptor, when, attributes):
            events.append("termios")
            return real_tcsetattr(descriptor, when, attributes)

        def confirm_reset():
            events.append("reset")
            return RESET_EVIDENCE

        self.reset_fallback.side_effect = confirm_reset
        with mock.patch.object(
            PRIME.termios,
            "tcsetattr",
            side_effect=tracked_tcsetattr,
        ):
            failure, observed = self._run_corrupt_sequence(
                b"\x00",
                b"",
                recovery_seconds=0.08,
            )
        self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
        self.assertEqual(failure.start_write_calls, 1)
        self.assertEqual(failure.cancel_write_calls, 0)
        self.assertFalse(failure.cancel_confirmed)
        self.assertTrue(failure.reset_required)
        self.assertEqual(failure.reset_fallback_calls, 1)
        self.assertTrue(failure.reset_confirmed)
        self.assertEqual(failure.reset_evidence, RESET_EVIDENCE)
        self.reset_fallback.assert_called_once_with()
        self.assertEqual(events, ["termios", "reset", "termios"])
        self.assertIn("RESET HOLD CONFIRMED", str(failure))
        self.assertNotIn("REMOVE POD POWER", str(failure))

    def test_framing_loss_and_reset_failure_requires_power_removal(self):
        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            b"",
            recovery_seconds=0.08,
        )
        self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
        self.assertEqual(failure.cancel_write_calls, 0)
        self.assertTrue(failure.reset_required)
        self.assertEqual(failure.reset_fallback_calls, 1)
        self.assertFalse(failure.reset_confirmed)
        self.assertEqual(failure.reset_evidence, b"")
        self.reset_fallback.assert_called_once_with()
        self.assertIn("REMOVE POD POWER", str(failure))

    def test_signal_request_during_interval_shortens_to_cancel(self):
        master, slave = pty.openpty()
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            received = os.read(master, 4096)
            observed.append(received)
            os.write(master, acknowledged_active_stream())
            time.sleep(0.03)
            PRIME._pending_signal = 2
            received = os.read(master, 4096)
            observed.append(received)
            os.write(master, acknowledged_inactive_stream())

        thread = threading.Thread(target=emulator)
        thread.start()
        started = time.monotonic()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 5.0),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(PRIME, "POLL_SECONDS", 0.01),
            ):
                result = PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertLess(time.monotonic() - started, 1.0)
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertEqual(result.interrupted_signum, 2)
            self.assertTrue(result.observed_inactive_after_cancel)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_active_precondition_refuses_start(self):
        master, slave = pty.openpty()
        real_write = os.write
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(master, active_stream()),
            )
        )
        feeder.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.08),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "inactive prime state",
                ):
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            writer.assert_not_called()
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_signal_arriving_at_write_boundary_prevents_start(self):
        master, slave = pty.openpty()
        real_write = os.write
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(master, inactive_stream()),
            )
        )
        feeder.start()

        def signal_at_writable(_descriptor):
            PRIME._pending_signal = 15

        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(
                    PRIME,
                    "_wait_writable",
                    side_effect=signal_at_writable,
                ),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            writer.assert_not_called()
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertFalse(caught.exception.cancel_required)
            self.assertEqual(caught.exception.signum, 15)
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_signal_during_final_prestart_parse_prevents_start(self):
        master, slave = pty.openpty()
        real_write = os.write
        real_parse = PRIME._application_payloads
        parse_calls = 0
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(master, inactive_stream()),
            )
        )
        feeder.start()

        def signal_during_final_parse(data):
            nonlocal parse_calls
            parse_calls += 1
            parsed = real_parse(data)
            if parse_calls == 5:
                PRIME._pending_signal = 15
            return parsed

        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(
                    PRIME,
                    "_application_payloads",
                    side_effect=signal_during_final_parse,
                ),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
                self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "after final pre-start parse",
                ) as caught,
            ):
                PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=lambda _deadline: None,
                )
            self.assertEqual(parse_calls, 5)
            writer.assert_not_called()
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertFalse(caught.exception.cancel_required)
            self.assertEqual(caught.exception.signum, 15)
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_owner_change_during_final_prestart_parse_prevents_start(self):
        master, slave = pty.openpty()
        real_write = os.write
        real_parse = PRIME._application_payloads
        parse_calls = 0
        owner_lost = False
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(master, inactive_stream()),
            )
        )
        feeder.start()

        def lose_owner_during_final_parse(data):
            nonlocal parse_calls, owner_lost
            parse_calls += 1
            parsed = real_parse(data)
            if parse_calls == 5:
                owner_lost = True
            return parsed

        def owner_check():
            if owner_lost:
                raise PRIME.PrimeError("injected owner change")

        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(
                    PRIME,
                    "_application_payloads",
                    side_effect=lose_owner_during_final_parse,
                ),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
                self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "injected owner change",
                ) as caught,
            ):
                PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=lambda _deadline: None,
                    owner_check=owner_check,
                )
            self.assertEqual(parse_calls, 5)
            writer.assert_not_called()
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertFalse(caught.exception.cancel_required)
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_owner_change_during_final_cancel_parse_withholds_cancel(self):
        master, slave = pty.openpty()
        real_write = os.write
        real_parse = PRIME._application_payloads
        parse_calls = 0
        owner_lost = False
        observed = []

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            start = os.read(master, 4096)
            observed.append(start)
            if start != PRIME.PRIME_START_FRAME:
                return
            real_write(master, acknowledged_active_stream())
            readable, _, _ = select.select([master], [], [], 0.3)
            if readable:
                observed.append(os.read(master, 4096))

        def lose_owner_during_final_cancel_parse(data):
            nonlocal parse_calls, owner_lost
            parse_calls += 1
            parsed = real_parse(data)
            if parse_calls == 7:
                owner_lost = True
            return parsed

        def owner_check():
            if owner_lost:
                raise PRIME.PrimeError("injected cancel-boundary owner change")

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(
                    PRIME,
                    "_application_payloads",
                    side_effect=lose_owner_during_final_cancel_parse,
                ),
                self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "injected cancel-boundary owner change",
                ) as caught,
            ):
                PRIME._prime_once_on_fd(
                    slave,
                    timing_handoff=lambda _deadline: None,
                    owner_check=owner_check,
                )
            self.assertEqual(parse_calls, 7)
            self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
            self.assertEqual(caught.exception.start_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertTrue(caught.exception.cancel_required)
            self.assertFalse(caught.exception.cancel_confirmed)
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_bootloader_frame_during_writable_wait_prevents_start(self):
        master, slave = pty.openpty()
        real_write = os.write
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(master, inactive_stream()),
            )
        )
        feeder.start()
        bootloader_text = b"BL: command mode"
        bootloader_frame = framed(
            b"\x07"
            + bytes((len(bootloader_text),))
            + bootloader_text
        )

        def inject_mode_change(_descriptor):
            real_write(master, bootloader_frame)

        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(
                    PRIME,
                    "_wait_writable",
                    side_effect=inject_mode_change,
                ),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "non-firmware diagnostic",
                ) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            writer.assert_not_called()
            self.assertEqual(caught.exception.start_write_calls, 0)
            self.assertFalse(caught.exception.cancel_required)
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_stale_prime_ack_before_start_is_rejected(self):
        master, slave = pty.openpty()
        real_write = os.write
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.01),
                real_write(
                    master,
                    inactive_stream()
                    + framed(PRIME.PRIME_ACK_PAYLOAD),
                ),
            )
        )
        feeder.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.08),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "stale prime acknowledgement",
                ):
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            writer.assert_not_called()
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_bootloader_frame_during_cancel_wait_withholds_cancel(self):
        master, slave = pty.openpty()
        real_write = os.write
        bootloader_text = b"BL: command mode"
        bootloader_frame = framed(
            b"\x07"
            + bytes((len(bootloader_text),))
            + bootloader_text
        )
        waits = 0

        def writable_boundary(_descriptor):
            nonlocal waits
            waits += 1
            if waits == 3:
                real_write(master, bootloader_frame)

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            try:
                if os.read(master, 4096) == PRIME.PRIME_START_FRAME:
                    real_write(master, acknowledged_active_stream())
            except OSError as exc:
                if exc.errno != errno.EIO:
                    raise

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(
                    PRIME,
                    "_wait_writable",
                    side_effect=writable_boundary,
                ),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            writer.assert_called_once_with(slave, PRIME.PRIME_START_FRAME)
            self.assertEqual(caught.exception.start_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_stray_byte_after_active_relocks_then_cancels_once(self):
        master, slave = pty.openpty()
        observed = []
        injected = (
            b"\x00"
            + framed(b"\x41\x0a\x15\x0a\x10\x0a\x20\x09\x01")
            + framed(b"\x53\x01\x01\x00\x00\x00\x00\x00\x00")
        )

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            start = os.read(master, 4096)
            observed.append(start)
            if start != PRIME.PRIME_START_FRAME:
                return
            os.write(master, acknowledged_active_stream())
            time.sleep(0.02)
            os.write(master, injected)
            readable, _, _ = select.select([master], [], [], 1.0)
            if not readable:
                return
            cancel = os.read(master, 4096)
            observed.append(cancel)
            if cancel == PRIME.PRIME_CANCEL_FRAME:
                os.write(master, acknowledged_inactive_stream())

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 1.0),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(PRIME, "POLL_SECONDS", 0.01),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            failure = caught.exception
            self.assertEqual(failure.start_write_calls, 1)
            self.assertEqual(failure.cancel_write_calls, 1)
            self.assertEqual(
                failure.cancel_write_bytes,
                len(PRIME.PRIME_CANCEL_FRAME),
            )
            self.assertTrue(failure.cancel_confirmed)
            self.assertNotIn("REMOVE POD POWER", str(failure))
            self.assertIn(injected, failure.data)
            self.assertGreater(failure.start_boundary_offset, 0)
            self.assertGreater(
                failure.cancel_boundary_offset,
                failure.start_boundary_offset,
            )
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_crc_failure_relocks_then_cancels_but_run_stays_failed(self):
        valid = framed(b"\x41\x0a\x15\x0a\x10\x0a\x20\x09\x01")
        crc_bad = valid[:-1] + bytes((valid[-1] ^ 0x01,))
        failure, observed = self._run_corrupt_sequence(
            crc_bad,
            active_stream(),
        )
        self.assertEqual(
            observed,
            [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
        )
        self.assertTrue(failure.cancel_confirmed)
        self.assertIn("CRC failure", str(failure))
        self.assertIn(crc_bad, failure.data)
        self.assertNotIn("REMOVE POD POWER", str(failure))

    def test_each_known_malformed_frame_relocks_then_cancels(self):
        malformed_payloads = {
            "temperature": b"\x41",
            "prime-status": b"\x53\x02\x01\x00\x00\x00\x00\x00\x00",
            "link-status": b"\x54",
            "application-status": b"\x55",
        }
        for label, payload in malformed_payloads.items():
            with self.subTest(label=label):
                malformed = framed(payload)
                failure, observed = self._run_corrupt_sequence(
                    malformed,
                    active_stream(),
                )
                self.assertEqual(
                    observed,
                    [
                        PRIME.PRIME_START_FRAME,
                        PRIME.PRIME_CANCEL_FRAME,
                    ],
                )
                self.assertTrue(failure.cancel_confirmed)
                self.assertIn("invalid reviewed", str(failure))
                self.assertIn(malformed, failure.data)
                with self.assertRaises(CHECKER.ProtocolError):
                    CHECKER._validate_payload(payload)

    def test_two_malformed_known_frames_do_not_form_recovery_lock(self):
        malformed_pair = framed(b"\x41") + framed(b"\x54")
        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            malformed_pair,
            recovery_seconds=0.08,
        )
        self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
        self.assertEqual(failure.cancel_write_calls, 0)
        self.assertIn("did not re-lock", str(failure))
        self.assertIn("REMOVE POD POWER", str(failure))

    def test_bootloader_evidence_after_corruption_blocks_cancel(self):
        bootloader_text = b"BL: command mode"
        bootloader = framed(
            b"\x07"
            + bytes((len(bootloader_text),))
            + bootloader_text
        )
        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            bootloader + active_stream(),
            recovery_seconds=0.08,
        )
        self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
        self.assertEqual(failure.cancel_write_calls, 0)
        self.assertFalse(failure.cancel_confirmed)
        self.assertIn("non-firmware diagnostic", str(failure))
        self.assertIn("REMOVE POD POWER", str(failure))

    def test_silence_or_one_valid_frame_is_not_enough_to_cancel(self):
        for label, recovery_tail in (
            ("silence", b""),
            ("one-frame", framed(b"\x54" + (b"\x00" * 21))),
        ):
            with self.subTest(label=label):
                failure, observed = self._run_corrupt_sequence(
                    b"\x00",
                    recovery_tail,
                    recovery_seconds=0.08,
                )
                self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
                self.assertEqual(failure.cancel_write_calls, 0)
                self.assertFalse(failure.cancel_confirmed)
                self.assertIn("did not re-lock", str(failure))
                self.assertIn("REMOVE POD POWER", str(failure))

    def test_recovered_lock_must_remain_clean_through_cancel_boundary(self):
        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            active_stream()
            + b"\x00"
            + framed(b"\x54" + (b"\x00" * 21)),
            recovery_seconds=0.08,
        )
        self.assertEqual(observed, [PRIME.PRIME_START_FRAME])
        self.assertEqual(failure.cancel_write_calls, 0)
        self.assertIn("did not re-lock", str(failure))

        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            active_stream() + b"\x00" + active_stream(),
            recovery_seconds=0.08,
        )
        self.assertEqual(
            observed,
            [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
        )
        self.assertTrue(failure.cancel_confirmed)

    def test_latest_post_cancel_state_must_be_inactive(self):
        cancel_response = (
            acknowledged_inactive_stream()
            + framed(b"\x53\x01\x01\x00\x00\x00\x00\x00\x00")
        )
        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            active_stream(),
            recovery_seconds=0.08,
            cancel_response=cancel_response,
        )
        self.assertEqual(
            observed,
            [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
        )
        self.assertEqual(failure.cancel_write_calls, 1)
        self.assertFalse(failure.cancel_confirmed)
        self.assertIn("REMOVE POD POWER", str(failure))

        # Even forged positive metadata cannot make the independent failure
        # checker accept an inactive-then-active post-cancel sequence.
        failure.cancel_confirmed = True
        failure.reset_required = False
        failure.reset_fallback_calls = 0
        stderr = io.StringIO()
        with mock.patch.object(PRIME.sys, "stderr", stderr):
            emit_acknowledged_handoff(time.monotonic() + 120.0)
            PRIME._print_failure(failure)
        metadata = FAILURE_CHECKER.parse_metadata(
            stderr.getvalue().encode("ascii")
        )
        with self.assertRaisesRegex(
            FAILURE_CHECKER.FailureEvidenceError,
            "latest post-cancel prime state",
        ):
            FAILURE_CHECKER.verify_failure(metadata, failure.data)

    def test_clean_run_also_rejects_inactive_then_active_after_cancel(self):
        master, slave = pty.openpty()
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            start = os.read(master, 4096)
            observed.append(start)
            if start != PRIME.PRIME_START_FRAME:
                return
            os.write(master, acknowledged_active_stream())
            cancel = os.read(master, 4096)
            observed.append(cancel)
            if cancel == PRIME.PRIME_CANCEL_FRAME:
                os.write(
                    master,
                    acknowledged_inactive_stream()
                    + framed(
                        b"\x53\x01\x01\x00\x00\x00\x00\x00\x00"
                    ),
                )

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.08),
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "latest post-cancel prime state",
                ) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertFalse(caught.exception.cancel_confirmed)
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_recovery_wait_covers_more_than_half_of_full_cadence(self):
        self.assertGreaterEqual(
            PRIME.APPLICATION_RECOVERY_SECONDS,
            12.0,
        )
        started = time.monotonic()
        failure, observed = self._run_corrupt_sequence(
            b"\x00",
            active_stream(),
            tail_delay=0.07,
            recovery_seconds=0.12,
        )
        self.assertGreaterEqual(time.monotonic() - started, 0.06)
        self.assertEqual(
            observed,
            [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
        )
        self.assertTrue(failure.cancel_confirmed)

    def test_signal_during_cancel_wait_is_recorded_and_cancel_completes(self):
        master, slave = pty.openpty()
        real_write = os.write
        observed = []
        waits = 0

        def writable_boundary(_descriptor):
            nonlocal waits
            waits += 1
            if waits == 3:
                PRIME._pending_signal = 15

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            for expected, response in (
                (PRIME.PRIME_START_FRAME, acknowledged_active_stream()),
                (PRIME.PRIME_CANCEL_FRAME, acknowledged_inactive_stream()),
            ):
                try:
                    received = os.read(master, 4096)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        return
                    raise
                observed.append(received)
                if received != expected:
                    return
                real_write(master, response)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
                mock.patch.object(
                    PRIME,
                    "_wait_writable",
                    side_effect=writable_boundary,
                ),
            ):
                result = PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertEqual(result.interrupted_signum, 15)
            self.assertTrue(result.observed_inactive_after_cancel)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_signal_after_cancel_write_is_recorded(self):
        master, slave = pty.openpty()
        observed = []

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            start = os.read(master, 4096)
            observed.append(start)
            if start != PRIME.PRIME_START_FRAME:
                return
            os.write(master, acknowledged_active_stream())
            cancel = os.read(master, 4096)
            observed.append(cancel)
            if cancel != PRIME.PRIME_CANCEL_FRAME:
                return
            PRIME._pending_signal = 15
            os.write(master, acknowledged_inactive_stream())

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.05),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.2),
            ):
                result = PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(
                observed,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertEqual(result.interrupted_signum, 15)
            self.assertTrue(result.observed_inactive_after_cancel)
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_queued_pre_cancel_inactive_is_not_stop_confirmation(self):
        master, slave = pty.openpty()

        def emulator():
            time.sleep(0.01)
            os.write(master, inactive_stream())
            start = os.read(master, 4096)
            if start != PRIME.PRIME_START_FRAME:
                return
            os.write(master, acknowledged_active_stream())
            # This inactive report precedes the cancel boundary. There is
            # deliberately no post-cancel inactive report.
            time.sleep(0.02)
            os.write(
                master,
                framed(b"\x53\x00\x01\x00\x00\x00\x00\x00\x00"),
            )
            if os.read(master, 4096) == PRIME.PRIME_CANCEL_FRAME:
                os.write(master, framed(PRIME.PRIME_ACK_PAYLOAD))

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.08),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.06),
            ):
                with self.assertRaisesRegex(
                    PRIME.PrimeRunError,
                    "post-cancel prime state",
                ) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(caught.exception.start_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_calls, 1)
            self.assertFalse(caught.exception.cancel_confirmed)
            self.reset_fallback.assert_called_once_with()
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_cancel_write_failure_is_not_retried(self):
        master, slave = pty.openpty()
        real_write = os.write
        calls = []

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            deadline = time.monotonic() + 1.0
            while time.monotonic() < deadline:
                readable, _, _ = select.select([master], [], [], 0.05)
                if readable:
                    try:
                        if os.read(master, 4096) == PRIME.PRIME_START_FRAME:
                            real_write(master, acknowledged_active_stream())
                            return
                    except OSError as exc:
                        if exc.errno != errno.EIO:
                            raise

        def fixed_write(_descriptor, data):
            calls.append(data)
            if data == PRIME.PRIME_CANCEL_FRAME:
                raise OSError(errno.EIO, "ambiguous cancel write")
            return real_write(_descriptor, data)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.06),
                mock.patch.object(PRIME, "POST_CANCEL_SECONDS", 0.04),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    side_effect=fixed_write,
                ),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(
                calls,
                [PRIME.PRIME_START_FRAME, PRIME.PRIME_CANCEL_FRAME],
            )
            self.assertEqual(caught.exception.cancel_write_calls, 1)
            self.assertEqual(caught.exception.cancel_write_bytes, 0)
            self.reset_fallback.assert_called_once_with()
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_stale_application_evidence_withholds_unknown_mode_cancel(self):
        master, slave = pty.openpty()
        real_write = os.write
        calls = []

        def emulator():
            time.sleep(0.01)
            real_write(master, inactive_stream())
            try:
                if os.read(master, 4096) == PRIME.PRIME_START_FRAME:
                    real_write(master, acknowledged_active_stream())
            except OSError as exc:
                if exc.errno != errno.EIO:
                    raise

        def fixed_write(_descriptor, data):
            calls.append(data)
            return real_write(_descriptor, data)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(PRIME, "PRECONDITION_SECONDS", 0.2),
                mock.patch.object(PRIME, "PRIME_INTERVAL_SECONDS", 0.1),
                mock.patch.object(
                    PRIME,
                    "APPLICATION_FRESHNESS_SECONDS",
                    0.02,
                ),
                mock.patch.object(
                    PRIME.os,
                    "write",
                    side_effect=fixed_write,
                ),
            ):
                with self.assertRaises(PRIME.PrimeRunError) as caught:
                    PRIME._prime_once_on_fd(
                        slave,
                        timing_handoff=lambda _deadline: None,
                    )
            self.assertEqual(calls, [PRIME.PRIME_START_FRAME])
            self.assertEqual(caught.exception.cancel_write_calls, 0)
            self.assertIn("REMOVE POD POWER", str(caught.exception))
        finally:
            thread.join(timeout=1.0)
            os.close(slave)
            os.close(master)


if __name__ == "__main__":
    unittest.main()
