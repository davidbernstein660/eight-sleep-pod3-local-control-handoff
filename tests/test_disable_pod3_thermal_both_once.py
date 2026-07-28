#!/usr/bin/env python3
"""Host-only tests for the fixed S-0 runtime and checker."""

import binascii
import errno
import hashlib
import importlib.util
import os
import pathlib
import pty
import random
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


RUNTIME = load(
    "pod3_s0_runtime",
    "scripts/disable_pod3_thermal_both_once.py",
)
CHECKER = load(
    "pod3_s0_checker",
    "scripts/check_pod3_thermal_disable_both.py",
)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes((len(payload),)) + payload + crc.to_bytes(2, "big")


def baseline_stream() -> bytes:
    return b"".join(
        (
            framed(b"\x41\x0a\x15\x0a\x10\x0a\x20\x09\x01"),
            framed(b"\x53\x00\x01"),
        )
    )


def freshness_stream() -> bytes:
    return framed(b"\x07\x06FW: ok")


def app_stream() -> bytes:
    return baseline_stream() + freshness_stream()


def metadata_for(raw: bytes, boundary: int) -> bytes:
    pre_frames, pre_initial, pre_trailing = (
        RUNTIME._parse_pretransmit_application(raw[:boundary])
    )
    values = dict(CHECKER.FIXED_METADATA)
    baseline_boundary = len(baseline_stream())
    freshness_boundary = len(app_stream())
    baseline_frames, _, _ = RUNTIME._parse_pretransmit_application(
        raw[:baseline_boundary]
    )
    freshness_frames, _, _ = RUNTIME._parse_pretransmit_application(
        raw[:freshness_boundary]
    )
    values.update(
        {
            "S0_ELAPSED_MS": "29033",
            "S0_STOP_REASON": "timeout",
            "S0_RAW_BYTES": str(len(raw)),
            "S0_RAW_SHA256": hashlib.sha256(raw).hexdigest(),
            "S0_WRITE_BOUNDARY_OFFSET": str(boundary),
            "S0_BASELINE_BOUNDARY_OFFSET": str(baseline_boundary),
            "S0_FRESHNESS_BOUNDARY_OFFSET": str(freshness_boundary),
            "S0_PRE_BYTES": str(boundary),
            "S0_PRE_SHA256": hashlib.sha256(raw[:boundary]).hexdigest(),
            "S0_POST_BYTES": str(len(raw) - boundary),
            "S0_POST_SHA256": hashlib.sha256(raw[boundary:]).hexdigest(),
            "S0_PRE_COMPLETE_FRAME_COUNT": str(pre_frames),
            "S0_BASELINE_COMPLETE_FRAME_COUNT": str(baseline_frames),
            "S0_FRESHNESS_COMPLETE_FRAME_COUNT": str(freshness_frames),
            "S0_FRESHNESS_COMPLETE_FRAME_DELTA": str(
                freshness_frames - baseline_frames
            ),
            "S0_PRE_INITIAL_FRAGMENT_BYTES": str(pre_initial),
            "S0_PRE_TRAILING_PARTIAL_BYTES": str(pre_trailing),
            "S0_TERMIOS_BEFORE_SHA256": "1" * 64,
            "S0_TERMIOS_AFTER_SHA256": "1" * 64,
            "S0_DURING_OWNER_CHECKS": "200",
        }
    )
    return "".join(
        "{}={}\n".format(key, values[key]) for key in sorted(values)
    ).encode("ascii")


