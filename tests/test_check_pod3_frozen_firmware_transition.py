#!/usr/bin/env python3
"""Host-only tests for the T-1 laptop-side acceptance checker."""

import binascii
import hashlib
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "scripts" / "check_pod3_frozen_firmware_transition.py"
SPEC = importlib.util.spec_from_file_location("pod3_t1_checker", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load T-1 acceptance checker")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def diagnostic(text: str) -> bytes:
    return framed(text.encode("ascii"))


def expected_startup() -> bytes:
    return b"".join(
        (
            framed(b"\x90\x00"),
            diagnostic("BL: Jumping to FW"),
            diagnostic("FW: Firmware initialized v1.4.122"),
            diagnostic("FW: d5b41de-local-build"),
        )
    )


def metadata_for(raw: bytes) -> bytes:
    values = {
        "T1_STATUS": "success",
        "T1_DEVICE": "/dev/ttymxc2",
        "T1_BAUD": "38400",
        "T1_PRE_TRANSITION_QUIET_MS": "500",
        "T1_RESPONSE_WINDOW_MS": "10000",
        "T1_RESPONSE_MAX_BYTES": "65536",
        "T1_ELAPSED_MS": "10500",
        "T1_STOP_REASON": "timeout",
        "T1_RESPONSE_BYTES": str(len(raw)),
        "T1_RESPONSE_SHA256": hashlib.sha256(raw).hexdigest(),
        "T1_TRANSITION_FRAME_SHA256": MODULE.TRANSITION_FRAME_SHA256,
        "T1_TRANSITION_TRANSMIT_STATE": "one-complete-write",
        "T1_TRANSITION_WRITE_CALLS": "1",
        "T1_TRANSITION_WRITE_BYTES": "5",
        "T1_TERMIOS_BEFORE_SHA256": "1" * 64,
        "T1_TERMIOS_AFTER_SHA256": "1" * 64,
        "T1_TERMIOS_RESTORED": "yes",
        "T1_OWNER_GATES": (
            "pre-open,post-open,pre-write,during-each-poll,post-close"
        ),
        "T1_VENDOR_HARDWARE_PROCESS_GATES": (
            "pre-open,post-open,pre-write,during-each-poll,post-close"
        ),
        "T1_DURING_OWNER_CHECKS": "70",
        "T1_OWNER_SCAN_MAX_INTERVAL_MS": "50",
        "T1_UNEXPECTED_OWNER_OBSERVED": "no",
        "T1_UART_OPEN_MODE": "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
        "T1_UART_TRANSMIT_SCOPE": "one-literal-five-byte-frame",
    }
    return "".join(
        "{}={}\n".format(key, values[key]) for key in sorted(values)
    ).encode("ascii")


class AcceptanceTests(unittest.TestCase):
    def test_expected_acceptance_and_banners_are_positive(self):
        raw = expected_startup()
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "positive-expected-application-startup",
        )
        self.assertEqual(report["T1_VALID_FRAME_COUNT"], "4")
        self.assertEqual(report["T1_JUMP_ACCEPT_COUNT"], "1")
        self.assertEqual(report["T1_BL_JUMP_DIAGNOSTIC_COUNT"], "1")
        self.assertEqual(report["T1_EXPECTED_FW_VERSION_COUNT"], "1")
        self.assertEqual(report["T1_EXPECTED_FW_BUILD_COUNT"], "1")
        self.assertEqual(report["T1_UNEXPECTED_FW_VERSION_COUNT"], "0")
        self.assertEqual(report["T1_TRAILING_PARTIAL_BYTES"], "0")

    def test_accept_without_firmware_banners_is_inconclusive(self):
        report = MODULE.classify_protocol(framed(b"\x90\x00"))
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "accepted-application-startup-unconfirmed",
        )

    def test_expected_banners_without_accept_frame_are_distinguished(self):
        raw = b"".join(
            (
                diagnostic("FW: Firmware initialized v1.4.122"),
                diagnostic("FW: d5b41de-local-build"),
            )
        )
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "application-startup-without-accept-frame",
        )

    def test_unexpected_firmware_version_stops_positive_classification(self):
        raw = b"".join(
            (
                framed(b"\x90\x00"),
                diagnostic("FW: Firmware initialized v9.9.9"),
                diagnostic("FW: d5b41de-local-build"),
            )
        )
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "application-version-mismatch",
        )
        self.assertEqual(report["T1_UNEXPECTED_FW_VERSION_COUNT"], "1")

    def test_nonzero_or_malformed_transition_status_is_distinguished(self):
        report = MODULE.classify_protocol(framed(b"\x90\x01"))
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "transition-nonzero-or-malformed-status",
        )

    def test_empty_capture_is_valid_negative(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["T1_PROTOCOL_OUTCOME"], "negative-no-bytes")

    def test_other_valid_frame_is_negative_not_malformed(self):
        report = MODULE.classify_protocol(framed(b"\x82\x00\x42"))
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "negative-no-accept-frame",
        )

    def test_corrupt_crc_is_protocol_error(self):
        raw = bytearray(framed(b"\x90\x00"))
        raw[-1] ^= 1
        with self.assertRaisesRegex(MODULE.ProtocolError, "CRC mismatch"):
            MODULE.classify_protocol(bytes(raw))

    def test_one_trailing_partial_frame_is_capture_boundary_evidence(self):
        raw = expected_startup() + framed(b"FW: later diagnostic")[:-3]
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["T1_PROTOCOL_OUTCOME"],
            "positive-expected-application-startup",
        )
        self.assertGreater(int(report["T1_TRAILING_PARTIAL_BYTES"]), 0)

    def test_non_frame_trailing_data_is_protocol_error(self):
        raw = expected_startup() + b"x"
        with self.assertRaisesRegex(MODULE.ProtocolError, "non-frame byte"):
            MODULE.classify_protocol(raw)

    def test_multiple_transition_status_frames_are_protocol_error(self):
        raw = framed(b"\x90\x00") + framed(b"\x90\x00")
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "more than one 0x90",
        ):
            MODULE.classify_protocol(raw)

    def test_metadata_rejects_duplicate_or_extra_key(self):
        raw = b""
        data = metadata_for(raw) + b"T1_STATUS=success\n"
        with self.assertRaisesRegex(MODULE.AcceptanceError, "duplicated"):
            MODULE.parse_metadata(data)

        data = metadata_for(raw) + b"T1_EXTRA=value\n"
        with self.assertRaisesRegex(MODULE.AcceptanceError, "key set mismatch"):
            MODULE.parse_metadata(data)

    def test_mechanical_mismatch_is_rejected(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["T1_TRANSITION_WRITE_CALLS"] = "2"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "does not match reviewed value",
        ):
            MODULE.validate_mechanical(metadata, raw)

    def test_timeout_and_byte_limit_have_distinct_elapsed_bounds(self):
        raw = b"x" * 65536
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["T1_STOP_REASON"] = "byte_limit"
        metadata["T1_ELAPSED_MS"] = "750"
        MODULE.validate_mechanical(metadata, raw)

        metadata["T1_STOP_REASON"] = "timeout"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "timeout elapsed time",
        ):
            MODULE.validate_mechanical(metadata, raw)

    def test_cli_requires_named_metadata_then_raw_order(self):
        for wrong_arguments in (
            ("meta", "raw"),
            ("--raw", "raw", "--metadata", "meta"),
            ("--metadata", "meta", "--raw"),
        ):
            completed = subprocess.run(
                [sys.executable, str(SOURCE), *wrong_arguments],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertIn(b"--metadata META --raw RAW", completed.stderr)

    def test_named_cli_accepts_complete_expected_startup(self):
        raw = expected_startup()
        with tempfile.TemporaryDirectory() as directory:
            base = pathlib.Path(directory)
            metadata_path = base / "transition.meta"
            raw_path = base / "transition.raw"
            metadata_path.write_bytes(metadata_for(raw))
            raw_path.write_bytes(raw)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SOURCE),
                    "--metadata",
                    str(metadata_path),
                    "--raw",
                    str(raw_path),
                ],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stderr, b"")
        self.assertIn(
            b"T1_PROTOCOL_OUTCOME=positive-expected-application-startup",
            completed.stdout,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
