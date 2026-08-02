#!/usr/bin/env python3
"""Fault-oriented tests for the one-boot Frank commissioning transaction."""

from __future__ import annotations

import ast
import hashlib
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import commission_pod3_frank_control_once as commission  # noqa: E402

REAL_LSTAT = os.lstat


def repository_source(basename: str) -> pathlib.Path:
    if basename.endswith((".service", ".target")):
        return ROOT / "systemd" / basename
    if basename.endswith(".conf"):
        return ROOT / "sysusers.d" / basename
    return ROOT / "scripts" / basename


class ArtifactAndSourceTests(unittest.TestCase):
    @staticmethod
    def root_owned_lstat(path) -> os.stat_result:
        value = list(REAL_LSTAT(path))
        value[stat.ST_UID] = 0
        value[stat.ST_GID] = 0
        return os.stat_result(value)

    def test_artifact_inventory_hashes_every_deployed_source(self) -> None:
        self.assertEqual(len(commission.ARTIFACTS), 31)
        destinations = set()
        for basename, (expected_hash, destination, mode) in (
            commission.ARTIFACTS.items()
        ):
            with self.subTest(basename=basename):
                source = repository_source(basename)
                self.assertTrue(source.is_file())
                self.assertEqual(
                    hashlib.sha256(source.read_bytes()).hexdigest(),
                    expected_hash,
                )
                self.assertIn(mode, {0o644, 0o755})
                self.assertNotIn(destination, destinations)
                destinations.add(destination)

    def test_target_source_parses_as_python39(self) -> None:
        source = ROOT / "scripts/commission_pod3_frank_control_once.py"
        text = source.read_text(encoding="utf-8")
        ast.parse(text, filename=str(source), feature_version=(3, 9))
        self.assertIn("from __future__ import annotations", text)

    def test_target_uses_the_provisioned_findmnt_path(self) -> None:
        self.assertEqual(commission.FINDMNT, "/usr/bin/findmnt")
        preparation = (
            ROOT / "scripts/prepare_pod3_owner_access.sh"
        ).read_text(encoding="utf-8")
        self.assertIn("\n    /usr/bin/findmnt\n", preparation)

    def test_target_uses_non_usr_merged_sysusers_path(self) -> None:
        self.assertEqual(
            commission.SYSTEMD_SYSUSERS,
            "/bin/systemd-sysusers",
        )

    def test_only_final_success_can_preserve_boot_activation(self) -> None:
        source = (
            ROOT / "scripts/commission_pod3_frank_control_once.py"
        ).read_text(encoding="utf-8")
        self.assertLess(
            source.index("_probe_expiry()"),
            source.index("_enable_boot_target()"),
        )
        self.assertLess(
            source.index("_exercise_mqtt_service()"),
            source.index("_enable_boot_target()"),
        )
        self.assertIn(
            'keep_activation = (\n'
            "            preserve_activation\n"
            '            and summary["status"] == "pass"\n'
            "            and stopped\n"
            "            and evidence\n",
            source,
        )

    def test_platform_boundary_converts_unexpected_exception(self) -> None:
        with mock.patch.object(
            commission,
            "_require_root_platform_checks",
            side_effect=FileNotFoundError("fixed test"),
        ):
            with self.assertRaisesRegex(
                commission.CommissionError,
                "^platform-query-unexpected$",
            ):
                commission._require_root_platform()

    def test_platform_boundary_converts_unknown_commission_reason(self) -> None:
        with mock.patch.object(
            commission,
            "_require_root_platform_checks",
            side_effect=commission.CommissionError("unreviewed-reason"),
        ):
            with self.assertRaisesRegex(
                commission.CommissionError,
                "^platform-query-unexpected$",
            ):
                commission._require_root_platform()

    def test_sysusers_directory_creation_defeats_restrictive_umask(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "sysusers.d"
            original_umask = os.umask(0o077)
            try:
                with (
                    mock.patch.object(
                        commission,
                        "SYSUSERS_DIR",
                        directory,
                    ),
                    mock.patch.object(
                        commission.os,
                        "lstat",
                        side_effect=self.root_owned_lstat,
                    ),
                    mock.patch.object(commission.os, "chown"),
                ):
                    commission._prepare_sysusers_directory()
            finally:
                os.umask(original_umask)
            info = os.lstat(directory)
            self.assertTrue(stat.S_ISDIR(info.st_mode))
            self.assertEqual(stat.S_IMODE(info.st_mode), 0o755)

    def test_empty_failed_run_sysusers_directory_is_repaired(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "sysusers.d"
            directory.mkdir(mode=0o700)
            with (
                mock.patch.object(
                    commission,
                    "SYSUSERS_DIR",
                    directory,
                ),
                mock.patch.object(
                    commission.os,
                    "lstat",
                    side_effect=self.root_owned_lstat,
                ),
            ):
                commission._prepare_sysusers_directory()
            self.assertEqual(
                stat.S_IMODE(os.lstat(directory).st_mode),
                0o755,
            )

    def test_nonempty_private_sysusers_directory_is_not_repaired(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "sysusers.d"
            directory.mkdir(mode=0o700)
            (directory / "unreviewed.conf").write_text(
                "fixed test\n",
                encoding="ascii",
            )
            with (
                mock.patch.object(
                    commission,
                    "SYSUSERS_DIR",
                    directory,
                ),
                mock.patch.object(
                    commission.os,
                    "lstat",
                    side_effect=self.root_owned_lstat,
                ),
            ):
                with self.assertRaisesRegex(
                    commission.CommissionError,
                    "^required-directory-unsafe$",
                ):
                    commission._prepare_sysusers_directory()

    def test_stop_all_omits_units_not_yet_installed(self) -> None:
        loaded = {
            commission.RUNTIME,
            commission.HARDWARE,
            commission.BRIDGE,
            commission.FRANK,
        }
        systemctl_calls = []

        def unit_value(unit, property_name):
            if property_name == "LoadState":
                return "loaded" if unit in loaded else "not-found"
            if property_name == "ActiveState":
                return "inactive"
            raise AssertionError(property_name)

        with (
            mock.patch.object(
                commission,
                "_unit_value",
                side_effect=unit_value,
            ),
            mock.patch.object(
                commission,
                "_systemctl",
                side_effect=lambda *args, **_kwargs: systemctl_calls.append(
                    args
                ),
            ),
            mock.patch.object(
                commission,
                "_wait_until",
                side_effect=lambda predicate, _timeout: self.assertTrue(
                    predicate()
                ),
            ),
        ):
            self.assertTrue(commission._stop_all_units())
        self.assertEqual(
            systemctl_calls,
            [
                (
                    "stop",
                    commission.FRANK,
                    commission.BRIDGE,
                    commission.HARDWARE,
                    commission.RUNTIME,
                )
            ],
        )

    def test_boot_wants_creation_defeats_restrictive_umask(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "multi-user.target.wants"
            original_umask = os.umask(0o077)
            try:
                with (
                    mock.patch.object(
                        commission,
                        "BOOT_WANTS",
                        directory,
                    ),
                    mock.patch.object(
                        commission.os,
                        "lstat",
                        side_effect=self.root_owned_lstat,
                    ),
                    mock.patch.object(commission.os, "chown"),
                ):
                    commission._prepare_boot_wants()
            finally:
                os.umask(original_umask)
            self.assertEqual(
                stat.S_IMODE(REAL_LSTAT(directory).st_mode),
                0o755,
            )

    def test_candidate_resume_requires_every_reviewed_installed_artifact(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = pathlib.Path(temporary) / "candidate.py"
            candidate = b"fixed candidate\n"
            reviewed_prior = b"reviewed prior\n"
            destination.write_bytes(reviewed_prior)
            destination.chmod(0o755)
            inventory = {
                "candidate.py": (
                    hashlib.sha256(candidate).hexdigest(),
                    destination,
                    0o755,
                )
            }
            with (
                mock.patch.object(
                    commission,
                    "ARTIFACTS",
                    inventory,
                ),
                mock.patch.object(
                    commission,
                    "BASELINES",
                    {
                        destination: frozenset(
                            {
                                hashlib.sha256(
                                    reviewed_prior
                                ).hexdigest()
                            }
                        )
                    },
                ),
                mock.patch.object(
                    commission.os,
                    "lstat",
                    side_effect=self.root_owned_lstat,
                ),
            ):
                self.assertTrue(
                    commission._candidate_install_can_resume()
                )
                destination.chmod(0o700)
                self.assertFalse(
                    commission._candidate_install_can_resume()
                )

    def test_expiry_probe_previous_reviewed_hash_is_resumeable(self) -> None:
        path = (
            commission.APP
            / "probe_pod3_frank_autonomous_expiry_once.py"
        )
        self.assertIn(
            "d2721db0d3a45883ac85c003b5bd1abfeb4c9d9b58df0f75f446bfc5c0e1fa8a",
            commission.BASELINES[path],
        )

    def test_resume_starts_cold_units_before_the_control_stack(self) -> None:
        states = {
            commission.RUNTIME: ("active", "exited"),
            commission.HARDWARE: ("active", "exited"),
            commission.WATCHDOG: ("active", "running"),
            commission.BRIDGE: ("active", "running"),
            commission.FRANK: ("active", "running"),
            commission.MQTT: ("inactive", "dead"),
            commission.ESTOP: ("inactive", "dead"),
        }
        systemctl_calls = []
        with (
            mock.patch.object(
                commission,
                "_unit_state",
                side_effect=lambda unit: states[unit],
            ),
            mock.patch.object(
                commission,
                "_unit_value",
                side_effect=lambda unit, property_name: (
                    states[unit][0]
                    if property_name == "ActiveState"
                    else self.fail("unexpected property")
                ),
            ),
            mock.patch.object(
                commission,
                "_systemctl",
                side_effect=lambda *args, **_kwargs: systemctl_calls.append(
                    args
                ),
            ),
            mock.patch.object(
                commission,
                "_wait_until",
                side_effect=lambda predicate, _timeout: self.assertTrue(
                    predicate()
                ),
            ),
        ):
            commission._start_initial_stack(resume_after_install=True)
        self.assertEqual(
            systemctl_calls,
            [
                ("daemon-reload",),
                ("start", commission.RUNTIME, commission.HARDWARE),
                ("start", commission.WATCHDOG),
                ("start", commission.BRIDGE),
                ("start", commission.FRANK),
            ],
        )

    def test_reset_failed_skips_inactive_and_resets_only_failed_units(
        self,
    ) -> None:
        states = {
            commission.WATCHDOG: "inactive",
            commission.BRIDGE: "failed",
            commission.FRANK: "inactive",
        }
        with (
            mock.patch.object(
                commission,
                "_unit_value",
                side_effect=lambda unit, property_name: (
                    states[unit]
                    if property_name == "ActiveState"
                    else self.fail("unexpected property")
                ),
            ),
            mock.patch.object(commission, "_systemctl") as systemctl,
        ):
            commission._reset_failed_units(
                commission.WATCHDOG,
                commission.BRIDGE,
                commission.FRANK,
            )
        systemctl.assert_called_once_with(
            "reset-failed",
            commission.BRIDGE,
        )

    def test_pair_recovery_resets_loaded_pair_including_inactive_frank(
        self,
    ) -> None:
        with (
            mock.patch.object(
                commission,
                "_unit_value",
                return_value="inactive",
            ),
            mock.patch.object(commission, "_systemctl") as systemctl,
            mock.patch.object(commission, "_wait_until") as wait_until,
        ):
            commission._start_pair()
        self.assertEqual(
            [call.args for call in systemctl.call_args_list],
            [
                ("reset-failed", commission.BRIDGE, commission.FRANK),
                ("start", commission.WATCHDOG),
                ("start", commission.BRIDGE),
                ("start", commission.FRANK),
            ],
        )
        wait_until.assert_called_once_with(
            commission._stack_ready,
            commission.READY_TIMEOUT_SECONDS,
        )

    def test_expiry_probe_preserves_bounded_reason_and_recovery_state(
        self,
    ) -> None:
        completed = subprocess.CompletedProcess(
            args=(),
            returncode=1,
            stdout=(
                b"FRANK_EXPIRY_STATUS=failed\n"
                b"FRANK_EXPIRY_REASON=lease-not-confirmed\n"
                b"FRANK_EXPIRY_RECOVERY_STOP=unconfirmed\n"
            ),
            stderr=b"",
        )
        with mock.patch.object(
            commission,
            "_run",
            return_value=completed,
        ):
            with self.assertRaisesRegex(
                commission.CommissionError,
                "^lease-not-confirmed-stop-unconfirmed$",
            ):
                commission._probe_expiry()


class TransactionFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls = []
        self.resume_flags = []
        self.summary = None
        self.patches = [
            mock.patch.object(
                commission.sys,
                "argv",
                [
                    str(commission.TRANSACTION_PATH),
                    commission.EXECUTE_TOKEN,
                ],
            ),
            mock.patch.object(commission.signal, "signal"),
            mock.patch.object(
                commission,
                "_require_root_platform",
                side_effect=lambda: self.calls.append("preflight"),
            ),
            mock.patch.object(
                commission,
                "_candidate_install_can_resume",
                return_value=False,
            ),
            mock.patch.object(
                commission,
                "_install_artifacts",
                side_effect=lambda: self.calls.append("install"),
            ),
            mock.patch.object(
                commission,
                "_run_read_only_preflight",
                side_effect=lambda: self.calls.append("read-only"),
            ),
            mock.patch.object(
                commission,
                "_resolve_mqtt_account",
                side_effect=lambda: (
                    self.calls.append("account") or (123, 456)
                ),
            ),
            mock.patch.object(
                commission,
                "_install_mqtt_config",
                side_effect=lambda _gid: self.calls.append("config"),
            ),
            mock.patch.object(
                commission,
                "_arm_markers",
                side_effect=lambda: self.calls.append("markers"),
            ),
            mock.patch.object(
                commission,
                "_start_initial_stack",
                side_effect=lambda *, resume_after_install: (
                    self.calls.append("start"),
                    self.resume_flags.append(resume_after_install),
                ),
            ),
            mock.patch.object(
                commission,
                "_exercise_restart_limit",
                side_effect=lambda: self.calls.append("restart"),
            ),
            mock.patch.object(
                commission,
                "_exercise_estops",
                side_effect=lambda: self.calls.append("estops"),
            ),
            mock.patch.object(
                commission,
                "_probe_broker",
                side_effect=lambda _uid, _gid: self.calls.append("broker"),
            ),
            mock.patch.object(
                commission,
                "_probe_expiry",
                side_effect=lambda: self.calls.append("expiry"),
            ),
            mock.patch.object(
                commission,
                "_exercise_mqtt_service",
                side_effect=lambda: self.calls.append("mqtt"),
            ),
            mock.patch.object(
                commission,
                "_enable_boot_target",
                side_effect=lambda: self.calls.append("enable"),
            ),
            mock.patch.object(
                commission,
                "_stop_all_units",
                side_effect=lambda: self.calls.append("stop") or True,
            ),
            mock.patch.object(
                commission,
                "_collect_evidence",
                side_effect=lambda _started: (
                    self.calls.append("evidence") or True
                ),
            ),
            mock.patch.object(
                commission,
                "_remove_activation",
                side_effect=lambda: self.calls.append("remove") or True,
            ),
            mock.patch.object(
                commission,
                "_emit_summary",
                side_effect=self._capture_summary,
            ),
        ]
        for patcher in self.patches:
            patcher.start()

    def tearDown(self) -> None:
        for patcher in reversed(self.patches):
            patcher.stop()

    def _capture_summary(self, value) -> None:
        self.summary = dict(value)

    def test_success_orders_gates_and_keeps_activation(self) -> None:
        self.assertEqual(commission.main(), 0)
        self.assertEqual(
            self.calls,
            [
                "preflight",
                "read-only",
                "install",
                "account",
                "config",
                "markers",
                "start",
                "restart",
                "estops",
                "broker",
                "expiry",
                "mqtt",
                "enable",
                "stop",
                "evidence",
            ],
        )
        self.assertNotIn("remove", self.calls)
        self.assertEqual(self.resume_flags, [False])
        self.assertEqual(self.summary["status"], "pass")
        self.assertEqual(self.summary["boot_enable"], "pass")
        self.assertEqual(self.summary["cleanup"], "pass")

    def test_broker_failure_blocks_actuation_and_removes_activation(self) -> None:
        commission._probe_broker.side_effect = commission.CommissionError(
            "broker"
        )
        self.assertEqual(commission.main(), 1)
        self.assertNotIn("expiry", self.calls)
        self.assertNotIn("mqtt", self.calls)
        self.assertNotIn("enable", self.calls)
        self.assertLess(self.calls.index("stop"), self.calls.index("remove"))
        self.assertEqual(self.summary["failure"], "broker-probe-failed")
        self.assertEqual(self.summary["status"], "failed")

    def test_platform_failure_does_not_remove_unowned_activation(self) -> None:
        commission._require_root_platform.side_effect = (
            commission.CommissionError("read-only-marker-present")
        )
        self.assertEqual(commission.main(), 1)
        self.assertEqual(self.calls, [])
        self.assertNotIn("remove", self.calls)
        self.assertEqual(
            self.summary["failure"],
            "preflight-read-only-marker-present",
        )
        self.assertEqual(self.summary["cleanup"], "pass")
        self.assertEqual(self.summary["evidence"], "not-run")

    def test_exact_candidate_install_resumes_without_old_stack(self) -> None:
        commission._candidate_install_can_resume.return_value = True
        self.assertEqual(commission.main(), 0)
        self.assertNotIn("read-only", self.calls)
        self.assertIn("install", self.calls)
        self.assertEqual(self.resume_flags, [True])
        self.assertEqual(
            self.summary["read_only_preflight"],
            "resumed-pass",
        )
        self.assertEqual(self.summary["install"], "pass")
        self.assertEqual(self.summary["status"], "pass")

    def test_unknown_platform_failure_remains_generic(self) -> None:
        commission._require_root_platform.side_effect = (
            commission.CommissionError("unreviewed-reason")
        )
        self.assertEqual(commission.main(), 1)
        self.assertEqual(self.summary["failure"], "preflight-failed")
        self.assertEqual(self.summary["status"], "failed")

    def test_expiry_failure_dispatches_estop_before_stopping(self) -> None:
        commission._probe_expiry.side_effect = commission.CommissionError(
            "expiry"
        )
        systemctl_calls = []
        with mock.patch.object(
            commission,
            "_systemctl",
            side_effect=lambda *args, **_kwargs: systemctl_calls.append(args),
        ):
            self.assertEqual(commission.main(), 1)
        self.assertEqual(systemctl_calls, [("start", commission.ESTOP)])
        self.assertNotIn("mqtt", self.calls)
        self.assertNotIn("enable", self.calls)
        self.assertEqual(self.summary["failure"], "expiry-failed")

    def test_evidence_failure_revokes_a_created_boot_link(self) -> None:
        commission._collect_evidence.side_effect = lambda _started: (
            self.calls.append("evidence") or False
        )
        self.assertEqual(commission.main(), 1)
        self.assertIn("enable", self.calls)
        self.assertIn("remove", self.calls)
        self.assertEqual(self.summary["evidence"], "failed")
        self.assertEqual(self.summary["status"], "failed")


class FixedOutputTests(unittest.TestCase):
    def test_probe_output_requires_exact_multiset(self) -> None:
        completed = subprocess.CompletedProcess(
            args=(),
            returncode=0,
            stdout=b"A=pass\nB=pass\n",
            stderr=b"",
        )
        with mock.patch.object(commission, "_run", return_value=completed):
            commission._run_fixed_probe(
                pathlib.Path("/fixed/probe"),
                (b"A=pass", b"B=pass"),
                timeout=1.0,
            )
            with self.assertRaises(commission.CommissionError):
                commission._run_fixed_probe(
                    pathlib.Path("/fixed/probe"),
                    (b"A=pass",),
                    timeout=1.0,
                )

    def test_probe_output_rejects_duplicate_expected_lines(self) -> None:
        completed = subprocess.CompletedProcess(
            args=(),
            returncode=0,
            stdout=b"A=pass\nA=pass\nB=pass\n",
            stderr=b"",
        )
        with mock.patch.object(commission, "_run", return_value=completed):
            with self.assertRaises(commission.CommissionError):
                commission._run_fixed_probe(
                    pathlib.Path("/fixed/probe"),
                    (b"A=pass", b"B=pass"),
                    timeout=1.0,
                )


if __name__ == "__main__":
    unittest.main()
