#!/usr/bin/env python3
"""Laptop-side mechanical checker for one C-1 communications enable."""

import hashlib
import pathlib
import sys
from typing import Dict


EXPECTED_PRE_STATE = bytes((0xFF, 0x7F, 0xFF, 0x77))
EXPECTED_LATCH_STATE = bytes((0xFD, 0x7F, 0xFF, 0x77))
EXPECTED_FINAL_STATE = bytes((0xFD, 0x7F, 0xFD, 0x77))

REQUIRED_FIXED_METADATA = {
    "C1_STATUS": "success",
    "C1_DEVICE": "/dev/i2c-1",
    "C1_ADDRESS": "0x20",
    "C1_DESCRIPTOR_ACCESS": "O_RDWR",
    "C1_READ_SELECTORS": "0x02,0x06",
    "C1_FIXED_WRITE_PAYLOADS": "02fd,06fd",
    "C1_READ_TRANSACTIONS": "6",
    "C1_READ_SELECTOR_WRITE_MESSAGES": "6",
    "C1_READ_SELECTOR_WRITE_BYTES": "6",
    "C1_READ_MESSAGES": "6",
    "C1_READ_BYTES": "12",
    "C1_DATA_WRITE_TRANSACTIONS": "2",
    "C1_DATA_WRITE_MESSAGES": "2",
    "C1_DATA_WRITE_TOTAL_BYTES": "4",
    "C1_REGISTER_DATA_WRITE_BYTES": "2",
    "C1_PORT1_REGISTER_DATA_WRITE_BYTES": "0",
    "C1_TOTAL_I2C_TRANSACTIONS": "8",
    "C1_INPUT_REGISTERS_READ": "no",
    "C1_UNEXPECTED_OWNER_OBSERVED": "no",
    "C1_KERNEL_DRIVER_BOUND": "no",
    "C1_RESET_DIRECTION_CHANGED": "no",
    "C1_RESET_LATCH_FINAL": "high",
    "C1_COMM_FINAL": "output-low-enabled",
    "C1_PRE_STATE": EXPECTED_PRE_STATE.hex(),
    "C1_LATCH_STATE": EXPECTED_LATCH_STATE.hex(),
    "C1_FINAL_STATE": EXPECTED_FINAL_STATE.hex(),
}
REQUIRED_DYNAMIC_METADATA = {
    "C1_OWNER_CHECKS",
    "C1_BINDING_CHECKS",
    "C1_RAW_SHA256",
    "C1_PRE_STATE_SHA256",
    "C1_LATCH_STATE_SHA256",
    "C1_FINAL_STATE_SHA256",
}


class AcceptanceError(RuntimeError):
    """A mechanically invalid C-1 result."""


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
        if not key.startswith("C1_"):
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

    for key in ("C1_OWNER_CHECKS", "C1_BINDING_CHECKS"):
        try:
            count = int(metadata[key])
        except (KeyError, ValueError) as exc:
            raise AcceptanceError("invalid {}".format(key)) from exc
        if count < 11:
            raise AcceptanceError("too few {}".format(key))

    if len(raw) != 12:
        raise AcceptanceError("raw result is not exactly twelve bytes")

    pre_state = raw[0:4]
    latch_state = raw[4:8]
    final_state = raw[8:12]
    if pre_state != EXPECTED_PRE_STATE:
        raise AcceptanceError("pre-state bytes differ")
    if latch_state != EXPECTED_LATCH_STATE:
        raise AcceptanceError("latch-state bytes differ")
    if final_state != EXPECTED_FINAL_STATE:
        raise AcceptanceError("final-state bytes differ")

    _require_sha(metadata, "C1_RAW_SHA256", raw)
    _require_sha(metadata, "C1_PRE_STATE_SHA256", pre_state)
    _require_sha(metadata, "C1_LATCH_STATE_SHA256", latch_state)
    _require_sha(metadata, "C1_FINAL_STATE_SHA256", final_state)

    return {
        "C1_ACCEPTANCE": "pass",
        "C1_PRE_STATE": pre_state.hex(),
        "C1_LATCH_STATE": latch_state.hex(),
        "C1_FINAL_STATE": final_state.hex(),
        "C1_ONLY_P0_1_CHANGED": "yes",
        "C1_PORT1_UNCHANGED": "yes",
        "C1_RESET_SAFE": "yes",
        "C1_COMM_ENABLED": "yes",
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: check_pod3_frozen_comm_enable.py RAW META",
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
        print("C1_ACCEPTANCE=fail", file=sys.stderr)
        print("C1_ACCEPTANCE_ERROR={}".format(exc), file=sys.stderr)
        return 1

    for key in sorted(result):
        print("{}={}".format(key, result[key]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
