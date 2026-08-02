#!/usr/bin/env python3
"""Host-only tests for the fixed local-Frank PCAL state transitions."""

from __future__ import annotations

import ctypes
import importlib.util
import inspect
import os
import pathlib
import stat
import subprocess
import sys
import types
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load {}".format(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


INITIALIZE = load(
    "pod3_frank_initialize",
    "scripts/initialize_pod3_frank_hardware_once.py",
)
HOLD = load(
    "pod3_frank_reset_hold",
    "scripts/hold_pod3_frank_frozen_reset_once.py",
)
RELEASE = load(
    "pod3_frank_reset_release",
    "scripts/release_pod3_frank_frozen_reset_once.py",
)


class FrankPcalControlTests(unittest.TestCase):
    def test_exact_state_chain(self) -> None:
        self.assertEqual(INITIALIZE.EXPECTED_PRE_STATE.hex(), "ff7fff77")
        self.assertEqual(INITIALIZE.EXPECTED_OUTPUT_STATE.hex(), "fc7fff77")
        self.assertEqual(INITIALIZE.EXPECTED_COMM_STATE.hex(), "fc7ffd77")
        self.assertEqual(INITIALIZE.EXPECTED_FINAL_STATE.hex(), "fc7ffd75")
        self.assertEqual(HOLD.EXPECTED_PRE_STATE, INITIALIZE.EXPECTED_FINAL_STATE)
        self.assertEqual(HOLD.EXPECTED_FINAL_STATE.hex(), "fc7ffc75")
        self.assertEqual(RELEASE.EXPECTED_PRE_STATE, HOLD.EXPECTED_FINAL_STATE)
        self.assertEqual(RELEASE.EXPECTED_FINAL_STATE, HOLD.EXPECTED_PRE_STATE)

    def test_sources_expose_only_the_fixed_write_payloads(self) -> None:
        init_text = (
            ROOT / "scripts" / "initialize_pod3_frank_hardware_once.py"
        ).read_text(encoding="utf-8")
        hold_text = (
            ROOT / "scripts" / "hold_pod3_frank_frozen_reset_once.py"
        ).read_text(encoding="utf-8")
        release_text = (
            ROOT / "scripts" / "release_pod3_frank_frozen_reset_once.py"
        ).read_text(encoding="utf-8")

        self.assertEqual(init_text.count("(ctypes.c_uint8 * 2)"), 3)
        self.assertEqual(init_text.count("messages[0].length = 2"), 3)
        self.assertIn("(0x02, 0xFC)", init_text)
        self.assertIn("(0x06, 0xFD)", init_text)
        self.assertIn("(0x07, 0x75)", init_text)
        self.assertNotIn("(0x03,", init_text)

        for text, literal in (
            (hold_text, "(0x06, 0xFC)"),
            (release_text, "(0x06, 0xFD)"),
        ):
            self.assertEqual(text.count("(ctypes.c_uint8 * 2)"), 1)
            self.assertEqual(text.count("messages[0].length = 2"), 1)
            self.assertIn(literal, text)
            self.assertNotIn("(0x02,", text)
            self.assertNotIn("(0x03,", text)
            self.assertNotIn("(0x07,", text)

        for text in (init_text, hold_text, release_text):
            for forbidden in (
                "argparse",
                "subprocess",
                "I2C_SLAVE",
                "I2C_SLAVE_FORCE",
                "i2cset",
            ):
                self.assertNotIn(forbidden, text)

    def test_write_functions_emit_exact_two_byte_transactions(self) -> None:
        observed: list[bytes] = []

        def fake_ioctl(_descriptor, request):
            self.assertEqual(request.message_count, 1)
            message = request.messages[0]
            self.assertEqual(message.addr, 0x20)
            self.assertEqual(message.flags, 0)
            self.assertEqual(message.length, 2)
            observed.append(ctypes.string_at(message.buffer, 2))
            return 1

        with mock.patch.object(
            INITIALIZE,
            "_invoke_i2c_rdwr",
            side_effect=fake_ioctl,
        ):
            INITIALIZE._write_fixed_output_port0_fc(123)
            INITIALIZE._write_fixed_config_port0_fd(123)
            INITIALIZE._write_fixed_config_port1_75(123)
        with mock.patch.object(
            HOLD,
            "_invoke_i2c_rdwr",
            side_effect=fake_ioctl,
        ):
            HOLD._write_fixed_config_port0_fc(123)
        with mock.patch.object(
            RELEASE,
            "_invoke_i2c_rdwr",
            side_effect=fake_ioctl,
        ):
            RELEASE._write_fixed_config_port0_fd(123)

        self.assertEqual(
            observed,
            [
                b"\x02\xfc",
                b"\x06\xfd",
                b"\x07\x75",
                b"\x06\xfc",
                b"\x06\xfd",
            ],
        )

    def test_write_functions_accept_only_a_descriptor(self) -> None:
        for function in (
            INITIALIZE._write_fixed_output_port0_fc,
            INITIALIZE._write_fixed_config_port0_fd,
            INITIALIZE._write_fixed_config_port1_75,
            HOLD._write_fixed_config_port0_fc,
            RELEASE._write_fixed_config_port0_fd,
        ):
            self.assertEqual(
                tuple(inspect.signature(function).parameters),
                ("descriptor",),
            )

    @staticmethod
    def _run(
        module,
        entry_name: str,
        reads: tuple[bytes, ...],
        write_names: tuple[str, ...],
    ):
        order: list[str] = []
        device_stat = os.stat("/dev/null")
        patches = [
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
        ]
        write_mocks = []
        for name in write_names:
            token = name.removeprefix("_write_fixed_")
            patcher = mock.patch.object(
                module,
                name,
                side_effect=lambda _descriptor, value=token: order.append(value),
            )
            patches.append(patcher)
        entered = [patcher.start() for patcher in patches]
        write_mocks.extend(entered[-len(write_names) :])
        try:
            result, metadata = getattr(module, entry_name)()
        finally:
            for patcher in reversed(patches):
                patcher.stop()
        return result, metadata, order, write_mocks

    def test_successful_initializer_has_exact_order_and_readback(self) -> None:
        reads = (
            b"\xff\x7f",
            b"\xff\x77",
            b"\xfc\x7f",
            b"\xff\x77",
            b"\xfc\x7f",
            b"\xfd\x77",
            b"\xfc\x7f",
            b"\xfd\x75",
        )
        result, metadata, order, _ = self._run(
            INITIALIZE,
            "_initialize_fixed_frank_hardware",
            reads,
            (
                "_write_fixed_output_port0_fc",
                "_write_fixed_config_port0_fd",
                "_write_fixed_config_port1_75",
            ),
        )
        self.assertEqual(
            order,
            [
                "output_port0_fc",
                "config_port0_fd",
                "config_port1_75",
            ],
        )
        self.assertEqual(
            result.raw,
            INITIALIZE.EXPECTED_PRE_STATE
            + INITIALIZE.EXPECTED_OUTPUT_STATE
            + INITIALIZE.EXPECTED_COMM_STATE
            + INITIALIZE.EXPECTED_FINAL_STATE,
        )
        self.assertEqual(result.reads_completed, 8)
        self.assertEqual(result.writes_completed, 3)
        self.assertEqual(metadata["FI0_FIXED_WRITE_PAYLOADS"], "02fc,06fd,0775")
        self.assertEqual(metadata["FI0_OUTPUT_PORT1_WRITE_BYTES"], "0")
        self.assertEqual(metadata["FI0_RESET_PULSE_PERFORMED"], "no")
        self.assertEqual(metadata["FI0_FINAL_STATE"], "fc7ffd75")

    def test_initializer_accepts_only_exact_reviewed_final_state_without_writes(
        self,
    ) -> None:
        result, metadata, order, write_mocks = self._run(
            INITIALIZE,
            "_initialize_fixed_frank_hardware",
            (b"\xfc\x7f", b"\xfd\x75"),
            (
                "_write_fixed_output_port0_fc",
                "_write_fixed_config_port0_fd",
                "_write_fixed_config_port1_75",
            ),
        )
        self.assertEqual(order, [])
        for write_mock in write_mocks:
            write_mock.assert_not_called()
        self.assertEqual(result.raw, INITIALIZE.EXPECTED_FINAL_STATE)
        self.assertEqual(result.reads_completed, 2)
        self.assertEqual(result.writes_completed, 0)
        self.assertEqual(metadata["FI0_MODE"], "already-initialized")
        self.assertEqual(metadata["FI0_DATA_WRITE_TRANSACTIONS"], "0")
        self.assertEqual(
            metadata["FI0_WRITE_OUTCOME"],
            "no-register-data-write-attempted",
        )
        self.assertEqual(metadata["FI0_FINAL_STATE"], "fc7ffd75")

    def test_successful_hold_and_release_each_use_one_write(self) -> None:
        hold_result, hold_metadata, hold_order, _ = self._run(
            HOLD,
            "_hold_fixed_frozen_reset",
            (b"\xfc\x7f", b"\xfd\x75", b"\xfc\x7f", b"\xfc\x75"),
            ("_write_fixed_config_port0_fc",),
        )
        self.assertEqual(hold_order, ["config_port0_fc"])
        self.assertEqual(
            hold_result.raw,
            HOLD.EXPECTED_PRE_STATE + HOLD.EXPECTED_FINAL_STATE,
        )
        self.assertEqual(hold_result.reads_completed, 4)
        self.assertEqual(hold_result.writes_completed, 1)
        self.assertEqual(hold_metadata["FR0_FIXED_WRITE_PAYLOADS"], "06fc")
        self.assertEqual(hold_metadata["FR0_FINAL_STATE"], "fc7ffc75")

        release_result, release_metadata, release_order, _ = self._run(
            RELEASE,
            "_release_fixed_frozen_reset",
            (b"\xfc\x7f", b"\xfc\x75", b"\xfc\x7f", b"\xfd\x75"),
            ("_write_fixed_config_port0_fd",),
        )
        self.assertEqual(release_order, ["config_port0_fd"])
        self.assertEqual(
            release_result.raw,
            RELEASE.EXPECTED_PRE_STATE + RELEASE.EXPECTED_FINAL_STATE,
        )
        self.assertEqual(release_result.reads_completed, 4)
        self.assertEqual(release_result.writes_completed, 1)
        self.assertEqual(release_metadata["FR1_FIXED_WRITE_PAYLOADS"], "06fd")
        self.assertEqual(release_metadata["FR1_FINAL_STATE"], "fc7ffd75")

    def test_wrong_preimage_blocks_every_write(self) -> None:
        cases = (
            (
                INITIALIZE,
                "_initialize_fixed_frank_hardware",
                INITIALIZE.CommEnableRunError,
                (
                    "_write_fixed_output_port0_fc",
                    "_write_fixed_config_port0_fd",
                    "_write_fixed_config_port1_75",
                ),
            ),
            (
                HOLD,
                "_hold_fixed_frozen_reset",
                HOLD.ResetHoldRunError,
                ("_write_fixed_config_port0_fc",),
            ),
            (
                RELEASE,
                "_release_fixed_frozen_reset",
                RELEASE.ResetReleaseRunError,
                ("_write_fixed_config_port0_fd",),
            ),
        )
        for module, entry_name, error_type, write_names in cases:
            device_stat = os.stat("/dev/null")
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
            ):
                write_patchers = [
                    mock.patch.object(module, name) for name in write_names
                ]
                write_mocks = [patcher.start() for patcher in write_patchers]
                try:
                    with self.assertRaisesRegex(error_type, "preimage"):
                        getattr(module, entry_name)()
                finally:
                    for patcher in reversed(write_patchers):
                        patcher.stop()
            for write_mock in write_mocks:
                write_mock.assert_not_called()

    def test_initializer_rejects_intermediate_states_as_resume(self) -> None:
        for observed in (
            INITIALIZE.EXPECTED_OUTPUT_STATE,
            INITIALIZE.EXPECTED_COMM_STATE,
        ):
            with self.subTest(observed=observed.hex()):
                device_stat = os.stat("/dev/null")
                with (
                    mock.patch.object(
                        INITIALIZE,
                        "_validate_fixed_platform",
                        return_value=device_stat,
                    ),
                    mock.patch.object(
                        INITIALIZE,
                        "I2C_DEVICE",
                        "/dev/null",
                    ),
                    mock.patch.object(
                        INITIALIZE,
                        "_require_no_kernel_binding",
                    ),
                    mock.patch.object(
                        INITIALIZE,
                        "_require_exclusive_owner",
                    ),
                    mock.patch.object(
                        INITIALIZE,
                        "_read_fixed_register_pair",
                        side_effect=(observed[:2], observed[2:]),
                    ),
                    mock.patch.object(
                        INITIALIZE,
                        "_write_fixed_output_port0_fc",
                    ) as output_mock,
                    mock.patch.object(
                        INITIALIZE,
                        "_write_fixed_config_port0_fd",
                    ) as config0_mock,
                    mock.patch.object(
                        INITIALIZE,
                        "_write_fixed_config_port1_75",
                    ) as config1_mock,
                ):
                    with self.assertRaisesRegex(
                        INITIALIZE.CommEnableRunError,
                        "preimage",
                    ):
                        INITIALIZE._initialize_fixed_frank_hardware()
                output_mock.assert_not_called()
                config0_mock.assert_not_called()
                config1_mock.assert_not_called()

    def test_ambiguous_single_reset_or_release_write_is_never_retried(self) -> None:
        for module, entry_name, error_type, write_name, reads in (
            (
                HOLD,
                "_hold_fixed_frozen_reset",
                HOLD.ResetHoldRunError,
                "_write_fixed_config_port0_fc",
                (b"\xfc\x7f", b"\xfd\x75"),
            ),
            (
                RELEASE,
                "_release_fixed_frozen_reset",
                RELEASE.ResetReleaseRunError,
                "_write_fixed_config_port0_fd",
                (b"\xfc\x7f", b"\xfc\x75"),
            ),
        ):
            device_stat = os.stat("/dev/null")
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
                    write_name,
                    side_effect=OSError("simulated ambiguous write"),
                ) as write_mock,
            ):
                with self.assertRaises(error_type) as caught:
                    getattr(module, entry_name)()
            write_mock.assert_called_once()
            self.assertEqual(caught.exception.writes_attempted, 1)
            self.assertEqual(caught.exception.writes_completed, 0)
            self.assertEqual(
                caught.exception.write_outcome,
                "last-fixed-data-write-outcome-unknown",
            )

    def test_initializer_intermediate_mismatch_blocks_later_writes(self) -> None:
        device_stat = os.stat("/dev/null")
        with (
            mock.patch.object(
                INITIALIZE,
                "_validate_fixed_platform",
                return_value=device_stat,
            ),
            mock.patch.object(INITIALIZE, "I2C_DEVICE", "/dev/null"),
            mock.patch.object(INITIALIZE, "_require_no_kernel_binding"),
            mock.patch.object(INITIALIZE, "_require_exclusive_owner"),
            mock.patch.object(
                INITIALIZE,
                "_read_fixed_register_pair",
                side_effect=(
                    b"\xff\x7f",
                    b"\xff\x77",
                    b"\xfc\x7e",
                    b"\xff\x77",
                ),
            ),
            mock.patch.object(
                INITIALIZE,
                "_write_fixed_output_port0_fc",
            ) as output_mock,
            mock.patch.object(
                INITIALIZE,
                "_write_fixed_config_port0_fd",
            ) as config0_mock,
            mock.patch.object(
                INITIALIZE,
                "_write_fixed_config_port1_75",
            ) as config1_mock,
        ):
            with self.assertRaisesRegex(
                INITIALIZE.CommEnableRunError,
                "output-only intermediate",
            ):
                INITIALIZE._initialize_fixed_frank_hardware()
        output_mock.assert_called_once()
        config0_mock.assert_not_called()
        config1_mock.assert_not_called()

    def test_local_frank_is_allowed_but_capybara_is_forbidden(self) -> None:
        for module in (HOLD, RELEASE):
            self.assertEqual(module.FORBIDDEN_EXECUTABLES, ("Eight.Capybara",))
            with (
                mock.patch.object(
                    module.glob,
                    "glob",
                    return_value=["/proc/101", "/proc/202"],
                ),
                mock.patch.object(
                    module.os.path,
                    "realpath",
                    side_effect=(
                        "/opt/eight/bin/frankenfirmware",
                        "/opt/eight/bin/Eight.Capybara",
                    ),
                ),
            ):
                self.assertEqual(module._find_forbidden_executables(), [202])

    def test_reset_hold_platform_accepts_bridge_and_frank_both_absent(
        self,
    ) -> None:
        device = types.SimpleNamespace(
            st_mode=stat.S_IFCHR,
            st_rdev=os.makedev(HOLD.I2C_MAJOR, HOLD.I2C_MINOR),
        )

        def read_text(path: str) -> str:
            if path == "/proc/cmdline":
                return "root=/dev/mmcblk2p1 ro"
            if path == HOLD.I2C_ADAPTER_NAME_PATH:
                return HOLD.I2C_ADAPTER_NAME
            raise AssertionError("unexpected read: {}".format(path))

        with (
            mock.patch.object(HOLD.sys, "argv", ["estop"]),
            mock.patch.object(HOLD.os, "geteuid", return_value=0),
            mock.patch.object(HOLD, "_validate_uapi_layout"),
            mock.patch.object(HOLD, "_read_text", side_effect=read_text),
            mock.patch.object(HOLD, "_require_exact_mask"),
            mock.patch.object(
                HOLD,
                "_find_forbidden_executables",
                return_value=[],
            ),
            mock.patch.object(HOLD.os, "lstat", return_value=device),
            mock.patch.object(
                HOLD.os.path,
                "realpath",
                return_value=HOLD.I2C_SYSFS_DEVICE,
            ),
            mock.patch.object(HOLD, "_require_no_kernel_binding"),
        ):
            observed = HOLD._validate_fixed_platform()

        self.assertIs(observed, device)

    def test_production_clis_reject_arguments_before_platform_access(self) -> None:
        cases = (
            ("initialize_pod3_frank_hardware_once.py", b"FI0_"),
            ("hold_pod3_frank_frozen_reset_once.py", b"FR0_"),
            ("release_pod3_frank_frozen_reset_once.py", b"FR1_"),
        )
        for filename, prefix in cases:
            completed = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / filename), "extra"],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertEqual(completed.stdout, b"")
            self.assertIn(prefix + b"STATUS=failed\n", completed.stderr)
            self.assertIn(
                prefix + b"ERROR=production helper accepts no arguments\n",
                completed.stderr,
            )


if __name__ == "__main__":
    unittest.main()
