#!/usr/bin/env python3
"""Host-only tests for the B-2 laptop-side acceptance checker."""

import binascii
import hashlib
import importlib.util
import pathlib
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "scripts" / "check_pod3_frozen_mode_ping.py"
SPEC = importlib.util.spec_from_file_location("pod3_b2_checker", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load B-2 acceptance checker")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def pong(mode: int) -> bytes:
    return framed(bytes((0x81, 0x00, mode)))


def metadata_for(raw: bytes) -> bytes:
    values = {
        "B2_STATUS": "success",
        "B2_DEVICE": "/dev/ttymxc2",
        "B2_BAUD": "38400",
        "B2_PRE_PING_QUIET_MS": "500",
        "B2_RESPONSE_WINDOW_MS": "3000",
        "B2_RESPONSE_MAX_BYTES": "65536",
        "B2_ELAPSED_MS": "3500",
        "B2_STOP_REASON": "timeout",
        "B2_RESPONSE_BYTES": str(len(raw)),
        "B2_RESPONSE_SHA256": hashlib.sha256(raw).hexdigest(),
        "B2_PING_FRAME_SHA256": MODULE.PING_FRAME_SHA256,
        "B2_PING_TRANSMIT_STATE": "one-complete-write",
        "B2_PING_WRITE_CALLS": "1",
        "B2_PING_WRITE_BYTES": "5",
        "B2_TERMIOS_BEFORE_SHA256": "1" * 64,
        "B2_TERMIOS_AFTER_SHA256": "1" * 64,
        "B2_TERMIOS_RESTORED": "yes",
        "B2_OWNER_GATES": (
            "pre-open,post-open,pre-write,during-each-poll,post-close"
        ),
        "B2_DURING_OWNER_CHECKS": "70",
        "B2_OWNER_SCAN_MAX_INTERVAL_MS": "50",
        "B2_UNEXPECTED_OWNER_OBSERVED": "no",
        "B2_UART_OPEN_MODE": "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
        "B2_UART_TRANSMIT_SCOPE": "one-literal-five-byte-frame",
    }
    return "".join(
        "{}={}\n".format(key, values[key]) for key in sorted(values)
    ).encode("ascii")


class AcceptanceTests(unittest.TestCase):
    def test_bootloader_pong_is_positive_and_reports_ascii_b(self):
        raw = pong(0x42)
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["B2_PROTOCOL_OUTCOME"],
            "positive-bootloader-pong",
        )
        self.assertEqual(report["B2_VALID_FRAME_COUNT"], "1")
        self.assertEqual(report["B2_VALID_PONG_COUNT"], "1")
        self.assertEqual(report["B2_FROZEN_MODE"], "bootloader")
        self.assertEqual(report["B2_PONG_MODE_BYTE_HEX"], "42")
        self.assertEqual(report["B2_PONG_MODE_ASCII"], "B")

    def test_firmware_pong_is_positive_and_reports_ascii_f(self):
        report = MODULE.classify_protocol(pong(0x46))
        self.assertEqual(
            report["B2_PROTOCOL_OUTCOME"],
            "positive-firmware-pong",
        )
        self.assertEqual(report["B2_FROZEN_MODE"], "firmware")
        self.assertEqual(report["B2_PONG_MODE_BYTE_HEX"], "46")
        self.assertEqual(report["B2_PONG_MODE_ASCII"], "F")

    def test_empty_capture_is_valid_negative(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["B2_PROTOCOL_OUTCOME"], "negative-no-bytes")

    def test_other_valid_frame_is_protocol_error(self):
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "successful Pong",
        ):
            MODULE.classify_protocol(framed(b"\x82\x00\x42"))

    def test_corrupt_crc_is_protocol_error(self):
        raw = bytearray(pong(0x42))
        raw[-1] ^= 1
        with self.assertRaisesRegex(MODULE.ProtocolError, "CRC mismatch"):
            MODULE.classify_protocol(bytes(raw))

    def test_truncated_frame_is_protocol_error(self):
        raw = pong(0x42)[:-1]
        with self.assertRaisesRegex(MODULE.ProtocolError, "truncated frame"):
            MODULE.classify_protocol(raw)

    def test_unknown_pong_mode_is_protocol_error(self):
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "neither 0x42 nor 0x46",
        ):
            MODULE.classify_protocol(pong(0x55))

    def test_malformed_or_multiple_pongs_are_protocol_errors(self):
        with self.assertRaisesRegex(MODULE.ProtocolError, "length is not 3"):
            MODULE.classify_protocol(framed(b"\x81\x00"))
        raw = pong(0x42) + pong(0x42)
        with self.assertRaisesRegex(MODULE.ProtocolError, "exactly one"):
            MODULE.classify_protocol(raw)

    def test_metadata_rejects_duplicate_or_extra_key(self):
        raw = b""
        data = metadata_for(raw) + b"B2_STATUS=success\n"
        with self.assertRaisesRegex(MODULE.AcceptanceError, "duplicated"):
            MODULE.parse_metadata(data)

        data = metadata_for(raw) + b"B2_EXTRA=value\n"
        with self.assertRaisesRegex(MODULE.AcceptanceError, "key set mismatch"):
            MODULE.parse_metadata(data)

    def test_mechanical_mismatch_is_rejected(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["B2_PING_WRITE_CALLS"] = "2"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "does not match reviewed value",
        ):
            MODULE.validate_mechanical(metadata, raw)

    def test_timeout_and_byte_limit_have_distinct_elapsed_bounds(self):
        raw = b"x" * 65536
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["B2_STOP_REASON"] = "byte_limit"
        metadata["B2_ELAPSED_MS"] = "750"
        MODULE.validate_mechanical(metadata, raw)

        metadata["B2_STOP_REASON"] = "timeout"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "timeout elapsed time",
        ):
            MODULE.validate_mechanical(metadata, raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
