#!/usr/bin/env python3
"""Laptop-side checker for one fixed bounded Frozen prime run.

The checker never contacts the Pod. It verifies the exact success metadata,
raw-stream hash and boundaries, independently parses CRC-valid frames, and
requires this ordered evidence:

    pre-start 0x53 inactive
    one post-start 0xd2 success acknowledgement
    post-start 0x53 active
    one post-cancel 0xd2 success acknowledgement
    post-cancel 0x53 inactive
"""

import binascii
import hashlib
import pathlib
import re
import sys
from typing import Dict, List, Optional, Tuple


PRIME_START_FRAME_SHA256 = (
    "8e3dddd9ef1b43cb78007ebe1f9da7f23a07dffbe53a02966b7fa166184e4019"
)
PRIME_CANCEL_FRAME_SHA256 = (
    "ea92e18ded726c0ff065ef825b51a2dd67b81e8112046c59e55de586212e50c7"
)
PRIME_ACK_PAYLOAD = b"\xd2\x00"
RESERVOIR_ABORT_ACTION = (
    "WATCH_CONTINUOUSLY_REMOVE_POD_POWER_NOW_IF_LEVEL_APPROACHES_"
    "PUMP_INLET_TOP_UP_BEFORE_ANY_FURTHER_PRIME"
)
APPLICATION_OPCODES = frozenset((0x07, 0x41, 0x53, 0x54, 0x55))
APPLICATION_PAYLOAD_LENGTHS = {
    0x41: 9,
    0x53: 9,
    0x54: 22,
    0x55: 46,
}
MAX_INITIAL_FRAGMENT_BYTES = 258
RAW_MAX_BYTES = 128 * 1024
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^P0B_[A-Z0-9_]+$")

FIXED_METADATA = {
    "P0B_STATUS": "success",
    "P0B_DEVICE": "/dev/ttymxc2",
    "P0B_PRIME_INTERVAL_MS": "120000",
    "P0B_START_FRAME_SHA256": PRIME_START_FRAME_SHA256,
    "P0B_CANCEL_FRAME_SHA256": PRIME_CANCEL_FRAME_SHA256,
    "P0B_START_WRITE_CALLS": "1",
    "P0B_START_WRITE_BYTES": "5",
    "P0B_CANCEL_WRITE_CALLS": "1",
    "P0B_CANCEL_WRITE_BYTES": "6",
    "P0B_ACTIVE_OBSERVED": "yes",
    "P0B_INACTIVE_AFTER_CANCEL_OBSERVED": "yes",
    "P0B_RESET_REQUIRED": "no",
    "P0B_RESET_FALLBACK_CALLS": "0",
    "P0B_RESET_CONFIRMED": "no",
    "P0B_RESET_EVIDENCE_HEX": "",
    "P0B_RESET_EVIDENCE_SHA256": "",
    "P0B_STOP_CONFIRMED": "yes",
}
DYNAMIC_METADATA = {
    "P0B_INTERRUPTED_SIGNAL",
    "P0B_ELAPSED_MS",
    "P0B_RAW_BYTES",
    "P0B_RAW_SHA256",
    "P0B_START_BOUNDARY_OFFSET",
    "P0B_CANCEL_BOUNDARY_OFFSET",
    "P0B_TERMIOS_BEFORE_SHA256",
    "P0B_TERMIOS_AFTER_SHA256",
}
PRESTART_FIXED_METADATA = {
    "P0B_PRESTART_EVIDENCE_VERSION": "1",
    "P0B_PRESTART_AUTHORIZED_DURATION_SECONDS": "120",
    "P0B_PRESTART_START_FRAME_SHA256": PRIME_START_FRAME_SHA256,
    "P0B_PRESTART_CANCEL_FRAME_SHA256": PRIME_CANCEL_FRAME_SHA256,
    "P0B_PRESTART_CANCEL_ARMED": "yes",
    "P0B_PRESTART_OPERATOR_ACK_REQUIRED": "yes",
    "P0B_PRESTART_OPERATOR_ACK_RECEIVED": "yes",
    "P0B_PRESTART_OWNER_STOPWATCH": (
        "START_NOW_FOR_120_SECONDS_AND_EXPECT_AUTOMATIC_CANCEL"
    ),
    "P0B_PRESTART_RESERVOIR_ABORT_ACTION": RESERVOIR_ABORT_ACTION,
    "P0B_PRESTART_READY": "yes",
}
PRESTART_DYNAMIC_METADATA = {
    "P0B_PRESTART_MONOTONIC_DEADLINE_NS",
    "P0B_PRESTART_EXPECTED_CANCEL_UTC",
}
PRESTART_KEYS = set(PRESTART_FIXED_METADATA) | PRESTART_DYNAMIC_METADATA
PRESTART_OFFERED_KEYS = PRESTART_KEYS - {
    "P0B_PRESTART_OPERATOR_ACK_RECEIVED"
}


