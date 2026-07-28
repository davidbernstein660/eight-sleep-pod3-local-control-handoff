#!/usr/bin/env python3
"""Host-only structural and mocked-I2C tests for the C-1 helpers."""

import ctypes
import hashlib
import importlib.util
import inspect
import os
import pathlib
import subprocess
import sys
import unittest
from unittest import mock


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "scripts" / "enable_pod3_frozen_comm_once.py"
CHECKER_SOURCE = (
    REPO_ROOT / "scripts" / "check_pod3_frozen_comm_enable.py"
)


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load {}".format(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


MODULE = _load("pod3_c1_comm_enable", SOURCE)
CHECKER = _load("pod3_c1_comm_checker", CHECKER_SOURCE)


class FixedCommEnableTests(unittest.TestCase):
    def test_source_has_only_two_literal_data_write_payloads(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("argparse", text)
        self.assertNotIn("subprocess", text)
        self.assertNotIn("os.write(", text)
        self.assertNotIn("I2C_SLAVE", text)
        self.assertNotIn("I2C_SMBUS", text)
        self.assertNotIn("smbus", text.lower())
        self.assertNotIn("i2cset", text)
        self.assertNotIn("fromhex", text)
        self.assertNotIn("bytearray", text)
        self.assertEqual(text.count("_LIBC.ioctl("), 1)
        self.assertEqual(text.count("(ctypes.c_uint8 * 2)"), 2)
        self.assertEqual(text.count("messages[0].length = 2"), 2)
        self.assertIn(
            "payload = (ctypes.c_uint8 * 2)(0x02, 0xFD)",
            text,
        )
        self.assertIn(
            "payload = (ctypes.c_uint8 * 2)(0x06, 0xFD)",
            text,
        )
        self.assertNotIn("(0x02, 0xFD,", text)
        self.assertNotIn("(0x06, 0xFD,", text)
        self.assertIn('I2C_DEVICE = "/dev/i2c-1"', text)
        self.assertIn("I2C_ADDRESS = 0x20", text)
        self.assertIn("OPEN_FLAGS = os.O_RDWR", text)
        self.assertIn("len(sys.argv) != 1", text)

    def test_write_functions_accept_only_descriptor(self):
        output_parameters = inspect.signature(
            MODULE._write_fixed_output_port0_fd
        ).parameters
        config_parameters = inspect.signature(
            MODULE._write_fixed_config_port0_fd
        ).parameters
        self.assertEqual(list(output_parameters), ["descriptor"])
        self.assertEqual(list(config_parameters), ["descriptor"])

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
                b"C1_STATUS=failed\n"
                b"C1_ERROR=production helper accepts no arguments\n"
            ),
        )

    def test_uapi_layout_matches_reviewed_arm64_shape(self):
        MODULE._validate_uapi_layout()
        self.assertEqual(ctypes.sizeof(MODULE.I2cMessage), 16)
        self.assertEqual(MODULE.I2cMessage.buffer.offset, 8)
        self.assertEqual(ctypes.sizeof(MODULE.I2cRdwrData), 16)
        self.assertEqual(MODULE.I2cRdwrData.message_count.offset, 8)

    def test_each_read_is_one_selector_then_two_bytes(self):
        observed = []
        payloads = {
            MODULE.OUTPUT_PAIR_REGISTER: b"\xff\x7f",
            MODULE.CONFIG_PAIR_REGISTER: b"\xff\x77",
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

        self.assertEqual(output, b"\xff\x7f")
        self.assertEqual(config, b"\xff\x77")
        self.assertEqual(observed, [0x02, 0x06])

    def test_unreviewed_read_selector_is_rejected_before_ioctl(self):
        with mock.patch.object(MODULE, "_invoke_i2c_rdwr") as ioctl_mock:
            with self.assertRaisesRegex(
                MODULE.CommEnableError,
                "unreviewed read selector",
            ):
                MODULE._read_fixed_register_pair(123, 0x00)
        ioctl_mock.assert_not_called()

    def test_write_transactions_are_exactly_02fd_then_06fd(self):
        observed = []

        def fake_ioctl(descriptor, request):
            self.assertEqual(descriptor, 123)
            self.assertEqual(request.message_count, 1)
            message = request.messages[0]
            self.assertEqual(message.addr, 0x20)
            self.assertEqual(message.flags, 0)
            self.assertEqual(message.length, 2)
            observed.append(ctypes.string_at(message.buffer, message.length))
            return 1

        with mock.patch.object(
            MODULE,
            "_invoke_i2c_rdwr",
            side_effect=fake_ioctl,
        ):
            MODULE._write_fixed_output_port0_fd(123)
            MODULE._write_fixed_config_port0_fd(123)

        self.assertEqual(observed, [b"\x02\xfd", b"\x06\xfd"])

    def test_incomplete_write_fails_without_retry(self):
        with mock.patch.object(
            MODULE,
            "_invoke_i2c_rdwr",
            return_value=0,
        ) as ioctl_mock:
            with self.assertRaisesRegex(
                MODULE.CommEnableError,
                "incomplete message count",
            ):
                MODULE._write_fixed_output_port0_fd(123)
        ioctl_mock.assert_called_once()

    def test_kernel_instantiated_device_fails_closed(self):
        with mock.patch.object(MODULE.os.path, "lexists", return_value=True):
            with self.assertRaisesRegex(
                MODULE.CommEnableError,
                "instantiated in the kernel",
            ):
                MODULE._require_no_kernel_binding()

    SUCCESSFUL_READ_SEQUENCE = (
        (MODULE.OUTPUT_PAIR_REGISTER, b"\xff\x7f"),
        (MODULE.CONFIG_PAIR_REGISTER, b"\xff\x77"),
        (MODULE.OUTPUT_PAIR_REGISTER, b"\xfd\x7f"),
        (MODULE.CONFIG_PAIR_REGISTER, b"\xff\x77"),
        (MODULE.OUTPUT_PAIR_REGISTER, b"\xfd\x7f"),
        (MODULE.CONFIG_PAIR_REGISTER, b"\xfd\x77"),
    )

    def _successful_reads(self, _descriptor, selector):
        index = self.successful_read_index
        expected_selector, result = self.SUCCESSFUL_READ_SEQUENCE[index]
        if selector != expected_selector:
            raise AssertionError("unexpected selector at index {}".format(index))
        self.successful_read_index += 1
        return result

    def _run_outer_with_reads(self, reads, output_write=None, config_write=None):
        device_stat = os.stat("/dev/null")
        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_no_kernel_binding"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=reads,
            ),
            mock.patch.object(
                MODULE,
                "_write_fixed_output_port0_fd",
                side_effect=output_write,
            ) as output_mock,
            mock.patch.object(
                MODULE,
                "_write_fixed_config_port0_fd",
                side_effect=config_write,
            ) as config_mock,
        ):
            result = MODULE._enable_fixed_frozen_comm()
        return result, output_mock, config_mock

    def test_outer_path_enforces_pre_latch_final_sequence(self):
        self.successful_read_index = 0
        (result, metadata), output_mock, config_mock = (
            self._run_outer_with_reads(self._successful_reads)
        )
        expected_raw = (
            MODULE.EXPECTED_PRE_STATE
            + MODULE.EXPECTED_LATCH_STATE
            + MODULE.EXPECTED_FINAL_STATE
        )
        self.assertEqual(result.raw, expected_raw)
        self.assertEqual(result.reads_completed, 6)
        self.assertEqual(result.writes_completed, 2)
        self.assertEqual(result.owner_checks, 11)
        self.assertEqual(result.binding_checks, 11)
        output_mock.assert_called_once()
        config_mock.assert_called_once()
        self.assertEqual(metadata["C1_STATUS"], "success")
        self.assertEqual(metadata["C1_FIXED_WRITE_PAYLOADS"], "02fd,06fd")
        self.assertEqual(metadata["C1_PORT1_REGISTER_DATA_WRITE_BYTES"], "0")
        self.assertEqual(metadata["C1_RESET_LATCH_FINAL"], "high")
        self.assertEqual(metadata["C1_FINAL_STATE"], "fd7ffd77")
        self.assertEqual(
            metadata["C1_RAW_SHA256"],
            hashlib.sha256(expected_raw).hexdigest(),
        )

    def test_wrong_preimage_prevents_both_data_writes(self):
        reads = (
            b"\xfe\x7f",
            b"\xff\x77",
        )
        device_stat = os.stat("/dev/null")
        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_no_kernel_binding"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=reads,
            ),
            mock.patch.object(
                MODULE,
                "_write_fixed_output_port0_fd",
            ) as output_mock,
            mock.patch.object(
                MODULE,
                "_write_fixed_config_port0_fd",
            ) as config_mock,
        ):
            with self.assertRaisesRegex(
                MODULE.CommEnableRunError,
                "preimage state mismatch",
            ) as raised:
                MODULE._enable_fixed_frozen_comm()
        output_mock.assert_not_called()
        config_mock.assert_not_called()
        self.assertEqual(
            raised.exception.write_outcome,
            "no-register-data-write-attempted",
        )

    def test_ambiguous_first_write_stops_without_retry_or_config_write(self):
        device_stat = os.stat("/dev/null")
        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_no_kernel_binding"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=(b"\xff\x7f", b"\xff\x77"),
            ),
            mock.patch.object(
                MODULE,
                "_write_fixed_output_port0_fd",
                side_effect=OSError("simulated ambiguous write"),
            ) as output_mock,
            mock.patch.object(
                MODULE,
                "_write_fixed_config_port0_fd",
            ) as config_mock,
        ):
            with self.assertRaises(MODULE.CommEnableRunError) as raised:
                MODULE._enable_fixed_frozen_comm()
        output_mock.assert_called_once()
        config_mock.assert_not_called()
        self.assertEqual(raised.exception.writes_attempted, 1)
        self.assertEqual(raised.exception.writes_completed, 0)
        self.assertEqual(
            raised.exception.write_outcome,
            "last-fixed-data-write-outcome-unknown",
        )

    def test_intermediate_mismatch_blocks_config_write(self):
        device_stat = os.stat("/dev/null")
        reads = (
            b"\xff\x7f",
            b"\xff\x77",
            b"\xfd\x7e",
            b"\xff\x77",
        )
        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_no_kernel_binding"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=reads,
            ),
            mock.patch.object(
                MODULE,
                "_write_fixed_output_port0_fd",
            ) as output_mock,
            mock.patch.object(
                MODULE,
                "_write_fixed_config_port0_fd",
            ) as config_mock,
        ):
            with self.assertRaisesRegex(
                MODULE.CommEnableRunError,
                "latch-only intermediate state mismatch",
            ) as raised:
                MODULE._enable_fixed_frozen_comm()
        output_mock.assert_called_once()
        config_mock.assert_not_called()
        self.assertEqual(raised.exception.writes_attempted, 1)
        self.assertEqual(raised.exception.writes_completed, 1)
        self.assertEqual(
            raised.exception.write_outcome,
            "1-complete-fixed-data-writes-no-inflight-write",
        )

    def test_ambiguous_config_write_is_not_retried(self):
        device_stat = os.stat("/dev/null")
        reads = (
            b"\xff\x7f",
            b"\xff\x77",
            b"\xfd\x7f",
            b"\xff\x77",
        )
        with (
            mock.patch.object(
                MODULE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(MODULE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(MODULE, "_require_no_kernel_binding"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=reads,
            ),
            mock.patch.object(
                MODULE,
                "_write_fixed_output_port0_fd",
            ) as output_mock,
            mock.patch.object(
                MODULE,
                "_write_fixed_config_port0_fd",
                side_effect=OSError("simulated ambiguous config write"),
            ) as config_mock,
        ):
            with self.assertRaises(MODULE.CommEnableRunError) as raised:
                MODULE._enable_fixed_frozen_comm()
        output_mock.assert_called_once()
        config_mock.assert_called_once()
        self.assertEqual(raised.exception.writes_attempted, 2)
        self.assertEqual(raised.exception.writes_completed, 1)
        self.assertEqual(
            raised.exception.write_outcome,
            "last-fixed-data-write-outcome-unknown",
        )

    def test_close_failure_prevents_result_release(self):
        self.successful_read_index = 0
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
            mock.patch.object(MODULE, "_require_no_kernel_binding"),
            mock.patch.object(MODULE, "_require_exclusive_owner"),
            mock.patch.object(
                MODULE,
                "_read_fixed_register_pair",
                side_effect=self._successful_reads,
            ),
            mock.patch.object(MODULE, "_write_fixed_output_port0_fd"),
            mock.patch.object(MODULE, "_write_fixed_config_port0_fd"),
            mock.patch.object(MODULE.os, "close", side_effect=close_then_fail),
        ):
            with self.assertRaisesRegex(
                MODULE.CommEnableRunError,
                "descriptor close also failed|descriptor close failed",
            ):
                MODULE._enable_fixed_frozen_comm()


class CommEnableCheckerTests(unittest.TestCase):
    @staticmethod
    def _metadata(raw: bytes) -> bytes:
        values = dict(CHECKER.REQUIRED_FIXED_METADATA)
        values.update(
            {
                "C1_OWNER_CHECKS": "11",
                "C1_BINDING_CHECKS": "11",
                "C1_RAW_SHA256": hashlib.sha256(raw).hexdigest(),
                "C1_PRE_STATE_SHA256": hashlib.sha256(raw[0:4]).hexdigest(),
                "C1_LATCH_STATE_SHA256": hashlib.sha256(raw[4:8]).hexdigest(),
                "C1_FINAL_STATE_SHA256": hashlib.sha256(raw[8:12]).hexdigest(),
            }
        )
        return (
            "\n".join(
                "{}={}".format(key, values[key])
                for key in sorted(values)
            )
            + "\n"
        ).encode("utf-8")

    def test_checker_accepts_exact_sequence(self):
        raw = (
            CHECKER.EXPECTED_PRE_STATE
            + CHECKER.EXPECTED_LATCH_STATE
            + CHECKER.EXPECTED_FINAL_STATE
        )
        result = CHECKER.check_result(raw, self._metadata(raw))
        self.assertEqual(result["C1_ACCEPTANCE"], "pass")
        self.assertEqual(result["C1_PRE_STATE"], "ff7fff77")
        self.assertEqual(result["C1_LATCH_STATE"], "fd7fff77")
        self.assertEqual(result["C1_FINAL_STATE"], "fd7ffd77")
        self.assertEqual(result["C1_ONLY_P0_1_CHANGED"], "yes")
        self.assertEqual(result["C1_PORT1_UNCHANGED"], "yes")
        self.assertEqual(result["C1_RESET_SAFE"], "yes")
        self.assertEqual(result["C1_COMM_ENABLED"], "yes")

    def test_checker_rejects_port1_change(self):
        raw = (
            CHECKER.EXPECTED_PRE_STATE
            + bytes((0xFD, 0x7E, 0xFF, 0x77))
            + CHECKER.EXPECTED_FINAL_STATE
        )
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "latch-state bytes differ",
        ):
            CHECKER.check_result(raw, self._metadata(raw))

    def test_checker_rejects_hash_mismatch(self):
        raw = (
            CHECKER.EXPECTED_PRE_STATE
            + CHECKER.EXPECTED_LATCH_STATE
            + CHECKER.EXPECTED_FINAL_STATE
        )
        metadata = self._metadata(raw).replace(
            hashlib.sha256(raw).hexdigest().encode("ascii"),
            b"0" * 64,
            1,
        )
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "C1_RAW_SHA256 mismatch",
        ):
            CHECKER.check_result(raw, metadata)

    def test_checker_rejects_extra_metadata(self):
        raw = (
            CHECKER.EXPECTED_PRE_STATE
            + CHECKER.EXPECTED_LATCH_STATE
            + CHECKER.EXPECTED_FINAL_STATE
        )
        metadata = self._metadata(raw) + b"C1_UNREVIEWED=1\n"
        with self.assertRaisesRegex(
            CHECKER.AcceptanceError,
            "metadata key set mismatch",
        ):
            CHECKER.check_result(raw, metadata)


if __name__ == "__main__":
    unittest.main()
