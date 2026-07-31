#!/usr/bin/env python3
"""Host-only tests for the A-0 passive application checker."""

import binascii
import hashlib
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (
    REPO_ROOT
    / "scripts"
    / "check_pod3_frozen_application_passive.py"
)
SPEC = importlib.util.spec_from_file_location("pod3_a0_checker", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load A-0 acceptance checker")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def diagnostic(text: str) -> bytes:
    encoded = text.encode("ascii")
    return framed(b"\x07" + bytes([len(encoded)]) + encoded)


def temperature_update(
    left: int,
    right: int,
    heatsink: int,
    error: int,
    counter: int,
) -> bytes:
    payload = (
        b"\x41"
        + left.to_bytes(2, "big")
        + right.to_bytes(2, "big")
        + heatsink.to_bytes(2, "big")
        + bytes([error, counter])
    )
    return framed(payload)


def representative_stream() -> bytes:
    return b"".join(
        (
            diagnostic("FW: [temps] 0 reads failed out of 0"),
            temperature_update(0, 0, 0, 0, 7),
            diagnostic("FW: [capwater] sensor unavailable"),
            diagnostic("FW: [flowrate] sensor unavailable"),
            temperature_update(2510, 2520, 3010, 0, 8),
            diagnostic("FW: pump[left] off @ 0.001V 0.000A"),
            diagnostic("FW: pump[right] off @ 0.001V 0.000A"),
            diagnostic("FW: [top-fan] 0.00 @ 0 rpm"),
            diagnostic("FW: [bottom-fan] 0.20 @ 312 rpm"),
            diagnostic("FW: [solenoid] solenoid_current @ 0.001A"),
            diagnostic("FW: [float_valve] solenoid_current @ 0.000A"),
            diagnostic("FW: [priming] done"),
            diagnostic("FW: tec[left] locked (temp_invalid)"),
            diagnostic("FW: tec[right] locked (pump)"),
            framed(b"\x53\x00\x01"),
        )
    )


def metadata_for(raw: bytes) -> bytes:
    values = {
        "A0_STATUS": "success",
        "A0_DEVICE": "/dev/ttymxc2",
        "A0_BAUD": "38400",
        "A0_DURATION_REQUESTED_SECONDS": "180",
        "A0_MAX_BYTES": "1048576",
        "A0_ELAPSED_MS": "180033",
        "A0_STOP_REASON": "timeout",
        "A0_BYTES": str(len(raw)),
        "A0_SHA256": hashlib.sha256(raw).hexdigest(),
        "A0_TERMIOS_BEFORE_SHA256": "1" * 64,
        "A0_TERMIOS_AFTER_SHA256": "1" * 64,
        "A0_TERMIOS_RESTORED": "yes",
        "A0_INPUT_FLUSH": "post-raw-TCIFLUSH-before-capture",
        "A0_OWNER_GATES": (
            "pre-open,during-each-poll-first-post-raw-pre-read,post-close"
        ),
        "A0_VENDOR_HARDWARE_PROCESS_GATES": (
            "pre-open,during-each-poll-first-post-raw-pre-read,post-close"
        ),
        "A0_DURING_OWNER_CHECKS": "800",
        "A0_OWNER_SCAN_MAX_INTERVAL_MS": "200",
        "A0_UNEXPECTED_OWNER_OBSERVED": "no",
        "A0_UART_OPEN_MODE": (
            "O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC"
        ),
        "A0_UART_TRANSMIT_PATH": "no-userspace-write-primitive",
    }
    return "".join(
        "{}={}\n".format(key, values[key]) for key in sorted(values)
    ).encode("ascii")


class ApplicationAcceptanceTests(unittest.TestCase):
    def test_representative_stream_inventory_is_bounded_and_useful(self):
        raw = representative_stream()
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["A0_PROTOCOL_OUTCOME"],
            "positive-framed-application-stream",
        )
        self.assertEqual(report["A0_VALID_FRAME_COUNT"], "15")
        self.assertEqual(report["A0_INITIAL_FRAGMENT_BYTES"], "0")
        self.assertEqual(report["A0_TRAILING_PARTIAL_BYTES"], "0")
        self.assertEqual(report["A0_TEMPERATURE_UPDATE_FRAME_COUNT"], "2")
        self.assertEqual(
            report["A0_TEMPERATURE_OBSERVATION"],
            "mixed-zero-and-nonzero-temperature-fields",
        )
        self.assertEqual(
            report["A0_TEMPERATURE_LEFT_MIN_CENTIDEGREES"],
            "0",
        )
        self.assertEqual(
            report["A0_TEMPERATURE_LEFT_MAX_CENTIDEGREES"],
            "2510",
        )
        self.assertEqual(report["A0_TEMPERATURE_COUNTER_FIRST"], "7")
        self.assertEqual(report["A0_TEMPERATURE_COUNTER_LAST"], "8")
        self.assertEqual(report["A0_CAPWATER_UNAVAILABLE_FRAME_COUNT"], "1")
        self.assertEqual(report["A0_FLOWRATE_UNAVAILABLE_FRAME_COUNT"], "1")
        self.assertEqual(report["A0_PUMP_LEFT_DIAGNOSTIC_FRAME_COUNT"], "1")
        self.assertEqual(report["A0_PUMP_RIGHT_DIAGNOSTIC_FRAME_COUNT"], "1")
        self.assertEqual(report["A0_BOTTOM_FAN_DIAGNOSTIC_FRAME_COUNT"], "1")
        self.assertEqual(report["A0_HEARTBEAT_FRAME_COUNT"], "1")
        self.assertIn("41:2", report["A0_OPCODE_COUNTS"])
        self.assertIn("53:1", report["A0_OPCODE_COUNTS"])

    def test_opening_fragment_and_one_closing_partial_are_accepted(self):
        closing = diagnostic("FW: next diagnostic")[:-3]
        raw = b"opening-fragment" + representative_stream() + closing
        frames, initial, trailing = MODULE.parse_active_stream(raw)
        self.assertEqual(len(frames), 15)
        self.assertEqual(initial, len(b"opening-fragment"))
        self.assertEqual(trailing, len(closing))

    def test_crc_failure_after_synchronization_is_not_resynchronized(self):
        first = framed(b"\x53\x00\x01")
        second = diagnostic("FW: lock established")
        corrupt = bytearray(diagnostic("FW: corrupt"))
        corrupt[-1] ^= 1
        later = diagnostic("FW: valid later")
        with self.assertRaisesRegex(MODULE.ProtocolError, "CRC mismatch"):
            MODULE.parse_active_stream(
                first + second + bytes(corrupt) + later
            )

    def test_nonempty_capture_without_valid_frame_is_protocol_error(self):
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "no two-frame CRC-valid lock",
        ):
            MODULE.classify_protocol(b"x" * 100)

    def test_one_valid_frame_is_insufficient_to_claim_synchronization(self):
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "no two-frame CRC-valid lock",
        ):
            MODULE.classify_protocol(framed(b"\x53\x00\x01"))

    def test_lone_valid_decoy_is_skipped_in_favor_of_consecutive_pair(self):
        decoy = framed(b"\x53\x00\x01")
        spacer = b"not-a-frame"
        first_real = diagnostic("FW: first real frame")
        second_real = diagnostic("FW: second real frame")
        raw = decoy + spacer + first_real + second_real

        frames, initial, trailing = MODULE.parse_active_stream(raw)

        self.assertEqual(initial, len(decoy) + len(spacer))
        self.assertEqual(len(frames), 2)
        self.assertEqual(frames[0][2:], b"FW: first real frame")
        self.assertEqual(frames[1][2:], b"FW: second real frame")
        self.assertEqual(trailing, 0)

    def test_opening_fragment_cannot_exceed_one_maximum_frame_remainder(self):
        raw = b"x" * 259 + framed(b"\x53\x00\x01") * 2
        with self.assertRaisesRegex(
            MODULE.ProtocolError,
            "opening boundary",
        ):
            MODULE.classify_protocol(raw)

    def test_empty_capture_is_a_mechanical_negative(self):
        raw = b""
        metadata = MODULE.parse_metadata(metadata_for(raw))
        MODULE.validate_mechanical(metadata, raw)
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["A0_PROTOCOL_OUTCOME"], "negative-no-bytes")
        self.assertEqual(report["A0_VALID_FRAME_COUNT"], "0")
        self.assertEqual(
            report["A0_TEMPERATURE_OBSERVATION"],
            "no-temperature-update",
        )

    def test_temperature_shape_anomaly_is_reported_without_decoding(self):
        raw = framed(b"\x41\x01\x02") + diagnostic("FW: still framed")
        report = MODULE.classify_protocol(raw)
        self.assertEqual(report["A0_TEMPERATURE_UPDATE_FRAME_COUNT"], "1")
        self.assertEqual(
            report["A0_TEMPERATURE_UPDATE_SHAPE_ERROR_COUNT"],
            "1",
        )
        self.assertEqual(
            report["A0_TEMPERATURE_OBSERVATION"],
            "shape-anomaly",
        )
        self.assertEqual(
            report["A0_PROTOCOL_OUTCOME"],
            "framed-stream-with-known-shape-anomaly",
        )

    def test_diagnostic_word_counts_do_not_count_default_as_fault(self):
        raw = b"".join(
            (
                diagnostic("FW: default state"),
                diagnostic("FW: fault observed"),
                diagnostic("FW: failed sensor unavailable"),
            )
        )
        report = MODULE.classify_protocol(raw)
        self.assertEqual(
            report["A0_FAULT_TOKEN_DIAGNOSTIC_FRAME_COUNT"],
            "1",
        )
        self.assertEqual(
            report["A0_FAILED_TOKEN_DIAGNOSTIC_FRAME_COUNT"],
            "1",
        )
        self.assertEqual(
            report["A0_UNAVAILABLE_TOKEN_DIAGNOSTIC_FRAME_COUNT"],
            "1",
        )

    def test_metadata_rejects_duplicate_extra_and_mechanical_drift(self):
        raw = representative_stream()
        with self.assertRaisesRegex(MODULE.AcceptanceError, "duplicated"):
            MODULE.parse_metadata(
                metadata_for(raw) + b"A0_STATUS=success\n"
            )
        with self.assertRaisesRegex(MODULE.AcceptanceError, "key set mismatch"):
            MODULE.parse_metadata(metadata_for(raw) + b"A0_EXTRA=value\n")

        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["A0_UART_TRANSMIT_PATH"] = "present"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "does not match reviewed value",
        ):
            MODULE.validate_mechanical(metadata, raw)

        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["A0_INPUT_FLUSH"] = "not-performed"
        with self.assertRaisesRegex(
            MODULE.AcceptanceError,
            "does not match reviewed value",
        ):
            MODULE.validate_mechanical(metadata, raw)

    def test_timeout_and_byte_limit_have_distinct_bounds(self):
        raw = b"x" * MODULE.CAPTURE_MAX_BYTES
        metadata = MODULE.parse_metadata(metadata_for(raw))
        metadata["A0_STOP_REASON"] = "byte_limit"
        metadata["A0_ELAPSED_MS"] = "1000"
        MODULE.validate_mechanical(metadata, raw)

        metadata["A0_STOP_REASON"] = "timeout"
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

    def test_named_cli_accepts_representative_stream(self):
        raw = representative_stream()
        with tempfile.TemporaryDirectory() as directory:
            base = pathlib.Path(directory)
            metadata_path = base / "application-passive.meta"
            raw_path = base / "application-passive.raw"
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
            b"A0_PROTOCOL_OUTCOME=positive-framed-application-stream",
            completed.stdout,
        )
        self.assertNotIn(b"FW:", completed.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
