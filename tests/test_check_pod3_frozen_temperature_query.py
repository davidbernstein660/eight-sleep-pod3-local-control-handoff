#!/usr/bin/env python3
"""Host-only tests for the B-1 laptop-side acceptance checker."""

import binascii
import hashlib
import importlib.util
import pathlib
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "scripts" / "check_pod3_frozen_temperature_query.py"
SPEC = importlib.util.spec_from_file_location("pod3_b1_checker", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load B-1 acceptance checker")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def c1_payload() -> bytes:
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
        raise AssertionError("fixture payload is not 27 bytes")
    return payload


def metadata_for(raw: bytes) -> bytes:
    values = {
        "B1_STATUS": "success",
        "B1_DEVICE": "/dev/ttymxc2",
        "B1_BAUD": "38400",
        "B1_PREQUERY_QUIET_MS": "500",
        "B1_RESPONSE_WINDOW_MS": "3000",
        "B1_RESPONSE_MAX_BYTES": "65536",
        "B1_ELAPSED_MS": "3500",
        "B1_STOP_REASON": "timeout",
        "B1_RESPONSE_BYTES": str(len(raw)),
        "B1_RESPONSE_SHA256": hashlib.sha256(raw).hexdigest(),
        "B1_QUERY_FRAME_SHA256": MODULE.QUERY_FRAME_SHA256,
        "B1_QUERY_TRANSMIT_STATE": "one-complete-write",
        "B1_QUERY_WRITE_CALLS": "1",
        "B1_QUERY_WRITE_BYTES": "5",
        "B1_TERMIOS_BEFORE_SHA256": "1" * 64,
        "B1_TERMIOS_AFTER_SHA256": "1" * 64,
        "B1_TERMIOS_RESTORED": "yes",
        "B1_OWNER_GATES": (
            "pre-open,post-open,pre-write,during-each-poll,post-close"
        ),
        "B1_DURING_OWNER_CHECKS": "70",
        "B1_OWNER_SCAN_MAX_INTERVAL_MS": "50",
        "B1_UNEXPECTED_OWNER_OBSERVED": "no",
        "B1_UART_OPEN_MODE": "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
        "B1_UART_TRANSMIT_SCOPE": "one-literal-five-byte-frame",
    }
    return "".join(
        "{}={}\n".format(key, values[key]) for key in sorted(values)
    ).encode("ascii")


class AcceptanceTests(unittest.TestCase):
    def test_valid_c1_response_is_positive(self):
        raw = framed(c1_payload())
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["B1_PROTOCOL_OUTCOME"], "positive-valid-c1")
        self.assertEqual(report["B1_VALID_FRAME_COUNT"], "1")
        self.assertEqual(report["B1_VALID_C1_COUNT"], "1")
        self.assertEqual(
            report["B1_TEMPERATURES_CENTIDEG_C"],
            "2581,2575,2037,2362",
        )
        self.assertEqual(report["B1_TEMPERATURES_PLAUSIBLE"], "yes")

    def test_empty_capture_is_valid_negative(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["B1_PROTOCOL_OUTCOME"], "negative-no-bytes")

    def test_other_valid_frame_is_valid_negative(self):
        raw = framed(b"\x81\x00")
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["B1_PROTOCOL_OUTCOME"], "negative-no-c1")
        self.assertEqual(report["B1_VALID_FRAME_COUNT"], "1")

    def test_corrupt_crc_is_protocol_error(self):
        raw = bytearray(framed(c1_payload()))
        raw[-1] ^= 1
        with self.assertRaisesRegex(MODULE.ProtocolError, "CRC mismatch"):
            MODULE.classify_protocol(bytes(raw))

    def test_truncated_frame_is_protocol_error(self):
        raw = framed(c1_payload())[:-1]
        with self.assertRaisesRegex(MODULE.ProtocolError, "truncated frame"):
            MODULE.classify_protocol(raw)

    def test_bad_c1_marker_is_protocol_error(self):
        payload = bytearray(c1_payload())
        payload[5] = 0x7F
        with self.assertRaisesRegex(MODULE.ProtocolError, "marker mismatch"):
            MODULE.classify_protocol(framed(bytes(payload)))

    def test_c1_values_are_unsigned_and_implausible_sentinel_is_rejected(self):
        payload = bytearray(c1_payload())
        payload[3:5] = b"\xff\xff"
        self.assertEqual(MODULE.decode_c1(bytes(payload))[0], 65535)
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "outside broad sensor bounds",
        ):
            MODULE.classify_protocol(framed(bytes(payload)))

    def test_multiple_c1_responses_are_protocol_error(self):
        raw = framed(c1_payload()) + framed(c1_payload())
        with self.assertRaisesRegex(MODULE.ProtocolError, "at most one"):
            MODULE.classify_protocol(raw)

    def test_metadata_rejects_duplicate_or_extra_key(self):
        raw = b""
        data = metadata_for(raw) + b"B1_STATUS=success\n"
        with self.assertRaisesRegex(MODULE.AcceptanceError, "duplicated"):
            MODULE.parse_metadata(data)

        data = metadata_for(raw) + b"B1_EXTRA=value\n"
        with self.assertRaisesRegex(MODULE.AcceptanceError, "key set mismatch"):
            MODULE.parse_metadata(data)

    def test_mechanical_mismatch_is_rejected(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["B1_QUERY_WRITE_CALLS"] = "2"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "does not match reviewed value",
        ):
            MODULE.validate_mechanical(metadata, raw)

    def test_timeout_and_byte_limit_have_distinct_elapsed_bounds(self):
        raw = b"x" * 65536
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["B1_STOP_REASON"] = "byte_limit"
        metadata["B1_ELAPSED_MS"] = "750"
        MODULE.validate_mechanical(metadata, raw)

        metadata["B1_STOP_REASON"] = "timeout"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "timeout elapsed time",
        ):
            MODULE.validate_mechanical(metadata, raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