class ThermalDisableTests(unittest.TestCase):
    def test_literal_frames_and_crc_are_exact(self):
        expected = (
            bytes.fromhex("7e054000000a8c5f69")
            + bytes.fromhex("7e054001000a8c29dd")
        )
        self.assertEqual(RUNTIME.DISABLE_FRAMES, expected)
        self.assertEqual(
            hashlib.sha256(expected).hexdigest(),
            RUNTIME.DISABLE_FRAMES_SHA256,
        )
        for offset in (0, 9):
            frame = expected[offset : offset + 9]
            payload = frame[2:7]
            observed = int.from_bytes(frame[7:9], "big")
            self.assertEqual(RUNTIME._crc_ccitt_1d0f(payload), observed)
            self.assertEqual(observed, binascii.crc_hqx(payload, 0x1D0F))

    def test_hand_rolled_crc_matches_binascii_across_protocol_domain(self):
        generator = random.Random(0x504F4433)
        payloads = [
            b"",
            b"\x00",
            b"\xff",
            bytes(range(256)),
            bytes(range(256)) * 4,
        ]
        payloads.extend(
            bytes(
                generator.randrange(256)
                for _ in range(generator.randrange(256))
            )
            for _ in range(20000)
        )
        for payload in payloads:
            with self.subTest(length=len(payload)):
                self.assertEqual(
                    RUNTIME._crc_ccitt_1d0f(payload),
                    binascii.crc_hqx(payload, 0x1D0F),
                )

    def test_runtime_has_one_fixed_write_surface(self):
        text = (
            REPO_ROOT / "scripts/disable_pod3_thermal_both_once.py"
        ).read_text(encoding="utf-8")
        self.assertEqual(text.count("os.write("), 1)
        self.assertIn("os.write(descriptor, DISABLE_FRAMES)", text)
        self.assertEqual(text.count("\\x40"), 2)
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
        ):
            self.assertNotIn(forbidden, text)
        self.assertIn("len(sys.argv) != 1", text)

    def test_production_cli_rejects_every_argument_before_platform_checks(self):
        completed = subprocess.run(
            [
                sys.executable,
                str(
                    REPO_ROOT
                    / "scripts/disable_pod3_thermal_both_once.py"
                ),
                "--unexpected",
            ],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(completed.returncode, 64)
        self.assertEqual(completed.stdout, b"")
        self.assertIn(b"S0_DISABLE_TRANSMIT_STATE=not-sent", completed.stderr)
        self.assertIn(b"S0_DISABLE_WRITE_CALLS=0", completed.stderr)

    def test_fixed_attributes_are_raw_38400_without_flow_or_hangup(self):
        master, slave = pty.openpty()
        try:
            original = termios.tcgetattr(slave)
            configured = RUNTIME._configured_disable_attributes(original)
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
        finally:
            os.close(slave)
            os.close(master)

    def test_one_disable_write_with_active_stream_and_termios_restore(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        pre = app_stream()
        responses = framed(CHECKER.LEFT_ACK) + framed(CHECKER.RIGHT_ACK)
        observed = bytearray()

        def emulator():
            time.sleep(0.01)
            os.write(master, baseline_stream())
            time.sleep(0.06)
            os.write(master, freshness_stream())
            deadline = time.monotonic() + 1.0
            while len(observed) < len(RUNTIME.DISABLE_FRAMES):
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
            os.write(master, responses)

        thread = threading.Thread(target=emulator)
        thread.start()
        try:
            with (
                mock.patch.object(RUNTIME, "PRE_BASELINE_SECONDS", 0.05),
                mock.patch.object(RUNTIME, "PRE_FRESHNESS_SECONDS", 0.05),
                mock.patch.object(RUNTIME, "POST_RESPONSE_SECONDS", 0.15),
            ):
                result = RUNTIME._disable_once_on_fd(slave)
            thread.join(timeout=1.0)
            self.assertFalse(thread.is_alive())
            self.assertEqual(bytes(observed), RUNTIME.DISABLE_FRAMES)
            self.assertEqual(result.write_calls, 1)
            self.assertEqual(result.write_bytes, 18)
            self.assertEqual(result.write_boundary_offset, len(pre))
            self.assertEqual(result.data[: len(pre)], pre)
            self.assertEqual(result.data[len(pre) :], responses)
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(slave)
            os.close(master)

    def test_short_or_failed_write_is_never_retried_and_restores(self):
        real_write = os.write
        for write_result, expected_state, expected_bytes in (
            (17, "short-write-returned", 17),
            (
                OSError(errno.EIO, "simulated write failure"),
                "write-outcome-unknown",
                0,
            ),
        ):
            master, slave = pty.openpty()
            before = termios.tcgetattr(slave)
            feeder = threading.Thread(
                target=lambda: (
                    time.sleep(0.005),
                    real_write(master, baseline_stream()),
                    time.sleep(0.035),
                    real_write(master, freshness_stream()),
                ),
            )
            feeder.start()

            def fixed_write(_descriptor, _data):
                if isinstance(write_result, BaseException):
                    raise write_result
                return write_result

            try:
                with (
                    mock.patch.object(RUNTIME, "PRE_BASELINE_SECONDS", 0.03),
                    mock.patch.object(RUNTIME, "PRE_FRESHNESS_SECONDS", 0.03),
                    mock.patch.object(
                        RUNTIME.os,
                        "write",
                        side_effect=fixed_write,
                    ) as writer,
                ):
                    with self.assertRaises(RUNTIME.ThermalDisableRunError) as caught:
                        RUNTIME._disable_once_on_fd(slave)
                writer.assert_called_once_with(slave, RUNTIME.DISABLE_FRAMES)
                self.assertEqual(caught.exception.transmit_state, expected_state)
                self.assertEqual(caught.exception.write_calls, 1)
                self.assertEqual(caught.exception.write_bytes, expected_bytes)
                self.assertEqual(termios.tcgetattr(slave), before)
            finally:
                feeder.join(timeout=1.0)
                os.close(slave)
                os.close(master)

    def test_stale_c0_precondition_prevents_write_and_restores(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        real_write = os.write
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.005),
                real_write(master, baseline_stream()),
                time.sleep(0.035),
                real_write(
                    master,
                    freshness_stream() + framed(CHECKER.LEFT_ACK),
                ),
            )
        )
        feeder.start()
        try:
            with (
                mock.patch.object(RUNTIME, "PRE_BASELINE_SECONDS", 0.03),
                mock.patch.object(RUNTIME, "PRE_FRESHNESS_SECONDS", 0.03),
                mock.patch.object(
                    RUNTIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaisesRegex(
                    RUNTIME.ThermalDisableRunError,
                    "forbidden complete frame",
                ) as caught:
                    RUNTIME._disable_once_on_fd(slave)
            writer.assert_not_called()
            self.assertEqual(caught.exception.transmit_state, "not-sent")
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_pretransmit_gate_accepts_only_application_without_c0(self):
        raw = app_stream()
        frames, initial, trailing = (
            RUNTIME._parse_pretransmit_application(raw)
        )
        self.assertEqual(frames, 3)
        self.assertEqual(initial, 0)
        self.assertEqual(trailing, 0)

        with self.assertRaisesRegex(
            RUNTIME.ThermalDisableError,
            "forbidden complete frame",
        ):
            RUNTIME._parse_pretransmit_application(
                raw + framed(CHECKER.LEFT_ACK)
            )

    def test_pretransmit_gate_fails_on_crc_error_after_lock(self):
        corrupt = bytearray(framed(b"\x54\x00"))
        corrupt[-1] ^= 1
        with self.assertRaisesRegex(
            RUNTIME.ThermalDisableError,
            "CRC failure",
        ):
            RUNTIME._parse_pretransmit_application(
                app_stream() + bytes(corrupt)
            )

    def test_bootloader_diagnostic_is_rejected_despite_shared_opcode(self):
        bootloader_text = b"BL: command mode"
        bootloader_diagnostic = framed(
            b"\x07" + bytes((len(bootloader_text),)) + bootloader_text
        )
        with self.assertRaisesRegex(
            RUNTIME.ThermalDisableError,
            "non-firmware diagnostic",
        ):
            RUNTIME._parse_pretransmit_application(
                app_stream() + bootloader_diagnostic
            )

    def test_no_new_frame_in_freshness_window_prevents_write(self):
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        real_write = os.write
        feeder = threading.Thread(
            target=lambda: (
                time.sleep(0.005),
                real_write(master, app_stream()),
            )
        )
        feeder.start()
        try:
            with (
                mock.patch.object(RUNTIME, "PRE_BASELINE_SECONDS", 0.03),
                mock.patch.object(RUNTIME, "PRE_FRESHNESS_SECONDS", 0.03),
                mock.patch.object(
                    RUNTIME.os,
                    "write",
                    wraps=real_write,
                ) as writer,
            ):
                with self.assertRaisesRegex(
                    RUNTIME.ThermalDisableRunError,
                    "no new complete application frame",
                ) as caught:
                    RUNTIME._disable_once_on_fd(slave)
            writer.assert_not_called()
            self.assertEqual(caught.exception.transmit_state, "not-sent")
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            feeder.join(timeout=1.0)
            os.close(slave)
            os.close(master)

    def test_checker_accepts_interleaved_ack_pair(self):
        pre = app_stream()
        post = b"".join(
            (
                framed(CHECKER.LEFT_ACK),
                framed(b"\x54\x00"),
                framed(CHECKER.RIGHT_ACK),
                framed(b"\x55\x00"),
            )
        )
        raw = pre + post
        metadata = CHECKER._parse_metadata(metadata_for(raw, len(pre)))
        boundary = CHECKER.validate_mechanical(metadata, raw)
        report = CHECKER.classify_protocol(metadata, raw, boundary)
        self.assertEqual(
            report["S0_PROTOCOL_OUTCOME"],
            "two-side-disable-acknowledged",
        )
        self.assertEqual(report["S0_LEFT_DISABLE_ACK_COUNT"], "1")
        self.assertEqual(report["S0_RIGHT_DISABLE_ACK_COUNT"], "1")
        self.assertEqual(report["S0_OTHER_C0_COUNT"], "0")

    def test_periodic_frame_may_straddle_write_boundary(self):
        complete_pre = app_stream()
        crossing = framed(b"\x54\x00\x01")
        boundary = len(complete_pre) + 3
        raw = (
            complete_pre
            + crossing
            + framed(CHECKER.LEFT_ACK)
            + framed(CHECKER.RIGHT_ACK)
        )
        metadata = CHECKER._parse_metadata(metadata_for(raw, boundary))
        report = CHECKER.classify_protocol(metadata, raw, boundary)
        self.assertEqual(
            report["S0_BOUNDARY_STRADDLING_FRAME_COUNT"],
            "1",
        )

    def test_stale_or_ambiguous_c0_is_rejected(self):
        pre = app_stream()
        post = (
            framed(CHECKER.LEFT_ACK)
            + framed(CHECKER.RIGHT_ACK)
            + framed(CHECKER.LEFT_ACK)
        )
        raw = pre + post
        metadata = CHECKER._parse_metadata(metadata_for(raw, len(pre)))
        with self.assertRaisesRegex(
            CHECKER.ProtocolError,
            "acknowledgement pair",
        ):
            CHECKER.classify_protocol(metadata, raw, len(pre))

    def test_lone_valid_c0_hidden_before_two_frame_lock_is_rejected(self):
        hidden = framed(CHECKER.LEFT_ACK)
        spacer = b"not-a-frame"
        pre = hidden + spacer + app_stream()
        raw = pre + framed(CHECKER.LEFT_ACK) + framed(CHECKER.RIGHT_ACK)
        with self.assertRaisesRegex(
            RUNTIME.ThermalDisableError,
            "forbidden complete frame",
        ):
            RUNTIME._parse_pretransmit_application(pre)

        # The checker's all-offset scan is tested directly because a
        # successful runtime can never emit metadata for this precondition.
        with self.assertRaisesRegex(
            CHECKER.ProtocolError,
            "forbidden complete frame",
        ):
            CHECKER._require_no_forbidden_complete_preframe(
                raw[: len(pre)]
            )

    def test_transmit_attribution_never_implies_retry(self):
        self.assertEqual(
            RUNTIME._disable_transmit_state(False, False, 0),
            "not-sent",
        )
        self.assertEqual(
            RUNTIME._disable_transmit_state(True, False, 0),
            "write-outcome-unknown",
        )
        self.assertEqual(
            RUNTIME._disable_transmit_state(True, True, 17),
            "short-write-returned",
        )
        self.assertEqual(
            RUNTIME._disable_transmit_state(True, True, 18),
            "one-complete-write",
        )


if __name__ == "__main__":
    unittest.main()
