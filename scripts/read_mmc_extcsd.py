#!/usr/bin/env python3
"""Read one eMMC EXT_CSD register through a fixed, read-only MMC ioctl.

This helper intentionally exposes no generic MMC command interface.  It opens
one whole /dev/mmcblkN device read-only, submits MMC_SEND_EXT_CSD (CMD8) with
write_flag=0, validates the 512-byte response, and writes that response to a
new file.  It cannot issue MMC_SWITCH or clear a boot partition's force_ro
flag.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import os
import re
import stat
import sys
from pathlib import Path
from typing import Final


MMC_BLOCK_MAJOR: Final = 179
MMC_SEND_EXT_CSD: Final = 8
MMC_RSP_SPI_R1: Final = 1 << 7
MMC_RSP_R1: Final = (1 << 0) | (1 << 2) | (1 << 4)
MMC_CMD_ADTC: Final = 1 << 5
MMC_READ_FLAGS: Final = MMC_RSP_SPI_R1 | MMC_RSP_R1 | MMC_CMD_ADTC
EXT_CSD_BYTES: Final = 512

EXT_CSD_RPMB_SIZE_MULT: Final = 168
EXT_CSD_BOOT_BUS_CONDITIONS: Final = 177
EXT_CSD_BOOT_CONFIG_PROT: Final = 178
EXT_CSD_PARTITION_CONFIG: Final = 179
EXT_CSD_REV: Final = 192
EXT_CSD_SEC_COUNT: Final = 212
EXT_CSD_BOOT_SIZE_MULT: Final = 226

KNOWN_EXT_CSD_REVISIONS: Final = {
    0: "4.0",
    1: "4.1",
    2: "4.2",
    3: "4.3",
    5: "4.41",
    6: "4.5",
    7: "5.0",
    8: "5.1",
    9: "5.1",
}

BOOT_ENABLE_NAMES: Final = {
    0: "none",
    1: "boot0",
    2: "boot1",
    7: "user",
}

PARTITION_ACCESS_NAMES: Final = {
    0: "none",
    1: "boot0",
    2: "boot1",
    3: "rpmb",
    4: "gp1",
    5: "gp2",
    6: "gp3",
    7: "gp4",
}

WHOLE_MMC_DEVICE = re.compile(r"^/dev/mmcblk[0-9]+$")


class MmcIocCmd(ctypes.Structure):
    """Linux UAPI struct mmc_ioc_cmd."""

    _fields_ = [
        ("write_flag", ctypes.c_int),
        ("is_acmd", ctypes.c_int),
        ("opcode", ctypes.c_uint32),
        ("arg", ctypes.c_uint32),
        ("response", ctypes.c_uint32 * 4),
        ("flags", ctypes.c_uint32),
        ("blksz", ctypes.c_uint32),
        ("blocks", ctypes.c_uint32),
        ("postsleep_min_us", ctypes.c_uint32),
        ("postsleep_max_us", ctypes.c_uint32),
        ("data_timeout_ns", ctypes.c_uint32),
        ("cmd_timeout_ms", ctypes.c_uint32),
        ("__pad", ctypes.c_uint32),
        ("data_ptr", ctypes.c_uint64),
    ]


def _ioc(direction: int, type_: int, number: int, size: int) -> int:
    """Return a Linux generic ioctl request number."""

    return (
        (direction << 30)
        | (size << 16)
        | (type_ << 8)
        | number
    )


MMC_IOC_CMD: Final = _ioc(
    3, MMC_BLOCK_MAJOR, 0, ctypes.sizeof(MmcIocCmd)
)


def validate_abi() -> None:
    """Fail if Python's structure layout does not match the Linux UAPI ABI."""

    if ctypes.sizeof(MmcIocCmd) != 72:
        raise RuntimeError(
            f"unexpected mmc_ioc_cmd size: {ctypes.sizeof(MmcIocCmd)}"
        )
    if MmcIocCmd.data_ptr.offset != 64:
        raise RuntimeError(
            f"unexpected mmc_ioc_cmd data_ptr offset: "
            f"{MmcIocCmd.data_ptr.offset}"
        )
    if MMC_IOC_CMD != 0xC048B300:
        raise RuntimeError(f"unexpected MMC_IOC_CMD value: 0x{MMC_IOC_CMD:x}")


