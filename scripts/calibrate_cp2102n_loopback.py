#!/usr/bin/env python3
"""Byte-for-byte CP2102N loopback calibration.

This program transmits test bytes. It must only be used while the CP2102N is
electrically isolated from the Pod and TXD is connected directly to RXD on the
adapter.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import serial


DEFAULT_USB_SERIAL = "9a8fba3082f4ef11b46ebb1b6d9880ab"
SUPPORTED_BAUDS = (38400, 115200, 921600)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def udev_properties(device: str) -> dict[str, str]:
    result = subprocess.run(
        ["udevadm", "info", "--query=property", f"--name={device}"],
        check=True,
        capture_output=True,
        text=True,
    )
    properties: dict[str, str] = {}
    for line in result.stdout.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            properties[key] = value
    return properties


def require_modemmanager_inactive() -> None:
    result = subprocess.run(
        ["systemctl", "is-active", "--quiet", "ModemManager.service"],
        check=False,
    )
    if result.returncode == 0:
        raise RuntimeError(
            "ModemManager is active; stop or runtime-mask it before calibration"
        )


def create_output(path: Path, document: dict[str, object]) -> None:
    if not path.parent.is_dir():
        raise RuntimeError(f"output directory does not exist: {path.parent}")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(document, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", required=True, help="stable /dev/serial/by-id path")
    parser.add_argument(
        "--expected-usb-serial",
        default=DEFAULT_USB_SERIAL,
        help="required CP2102N USB serial number",
    )
    parser.add_argument(
        "--baud",
        type=int,
        action="append",
        choices=SUPPORTED_BAUDS,
        help="baud to test; repeat as needed (default: all supported rates)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="new JSON result file; existing files are never overwritten",
    )
    parser.add_argument(
        "--fixture-isolated-and-txd-rxd-looped",
        action="store_true",
        help="required physical-safety acknowledgement",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.fixture_isolated_and_txd_rxd_looped:
        raise RuntimeError(
            "refusing to transmit: isolate the Pod fixture, loop TXD directly to "
            "RXD, and pass --fixture-isolated-and-txd-rxd-looped"
        )

    require_modemmanager_inactive()
    device_path = Path(args.device)
    if not device_path.exists():
        raise RuntimeError(f"serial device does not exist: {device_path}")

    properties = udev_properties(str(device_path))
    observed_serial = properties.get("ID_SERIAL_SHORT")
    if observed_serial != args.expected_usb_serial:
        raise RuntimeError(
            "unexpected USB serial: "
            f"expected {args.expected_usb_serial}, observed {observed_serial!r}"
        )

    bauds = args.baud or list(SUPPORTED_BAUDS)
    pattern = bytes(range(256)) * 4
    expected_hash = hashlib.sha256(pattern).hexdigest()
    results: list[dict[str, object]] = []

    with serial.Serial(
        port=str(device_path),
        baudrate=bauds[0],
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=0.05,
        write_timeout=5,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
        exclusive=True,
    ) as uart:
        uart.dtr = False
        uart.rts = False

        for baud in bauds:
            uart.baudrate = baud
            uart.reset_input_buffer()
            uart.reset_output_buffer()
            time.sleep(0.1)

            started = time.monotonic()
            written = uart.write(pattern)
            uart.flush()
            received = bytearray()
            deadline = started + 5.0
            while len(received) < len(pattern) and time.monotonic() < deadline:
                received.extend(uart.read(len(pattern) - len(received)))
            elapsed = time.monotonic() - started

            received_bytes = bytes(received)
            received_hash = hashlib.sha256(received_bytes).hexdigest()
            mismatch_index = next(
                (
                    index
                    for index, (expected, observed) in enumerate(
                        zip(pattern, received_bytes)
                    )
                    if expected != observed
                ),
                None,
            )
            if mismatch_index is None and len(received_bytes) != len(pattern):
                mismatch_index = len(received_bytes)

            passed = (
                written == len(pattern)
                and received_bytes == pattern
                and received_hash == expected_hash
            )
            results.append(
                {
                    "baud": baud,
                    "elapsed_seconds": round(elapsed, 6),
                    "expected_bytes": len(pattern),
                    "expected_sha256": expected_hash,
                    "first_mismatch_index": mismatch_index,
                    "passed": passed,
                    "received_bytes": len(received_bytes),
                    "received_sha256": received_hash,
                    "written_bytes": written,
                }
            )
            print(
                f"baud={baud} written={written} received={len(received_bytes)} "
                f"sha256_match={received_hash == expected_hash} pass={passed}",
                flush=True,
            )

    document: dict[str, object] = {
        "calibration": "CP2102N direct TXD-to-RXD byte loopback",
        "completed_at_utc": utc_now(),
        "device_requested": str(device_path),
        "device_resolved": os.path.realpath(device_path),
        "fixture_isolated": True,
        "host": platform.node(),
        "kernel": platform.release(),
        "passed": all(bool(result["passed"]) for result in results),
        "pyserial_version": serial.__version__,
        "python_version": platform.python_version(),
        "results": results,
        "serial_settings": "8N1, no software or hardware flow control",
        "usb_properties": {
            key: properties.get(key)
            for key in (
                "ID_BUS",
                "ID_MODEL",
                "ID_MODEL_ID",
                "ID_SERIAL",
                "ID_SERIAL_SHORT",
                "ID_VENDOR",
                "ID_VENDOR_ID",
            )
        },
    }
    create_output(args.output, document)
    print(f"result={args.output}", flush=True)
    return 0 if document["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, serial.SerialException) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
