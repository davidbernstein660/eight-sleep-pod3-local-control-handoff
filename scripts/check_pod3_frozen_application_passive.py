#!/usr/bin/env python3
"""Laptop-side checker for one fixed passive Frozen application capture.

The command-line order is named, not positional:

    --metadata META --raw RAW

This checker never contacts the Pod. It verifies capture mechanics, finds
the first pair of consecutive complete CRC-valid frames after one bounded
opening fragment, then requires strict framing and CRC through the rest of
the stream except for one incomplete closing fragment. It prints counts and
raw numeric ranges, not diagnostic text or device identifiers.
"""

import binascii
import hashlib
import pathlib
import re
import sys
from typing import Dict, List, Sequence, Tuple


CAPTURE_DURATION_SECONDS = 180
CAPTURE_MAX_BYTES = 1024 * 1024
MAX_INITIAL_FRAGMENT_BYTES = 258
MIN_COMPLETE_FRAME_COUNT = 2

EXPECTED_KEYS = {
    "A0_STATUS",
    "A0_DEVICE",
    "A0_BAUD",
    "A0_DURATION_REQUESTED_SECONDS",
    "A0_MAX_BYTES",
    "A0_ELAPSED_MS",
    "A0_STOP_REASON",
    "A0_BYTES",
    "A0_SHA256",
    "A0_TERMIOS_BEFORE_SHA256",
    "A0_TERMIOS_AFTER_SHA256",
    "A0_TERMIOS_RESTORED",
    "A0_INPUT_FLUSH",
    "A0_OWNER_GATES",
    "A0_VENDOR_HARDWARE_PROCESS_GATES",
    "A0_DURING_OWNER_CHECKS",
    "A0_OWNER_SCAN_MAX_INTERVAL_MS",
    "A0_UNEXPECTED_OWNER_OBSERVED",
    "A0_UART_OPEN_MODE",
    "A0_UART_TRANSMIT_PATH",
}
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^A0_[A-Z0-9_]+$")
FAULT_WORD = re.compile(rb"(^|[^a-z])fault([^a-z]|$)")
FAILED_WORD = re.compile(rb"(^|[^a-z])failed([^a-z]|$)")
UNAVAILABLE_WORD = re.compile(rb"(^|[^a-z])unavailable([^a-z]|$)")


class AcceptanceError(RuntimeError):
    """The captured run does not satisfy reviewed mechanical evidence."""


