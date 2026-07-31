#!/usr/bin/env python3
"""Host-only tests for the fixed Frank namespace transaction runner."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import io
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "scripts" / "run_pod3_frank_namespace_probe_once.py"
TRANSACTION_PATH = (
    ROOT / "scripts" / "pod3_frank_namespace_transaction.sh"
)

SPEC = importlib.util.spec_from_file_location(
    "run_pod3_frank_namespace_probe_once",
    RUNNER_PATH,
)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


class FrankNamespaceRunnerTests(unittest.TestCase):
    def test_runner_parses_as_python39(self) -> None:
        ast.parse(
            RUNNER_PATH.read_text(encoding="utf-8"),
            filename=str(RUNNER_PATH),
            feature_version=(3, 9),
        )

    def test_every_payload_pin_matches_a_direct_repository_file(self) -> None:
        self.assertEqual(len(runner.PINNED_ARTIFACTS), 3)
        self.assertIn(
            "scripts/pod3_frank_namespace_transaction.sh",
            runner.PINNED_ARTIFACTS,
        )
        for relative, (expected_hash, _) in (
            runner.PINNED_ARTIFACTS.items()
        ):
            path = ROOT / relative
            self.assertTrue(path.is_file())
            self.assertFalse(path.is_symlink())
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(),
                expected_hash,
            )

    def test_direct_pin_is_not_checkout_umask_dependent(self) -> None:
        content = b"hash-pinned artifact\n"
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "artifact"
            path.write_bytes(content)
            path.chmod(0o775)
            self.assertEqual(
                runner._read_direct_pinned_file(
                    path,
                    expected_sha256=hashlib.sha256(content).hexdigest(),
                ),
                content,
            )

    def test_archive_has_only_the_three_pinned_regular_files(self) -> None:
        artifacts = runner._load_artifacts()
        archive_bytes = runner._build_archive(artifacts)
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:") as tar:
            members = tar.getmembers()
            self.assertEqual(
                [member.name for member in members],
                list(runner.PINNED_ARTIFACTS),
            )
            for member in members:
                expected_mode = runner.PINNED_ARTIFACTS[member.name][1]
                self.assertTrue(member.isfile())
                self.assertEqual(member.uid, 0)
                self.assertEqual(member.gid, 0)
                self.assertEqual(member.mode, expected_mode)
                extracted = tar.extractfile(member)
                assert extracted is not None
                self.assertEqual(extracted.read(), artifacts[member.name])

    def test_bootstrap_owns_upload_cleanup_and_verifies_before_run(self) -> None:
        text = runner._bootstrap_source()
        self.assertLess(text.index("trap bootstrap_cleanup"), text.index("tar -xf"))
        self.assertLess(text.index("sha256sum -c"), text.index("/bin/sh '"))
        self.assertIn('[ ! -e "$STAGE" ]', text)
        self.assertIn('[ ! -L "$STAGE" ]', text)
        self.assertNotIn("rm ", text)
        self.assertNotIn("systemctl", text)
        self.assertEqual(
            text.count(
                "/bin/sh "
                "'/run/eight-local-namespace-probe/scripts/"
                "pod3_frank_namespace_transaction.sh'"
            ),
            1,
        )
        syntax = subprocess.run(
            ["/bin/sh", "-n"],
            input=text.encode("ascii"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr.decode())

    def test_ssh_argv_has_one_destination_and_one_remote_command(self) -> None:
        bootstrap = runner._bootstrap_source()
        argv = runner._ssh_argv(bootstrap)
        self.assertEqual(argv.count(runner.SSH_DESTINATION), 1)
        destination_index = argv.index(runner.SSH_DESTINATION)
        self.assertEqual(destination_index, len(argv) - 2)
        self.assertTrue(argv[-1].startswith("sudo -n /bin/sh -c "))
        self.assertNotIn(runner.SSH_DESTINATION, argv[-1])
        self.assertIn("ClearAllForwardings=yes", argv)
        self.assertIn("ForwardAgent=no", argv)
        self.assertIn("StrictHostKeyChecking=yes", argv)

    def test_invalid_cli_rejects_before_any_platform_access(self) -> None:
        with mock.patch.object(
            runner,
            "_read_external_pin",
        ) as read_pin, mock.patch.object(
            runner,
            "_run_once",
        ) as run_once:
            self.assertEqual(runner.main(["runner"]), 64)
        read_pin.assert_not_called()
        run_once.assert_not_called()

    def test_remote_success_requires_transaction_probe_and_cleanup(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["ssh"],
            returncode=0,
            stdout=(
                b"FNSP_TRANSACTION_STATUS=pass\n"
                b"FNSP_STATUS=pass\n"
                b"FNSP_LAST_STAGE=complete\n"
                b"FNSP_TRANSACTION_CLEANUP=pass\n"
            ),
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            return_value=completed,
        ) as run:
            stdout, stderr = runner._run_once(b"archive")
        self.assertEqual(stdout, completed.stdout)
        self.assertEqual(stderr, b"")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.kwargs["input"], b"archive")
        self.assertEqual(
            run.call_args.kwargs["timeout"],
            runner.SSH_TIMEOUT_SECONDS,
        )

        incomplete = subprocess.CompletedProcess(
            args=["ssh"],
            returncode=0,
            stdout=(
                b"FNSP_TRANSACTION_STATUS=pass\n"
                b"FNSP_STATUS=pass\n"
            ),
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            return_value=incomplete,
        ):
            with self.assertRaisesRegex(
                runner.FrankNamespaceRunnerError,
                "incomplete evidence",
            ):
                runner._run_once(b"archive")

    def test_failed_remote_return_preserves_bounded_streams(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["ssh"],
            returncode=1,
            stdout=(
                b"FNSP_LAST_STAGE=target-state\n"
                b"FNSP_TRANSACTION_CLEANUP=pass\n"
            ),
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            return_value=completed,
        ):
            with self.assertRaises(
                runner.FrankNamespaceRemoteError,
            ) as captured:
                runner._run_once(b"archive")
        self.assertEqual(captured.exception.returncode, 1)
        self.assertEqual(captured.exception.stdout, completed.stdout)
        self.assertEqual(captured.exception.stderr, b"")
        self.assertIn(
            b"FNSP_LAST_STAGE=target-state\n",
            captured.exception.stdout,
        )

    def test_remote_diagnostics_are_delimited_and_control_safe(self) -> None:
        error = runner.FrankNamespaceRemoteError(
            "failed",
            returncode=1,
            stdout=b"FNSP_LAST_STAGE=target-state\n",
            stderr=b"\x1b[31munsafe",
        )
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            runner._emit_remote_diagnostics(error)
        text = output.getvalue()
        self.assertIn("FNSP_RUNNER_REMOTE_RETURN_CODE=1", text)
        self.assertIn("FNSP_LAST_STAGE=target-state", text)
        self.assertIn("FNSP_RUNNER_REMOTE_STDOUT_BEGIN", text)
        self.assertIn("FNSP_RUNNER_REMOTE_STDOUT_END", text)
        self.assertIn("FNSP_RUNNER_REMOTE_STDERR_BEGIN", text)
        self.assertIn("<withheld-control-bytes sha256=", text)
        self.assertNotIn("\x1b", text)

    def test_timeout_demands_power_cycle(self) -> None:
        with mock.patch.object(
            runner.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(["ssh"], 120),
        ):
            with self.assertRaisesRegex(
                runner.FrankNamespaceRunnerError,
                "power-cycle",
            ):
                runner._run_once(b"archive")

    def test_remote_transaction_is_single_unit_and_fail_closed(self) -> None:
        text = TRANSACTION_PATH.read_text(encoding="utf-8")
        self.assertIn(
            'findmnt -n -o SOURCE,TARGET /)" = "/dev/mmcblk2p1 /"',
            text,
        )
        self.assertEqual(text.count('systemctl start "$PROBE_NAME"'), 1)
        self.assertNotIn("systemctl start eight-local-frank", text)
        self.assertNotIn("frankenfirmware &", text)
        self.assertNotIn("systemd-analyze", text)
        self.assertNotIn("FAKE_ROOT", text)
        self.assertNotIn("eight-local-frank-runtime.service", text)
        self.assertNotIn("eight-local-frank-bridge.service", text)
        self.assertNotIn("eight-local-frank-hardware.service", text)
        self.assertNotIn("eight-local-frank.service", text)
        self.assertNotIn("rm ", text)
        self.assertIn("unlink", text)
        self.assertIn("rmdir", text)
        self.assertEqual(text.count("require_zero_control_processes"), 3)
        self.assertIn(
            "FNSP_TRANSACTION_CLEANUP=failed-power-cycle-required",
            text,
        )

    def test_remote_transaction_reports_exact_last_stage_order(self) -> None:
        text = TRANSACTION_PATH.read_text(encoding="utf-8")
        stages = [
            line[len("stage='"):-1]
            for line in text.splitlines()
            if line.startswith("stage='") and line.endswith("'")
        ]
        self.assertEqual(
            stages,
            [
                "preflight",
                "stage-inventory",
                "target-state",
                "control-scan-pre",
                "runtime-inputs",
                "probe-start",
                "evidence",
                "control-scan-post",
                "complete",
            ],
        )
        cleanup_start = text.index("cleanup() {")
        cleanup_end = text.index("\n}\n\ntrap cleanup", cleanup_start)
        cleanup = text[cleanup_start:cleanup_end]
        marker = "printf 'FNSP_LAST_STAGE=%s\\n' \"$stage\""
        self.assertEqual(text.count(marker), 1)
        self.assertIn(marker, cleanup)
        self.assertLess(
            cleanup.index(marker),
            cleanup.index("systemctl stop"),
        )
        evidence_dump = "sed -n '1,40p' \"$STAGE/stdout.txt\" >&2"
        self.assertEqual(text.count(evidence_dump), 1)
        self.assertIn(evidence_dump, cleanup)
        self.assertLess(
            cleanup.index(evidence_dump),
            cleanup.index("systemctl stop"),
        )


if __name__ == "__main__":
    unittest.main()
