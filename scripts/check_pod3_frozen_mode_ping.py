#!/usr/bin/env python3
"""Laptop-side mechanical and protocol checker for one reviewed B-2 run."""

import binascii
import hashlib
import pathlib
import re
import sys
from typing import Dict, List


PING_FRAME_SHA256 = (
    "8fa6d1904b6929debc7332124e65feb42f4bd63d953fab95c2a8e62a963770c5"
)
EXPECTED_KEYS = {
    "B2_STATUS",
    "B2_DEVICE",
    "B2_BAUD",
    "B2_PRE_PING_QUIET_MS",
    "B2_RESPONSE_WINDOW_MS",
    "B2_RESPONSE_MAX_BYTES",
    "B2_ELAPSED_MS",
    "B2_STOP_REASON",
    "B2_RESPONSE_BYTES",
    "B2_RESPONSE_SHA256",
    "B2_PING_FRAME_SHA256",
    "B2_PING_TRANSMIT_STATE",
    "B2_PING_WRITE_CALLS",
    "B2_PING_WRITE_BYTES",
    "B2_TERMIOS_BEFORE_SHA256",
    "B2_TERMIOS_AFTER_SHA256",
    "B2_TERMIOS_RESTORED",
    "B2_OWNER_GATES",
    "B2_DURING_OWNER_CHECKS",
    "B2_OWNER_SCAN_MAX_INTERVAL_MS",
    "B2_UNEXPECTED_OWNER_OBSERVED",
    "B2_UART_OPEN_MODE",
    "B2_UART_TRANSMIT_SCOPE",
}
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^B2_[A-Z0-9_]+$")


class AcceptanceError(RuntimeError):
    """The captured run does not satisfy reviewed mechanical evidence."""


class ProtocolError(RuntimeError):
    """The received bytes are not one complete CRC-valid frame stream."""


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
    require_exact(metadata, "B2_STATUS", "success")
    require_exact(metadata, "B2_DEVICE", "/dev/ttymxc2")
    require_exact(metadata, "B2_BAUD", "38400")
    require_exact(metadata, "B2_PRE_PING_QUIET_MS", "500")
    require_exact(metadata, "B2_RESPONSE_WINDOW_MS", "3000")
    require_exact(metadata, "B2_RESPONSE_MAX_BYTES", "65536")
    require_exact(metadata, "B2_PING_FRAME_SHA256", PING_FRAME_SHA256)
    require_exact(
        metadata,
        "B2_PING_TRANSMIT_STATE",
        "one-complete-write",
    )
    require_exact(metadata, "B2_PING_WRITE_CALLS", "1")
    require_exact(metadata, "B2_PING_WRITE_BYTES", "5")
    require_exact(metadata, "B2_TERMIOS_RESTORED", "yes")
    require_exact(
        metadata,
        "B2_OWNER_GATES",
        "pre-open,post-open,pre-write,during-each-poll,post-close",
    )
    require_exact(metadata, "B2_OWNER_SCAN_MAX_INTERVAL_MS", "50")
    require_exact(metadata, "B2_UNEXPECTED_OWNER_OBSERVED", "no")
    require_exact(
        metadata,
        "B2_UART_OPEN_MODE",
        "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
    )
    require_exact(
        metadata,
        "B2_UART_TRANSMIT_SCOPE",
        "one-literal-five-byte-frame",
    )

    stop_reason = metadata["B2_STOP_REASON"]
    if stop_reason not in ("timeout", "byte_limit"):
        raise AcceptanceError("B2_STOP_REASON is not reviewed")
    elapsed_ms = parse_decimal(metadata, "B2_ELAPSED_MS")
    if stop_reason == "timeout":
        if not 3400 <= elapsed_ms <= 10000:
            raise AcceptanceError(
                "timeout elapsed time is outside reviewed bounds"
            )
    elif not 500 <= elapsed_ms <= 10000:
        raise AcceptanceError(
            "byte-limit elapsed time is outside reviewed bounds"
        )
    if parse_decimal(metadata, "B2_DURING_OWNER_CHECKS") == 0:
        raise AcceptanceError("no during-ping owner checks were recorded")
    if parse_decimal(metadata, "B2_RESPONSE_BYTES") != len(raw):
        raise AcceptanceError("raw byte count does not match metadata")
    if len(raw) > 65536:
        raise AcceptanceError("raw byte count exceeds reviewed cap")
    if stop_reason == "byte_limit" and len(raw) != 65536:
        raise AcceptanceError("byte-limit stop did not capture the exact cap")

    response_hash = metadata["B2_RESPONSE_SHA256"]
    before_hash = metadata["B2_TERMIOS_BEFORE_SHA256"]
    after_hash = metadata["B2_TERMIOS_AFTER_SHA256"]
    for key, value in (
        ("B2_RESPONSE_SHA256", response_hash),
        ("B2_TERMIOS_BEFORE_SHA256", before_hash),
        ("B2_TERMIOS_AFTER_SHA256", after_hash),
    ):
        if not HEX_SHA256.fullmatch(value):
            raise AcceptanceError("{} is not a lowercase SHA-256".format(key))
    if response_hash != sha256_bytes(raw):
        raise AcceptanceError("raw SHA-256 does not match metadata")
    if before_hash != after_hash:
        raise AcceptanceError("termios before/after hashes differ")


