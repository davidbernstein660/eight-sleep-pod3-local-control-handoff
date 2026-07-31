#!/usr/bin/env python3
"""Host-only tests for the fixed read-only Frank commissioning runner."""

from __future__ import annotations

import ast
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
RUNNER_PATH = (
    ROOT / "scripts" / "run_pod3_frank_read_only_commission_once.py"
)

SPEC = importlib.util.spec_from_file_location(
    "run_pod3_frank_read_only_commission_once",
    RUNNER_PATH,
)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


def completed(
    *,
    returncode: int = 0,
    stdout: bytes = b"",
    stderr: bytes = b"",
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(
        args=["command"],
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


class FrankReadOnlyCommissionRunnerTests(unittest.TestCase):
    def test_runner_parses_as_python39(self) -> None:
        ast.parse(
            RUNNER_PATH.read_text(encoding="utf-8"),
            filename=str(RUNNER_PATH),
            feature_version=(3, 9),
        )

    def test_every_public_pin_matches_a_direct_repository_file(self) -> None:
        self.assertEqual(len(runner.PINNED_ARTIFACTS), 10)
        self.assertEqual(
            {
                relative
                for relative in runner.PINNED_ARTIFACTS
                if relative.startswith("scripts/")
            },
            {
                "scripts/prepare_pod3_frank_runtime_once.py",
                "scripts/run_pod3_frank_read_only_service.py",
                "scripts/pod3_frank_local_control.py",
                "scripts/pod3_frank_unix_runtime.py",
                "scripts/initialize_pod3_frank_hardware_once.py",
                "scripts/hold_pod3_frank_frozen_reset_once.py",
            },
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

    def test_deployed_modules_avoid_unavailable_numeric_and_record_imports(
        self,
    ) -> None:
        forbidden = {"dataclasses", "decimal"}
        deployed_python = {
            relative
            for relative in runner.PINNED_ARTIFACTS
            if relative.startswith("scripts/") and relative.endswith(".py")
        }
        self.assertEqual(len(deployed_python), 6)
        for relative in sorted(deployed_python):
            path = ROOT / relative
            tree = ast.parse(
                path.read_text(encoding="utf-8"),
                filename=str(path),
                feature_version=(3, 9),
            )
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(
                        alias.name.partition(".")[0] for alias in node.names
                    )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.partition(".")[0])
            with self.subTest(relative=relative):
                self.assertTrue(
                    forbidden.isdisjoint(imported),
                    f"{relative} imports {sorted(forbidden & imported)}",
                )

        core_tree = ast.parse(
            (
                ROOT / "scripts" / "pod3_frank_local_control.py"
            ).read_text(encoding="utf-8"),
            feature_version=(3, 9),
        )
        future_names = {
            alias.name
            for node in ast.walk(core_tree)
            if isinstance(node, ast.ImportFrom)
            and node.module == "__future__"
            for alias in node.names
        }
        self.assertIn("annotations", future_names)

    def test_archive_inventory_ownership_modes_and_contents_are_exact(
        self,
    ) -> None:
        public = runner._load_public_artifacts()
        identities = {
            "private/deviceinfo/device-id": b"I" * 40,
            "private/deviceinfo/device-label": b"L" * 23,
        }
        archive_bytes = runner._build_archive(public, identities)
        with tarfile.open(
            fileobj=io.BytesIO(archive_bytes),
            mode="r:",
        ) as archive:
            members = archive.getmembers()
            self.assertEqual(
                [member.name for member in members],
                [
                    "scripts",
                    "systemd",
                    "private",
                    "private/deviceinfo",
                    *runner.PINNED_ARTIFACTS,
                    *runner.PRIVATE_FILES,
                ],
            )
            for member in members:
                self.assertEqual(member.uid, 0)
                self.assertEqual(member.gid, 0)
                self.assertEqual(member.mtime, 0)
                if member.isdir():
                    self.assertEqual(member.mode, 0o700)
                    continue
                self.assertTrue(member.isfile())
                if member.name in runner.PINNED_ARTIFACTS:
                    expected_mode = runner.PINNED_ARTIFACTS[
                        member.name
                    ][1]
                    expected_data = public[member.name]
                else:
                    expected_mode = 0o600
                    expected_data = identities[member.name]
                self.assertEqual(member.mode, expected_mode)
                extracted = archive.extractfile(member)
                assert extracted is not None
                self.assertEqual(extracted.read(), expected_data)

    def test_private_loader_requires_exact_direct_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary) / "private"
            deviceinfo = source / "deviceinfo"
            deviceinfo.mkdir(parents=True, mode=0o700)
            source.chmod(0o700)
            deviceinfo.chmod(0o700)
            device_id = deviceinfo / "device-id"
            device_label = deviceinfo / "device-label"
            device_id.write_bytes(b"I" * 40)
            device_label.write_bytes(b"L" * 23)
            device_id.chmod(0o600)
            device_label.chmod(0o600)

            loaded = runner._load_private_identities(
                source,
                expected_uid=device_id.stat().st_uid,
                expected_gid=device_id.stat().st_gid,
            )
            self.assertEqual(
                loaded,
                {
                    "private/deviceinfo/device-id": b"I" * 40,
                    "private/deviceinfo/device-label": b"L" * 23,
                },
            )

            device_label.chmod(0o640)
            with self.assertRaisesRegex(
                runner.FrankCommissionError,
                "metadata is not exact",
            ):
                runner._load_private_identities(
                    source,
                    expected_uid=device_id.stat().st_uid,
                    expected_gid=device_id.stat().st_gid,
                )

    def test_remote_transaction_parses_and_preserves_owner_state(self) -> None:
        text = runner._remote_source()
        syntax = subprocess.run(
            ["/bin/sh", "-n"],
            input=text.encode("ascii"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr.decode())
        self.assertLess(
            text.index("trap cleanup EXIT HUP INT TERM"),
            text.index('install -d -m 0700 "$STAGE"'),
        )
        self.assertIn(
            "OWNER_STATE=/etc/eight-local/owner-access-state",
            text,
        )
        self.assertIn(
            "\"600:0:0:regular file\"",
            text,
        )
        owner_lines = [
            line.strip()
            for line in text.splitlines()
            if "OWNER_STATE" in line
        ]
        self.assertEqual(
            owner_lines,
            [
                "OWNER_STATE=/etc/eight-local/owner-access-state",
                '[ ! -L "$OWNER_STATE" ]',
                (
                    "[ \"$(stat -c '%a:%u:%g:%F' \"$OWNER_STATE\")\" "
                    '= "600:0:0:regular file" ]'
                ),
                (
                    "[ \"$(stat -c '%a:%u:%g:%F' \"$OWNER_STATE\")\" "
                    '= "600:0:0:regular file" ]'
                ),
                (
                    '[ ! -e "/proc/$frank_pid/root$OWNER_STATE" ] \\'
                ),
                (
                    '[ ! -e "/proc/$bridge_pid/root$OWNER_STATE" ] \\'
                ),
            ],
        )
        for forbidden in (
            'cat "$OWNER_STATE"',
            'cmp "$OWNER_STATE"',
            'cmp -s "$OWNER_STATE"',
            'sha256sum "$OWNER_STATE"',
            'cp "$OWNER_STATE"',
            'install "$OWNER_STATE"',
            'unlink "$OWNER_STATE"',
        ):
            self.assertNotIn(forbidden, text)
        self.assertIn("FRANK_OWNER_ACCESS_STATE_READ=no", text)

    def test_only_four_custom_units_start_and_no_actuator_surface_runs(
        self,
    ) -> None:
        text = runner._remote_source()
        self.assertEqual(text.count("systemctl start"), 1)
        start = text[
            text.index("if ! systemctl start"):
            text.index("\nthen", text.index("if ! systemctl start"))
        ]
        self.assertEqual(
            {
                line.strip().rstrip(" \\")
                for line in start.splitlines()[1:]
            },
            {
                "eight-local-frank-runtime.service",
                "eight-local-frank-hardware.service",
                "eight-local-frank-bridge.service",
                "eight-local-frank.service",
            },
        )
        self.assertNotIn("systemctl start frank.service", text)
        self.assertNotIn("systemctl start capybara.service", text)
        for command in (
            "bounded_prime_plan",
            "prime_start_request",
            "prime_stop_request",
            "temperature_request",
            "duration_request",
            "13\\n\\n",
            "18\\n\\n",
        ):
            self.assertNotIn(command, text)

    def test_reset_hold_helper_is_installed_but_never_invoked(self) -> None:
        text = runner._remote_source()
        self.assertIn(
            "scripts/hold_pod3_frank_frozen_reset_once.py",
            runner.PINNED_ARTIFACTS,
        )
        self.assertIn(
            "FRANK_HOLD_HELPER_INVOKED=no",
            text,
        )
        self.assertNotIn(
            "python3 -B "
            "/opt/eight-local/frank/"
            "hold_pod3_frank_frozen_reset_once.py",
            text,
        )
        for unit in (
            "eight-local-frank-runtime.service",
            "eight-local-frank-hardware.service",
            "eight-local-frank-bridge.service",
            "eight-local-frank.service",
        ):
            self.assertNotIn(
                "hold_pod3_frank_frozen_reset_once.py",
                (ROOT / "systemd" / unit).read_text(encoding="utf-8"),
            )

    def test_failure_journal_covers_all_four_custom_units(self) -> None:
        text = runner._remote_source()
        start = text.index("full_journal() {")
        end = text.index("\n}\n\nunit_evidence", start)
        function = text[start:end]
        self.assertEqual(function.count("journalctl"), 2)
        for unit in (
            "eight-local-frank-runtime.service",
            "eight-local-frank-hardware.service",
            "eight-local-frank-bridge.service",
            "eight-local-frank.service",
        ):
            self.assertEqual(function.count("-u {}".format(unit)), 2)
        self.assertIn('--since "$START_TIME"', function)
        self.assertIn("--output=short-precise", function)

    def test_three_units_hide_entire_etc_tree_runtime_retains_source(
        self,
    ) -> None:
        systemd = ROOT / "systemd"
        for name in (
            "eight-local-frank-hardware.service",
            "eight-local-frank-bridge.service",
            "eight-local-frank.service",
        ):
            text = (systemd / name).read_text(encoding="utf-8")
            self.assertIn(
                "\nInaccessiblePaths=/etc/eight-local\n",
                text,
            )
            self.assertNotIn(
                "\nInaccessiblePaths=/etc/eight-local/private\n",
                text,
            )
        runtime = (
            systemd / "eight-local-frank-runtime.service"
        ).read_text(encoding="utf-8")
        self.assertNotIn(
            "\nInaccessiblePaths=/etc/eight-local\n",
            runtime,
        )
        self.assertIn(
            "\nReadOnlyPaths=/etc/eight-local/private/deviceinfo\n",
            runtime,
        )

    def test_failure_or_signal_after_activation_stops_before_cleanup(
        self,
    ) -> None:
        text = runner._remote_source()
        cleanup_start = text.index("cleanup() {")
        cleanup_end = text.index("\n}\n\nfull_journal", cleanup_start)
        cleanup = text[cleanup_start:cleanup_end]
        self.assertIn(
            '[ "$COMMISSION_SUCCEEDED" -eq 0 ]',
            cleanup,
        )
        self.assertLess(
            cleanup.index("stop_custom || true"),
            cleanup.index(
                'remove_file "$STAGE/scripts/'
                'prepare_pod3_frank_runtime_once.py"'
            ),
        )
        self.assertIn(
            "FRANK_COMMISSION_STOP=failed-power-off-required",
            text,
        )
        self.assertIn(
            "FRANK_COMMISSION_RECOVERY=power-off-before-recovery",
            text,
        )
        self.assertIn("FRANK_COMMISSION_STOP=pass", text)
        self.assertLess(
            text.index("full_journal\nCOMMISSION_SUCCEEDED=1"),
            len(text),
        )

    def test_success_requires_status_privacy_journal_and_cleanup(self) -> None:
        stdout = b"".join(
            (
                b"FRANK_COMMISSION_STATUS=pass\n",
                b"FRANK_HOLD_HELPER_INVOKED=no\n",
                b"FRANK_OWNER_ACCESS_STATE_READ=no\n",
                b"FRANK_I2C_DESCRIPTOR_COUNT=0\n",
                b"FIRST_COMMAND14_STATUS_BEGIN\n",
                b'{"available":true}\n',
                b"FIRST_COMMAND14_STATUS_END\n",
                b"FRANK_JOURNAL_BEGIN\n",
                b"FRANK_JOURNAL_END\n",
                b"FRANK_STAGE_CLEANUP=pass\n",
            )
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            side_effect=[
                completed(),
                completed(stdout=stdout),
            ],
        ) as run:
            actual, stderr = runner._run_once(
                b"archive",
                (b"I" * 40, b"L" * 23),
            )
        self.assertEqual(actual, stdout)
        self.assertEqual(stderr, b"")
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[1].kwargs["input"], b"archive")
        self.assertEqual(
            run.call_args_list[1].kwargs["timeout"],
            runner.SSH_TIMEOUT_SECONDS,
        )

        with mock.patch.object(
            runner.subprocess,
            "run",
            side_effect=[
                completed(),
                completed(stdout=stdout.replace(
                    b"FRANK_OWNER_ACCESS_STATE_READ=no\n",
                    b"",
                )),
            ],
        ):
            with self.assertRaisesRegex(
                runner.FrankCommissionRemoteError,
                "incomplete success evidence",
            ):
                runner._run_once(
                    b"archive",
                    (b"I" * 40, b"L" * 23),
                )

    def test_remote_diagnostics_redact_identity_and_escape_controls(
        self,
    ) -> None:
        identity = b"S" * 23
        text, count = runner._redact_and_escape(
            b"before:" + identity + b":after\x1b\n",
            (identity,),
        )
        self.assertEqual(count, 1)
        self.assertNotIn(identity.decode("ascii"), text)
        self.assertIn("<redacted-device-identity-1>", text)
        self.assertIn("\\x1b", text)

    def test_invalid_cli_rejects_before_platform_access(self) -> None:
        with mock.patch.object(
            runner,
            "_read_external_pin",
        ) as read_pin, mock.patch.object(
            runner,
            "_load_private_identities",
        ) as load_private, mock.patch.object(
            runner,
            "_run_once",
        ) as run_once:
            self.assertEqual(runner.main(["runner"]), 64)
        read_pin.assert_not_called()
        load_private.assert_not_called()
        run_once.assert_not_called()

    def test_exact_token_is_explicitly_retired_before_platform_access(
        self,
    ) -> None:
        with mock.patch.object(
            runner,
            "_read_external_pin",
        ) as read_pin, mock.patch.object(
            runner,
            "_load_private_identities",
        ) as load_private, mock.patch.object(
            runner,
            "_run_once",
        ) as run_once:
            self.assertEqual(
                runner.main(["runner", runner.EXECUTE_TOKEN]),
                1,
            )
        read_pin.assert_not_called()
        load_private.assert_not_called()
        run_once.assert_not_called()


if __name__ == "__main__":
    unittest.main()