def decode_extcsd(data: bytes) -> dict[str, int | str]:
    """Validate and decode only the fields needed for restore evidence."""

    if len(data) != EXT_CSD_BYTES:
        raise ValueError(
            f"EXT_CSD must be exactly {EXT_CSD_BYTES} bytes, got {len(data)}"
        )
    if data == bytes(EXT_CSD_BYTES):
        raise ValueError("EXT_CSD response is all zero")
    if data == bytes([0xFF]) * EXT_CSD_BYTES:
        raise ValueError("EXT_CSD response is all 0xff")

    revision = data[EXT_CSD_REV]
    if revision not in KNOWN_EXT_CSD_REVISIONS:
        raise ValueError(f"unknown/reserved EXT_CSD revision: {revision}")

    partition_config = data[EXT_CSD_PARTITION_CONFIG]
    boot_enable = (partition_config >> 3) & 0x7
    partition_access = partition_config & 0x7
    boot_size_mult = data[EXT_CSD_BOOT_SIZE_MULT]
    rpmb_size_mult = data[EXT_CSD_RPMB_SIZE_MULT]
    sector_count = int.from_bytes(
        data[EXT_CSD_SEC_COUNT : EXT_CSD_SEC_COUNT + 4],
        byteorder="little",
    )

    if boot_enable not in BOOT_ENABLE_NAMES:
        raise ValueError(
            f"reserved PARTITION_CONFIG boot-enable value: {boot_enable}"
        )
    if boot_size_mult == 0:
        raise ValueError("BOOT_SIZE_MULT is zero")
    if sector_count == 0:
        raise ValueError("SEC_COUNT is zero")

    return {
        "ext_csd_sha256": hashlib.sha256(data).hexdigest(),
        "ext_csd_revision": revision,
        "emmc_spec_revision": KNOWN_EXT_CSD_REVISIONS[revision],
        "partition_config_hex": f"0x{partition_config:02x}",
        "boot_ack": 1 if partition_config & 0x40 else 0,
        "boot_partition_enable": boot_enable,
        "boot_partition_enable_name": BOOT_ENABLE_NAMES[boot_enable],
        "partition_access": partition_access,
        "partition_access_name": PARTITION_ACCESS_NAMES[partition_access],
        "boot_config_prot_hex": (
            f"0x{data[EXT_CSD_BOOT_CONFIG_PROT]:02x}"
        ),
        "boot_bus_conditions_hex": (
            f"0x{data[EXT_CSD_BOOT_BUS_CONDITIONS]:02x}"
        ),
        "boot_size_mult": boot_size_mult,
        "boot_partition_bytes": boot_size_mult * 128 * 1024,
        "rpmb_size_mult": rpmb_size_mult,
        "rpmb_bytes": rpmb_size_mult * 128 * 1024,
        "sector_count": sector_count,
        "user_area_bytes": sector_count * 512,
    }


def read_extcsd(device: str) -> bytes:
    """Read EXT_CSD from one whole eMMC block device."""

    validate_abi()
    resolved = os.path.realpath(device)
    if not WHOLE_MMC_DEVICE.fullmatch(resolved):
        raise ValueError(
            "input must resolve to a whole /dev/mmcblkN device, "
            f"not a partition or other path: {resolved}"
        )

    device_stat = os.stat(resolved, follow_symlinks=False)
    if not stat.S_ISBLK(device_stat.st_mode):
        raise ValueError(f"input is not a block device: {resolved}")

    flags = os.O_RDONLY | os.O_CLOEXEC
    fd = os.open(resolved, flags)
    try:
        opened_stat = os.fstat(fd)
        if not stat.S_ISBLK(opened_stat.st_mode):
            raise RuntimeError("opened input changed type")
        if opened_stat.st_rdev != device_stat.st_rdev:
            raise RuntimeError("opened input changed device identity")

        buffer = (ctypes.c_ubyte * EXT_CSD_BYTES)()
        command = MmcIocCmd()
        command.write_flag = 0
        command.is_acmd = 0
        command.opcode = MMC_SEND_EXT_CSD
        command.arg = 0
        command.flags = MMC_READ_FLAGS
        command.blksz = EXT_CSD_BYTES
        command.blocks = 1
        command.data_ptr = ctypes.addressof(buffer)

        libc = ctypes.CDLL(None, use_errno=True)
        libc.ioctl.argtypes = [
            ctypes.c_int,
            ctypes.c_ulong,
            ctypes.c_void_p,
        ]
        libc.ioctl.restype = ctypes.c_int
        result = libc.ioctl(fd, MMC_IOC_CMD, ctypes.byref(command))
        if result != 0:
            error_number = ctypes.get_errno()
            raise OSError(
                error_number,
                os.strerror(error_number),
                resolved,
            )
        return bytes(buffer)
    finally:
        os.close(fd)


def write_new_file(path: Path, data: bytes) -> None:
    """Write one new evidence file without replacing an existing path."""

    parent = path.parent.resolve(strict=True)
    output = parent / path.name
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    fd = os.open(output, flags, 0o600)
    try:
        view = memoryview(data)
        written = 0
        while written < len(view):
            count = os.write(fd, view[written:])
            if count <= 0:
                raise OSError("short write while saving EXT_CSD evidence")
            written += count
        os.fsync(fd)
    except BaseException:
        os.close(fd)
        fd = -1
        try:
            os.unlink(output)
        except FileNotFoundError:
            pass
        raise
    finally:
        if fd >= 0:
            os.close(fd)


def emit_summary(decoded: dict[str, int | str]) -> None:
    """Print a stable key=value summary for the recovery payload."""

    for key, value in decoded.items():
        print(f"{key}={value}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "read one eMMC EXT_CSD register with a fixed read-only ioctl"
        )
    )
    parser.add_argument(
        "--device",
        required=True,
        help="whole eMMC block device; must resolve to /dev/mmcblkN",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="new 512-byte output file; an existing path is never replaced",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if os.geteuid() != 0:
        raise PermissionError("MMC_IOC_CMD requires root/CAP_SYS_RAWIO")

    data = read_extcsd(args.device)
    decoded = decode_extcsd(data)
    write_new_file(args.output, data)
    emit_summary(decoded)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"read_mmc_extcsd.py: ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
