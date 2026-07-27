#!/usr/bin/env python3
"""Host-only PTY and source-boundary tests for the B-1 helper."""

import binascii
import errno
import fcntl
import io
import importlib.util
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
SOURCE = REPO_ROOT / "scripts" / "query_pod3_frozen_temperatures_once.py"

SPEC = importlib.util.spec_from_file_location("pod3_b1_query", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load B-1 helper")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def c1_response() -> bytes:
    payload = bytes.fromhex(
        "c1"
        "00"
        "01" "0a15"
        "02" "0a0f"
        "03" "07f5"
        "04" "093a"
        "00000000000000000000000000"
    )
    if len(payload) != 27:
        raise AssertionError("test response is not 27 bytes")
    return framed(payload)


class QueryTests(unittest.TestCase):
    def test_source_has_exactly_one_fixed_write_and_no_generic_command_path(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertEqual(text.count("os.write("), 1)
        self.assertIn(
            'QUERY_FRAME = b"\\x7e\\x01\\x41\\x94\\x79"',
            text,
        )
        self.assertNotIn("argparse", text)
        self.assertNotIn("subprocess", text)
        self.assertNotIn("fcntl.ioctl", text)
        self.assertNotIn("tcsendbreak", text)
        self.assertNotIn("tcflow", text)
        self.assertNotIn("tcflush", text)
        self.assertNotIn("dataclasses", text)
        self.assertNotIn("Random", text)
        self.assertNotIn("encode_command", text)
        self.assertNotIn("crc_hqx", text)
        self.assertNotIn("fromhex", text)
        self.assertIn('FROZEN_DEVICE = "/dev/ttymxc2"', text)
        self.assertIn("os.O_RDWR", text)
        self.assertIn("os.O_NOCTTY", text)

    def test_exact_query_frame_crc_and_hash(self):
        self.assertEqual(MODULE.QUERY_FRAME, framed(b"\x41"))
        self.assertEqual(MODULE.QUERY_FRAME.hex(), "7e01419479")
        self.assertEqual(
            MODULE._sha256_bytes(MODULE.QUERY_FRAME),
            MODULE.QUERY_FRAME_SHA256,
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
                b"B1_STATUS=failed\n"
                b"B1_QUERY_TRANSMIT_STATE=not-sent\n"
                b"B1_QUERY_WRITE_CALLS=0\n"
                b"B1_QUERY_WRITE_BYTES=0\n"
                b"B1_ERROR=production helper accepts no arguments\n"
            ),
        )

    def test_fixed_attributes_are_raw_38400_without_flow_or_hangup(self):
        master, slave = pty.openpty()
        try:
            original = termios.tcgetattr(slave)
            configured = MODULE._configured_query_attributes(original)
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
            os.close(slave)
            os.close(master)

    def test_exactly_one_query_then_captures_response_and_restores_termios(self):
        master, initial_slave = pty.openpty()
        slave_path = os.ttyname(initial_slave)
        device_stat = os.fstat(initial_slave)
        before = termios.tcgetattr(initial_slave)
        os.close(initial_slave)
        response = c1_response()
        observed = bytearray()

        def emulator():
            deadline = time.monotonic() + 2.0
            while len(observed) < len(MODULE.QUERY_FRAME):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                readable, _, _ = select.select([master], [], [], remaining)
                if not readable:
                    return
                try:
                    observed.extend(os.read(master, 4096))
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
                    time.sleep(0.01)
            os.write(master, response)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(
                    MODULE,
                    "_validate_fixed_platform",
                    return_value=device_stat,
                ),
                mock.patch.object(MODULE, "FROZEN_DEVICE", slave_path),
                mock.patch.object(MODULE, "PREQUERY_QUIET_SECONDS", 0.05),
                mock.patch.object(MODULE, "RESPONSE_SECONDS", 0.20),
            ):
                result, metadata = MODULE._open_and_query_fixed_frozen()
            thread.join(timeout=1)
            self.assertFalse(thread.is_alive())
            self.assertEqual(bytes(observed), MODULE.QUERY_FRAME)
            self.assertEqual(result.data, response)
            self.assertEqual(result.write_calls, 1)
            self.assertEqual(result.write_bytes, 5)
            self.assertEqual(metadata["B1_STATUS"], "success")
            self.assertEqual(metadata["B1_QUERY_WRITE_CALLS"], "1")
            self.assertEqual(metadata["B1_QUERY_WRITE_BYTES"], "5")
            self.assertEqual(
                metadata["B1_QUERY_FRAME_SHA256"],
                MODULE.QUERY_FRAME_SHA256,
            )
            self.assertEqual(
                metadata["B1_TERMIOS_BEFORE_SHA256"],
                metadata["B1_TERMIOS_AFTER_SHA256"],
            )

            check = os.open(
                slave_path,
                os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK,
            )
            try:
                self.assertEqual(termios.tcgetattr(check), before)
            finally:
                os.close(check)
        finally:
            os.close(master)

    def test_prequery_activity_fails_before_write_and_restores_termios(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        try:
            os.write(master, b"\x7e\x03\x81\x00\x46")
            with mock.patch.object(MODULE.os, "write", wraps=os.write) as writer:
                with self.assertRaisesRegex(
                    MODULE.QueryRunError,
                    "query not sent",
                ) as caught:
                    MODULE._query_once_on_fd(slave)
                writer.assert_not_called()
            self.assertEqual(caught.exception.transmit_state, "not-sent")
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_short_write_is_never_retried_and_termios_restores(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        try:
            with (
                mock.patch.object(MODULE, "PREQUERY_QUIET_SECONDS", 0.01),
                mock.patch.object(MODULE.os, "write", return_value=2) as writer,
            ):
                with self.assertRaisesRegex(MODULE.QueryRunError, "no retry") as caught:
                    MODULE._query_once_on_fd(slave)
                writer.assert_called_once_with(slave, MODULE.QUERY_FRAME)
            self.assertEqual(caught.exception.transmit_state, "short-write-returned")
            self.assertEqual(caught.exception.write_calls, 1)
            self.assertEqual(caught.exception.write_bytes, 2)
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_write_exception_is_unknown_and_never_retried(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        try:
            with (
                mock.patch.object(MODULE, "PREQUERY_QUIET_SECONDS", 0.01),
                mock.patch.object(
                    MODULE.os,
                    "write",
                    side_effect=OSError(errno.EIO, "simulated write failure"),
                ) as writer,
            ):
                with self.assertRaisesRegex(
                    MODULE.QueryRunError,
                    "simulated write failure",
                ) as caught:
                    MODULE._query_once_on_fd(slave)
                writer.assert_called_once_with(slave, MODULE.QUERY_FRAME)
            self.assertEqual(
                caught.exception.transmit_state,
                "write-outcome-unknown",
            )
            self.assertEqual(caught.exception.write_calls, 1)
            self.assertEqual(caught.exception.write_bytes, 0)
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_post_restore_failure_reports_one_complete_write(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        try:
            with (
                mock.patch.object(MODULE, "PREQUERY_QUIET_SECONDS", 0.01),
                mock.patch.object(MODULE, "RESPONSE_SECONDS", 0.01),
                mock.patch.object(
                    MODULE,
                    "_termios_digest",
                    side_effect=("before", "after"),
                ),
                mock.patch.object(MODULE.os, "write", return_value=5) as writer,
            ):
                with self.assertRaisesRegex(
                    MODULE.QueryRunError,
                    "termios digest mismatch",
                ) as caught:
                    MODULE._query_once_on_fd(slave)
                writer.assert_called_once_with(slave, MODULE.QUERY_FRAME)
            self.assertEqual(
                caught.exception.transmit_state,
                "one-complete-write",
            )
            self.assertEqual(caught.exception.write_calls, 1)
            self.assertEqual(caught.exception.write_bytes, 5)
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_activity_after_quiet_window_fails_immediately_before_write(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        real_write = os.write

        def quiet_then_inject(_descriptor, _duration, _owner_check):
            real_write(master, b"\x7e\x03\x81\x00\x46")

        try:
            with (
                mock.patch.object(
                    MODULE,
                    "_wait_for_quiet_input",
                    side_effect=quiet_then_inject,
                ),
                mock.patch.object(MODULE.os, "write", wraps=os.write) as writer,
            ):
                with self.assertRaisesRegex(
                    MODULE.QueryRunError,
                    "immediate pre-write check",
                ) as caught:
                    MODULE._query_once_on_fd(slave)
                writer.assert_not_called()
            self.assertEqual(caught.exception.transmit_state, "not-sent")
            self.assertEqual(caught.exception.write_calls, 0)
            self.assertEqual(caught.exception.write_bytes, 0)
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_owner_failure_before_write_prevents_query_and_restores_termios(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)

        def reject():
            raise MODULE.QueryError("simulated second owner")

        try:
            with mock.patch.object(MODULE.os, "write", wraps=os.write) as writer:
                with self.assertRaisesRegex(
                    MODULE.QueryRunError,
                    "simulated second owner",
                ) as caught:
                    MODULE._query_once_on_fd(slave, owner_check=reject)
                writer.assert_not_called()
            self.assertEqual(caught.exception.transmit_state, "not-sent")
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_rejects_non_read_write_descriptor(self):
        master, initial_slave = pty.openpty()
        slave_path = os.ttyname(initial_slave)
        os.close(initial_slave)
        reader = os.open(
            slave_path,
            os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK,
        )
        try:
            with self.assertRaisesRegex(
                MODULE.QueryError,
                "descriptor is not read-write",
            ):
                MODULE._query_once_on_fd(reader)
        finally:
            os.close(reader)
            os.close(master)

    def test_close_failure_is_reported_after_descriptor_is_closed(self):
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
                mock.patch.object(MODULE, "PREQUERY_QUIET_SECONDS", 0.01),
                mock.patch.object(MODULE, "RESPONSE_SECONDS", 0.01),
                mock.patch.object(
                    MODULE.os,
                    "close",
                    side_effect=close_then_report_failure,
                ),
            ):
                with self.assertRaisesRegex(
                    MODULE.QueryRunError,
                    "descriptor close failed",
                ) as caught:
                    MODULE._open_and_query_fixed_frozen()
                self.assertEqual(
                    caught.exception.transmit_state,
                    "one-complete-write",
                )
                self.assertEqual(caught.exception.write_calls, 1)
                self.assertEqual(caught.exception.write_bytes, 5)
        finally:
            real_close(master)

    def test_post_close_output_failure_reports_complete_write_and_no_retry(self):
        class FailingBuffer:
            def write(self, _data):
                raise OSError(errno.EPIPE, "simulated laptop output failure")

            def flush(self):
                return None

        class FailingStdout:
            def __init__(self):
                self.buffer = FailingBuffer()

        result = MODULE.QueryResult(
            data=b"response",
            elapsed_ms=3500,
            stop_reason="timeout",
            write_calls=1,
            write_bytes=5,
            termios_before_sha256="1" * 64,
            termios_after_sha256="1" * 64,
        )
        stderr = io.StringIO()
        with (
            mock.patch.object(
                MODULE,
                "_open_and_query_fixed_frozen",
                return_value=(result, {"B1_STATUS": "success"}),
            ) as query,
            mock.patch.object(MODULE.sys, "argv", ["query-helper"]),
            mock.patch.object(MODULE.sys, "stdout", FailingStdout()),
            mock.patch.object(MODULE.sys, "stderr", stderr),
        ):
            self.assertEqual(MODULE.main(), 1)
        query.assert_called_once_with()
        self.assertIn(
            "B1_QUERY_TRANSMIT_STATE=one-complete-write",
            stderr.getvalue(),
        )
        self.assertIn(
            "B1_ERROR=post-close output failed after one complete write",
            stderr.getvalue(),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
