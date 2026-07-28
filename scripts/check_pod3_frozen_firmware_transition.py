#!/usr/bin/env python3
"""Laptop-side checker for one fixed Frozen firmware-transition run.

The command-line order is named, not positional:

    --metadata META --raw RAW

This checker never contacts the Pod.
"""

import binascii
import hashlib
import pathlib
import re
import sys
from typing import Dict, List, Tuple


TRANSITION_FRAME_SHA256 = (
    "4c8da5e907870cfd37fbaf2e0a41f58aef6d695c1e025fbe7798cff715616d3a"
)
EXPECTED_KEYS = {
    "T1_STATUS",
    "T1_DEVICE",
    "T1_BAUD",
    "T1_PRE_TRANSITION_QUIET_MS",
    "T1_RESPONSE_WINDOW_MS",
    "T1_RESPONSE_MAX_BYTES",
    "T1_ELAPSED_MS",
    "T1_STOP_REASON",
    "T1_RESPONSE_BYTES",
    "T1_RESPONSE_SHA256",
    "T1_TRANSITION_FRAME_SHA256",
    "T1_TRANSITION_TRANSMIT_STATE",
    "T1_TRANSITION_WRITE_CALLS",
    "T1_TRANSITION_WRITE_BYTES",
    "T1_TERMIOS_BEFORE_SHA256",
    "T1_TERMIOS_AFTER_SHA256",
    "T1_TERMIOS_RESTORED",
    "T1_OWNER_GATES",
    "T1_VENDOR_HARDWARE_PROCESS_GATES",
    "T1_DURING_OWNER_CHECKS",
    "T1_OWNER_SCAN_MAX_INTERVAL_MS",
    "T1_UNEXPECTED_OWNER_OBSERVED",
    "T1_UART_OPEN_MODE",
    "T1_UART_TRANSMIT_SCOPE",
}
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^T1_[A-Z0-9_]+$")


class AcceptanceError(RuntimeError):
    """The captured run does not satisfy reviewed mechanical evidence."""


class ProtocolError(RuntimeError):
    """The received bytes are not a complete CRC-valid frame stream."""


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
    require_exact(metadata, "T1_STATUS", "success")
    require_exact(metadata, "T1_DEVICE", "/dev/ttymxc2")
    require_exact(metadata, "T1_BAUD", "38400")
    require_exact(metadata, "T1_PRE_TRANSITION_QUIET_MS", "500")
    require_exact(metadata, "T1_RESPONSE_WINDOW_MS", "10000")
    require_exact(metadata, "T1_RESPONSE_MAX_BYTES", "65536")
    require_exact(metadata, "T1_TRANSITION_FRAME_SHA256", TRANSITION_FRAME_SHA256)
    require_exact(
        metadata,
        "T1_TRANSITION_TRANSMIT_STATE",
        "one-complete-write",
    )
    require_exact(metadata, "T1_TRANSITION_WRITE_CALLS", "1")
    require_exact(metadata, "T1_TRANSITION_WRITE_BYTES", "5")
    require_exact(metadata, "T1_TERMIOS_RESTORED", "yes")
    require_exact(
        metadata,
        "T1_OWNER_GATES",
        "pre-open,post-open,pre-write,during-each-poll,post-close",
    )
    require_exact(
        metadata,
        "T1_VENDOR_HARDWARE_PROCESS_GATES",
        "pre-open,post-open,pre-write,during-each-poll,post-close",
    )
    require_exact(metadata, "T1_OWNER_SCAN_MAX_INTERVAL_MS", "50")
    require_exact(metadata, "T1_UNEXPECTED_OWNER_OBSERVED", "no")
    require_exact(
        metadata,
        "T1_UART_OPEN_MODE",
        "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
    )
    require_exact(
        metadata,
        "T1_UART_TRANSMIT_SCOPE",
        "one-literal-five-byte-frame",
    )

    stop_reason = metadata["T1_STOP_REASON"]
    if stop_reason not in ("timeout", "byte_limit"):
        raise AcceptanceError("T1_STOP_REASON is not reviewed")
    elapsed_ms = parse_decimal(metadata, "T1_ELAPSED_MS")
    if stop_reason == "timeout":
        if not 10400 <= elapsed_ms <= 20000:
            raise AcceptanceError(
                "timeout elapsed time is outside reviewed bounds"
            )
    elif not 500 <= elapsed_ms <= 20000:
        raise AcceptanceError(
            "byte-limit elapsed time is outside reviewed bounds"
        )
    if parse_decimal(metadata, "T1_DURING_OWNER_CHECKS") == 0:
        raise AcceptanceError("no during-transition owner checks were recorded")
    if parse_decimal(metadata, "T1_RESPONSE_BYTES") != len(raw):
        raise AcceptanceError("raw byte count does not match metadata")
    if len(raw) > 65536:
        raise AcceptanceError("raw byte count exceeds reviewed cap")
    if stop_reason == "byte_limit" and len(raw) != 65536:
        raise AcceptanceError("byte-limit stop did not capture the exact cap")

    response_hash = metadata["T1_RESPONSE_SHA256"]
    before_hash = metadata["T1_TERMIOS_BEFORE_SHA256"]
    after_hash = metadata["T1_TERMIOS_AFTER_SHA256"]
    for key, value in (
        ("T1_RESPONSE_SHA256", response_hash),
        ("T1_TERMIOS_BEFORE_SHA256", before_hash),
        ("T1_TERMIOS_AFTER_SHA256", after_hash),
    ):
        if not HEX_SHA256.fullmatch(value):
            raise AcceptanceError("{} is not a lowercase SHA-256".format(key))
    if response_hash != sha256_bytes(raw):
        raise AcceptanceError("raw SHA-256 does not match metadata")
    if before_hash != after_hash:
        raise AcceptanceError("termios before/after hashes differ")


