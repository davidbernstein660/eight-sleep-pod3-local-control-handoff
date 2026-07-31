#!/usr/bin/env python3
"""Host-only PTY and source-boundary tests for the A-0 helper."""

import errno
import fcntl
import importlib.util
import os
import pathlib
import pty
import select
import subprocess
import sys
import termios
import threading
import types
import unittest
from unittest import mock


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (
    REPO_ROOT
    / "scripts"
    / "capture_pod3_frozen_application_passive.py"
)

SPEC = importlib.util.spec_from_file_location("pod3_a0_capture", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load A-0 helper")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class PtyFixture:
    def __init__(self):
        self.master, initial_slave = pty.openpty()
        self.slave_path = os.ttyname(initial_slave)
        os.close(initial_slave)
        self.reader = os.open(
            self.slave_path,
            os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK,
        )

    def close(self):
        os.close(self.reader)
        os.close(self.master)


class EventWriter:
    def __init__(self, descriptor, payload):
        self.descriptor = descriptor
        self.payload = payload
        self.release = threading.Event()
        self.errors = []
        self.thread = threading.Thread(target=self._run)

    def _run(self):
        if not self.release.wait(timeout=1):
            self.errors.append(AssertionError("writer was not released"))
            return
        try:
            os.write(self.descriptor, self.payload)
        except BaseException as exc:
            self.errors.append(exc)

    def start(self):
        self.thread.start()

    def finish(self, testcase):
        self.release.set()
        self.thread.join(timeout=1)
        testcase.assertFalse(self.thread.is_alive())
        if self.errors:
            raise self.errors[0]


class ApplicationPassiveCaptureTests(unittest.TestCase):
    def test_source_has_no_uart_transmit_primitive_or_runtime_override(self):
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "os.O_WRONLY",
            "os.O_RDWR",
            "os.write(",
            "TCSBRK",
            "TIOCSTI",
            "TIOCMSET",
            "fcntl.ioctl",
            "tcsendbreak",
            "tcflow",
            "subprocess",
            "argparse",
            "dataclasses",
        ):
            self.assertNotIn(forbidden, text)
        self.assertIn('FROZEN_DEVICE = "/dev/ttymxc2"', text)
        self.assertIn("CAPTURE_SECONDS = 180.0", text)
        self.assertIn("CAPTURE_MAX_BYTES = 1024 * 1024", text)
        self.assertIn("os.O_RDONLY", text)
        self.assertIn("os.O_NOCTTY", text)
        self.assertIn('CAPYBARA_MASK = "/etc/systemd/system/capybara.service"', text)
        self.assertIn('"Eight.Capybara"', text)
        self.assertIn('"frankenfirmware"', text)
        self.assertLess(
            text.index("result, metadata = _open_and_capture_fixed_frozen()"),
            text.index("sys.stdout.buffer.write(result.data)"),
        )

    def test_production_cli_rejects_every_argument_before_platform_checks(self):
        completed = subprocess.run(
            [sys.executable, str(SOURCE), "--unexpected"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(completed.returncode, 64)
        self.assertEqual(completed.stdout, b"")
        self.assertEqual(
            completed.stderr,
            (
                b"A0_STATUS=failed\n"
                b"A0_ERROR=production helper accepts no arguments\n"
            ),
        )

    def test_fixed_read_attributes_are_raw_38400_without_flow_or_hangup(self):
        fixture = PtyFixture()
        try:
            original = termios.tcgetattr(fixture.reader)
            configured = MODULE._configured_read_attributes(original)
            self.assertEqual(configured[0], 0)
            self.assertEqual(configured[1], 0)
            self.assertEqual(configured[3], 0)
            self.assertEqual(configured[2] & termios.CSIZE, termios.CS8)
            self.assertNotEqual(configured[2] & termios.CREAD, 0)
            self.assertNotEqual(configured[2] & termios.CLOCAL, 0)
            self.assertEqual(configured[2] & termios.PARENB, 0)
            self.assertEqual(configured[2] & termios.PARODD, 0)
            self.assertEqual(configured[2] & termios.CSTOPB, 0)
            self.assertEqual(configured[2] & termios.HUPCL, 0)
            self.assertEqual(
                configured[2] & getattr(termios, "CRTSCTS", 0),
                0,
            )
            self.assertEqual(configured[4], termios.B38400)
            self.assertEqual(configured[5], termios.B38400)
            self.assertEqual(configured[6][termios.VMIN], 0)
            self.assertEqual(configured[6][termios.VTIME], 0)
        finally:
            fixture.close()

    def test_vendor_process_scan_rejects_exact_managed_or_native_owner(self):
        for executable in ("Eight.Capybara", "frankenfirmware"):
            with (
                mock.patch.object(
                    MODULE.glob,
                    "glob",
                    return_value=["/proc/123"],
                ),
                mock.patch.object(
                    MODULE.os.path,
                    "realpath",
                    return_value="/opt/eight/bin/{}".format(executable),
                ),
            ):
                with self.assertRaisesRegex(
                    MODULE.CaptureError,
                    "forbidden vendor hardware process",
                ):
                    MODULE._require_vendor_hardware_processes_absent()

    def test_exclusive_owner_rejects_unexpected_self_descriptor(self):
        fixture = PtyFixture()
        duplicate = os.open(
            fixture.slave_path,
            os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK,
        )
        try:
            with self.assertRaisesRegex(
                MODULE.CaptureError,
                "unexpected Frozen UART descriptor",
            ):
                MODULE._require_exclusive_owner(
                    os.fstat(fixture.reader).st_rdev,
                    allowed_self_descriptors=(fixture.reader,),
                )
        finally:
            os.close(duplicate)
            fixture.close()

    def test_rejects_non_read_only_descriptor(self):
        fixture = PtyFixture()
        try:
            read_write = os.open(
                fixture.slave_path,
                os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK,
            )
            try:
                with self.assertRaisesRegex(
                    MODULE.CaptureError,
                    "descriptor is not read-only",
                ):
                    MODULE._capture_from_read_only_fd(
                        read_write,
                        0.01,
                        16,
                    )
            finally:
                os.close(read_write)
        finally:
            fixture.close()

    def test_outer_path_opens_captures_closes_and_reports_fixed_metadata(self):
        master, initial_slave = pty.openpty()
        slave_path = os.ttyname(initial_slave)
        device_stat = os.fstat(initial_slave)
        os.close(initial_slave)
        payload = b"\x7e\x08FW: A0\r\n\x00\x00"
        writer = EventWriter(master, payload)
        saw_configured_post_open_gate = []

        def inspect_owner_gate(_target_rdev, allowed_self_descriptors=()):
            if allowed_self_descriptors:
                attributes = termios.tcgetattr(allowed_self_descriptors[0])
                self.assertEqual(attributes[0], 0)
                self.assertEqual(attributes[1], 0)
                self.assertEqual(attributes[3], 0)
                saw_configured_post_open_gate.append(True)
                writer.release.set()

        writer.start()
        try:
            with (
                mock.patch.object(
                    MODULE,
                    "_validate_fixed_platform",
                    return_value=device_stat,
                ),
                mock.patch.object(MODULE, "FROZEN_DEVICE", slave_path),
                mock.patch.object(MODULE, "CAPTURE_SECONDS", 0.20),
                mock.patch.object(MODULE, "CAPTURE_MAX_BYTES", 4096),
                mock.patch.object(
                    MODULE,
                    "_require_exclusive_owner",
                    side_effect=inspect_owner_gate,
                ),
            ):
                result, metadata = MODULE._open_and_capture_fixed_frozen()
            writer.finish(self)
            self.assertEqual(result.data, payload)
            self.assertTrue(saw_configured_post_open_gate)
            self.assertEqual(metadata["A0_STATUS"], "success")
            self.assertEqual(metadata["A0_DEVICE"], slave_path)
            self.assertEqual(metadata["A0_BAUD"], "38400")
            self.assertEqual(metadata["A0_BYTES"], str(len(payload)))
            self.assertEqual(
                metadata["A0_INPUT_FLUSH"],
                "post-raw-TCIFLUSH-before-capture",
            )
            self.assertEqual(
                metadata["A0_OWNER_GATES"],
                "pre-open,"
                "during-each-poll-first-post-raw-pre-read,"
                "post-close",
            )
            self.assertEqual(
                metadata["A0_VENDOR_HARDWARE_PROCESS_GATES"],
                "pre-open,"
                "during-each-poll-first-post-raw-pre-read,"
                "post-close",
            )
            self.assertEqual(metadata["A0_UNEXPECTED_OWNER_OBSERVED"], "no")
            self.assertEqual(
                metadata["A0_UART_TRANSMIT_PATH"],
                "no-userspace-write-primitive",
            )
            self.assertGreater(int(metadata["A0_DURING_OWNER_CHECKS"]), 1)
            self.assertEqual(
                metadata["A0_TERMIOS_BEFORE_SHA256"],
                metadata["A0_TERMIOS_AFTER_SHA256"],
            )

            fcntl.fcntl(
                master,
                fcntl.F_SETFL,
                fcntl.fcntl(master, fcntl.F_GETFL) | os.O_NONBLOCK,
            )
            try:
                echoed = os.read(master, 4096)
            except OSError as exc:
                if exc.errno not in (
                    errno.EAGAIN,
                    errno.EWOULDBLOCK,
                    errno.EIO,
                ):
                    raise
                echoed = b""
            self.assertEqual(echoed, b"")
        finally:
            if writer.thread.is_alive():
                writer.finish(self)
            os.close(master)

    def test_captures_input_and_restores_termios_without_echo(self):
        fixture = PtyFixture()
        payload = b"FW: passive telemetry\r\n"
        before = termios.tcgetattr(fixture.reader)
        writer = EventWriter(fixture.master, payload)
        real_tcflush = termios.tcflush

        def flush_then_release(descriptor, queue):
            real_tcflush(descriptor, queue)
            writer.release.set()

        writer.start()
        try:
            with mock.patch.object(
                MODULE.termios,
                "tcflush",
                side_effect=flush_then_release,
            ):
                result = MODULE._capture_from_read_only_fd(
                    fixture.reader,
                    0.25,
                    4096,
                )
            writer.finish(self)
            self.assertEqual(result.data, payload)
            self.assertEqual(result.stop_reason, "timeout")
            self.assertEqual(
                result.termios_before_sha256,
                result.termios_after_sha256,
            )
            self.assertEqual(termios.tcgetattr(fixture.reader), before)

            fcntl.fcntl(
                fixture.master,
                fcntl.F_SETFL,
                fcntl.fcntl(fixture.master, fcntl.F_GETFL) | os.O_NONBLOCK,
            )
            try:
                echoed = os.read(fixture.master, 4096)
            except OSError as exc:
                if exc.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                    raise
                echoed = b""
            self.assertEqual(echoed, b"")
        finally:
            if writer.thread.is_alive():
                writer.finish(self)
            fixture.close()

    def test_pre_raw_crlf_is_flushed_and_post_flush_bytes_remain_exact(self):
        fixture = PtyFixture()
        before = termios.tcgetattr(fixture.reader)
        discarded = b"discard this\r\n"
        payload = b"keep this\r\n\x00\xff"
        os.write(fixture.master, discarded)
        readable, _, _ = select.select([fixture.reader], [], [], 1)
        self.assertTrue(readable)
        writer = EventWriter(fixture.master, payload)
        real_tcflush = termios.tcflush

        def flush_then_release(descriptor, queue):
            self.assertEqual(queue, termios.TCIFLUSH)
            real_tcflush(descriptor, queue)
            writer.release.set()

        writer.start()
        try:
            with mock.patch.object(
                MODULE.termios,
                "tcflush",
                side_effect=flush_then_release,
            ):
                result = MODULE._capture_from_read_only_fd(
                    fixture.reader,
                    0.10,
                    4096,
                )
            writer.finish(self)
            self.assertEqual(result.data, payload)
            self.assertEqual(termios.tcgetattr(fixture.reader), before)
        finally:
            if writer.thread.is_alive():
                writer.finish(self)
            fixture.close()

    def test_capture_clock_starts_only_after_input_flush(self):
        fixture = PtyFixture()
        events = []
        real_tcflush = termios.tcflush
        real_monotonic = MODULE.time.monotonic

        def tracked_flush(descriptor, queue):
            real_tcflush(descriptor, queue)
            events.append("flush")

        def tracked_monotonic():
            events.append("clock")
            return real_monotonic()

        try:
            with (
                mock.patch.object(
                    MODULE.termios,
                    "tcflush",
                    side_effect=tracked_flush,
                ),
                mock.patch.object(
                    MODULE,
                    "time",
                    types.SimpleNamespace(monotonic=tracked_monotonic),
                ),
            ):
                MODULE._capture_from_read_only_fd(
                    fixture.reader,
                    0.01,
                    128,
                )
            self.assertIn("flush", events)
            self.assertIn("clock", events)
            self.assertLess(events.index("flush"), events.index("clock"))
        finally:
            fixture.close()

    def test_flush_failure_restores_termios(self):
        fixture = PtyFixture()
        before = termios.tcgetattr(fixture.reader)

        def fail_flush(descriptor, queue):
            self.assertEqual(queue, termios.TCIFLUSH)
            configured = termios.tcgetattr(descriptor)
            self.assertEqual(configured[0], 0)
            self.assertEqual(configured[1], 0)
            self.assertEqual(configured[3], 0)
            raise termios.error(errno.EIO, "simulated input flush failure")

        try:
            with mock.patch.object(
                MODULE.termios,
                "tcflush",
                side_effect=fail_flush,
            ):
                with self.assertRaises(termios.error):
                    MODULE._capture_from_read_only_fd(
                        fixture.reader,
                        0.25,
                        128,
                    )
            self.assertEqual(termios.tcgetattr(fixture.reader), before)
        finally:
            fixture.close()

    def test_byte_limit_is_exact_and_termios_restores(self):
        fixture = PtyFixture()
        before = termios.tcgetattr(fixture.reader)
        writer = EventWriter(fixture.master, b"A" * 256)
        real_tcflush = termios.tcflush

        def flush_then_release(descriptor, queue):
            real_tcflush(descriptor, queue)
            writer.release.set()

        writer.start()
        try:
            with mock.patch.object(
                MODULE.termios,
                "tcflush",
                side_effect=flush_then_release,
            ):
                result = MODULE._capture_from_read_only_fd(
                    fixture.reader,
                    1.0,
                    31,
                )
            writer.finish(self)
            self.assertEqual(result.data, b"A" * 31)
            self.assertEqual(result.stop_reason, "byte_limit")
            self.assertEqual(termios.tcgetattr(fixture.reader), before)
        finally:
            if writer.thread.is_alive():
                writer.finish(self)
            fixture.close()

    def test_empty_timeout_is_valid_and_restores_termios(self):
        fixture = PtyFixture()
        before = termios.tcgetattr(fixture.reader)
        try:
            result = MODULE._capture_from_read_only_fd(
                fixture.reader,
                0.05,
                128,
            )
            self.assertEqual(result.data, b"")
            self.assertEqual(result.stop_reason, "timeout")
            self.assertEqual(termios.tcgetattr(fixture.reader), before)
        finally:
            fixture.close()

    def test_owner_callback_failure_still_restores_termios(self):
        fixture = PtyFixture()
        before = termios.tcgetattr(fixture.reader)

        def reject():
            raise MODULE.CaptureError("simulated second owner")

        try:
            with self.assertRaisesRegex(
                MODULE.CaptureError,
                "simulated second owner",
            ):
                MODULE._capture_from_read_only_fd(
                    fixture.reader,
                    0.25,
                    128,
                    owner_check=reject,
                )
            self.assertEqual(termios.tcgetattr(fixture.reader), before)
        finally:
            fixture.close()

    def test_outer_path_reports_close_failure(self):
        master, initial_slave = pty.openpty()
        slave_path = os.ttyname(initial_slave)
        device_stat = os.fstat(initial_slave)
        os.close(initial_slave)
        real_close = os.close

        def close_then_report_failure(descriptor):
            real_close(descriptor)
            raise OSError(errno.EIO, "simulated close status failure")

        try:
            with (
                mock.patch.object(
                    MODULE,
                    "_validate_fixed_platform",
                    return_value=device_stat,
                ),
                mock.patch.object(MODULE, "FROZEN_DEVICE", slave_path),
                mock.patch.object(MODULE, "CAPTURE_SECONDS", 0.01),
                mock.patch.object(MODULE, "CAPTURE_MAX_BYTES", 16),
                mock.patch.object(
                    MODULE.os,
                    "close",
                    side_effect=close_then_report_failure,
                ),
            ):
                with self.assertRaisesRegex(
                    MODULE.CaptureError,
                    "descriptor close failed",
                ):
                    MODULE._open_and_capture_fixed_frozen()
        finally:
            real_close(master)


if __name__ == "__main__":
    unittest.main(verbosity=2)
