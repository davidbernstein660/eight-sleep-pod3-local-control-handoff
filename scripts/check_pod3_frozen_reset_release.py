#!/usr/bin/env python3
"""Laptop-side mechanical checker for one fixed R-1 reset release."""

import hashlib
import pathlib
import sys
from typing import Dict


EXPECTED_PRE_STATE = bytes((0xFC, 0x7F, 0xFC, 0x77))
EXPECTED_RELEASE_STATE = bytes((0xFC, 0x7F, 0xFD, 0x77))
EXPECTED_FINAL_STATE = bytes((0xFD, 0x7F, 0xFD, 0x77))

REQUIRED_FIXED_METADATA = {
    "R1_STATUS": "success",
    "R1_DEVICE": "/dev/i2c-1",
    "R1_ADDRESS": "0x20",
    "R1_DESCRIPTOR_ACCESS": "O_RDWR",
    "R1_READ_SELECTORS": "0x02,0x06",
    "R1_FIXED_WRITE_PAYLOADS": "06fd,02fd",
    "R1_READ_TRANSACTIONS": "6",
    "R1_READ_SELECTOR_WRITE_MESSAGES": "6",
    "R1_READ_SELECTOR_WRITE_BYTES": "6",
    "R1_READ_MESSAGES": "6",
    "R1_READ_BYTES": "12",
    "R1_DATA_WRITE_TRANSACTIONS": "2",
    "R1_DATA_WRITE_MESSAGES": "2",
    "R1_DATA_WRITE_TOTAL_BYTES": "4",
    "R1_REGISTER_DATA_WRITE_BYTES": "2",
    "R1_PORT1_REGISTER_DATA_WRITE_BYTES": "0",
    "R1_TOTAL_I2C_TRANSACTIONS": "8",
    "R1_INPUT_REGISTERS_READ": "no",
    "R1_UNEXPECTED_OWNER_OBSERVED": "no",
    "R1_KERNEL_DRIVER_BOUND": "no",
    "R1_RESET_DIRECTION_CHANGED": "yes-output-to-input",
    "R1_RESET_LATCH_FINAL": "high",
    "R1_RESET_FINAL": "input-high-z-released",
    "R1_COMM_FINAL": "output-low-enabled",
    "R1_PRE_STATE": EXPECTED_PRE_STATE.hex(),
    "R1_RELEASE_STATE": EXPECTED_RELEASE_STATE.hex(),
    "R1_FINAL_STATE": EXPECTED_FINAL_STATE.hex(),
}
REQUIRED_DYNAMIC_METADATA = {
    "R1_OWNER_CHECKS",
    "R1_BINDING_CHECKS",
    "R1_RAW_SHA256",
    "R1_PRE_STATE_SHA256",
    "R1_RELEASE_STATE_SHA256",
    "R1_FINAL_STATE_SHA256",
}


class AcceptanceError(RuntimeError):
    """A mechanically invalid R-1 result."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_metadata(data: bytes) -> Dict[str, str]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AcceptanceError("metadata is not UTF-8") from exc

    parsed = {}
    for line in text.splitlines():
        if not line:
            continue
        if "=" not in line:
            raise AcceptanceError("metadata line lacks '='")
        key, value = line.split("=", 1)
        if not key.startswith("R1_"):
            raise AcceptanceError("unexpected metadata prefix")
        if key in parsed:
            raise AcceptanceError("duplicate metadata key: {}".format(key))
        parsed[key] = value
    return parsed


def _require_sha(metadata: Dict[str, str], key: str, data: bytes) -> None:
    observed = metadata.get(key)
    expected = _sha256(data)
    if observed != expected:
        raise AcceptanceError("{} mismatch".format(key))


def check_result(raw: bytes, metadata_bytes: bytes) -> Dict[str, str]:
    metadata = _parse_metadata(metadata_bytes)
    expected_keys = set(REQUIRED_FIXED_METADATA) | REQUIRED_DYNAMIC_METADATA
    if set(metadata) != expected_keys:
        missing = sorted(expected_keys - set(metadata))
        extra = sorted(set(metadata) - expected_keys)
        raise AcceptanceError(
            "metadata key set mismatch (missing={}, extra={})".format(
                len(missing),
                len(extra),
            )
        )

    for key, expected in REQUIRED_FIXED_METADATA.items():
        if metadata.get(key) != expected:
            raise AcceptanceError(
                "{} expected {!r}, got {!r}".format(
                    key,
                    expected,
                    metadata.get(key),
                )
            )

    for key in ("R1_OWNER_CHECKS", "R1_BINDING_CHECKS"):
        try:
            count = int(metadata[key])
        except (KeyError, ValueError) as exc:
            raise AcceptanceError("invalid {}".format(key)) from exc
        if count < 11:
            raise AcceptanceError("too few {}".format(key))

    if len(raw) != 12:
        raise AcceptanceError("raw result is not exactly twelve bytes")

    pre_state = raw[0:4]
    release_state = raw[4:8]
    final_state = raw[8:12]
    if pre_state != EXPECTED_PRE_STATE:
        raise AcceptanceError("pre-state bytes differ")
    if release_state != EXPECTED_RELEASE_STATE:
        raise AcceptanceError("release-state bytes differ")
    if final_state != EXPECTED_FINAL_STATE:
        raise AcceptanceError("final-state bytes differ")

    _require_sha(metadata, "R1_RAW_SHA256", raw)
    _require_sha(metadata, "R1_PRE_STATE_SHA256", pre_state)
    _require_sha(metadata, "R1_RELEASE_STATE_SHA256", release_state)
    _require_sha(metadata, "R1_FINAL_STATE_SHA256", final_state)

    return {
        "R1_ACCEPTANCE": "pass",
        "R1_PRE_STATE": pre_state.hex(),
        "R1_RELEASE_STATE": release_state.hex(),
        "R1_FINAL_STATE": final_state.hex(),
        "R1_ONLY_P0_0_CHANGED": "yes",
        "R1_PORT1_UNCHANGED": "yes",
        "R1_RESET_RELEASED": "yes",
        "R1_COMM_ENABLED": "yes",
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: check_pod3_frozen_reset_release.py RAW META",
            file=sys.stderr,
        )
        return 64

    raw_path = pathlib.Path(sys.argv[1])
    metadata_path = pathlib.Path(sys.argv[2])
    try:
        result = check_result(
            raw_path.read_bytes(),
            metadata_path.read_bytes(),
        )
    except (AcceptanceError, OSError) as exc:
        print("R1_ACCEPTANCE=fail", file=sys.stderr)
        print("R1_ACCEPTANCE_ERROR={}".format(exc), file=sys.stderr)
        return 1

    for key in sorted(result):
        print("{}={}".format(key, result[key]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
