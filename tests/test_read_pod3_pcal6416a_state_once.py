#!/usr/bin/env python3
"""Host-only structural and mocked-I2C tests for the C-0 helpers."""

import ctypes
import hashlib
import importlib.util
import os
import pathlib
import subprocess
import sys
import unittest
from unittest import mock


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "scripts" / "read_pod3_pcal6416a_state_once.py"
CHECKER_SOURCE = (
    REPO_ROOT / "scripts" / "check_pod3_pcal6416a_state_read.py"
)


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load {}".format(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


MODULE = _load("pod3_c0_state_read", SOURCE)
CHECKER = _load("pod3_c0_state_checker", CHECKER_SOURCE)


class FixedStateReadTests(unittest.TestCase):
    def test_source_has_only_the_fixed_pointer_write_capability(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("argparse", text)
        self.assertNotIn("subprocess", text)
        self.assertNotIn("os.write(", text)
        self.assertNotIn("I2C_SLAVE", text)
        self.assertNotIn("I2C_SMBUS", text)
        self.assertNotIn("smbus", text.lower())
        self.assertNotIn("InputPort", text)
        self.assertNotIn("OUTPUT_PAIR_REGISTER +", text)
        self.assertEqual(text.count("_LIBC.ioctl("), 1)
        self.assertIn('I2C_DEVICE = "/dev/i2c-1"', text)
        self.assertIn("I2C_ADDRESS = 0x20", text)
        self.assertIn("OUTPUT_PAIR_REGISTER = 0x02", text)
        self.assertIn("CONFIG_PAIR_REGISTER = 0x06", text)
        self.assertIn("OPEN_FLAGS = os.O_RDONLY", text)
        self.assertIn("len(sys.argv) != 1", text)

    def test_production_cli_rejects_every_argument_before_platform_checks(self):
        completed = subprocess.run(
            [sys.executable, str(SOURCE), "--unexpected"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(completed.returncode, 64)
        self.assertEqual(completed.stdout, b"")
        self.assertEqual(
            completed.stderr,
            (
                b"C0_STATUS=failed\n"
                b"C0_ERROR=production helper accepts no arguments\n"
            ),
        )

    def test_uapi_layout_matches_reviewed_arm64_shape(self):
        MODULE._validate_uapi_layout()
        self.assertEqual(ctypes.sizeof(MODULE.I2cMessage), 16)
        self.assertEqual(MODULE.I2cMessage.buffer.offset, 8)
        self.assertEqual(ctypes.sizeof(MODULE.I2cRdwrData), 16)
        self.assertEqual(MODULE.I2cRdwrData.message_count.offset, 8)

    def test_each_transaction_is_one_selector_then_two_byte_read(self):
        observed = []
        payloads = {
            MODULE.OUTPUT_PAIR_REGISTER: b"\xfc\x3f",
            MODULE.CONFIG_PAIR_REGISTER: b"\xfd\x31",
        }

        def fake_ioctl(descriptor, request):
            self.assertEqual(descriptor, 123)
            self.assertEqual(request.message_count, 2)
            messages = request.messages
            self.assertEqual(messages[0].addr, 0x20)
            self.assertEqual(messages[0].flags, 0)
            self.assertEqual(messages[0].length, 1)
            self.assertEqual(messages[1].addr, 0x20)
            self.assertEqual(messages[1].flags, MODULE.I2C_M_RD)
            self.assertEqual(messages[1].length, 2)
            selector = ctypes.string_at(messages[0].buffer, 1)[0]
            observed.append(selector)
            ctypes.memmove(messages[1].buffer, payloads[selector], 2)
            return 2

        with mock.patch.object(
            MODULE,
            "_invoke_i2c_rdwr",
            side_effect=fake_ioctl,
        ):
            output = MODULE._read_fixed_register_pair(
                123,
                MODULE.OUTPUT_PAIR_REGISTER,
            )
            config = MODULE._read_fixed_register_pair(
                123,
                MODULE.CONFIG_PAIR_REGISTER,
            )

        self.assertEqual(output, b"\xfc\x3f")
        self.assertEqual(config, b"\xfd\x31")
        self.assertEqual(observed, [0x02, 0x06])

    def test_unreviewed_selector_is_rejected_before_ioctl(self):
        with mock.patch.object(MODULE, "_invoke_i2c_rdwr") as ioctl_mock:
            with self.assertRaisesRegex(
                MODULE.StateReadError,
                "unreviewed register selector",
            ):
                MODULE._read_fixed_register_pair(123, 0x00)
        ioctl_mock.assert_not_called()

    def test_incomplete_ioctl_result_fails_without_retry(self):
        with mock.patch.object(
            MODULE,
            "_invoke_i2c_rdwr",
            return_value=1,
        ) as ioctl_mock:
            with self.assertRaisesRegex(
                MODULE.StateReadError,
                "incomplete message count",
            ):
                MODULE._read_fixed_register_pair(
                    123,
                    MODULE.OUTPUT_PAIR_REGISTER,
                )
        ioctl_mock.assert_called_once()

    def test_outer_path_opens_reads_closes_then_returns_four_bytes(self):
        device_stat = os.stat("/dev/null")

        def fake_pair(_descriptor, selector):
            if selector == MODULE.OUTPUT_PAIR_REGISTER:
                return b"\xfc\x3f"
            if selector == MODULE.CONFIG_PAIR_REGISTER:
                return b"\xfd\x31"
            raise AssertionError("unexpected selector")

        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=fake_pair,
            ),
        ):
            result, metadata = MODULE._read_fixed_state()

        self.assertEqual(result.raw, b"\xfc\x3f\xfd\x31")
        self.assertEqual(result.completed_transactions, 2)
        self.assertEqual(result.owner_checks, 5)
        self.assertEqual(metadata["C0_STATUS"], "success")
        self.assertEqual(metadata["C0_ATTEMPTED_TRANSACTIONS"], "2")
        self.assertEqual(metadata["C0_REGISTER_DATA_WRITE_BYTES"], "0")
        self.assertEqual(metadata["C0_INPUT_REGISTERS_READ"], "no")
        self.assertEqual(metadata["C0_READ_BYTES"], "4")
        self.assertEqual(
            metadata["C0_RAW_SHA256"],
            hashlib.sha256(result.raw).hexdigest(),
        )

    def test_close_failure_prevents_result_release(self):
        device_stat = os.stat("/dev/null")
        real_close = os.close

        def close_then_fail(descriptor):
            real_close(descriptor)
            raise OSError("simulated close status failure")

        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=(b"\xff\xff", b"\xff\xff"),
            ),
            mock.patch.object(MODULE.os, "close", side_effect=close_then_fail),
        ):
            with self.assertRaisesRegex(
                MODULE.StateReadRunError,
                "descriptor close also failed|descriptor close failed",
            ):
                MODULE._read_fixed_state()


