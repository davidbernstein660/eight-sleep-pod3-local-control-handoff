#!/usr/bin/env python3
"""Host-only tests for the fixed D-1 cold-start/prime wrapper."""

import contextlib
import binascii
import hashlib
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import time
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


D1 = load(
    "pod3_d1_bounded_prime_wrapper",
    "scripts/run_pod3_frozen_d1_bounded_prime_once.py",
)


def framed(payload: bytes) -> bytes:
    checksum = binascii.crc_hqx(payload, 0x1D0F)
    return (
        b"\x7e"
        + bytes((len(payload),))
        + payload
        + checksum.to_bytes(2, "big")
    )


def diagnostic(text: str) -> bytes:
    return framed(text.encode("ascii"))


def prestart_offer_script() -> str:
    offer = {
        **D1.PRESTART_OFFER_FIXED,
        "P0B_PRESTART_MONOTONIC_DEADLINE_NS": "123456789000",
        "P0B_PRESTART_EXPECTED_CANCEL_UTC": "2026-07-30T00:10:00Z",
    }
    lines = [
        "{}={}".format(key, offer[key])
        for key in (
            "P0B_PRESTART_EVIDENCE_VERSION",
            "P0B_PRESTART_AUTHORIZED_DURATION_SECONDS",
            "P0B_PRESTART_MONOTONIC_DEADLINE_NS",
            "P0B_PRESTART_EXPECTED_CANCEL_UTC",
            "P0B_PRESTART_START_FRAME_SHA256",
            "P0B_PRESTART_CANCEL_FRAME_SHA256",
            "P0B_PRESTART_CANCEL_ARMED",
            "P0B_PRESTART_OPERATOR_ACK_REQUIRED",
            "P0B_PRESTART_OWNER_STOPWATCH",
            "P0B_PRESTART_RESERVOIR_ABORT_ACTION",
            "P0B_PRESTART_READY",
        )
    ]
    return (
        "import sys,time;"
        "lines={!r};"
        "[(sys.stderr.write(line+'\\n'),sys.stderr.flush(),"
        "time.sleep(0.002)) for line in lines];"
        "ack=sys.stdin.buffer.readline();"
        "expected=b'P0B_OPERATOR_VISIBLE_ACK=123456789000\\n';"
        "sys.stdout.buffer.write(b'raw-evidence' if ack==expected "
        "else b'bad-ack');"
        "raise SystemExit(0 if ack==expected else 7)"
    ).format(lines)


class FakeResult:
    def __init__(self, root: pathlib.Path, label: str):
        self.label = label
        self.returncode = 0
        self.outcome = "exited"
        self.stdout = root / "{}.stdout".format(label)
        self.stderr = root / "{}.stderr".format(label)
        data = label.encode("ascii")
        if label == "06-uart-before":
            data = b"uart-before"
        elif label == "13-uart-after":
            data = b"uart-after"
        self.stdout.write_bytes(data)
        self.stderr.write_bytes(b"STATUS=success\n")


class FakeBase:
    class WrapperError(RuntimeError):
        pass

    def __init__(self):
        self.events = []
        self.finalized = None

    @staticmethod
    def _utc_now():
        return "2026-07-30T00:00:00Z"

    def _local_preflight(self, _repo_root, _evidence_dir):
        self.events.append("local-preflight")

    @staticmethod
    def _write_text(path, text):
        path.write_text(text, encoding="utf-8")

    @staticmethod
    def _write_exclusive(path, data):
        path.write_bytes(data)

    @staticmethod
    def _read_bytes(path):
        return path.read_bytes()

    @staticmethod
    def _require_normal_exit(result):
        if result.outcome != "exited" or result.returncode != 0:
            raise FakeBase.WrapperError("not normal")

    @staticmethod
    def _parse_uart_counter(data):
        if data == b"uart-before":
            return 100, 200
        if data == b"uart-after":
            return 121, 300
        raise FakeBase.WrapperError("unexpected counter")

    def _finalize_evidence(self, _directory, name, status):
        self.finalized = (name, dict(status))