def parse_exact_frames(raw: bytes) -> List[bytes]:
    frames: List[bytes] = []
    offset = 0
    while offset < len(raw):
        if raw[offset] != 0x7E:
            raise ProtocolError(
                "non-frame byte at offset {}".format(offset)
            )
        if len(raw) - offset < 4:
            raise ProtocolError(
                "truncated frame header at offset {}".format(offset)
            )
        payload_length = raw[offset + 1]
        frame_length = payload_length + 4
        end = offset + frame_length
        if end > len(raw):
            raise ProtocolError(
                "truncated frame at offset {}".format(offset)
            )
        payload = raw[offset + 2 : offset + 2 + payload_length]
        observed_crc = int.from_bytes(raw[end - 2 : end], "big")
        expected_crc = binascii.crc_hqx(payload, 0x1D0F)
        if observed_crc != expected_crc:
            raise ProtocolError(
                "CRC mismatch at offset {}".format(offset)
            )
        frames.append(payload)
        offset = end
    return frames


def classify_protocol(raw: bytes) -> Dict[str, str]:
    if not raw:
        return {
            "B2_PROTOCOL_OUTCOME": "negative-no-bytes",
            "B2_VALID_FRAME_COUNT": "0",
            "B2_VALID_PONG_COUNT": "0",
            "B2_FROZEN_MODE": "unobserved",
            "B2_PONG_MODE_BYTE_HEX": "not-applicable",
            "B2_PONG_MODE_ASCII": "not-applicable",
        }

    frames = parse_exact_frames(raw)
    if len(frames) != 1:
        raise ProtocolError("expected exactly one Pong frame")
    payload = frames[0]
    if len(payload) != 3:
        raise ProtocolError("Pong payload length is not 3")
    if payload[:2] != b"\x81\x00":
        raise ProtocolError("response is not a successful Pong")
    if payload[2] == 0x42:
        mode = "bootloader"
        outcome = "positive-bootloader-pong"
    elif payload[2] == 0x46:
        mode = "firmware"
        outcome = "positive-firmware-pong"
    else:
        raise ProtocolError("Pong mode byte is neither 0x42 nor 0x46")
    return {
        "B2_PROTOCOL_OUTCOME": outcome,
        "B2_VALID_FRAME_COUNT": "1",
        "B2_VALID_PONG_COUNT": "1",
        "B2_FROZEN_MODE": mode,
        "B2_PONG_MODE_BYTE_HEX": "{:02x}".format(payload[2]),
        "B2_PONG_MODE_ASCII": chr(payload[2]),
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: check_pod3_frozen_mode_ping.py META RAW",
            file=sys.stderr,
        )
        return 64

    metadata_path = pathlib.Path(sys.argv[1])
    raw_path = pathlib.Path(sys.argv[2])
    try:
        metadata = parse_metadata(metadata_path.read_bytes())
        raw = raw_path.read_bytes()
        validate_mechanical(metadata, raw)
        protocol = classify_protocol(raw)
    except (OSError, AcceptanceError) as exc:
        print("B2_ACCEPTANCE_STATUS=failed", file=sys.stderr)
        print(
            "B2_ACCEPTANCE_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    except ProtocolError as exc:
        print("B2_ACCEPTANCE_STATUS=mechanical-pass", file=sys.stderr)
        print("B2_PROTOCOL_OUTCOME=invalid", file=sys.stderr)
        print(
            "B2_PROTOCOL_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 2

    report = {"B2_ACCEPTANCE_STATUS": "mechanical-pass"}
    report.update(protocol)
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
