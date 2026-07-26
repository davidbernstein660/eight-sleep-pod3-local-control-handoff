#!/usr/bin/env python3
"""Capture raw UART bytes without transmitting serial data."""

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
            "ModemManager is active; stop or runtime-mask it before capture"
        )


def exclusive_binary_output(path: Path):
    if not path.parent.is_dir():
        raise RuntimeError(f"output directory does not exist: {path.parent}")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(descriptor, "wb")


def write_metadata(path: Path, document: dict[str, object]) -> None:
    if not path.parent.is_dir():
        raise RuntimeError(f"metadata directory does not exist: {path.parent}")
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
        required=True,
        choices=SUPPORTED_BAUDS,
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=180.0,
        help="capture duration in seconds (default: 180)",
    )
    parser.add_argument("--terminal", required=True, help="physical terminal label")
    parser.add_argument(
        "--boot-mode",
        required=True,
        choices=("bench", "normal", "recovery"),
    )
    parser.add_argument(
        "--raw-output",
        type=Path,
        required=True,
        help="new raw capture file; existing files are never overwritten",
    )
    parser.add_argument(
        "--metadata-output",
        type=Path,
        help="new JSON metadata file (default: RAW-OUTPUT.json)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not 1.0 <= args.duration <= 600.0:
        raise RuntimeError("--duration must be between 1 and 600 seconds")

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

    raw_path = args.raw_output
    metadata_path = args.metadata_output or Path(f"{raw_path}.json")
    if raw_path == metadata_path:
        raise RuntimeError("raw and metadata outputs must be different paths")
    if raw_path.exists() or metadata_path.exists():
        raise RuntimeError("refusing to overwrite an existing capture or metadata file")

    started_at_utc = utc_now()
    started = time.monotonic()
    chunks: list[dict[str, object]] = []
    byte_count = 0
    status = "completed"

    try:
        with exclusive_binary_output(raw_path) as raw_stream:
            with serial.Serial(
                port=str(device_path),
                baudrate=args.baud,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.1,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False,
                exclusive=True,
            ) as uart:
                uart.dtr = False
                uart.rts = False
                uart.reset_input_buffer()
                print(
                    f"CAPTURE_READY terminal={args.terminal} baud={args.baud} "
                    f"duration={args.duration:g}s",
                    flush=True,
                )

                while True:
                    elapsed = time.monotonic() - started
                    if elapsed >= args.duration:
                        break
                    data = uart.read(4096)
                    if not data:
                        continue
                    received_at = time.monotonic() - started
                    raw_stream.write(data)
                    byte_count += len(data)
                    chunks.append(
                        {
                            "byte_count": len(data),
                            "cumulative_bytes": byte_count,
                            "received_at_seconds": round(received_at, 6),
                        }
                    )

            raw_stream.flush()
            os.fsync(raw_stream.fileno())
    except KeyboardInterrupt:
        status = "interrupted"

    finished = time.monotonic()
    finished_at_utc = utc_now()
    raw_hash = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    document: dict[str, object] = {
        "baud": args.baud,
        "boot_mode": args.boot_mode,
        "bytes_captured": byte_count,
        "capture_chunks": chunks,
        "device_requested": str(device_path),
        "device_resolved": os.path.realpath(device_path),
        "duration_actual_seconds": round(finished - started, 6),
        "duration_requested_seconds": args.duration,
        "finished_at_utc": finished_at_utc,
        "host": platform.node(),
        "kernel": platform.release(),
        "metadata_output": str(metadata_path),
        "pyserial_version": serial.__version__,
        "python_version": platform.python_version(),
        "raw_output": str(raw_path),
        "raw_sha256": raw_hash,
        "serial_settings": "8N1, no software or hardware flow control",
        "started_at_utc": started_at_utc,
        "status": status,
        "terminal": args.terminal,
        "transmitted_bytes": 0,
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
    write_metadata(metadata_path, document)
    print(
        f"CAPTURE_DONE bytes={byte_count} sha256={raw_hash} "
        f"raw={raw_path} metadata={metadata_path}",
        flush=True,
    )
    return 0 if status == "completed" else 130


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, serial.SerialException) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
