#!/usr/bin/env python3
"""Read/validation-only gates for owner access to this Pod's Frozen UART.

This module opens nothing and transmits nothing. It provides exact platform,
service-mask, process-owner, termios, and received-frame validation shared by
purpose-built one-shot helpers. Actuating or diagnostic command literals do
not belong here.
"""

import copy
import fcntl
import glob
import hashlib
import json
import os
import stat
import sys
import termios
from typing import List, Sequence


FROZEN_DEVICE = "/dev/ttymxc2"
FROZEN_SYSFS_DEVICE = (
    "/sys/devices/platform/soc@0/soc@0:bus@30800000/30880000.serial"
)
FROZEN_DRIVER = "imx-uart"
FROZEN_MAJOR = 207
FROZEN_MINOR = 18
FROZEN_BAUD = termios.B38400
FROZEN_MACHINE_JSON = "/opt/eight/config/machine.json"
FROZEN_MACHINE_JSON_SHA256 = (
    "e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470"
)
EXPECTED_ROOT = "/dev/mmcblk2p1"
CAPYBARA_MASK = "/etc/systemd/system/capybara.service"
FRANK_MASK = "/etc/systemd/system/frank.service"
FORBIDDEN_HARDWARE_EXECUTABLES = (
    "Eight.Capybara",
    "frankenfirmware",
)
MAX_INITIAL_FRAGMENT_BYTES = 258


class FrozenUartGuardError(RuntimeError):
    """The exact read/validation-only Frozen UART boundary did not hold."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _read_text(path: str) -> str:
    return _read_bytes(path).decode("utf-8")


def _normalize_termios(value):
    if isinstance(value, bytes):
        return {"bytes_hex": value.hex()}
    if isinstance(value, (list, tuple)):
        return [_normalize_termios(item) for item in value]
    return value


def _termios_digest(attributes: Sequence) -> str:
    encoded = json.dumps(
        _normalize_termios(attributes),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return _sha256_bytes(encoded)


def _configured_uart_attributes(original: Sequence) -> List:
    configured = copy.deepcopy(list(original))
    configured[0] = 0
    configured[1] = 0
    configured[2] &= ~(
        termios.CSIZE
        | termios.PARENB
        | termios.PARODD
        | termios.CSTOPB
        | termios.HUPCL
        | getattr(termios, "CRTSCTS", 0)
    )
    configured[2] |= termios.CS8 | termios.CREAD | termios.CLOCAL
    configured[3] = 0
    configured[4] = FROZEN_BAUD
    configured[5] = FROZEN_BAUD
    configured[6][termios.VMIN] = 0
    configured[6][termios.VTIME] = 0
    return configured


def _validate_fixed_platform() -> os.stat_result:
    if os.geteuid() != 0:
        raise FrozenUartGuardError("live helper must run as root")
    if len(sys.argv) != 1:
        raise FrozenUartGuardError(
            "production helper accepts no arguments"
        )

    command_line = _read_text("/proc/cmdline").split()
    if "root={}".format(EXPECTED_ROOT) not in command_line:
        raise FrozenUartGuardError(
            "live root is not exact reviewed slot A"
        )

    for mask_path, unit_name in (
        (CAPYBARA_MASK, "capybara.service"),
        (FRANK_MASK, "frank.service"),
    ):
        if (
            not os.path.islink(mask_path)
            or os.readlink(mask_path) != "/dev/null"
        ):
            raise FrozenUartGuardError(
                "{} is not exactly masked".format(unit_name)
            )

    machine_data = _read_bytes(FROZEN_MACHINE_JSON)
    if _sha256_bytes(machine_data) != FROZEN_MACHINE_JSON_SHA256:
        raise FrozenUartGuardError("slot-A machine.json hash mismatch")
    try:
        machine = json.loads(machine_data.decode("utf-8"))
        frozen_port = machine["A00"]["frozenPort"]
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise FrozenUartGuardError(
            "machine.json Frozen mapping is unreadable"
        ) from exc
    if frozen_port != FROZEN_DEVICE:
        raise FrozenUartGuardError("machine.json Frozen port mismatch")

    device_lstat = os.lstat(FROZEN_DEVICE)
    if not stat.S_ISCHR(device_lstat.st_mode):
        raise FrozenUartGuardError(
            "Frozen path is not a direct character device"
        )
    if stat.S_ISLNK(device_lstat.st_mode):
        raise FrozenUartGuardError("Frozen path must not be a symlink")
    if (
        os.major(device_lstat.st_rdev) != FROZEN_MAJOR
        or os.minor(device_lstat.st_rdev) != FROZEN_MINOR
    ):
        raise FrozenUartGuardError(
            "Frozen character-device identity mismatch"
        )

    sysfs_device = os.path.realpath("/sys/class/tty/ttymxc2/device")
    if sysfs_device != FROZEN_SYSFS_DEVICE:
        raise FrozenUartGuardError("Frozen sysfs device mismatch")
    driver = os.path.basename(
        os.path.realpath("/sys/class/tty/ttymxc2/device/driver")
    )
    if driver != FROZEN_DRIVER:
        raise FrozenUartGuardError("Frozen UART driver mismatch")
    return device_lstat


def _matching_descriptors(
    process_dir: str,
    target_rdev: int,
    excluded_descriptors: Sequence[int] = (),
) -> List[int]:
    excluded = set(excluded_descriptors)
    matches = []
    for descriptor_path in glob.glob(
        os.path.join(process_dir, "fd", "*")
    ):
        try:
            descriptor = int(os.path.basename(descriptor_path))
        except ValueError:
            continue
        if descriptor in excluded:
            continue
        try:
            descriptor_stat = os.stat(descriptor_path)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if (
            stat.S_ISCHR(descriptor_stat.st_mode)
            and descriptor_stat.st_rdev == target_rdev
        ):
            matches.append(descriptor)
    return sorted(matches)


def _find_other_owners(target_rdev: int, excluded_pid: int) -> List[int]:
    owners = set()
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            pid = int(os.path.basename(process_dir))
        except ValueError:
            continue
        if pid == excluded_pid:
            continue
        if _matching_descriptors(process_dir, target_rdev):
            owners.add(pid)
    return sorted(owners)


def _require_vendor_hardware_processes_absent() -> None:
    matches = []
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            executable = os.path.basename(
                os.path.realpath(os.path.join(process_dir, "exe"))
            )
        except (FileNotFoundError, PermissionError):
            continue
        if executable in FORBIDDEN_HARDWARE_EXECUTABLES:
            matches.append(process_dir)
    if matches:
        raise FrozenUartGuardError(
            "a forbidden vendor hardware process is running "
            "(count={})".format(len(matches))
        )


def _require_exclusive_owner(
    target_rdev: int,
    allowed_self_descriptors: Sequence[int] = (),
) -> None:
    _require_vendor_hardware_processes_absent()
    unexpected_self = _matching_descriptors(
        "/proc/self",
        target_rdev,
        excluded_descriptors=allowed_self_descriptors,
    )
    if unexpected_self:
        raise FrozenUartGuardError(
            "current process has an unexpected Frozen UART descriptor "
            "(count={})".format(len(unexpected_self))
        )
    owners = _find_other_owners(target_rdev, os.getpid())
    if owners:
        raise FrozenUartGuardError(
            "Frozen UART is owned by another process "
            "(count={})".format(len(owners))
        )


def _crc_ccitt_1d0f(payload: bytes) -> int:
    crc = 0x1D0F
    for value in payload:
        crc ^= value << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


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
    if observed_crc != _crc_ccitt_1d0f(payload):
        return None
    return payload, end
