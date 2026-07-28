#!/usr/bin/env python3
"""Host-only tests for the fixed bracketed firmware-transition wrapper."""

import hashlib
import importlib.util
import pathlib
import re
import tempfile
import types
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT / "scripts/run_pod3_bracketed_firmware_transition_once.py"
)


def load_module():
    spec = importlib.util.spec_from_file_location(
        "pod3_transition_wrapper",
        SOURCE,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load transition wrapper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeBase:
    class WrapperError(RuntimeError):
        pass

    SNAPSHOT_SCRIPT = b"fixed-snapshot\n"
    C0_STATE = b"\xfd\x7f\xfd\x77"

    def __init__(
        self,
        module,
        transition_returncode=0,
        before_tx=None,
        before_rx=None,
        boot_id=None,
        rx_bracket_excess=0,
    ):
        self.module = module
        self.calls = []
        self.transition_returncode = transition_returncode
        self.before_tx = (
            module.EXPECTED_UART_TX_BEFORE
            if before_tx is None
            else before_tx
        )
        self.before_rx = (
            module.EXPECTED_UART_RX_BEFORE
            if before_rx is None
            else before_rx
        )
        self.boot_id = boot_id or module.EXPECTED_BOOT_ID
        self.rx_bracket_excess = rx_bracket_excess
        self.transition_raw = b"fixed-transition-response"
        self.final_status = None

    @staticmethod
    def _write_bytes(path, data):
        path.write_bytes(data)
        path.chmod(0o600)

    def _utc_now(self):
        return "2026-07-28T00:00:00Z"

    def _write_text(self, path, text):
        self._write_bytes(path, text.encode("utf-8"))

    def _local_preflight(self, repo_root, evidence_dir):
        del repo_root, evidence_dir
        self.calls.append("local-preflight")

    def _read_pinned_file(self, repo_root, relative):
        del repo_root
        self.assert_equal(
            relative,
            "scripts/read_pod3_pcal6416a_state_once.py",
        )
        return b"fixed-c0-reader"

    @staticmethod
    def assert_equal(actual, expected):
        if actual != expected:
            raise AssertionError("{} != {}".format(actual, expected))

    def _invocation(
        self,
        evidence_dir,
        label,
        stdout=b"",
        stderr=b"",
        returncode=0,
    ):
        stdout_path = evidence_dir / "{}.stdout".format(label)
        stderr_path = evidence_dir / "{}.stderr".format(label)
        self._write_bytes(stdout_path, stdout)
        self._write_bytes(stderr_path, stderr)
        return types.SimpleNamespace(
            label=label,
            returncode=returncode,
            outcome="exited",
            stdout=stdout_path,
            stderr=stderr_path,
        )

    def run_remote(
        self,
        evidence_dir,
        label,
        command_id,
        stdin_data=b"",
        timeout_seconds=30.0,
    ):
        del timeout_seconds
        self.calls.append(label)
        if label == "01-strict-preflight":
            self.assert_equal(command_id, "strict-preflight")
            return self._invocation(evidence_dir, label)
        if label in ("02-pre-snapshot", "08-post-snapshot"):
            self.assert_equal(command_id, "snapshot")
            self.assert_equal(stdin_data, self.SNAPSHOT_SCRIPT)
            return self._invocation(
                evidence_dir,
                label,
                stdout=label.encode("ascii"),
            )
        if label in ("03-c0-before", "07-c0-after"):
            self.assert_equal(command_id, "python-helper")
            self.assert_equal(stdin_data, b"fixed-c0-reader")
            return self._invocation(
                evidence_dir,
                label,
                stdout=self.C0_STATE,
            )
        if label == "04-uart-before":
            self.assert_equal(command_id, "uart-counter")
            line = (
                "2: uart:IMX mmio:0x30880000 irq:32 "
                "tx:{} rx:{} DSR|CD\n"
            ).format(self.before_tx, self.before_rx)
            return self._invocation(
                evidence_dir,
                label,
                stdout=line.encode("ascii"),
            )
        if label == "05-transition":
            self.assert_equal(command_id, "python-helper")
            self.assert_equal(
                stdin_data,
                (
                    ROOT
                    / "scripts/jump_pod3_frozen_to_firmware_once.py"
                ).read_bytes(),
            )
            if not (
                evidence_dir / "TRANSITION_INVOCATION_STARTED"
            ).is_file():
                raise AssertionError(
                    "authorization marker was not written before transition"
                )
            metadata = (
                "T1_STATUS=success\n"
                "T1_TRANSITION_TRANSMIT_STATE=one-complete-write\n"
                "T1_TRANSITION_WRITE_CALLS=1\n"
                "T1_TRANSITION_WRITE_BYTES=5\n"
                "T1_TERMIOS_RESTORED=yes\n"
                "T1_UNEXPECTED_OWNER_OBSERVED=no\n"
            ).encode("ascii")
            return self._invocation(
                evidence_dir,
                label,
                stdout=self.transition_raw,
                stderr=metadata,
                returncode=self.transition_returncode,
            )
        if label == "06-uart-after":
            self.assert_equal(command_id, "uart-counter")
            line = (
                "2: uart:IMX mmio:0x30880000 irq:32 "
                "tx:{} rx:{} DSR|CD\n"
            ).format(
                self.before_tx + 5,
                (
                    self.before_rx
                    + len(self.transition_raw)
                    + self.rx_bracket_excess
                ),
            )
            return self._invocation(
                evidence_dir,
                label,
                stdout=line.encode("ascii"),
            )
        raise AssertionError("unexpected remote label {}".format(label))

    def run_local(
        self,
        evidence_dir,
        label,
        argv,
        timeout_seconds=30.0,
    ):
        del timeout_seconds
        self.calls.append(label)
        self.assert_equal(label, "05-transition-checker")
        self.assert_equal(argv[2], "--metadata")
        self.assert_equal(argv[4], "--raw")
        acceptance = (
            "T1_ACCEPTANCE_STATUS=mechanical-pass\n"
            "T1_PROTOCOL_OUTCOME=positive-expected-application-startup\n"
            "T1_JUMP_ACCEPT_COUNT=1\n"
            "T1_BL_JUMP_DIAGNOSTIC_COUNT=1\n"
            "T1_EXPECTED_FW_VERSION_COUNT=1\n"
            "T1_EXPECTED_FW_BUILD_COUNT=1\n"
            "T1_UNEXPECTED_FW_VERSION_COUNT=0\n"
        ).encode("ascii")
        return self._invocation(
            evidence_dir,
            label,
            stdout=acceptance,
        )

    def _require_normal_exit(self, result):
        if result.returncode != 0:
            raise self.WrapperError(
                "{} did not exit zero".format(result.label)
            )

    def _validate_snapshot(self, result):
        self._require_normal_exit(result)
        return {
            "boot_id": self.boot_id,
            "uptime": (
                "1.0" if result.label == "02-pre-snapshot" else "2.0"
            ),
        }

    def _validate_c0(
        self,
        repo_root,
        evidence_dir,
        helper_result,
        checker_label,
    ):
        del repo_root, evidence_dir
        self._require_normal_exit(helper_result)
        self.calls.append(checker_label)
        return self.C0_STATE

    @staticmethod
    def _parse_uart_counter(data):
        match = re.search(rb" tx:([0-9]+) rx:([0-9]+)", data)
        if match is None:
            raise FakeBase.WrapperError("invalid UART counter")
        return int(match.group(1)), int(match.group(2))

    @staticmethod
    def _read_bytes(path):
        return path.read_bytes()

    @staticmethod
    def _parse_key_values(data):
        result = {}
        for line in data.decode("ascii").splitlines():
            key, value = line.split("=", 1)
            result[key] = value
        return result

    @staticmethod
    def _finalize_evidence(evidence_dir, status_name, status):
        lines = [
            "{}={}".format(key, status[key]) for key in sorted(status)
        ]
        path = evidence_dir / status_name
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        path.chmod(0o600)


class TransitionWrapperTests(unittest.TestCase):
    def setUp(self):
        self.module = load_module()

    def test_base_wrapper_hash_and_transition_pins_match(self):
        base_path = ROOT / self.module.BASE_WRAPPER_RELATIVE
        self.assertEqual(
            hashlib.sha256(base_path.read_bytes()).hexdigest(),
            self.module.BASE_WRAPPER_SHA256,
        )
        for relative, expected in (
            self.module.TRANSITION_PINNED_FILES.items()
        ):
            self.assertEqual(
                hashlib.sha256((ROOT / relative).read_bytes()).hexdigest(),
                expected,
            )

    def test_hash_pinned_base_loads_only_after_verification(self):
        base = self.module._load_hash_pinned_base(ROOT)
        self.assertEqual(
            base.EXECUTE_TOKEN,
            "--execute-one-reviewed-bootloader-ping",
        )

    def test_hash_pinned_base_rejects_drift_before_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            path = root / self.module.BASE_WRAPPER_RELATIVE
            path.parent.mkdir(parents=True)
            path.write_text(
                "raise RuntimeError('must never execute')\n",
                encoding="utf-8",
            )
            with self.assertRaises(self.module.TransitionWrapperError) as ctx:
                self.module._load_hash_pinned_base(root)
            self.assertIn("hash mismatch", str(ctx.exception))

    def test_transition_source_reader_is_allowlisted_and_rehashes_at_use(self):
        relative = "scripts/jump_pod3_frozen_to_firmware_once.py"
        self.assertEqual(
            self.module._read_transition_pinned_file(ROOT, relative),
            (ROOT / relative).read_bytes(),
        )
        with self.assertRaises(self.module.TransitionWrapperError):
            self.module._read_transition_pinned_file(
                ROOT,
                "scripts/ping_pod3_frozen_mode_once.py",
            )

    def test_source_has_no_ping_helper_frame_builder_or_direct_transport(self):
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "ping_pod3_frozen_mode_once.py",
            "check_pod3_frozen_mode_ping.py",
            "crc_hqx",
            "fromhex",
            "encode_command",
            "os.write",
            "shell=True",
            "subprocess.Popen",
            "os.system",
        ):
            self.assertNotIn(forbidden, text)
        self.assertEqual(text.count('"05-transition"'), 1)

    def test_current_checkpoint_is_exactly_pinned(self):
        self.assertEqual(
            self.module.EXPECTED_BOOT_ID,
            "f88f4d62-8431-4563-bb1e-44d830a4baf6",
        )
        self.assertEqual(self.module.EXPECTED_UART_TX_BEFORE, 33)
        self.assertEqual(self.module.EXPECTED_UART_RX_BEFORE, 14486)

    def test_weaker_transition_outcome_is_rejected(self):
        acceptance = {
            "T1_ACCEPTANCE_STATUS": "mechanical-pass",
            "T1_PROTOCOL_OUTCOME": "accepted-application-startup-unconfirmed",
            "T1_JUMP_ACCEPT_COUNT": "1",
            "T1_BL_JUMP_DIAGNOSTIC_COUNT": "1",
            "T1_EXPECTED_FW_VERSION_COUNT": "0",
            "T1_EXPECTED_FW_BUILD_COUNT": "0",
            "T1_UNEXPECTED_FW_VERSION_COUNT": "0",
        }
        with self.assertRaises(self.module.TransitionWrapperError):
            self.module._require_transition_acceptance(acceptance)

    def test_ambiguous_or_partial_write_metadata_is_rejected(self):
        metadata = {
            "T1_STATUS": "success",
            "T1_TRANSITION_TRANSMIT_STATE": "short-write-returned",
            "T1_TRANSITION_WRITE_CALLS": "1",
            "T1_TRANSITION_WRITE_BYTES": "4",
            "T1_TERMIOS_RESTORED": "yes",
            "T1_UNEXPECTED_OWNER_OBSERVED": "no",
        }
        with self.assertRaises(self.module.TransitionWrapperError):
            self.module._require_transition_metadata(metadata)

    def test_exact_success_sequence_runs_one_transition(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(self.module)
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, returned = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 0)
            self.assertEqual(returned, evidence)
            self.assertEqual(
                base.calls,
                [
                    "local-preflight",
                    "01-strict-preflight",
                    "02-pre-snapshot",
                    "03-c0-before",
                    "03-c0-before-checker",
                    "04-uart-before",
                    "05-transition",
                    "06-uart-after",
                    "07-c0-after",
                    "08-post-snapshot",
                    "05-transition-checker",
                    "07-c0-after-checker",
                ],
            )
            self.assertEqual(base.calls.count("05-transition"), 1)
            status = (
                evidence / "STATUS_SUCCESS"
            ).read_text(encoding="utf-8")
            self.assertIn("authorization_consumed=yes\n", status)
            self.assertIn("transition_attempted=yes\n", status)
            self.assertIn(
                "transition_protocol_outcome="
                "positive-expected-application-startup\n",
                status,
            )
            self.assertIn("uart_rx_bracket_excess=0\n", status)
            self.assertIn(
                "uart_rx_bracket_excess_max={}\n".format(
                    self.module.MAX_RX_BRACKET_EXCESS_BYTES
                ),
                status,
            )

    def test_positive_rx_bracket_excess_is_recorded_and_accepted(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(self.module, rx_bracket_excess=2)
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 0)
            status = (
                evidence / "STATUS_SUCCESS"
            ).read_text(encoding="utf-8")
            self.assertIn("uart_rx_bracket_excess=2\n", status)
            self.assertEqual(base.calls.count("05-transition"), 1)

    def test_rx_bracket_excess_at_ceiling_is_accepted(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(
                self.module,
                rx_bracket_excess=(
                    self.module.MAX_RX_BRACKET_EXCESS_BYTES
                ),
            )
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 0)
            self.assertEqual(base.calls.count("05-transition"), 1)
            status = (
                evidence / "STATUS_SUCCESS"
            ).read_text(encoding="utf-8")
            self.assertIn(
                "uart_rx_bracket_excess={}\n".format(
                    self.module.MAX_RX_BRACKET_EXCESS_BYTES
                ),
                status,
            )

    def test_rx_bracket_excess_above_ceiling_fails_without_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            excess = self.module.MAX_RX_BRACKET_EXCESS_BYTES + 1
            base = FakeBase(
                self.module,
                rx_bracket_excess=excess,
            )
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 1)
            self.assertEqual(base.calls.count("05-transition"), 1)
            status = (
                evidence / "STATUS_FAILED"
            ).read_text(encoding="utf-8")
            self.assertIn("authorization_consumed=yes\n", status)
            self.assertIn(
                "uart_rx_bracket_excess={}\n".format(excess),
                status,
            )
            self.assertIn(
                "transition UART RX bracket excess exceeds "
                "reviewed ceiling",
                status,
            )

    def test_rx_counter_deficit_fails_after_one_attempt(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(self.module, rx_bracket_excess=-1)
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 1)
            self.assertEqual(base.calls.count("05-transition"), 1)
            status = (
                evidence / "STATUS_FAILED"
            ).read_text(encoding="utf-8")
            self.assertIn("authorization_consumed=yes\n", status)
            self.assertIn(
                "transition UART RX delta is smaller than raw response",
                status,
            )

    def test_nonzero_transition_is_not_retried_and_post_bracket_runs(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(self.module, transition_returncode=1)
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 1)
            self.assertEqual(base.calls.count("05-transition"), 1)
            for required in (
                "06-uart-after",
                "07-c0-after",
                "08-post-snapshot",
            ):
                self.assertIn(required, base.calls)
            status = (
                evidence / "STATUS_FAILED"
            ).read_text(encoding="utf-8")
            self.assertIn("authorization_consumed=yes\n", status)
            self.assertIn("transition_attempted=yes\n", status)

    def test_counter_mismatch_stops_before_authorization_and_transition(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(
                self.module,
                before_tx=self.module.EXPECTED_UART_TX_BEFORE + 1,
            )
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 1)
            self.assertNotIn("05-transition", base.calls)
            self.assertFalse(
                (evidence / "TRANSITION_INVOCATION_STARTED").exists()
            )
            status = (
                evidence / "STATUS_FAILED"
            ).read_text(encoding="utf-8")
            self.assertIn("authorization_consumed=no\n", status)
            self.assertIn("transition_attempted=no\n", status)

    def test_boot_id_mismatch_stops_before_i2c_uart_and_transition(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            base = FakeBase(self.module, boot_id="different-boot")
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ):
                returncode, _ = self.module.execute_once(ROOT, base)

            self.assertEqual(returncode, 1)
            self.assertEqual(
                base.calls,
                [
                    "local-preflight",
                    "01-strict-preflight",
                    "02-pre-snapshot",
                ],
            )
            self.assertNotIn("05-transition", base.calls)

    def test_cli_requires_the_one_exact_execution_token(self):
        with mock.patch.object(self.module.sys, "argv", [str(SOURCE)]):
            self.assertEqual(self.module.main(), 64)
        with mock.patch.object(
            self.module.sys,
            "argv",
            [str(SOURCE), "--execute"],
        ):
            self.assertEqual(self.module.main(), 64)


if __name__ == "__main__":
    unittest.main()
