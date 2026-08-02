#!/usr/bin/env python3
"""Host-only tests for the fixed control update host wrapper."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import pathlib
import subprocess
import sys
import tarfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runner = load(
    "run_pod3_frank_control_update_once",
    "run_pod3_frank_control_update_once.py",
)


class UpdateWrapperTests(unittest.TestCase):
    def test_transaction_and_boundary_pins_match(self) -> None:
        transaction, module = runner._load_reviewed_transaction()
        self.assertEqual(
            hashlib.sha256(transaction).hexdigest(),
            runner.TRANSACTION_SHA256,
        )
        self.assertEqual(module.EXECUTE_TOKEN, runner.EXECUTE_TOKEN)
        boundary = (
            SCRIPTS / "run_pod3_frank_installed_command14_once.py"
        ).read_bytes()
        self.assertEqual(
            hashlib.sha256(boundary).hexdigest(),
            runner.SSH_BOUNDARY_SOURCE_SHA256,
        )

    def test_archive_is_deterministic_and_contains_exact_payload(
        self,
    ) -> None:
        transaction, module = runner._load_reviewed_transaction()
        first, names_one = runner._build_archive(transaction, module)
        second, names_two = runner._build_archive(transaction, module)
        self.assertEqual(first, second)
        self.assertEqual(names_one, names_two)
        self.assertEqual(set(names_one), set(module.ARTIFACTS))
        with tarfile.open(fileobj=io.BytesIO(first)) as archive:
            members = archive.getmembers()
        names = {member.name for member in members}
        self.assertIn(runner.TRANSACTION_MEMBER, names)
        self.assertIn("payload", names)
        self.assertEqual(len(names), len(module.ARTIFACTS) + 2)
        for member in members:
            if member.name == "payload":
                self.assertTrue(member.isdir())
                self.assertEqual(member.mode, 0o700)
                continue
            self.assertTrue(member.isreg())
            self.assertEqual(member.mode, 0o600)
        self.assertLessEqual(len(first), runner.MAX_ARCHIVE_BYTES)

    def test_bootstrap_is_valid_shell_and_pins_the_transaction(self) -> None:
        transaction, module = runner._load_reviewed_transaction()
        _archive, payload_names = runner._build_archive(transaction, module)
        bootstrap = runner._bootstrap_source(payload_names)
        syntax = subprocess.run(
            ["/bin/sh", "-n"],
            input=bootstrap.encode("ascii"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0)
        self.assertIn(runner.TRANSACTION_SHA256, bootstrap)
        self.assertIn(runner.EXECUTE_TOKEN, bootstrap)
        self.assertIn("-eq {} ]".format(len(payload_names)), bootstrap)

    def test_remote_output_allowlist_is_closed(self) -> None:
        _transaction, module = runner._load_reviewed_transaction()
        valid = (
            b"FRANK_CONTROL_UPDATE_STATUS=pass\n"
            b"FRANK_CONTROL_UPDATE_PRIME=pass\n"
            b"FRANK_CONTROL_UPDATE_FAILURE=none\n"
            b"FRANK_CONTROL_UPDATE_RECOVERY=power-off-required\n"
            b"FRANK_CONTROL_UPDATE_STAGE_CLEANUP=pass\n"
        )
        self.assertTrue(
            runner._remote_output_is_allowlisted(valid, module)
        )
        failure = (
            b"FRANK_CONTROL_UPDATE_FAILURE="
            b"prime-start-native-prime-start-timeout\n"
        )
        self.assertTrue(
            runner._remote_output_is_allowlisted(failure, module)
        )
        for invalid in (
            b"raw response bytes\n",
            b"FRANK_CONTROL_UPDATE_STATUS=PASS\n",
            b"FRANK_CONTROL_UPDATE_STATUS=pass",
            b"FRANK_CONTROL_UPDATE_UNKNOWN=pass\n",
            b"FRANK_CONTROL_UPDATE_FAILURE=some-new-reason\n",
        ):
            with self.subTest(invalid=invalid):
                self.assertFalse(
                    runner._remote_output_is_allowlisted(invalid, module)
                )

    def test_wrapper_never_stages_broker_credentials(self) -> None:
        source = (
            SCRIPTS / "run_pod3_frank_control_update_once.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "credentials.json",
            "config.json",
            "password",
            "Downloads",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