class AcceptanceError(RuntimeError):
    """Mechanical evidence differs from the fixed reviewed helper."""


class ProtocolError(RuntimeError):
    """Raw protocol evidence does not prove a bounded prime and stop."""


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
    expected = (
        set(FIXED_METADATA)
        | DYNAMIC_METADATA
        | PRESTART_KEYS
    )
    actual = set(parsed)
    if actual != expected:
        raise AcceptanceError(
            "metadata key set mismatch (missing={}, extra={})".format(
                len(expected - actual),
                len(actual - expected),
            )
        )
    for key, value in FIXED_METADATA.items():
        if parsed[key] != value:
            raise AcceptanceError("{} differs from reviewed value".format(key))
    validate_prestart_handoff(parsed)
    return parsed


def validate_prestart_handoff(
    metadata: Dict[str, str],
    require_ack: bool = True,
) -> None:
    """Validate an offered or causally acknowledged timing block."""

    for key, expected in PRESTART_FIXED_METADATA.items():
        if (
            key == "P0B_PRESTART_OPERATOR_ACK_RECEIVED"
            and not require_ack
        ):
            continue
        if metadata.get(key) != expected:
            raise AcceptanceError("{} mismatch".format(key))
    deadline = metadata.get(
        "P0B_PRESTART_MONOTONIC_DEADLINE_NS",
        "",
    )
    if not re.fullmatch(r"[1-9][0-9]{8,}", deadline):
        raise AcceptanceError(
            "pre-start monotonic deadline is invalid"
        )
    expected_cancel = metadata.get(
        "P0B_PRESTART_EXPECTED_CANCEL_UTC",
        "",
    )
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
        r"[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        expected_cancel,
    ):
        raise AcceptanceError(
            "pre-start expected cancel time is invalid"
        )


def _decimal(metadata: Dict[str, str], key: str) -> int:
    value = metadata[key]
    if not value.isdecimal():
        raise AcceptanceError("{} is not unsigned decimal".format(key))
    return int(value, 10)


def validate_mechanical(
    metadata: Dict[str, str],
    raw: bytes,
) -> Tuple[int, int]:
    if len(raw) > RAW_MAX_BYTES:
        raise AcceptanceError("raw stream exceeds reviewed byte cap")
    if _decimal(metadata, "P0B_RAW_BYTES") != len(raw):
        raise AcceptanceError("raw byte count mismatch")
    raw_hash = metadata["P0B_RAW_SHA256"]
    if not HEX_SHA256.fullmatch(raw_hash) or raw_hash != _sha256(raw):
        raise AcceptanceError("raw SHA-256 mismatch")

    start = _decimal(metadata, "P0B_START_BOUNDARY_OFFSET")
    cancel = _decimal(metadata, "P0B_CANCEL_BOUNDARY_OFFSET")
    if not 0 < start <= cancel <= len(raw):
        raise AcceptanceError("write boundaries are invalid")

    signum = _decimal(metadata, "P0B_INTERRUPTED_SIGNAL")
    if signum not in (0, 1, 2, 15):
        raise AcceptanceError("interrupted signal is not reviewed")
    elapsed = _decimal(metadata, "P0B_ELAPSED_MS")
    if signum == 0 and elapsed < 120000:
        raise AcceptanceError("uninterrupted run ended before fixed interval")

    before = metadata["P0B_TERMIOS_BEFORE_SHA256"]
    after = metadata["P0B_TERMIOS_AFTER_SHA256"]
    if (
        not HEX_SHA256.fullmatch(before)
        or not HEX_SHA256.fullmatch(after)
        or before != after
    ):
        raise AcceptanceError("termios restoration hash mismatch")
    return start, cancel


