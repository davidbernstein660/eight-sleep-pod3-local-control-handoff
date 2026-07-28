#!/usr/bin/env python3
"""Laptop-side checker for one fixed S-0 two-side thermal disable.

Usage is explicitly named:

    --metadata META --raw RAW

The checker never contacts the Pod. It verifies mechanics and parses the one
continuous active-application stream across the recorded write boundary.
Periodic application frames may be interleaved or may straddle that boundary.
The two exact 0xc0 acknowledgements must both start after the write boundary;
no complete or boundary-straddling 0xc0 is accepted before attribution.
"""

import binascii
import hashlib
import pathlib
import re
import sys
from typing import Dict, List, Sequence, Tuple


DISABLE_FRAMES = (
    b"\x7e\x05\x40\x00\x00\x0a\x8c\x5f\x69"
    b"\x7e\x05\x40\x01\x00\x0a\x8c\x29\xdd"
)
DISABLE_FRAMES_SHA256 = (
    "9e6c69bb74eed11514a0834315ad4eeea64d814dcd95292f35099e115514d751"
)
LEFT_ACK = b"\xc0\x00\x00\x00\x0a\x8c"
RIGHT_ACK = b"\xc0\x00\x01\x00\x0a\x8c"
APPLICATION_OPCODES = frozenset((0x07, 0x41, 0x53, 0x54, 0x55))
MAX_INITIAL_FRAGMENT_BYTES = 258
RAW_MAX_BYTES = 128 * 1024
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^S0_[A-Z0-9_]+$")

FIXED_METADATA = {
    "S0_STATUS": "success",
    "S0_DEVICE": "/dev/ttymxc2",
    "S0_BAUD": "38400",
    "S0_PRE_BASELINE_MS": "12000",
    "S0_PRE_FRESHNESS_MS": "12000",
    "S0_POST_RESPONSE_WINDOW_MS": "5000",
    "S0_RAW_MAX_BYTES": str(RAW_MAX_BYTES),
    "S0_PRE_APPLICATION_EVIDENCE": "yes",
    "S0_PRE_C0_COMPLETE_FRAME_COUNT": "0",
    "S0_DISABLE_FRAMES_SHA256": DISABLE_FRAMES_SHA256,
    "S0_DISABLE_TRANSMIT_STATE": "one-complete-write",
    "S0_DISABLE_WRITE_CALLS": "1",
    "S0_DISABLE_WRITE_BYTES": "18",
    "S0_TERMIOS_RESTORED": "yes",
    "S0_OWNER_GATES": (
        "pre-open,post-open,pre-write,during-each-poll,post-close"
    ),
    "S0_VENDOR_HARDWARE_PROCESS_GATES": (
        "pre-open,post-open,pre-write,during-each-poll,post-close"
    ),
    "S0_OWNER_SCAN_MAX_INTERVAL_MS": "50",
    "S0_UNEXPECTED_OWNER_OBSERVED": "no",
    "S0_UART_OPEN_MODE": "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
    "S0_UART_TRANSMIT_SCOPE": (
        "one-literal-eighteen-byte-two-disable-frame-write"
    ),
}
DYNAMIC_METADATA = {
    "S0_ELAPSED_MS",
    "S0_STOP_REASON",
    "S0_RAW_BYTES",
    "S0_RAW_SHA256",
    "S0_WRITE_BOUNDARY_OFFSET",
    "S0_BASELINE_BOUNDARY_OFFSET",
    "S0_FRESHNESS_BOUNDARY_OFFSET",
    "S0_PRE_BYTES",
    "S0_PRE_SHA256",
    "S0_POST_BYTES",
    "S0_POST_SHA256",
    "S0_PRE_COMPLETE_FRAME_COUNT",
    "S0_BASELINE_COMPLETE_FRAME_COUNT",
    "S0_FRESHNESS_COMPLETE_FRAME_COUNT",
    "S0_FRESHNESS_COMPLETE_FRAME_DELTA",
    "S0_PRE_INITIAL_FRAGMENT_BYTES",
    "S0_PRE_TRAILING_PARTIAL_BYTES",
    "S0_TERMIOS_BEFORE_SHA256",
    "S0_TERMIOS_AFTER_SHA256",
    "S0_DURING_OWNER_CHECKS",
}


class AcceptanceError(RuntimeError):
    """Mechanical result does not match the fixed reviewed helper."""


