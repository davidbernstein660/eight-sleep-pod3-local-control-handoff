#!/usr/bin/env python3
"""Host-only PTY and source-boundary tests for the A-0 helper."""

import errno
import fcntl
import importlib.util
import os
import pathlib
import pty
import subprocess
import sys
import termios
import threading
import time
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
        payload = b"\x7e\x02\xc0\x00\x00\x00"

        def writer():
            time.sleep(0.05)
            os.write(master, payload)

        thread = threading.Thread(target=writer)
        thread.start()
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
            ):
                result, metadata = MODULE._open_and_capture_fixed_frozen()
            thread.join(timeout=1)
            self.assertFalse(thread.is_alive())
            self.assertEqual(result.data, payload)
            self.assertEqual(metadata["A0_STATUS"], "success")
            self.assertEqual(metadata["A0_DEVICE"], slave_path)
            self.assertEqual(metadata["A0_BAUD"], "38400")
            self.assertEqual(metadata["A0_BYTES"], str(len(payload)))
            self.assertEqual(metadata["A0_UNEXPECTED_OWNER_OBSERVED"], "no")
            self.assertEqual(metadata["A0_UART_TRANSMIT_PATH"], "absent")
            self.assertGreater(int(metadata["A0_DURING_OWNER_CHECKS"]), 1)
            self.assertEqual(
                metadata["A0_TERMIOS_BEFORE_SHA256"],
                metadata["A0_TERMIOS_AFTER_SHA256"],
            )
        finally:
            os.close(master)

    def test_captures_input_and_restores_termios_without_echo(self):
        fixture = PtyFixture()
        payload = b"FW: passive telemetry"
        before = termios.tcgetattr(fixture.reader)

        def writer():
            time.sleep(0.05)
            os.write(fixture.master, payload)

        thread = threading.Thread(target=writer)
        thread.start()
        try:
            result = MODULE._capture_from_read_only_fd(
                fixture.reader,
                0.25,
                4096,
            )
            thread.join(timeout=1)
            self.assertFalse(thread.is_alive())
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
            fixture.close()

    def test_byte_limit_is_exact_and_termios_restores(self):
        fixture = PtyFixture()
        before = termios.tcgetattr(fixture.reader)

        def writer():
            time.sleep(0.05)
            os.write(fixture.master, b"A" * 256)

        thread = threading.Thread(target=writer)
        thread.start()
        try:
            result = MODULE._capture_from_read_only_fd(
                fixture.reader,
                1.0,
                31,
            )
            thread.join(timeout=1)
            self.assertEqual(result.data, b"A" * 31)
            self.assertEqual(result.stop_reason, "byte_limit")
            self.assertEqual(termios.tcgetattr(fixture.reader), before)
        finally:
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
