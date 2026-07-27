#!/usr/bin/env python3
"""Laptop-side mechanical and protocol checker for one reviewed B-1 run."""

import binascii
import hashlib
import pathlib
import re
import sys
from typing import Dict, List


QUERY_FRAME_SHA256 = (
    "5abc9f3147ed40c541c7a02a61b825ab4f4c3dca2f33de936053def28201aad7"
)
EXPECTED_KEYS = {
    "B1_STATUS",
    "B1_DEVICE",
    "B1_BAUD",
    "B1_PREQUERY_QUIET_MS",
    "B1_RESPONSE_WINDOW_MS",
    "B1_RESPONSE_MAX_BYTES",
    "B1_ELAPSED_MS",
    "B1_STOP_REASON",
    "B1_RESPONSE_BYTES",
    "B1_RESPONSE_SHA256",
    "B1_QUERY_FRAME_SHA256",
    "B1_QUERY_TRANSMIT_STATE",
    "B1_QUERY_WRITE_CALLS",
    "B1_QUERY_WRITE_BYTES",
    "B1_TERMIOS_BEFORE_SHA256",
    "B1_TERMIOS_AFTER_SHA256",
    "B1_TERMIOS_RESTORED",
    "B1_OWNER_GATES",
    "B1_DURING_OWNER_CHECKS",
    "B1_OWNER_SCAN_MAX_INTERVAL_MS",
    "B1_UNEXPECTED_OWNER_OBSERVED",
    "B1_UART_OPEN_MODE",
    "B1_UART_TRANSMIT_SCOPE",
}
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^B1_[A-Z0-9_]+$")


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
    require_exact(metadata, "B1_STATUS", "success")
    require_exact(metadata, "B1_DEVICE", "/dev/ttymxc2")
    require_exact(metadata, "B1_BAUD", "38400")
    require_exact(metadata, "B1_PREQUERY_QUIET_MS", "500")
    require_exact(metadata, "B1_RESPONSE_WINDOW_MS", "3000")
    require_exact(metadata, "B1_RESPONSE_MAX_BYTES", "65536")
    require_exact(metadata, "B1_QUERY_FRAME_SHA256", QUERY_FRAME_SHA256)
    require_exact(
        metadata,
        "B1_QUERY_TRANSMIT_STATE",
        "one-complete-write",
    )
    require_exact(metadata, "B1_QUERY_WRITE_CALLS", "1")
    require_exact(metadata, "B1_QUERY_WRITE_BYTES", "5")
    require_exact(metadata, "B1_TERMIOS_RESTORED", "yes")
    require_exact(
        metadata,
        "B1_OWNER_GATES",
        "pre-open,post-open,pre-write,during-each-poll,post-close",
    )
    require_exact(metadata, "B1_OWNER_SCAN_MAX_INTERVAL_MS", "50")
    require_exact(metadata, "B1_UNEXPECTED_OWNER_OBSERVED", "no")
    require_exact(
        metadata,
        "B1_UART_OPEN_MODE",
        "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
    )
    require_exact(
        metadata,
        "B1_UART_TRANSMIT_SCOPE",
        "one-literal-five-byte-frame",
    )

    stop_reason = metadata["B1_STOP_REASON"]
    if stop_reason not in ("timeout", "byte_limit"):
        raise AcceptanceError("B1_STOP_REASON is not reviewed")
    elapsed_ms = parse_decimal(metadata, "B1_ELAPSED_MS")
    if stop_reason == "timeout":
        if not 3400 <= elapsed_ms <= 10000:
            raise AcceptanceError(
                "timeout elapsed time is outside reviewed bounds"
            )
    elif not 500 <= elapsed_ms <= 10000:
        raise AcceptanceError(
            "byte-limit elapsed time is outside reviewed bounds"
        )
    if parse_decimal(metadata, "B1_DURING_OWNER_CHECKS") == 0:
        raise AcceptanceError("no during-query owner checks were recorded")
    if parse_decimal(metadata, "B1_RESPONSE_BYTES") != len(raw):
        raise AcceptanceError("raw byte count does not match metadata")
    if len(raw) > 65536:
        raise AcceptanceError("raw byte count exceeds reviewed cap")
    if stop_reason == "byte_limit" and len(raw) != 65536:
        raise AcceptanceError("byte-limit stop did not capture the exact cap")

    response_hash = metadata["B1_RESPONSE_SHA256"]
    before_hash = metadata["B1_TERMIOS_BEFORE_SHA256"]
    after_hash = metadata["B1_TERMIOS_AFTER_SHA256"]
    for key, value in (
        ("B1_RESPONSE_SHA256", response_hash),
        ("B1_TERMIOS_BEFORE_SHA256", before_hash),
        ("B1_TERMIOS_AFTER_SHA256", after_hash),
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


def decode_c1(payload: bytes) -> List[int]:
    if len(payload) != 27:
        raise ProtocolError("0xc1 payload length is not 27")
    expected_markers = ((1, 0), (2, 1), (5, 2), (8, 3), (11, 4))
    for index, expected in expected_markers:
        if payload[index] != expected:
            raise ProtocolError(
                "0xc1 marker mismatch at index {}".format(index)
            )
    values = []
    for start in (3, 6, 9, 12):
        values.append(int.from_bytes(payload[start : start + 2], "big"))
    return values


def classify_protocol(raw: bytes) -> Dict[str, str]:
    if not raw:
        return {
            "B1_PROTOCOL_OUTCOME": "negative-no-bytes",
            "B1_VALID_FRAME_COUNT": "0",
            "B1_VALID_C1_COUNT": "0",
            "B1_TEMPERATURES_CENTIDEG_C": "not-applicable",
            "B1_TEMPERATURES_PLAUSIBLE": "not-applicable",
        }

    frames = parse_exact_frames(raw)
    c1_payloads = [payload for payload in frames if payload and payload[0] == 0xC1]
    if not c1_payloads:
        return {
            "B1_PROTOCOL_OUTCOME": "negative-no-c1",
            "B1_VALID_FRAME_COUNT": str(len(frames)),
            "B1_VALID_C1_COUNT": "0",
            "B1_TEMPERATURES_CENTIDEG_C": "not-applicable",
            "B1_TEMPERATURES_PLAUSIBLE": "not-applicable",
        }
    if len(c1_payloads) != 1:
        raise ProtocolError("expected at most one 0xc1 response")

    values = decode_c1(c1_payloads[0])
    plausible = all(0 <= value <= 12500 for value in values)
    if not plausible:
        raise ProtocolError("0xc1 temperatures are outside broad sensor bounds")
    return {
        "B1_PROTOCOL_OUTCOME": "positive-valid-c1",
        "B1_VALID_FRAME_COUNT": str(len(frames)),
        "B1_VALID_C1_COUNT": "1",
        "B1_TEMPERATURES_CENTIDEG_C": ",".join(str(value) for value in values),
        "B1_TEMPERATURES_PLAUSIBLE": "yes",
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: check_pod3_frozen_temperature_query.py META RAW",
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
        print("B1_ACCEPTANCE_STATUS=failed", file=sys.stderr)
        print(
            "B1_ACCEPTANCE_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    except ProtocolError as exc:
        print("B1_ACCEPTANCE_STATUS=mechanical-pass", file=sys.stderr)
        print("B1_PROTOCOL_OUTCOME=invalid", file=sys.stderr)
        print(
            "B1_PROTOCOL_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 2

    report = {"B1_ACCEPTANCE_STATUS": "mechanical-pass"}
    report.update(protocol)
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
