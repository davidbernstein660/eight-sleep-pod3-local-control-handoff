#!/usr/bin/env python3
"""Host-only tests for the non-actuating Frank namespace probe."""

from __future__ import annotations

import ast
import importlib.util
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "check_pod3_frank_namespace_once.py"
PROBE_UNIT = ROOT / "systemd" / "eight-local-frank-namespace-probe.service"
FRANK_UNIT = ROOT / "systemd" / "eight-local-frank.service"

SPEC = importlib.util.spec_from_file_location(
    "check_pod3_frank_namespace_once",
    MODULE_PATH,
)
assert SPEC is not None and SPEC.loader is not None
probe = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = probe
SPEC.loader.exec_module(probe)


class FrankNamespaceProbeTests(unittest.TestCase):
    def test_source_parses_as_python39_and_has_no_write_or_hardware_api(self) -> None:
        source = MODULE_PATH.read_text(encoding="utf-8")
        ast.parse(source, filename=str(MODULE_PATH), feature_version=(3, 9))
        for forbidden in (
            "fcntl",
            "termios",
            "ioctl",
            "mount(",
            "umount",
            "systemctl start",
            "systemctl stop",
            "socket.connect",
            "socket.bind",
            "socket.listen",
            "send(",
            "sendall(",
            "recv(",
            "O_WRONLY",
            "O_RDWR",
            "O_CREAT",
            "write_bytes",
            "write_text",
            "unlink(",
            "rmdir(",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)
        self.assertIn("socket.socket(socket.AF_INET, socket.SOCK_STREAM)", source)
        self.assertIn("descriptor.close()", source)

    def test_probe_unit_mirrors_every_load_bearing_frank_directive(self) -> None:
        probe_text = PROBE_UNIT.read_text(encoding="utf-8")
        frank_text = FRANK_UNIT.read_text(encoding="utf-8")
        required = (
            "WorkingDirectory=/persistent",
            "Environment=DAC_SOCKET=/run/eight-local/dac.sock",
            "NoNewPrivileges=yes",
            "CapabilityBoundingSet=~CAP_SYS_ADMIN",
            "PrivateTmp=yes",
            "ProtectHome=yes",
            "ProtectSystem=strict",
            "ProtectKernelTunables=yes",
            "ProtectKernelModules=yes",
            "ProtectControlGroups=yes",
            "RestrictSUIDSGID=yes",
            "LockPersonality=yes",
            "RestrictAddressFamilies=AF_UNIX",
            "DevicePolicy=closed",
            "DeviceAllow=/dev/ttymxc0 rw",
            "DeviceAllow=/dev/ttymxc2 rw",
            "BindPaths=/run/eight-local/persistent:/persistent",
            "BindReadOnlyPaths="
            "/run/eight-local/persistent/deviceinfo:/deviceinfo",
            "InaccessiblePaths=/opt/eight/lib/subsystem_updates",
            "ReadWritePaths=/persistent",
        )
        for directive in required:
            with self.subTest(directive=directive):
                self.assertIn(directive, probe_text)
                self.assertIn(directive, frank_text)
        for bundle in probe.UPDATE_BUNDLES:
            line = (
                "ExecStartPre=/usr/bin/test ! -e "
                "/opt/eight/lib/subsystem_updates/{}".format(bundle)
            )
            self.assertIn(line, probe_text)
            self.assertIn(line, frank_text)

    def test_probe_unit_is_transient_marker_gated_and_never_runs_frank(self) -> None:
        text = PROBE_UNIT.read_text(encoding="utf-8")
        self.assertNotIn("[Install]", text)
        self.assertIn(
            "ConditionPathExists="
            "/run/eight-local-namespace-probe/AUTHORIZED",
            text,
        )
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/run/eight-local-namespace-probe/"
            "check_pod3_frank_namespace_once.py",
            text,
        )
        self.assertIn(
            "ReadWritePaths=/run/eight-local-namespace-probe",
            text,
        )
        self.assertNotIn(
            "ReadWritePaths=/run/eight-local-namespace-probe",
            FRANK_UNIT.read_text(encoding="utf-8"),
        )
        self.assertNotIn("frankenfirmware", text)
        self.assertNotIn("/dev/i2c", text)
        self.assertNotIn("ExecStop=", text)
        self.assertNotIn("Restart=", text)

    def test_p3_gate_does_not_pin_private_root_mount_rendering(self) -> None:
        transformed_root = (
            "36 25 179:1 / / ro,relatime - ext4 /dev/root ro\n"
        )
        with mock.patch.object(
            probe,
            "_read_text_limited",
            return_value=transformed_root,
        ):
            probe._require_p3_unmounted()

        p3_mounted = (
            transformed_root
            + "44 36 179:3 / /mnt/p3 ro,relatime "
            "- ext4 /dev/mmcblk2p3 ro\n"
        )
        with mock.patch.object(
            probe,
            "_read_text_limited",
            return_value=p3_mounted,
        ):
            with self.assertRaisesRegex(
                probe.FrankNamespaceProbeError,
                "p3 is mounted",
            ):
                probe._require_p3_unmounted()

    def test_process_security_parser_and_cap_sys_admin_gate(self) -> None:
        safe = (
            "CapEff:\t0000000000000000\n"
            "CapBnd:\t00000000001fffff\n"
            "NoNewPrivs:\t1\n"
        )
        effective, bounding, no_new_privileges = probe._parse_proc_status(safe)
        self.assertEqual(effective, 0)
        self.assertEqual(no_new_privileges, 1)
        self.assertEqual(
            bounding & (1 << probe.CAP_SYS_ADMIN_NUMBER),
            0,
        )

        unsafe = (
            "CapEff:\t0000000000200000\n"
            "CapBnd:\t0000000000200000\n"
            "NoNewPrivs:\t1\n"
        )
        with mock.patch.object(
            probe,
            "_read_text_limited",
            return_value=unsafe,
        ):
            with self.assertRaisesRegex(
                probe.FrankNamespaceProbeError,
                "CAP_SYS_ADMIN",
            ):
                probe._require_process_security()

    def test_device_rule_parser_allows_uarts_and_denies_i2c(self) -> None:
        rules = probe._parse_device_rules(
            "c 207:16 rw\n"
            "c 207:18 rw\n"
            "c 1:3 rwm\n"
        )
        self.assertTrue(
            probe._rule_allows(
                rules,
                kind="c",
                major=207,
                minor=16,
                permissions=frozenset({"r", "w"}),
            )
        )
        self.assertTrue(
            probe._rule_allows(
                rules,
                kind="c",
                major=207,
                minor=18,
                permissions=frozenset({"r", "w"}),
            )
        )
        self.assertFalse(
            probe._rule_allows(
                rules,
                kind="c",
                major=89,
                minor=1,
                permissions=frozenset({"r"}),
            )
        )
        all_rule = probe._parse_device_rules("a *:* rwm\n")
        self.assertTrue(
            probe._rule_allows(
                all_rule,
                kind="c",
                major=89,
                minor=1,
                permissions=frozenset({"r", "w"}),
            )
        )

    def test_devices_cgroup_path_is_fixed_and_traversal_is_rejected(self) -> None:
        path = probe._device_cgroup_file(
            "7:devices:/system.slice/probe.service\n"
        )
        self.assertEqual(
            path,
            probe.CGROUP_DEVICES_ROOT
            / "system.slice"
            / "probe.service"
            / "devices.list",
        )
        with self.assertRaisesRegex(
            probe.FrankNamespaceProbeError,
            "unsafe",
        ):
            probe._device_cgroup_file("7:devices:/../../escape\n")

    def test_update_barrier_accepts_only_empty_or_denied(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            update_dir = pathlib.Path(temporary) / "updates"
            update_dir.mkdir()
            with mock.patch.object(probe, "UPDATE_DIRECTORY", update_dir):
                self.assertEqual(
                    probe._require_update_directory_hidden(),
                    "empty",
                )
                (update_dir / probe.UPDATE_BUNDLES[0]).write_bytes(b"x")
                with self.assertRaisesRegex(
                    probe.FrankNamespaceProbeError,
                    "payload remains visible",
                ):
                    probe._require_update_directory_hidden()

        with mock.patch.object(
            probe.os,
            "listdir",
            side_effect=PermissionError(),
        ), mock.patch.object(
            probe.os.path,
            "lexists",
            return_value=False,
        ):
            self.assertEqual(
                probe._require_update_directory_hidden(),
                "denied",
            )

    def test_systemd_gate_requires_247_and_minus_seccomp(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["systemctl", "--version"],
            returncode=0,
            stdout=(
                b"systemd 247 (247)\n"
                b"+PAM -AUDIT -SELINUX -SECCOMP +BLKID\n"
            ),
        )
        with mock.patch.object(
            probe.pathlib.Path,
            "exists",
            return_value=True,
        ), mock.patch.object(
            probe.os,
            "access",
            return_value=True,
        ), mock.patch.object(
            probe.subprocess,
            "run",
            return_value=completed,
        ):
            self.assertEqual(
                probe._systemd_version_and_features(),
                ("247", "-SECCOMP"),
            )

        for output in (
            b"systemd 248 (248)\n+PAM -SECCOMP\n",
            b"systemd 247 (247)\n+PAM +SECCOMP\n",
        ):
            with self.subTest(output=output):
                changed = subprocess.CompletedProcess(
                    args=["systemctl", "--version"],
                    returncode=0,
                    stdout=output,
                )
                with mock.patch.object(
                    probe.pathlib.Path,
                    "exists",
                    return_value=True,
                ), mock.patch.object(
                    probe.os,
                    "access",
                    return_value=True,
                ), mock.patch.object(
                    probe.subprocess,
                    "run",
                    return_value=changed,
                ):
                    with self.assertRaisesRegex(
                        probe.FrankNamespaceProbeError,
                        "changed",
                    ):
                        probe._systemd_version_and_features()

    def test_af_inet_probe_only_creates_and_closes(self) -> None:
        fake = mock.Mock()
        with mock.patch.object(
            probe.socket,
            "socket",
            return_value=fake,
        ) as create:
            probe._require_unconnected_af_inet_creation()
        create.assert_called_once_with(
            probe.socket.AF_INET,
            probe.socket.SOCK_STREAM,
        )
        fake.close.assert_called_once_with()
        for method in ("bind", "connect", "listen", "send", "recv"):
            getattr(fake, method).assert_not_called()

    def test_fixed_success_schema_after_all_gates(self) -> None:
        checks = (
            "_require_p3_unmounted",
            "_require_bind_views",
            "_require_runtime_inputs",
            "_require_machine_config",
            "_require_process_security",
            "_require_device_policy",
            "_require_no_hardware_descriptor",
            "_require_unconnected_af_inet_creation",
        )
        patches = [
            mock.patch.object(probe, name)
            for name in checks
        ]
        active = [patch.start() for patch in patches]
        self.addCleanup(
            lambda: [patch.stop() for patch in reversed(patches)]
        )
        with mock.patch.object(
            probe.os,
            "geteuid",
            return_value=0,
        ), mock.patch.object(
            probe.os,
            "uname",
            return_value=types.SimpleNamespace(machine="aarch64"),
        ), mock.patch.object(
            probe,
            "_require_update_directory_hidden",
            return_value="empty",
        ), mock.patch.object(
            probe,
            "_systemd_version_and_features",
            return_value=("247", "-SECCOMP"),
        ):
            result = dict(probe._run_probe())
        self.assertEqual(result["FNSP_STATUS"], "pass")
        self.assertEqual(result["FNSP_HARDWARE_DESCRIPTORS_OPENED"], "0")
        self.assertEqual(
            result["FNSP_NETWORK_ISOLATION_CREDIT"],
            "external-firewalla-only",
        )
        for patched in active:
            patched.assert_called_once_with()

    def test_cli_rejects_arguments_before_platform_access(self) -> None:
        with mock.patch.object(probe, "_run_probe") as run:
            self.assertEqual(probe.main(["probe", "unexpected"]), 64)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