def _complete_frame_at(
    raw: bytes,
    offset: int,
) -> Optional[Tuple[bytes, int]]:
    if offset >= len(raw) or raw[offset] != 0x7E:
        return None
    if len(raw) - offset < 4:
        return None
    payload_length = raw[offset + 1]
    end = offset + payload_length + 4
    if end > len(raw):
        return None
    payload = raw[offset + 2 : offset + 2 + payload_length]
    observed = int.from_bytes(raw[end - 2 : end], "big")
    if observed != binascii.crc_hqx(payload, 0x1D0F):
        return None
    return payload, end


def _validate_payload(payload: bytes) -> None:
    if not payload or (
        payload[0] not in APPLICATION_OPCODES
        and payload != PRIME_ACK_PAYLOAD
    ):
        raise ProtocolError("unexpected complete frame in prime stream")
    if payload[0] == 0x07 and (
        len(payload) < 3
        or payload[1] != len(payload) - 2
        or not payload[2:].startswith(b"FW:")
    ):
        raise ProtocolError("non-firmware diagnostic in prime stream")
    expected_length = APPLICATION_PAYLOAD_LENGTHS.get(payload[0])
    if expected_length is not None and len(payload) != expected_length:
        raise ProtocolError("application payload has invalid reviewed length")
    if payload[0] == 0x53 and payload[1] not in (0, 1):
        raise ProtocolError("prime-status payload is invalid")


def _parse_frames(raw: bytes) -> Tuple[List[Tuple[bytes, int, int]], int, int]:
    for offset in range(len(raw)):
        candidate = _complete_frame_at(raw, offset)
        if candidate is not None:
            _validate_payload(candidate[0])

    first = None
    for offset in range(min(len(raw), MAX_INITIAL_FRAGMENT_BYTES + 1)):
        parsed = _complete_frame_at(raw, offset)
        if parsed is None:
            continue
        _payload, next_offset = parsed
        if _complete_frame_at(raw, next_offset) is not None:
            first = offset
            break
    if first is None:
        raise ProtocolError("no two-frame application lock")

    frames: List[Tuple[bytes, int, int]] = []
    offset = first
    trailing = 0
    while offset < len(raw):
        start = offset
        if raw[offset] != 0x7E:
            raise ProtocolError("non-frame byte after synchronization")
        if len(raw) - offset < 4:
            trailing = len(raw) - offset
            break
        end = offset + raw[offset + 1] + 4
        if end > len(raw):
            trailing = len(raw) - offset
            break
        parsed = _complete_frame_at(raw, offset)
        if parsed is None:
            raise ProtocolError("CRC failure after synchronization")
        payload, offset = parsed
        _validate_payload(payload)
        frames.append((payload, start, offset))
    return frames, first, trailing