class ProtocolError(RuntimeError):
    """Stream or acknowledgement attribution is not safely acceptable."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_metadata(data: bytes) -> Dict[str, str]:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AcceptanceError("metadata is not ASCII") from exc
    parsed: Dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        key, separator, value = line.partition("=")
        if not separator or not KEY_NAME.fullmatch(key):
            raise AcceptanceError(
                "metadata line {} is malformed".format(line_number)
            )
        if key in parsed:
            raise AcceptanceError("duplicate metadata key {}".format(key))
        parsed[key] = value
    expected = set(FIXED_METADATA) | DYNAMIC_METADATA
    if set(parsed) != expected:
        raise AcceptanceError(
            "metadata key set mismatch (missing={}, extra={})".format(
                len(expected - set(parsed)),
                len(set(parsed) - expected),
            )
        )
    for key, expected_value in FIXED_METADATA.items():
        if parsed[key] != expected_value:
            raise AcceptanceError("{} differs from reviewed value".format(key))
    return parsed


def _decimal(metadata: Dict[str, str], key: str) -> int:
    value = metadata[key]
    if not value.isdecimal():
        raise AcceptanceError("{} is not unsigned decimal".format(key))
    return int(value, 10)


def validate_mechanical(
    metadata: Dict[str, str],
    raw: bytes,
) -> int:
    if hashlib.sha256(DISABLE_FRAMES).hexdigest() != DISABLE_FRAMES_SHA256:
        raise AcceptanceError("checker disable literal hash invariant failed")
    if len(raw) > RAW_MAX_BYTES:
        raise AcceptanceError("raw stream exceeds reviewed cap")
    if _decimal(metadata, "S0_RAW_BYTES") != len(raw):
        raise AcceptanceError("raw byte count mismatch")
    if metadata["S0_RAW_SHA256"] != _sha256(raw):
        raise AcceptanceError("raw SHA-256 mismatch")

    boundary = _decimal(metadata, "S0_WRITE_BOUNDARY_OFFSET")
    baseline_boundary = _decimal(
        metadata,
        "S0_BASELINE_BOUNDARY_OFFSET",
    )
    freshness_boundary = _decimal(
        metadata,
        "S0_FRESHNESS_BOUNDARY_OFFSET",
    )
    if not 0 < baseline_boundary < freshness_boundary <= boundary <= len(raw):
        raise AcceptanceError("observation/write boundaries are inconsistent")
    if boundary <= 0 or boundary > len(raw):
        raise AcceptanceError("write boundary is outside raw stream")
    if _decimal(metadata, "S0_PRE_BYTES") != boundary:
        raise AcceptanceError("pre-byte count differs from boundary")
    if _decimal(metadata, "S0_POST_BYTES") != len(raw) - boundary:
        raise AcceptanceError("post-byte count mismatch")
    if metadata["S0_PRE_SHA256"] != _sha256(raw[:boundary]):
        raise AcceptanceError("pre-stream SHA-256 mismatch")
    if metadata["S0_POST_SHA256"] != _sha256(raw[boundary:]):
        raise AcceptanceError("post-stream SHA-256 mismatch")

    for key in (
        "S0_RAW_SHA256",
        "S0_PRE_SHA256",
        "S0_POST_SHA256",
        "S0_TERMIOS_BEFORE_SHA256",
        "S0_TERMIOS_AFTER_SHA256",
    ):
        if not HEX_SHA256.fullmatch(metadata[key]):
            raise AcceptanceError("{} is not lowercase SHA-256".format(key))
    if (
        metadata["S0_TERMIOS_BEFORE_SHA256"]
        != metadata["S0_TERMIOS_AFTER_SHA256"]
    ):
        raise AcceptanceError("termios before/after hashes differ")
    if _decimal(metadata, "S0_DURING_OWNER_CHECKS") == 0:
        raise AcceptanceError("no during-run owner checks recorded")

    stop_reason = metadata["S0_STOP_REASON"]
    if stop_reason not in ("timeout", "byte_limit"):
        raise AcceptanceError("stop reason is not reviewed")
    elapsed_ms = _decimal(metadata, "S0_ELAPSED_MS")
    if stop_reason == "timeout" and not 28000 <= elapsed_ms <= 37000:
        raise AcceptanceError("timeout elapsed time is outside reviewed bounds")
    if stop_reason == "byte_limit" and len(raw) != RAW_MAX_BYTES:
        raise AcceptanceError("byte-limit stop did not reach exact cap")
    return boundary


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
    if observed_crc != binascii.crc_hqx(payload, 0x1D0F):
        return None
    return payload, end


def _require_no_forbidden_complete_preframe(raw: bytes) -> None:
    for offset in range(len(raw)):
        parsed = _complete_frame_at(raw, offset)
        if parsed is None:
            continue
        payload, _ = parsed
        if not payload or payload[0] not in APPLICATION_OPCODES:
            raise ProtocolError(
                "forbidden complete frame exists before write"
            )
        if payload[0] == 0x07 and (
            len(payload) < 3
            or payload[1] != len(payload) - 2
            or not payload[2:].startswith(b"FW:")
        ):
            raise ProtocolError("non-firmware diagnostic exists before write")


def parse_active_stream(
    raw: bytes,
) -> Tuple[List[Tuple[bytes, int, int]], int, int]:
    first_frame_offset = None
    search_end = min(len(raw), MAX_INITIAL_FRAGMENT_BYTES + 1)
    for candidate in range(search_end):
        first = _complete_frame_at(raw, candidate)
        if first is None:
            continue
        _, next_offset = first
        if _complete_frame_at(raw, next_offset) is not None:
            first_frame_offset = candidate
            break
    if first_frame_offset is None:
        raise ProtocolError("no two-frame CRC-valid application lock")

    frames: List[Tuple[bytes, int, int]] = []
    offset = first_frame_offset
    trailing = 0
    while offset < len(raw):
        start = offset
        if raw[start] != 0x7E:
            raise ProtocolError(
                "non-frame byte after synchronization at {}".format(start)
            )
        remaining = len(raw) - start
        if remaining < 4:
            trailing = remaining
            break
        end = start + raw[start + 1] + 4
        if end > len(raw):
            trailing = remaining
            break
        parsed = _complete_frame_at(raw, start)
        if parsed is None:
            raise ProtocolError(
                "CRC mismatch after synchronization at {}".format(start)
            )
        payload, offset = parsed
        frames.append((payload, start, offset))
    if len(frames) < 2:
        raise ProtocolError("fewer than two complete valid frames")
    return frames, first_frame_offset, trailing


def classify_protocol(
    metadata: Dict[str, str],
    raw: bytes,
    boundary: int,
) -> Dict[str, str]:
    baseline_boundary = _decimal(
        metadata,
        "S0_BASELINE_BOUNDARY_OFFSET",
    )
    freshness_boundary = _decimal(
        metadata,
        "S0_FRESHNESS_BOUNDARY_OFFSET",
    )
    baseline_frames, _, _ = parse_active_stream(raw[:baseline_boundary])
    freshness_frames, _, _ = parse_active_stream(raw[:freshness_boundary])
    if (
        _decimal(metadata, "S0_BASELINE_COMPLETE_FRAME_COUNT")
        != len(baseline_frames)
    ):
        raise ProtocolError("target baseline frame count does not reconcile")
    if (
        _decimal(metadata, "S0_FRESHNESS_COMPLETE_FRAME_COUNT")
        != len(freshness_frames)
    ):
        raise ProtocolError("target freshness frame count does not reconcile")
    fresh_delta = len(freshness_frames) - len(baseline_frames)
    if fresh_delta <= 0:
        raise ProtocolError("freshness window contains no new complete frame")
    if (
        _decimal(metadata, "S0_FRESHNESS_COMPLETE_FRAME_DELTA")
        != fresh_delta
    ):
        raise ProtocolError("target freshness frame delta does not reconcile")

    pre_frames, pre_initial, pre_trailing = parse_active_stream(
        raw[:boundary]
    )
    _require_no_forbidden_complete_preframe(raw[:boundary])
    if _decimal(metadata, "S0_PRE_COMPLETE_FRAME_COUNT") != len(pre_frames):
        raise ProtocolError("target pre-frame count does not reconcile")
    if _decimal(metadata, "S0_PRE_INITIAL_FRAGMENT_BYTES") != pre_initial:
        raise ProtocolError("target pre-initial fragment does not reconcile")
    if _decimal(metadata, "S0_PRE_TRAILING_PARTIAL_BYTES") != pre_trailing:
        raise ProtocolError("target pre-trailing fragment does not reconcile")

    for payload, _, _ in pre_frames:
        if not payload or payload[0] not in APPLICATION_OPCODES:
            raise ProtocolError("non-application opcode before write")
        if payload[0] == 0x07 and (
            len(payload) < 3
            or payload[1] != len(payload) - 2
            or not payload[2:].startswith(b"FW:")
        ):
            raise ProtocolError("non-firmware diagnostic before write")

    frames, initial, trailing = parse_active_stream(raw)
    left_count = 0
    right_count = 0
    other_c0_count = 0
    pre_count = 0
    post_count = 0
    straddling_count = 0
    opcode_counts: Dict[int, int] = {}

    for payload, start, end in frames:
        if not payload:
            raise ProtocolError("empty payload in application stream")
        opcode = payload[0]
        opcode_counts[opcode] = opcode_counts.get(opcode, 0) + 1
        if end <= boundary:
            relation = "pre"
            pre_count += 1
        elif start >= boundary:
            relation = "post"
            post_count += 1
        else:
            relation = "straddling"
            straddling_count += 1

        if opcode == 0xC0:
            if relation != "post":
                raise ProtocolError(
                    "0xc0 response is stale or boundary-ambiguous"
                )
            if payload == LEFT_ACK:
                left_count += 1
            elif payload == RIGHT_ACK:
                right_count += 1
            else:
                other_c0_count += 1
        elif opcode not in APPLICATION_OPCODES:
            raise ProtocolError(
                "unexpected opcode 0x{:02x}".format(opcode)
            )
        elif opcode == 0x07 and (
            len(payload) < 3
            or payload[1] != len(payload) - 2
            or not payload[2:].startswith(b"FW:")
        ):
            raise ProtocolError("non-firmware diagnostic in stream")

    if left_count != 1 or right_count != 1 or other_c0_count:
        raise ProtocolError(
            "exact post-write two-side acknowledgement pair not observed"
        )

    return {
        "S0_ACCEPTANCE_STATUS": "pass",
        "S0_PROTOCOL_OUTCOME": "two-side-disable-acknowledged",
        "S0_VALID_FRAME_COUNT": str(len(frames)),
        "S0_INITIAL_FRAGMENT_BYTES": str(initial),
        "S0_TRAILING_PARTIAL_BYTES": str(trailing),
        "S0_PRE_FRAME_COUNT": str(pre_count),
        "S0_POST_FRAME_COUNT": str(post_count),
        "S0_BOUNDARY_STRADDLING_FRAME_COUNT": str(straddling_count),
        "S0_LEFT_DISABLE_ACK_COUNT": str(left_count),
        "S0_RIGHT_DISABLE_ACK_COUNT": str(right_count),
        "S0_OTHER_C0_COUNT": str(other_c0_count),
        "S0_OPCODE_COUNTS": ",".join(
            "{:02x}:{}".format(opcode, opcode_counts[opcode])
            for opcode in sorted(opcode_counts)
        ),
        "S0_PERIODIC_INTERLEAVING_TOLERATED": "yes",
        "S0_PRE_C0_ABSENT": "yes",
        "S0_FRESH_APPLICATION_PROGRESS": "yes",
        "S0_TARGET_PARKED_CENTIDEGREES": "2700",
    }


def main() -> int:
    if (
        len(sys.argv) != 5
        or sys.argv[1] != "--metadata"
        or sys.argv[3] != "--raw"
    ):
        print(
            "usage: check_pod3_thermal_disable_both.py "
            "--metadata META --raw RAW",
            file=sys.stderr,
        )
        return 64
    try:
        metadata = _parse_metadata(pathlib.Path(sys.argv[2]).read_bytes())
        raw = pathlib.Path(sys.argv[4]).read_bytes()
        boundary = validate_mechanical(metadata, raw)
        report = classify_protocol(metadata, raw, boundary)
    except (OSError, AcceptanceError) as exc:
        print("S0_ACCEPTANCE_STATUS=failed", file=sys.stderr)
        print(
            "S0_ACCEPTANCE_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    except ProtocolError as exc:
        print("S0_ACCEPTANCE_STATUS=mechanical-pass", file=sys.stderr)
        print("S0_PROTOCOL_OUTCOME=invalid", file=sys.stderr)
        print(
            "S0_PROTOCOL_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 2
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
