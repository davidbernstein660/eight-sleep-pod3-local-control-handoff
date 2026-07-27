#!/usr/bin/env python3
"""Unit and source-invariant tests for the fixed EXT_CSD reader."""

from __future__ import annotations

import ast
import importlib.util
import os
import stat
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "read_mmc_extcsd.py"
SPEC = importlib.util.spec_from_file_location("read_mmc_extcsd", SCRIPT_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"cannot import {SCRIPT_PATH}")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def sample_extcsd() -> bytes:
    data = bytearray(512)
    data[MODULE.EXT_CSD_REV] = 8
    data[MODULE.EXT_CSD_PARTITION_CONFIG] = 0x48
    data[MODULE.EXT_CSD_BOOT_CONFIG_PROT] = 0x01
    data[MODULE.EXT_CSD_BOOT_BUS_CONDITIONS] = 0x02
    data[MODULE.EXT_CSD_BOOT_SIZE_MULT] = 32
    data[MODULE.EXT_CSD_RPMB_SIZE_MULT] = 32
    data[MODULE.EXT_CSD_SEC_COUNT : MODULE.EXT_CSD_SEC_COUNT + 4] = (
        30_535_680
    ).to_bytes(4, "little")
    return bytes(data)


class AbiTests(unittest.TestCase):
    def test_source_parses_with_recovery_python_39_grammar(self) -> None:
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        ast.parse(
            source,
            filename=str(SCRIPT_PATH),
            feature_version=(3, 9),
        )

    def test_linux_uapi_layout_is_exact(self) -> None:
        MODULE.validate_abi()
        self.assertEqual(72, MODULE.ctypes.sizeof(MODULE.MmcIocCmd))
        self.assertEqual(64, MODULE.MmcIocCmd.data_ptr.offset)
        self.assertEqual(0xC048B300, MODULE.MMC_IOC_CMD)
        self.assertEqual(0xB5, MODULE.MMC_READ_FLAGS)

    def test_source_exposes_only_fixed_read_command(self) -> None:
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        self.assertIn("flags = os.O_RDONLY | os.O_CLOEXEC", source)
        self.assertIn("command.write_flag = 0", source)
        self.assertIn("command.opcode = MMC_SEND_EXT_CSD", source)
        self.assertIn("command.arg = 0", source)
        self.assertIn("command.blocks = 1", source)
        self.assertNotRegex(source, r"(?m)^\s*MMC_SWITCH\s*[:=]")
        self.assertNotIn("os.O_RDWR", source)
        self.assertNotIn("command.write_flag = 1", source)
        self.assertNotIn("os.chmod", source)


class DecodeTests(unittest.TestCase):
    def test_decodes_restore_fields(self) -> None:
        decoded = MODULE.decode_extcsd(sample_extcsd())
        self.assertEqual(8, decoded["ext_csd_revision"])
        self.assertEqual("5.1", decoded["emmc_spec_revision"])
        self.assertEqual("0x48", decoded["partition_config_hex"])
        self.assertEqual(1, decoded["boot_ack"])
        self.assertEqual(1, decoded["boot_partition_enable"])
        self.assertEqual("boot0", decoded["boot_partition_enable_name"])
        self.assertEqual(0, decoded["partition_access"])
        self.assertEqual("none", decoded["partition_access_name"])
        self.assertEqual(4_194_304, decoded["boot_partition_bytes"])
        self.assertEqual(4_194_304, decoded["rpmb_bytes"])
        self.assertEqual(30_535_680, decoded["sector_count"])
        self.assertEqual(15_634_268_160, decoded["user_area_bytes"])
        self.assertRegex(decoded["ext_csd_sha256"], r"^[0-9a-f]{64}$")

    def test_rejects_malformed_or_reserved_responses(self) -> None:
        invalid = [
            b"",
            bytes(511),
            bytes(512),
            bytes([0xFF]) * 512,
        ]
        for data in invalid:
            with self.subTest(length=len(data)):
                with self.assertRaises(ValueError):
                    MODULE.decode_extcsd(data)

        data = bytearray(sample_extcsd())
        data[MODULE.EXT_CSD_REV] = 4
        with self.assertRaisesRegex(ValueError, "revision"):
            MODULE.decode_extcsd(bytes(data))

        data = bytearray(sample_extcsd())
        data[MODULE.EXT_CSD_PARTITION_CONFIG] = 3 << 3
        with self.assertRaisesRegex(ValueError, "boot-enable"):
            MODULE.decode_extcsd(bytes(data))

        data = bytearray(sample_extcsd())
        data[MODULE.EXT_CSD_BOOT_SIZE_MULT] = 0
        with self.assertRaisesRegex(ValueError, "BOOT_SIZE_MULT"):
            MODULE.decode_extcsd(bytes(data))

        data = bytearray(sample_extcsd())
        data[MODULE.EXT_CSD_SEC_COUNT : MODULE.EXT_CSD_SEC_COUNT + 4] = (
            b"\x00\x00\x00\x00"
        )
        with self.assertRaisesRegex(ValueError, "SEC_COUNT"):
            MODULE.decode_extcsd(bytes(data))


class OutputTests(unittest.TestCase):
    def test_new_file_is_mode_0600_and_not_replaceable(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "ext_csd.bin"
            MODULE.write_new_file(output, sample_extcsd())
            self.assertEqual(sample_extcsd(), output.read_bytes())
            self.assertEqual(
                0o600,
                stat.S_IMODE(os.stat(output, follow_symlinks=False).st_mode),
            )
            with self.assertRaises(FileExistsError):
                MODULE.write_new_file(output, b"replacement")
            self.assertEqual(sample_extcsd(), output.read_bytes())


if __name__ == "__main__":
    unittest.main()