class ProtocolError(RuntimeError):
    """The received bytes cannot be accepted as a bounded framed stream."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_metadata(data: bytes) -> Dict[str, str]:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AcceptanceError("metadata is not ASCII") from exc

    metadata: Dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line:
            raise AcceptanceError(
                "metadata contains a blank line at {}".format(line_number)
            )
        key, separator, value = line.partition("=")
        if not separator or not KEY_NAME.fullmatch(key):
            raise AcceptanceError(
                "metadata line {} is malformed".format(line_number)
            )
        if key in metadata:
            raise AcceptanceError("metadata key {} is duplicated".format(key))
        metadata[key] = value

    if set(metadata) != EXPECTED_KEYS:
        missing = sorted(EXPECTED_KEYS - set(metadata))
        extra = sorted(set(metadata) - EXPECTED_KEYS)
        raise AcceptanceError(
            "metadata key set mismatch (missing={}, extra={})".format(
                len(missing),
                len(extra),
            )
        )
    return metadata


def require_exact(metadata: Dict[str, str], key: str, expected: str) -> None:
    if metadata[key] != expected:
        raise AcceptanceError("{} does not match reviewed value".format(key))


def parse_decimal(metadata: Dict[str, str], key: str) -> int:
    value = metadata[key]
    if not value or not value.isdecimal():
        raise AcceptanceError("{} is not an unsigned decimal".format(key))
    return int(value, 10)


def validate_mechanical(metadata: Dict[str, str], raw: bytes) -> None:
    require_exact(metadata, "A0_STATUS", "success")
    require_exact(metadata, "A0_DEVICE", "/dev/ttymxc2")
    require_exact(metadata, "A0_BAUD", "38400")
    require_exact(
        metadata,
        "A0_DURATION_REQUESTED_SECONDS",
        str(CAPTURE_DURATION_SECONDS),
    )
    require_exact(metadata, "A0_MAX_BYTES", str(CAPTURE_MAX_BYTES))
    require_exact(metadata, "A0_TERMIOS_RESTORED", "yes")
    require_exact(
        metadata,
        "A0_INPUT_FLUSH",
        "post-raw-TCIFLUSH-before-capture",
    )
    require_exact(
        metadata,
        "A0_OWNER_GATES",
        "pre-open,during-each-poll-first-post-raw-pre-read,post-close",
    )
    require_exact(
        metadata,
        "A0_VENDOR_HARDWARE_PROCESS_GATES",
        "pre-open,during-each-poll-first-post-raw-pre-read,post-close",
    )
    require_exact(metadata, "A0_OWNER_SCAN_MAX_INTERVAL_MS", "200")
    require_exact(metadata, "A0_UNEXPECTED_OWNER_OBSERVED", "no")
    require_exact(
        metadata,
        "A0_UART_OPEN_MODE",
        "O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
    )
    require_exact(
        metadata,
        "A0_UART_TRANSMIT_PATH",
        "no-userspace-write-primitive",
    )

    stop_reason = metadata["A0_STOP_REASON"]
    if stop_reason not in ("timeout", "byte_limit"):
        raise AcceptanceError("A0_STOP_REASON is not reviewed")
    elapsed_ms = parse_decimal(metadata, "A0_ELAPSED_MS")
    if stop_reason == "timeout":
        if not 179000 <= elapsed_ms <= 210000:
            raise AcceptanceError(
                "timeout elapsed time is outside reviewed bounds"
            )
    elif not 1 <= elapsed_ms <= 210000:
        raise AcceptanceError(
            "byte-limit elapsed time is outside reviewed bounds"
        )

    if parse_decimal(metadata, "A0_DURING_OWNER_CHECKS") == 0:
        raise AcceptanceError("no during-capture owner checks were recorded")
    if parse_decimal(metadata, "A0_BYTES") != len(raw):
        raise AcceptanceError("raw byte count does not match metadata")
    if len(raw) > CAPTURE_MAX_BYTES:
        raise AcceptanceError("raw byte count exceeds reviewed cap")
    if stop_reason == "byte_limit" and len(raw) != CAPTURE_MAX_BYTES:
        raise AcceptanceError("byte-limit stop did not capture the exact cap")

    raw_hash = metadata["A0_SHA256"]
    before_hash = metadata["A0_TERMIOS_BEFORE_SHA256"]
    after_hash = metadata["A0_TERMIOS_AFTER_SHA256"]
    for key, value in (
        ("A0_SHA256", raw_hash),
        ("A0_TERMIOS_BEFORE_SHA256", before_hash),
        ("A0_TERMIOS_AFTER_SHA256", after_hash),
    ):
        if not HEX_SHA256.fullmatch(value):
            raise AcceptanceError("{} is not a lowercase SHA-256".format(key))
    if raw_hash != sha256_bytes(raw):
        raise AcceptanceError("raw SHA-256 does not match metadata")
    if before_hash != after_hash:
        raise AcceptanceError("termios before/after hashes differ")


def _complete_frame_at(raw: bytes, offset: int):
    if offset >= len(raw) or raw[offset] != 0x7E:
        return None
    if len(raw) - offset < 4:
        return None
    payload_length = raw[offset + 1]
    end = offset + payload_length + 4
    if end > len(raw):
        return None
    payload = raw[offset + 2 : offset + 2 + payload_length]
    observed_crc = int.from_bytes(raw[end - 2 : end], "big")
    expected_crc = binascii.crc_hqx(payload, 0x1D0F)
    if observed_crc != expected_crc:
        return None
    return payload, end


def parse_active_stream(raw: bytes) -> Tuple[List[bytes], int, int]:
    """Parse an already-active stream with bounded opening/closing fragments.

    At most 258 bytes can remain after opening in the middle of a maximum
    259-byte frame. Those pre-synchronization bytes are boundary evidence,
    not CRC-verified traffic. Synchronization requires two immediately
    consecutive complete valid frames. After the first frame of that pair,
    parsing is strict and never re-synchronizes past an error.
    """

    if not raw:
        return [], 0, 0

    first_frame_offset = None
    search_end = min(len(raw), MAX_INITIAL_FRAGMENT_BYTES + 1)
    for offset in range(search_end):
        first = _complete_frame_at(raw, offset)
        if first is None:
            continue
        _, next_offset = first
        if _complete_frame_at(raw, next_offset) is not None:
            first_frame_offset = offset
            break
    if first_frame_offset is None:
        raise ProtocolError(
            "no two-frame CRC-valid lock within the opening boundary"
        )

    frames: List[bytes] = []
    offset = first_frame_offset
    trailing_partial_bytes = 0
    while offset < len(raw):
        if raw[offset] != 0x7E:
            raise ProtocolError(
                "non-frame byte after synchronization at offset {}".format(
                    offset
                )
            )
        remaining = len(raw) - offset
        if remaining < 4:
            trailing_partial_bytes = remaining
            break
        payload_length = raw[offset + 1]
        end = offset + payload_length + 4
        if end > len(raw):
            trailing_partial_bytes = remaining
            break
        payload = raw[offset + 2 : offset + 2 + payload_length]
        observed_crc = int.from_bytes(raw[end - 2 : end], "big")
        expected_crc = binascii.crc_hqx(payload, 0x1D0F)
        if observed_crc != expected_crc:
            raise ProtocolError(
                "CRC mismatch after synchronization at offset {}".format(
                    offset
                )
            )
        frames.append(payload)
        offset = end

    if len(frames) < MIN_COMPLETE_FRAME_COUNT:
        raise ProtocolError(
            "fewer than {} complete CRC-valid frames".format(
                MIN_COMPLETE_FRAME_COUNT
            )
        )
    return frames, first_frame_offset, trailing_partial_bytes


def _diagnostic_text(payload: bytes):
    if not payload or payload[0] != 0x07:
        return None
    if len(payload) < 2 or payload[1] != len(payload) - 2:
        return False
    return payload[2:]


def _count_matching(texts: Sequence[bytes], token: bytes) -> int:
    return sum(token in text for text in texts)


def _index_bounds(indices: Sequence[int]) -> Tuple[str, str]:
    if not indices:
        return "none", "none"
    return str(indices[0]), str(indices[-1])


def _numeric_range(values: Sequence[int]) -> Tuple[str, str]:
    if not values:
        return "none", "none"
    return str(min(values)), str(max(values))


def _empty_inventory() -> Dict[str, str]:
    report = {
        "A0_PROTOCOL_OUTCOME": "negative-no-bytes",
        "A0_VALID_FRAME_COUNT": "0",
        "A0_INITIAL_FRAGMENT_BYTES": "0",
        "A0_TRAILING_PARTIAL_BYTES": "0",
        "A0_OPCODE_COUNTS": "none",
        "A0_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_DIAGNOSTIC_SHAPE_ERROR_COUNT": "0",
        "A0_FW_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_TEMPS_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_CAPWATER_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_CAPWATER_UNAVAILABLE_FRAME_COUNT": "0",
        "A0_FLOWRATE_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_FLOWRATE_UNAVAILABLE_FRAME_COUNT": "0",
        "A0_PUMP_LEFT_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_PUMP_RIGHT_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_TOP_FAN_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_BOTTOM_FAN_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_SOLENOID_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_FLOAT_VALVE_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_PRIMING_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_TEC_LEFT_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_TEC_RIGHT_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_TEMP_INVALID_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_FAULT_TOKEN_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_FAILED_TOKEN_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_UNAVAILABLE_TOKEN_DIAGNOSTIC_FRAME_COUNT": "0",
        "A0_HEARTBEAT_FRAME_COUNT": "0",
        "A0_TEMPERATURE_UPDATE_FRAME_COUNT": "0",
        "A0_TEMPERATURE_UPDATE_VALID_SHAPE_COUNT": "0",
        "A0_TEMPERATURE_UPDATE_SHAPE_ERROR_COUNT": "0",
        "A0_TEMPERATURE_UPDATE_ANY_NONZERO_TEMP_COUNT": "0",
        "A0_TEMPERATURE_UPDATE_ALL_ZERO_TEMP_COUNT": "0",
        "A0_TEMPERATURE_UPDATE_NONZERO_ERROR_COUNT": "0",
        "A0_TEMPERATURE_OBSERVATION": "no-temperature-update",
        "A0_TEMPERATURE_LEFT_MIN_CENTIDEGREES": "none",
        "A0_TEMPERATURE_LEFT_MAX_CENTIDEGREES": "none",
        "A0_TEMPERATURE_RIGHT_MIN_CENTIDEGREES": "none",
        "A0_TEMPERATURE_RIGHT_MAX_CENTIDEGREES": "none",
        "A0_TEMPERATURE_HEATSINK_MIN_CENTIDEGREES": "none",
        "A0_TEMPERATURE_HEATSINK_MAX_CENTIDEGREES": "none",
        "A0_TEMPERATURE_ERROR_MIN": "none",
        "A0_TEMPERATURE_ERROR_MAX": "none",
        "A0_TEMPERATURE_COUNTER_FIRST": "none",
        "A0_TEMPERATURE_COUNTER_LAST": "none",
        "A0_TEMPERATURE_UPDATE_FIRST_FRAME_INDEX": "none",
        "A0_TEMPERATURE_UPDATE_LAST_FRAME_INDEX": "none",
        "A0_CAPWATER_FIRST_FRAME_INDEX": "none",
        "A0_CAPWATER_LAST_FRAME_INDEX": "none",
        "A0_FLOWRATE_FIRST_FRAME_INDEX": "none",
        "A0_FLOWRATE_LAST_FRAME_INDEX": "none",
    }
    return report


def inventory_frames(
    frames: Sequence[bytes],
    initial_fragment_bytes: int,
    trailing_partial_bytes: int,
) -> Dict[str, str]:
    report = _empty_inventory()
    report["A0_VALID_FRAME_COUNT"] = str(len(frames))
    report["A0_INITIAL_FRAGMENT_BYTES"] = str(initial_fragment_bytes)
    report["A0_TRAILING_PARTIAL_BYTES"] = str(trailing_partial_bytes)

    opcode_counts: Dict[int, int] = {}
    for payload in frames:
        opcode = payload[0] if payload else -1
        opcode_counts[opcode] = opcode_counts.get(opcode, 0) + 1
    report["A0_OPCODE_COUNTS"] = ",".join(
        "{}:{}".format(
            "empty" if opcode < 0 else "{:02x}".format(opcode),
            opcode_counts[opcode],
        )
        for opcode in sorted(opcode_counts)
    )

    diagnostic_shape_errors = 0
    diagnostic_texts: List[bytes] = []
    diagnostic_indices: List[int] = []
    for index, payload in enumerate(frames):
        diagnostic = _diagnostic_text(payload)
        if diagnostic is False:
            diagnostic_shape_errors += 1
        elif isinstance(diagnostic, bytes):
            diagnostic_indices.append(index)
            diagnostic_texts.append(diagnostic.lower())

    fw_texts = [text for text in diagnostic_texts if text.startswith(b"fw:")]
    report["A0_DIAGNOSTIC_FRAME_COUNT"] = str(len(diagnostic_texts))
    report["A0_DIAGNOSTIC_SHAPE_ERROR_COUNT"] = str(
        diagnostic_shape_errors
    )
    report["A0_FW_DIAGNOSTIC_FRAME_COUNT"] = str(len(fw_texts))

    token_counts = {
        "A0_TEMPS_DIAGNOSTIC_FRAME_COUNT": b"[temps]",
        "A0_CAPWATER_DIAGNOSTIC_FRAME_COUNT": b"[capwater]",
        "A0_FLOWRATE_DIAGNOSTIC_FRAME_COUNT": b"[flowrate]",
        "A0_PUMP_LEFT_DIAGNOSTIC_FRAME_COUNT": b"pump[left]",
        "A0_PUMP_RIGHT_DIAGNOSTIC_FRAME_COUNT": b"pump[right]",
        "A0_TOP_FAN_DIAGNOSTIC_FRAME_COUNT": b"[top-fan]",
        "A0_BOTTOM_FAN_DIAGNOSTIC_FRAME_COUNT": b"[bottom-fan]",
        "A0_SOLENOID_DIAGNOSTIC_FRAME_COUNT": b"[solenoid]",
        "A0_FLOAT_VALVE_DIAGNOSTIC_FRAME_COUNT": b"[float_valve]",
        "A0_PRIMING_DIAGNOSTIC_FRAME_COUNT": b"[priming]",
        "A0_TEC_LEFT_DIAGNOSTIC_FRAME_COUNT": b"tec[left]",
        "A0_TEC_RIGHT_DIAGNOSTIC_FRAME_COUNT": b"tec[right]",
        "A0_TEMP_INVALID_DIAGNOSTIC_FRAME_COUNT": b"temp_invalid",
    }
    for key, token in token_counts.items():
        report[key] = str(_count_matching(fw_texts, token))
    report["A0_CAPWATER_UNAVAILABLE_FRAME_COUNT"] = str(
        sum(
            b"[capwater]" in text and b"unavailable" in text
            for text in fw_texts
        )
    )
    report["A0_FLOWRATE_UNAVAILABLE_FRAME_COUNT"] = str(
        sum(
            b"[flowrate]" in text and b"unavailable" in text
            for text in fw_texts
        )
    )
    report["A0_FAULT_TOKEN_DIAGNOSTIC_FRAME_COUNT"] = str(
        sum(FAULT_WORD.search(text) is not None for text in fw_texts)
    )
    report["A0_FAILED_TOKEN_DIAGNOSTIC_FRAME_COUNT"] = str(
        sum(FAILED_WORD.search(text) is not None for text in fw_texts)
    )
    report["A0_UNAVAILABLE_TOKEN_DIAGNOSTIC_FRAME_COUNT"] = str(
        sum(UNAVAILABLE_WORD.search(text) is not None for text in fw_texts)
    )
    report["A0_HEARTBEAT_FRAME_COUNT"] = str(
        sum(bool(payload) and payload[0] == 0x53 for payload in frames)
    )

    temperature_indices = [
        index
        for index, payload in enumerate(frames)
        if payload and payload[0] == 0x41
    ]
    shaped_temperature_payloads = [
        frames[index]
        for index in temperature_indices
        if len(frames[index]) == 9
    ]
    shape_error_count = (
        len(temperature_indices) - len(shaped_temperature_payloads)
    )
    all_zero_count = 0
    any_nonzero_count = 0
    nonzero_error_count = 0
    left_values: List[int] = []
    right_values: List[int] = []
    heatsink_values: List[int] = []
    error_values: List[int] = []
    counter_values: List[int] = []
    for payload in shaped_temperature_payloads:
        left = int.from_bytes(payload[1:3], "big")
        right = int.from_bytes(payload[3:5], "big")
        heatsink = int.from_bytes(payload[5:7], "big")
        error = payload[7]
        counter = payload[8]
        left_values.append(left)
        right_values.append(right)
        heatsink_values.append(heatsink)
        error_values.append(error)
        counter_values.append(counter)
        if left == 0 and right == 0 and heatsink == 0:
            all_zero_count += 1
        else:
            any_nonzero_count += 1
        if error != 0:
            nonzero_error_count += 1

    report["A0_TEMPERATURE_UPDATE_FRAME_COUNT"] = str(
        len(temperature_indices)
    )
    report["A0_TEMPERATURE_UPDATE_VALID_SHAPE_COUNT"] = str(
        len(shaped_temperature_payloads)
    )
    report["A0_TEMPERATURE_UPDATE_SHAPE_ERROR_COUNT"] = str(
        shape_error_count
    )
    report["A0_TEMPERATURE_UPDATE_ANY_NONZERO_TEMP_COUNT"] = str(
        any_nonzero_count
    )
    report["A0_TEMPERATURE_UPDATE_ALL_ZERO_TEMP_COUNT"] = str(
        all_zero_count
    )
    report["A0_TEMPERATURE_UPDATE_NONZERO_ERROR_COUNT"] = str(
        nonzero_error_count
    )

    if shape_error_count:
        temperature_observation = "shape-anomaly"
    elif not shaped_temperature_payloads:
        temperature_observation = "no-temperature-update"
    elif any_nonzero_count and all_zero_count:
        temperature_observation = "mixed-zero-and-nonzero-temperature-fields"
    elif any_nonzero_count:
        temperature_observation = "nonzero-temperature-fields-observed"
    else:
        temperature_observation = "only-all-zero-temperature-fields"
    report["A0_TEMPERATURE_OBSERVATION"] = temperature_observation

    for label, values in (
        ("LEFT", left_values),
        ("RIGHT", right_values),
        ("HEATSINK", heatsink_values),
    ):
        minimum, maximum = _numeric_range(values)
        report[
            "A0_TEMPERATURE_{}_MIN_CENTIDEGREES".format(label)
        ] = minimum
        report[
            "A0_TEMPERATURE_{}_MAX_CENTIDEGREES".format(label)
        ] = maximum
    error_minimum, error_maximum = _numeric_range(error_values)
    report["A0_TEMPERATURE_ERROR_MIN"] = error_minimum
    report["A0_TEMPERATURE_ERROR_MAX"] = error_maximum
    if counter_values:
        report["A0_TEMPERATURE_COUNTER_FIRST"] = str(counter_values[0])
        report["A0_TEMPERATURE_COUNTER_LAST"] = str(counter_values[-1])

    first, last = _index_bounds(temperature_indices)
    report["A0_TEMPERATURE_UPDATE_FIRST_FRAME_INDEX"] = first
    report["A0_TEMPERATURE_UPDATE_LAST_FRAME_INDEX"] = last

    capwater_indices = [
        diagnostic_indices[index]
        for index, text in enumerate(diagnostic_texts)
        if b"[capwater]" in text
    ]
    flowrate_indices = [
        diagnostic_indices[index]
        for index, text in enumerate(diagnostic_texts)
        if b"[flowrate]" in text
    ]
    first, last = _index_bounds(capwater_indices)
    report["A0_CAPWATER_FIRST_FRAME_INDEX"] = first
    report["A0_CAPWATER_LAST_FRAME_INDEX"] = last
    first, last = _index_bounds(flowrate_indices)
    report["A0_FLOWRATE_FIRST_FRAME_INDEX"] = first
    report["A0_FLOWRATE_LAST_FRAME_INDEX"] = last

    if diagnostic_shape_errors or shape_error_count:
        outcome = "framed-stream-with-known-shape-anomaly"
    elif fw_texts and temperature_indices:
        outcome = "positive-framed-application-stream"
    elif fw_texts:
        outcome = "framed-application-diagnostics-no-temperature-update"
    else:
        outcome = "framed-stream-no-fw-diagnostic"
    report["A0_PROTOCOL_OUTCOME"] = outcome
    return report


def classify_protocol(raw: bytes) -> Dict[str, str]:
    if not raw:
        return _empty_inventory()
    frames, initial_fragment_bytes, trailing_partial_bytes = (
        parse_active_stream(raw)
    )
    return inventory_frames(
        frames,
        initial_fragment_bytes,
        trailing_partial_bytes,
    )


def main() -> int:
    if (
        len(sys.argv) != 5
        or sys.argv[1] != "--metadata"
        or sys.argv[3] != "--raw"
    ):
        print(
            "usage: check_pod3_frozen_application_passive.py "
            "--metadata META --raw RAW",
            file=sys.stderr,
        )
        return 64

    metadata_path = pathlib.Path(sys.argv[2])
    raw_path = pathlib.Path(sys.argv[4])
    try:
        metadata = parse_metadata(metadata_path.read_bytes())
        raw = raw_path.read_bytes()
        validate_mechanical(metadata, raw)
        protocol = classify_protocol(raw)
    except (OSError, AcceptanceError) as exc:
        print("A0_ACCEPTANCE_STATUS=failed", file=sys.stderr)
        print(
            "A0_ACCEPTANCE_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    except ProtocolError as exc:
        print("A0_ACCEPTANCE_STATUS=mechanical-pass", file=sys.stderr)
        print("A0_PROTOCOL_OUTCOME=invalid", file=sys.stderr)
        print(
            "A0_PROTOCOL_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 2

    report = {"A0_ACCEPTANCE_STATUS": "mechanical-pass"}
    report.update(protocol)
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
