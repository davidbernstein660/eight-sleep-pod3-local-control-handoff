#!/usr/bin/env python3
"""Executable checks for the fail-closed Frank systemd verifier."""

from __future__ import annotations

import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
VERIFY = ROOT / "tests" / "verify_pod3_frank_systemd.sh"
FIXTURE = ROOT / "tests" / "fixtures" / "systemd-247-base"
PACKAGE_SHA256 = (
    "b7e42c41fdceadb25e847c04a48dc5b9"
    "ffbf4a50499713efffa4ed6e5fe84004"
)


class FrankSystemdVerifierTests(unittest.TestCase):
    def run_verifier(self, *args: pathlib.Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [str(VERIFY), *(str(arg) for arg in args)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=30,
        )

    def test_pinned_fixture_has_exact_generic_target_scope(self) -> None:
        source = (FIXTURE / "SOURCE.md").read_text(encoding="utf-8")
        self.assertIn(PACKAGE_SHA256, source)
        targets = list((FIXTURE / "lib/systemd/system").glob("*.target"))
        regular = [path for path in targets if not path.is_symlink()]
        aliases = [path for path in targets if path.is_symlink()]
        self.assertEqual(len(regular), 57)
        self.assertEqual(len(aliases), 9)
        for alias in aliases:
            with self.subTest(alias=alias.name):
                target = alias.parent / os.readlink(alias)
                self.assertTrue(target.is_file())
        combined = "\n".join(
            path.read_text(encoding="utf-8")
            for path in regular
        ).lower()
        for forbidden in (
            "eight sleep",
            "eight-local",
            "frankenfirmware",
            "pod3",
        ):
            self.assertNotIn(forbidden, combined)

    def test_default_pinned_fixture_verifies_without_skip(self) -> None:
        result = self.run_verifier()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS:", result.stdout)
        self.assertNotIn("SKIP", result.stdout)

    def test_missing_fixture_fails_with_distinct_nonzero_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            missing = pathlib.Path(temporary) / "absent"
            result = self.run_verifier(missing)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("TEST FAILURE:", result.stdout)
        self.assertIn("is unavailable", result.stdout)
        self.assertNotIn("SKIP", result.stdout)


if __name__ == "__main__":
    unittest.main()
