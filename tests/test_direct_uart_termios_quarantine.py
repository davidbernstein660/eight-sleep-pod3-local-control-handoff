#!/usr/bin/env python3
"""Executable architecture boundary for manual-termios UART paths."""

import pathlib
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]

REPAIRED_PATHS = (
    "scripts/capture_pod3_frozen_passive.py",
    "scripts/capture_pod3_frozen_application_passive.py",
)

QUARANTINED_PATHS = (
    "scripts/ping_pod3_frozen_mode_once.py",
    "scripts/jump_pod3_frozen_to_firmware_once.py",
    "scripts/disable_pod3_thermal_both_once.py",
    "scripts/query_pod3_frozen_temperatures_once.py",
    "scripts/prime_pod3_frozen_bounded_once.py",
    "scripts/pod3_telemetry_platform.py",
)

DIRECT_HELPER_REFUSALS = {
    "scripts/ping_pod3_frozen_mode_once.py": (
        "This source does not authorize a live run."
    ),
    "scripts/jump_pod3_frozen_to_firmware_once.py": (
        "This source does not authorize a live run."
    ),
    "scripts/disable_pod3_thermal_both_once.py": (
        "This source does not authorize a live run."
    ),
    "scripts/query_pod3_frozen_temperatures_once.py": (
        "This source does not authorize a live run."
    ),
    "scripts/prime_pod3_frozen_bounded_once.py": (
        "This source does not itself authorize a live run."
    ),
}

CANONICAL_BOUNDARY_DOCUMENTS = (
    "START_HERE.md",
    "NEXT_PHYSICAL_STEPS.md",
    "docs/frank-local-control-plan.md",
)


class DirectUartTermiosQuarantineTests(unittest.TestCase):
    def test_every_manual_termios_path_is_repaired_or_quarantined(self):
        discovered = {
            str(path.relative_to(REPO_ROOT))
            for path in (REPO_ROOT / "scripts").glob("*.py")
            if "termios.tcsetattr(" in path.read_text(encoding="utf-8")
        }
        self.assertEqual(
            discovered,
            set(REPAIRED_PATHS) | set(QUARANTINED_PATHS),
        )

    def test_direct_helpers_retain_source_level_live_refusals(self):
        for relative, expected in DIRECT_HELPER_REFUSALS.items():
            text = " ".join(
                (REPO_ROOT / relative).read_text(encoding="utf-8").split()
            )
            with self.subTest(path=relative):
                self.assertIn(expected, text)

    def test_superseded_telemetry_path_remains_source_disabled(self):
        platform = (
            REPO_ROOT / "scripts/pod3_telemetry_platform.py"
        ).read_text(encoding="utf-8")
        runtime = (
            REPO_ROOT / "scripts/pod3_telemetry_runtime.py"
        ).read_text(encoding="utf-8")
        self.assertIn("SERVICE_UID = None", platform)
        self.assertIn("SERVICE_GID = None", platform)
        self.assertIn("RUNTIME_DEPLOYMENT_APPROVED = False", runtime)
        self.assertIn(
            'raise TelemetryRuntimeError(\n'
            '            "runtime deployment is not source-approved"\n'
            "        )",
            runtime,
        )

    def test_active_frank_artifacts_do_not_reference_quarantined_paths(self):
        active_artifacts = sorted(
            set(REPO_ROOT.glob("scripts/*pod3_frank*"))
            | set(REPO_ROOT.glob("systemd/eight-local-frank*"))
        )
        self.assertTrue(active_artifacts)
        forbidden_names = {
            pathlib.Path(relative).name for relative in QUARANTINED_PATHS
        }
        forbidden_stems = {
            pathlib.Path(relative).stem for relative in QUARANTINED_PATHS
        }
        for artifact in active_artifacts:
            if not artifact.is_file():
                continue
            text = artifact.read_text(encoding="utf-8")
            for forbidden in forbidden_names | forbidden_stems:
                with self.subTest(
                    artifact=str(artifact.relative_to(REPO_ROOT)),
                    forbidden=forbidden,
                ):
                    self.assertNotIn(forbidden, text)

    def test_canonical_documents_name_every_quarantined_path(self):
        canonical = "\n".join(
            (REPO_ROOT / relative).read_text(encoding="utf-8")
            for relative in CANONICAL_BOUNDARY_DOCUMENTS
        )
        for relative in QUARANTINED_PATHS:
            with self.subTest(path=relative):
                self.assertIn(relative, canonical)


if __name__ == "__main__":
    unittest.main(verbosity=2)