class D1WrapperTests(unittest.TestCase):
    def test_source_boundary_is_fixed_and_has_no_control_expansion(self):
        text = (
            REPO_ROOT
            / "scripts/run_pod3_frozen_d1_bounded_prime_once.py"
        ).read_text(encoding="utf-8")
        self.assertIn(
            'EXECUTE_TOKEN = "--execute-one-reviewed-d1-bounded-prime"',
            text,
        )
        self.assertIn("GLOBAL_DEADLINE_SECONDS = 900.0", text)
        self.assertIn("PRIME_PROCESS_DEADLINE_SECONDS = 660.0", text)
        self.assertIn("EXPECTED_UART_TX_DELTA = 5 + 5 + 5 + 6", text)
        self.assertIn(
            'PRIME_STAGE_ROOT = "/run/pod3-d1-prime-reviewed"',
            text,
        )
        self.assertIn("/dev/ttymxc0", text)
        for forbidden in (
            "argparse",
            "build_frame",
            "encode_command",
            "systemctl start",
            "systemctl unmask",
            "blockdev --setrw",
            "mount /dev/mmcblk2p3",
            "poweroff",
            "reboot",
            "\\x40",
            "\\x52",
            "\\x90",
        ):
            self.assertNotIn(forbidden, text)

    def test_all_d1_source_pins_are_resolved_and_exact(self):
        self.assertNotIn("TO_BE_PINNED", D1.D1_PINNED_FILES.values())
        for relative, expected in D1.D1_PINNED_FILES.items():
            actual = hashlib.sha256(
                (REPO_ROOT / relative).read_bytes()
            ).hexdigest()
            self.assertEqual(actual, expected, relative)

    def test_snapshot_records_p3_ro_and_requires_unmounted_sensor_idle(self):
        class SnapshotBase:
            SNAPSHOT_SCRIPT = b"set -eu\n"

        source = D1._snapshot_script(SnapshotBase()).decode("ascii")
        self.assertIn("lsblk -dnro RO /dev/mmcblk2p3", source)
        self.assertIn("findmnt -rn -S /dev/mmcblk2p3", source)
        self.assertIn('target" = /dev/ttymxc0', source)
        for unit in D1.CRITICAL_MASKED_UNITS:
            self.assertIn(unit, source)

    def test_snapshot_validation_gates_only_load_bearing_privacy_state(self):
        class Base:
            def __init__(self, values):
                self.values = values

            def _validate_snapshot(self, _result):
                return dict(self.values)

        good = {
            "p3_read_only": "0",
            "p3_mount_count": "0",
            "sensor_owner_count": "0",
        }
        good.update(
            {
                "unit_{}".format(unit): "masked"
                for unit in D1.CRITICAL_MASKED_UNITS
            }
        )
        self.assertEqual(D1._validate_snapshot(Base(good), object()), good)
        boot_local_ro = dict(good)
        boot_local_ro["p3_read_only"] = "1"
        self.assertEqual(
            D1._validate_snapshot(Base(boot_local_ro), object()),
            boot_local_ro,
        )
        for key, bad in (
            ("p3_read_only", "2"),
            ("p3_mount_count", "1"),
            ("sensor_owner_count", "1"),
            ("unit_frank.service", "enabled"),
        ):
            values = dict(good)
            values[key] = bad
            with self.subTest(key=key):
                with self.assertRaises(D1.D1WrapperError):
                    D1._validate_snapshot(Base(values), object())

    def test_prime_stage_is_hash_bound_ephemeral_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            runtime = root / "pod3-d1-prime-reviewed"
            guard = b"VALUE = 1\n"
            prime = b"raise SystemExit(0)\n"
            (scripts / "pod3_frozen_uart_read_guard.py").write_bytes(guard)
            (scripts / "prime_pod3_frozen_bounded_once.py").write_bytes(
                prime
            )
            pins = {
                "scripts/pod3_frozen_uart_read_guard.py": (
                    hashlib.sha256(guard).hexdigest()
                ),
                "scripts/prime_pod3_frozen_bounded_once.py": (
                    hashlib.sha256(prime).hexdigest()
                ),
            }
            with (
                mock.patch.object(D1, "D1_PINNED_FILES", pins),
                mock.patch.object(
                    D1,
                    "PRIME_STAGE_ROOT",
                    str(runtime),
                ),
                mock.patch.object(
                    D1,
                    "PRIME_STAGE_EXPECTED_UID",
                    os.getuid(),
                ),
                mock.patch.object(
                    D1,
                    "PRIME_STAGE_EXPECTED_GID",
                    os.getgid(),
                ),
            ):
                stage = D1._build_prime_stage_source(root)
            self.assertNotIn(b"/persistent", stage)
            staged = subprocess.run(
                [sys.executable, "-B", "-"],
                input=stage,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=5.0,
            )
            self.assertEqual(staged.returncode, 0, staged.stderr)
            self.assertEqual(
                {path.name for path in runtime.iterdir()},
                {
                    D1.PRIME_STAGE_GUARD,
                    D1.PRIME_STAGE_HELPER,
                    D1.PRIME_STAGE_SUPERVISOR,
                },
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(runtime / D1.PRIME_STAGE_SUPERVISOR),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=5.0,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(runtime.exists())

    def test_streaming_remote_tees_operator_handoff_and_records_output(self):
        base = D1._load_hash_pinned_base(REPO_ROOT)
        operator = []
        script = prestart_offer_script()
        lines = [
            "{}={}".format(key, value)
            for key, value in {
                **D1.PRESTART_OFFER_FIXED,
                "P0B_PRESTART_MONOTONIC_DEADLINE_NS": "123456789000",
                "P0B_PRESTART_EXPECTED_CANCEL_UTC": (
                    "2026-07-30T00:10:00Z"
                ),
            }.items()
        ]
        # Match the helper's fixed line order, not dictionary insertion order.
        lines = [
            line
            for key in (
                "P0B_PRESTART_EVIDENCE_VERSION",
                "P0B_PRESTART_AUTHORIZED_DURATION_SECONDS",
                "P0B_PRESTART_MONOTONIC_DEADLINE_NS",
                "P0B_PRESTART_EXPECTED_CANCEL_UTC",
                "P0B_PRESTART_START_FRAME_SHA256",
                "P0B_PRESTART_CANCEL_FRAME_SHA256",
                "P0B_PRESTART_CANCEL_ARMED",
                "P0B_PRESTART_OPERATOR_ACK_REQUIRED",
                "P0B_PRESTART_OWNER_STOPWATCH",
                "P0B_PRESTART_RESERVOIR_ABORT_ACTION",
                "P0B_PRESTART_READY",
            )
            for line in lines
            if line.startswith(key + "=")
        ]
        expected_stderr = (
            "\n".join(lines) + "\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            with (
                mock.patch.object(
                    D1,
                    "_build_prime_execute_argv",
                    return_value=(sys.executable, "-c", script),
                ),
                mock.patch.object(
                    D1,
                    "PRIME_PROCESS_DEADLINE_SECONDS",
                    1.0,
                ),
                mock.patch.object(
                    D1,
                    "PRIME_PROCESS_TEARDOWN_SECONDS",
                    0.1,
                ),
                mock.patch.object(
                    D1,
                    "_operator_write",
                    side_effect=operator.append,
                ),
            ):
                result = D1._run_streaming_remote(
                    base,
                    evidence,
                    "11-prime",
                    time.monotonic() + 2.0,
                )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.outcome, "exited")
            self.assertEqual(result.stdout.read_bytes(), b"raw-evidence")
            self.assertEqual(
                result.stderr.read_bytes(),
                expected_stderr.encode("ascii"),
            )
            self.assertEqual(
                b"".join(operator),
                expected_stderr.encode("ascii"),
            )
            self.assertEqual(
                (evidence / "11-prime.stdin").read_bytes(),
                b"",
            )
            self.assertEqual(
                (evidence / "11-prime.operator-ack").read_bytes(),
                b"P0B_OPERATOR_VISIBLE_ACK=123456789000\n",
            )

    def test_streaming_remote_has_a_real_outer_timeout(self):
        base = D1._load_hash_pinned_base(REPO_ROOT)
        script = "import time;time.sleep(5)"
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            with (
                mock.patch.object(
                    D1,
                    "_build_prime_execute_argv",
                    return_value=(sys.executable, "-c", script),
                ),
                mock.patch.object(
                    D1,
                    "PRIME_PROCESS_DEADLINE_SECONDS",
                    0.05,
                ),
                mock.patch.object(
                    D1,
                    "PRIME_PROCESS_TEARDOWN_SECONDS",
                    0.1,
                ),
                mock.patch.object(D1, "_operator_write"),
                mock.patch.object(D1, "_announce_physical_stop"),
            ):
                result = D1._run_streaming_remote(
                    base,
                    evidence,
                    "11-prime",
                    time.monotonic() + 1.0,
                )
            self.assertIsNone(result.returncode)
            self.assertEqual(result.outcome, "timeout-exit-unavailable")

    def test_operator_output_failure_never_sends_start_ack(self):
        base = D1._load_hash_pinned_base(REPO_ROOT)
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            with (
                mock.patch.object(
                    D1,
                    "_build_prime_execute_argv",
                    return_value=(
                        sys.executable,
                        "-c",
                        prestart_offer_script(),
                    ),
                ),
                mock.patch.object(
                    D1,
                    "PRIME_PROCESS_DEADLINE_SECONDS",
                    1.0,
                ),
                mock.patch.object(
                    D1,
                    "PRIME_PROCESS_TEARDOWN_SECONDS",
                    0.1,
                ),
                mock.patch.object(
                    D1,
                    "_operator_write",
                    side_effect=D1.D1WrapperError("display failed"),
                ),
            ):
                result = D1._run_streaming_remote(
                    base,
                    evidence,
                    "11-prime",
                    time.monotonic() + 2.0,
                )
            self.assertEqual(
                result.outcome,
                "operator-output-failure-exit-unavailable",
            )
            self.assertFalse(
                (evidence / "11-prime.operator-ack").exists()
            )

    def test_budget_is_rechecked_immediately_before_popen(self):
        base = D1._load_hash_pinned_base(REPO_ROOT)
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            with (
                mock.patch.object(
                    D1,
                    "_remaining",
                    side_effect=(1000.0, 0.0),
                ),
                mock.patch.object(D1.subprocess, "Popen") as popen,
                self.assertRaisesRegex(
                    D1.D1WrapperError,
                    "immediately before launch",
                ),
            ):
                D1._run_streaming_remote(
                    base,
                    evidence,
                    "11-prime",
                    time.monotonic() + 1000.0,
                )
            popen.assert_not_called()

    def test_exact_identity_rejects_conflicting_valid_build(self):
        class IdentityBase:
            @staticmethod
            def _write_text(path, text):
                path.write_text(text, encoding="utf-8")

        expected = b"".join(
            (
                framed(b"\x90\x00"),
                diagnostic("FW: Firmware initialized v1.4.122"),
                diagnostic("FW: d5b41de*"),
            )
        )
        conflicting = expected + diagnostic("FW: deadbee*")
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            D1._validate_exact_application_identity(
                REPO_ROOT,
                IdentityBase(),
                evidence,
                expected,
            )
            self.assertTrue(
                (evidence / "08-jump-exact-identity").is_file()
            )
            with self.assertRaisesRegex(
                D1.D1WrapperError,
                "identity",
            ):
                D1._validate_exact_application_identity(
                    REPO_ROOT,
                    IdentityBase(),
                    evidence,
                    conflicting,
                )

    def _execute_with_fakes(
        self,
        *,
        fail_remote_label=None,
        transition_failure=False,
        prime_failure=False,
        insufficient_prime_budget=False,
        preprime_boot_mismatch=False,
    ):
        base = FakeBase()
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            remote_labels = []
            stream_labels = []

            def run_remote(
                _base,
                _evidence,
                label,
                _command_id,
                _deadline,
                _stdin=b"",
                **_kwargs
            ):
                remote_labels.append(label)
                if label == fail_remote_label:
                    raise D1.D1WrapperError("injected {}".format(label))
                return FakeResult(evidence, label)

            def run_streaming(*_args, **_kwargs):
                stream_labels.append("11-prime")
                return FakeResult(evidence, "11-prime")

            def validate_transition(*_args, **_kwargs):
                if transition_failure:
                    raise D1.D1WrapperError("transition rejected")

            def validate_prime(*_args, **_kwargs):
                if prime_failure:
                    raise D1.D1WrapperError("prime rejected")

            remaining = None
            if insufficient_prime_budget:
                remaining = mock.patch.object(
                    D1,
                    "PRIME_PROCESS_DEADLINE_SECONDS",
                    D1.GLOBAL_DEADLINE_SECONDS + 1.0,
                )

            with contextlib.ExitStack() as stack:
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_make_evidence_dir",
                        return_value=evidence,
                    )
                )
                stack.enter_context(
                    mock.patch.object(D1, "_validate_d1_pins")
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_snapshot_script",
                        return_value=b"snapshot",
                    )
                )
                snapshot_values = (
                    [
                        {"boot_id": "boot-a"},
                        {"boot_id": "boot-b"},
                    ]
                    if preprime_boot_mismatch
                    else [{"boot_id": "boot"}] * 3
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_validate_snapshot",
                        side_effect=snapshot_values,
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_read_d1_pinned_file",
                        return_value=b"helper",
                    )
                )
                stack.enter_context(
                    mock.patch.object(D1, "_validate_pcal_read")
                )
                stack.enter_context(
                    mock.patch.object(D1, "_validate_enable")
                )
                stack.enter_context(
                    mock.patch.object(D1, "_validate_ping")
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_validate_transition",
                        side_effect=validate_transition,
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_build_prime_stage_source",
                        return_value=b"bootstrap",
                    )
                )
                stack.enter_context(
                    mock.patch.object(D1, "_announce_physical_stop")
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_run_streaming_remote",
                        side_effect=run_streaming,
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_validate_prime",
                        side_effect=validate_prime,
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        D1,
                        "_run_remote",
                        side_effect=run_remote,
                    )
                )
                if remaining is not None:
                    stack.enter_context(remaining)
                result = D1.execute_once(REPO_ROOT, base)
            finalized = base.finalized
        return result[0], remote_labels, stream_labels, finalized

    def test_full_sequence_is_single_ordered_handoff(self):
        code, remote, streamed, finalized = self._execute_with_fakes()
        self.assertEqual(code, 0)
        self.assertEqual(
            remote,
            [
                "01-strict-preflight",
                "02-pre-snapshot",
                "03-c0-cold",
                "04-enable",
                "05-c0-enabled",
                "06-uart-before",
                "07-ping",
                "08-jump",
                "09-prime-stage",
                "10-pre-prime-snapshot",
                "12-c0-post",
                "13-uart-after",
                "14-post-snapshot",
            ],
        )
        self.assertEqual(streamed, ["11-prime"])
        self.assertEqual(finalized[0], "STATUS_SUCCESS")
        self.assertEqual(finalized[1]["prime_confirmed_stopped"], "yes")
        self.assertEqual(finalized[1]["physical_stop_required"], "no")

    def test_every_preprime_remote_failure_prevents_prime(self):
        for label in (
            "01-strict-preflight",
            "02-pre-snapshot",
            "03-c0-cold",
            "04-enable",
            "05-c0-enabled",
            "06-uart-before",
            "07-ping",
            "08-jump",
            "09-prime-stage",
            "10-pre-prime-snapshot",
        ):
            with self.subTest(label=label):
                code, _remote, streamed, finalized = (
                    self._execute_with_fakes(fail_remote_label=label)
                )
                self.assertEqual(code, 1)
                self.assertEqual(streamed, [])
                self.assertEqual(
                    finalized[1]["authorization_consumed"],
                    "no",
                )

    def test_transition_rejection_and_budget_exhaustion_prevent_prime(self):
        for arguments in (
            {"transition_failure": True},
            {"insufficient_prime_budget": True},
            {"preprime_boot_mismatch": True},
        ):
            with self.subTest(arguments=arguments):
                code, _remote, streamed, finalized = (
                    self._execute_with_fakes(**arguments)
                )
                self.assertEqual(code, 1)
                self.assertEqual(streamed, [])
                self.assertEqual(
                    finalized[1]["authorization_consumed"],
                    "no",
                )

    def test_any_post_start_failure_requires_physical_stop(self):
        code, _remote, streamed, finalized = self._execute_with_fakes(
            prime_failure=True
        )
        self.assertEqual(code, 1)
        self.assertEqual(streamed, ["11-prime"])
        self.assertEqual(finalized[1]["prime_attempted"], "yes")
        self.assertEqual(finalized[1]["prime_confirmed_stopped"], "no")
        self.assertEqual(finalized[1]["physical_stop_required"], "yes")
        self.assertEqual(finalized[1]["physical_stop_announced"], "yes")

    def test_post_prime_bracket_failure_still_requires_power_removal(self):
        code, _remote, streamed, finalized = self._execute_with_fakes(
            fail_remote_label="12-c0-post"
        )
        self.assertEqual(code, 1)
        self.assertEqual(streamed, ["11-prime"])
        self.assertEqual(finalized[1]["prime_confirmed_stopped"], "yes")
        self.assertEqual(finalized[1]["physical_stop_required"], "yes")
        self.assertEqual(finalized[1]["physical_stop_announced"], "yes")

    def test_main_repeats_explicit_remove_power_instruction(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence = pathlib.Path(directory)
            fake_base = object()
            with (
                mock.patch.object(
                    D1.sys,
                    "argv",
                    ["d1-wrapper", D1.EXECUTE_TOKEN],
                ),
                mock.patch.object(
                    D1,
                    "_load_hash_pinned_base",
                    return_value=fake_base,
                ),
                mock.patch.object(
                    D1,
                    "execute_once",
                    return_value=(1, evidence, True),
                ),
                mock.patch.object(
                    D1,
                    "_announce_physical_stop",
                ) as announce,
            ):
                self.assertEqual(D1.main(), 1)
            announce.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