def parse_framed_prefix(raw: bytes) -> Tuple[List[bytes], int]:
    """Verify every complete frame and count one capture-boundary suffix.

    Application diagnostics continue after startup, so a fixed observation
    window can end partway through the next otherwise-valid frame. Only one
    final incomplete frame beginning with 0x7e is accepted as a boundary
    suffix. Non-frame bytes and bad CRCs in complete frames still fail.
    """

    frames: List[bytes] = []
    offset = 0
    while offset < len(raw):
        if raw[offset] != 0x7E:
            raise ProtocolError(
                "non-frame byte at offset {}".format(offset)
            )
        if len(raw) - offset < 4:
            return frames, len(raw) - offset
        payload_length = raw[offset + 1]
        frame_length = payload_length + 4
        end = offset + frame_length
        if end > len(raw):
            return frames, len(raw) - offset
        payload = raw[offset + 2 : offset + 2 + payload_length]
        observed_crc = int.from_bytes(raw[end - 2 : end], "big")
        expected_crc = binascii.crc_hqx(payload, 0x1D0F)
        if observed_crc != expected_crc:
            raise ProtocolError(
                "CRC mismatch at offset {}".format(offset)
            )
        frames.append(payload)
        offset = end
    return frames, 0


def classify_protocol(raw: bytes) -> Dict[str, str]:
    if not raw:
        return {
            "T1_PROTOCOL_OUTCOME": "negative-no-bytes",
            "T1_VALID_FRAME_COUNT": "0",
            "T1_JUMP_ACCEPT_COUNT": "0",
            "T1_BL_JUMP_DIAGNOSTIC_COUNT": "0",
            "T1_EXPECTED_FW_VERSION_COUNT": "0",
            "T1_EXPECTED_FW_BUILD_COUNT": "0",
            "T1_UNEXPECTED_FW_VERSION_COUNT": "0",
            "T1_TRAILING_PARTIAL_BYTES": "0",
        }

    frames, trailing_partial_bytes = parse_framed_prefix(raw)
    jump_accept_count = sum(payload == b"\x90\x00" for payload in frames)
    jump_status_count = sum(
        len(payload) >= 1 and payload[0] == 0x90 for payload in frames
    )
    bl_jump_count = sum(
        b"BL: Jumping to FW" in payload for payload in frames
    )
    expected_version_count = sum(
        b"FW: Firmware initialized v1.4.122" in payload
        for payload in frames
    )
    any_version_count = sum(
        b"FW: Firmware initialized v" in payload for payload in frames
    )
    unexpected_version_count = any_version_count - expected_version_count
    expected_build_count = sum(
        b"FW:" in payload and b"d5b41de" in payload for payload in frames
    )

    if jump_status_count > 1:
        raise ProtocolError("more than one 0x90 status frame was received")
    if jump_status_count == 1 and jump_accept_count != 1:
        outcome = "transition-nonzero-or-malformed-status"
    elif unexpected_version_count:
        outcome = "application-version-mismatch"
    elif (
        jump_accept_count == 1
        and expected_version_count >= 1
        and expected_build_count >= 1
    ):
        outcome = "positive-expected-application-startup"
    elif jump_accept_count == 1:
        outcome = "accepted-application-startup-unconfirmed"
    elif expected_version_count >= 1 and expected_build_count >= 1:
        outcome = "application-startup-without-accept-frame"
    else:
        outcome = "negative-no-accept-frame"

    return {
        "T1_PROTOCOL_OUTCOME": outcome,
        "T1_VALID_FRAME_COUNT": str(len(frames)),
        "T1_JUMP_ACCEPT_COUNT": str(jump_accept_count),
        "T1_BL_JUMP_DIAGNOSTIC_COUNT": str(bl_jump_count),
        "T1_EXPECTED_FW_VERSION_COUNT": str(expected_version_count),
        "T1_EXPECTED_FW_BUILD_COUNT": str(expected_build_count),
        "T1_UNEXPECTED_FW_VERSION_COUNT": str(
            unexpected_version_count
        ),
        "T1_TRAILING_PARTIAL_BYTES": str(trailing_partial_bytes),
    }


def main() -> int:
    if (
        len(sys.argv) != 5
        or sys.argv[1] != "--metadata"
        or sys.argv[3] != "--raw"
    ):
        print(
            "usage: check_pod3_frozen_firmware_transition.py "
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
        print("T1_ACCEPTANCE_STATUS=failed", file=sys.stderr)
        print(
            "T1_ACCEPTANCE_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    except ProtocolError as exc:
        print("T1_ACCEPTANCE_STATUS=mechanical-pass", file=sys.stderr)
        print("T1_PROTOCOL_OUTCOME=invalid", file=sys.stderr)
        print(
            "T1_PROTOCOL_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 2

    report = {"T1_ACCEPTANCE_STATUS": "mechanical-pass"}
    report.update(protocol)
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
