#!/usr/bin/env python3
"""Laptop-side mechanical checker for one C-0 PCAL6416A state read."""

import hashlib
import pathlib
import sys
from typing import Dict


REQUIRED_FIXED_METADATA = {
    "C0_STATUS": "success",
    "C0_DEVICE": "/dev/i2c-1",
    "C0_ADDRESS": "0x20",
    "C0_REGISTER_SELECTORS": "0x02,0x06",
    "C0_DESCRIPTOR_ACCESS": "O_RDONLY",
    "C0_ATTEMPTED_TRANSACTIONS": "2",
    "C0_COMPLETED_TRANSACTIONS": "2",
    "C0_MASTER_WRITE_MESSAGES": "2",
    "C0_MASTER_WRITE_BYTES": "2",
    "C0_REGISTER_DATA_WRITE_BYTES": "0",
    "C0_READ_MESSAGES": "2",
    "C0_READ_BYTES": "4",
    "C0_INPUT_REGISTERS_READ": "no",
    "C0_UNEXPECTED_OWNER_OBSERVED": "no",
}
REQUIRED_DYNAMIC_METADATA = {
    "C0_OWNER_CHECKS",
    "C0_RAW_SHA256",
    "C0_OUTPUT_PAIR_SHA256",
    "C0_CONFIG_PAIR_SHA256",
}


class AcceptanceError(RuntimeError):
    """A mechanically invalid C-0 result."""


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
        if not key.startswith("C0_"):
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


def _pin_state(config_byte: int, output_byte: int, pin: int) -> str:
    is_input = bool(config_byte & (1 << pin))
    output_high = bool(output_byte & (1 << pin))
    if is_input:
        return "input-high-impedance"
    return "output-high" if output_high else "output-low"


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

    try:
        owner_checks = int(metadata["C0_OWNER_CHECKS"])
    except (KeyError, ValueError) as exc:
        raise AcceptanceError("invalid C0_OWNER_CHECKS") from exc
    if owner_checks < 5:
        raise AcceptanceError("too few ownership checks")

    if len(raw) != 4:
        raise AcceptanceError("raw result is not exactly four bytes")
    _require_sha(metadata, "C0_RAW_SHA256", raw)
    _require_sha(metadata, "C0_OUTPUT_PAIR_SHA256", raw[:2])
    _require_sha(metadata, "C0_CONFIG_PAIR_SHA256", raw[2:])

    output_0, output_1, config_0, config_1 = raw
    return {
        "C0_ACCEPTANCE": "pass",
        "C0_OUTPUT_PORT_0": "0x{:02x}".format(output_0),
        "C0_OUTPUT_PORT_1": "0x{:02x}".format(output_1),
        "C0_CONFIG_PORT_0": "0x{:02x}".format(config_0),
        "C0_CONFIG_PORT_1": "0x{:02x}".format(config_1),
        "C0_FROZEN_RESET_PIN": _pin_state(config_0, output_0, 0),
        "C0_FROZEN_COMM_PIN": _pin_state(config_0, output_0, 1),
        "C0_MATCHES_PCAL_POWER_ON_DEFAULTS": (
            "yes" if raw == b"\xff\xff\xff\xff" else "no"
        ),
        "C0_MATCHES_VENDOR_CONFIG_HARDWARE": (
            "yes" if raw == b"\xfc\x3f\xfd\x31" else "no"
        ),
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: check_pod3_pcal6416a_state_read.py RAW META",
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
        print("C0_ACCEPTANCE=fail", file=sys.stderr)
        print("C0_ACCEPTANCE_ERROR={}".format(exc), file=sys.stderr)
        return 1

    for key in sorted(result):
        print("{}={}".format(key, result[key]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
