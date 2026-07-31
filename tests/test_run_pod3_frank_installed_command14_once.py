#!/usr/bin/env python3
"""Host-only checks for the installed command-14 commissioning transaction."""

from __future__ import annotations

import hashlib
import pathlib
import subprocess
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_pod3_frank_installed_command14_once.sh"
CORE = ROOT / "scripts" / "pod3_frank_local_control.py"


class InstalledCommand14TransactionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_text(encoding="ascii")

    def test_shell_syntax_and_exact_token_gate(self) -> None:
        result = subprocess.run(
            ["/bin/sh", "-n", str(SCRIPT)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertIn(
            '--execute-one-reviewed-installed-command14',
            self.text,
        )
        self.assertLess(
            self.text.index('[ "$#" -eq 1 ]'),
            self.text.index("trap finish EXIT HUP INT TERM"),
        )

    def test_new_core_is_exactly_pinned_and_is_the_only_app_install(
        self,
    ) -> None:
        digest = hashlib.sha256(CORE.read_bytes()).hexdigest()
        self.assertEqual(
            digest,
            "ad16e33bbae71f959bafd4230d484e01edb3822b3321b1dd8ae7d3bc0e343df7",
        )
        self.assertEqual(self.text.count(digest), 2)
        app_installs = [
            line.strip()
            for line in self.text.splitlines()
            if '"$APP/' in line and line.lstrip().startswith('"$CORE_CANDIDATE"')
        ]
        self.assertEqual(
            app_installs,
            ['"$CORE_CANDIDATE" "$APP/pod3_frank_local_control.py"'],
        )
        self.assertNotIn(
            "aa0bf275a9ed64015fafadcde108f331e3fdc55d40bae4dd6f7d49c103839194",
            self.text,
        )

    def test_nine_retained_artifacts_are_hash_checked(self) -> None:
        start = self.text.index("sha256sum -c <<'HASHES'")
        end = self.text.index("\nHASHES", start)
        hashes = [
            line
            for line in self.text[start:end].splitlines()
            if "  /" in line
        ]
        self.assertEqual(len(hashes), 9)
        self.assertEqual(
            sum("/opt/eight-local/frank/" in line for line in hashes),
            5,
        )
        self.assertEqual(
            sum("/etc/systemd/system/" in line for line in hashes),
            4,
        )
        self.assertNotIn("pod3_frank_local_control.py", "\n".join(hashes))

    def test_start_surface_is_exactly_the_four_command14_units(self) -> None:
        self.assertEqual(self.text.count("systemctl start"), 1)
        start = self.text.index('systemctl start "$RUNTIME"')
        command = self.text[start:self.text.index("\n", start)]
        self.assertEqual(
            command,
            'systemctl start "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK" \\',
        )
        for forbidden in (
            "prime_start_request",
            "prime_stop_request",
            "bounded_prime",
            "set_side_level",
            "side_level_plan",
            "duration_request",
            "level_request",
        ):
            self.assertNotIn(forbidden, self.text)

    def test_first_status_must_be_available_and_fully_inactive(self) -> None:
        for required in (
            '\'"available":true\'',
            '\'"priming":false\'',
            '\'"seconds_remaining_left":0\'',
            '\'"seconds_remaining_right":0\'',
        ):
            self.assertIn(required, self.text)
        self.assertIn("FIRST_COMMAND14_STATUS_BEGIN", self.text)
        self.assertIn("FIRST_COMMAND14_STATUS_END", self.text)

    def test_runtime_boundary_checks_i2c_and_private_state(self) -> None:
        self.assertIn(
            '[ "$target" != /dev/i2c-1 ] '
            '|| i2c_count=$((i2c_count + 1))',
            self.text,
        )
        self.assertIn('[ "$i2c_count" -eq 0 ]', self.text)
        self.assertEqual(
            self.text.count('[ ! -e "/proc/$'),
            2,
        )
        self.assertIn("FRANK_HOLD_HELPER_INVOKED=no", self.text)
        self.assertNotIn(
            "/opt/eight-local/frank/hold_pod3_frank_frozen_reset_once.py "
            "--",
            self.text,
        )

    def test_helper_owned_preconditions_are_not_duplicated(self) -> None:
        for forbidden in (
            "device-id",
            "device-label",
            "UnitFileState",
            "Eight.Capybara",
            "unexpected-frank-process",
            "unexpected-capybara-process",
        ):
            self.assertNotIn(forbidden, self.text)

    def test_failure_stops_units_removes_marker_and_requires_power_cycle(
        self,
    ) -> None:
        self.assertIn(
            'if [ "$ACTIVATION_ARMED" -eq 1 ] '
            '&& [ "$SUCCEEDED" -eq 0 ]; then',
            self.text,
        )
        self.assertIn(
            'systemctl stop "$FRANK" "$BRIDGE" "$HARDWARE" "$RUNTIME"',
            self.text,
        )
        self.assertIn('unlink "$MARKER"', self.text)
        self.assertIn(
            "FRANK_COMMAND14_RECOVERY=power-off-before-retry",
            self.text,
        )
        self.assertIn(
            "FRANK_COMMAND14_CLEANUP=failed-power-off-required",
            self.text,
        )

    def test_success_is_explicit_and_leaves_services_active(self) -> None:
        success = self.text.index(
            "FRANK_COMMAND14_STATUS=pass-services-left-active"
        )
        self.assertLess(success, self.text.index("SUCCEEDED=1", success))
        finish_start = self.text.index("finish() {")
        finish_end = self.text.index("\n}\n\nfail()", finish_start)
        finish = self.text[finish_start:finish_end]
        self.assertIn('[ "$SUCCEEDED" -eq 0 ]', finish)
        self.assertNotIn('if [ "$SUCCEEDED" -eq 1 ]', finish)


if __name__ == "__main__":
    unittest.main()
