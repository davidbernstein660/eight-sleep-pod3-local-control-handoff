#!/usr/bin/env python3
"""Host-only tests for the fixed command-14 staging owner."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import io
import os
import pathlib
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNNER_PATH = (
    ROOT / "scripts" / "run_pod3_frank_installed_command14_once.py"
)

SPEC = importlib.util.spec_from_file_location(
    "run_pod3_frank_installed_command14_once",
    RUNNER_PATH,
)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


class Command14StagingTests(unittest.TestCase):
    def test_runner_parses_as_python39(self) -> None:
        ast.parse(
            RUNNER_PATH.read_text(encoding="ascii"),
            filename=str(RUNNER_PATH),
            feature_version=(3, 9),
        )

    def test_every_payload_pin_matches_one_direct_repository_file(self) -> None:
        self.assertEqual(len(runner.PINNED_ARTIFACTS), 3)
        self.assertEqual(
            set(runner.PINNED_ARTIFACTS),
            {
                "scripts/pod3_frank_local_control.py",
                "scripts/run_pod3_frank_read_only_service.py",
                "scripts/run_pod3_frank_installed_command14_once.sh",
            },
        )
        for relative, (digest, _, _, _, _) in (
            runner.PINNED_ARTIFACTS.items()
        ):
            path = ROOT / relative
            self.assertTrue(path.is_file())
            self.assertFalse(path.is_symlink())
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(),
                digest,
            )

    def test_archive_is_deterministic_and_contains_only_regular_pins(
        self,
    ) -> None:
        artifacts = runner._load_artifacts()
        first = runner._build_archive(artifacts)
        second = runner._build_archive(artifacts)
        self.assertEqual(first, second)
        with tarfile.open(fileobj=io.BytesIO(first), mode="r:") as archive:
            members = archive.getmembers()
            self.assertEqual(
                [member.name for member in members],
                [value[1] for value in runner.PINNED_ARTIFACTS.values()],
            )
            for member in members:
                self.assertTrue(member.isfile())
                self.assertEqual(member.uid, 0)
                self.assertEqual(member.gid, 0)
                self.assertEqual(member.mtime, 0)

    def test_bootstrap_is_syntax_valid_pins_before_run_and_owns_cleanup(
        self,
    ) -> None:
        text = runner._bootstrap_source()
        syntax = subprocess.run(
            ["/bin/sh", "-n"],
            input=text.encode("ascii"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        self.assertLess(text.index("trap stage_cleanup"), text.index("tar -xf"))
        self.assertLess(
            text.rindex("sha256sum -c"),
            text.index("timeout -k"),
        )
        self.assertIn("timeout -k 120 240", text)
        self.assertIn("REMOTE_COMMAND_PID=$!", text)
        self.assertIn("trap on_hup HUP", text)
        self.assertIn("trap on_int INT", text)
        self.assertIn("trap on_term TERM", text)
        self.assertNotIn("systemctl", text)
        for _, (_, _, _, destination, _) in (
            runner.PINNED_ARTIFACTS.items()
        ):
            self.assertIn(destination, text)

    def _synthetic_fixture(
        self,
        base: pathlib.Path,
        *,
        transaction: bytes | None = None,
    ):
        if transaction is None:
            transaction = (
                b"#!/bin/sh\n"
                b"printf 'FRANK_COMMAND14_STATUS=pass\\n'\n"
                b"printf 'FRANK_COMMAND14_STOP=pass\\n'\n"
                b"printf 'FRANK_COMMAND14_EVIDENCE=retained-bounded\\n'\n"
                b"printf 'FRANK_COMMAND14_OBSERVED_INACTIVE=yes\\n'\n"
                b"printf 'FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=0\\n'\n"
                b"printf 'FRANK_COMMAND14_RECOVERY=power-off-required\\n'\n"
                b"printf 'FRANK_COMMAND14_CLEANUP=pass\\n'\n"
            )
        artifacts = {
            "scripts/pod3_frank_local_control.py": b"core\n",
            "scripts/run_pod3_frank_read_only_service.py": b"bridge\n",
            "scripts/run_pod3_frank_installed_command14_once.sh": transaction,
        }
        fixed = {
            "scripts/pod3_frank_local_control.py": base / "core.py",
            "scripts/run_pod3_frank_read_only_service.py": base / "bridge.py",
            "scripts/run_pod3_frank_installed_command14_once.sh": (
                base / "transaction.sh"
            ),
        }
        pins = {}
        for relative, data in artifacts.items():
            archive_mode = (
                0o700 if relative.endswith(".sh") else 0o600
            )
            pins[relative] = (
                hashlib.sha256(data).hexdigest(),
                pathlib.PurePosixPath(relative).name,
                archive_mode,
                str(fixed[relative]),
                archive_mode,
            )
        return artifacts, fixed, pins

    def test_bootstrap_signals_fail_nonzero_and_reap_remote_group(
        self,
    ) -> None:
        for delivery in ("pid", "process-group"):
            for delivered, expected_status in (
                (signal.SIGHUP, 129),
                (signal.SIGINT, 130),
                (signal.SIGTERM, 143),
            ):
                with self.subTest(
                    delivery=delivery,
                    signal=delivered,
                ), tempfile.TemporaryDirectory() as temporary:
                    base = pathlib.Path(temporary)
                    entered = base / "entered"
                    shell_pid_path = base / "shell-pid"
                    worker_pid_path = base / "worker-pid"
                    transaction = (
                        "#!/bin/sh\n"
                        "/bin/sleep 60 &\n"
                        "worker=$!\n"
                        "printf '%s\\n' \"$$\" > '{}'\n"
                        "printf '%s\\n' \"$worker\" > '{}'\n"
                        ": > '{}'\n"
                        "trap 'wait \"$worker\" 2>/dev/null; exit 143' TERM\n"
                        "wait \"$worker\"\n"
                    ).format(
                        shell_pid_path,
                        worker_pid_path,
                        entered,
                    ).encode("ascii")
                    artifacts, fixed, pins = self._synthetic_fixture(
                        base,
                        transaction=transaction,
                    )
                    stage = base / "stage"
                    source = runner._bootstrap_source(
                        pins,
                        stage_root=str(stage),
                        expected_uid=os.geteuid(),
                        expected_gid=os.getegid(),
                        transaction_timeout_seconds=30,
                        kill_after_seconds=2,
                    )
                    process = subprocess.Popen(
                        ["/bin/sh", "-c", source],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        start_new_session=True,
                    )
                    remote_group = None
                    shell_pid = None
                    worker_pid = None
                    try:
                        assert process.stdin is not None
                        process.stdin.write(
                            runner._build_archive(artifacts, pins)
                        )
                        process.stdin.close()
                        process.stdin = None
                        deadline = time.monotonic() + 5
                        while (
                            not entered.exists()
                            and time.monotonic() < deadline
                        ):
                            time.sleep(0.01)
                        self.assertTrue(entered.exists())
                        shell_pid = int(shell_pid_path.read_text())
                        worker_pid = int(worker_pid_path.read_text())
                        remote_group = os.getpgid(shell_pid)

                        if delivery == "pid":
                            os.kill(process.pid, delivered)
                        else:
                            os.killpg(process.pid, delivered)
                        started = time.monotonic()
                        process.wait(timeout=6)
                        self.assertLess(time.monotonic() - started, 5)
                        self.assertEqual(
                            process.returncode,
                            expected_status,
                        )
                        stdout, _stderr = process.communicate(timeout=1)
                        self.assertEqual(
                            stdout,
                            b"FRANK_COMMAND14_STAGE_CLEANUP=pass\n",
                        )
                        self.assertFalse(stage.exists())
                        for path in fixed.values():
                            self.assertFalse(path.exists())
                        for child_pid in (shell_pid, worker_pid):
                            with self.assertRaises(ProcessLookupError):
                                os.kill(child_pid, 0)
                    finally:
                        if process.poll() is None:
                            try:
                                os.killpg(process.pid, signal.SIGKILL)
                            except ProcessLookupError:
                                pass
                            process.wait(timeout=2)
                        for stream in (process.stdout, process.stderr):
                            if stream is not None:
                                stream.close()
                        if remote_group is not None:
                            try:
                                os.killpg(remote_group, signal.SIGKILL)
                            except ProcessLookupError:
                                pass

    def test_bootstrap_executes_verified_fixture_and_removes_every_stage(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            artifacts, fixed, pins = self._synthetic_fixture(base)
            stage = base / "stage"
            source = runner._bootstrap_source(
                pins,
                stage_root=str(stage),
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
                transaction_timeout_seconds=5,
                kill_after_seconds=2,
            )
            result = subprocess.run(
                ["/bin/sh", "-c", source],
                input=runner._build_archive(artifacts, pins),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"FRANK_COMMAND14_STATUS=pass\n", result.stdout)
            self.assertIn(
                b"FRANK_COMMAND14_STAGE_CLEANUP=pass\n",
                result.stdout,
            )
            self.assertFalse(stage.exists())
            for path in fixed.values():
                self.assertFalse(path.exists())

    def test_bootstrap_rejects_tamper_and_still_removes_stage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            artifacts, fixed, pins = self._synthetic_fixture(base)
            artifacts[
                "scripts/pod3_frank_local_control.py"
            ] = b"tampered\n"
            stage = base / "stage"
            source = runner._bootstrap_source(
                pins,
                stage_root=str(stage),
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
                transaction_timeout_seconds=5,
                kill_after_seconds=2,
            )
            result = subprocess.run(
                ["/bin/sh", "-c", source],
                input=runner._build_archive(artifacts, pins),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=10,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(
                result.stdout,
                b"FRANK_COMMAND14_STAGE_CLEANUP=pass\n",
            )
            self.assertEqual(result.stderr, b"")
            self.assertFalse(stage.exists())
            for path in fixed.values():
                self.assertFalse(path.exists())

    def test_ssh_argv_is_fixed_and_has_no_forwarding_surface(self) -> None:
        argv = runner._ssh_argv(runner._bootstrap_source())
        self.assertEqual(argv.count(runner.SSH_DESTINATION), 1)
        self.assertEqual(argv.index(runner.SSH_DESTINATION), len(argv) - 2)
        self.assertTrue(argv[-1].startswith("sudo -n /bin/sh -c "))
        self.assertIn("ClearAllForwardings=yes", argv)
        self.assertIn("ForwardAgent=no", argv)
        self.assertIn("StrictHostKeyChecking=yes", argv)

    def test_owner_agent_match_uses_pinned_public_key_not_literal_fingerprint(
        self,
    ) -> None:
        key = b"ssh-ed25519 AAAATEST owner-comment\n"
        completed = subprocess.CompletedProcess(
            args=["ssh-add"],
            returncode=0,
            stdout=(
                b"ssh-rsa AAAAOTHER other\n"
                b"ssh-ed25519 AAAATEST different-comment\n"
            ),
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            return_value=completed,
        ):
            runner._require_owner_agent_key(key)

    def test_remote_output_must_be_complete_allowlisted_lines(self) -> None:
        self.assertTrue(
            runner._remote_output_is_allowlisted(
                b"FRANK_COMMAND14_STATUS=pass\n"
            )
        )
        for invalid in (
            b"raw journal payload\n",
            b"FRANK_COMMAND14_STATUS=pass",
            b"FRANK_COMMAND14_STATUS=value_with_underscore\n",
            b"\xff\n",
        ):
            with self.subTest(invalid=invalid):
                self.assertFalse(
                    runner._remote_output_is_allowlisted(invalid)
                )

    def test_run_once_requires_allowlisted_bounded_remote_output(self) -> None:
        syntax = subprocess.CompletedProcess(
            args=["sh"],
            returncode=0,
            stdout=b"",
            stderr=b"",
        )
        remote = subprocess.CompletedProcess(
            args=["ssh"],
            returncode=1,
            stdout=b"FRANK_COMMAND14_STATUS=failed\n",
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            side_effect=(syntax, remote),
        ) as run:
            result = runner._run_once(b"archive")
        self.assertIs(result, remote)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args.kwargs["input"], b"archive")
        self.assertEqual(
            run.call_args.kwargs["timeout"],
            runner.SSH_TIMEOUT_SECONDS,
        )

        unfiltered = subprocess.CompletedProcess(
            args=["ssh"],
            returncode=1,
            stdout=b"private raw value\n",
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            side_effect=(syntax, unfiltered),
        ):
            with self.assertRaises(runner.Command14HostError):
                runner._run_once(b"archive")

    def test_host_success_requires_the_exact_remote_summary(self) -> None:
        lines = (
            b"FRANK_COMMAND14_STATUS=pass\n"
            b"FRANK_COMMAND14_LAST_STAGE=pass\n"
            b"FRANK_COMMAND14_FAILURE=none\n"
            b"FRANK_COMMAND14_STOP=pass\n"
            b"FRANK_COMMAND14_EVIDENCE=retained-bounded\n"
            b"FRANK_COMMAND14_OBSERVED_INACTIVE=yes\n"
            b"FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=0\n"
            b"FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none\n"
            b"FRANK_HOLD_HELPER_INVOKED=no\n"
            b"FRANK_COMMAND14_RECOVERY=power-off-required\n"
            b"FRANK_COMMAND14_CLEANUP=pass\n"
            b"FRANK_COMMAND14_STAGE_CLEANUP=pass\n"
        )
        result = subprocess.CompletedProcess(
            args=["ssh"],
            returncode=0,
            stdout=lines,
            stderr=b"",
        )
        self.assertTrue(runner._has_exact_success(result))
        result.stdout += b"FRANK_COMMAND14_STATUS=failed\n"
        self.assertFalse(runner._has_exact_success(result))

    def test_invalid_cli_fails_before_platform_access(self) -> None:
        output = io.StringIO()
        with mock.patch.object(
            runner,
            "_require_external_pin",
        ) as pin, mock.patch.object(
            runner,
            "_run_once",
        ) as run, contextlib.redirect_stderr(output):
            result = runner.main(["runner"])
        self.assertEqual(result, 64)
        self.assertIn(
            "FRANK_COMMAND14_HOST_REASON=invalid-arguments\n",
            output.getvalue(),
        )
        pin.assert_not_called()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
