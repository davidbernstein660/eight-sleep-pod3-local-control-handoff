#!/usr/bin/env python3
"""Host-only tests for separate fixed reset-hold and reset-release tools."""

import ctypes
import hashlib
import importlib.util
import inspect
import os
import pathlib
import unittest
from unittest import mock


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    path = REPO_ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load {}".format(relative))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HOLD = load(
    "pod3_reset_hold",
    "scripts/hold_pod3_frozen_reset_once.py",
)
RELEASE = load(
    "pod3_reset_release",
    "scripts/release_pod3_frozen_reset_once.py",
)
HOLD_CHECK = load(
    "pod3_reset_hold_check",
    "scripts/check_pod3_frozen_reset_hold.py",
)
RELEASE_CHECK = load(
    "pod3_reset_release_check",
    "scripts/check_pod3_frozen_reset_release.py",
)


class ResetControlTests(unittest.TestCase):
    def test_uapi_layout_and_fixed_payloads(self):
        for module in (HOLD, RELEASE):
            module._validate_uapi_layout()
            self.assertEqual(ctypes.sizeof(module.I2cMessage), 16)
            self.assertEqual(module.I2cMessage.buffer.offset, 8)
            self.assertEqual(ctypes.sizeof(module.I2cRdwrData), 16)
            self.assertEqual(module.I2cRdwrData.message_count.offset, 8)

        observed = []

        def fake_ioctl(_descriptor, request):
            self.assertEqual(request.message_count, 1)
            message = request.messages[0]
            self.assertEqual(message.addr, 0x20)
            self.assertEqual(message.flags, 0)
            self.assertEqual(message.length, 2)
            observed.append(ctypes.string_at(message.buffer, 2))
            return 1

        with mock.patch.object(HOLD, "_invoke_i2c_rdwr", side_effect=fake_ioctl):
            HOLD._write_fixed_output_port0_fc(123)
            HOLD._write_fixed_config_port0_fc(123)
        with mock.patch.object(
            RELEASE,
            "_invoke_i2c_rdwr",
            side_effect=fake_ioctl,
        ):
            RELEASE._write_fixed_config_port0_fd(123)
            RELEASE._write_fixed_output_port0_fd(123)
        self.assertEqual(
            observed,
            [b"\x02\xfc", b"\x06\xfc", b"\x06\xfd", b"\x02\xfd"],
        )

    def _run_control(self, module, reads):
        order = []
        device_stat = os.stat("/dev/null")
        output_name = (
            "_write_fixed_output_port0_fc"
            if module is HOLD
            else "_write_fixed_output_port0_fd"
        )
        config_name = (
            "_write_fixed_config_port0_fc"
            if module is HOLD
            else "_write_fixed_config_port0_fd"
        )
        output_token = "02fc" if module is HOLD else "02fd"
        config_token = "06fc" if module is HOLD else "06fd"
        entry = (
            module._hold_fixed_frozen_reset
            if module is HOLD
            else module._release_fixed_frozen_reset
        )
        with (
            mock.patch.object(
                module,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(module, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(module, "_require_no_kernel_binding"),
            mock.patch.object(module, "_require_exclusive_owner"),
            mock.patch.object(
                module,
                "_read_fixed_register_pair",
                side_effect=reads,
            ),
            mock.patch.object(
                module,
                output_name,
                side_effect=lambda _descriptor: order.append(output_token),
            ),
            mock.patch.object(
                module,
                config_name,
                side_effect=lambda _descriptor: order.append(config_token),
            ),
        ):
            result, metadata = entry()
        return result, metadata, order

    def test_hold_sequence_and_checker(self):
        reads = (
            b"\xfd\x7f",
            b"\xfd\x77",
            b"\xfc\x7f",
            b"\xfd\x77",
            b"\xfc\x7f",
            b"\xfc\x77",
        )
        result, metadata, order = self._run_control(HOLD, reads)
        self.assertEqual(order, ["02fc", "06fc"])
        self.assertEqual(
            result.raw,
            HOLD.EXPECTED_PRE_STATE
            + HOLD.EXPECTED_LATCH_STATE
            + HOLD.EXPECTED_FINAL_STATE,
        )
        metadata["R0_DEVICE"] = "/dev/i2c-1"
        metadata_bytes = "".join(
            "{}={}\n".format(key, metadata[key]) for key in sorted(metadata)
        ).encode("utf-8")
        accepted = HOLD_CHECK.check_result(result.raw, metadata_bytes)
        self.assertEqual(accepted["R0_RESET_HELD"], "yes")

    def test_release_sequence_and_checker(self):
        reads = (
            b"\xfc\x7f",
            b"\xfc\x77",
            b"\xfc\x7f",
            b"\xfd\x77",
            b"\xfd\x7f",
            b"\xfd\x77",
        )
        result, metadata, order = self._run_control(RELEASE, reads)
        self.assertEqual(order, ["06fd", "02fd"])
        self.assertEqual(
            result.raw,
            RELEASE.EXPECTED_PRE_STATE
            + RELEASE.EXPECTED_RELEASE_STATE
            + RELEASE.EXPECTED_FINAL_STATE,
        )
        metadata["R1_DEVICE"] = "/dev/i2c-1"
        metadata_bytes = "".join(
            "{}={}\n".format(key, metadata[key]) for key in sorted(metadata)
        ).encode("utf-8")
        accepted = RELEASE_CHECK.check_result(result.raw, metadata_bytes)
        self.assertEqual(accepted["R1_RESET_RELEASED"], "yes")

    def test_wrong_preimage_blocks_both_writes(self):
        device_stat = os.stat("/dev/null")
        for module, entry, error_class, output_name, config_name in (
            (
                HOLD,
                HOLD._hold_fixed_frozen_reset,
                HOLD.ResetHoldRunError,
                "_write_fixed_output_port0_fc",
                "_write_fixed_config_port0_fc",
            ),
            (
                RELEASE,
                RELEASE._release_fixed_frozen_reset,
                RELEASE.ResetReleaseRunError,
                "_write_fixed_output_port0_fd",
                "_write_fixed_config_port0_fd",
            ),
        ):
            with (
                mock.patch.object(
                    module,
                    "_validate_fixed_platform",
                    return_value=device_stat,
                ),
                mock.patch.object(module, "I2C_DEVICE", "/dev/null"),
                mock.patch.object(module, "_require_no_kernel_binding"),
                mock.patch.object(module, "_require_exclusive_owner"),
                mock.patch.object(
                    module,
                    "_read_fixed_register_pair",
                    side_effect=(b"\x00\x00", b"\x00\x00"),
                ),
                mock.patch.object(module, output_name) as output_mock,
                mock.patch.object(module, config_name) as config_mock,
            ):
                with self.assertRaisesRegex(
                    error_class,
                    "preimage state mismatch",
                ):
                    entry()
            output_mock.assert_not_called()
            config_mock.assert_not_called()

    def test_ambiguous_first_write_stops_without_retry_or_second_write(self):
        device_stat = os.stat("/dev/null")
        cases = (
            (
                HOLD,
                HOLD._hold_fixed_frozen_reset,
                HOLD.ResetHoldRunError,
                "_write_fixed_output_port0_fc",
                "_write_fixed_config_port0_fc",
                (b"\xfd\x7f", b"\xfd\x77"),
            ),
            (
                RELEASE,
                RELEASE._release_fixed_frozen_reset,
                RELEASE.ResetReleaseRunError,
                "_write_fixed_config_port0_fd",
                "_write_fixed_output_port0_fd",
                (b"\xfc\x7f", b"\xfc\x77"),
            ),
        )
        for module, entry, error_class, first_name, second_name, reads in cases:
            with (
                mock.patch.object(
                    module,
                    "_validate_fixed_platform",
                    return_value=device_stat,
                ),
                mock.patch.object(module, "I2C_DEVICE", "/dev/null"),
                mock.patch.object(module, "_require_no_kernel_binding"),
                mock.patch.object(module, "_require_exclusive_owner"),
                mock.patch.object(
                    module,
                    "_read_fixed_register_pair",
                    side_effect=reads,
                ),
                mock.patch.object(
                    module,
                    first_name,
                    side_effect=OSError("simulated ambiguous first write"),
                ) as first_mock,
                mock.patch.object(module, second_name) as second_mock,
            ):
                with self.assertRaises(error_class) as caught:
                    entry()
            first_mock.assert_called_once()
            second_mock.assert_not_called()
            self.assertEqual(caught.exception.writes_attempted, 1)
            self.assertEqual(caught.exception.writes_completed, 0)
            self.assertEqual(
                caught.exception.write_outcome,
                "last-fixed-data-write-outcome-unknown",
            )

    def test_intermediate_mismatch_blocks_second_write(self):
        device_stat = os.stat("/dev/null")
        cases = (
            (
                HOLD,
                HOLD._hold_fixed_frozen_reset,
                HOLD.ResetHoldRunError,
                "_write_fixed_output_port0_fc",
                "_write_fixed_config_port0_fc",
                (b"\xfd\x7f", b"\xfd\x77", b"\x00\x00", b"\xfd\x77"),
            ),
            (
                RELEASE,
                RELEASE._release_fixed_frozen_reset,
                RELEASE.ResetReleaseRunError,
                "_write_fixed_config_port0_fd",
                "_write_fixed_output_port0_fd",
                (b"\xfc\x7f", b"\xfc\x77", b"\x00\x00", b"\xfd\x77"),
            ),
        )
        for module, entry, error_class, first_name, second_name, reads in cases:
            with (
                mock.patch.object(
                    module,
                    "_validate_fixed_platform",
                    return_value=device_stat,
                ),
                mock.patch.object(module, "I2C_DEVICE", "/dev/null"),
                mock.patch.object(module, "_require_no_kernel_binding"),
                mock.patch.object(module, "_require_exclusive_owner"),
                mock.patch.object(
                    module,
                    "_read_fixed_register_pair",
                    side_effect=reads,
                ),
                mock.patch.object(module, first_name) as first_mock,
                mock.patch.object(module, second_name) as second_mock,
            ):
                with self.assertRaisesRegex(
                    error_class,
                    "state mismatch",
                ) as caught:
                    entry()
            first_mock.assert_called_once()
            second_mock.assert_not_called()
            self.assertEqual(caught.exception.writes_attempted, 1)
            self.assertEqual(caught.exception.writes_completed, 1)

    def test_sources_cannot_construct_port1_or_long_data_write(self):
        expectations = (
            (
                "scripts/hold_pod3_frozen_reset_once.py",
                ("(0x02, 0xFC)", "(0x06, 0xFC)"),
            ),
            (
                "scripts/release_pod3_frozen_reset_once.py",
                ("(0x02, 0xFD)", "(0x06, 0xFD)"),
            ),
        )
        for relative, literals in expectations:
            text = (REPO_ROOT / relative).read_text(encoding="utf-8")
            self.assertEqual(text.count("messages[0].length = 2"), 2)
            self.assertEqual(text.count("ctypes.c_uint8 * 2"), 2)
            for literal in literals:
                self.assertIn(literal, text)
            for forbidden in (
                "(0x03,",
                "(0x07,",
                "I2C_SLAVE",
                "I2C_SLAVE_FORCE",
                "argparse",
                "subprocess",
            ):
                self.assertNotIn(forbidden, text)

        for function in (
            HOLD._write_fixed_output_port0_fc,
            HOLD._write_fixed_config_port0_fc,
            RELEASE._write_fixed_config_port0_fd,
            RELEASE._write_fixed_output_port0_fd,
        ):
            self.assertEqual(
                tuple(inspect.signature(function).parameters),
                ("descriptor",),
            )


if __name__ == "__main__":
    unittest.main()