def classify_protocol(
    raw: bytes,
    start_boundary: int,
    cancel_boundary: int,
) -> Dict[str, str]:
    frames, initial, trailing = _parse_frames(raw)

    pre = [
        payload
        for payload, _start, end in frames
        if end <= start_boundary
    ]
    during = [
        payload
        for payload, start, end in frames
        if start >= start_boundary and end <= cancel_boundary
    ]
    post = [
        payload
        for payload, start, _end in frames
        if start >= cancel_boundary
    ]
    pre_states = [payload[1] for payload in pre if payload[0] == 0x53]
    during_states = [
        payload[1] for payload in during if payload[0] == 0x53
    ]
    post_states = [payload[1] for payload in post if payload[0] == 0x53]

    if not pre_states or pre_states[-1] != 0:
        raise ProtocolError("fresh pre-start inactive state is not proven")
    if PRIME_ACK_PAYLOAD in pre:
        raise ProtocolError("stale prime acknowledgement precedes start")
    start_acks = [
        (start, end)
        for payload, start, end in frames
        if payload == PRIME_ACK_PAYLOAD
        and start >= start_boundary
        and end <= cancel_boundary
    ]
    during_active = [
        (start, end)
        for payload, start, end in frames
        if payload[0] == 0x53
        and payload[1] == 1
        and start >= start_boundary
        and end <= cancel_boundary
    ]
    cancel_acks = [
        (start, end)
        for payload, start, end in frames
        if payload == PRIME_ACK_PAYLOAD and start >= cancel_boundary
    ]
    post_inactive = [
        (start, end)
        for payload, start, end in frames
        if payload[0] == 0x53
        and payload[1] == 0
        and start >= cancel_boundary
    ]

    if len(start_acks) != 1:
        raise ProtocolError("exact post-start acknowledgement not proven")
    if not any(
        active_start >= start_acks[0][1]
        for active_start, _active_end in during_active
    ):
        raise ProtocolError(
            "prime-active state after start acknowledgement not proven"
        )
    if len(cancel_acks) != 1:
        raise ProtocolError("exact post-cancel acknowledgement not proven")
    if not any(
        inactive_start >= cancel_acks[0][1]
        for inactive_start, _inactive_end in post_inactive
    ):
        raise ProtocolError(
            "prime-inactive state after cancel acknowledgement not proven"
        )
    if post_states[-1] != 0:
        raise ProtocolError("latest post-cancel prime state is not inactive")

    return {
        "P0B_ACCEPTANCE_STATUS": "pass",
        "P0B_PROTOCOL_OUTCOME": "bounded-prime-and-stop-confirmed",
        "P0B_VALID_FRAME_COUNT": str(len(frames)),
        "P0B_INITIAL_FRAGMENT_BYTES": str(initial),
        "P0B_TRAILING_PARTIAL_BYTES": str(trailing),
        "P0B_PRE_PRIME_STATUS_COUNT": str(len(pre_states)),
        "P0B_DURING_PRIME_STATUS_COUNT": str(len(during_states)),
        "P0B_POST_CANCEL_STATUS_COUNT": str(len(post_states)),
        "P0B_START_ACK_COUNT": str(len(start_acks)),
        "P0B_CANCEL_ACK_COUNT": str(len(cancel_acks)),
    }


def main() -> int:
    if (
        len(sys.argv) != 5
        or sys.argv[1] != "--metadata"
        or sys.argv[3] != "--raw"
    ):
        print(
            "usage: check_pod3_frozen_bounded_prime.py "
            "--metadata META --raw RAW",
            file=sys.stderr,
        )
        return 64
    try:
        metadata = _parse_metadata(pathlib.Path(sys.argv[2]).read_bytes())
        raw = pathlib.Path(sys.argv[4]).read_bytes()
        start, cancel = validate_mechanical(metadata, raw)
        report = classify_protocol(raw, start, cancel)
    except (OSError, AcceptanceError) as exc:
        print("P0B_ACCEPTANCE_STATUS=failed", file=sys.stderr)
        print(
            "P0B_ACCEPTANCE_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    except ProtocolError as exc:
        print("P0B_ACCEPTANCE_STATUS=mechanical-pass", file=sys.stderr)
        print("P0B_PROTOCOL_OUTCOME=invalid", file=sys.stderr)
        print(
            "P0B_PROTOCOL_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 2
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