class StateReadCheckerTests(unittest.TestCase):
    @staticmethod
    def _metadata(raw: bytes) -> bytes:
        values = dict(CHECKER.REQUIRED_FIXED_METADATA)
        values.update(
            {
                "C0_OWNER_CHECKS": "5",
                "C0_RAW_SHA256": hashlib.sha256(raw).hexdigest(),
                "C0_OUTPUT_PAIR_SHA256": hashlib.sha256(raw[:2]).hexdigest(),
                "C0_CONFIG_PAIR_SHA256": hashlib.sha256(raw[2:]).hexdigest(),
            }
        )
        return (
            "\n".join(
                "{}={}".format(key, values[key])
                for key in sorted(values)
            )
            + "\n"
        ).encode("utf-8")

    def test_checker_accepts_and_decodes_vendor_state(self):
        raw = b"\xfc\x3f\xfd\x31"
        result = CHECKER.check_result(raw, self._metadata(raw))
        self.assertEqual(result["C0_ACCEPTANCE"], "pass")
        self.assertEqual(result["C0_OUTPUT_PORT_0"], "0xfc")
        self.assertEqual(result["C0_CONFIG_PORT_1"], "0x31")
        self.assertEqual(
            result["C0_FROZEN_RESET_PIN"],
            "input-high-impedance",
        )
        self.assertEqual(result["C0_FROZEN_COMM_PIN"], "output-low")
        self.assertEqual(result["C0_MATCHES_VENDOR_CONFIG_HARDWARE"], "yes")
        self.assertEqual(result["C0_MATCHES_PCAL_POWER_ON_DEFAULTS"], "no")

    def test_checker_accepts_and_decodes_power_on_defaults(self):
        raw = b"\xff\xff\xff\xff"
        result = CHECKER.check_result(raw, self._metadata(raw))
        self.assertEqual(result["C0_FROZEN_RESET_PIN"], "input-high-impedance")
        self.assertEqual(result["C0_FROZEN_COMM_PIN"], "input-high-impedance")
        self.assertEqual(result["C0_MATCHES_PCAL_POWER_ON_DEFAULTS"], "yes")
        self.assertEqual(result["C0_MATCHES_VENDOR_CONFIG_HARDWARE"], "no")

    def test_checker_rejects_hash_mismatch(self):
        raw = b"\xff\xff\xff\xff"
        metadata = self._metadata(raw).replace(
            hashlib.sha256(raw).hexdigest().encode("ascii"),
            b"0" * 64,
            1,
        )
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "C0_RAW_SHA256 mismatch",
        ):
            CHECKER.check_result(raw, metadata)

    def test_checker_rejects_extra_metadata(self):
        raw = b"\xff\xff\xff\xff"
        metadata = self._metadata(raw) + b"C0_UNREVIEWED=1\n"
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "metadata key set mismatch",
        ):
            CHECKER.check_result(raw, metadata)


if __name__ == "__main__":
    unittest.main()
