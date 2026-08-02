#!/usr/bin/env python3
"""Host-only tests for the fixed control update transaction."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import pathlib
import sys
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


update = load(
    "update_pod3_frank_control_once",
    "update_pod3_frank_control_once.py",
)


class UpdateInventoryTests(unittest.TestCase):
    def test_artifact_inventory_hashes_every_deployed_source(self) -> None:
        self.assertEqual(len(update.ARTIFACTS), 13)
        for basename, (expected, destination, mode) in sorted(
            update.ARTIFACTS.items()
        ):
            with self.subTest(basename=basename):
                source = (
                    ROOT / "systemd" / basename
                    if basename.endswith(".service")
                    else SCRIPTS / basename
                )
                self.assertEqual(
                    hashlib.sha256(source.read_bytes()).hexdigest(),
                    expected,
                )
                if basename.endswith(".service"):
                    self.assertEqual(
                        destination,
                        update.UNIT_DIR / basename,
                    )
                    self.assertEqual(mode, 0o644)
                    continue
                self.assertEqual(destination, update.APP / basename)
                self.assertEqual(mode, 0o755)

    def test_every_replaced_artifact_has_a_reviewed_baseline(self) -> None:
        new_files = {update.APP / "probe_pod3_frank_prime_once.py"}
        for _basename, (_expected, destination, _mode) in sorted(
            update.ARTIFACTS.items()
        ):
            with self.subTest(destination=str(destination)):
                if destination in new_files:
                    self.assertNotIn(destination, update.BASELINES)
                    continue
                baselines = update.BASELINES[destination]
                self.assertTrue(baselines)
                for value in baselines:
                    self.assertRegex(value, r"^[0-9a-f]{64}$")

    def test_transaction_performs_no_actuation_and_verifies_idle(
        self,
    ) -> None:
        source = (
            SCRIPTS / "update_pod3_frank_control_once.py"
        ).read_text(encoding="utf-8")
        self.assertIn("verify-not-idle", update.FAILURE_REASONS)
        for forbidden in ("ControlRequest", "probe_pod3_frank_prime"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden + "(", source)
        self.assertNotIn("_probe_prime", source)

    def test_transaction_never_touches_boot_enablement_or_markers(
        self,
    ) -> None:
        source = (
            SCRIPTS / "update_pod3_frank_control_once.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "os.symlink",
            '"enable"',
            '"disable"',
            '"mask"',
            '"unmask"',
            "unlink(CONTROL_MARKER",
            "unlink(ESTOP_MARKER",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_target_sources_parse_as_python39_and_defer_annotations(
        self,
    ) -> None:
        for filename in (
            "update_pod3_frank_control_once.py",
            "run_pod3_frank_control_update_once.py",
            "probe_pod3_frank_prime_once.py",
        ):
            with self.subTest(filename=filename):
                text = (SCRIPTS / filename).read_text(encoding="utf-8")
                ast.parse(text, filename=filename, feature_version=(3, 9))
                self.assertIn("from __future__ import annotations", text)


if __name__ == "__main__":
    unittest.main()
