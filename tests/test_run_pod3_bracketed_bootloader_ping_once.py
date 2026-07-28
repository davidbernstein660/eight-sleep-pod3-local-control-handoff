#!/usr/bin/env python3
"""Host-only tests for the fixed bracketed Ping SSH wrapper."""

import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts/run_pod3_bracketed_bootloader_ping_once.py"


def load_module():
    spec = importlib.util.spec_from_file_location("pod3_ping_wrapper", SOURCE)
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load wrapper module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PingWrapperTests(unittest.TestCase):
    def setUp(self):
        self.module = load_module()

    def _fixture_invocation(
        self,
        evidence,
        label,
        stdout=b"",
        stderr=b"",
        returncode=0,
    ):
        stdout_path = evidence / "{}.fixture.stdout".format(label)
        stderr_path = evidence / "{}.fixture.stderr".format(label)
        stdout_path.write_bytes(stdout)
        stderr_path.write_bytes(stderr)
        stdout_path.chmod(0o600)
        stderr_path.chmod(0o600)
        return self.module.InvocationResult(
            label,
            returncode,
            "exited",
            stdout_path,
            stderr_path,
        )

    def test_destination_is_fixed_and_occurs_once(self):
        for command_id in self.module.REMOTE_COMMANDS:
            argv = self.module.build_ssh_argv(command_id)
            self.assertEqual(
                argv.count(self.module.SSH_DESTINATION),
                1,
            )
            destination_index = argv.index(self.module.SSH_DESTINATION)
            self.assertEqual(destination_index, len(argv) - 2)
            self.assertNotEqual(argv[-1], self.module.SSH_DESTINATION)

    def test_unknown_remote_command_is_rejected(self):
        with self.assertRaises(self.module.WrapperError):
            self.module.build_ssh_argv("caller-controlled")

    def test_remote_commands_do_not_contain_destination_or_helper_path(self):
        for command in self.module.REMOTE_COMMANDS.values():
            self.assertNotIn(self.module.SSH_DESTINATION, command)
        self.assertEqual(
            self.module.REMOTE_COMMANDS["python-helper"],
            "sudo -n /usr/bin/python3 -B -",
        )

    def test_ssh_ignores_user_config_and_selects_only_local_owner_key(self):
        options = self.module.SSH_OPTIONS
        self.assertEqual(options[:2], ("-F", "/dev/null"))
        for fixed_option in (
            "IdentitiesOnly=yes",
            "IdentityFile={}".format(self.module.OWNER_PUBLIC_KEY),
            "CertificateFile=none",
            "UpdateHostKeys=no",
            "ProxyCommand=none",
            "ProxyJump=none",
            "PermitLocalCommand=no",
            "CanonicalizeHostname=no",
        ):
            self.assertIn(fixed_option, options)
        self.assertNotIn("IdentitiesOnly=no", options)
        self.assertNotIn("IdentityFile=none", options)

    def test_agent_gate_uses_matching_public_key_without_recording_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary).resolve()
            root.chmod(0o700)
            public_key = root / "owner.pub"
            public_key.write_bytes(b"ssh-ed25519 fixture fixture\n")
            public_key.chmod(0o644)
            evidence = root / "evidence"
            evidence.mkdir(mode=0o700)
            calls = []

            def fake_capture(argv, cwd=None):
                del cwd
                calls.append(tuple(argv))
                return subprocess.CompletedProcess(
                    argv,
                    0,
                    stdout=b"SHA256:must-not-be-recorded\n",
                    stderr=b"other-key-material-must-not-be-recorded\n",
                )

            with mock.patch.object(
                self.module,
                "OWNER_PUBLIC_KEY",
                public_key,
            ), mock.patch.object(
                self.module,
                "_capture_local",
                side_effect=fake_capture,
            ):
                self.module._validate_agent_identity(evidence)

            self.assertEqual(
                calls,
                [
                    (
                        self.module.SSH_ADD_EXECUTABLE,
                        "-T",
                        str(public_key),
                    )
                ],
            )
            record = (evidence / "local-agent.txt").read_text()
            self.assertEqual(
                record,
                (
                    "agent_key_test=pass\n"
                    "public_key_mode=0644\n"
                    "public_key_uid=1000\n"
                    "public_key_gid=1000\n"
                ),
            )
            self.assertNotIn("SHA256:", record)
            self.assertNotIn("ssh-ed25519", record)

    def test_agent_gate_fails_when_matching_key_is_not_loaded(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary).resolve()
            root.chmod(0o700)
            public_key = root / "owner.pub"
            public_key.write_bytes(b"ssh-ed25519 fixture fixture\n")
            public_key.chmod(0o644)
            evidence = root / "evidence"
            evidence.mkdir(mode=0o700)

            with mock.patch.object(
                self.module,
                "OWNER_PUBLIC_KEY",
                public_key,
            ), mock.patch.object(
                self.module,
                "_capture_local",
                return_value=subprocess.CompletedProcess(
                    (),
                    1,
                    stdout=b"",
                    stderr=b"agent refused operation\n",
                ),
            ):
                with self.assertRaises(self.module.WrapperError):
                    self.module._validate_agent_identity(evidence)

            self.assertFalse((evidence / "local-agent.txt").exists())

    def test_source_contains_no_literal_owner_key_fingerprint(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("EXPECTED_AGENT_FINGERPRINT", text)
        self.assertNotRegex(
            text,
            r'EXPECTED_AGENT_FINGERPRINT\s*=|SHA256:[A-Za-z0-9+/]{40,}=?',
        )

    def test_remote_invocation_records_nonzero_exit_and_both_streams(self):
        def fake_run(argv, input, stdout, stderr, check, timeout):
            self.assertEqual(argv.count(self.module.SSH_DESTINATION), 1)
            stdout.write(b"fixture-stdout\n")
            stderr.write(b"fixture-stderr\n")
            return subprocess.CompletedProcess(argv, 23)

        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary)
            with mock.patch.object(self.module.subprocess, "run", fake_run):
                result = self.module.run_remote(
                    evidence,
                    "01-strict-preflight",
                    "strict-preflight",
                )

            self.assertEqual(result.returncode, 23)
            self.assertEqual(result.outcome, "exited")
            self.assertEqual(
                (evidence / "01-strict-preflight.exit").read_text(),
                "23\n",
            )
            self.assertEqual(result.stdout.read_bytes(), b"fixture-stdout\n")
            self.assertEqual(result.stderr.read_bytes(), b"fixture-stderr\n")
            argv_record = json.loads(
                (evidence / "01-strict-preflight.argv.json").read_text()
            )
            self.assertEqual(argv_record["destination_count"], 1)

    def test_remote_timeout_is_explicit_not_suppressed(self):
        def fake_run(argv, input, stdout, stderr, check, timeout):
            raise subprocess.TimeoutExpired(argv, timeout)

        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary)
            with mock.patch.object(self.module.subprocess, "run", fake_run):
                result = self.module.run_remote(
                    evidence,
                    "01-strict-preflight",
                    "strict-preflight",
                )

            self.assertIsNone(result.returncode)
            self.assertEqual(result.outcome, "timeout-exit-unavailable")
            self.assertEqual(
                (evidence / "01-strict-preflight.exit").read_text(),
                "timeout-exit-unavailable\n",
            )

    def test_no_shell_true_or_direct_ssh_subprocess(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("shell=True", text)
        self.assertNotIn("os.system", text)
        self.assertNotIn("subprocess.Popen", text)
        self.assertEqual(text.count("def run_remote("), 1)
        self.assertEqual(text.count("build_ssh_argv(command_id)"), 1)
        self.assertEqual(text.count("SSH_EXECUTABLE"), 2)

    def test_execution_gate_is_one_exact_token(self):
        self.assertEqual(
            self.module.EXECUTE_TOKEN,
            "--execute-one-reviewed-bootloader-ping",
        )
        with mock.patch.object(
            self.module.sys,
            "argv",
            [str(SOURCE), "--wrong"],
        ):
            self.assertEqual(self.module.main(), 64)

    def test_pinned_helpers_match_real_files(self):
        for relative, expected in self.module.PINNED_FILES.items():
            self.assertEqual(
                self.module._sha256_file(ROOT / relative),
                expected,
                relative,
            )

    def test_fixed_sequence_has_one_ping_remote_label(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertEqual(text.count('"05-ping",'), 1)
        self.assertEqual(text.count('"05-ping-checker",'), 1)
        self.assertEqual(
            text.count(
                'repo_root / "scripts/ping_pod3_frozen_mode_once.py"'
            ),
            0,
        )
        self.assertEqual(
            text.count('"scripts/ping_pod3_frozen_mode_once.py"'),
            2,
        )
        self.assertNotIn("JumpToFirmware", text)
        self.assertNotIn("jump_pod3_frozen", text)

    def test_remote_command_table_is_unique_and_fixed(self):
        commands = list(self.module.REMOTE_COMMANDS.values())
        self.assertEqual(len(commands), len(set(commands)))
        self.assertEqual(
            set(self.module.REMOTE_COMMANDS),
            {
                "strict-preflight",
                "snapshot",
                "python-helper",
                "uart-counter",
            },
        )

    def test_pinned_file_is_rehashed_at_use_time(self):
        relative = "scripts/ping_pod3_frozen_mode_once.py"
        expected = (ROOT / relative).read_bytes()
        self.assertEqual(
            self.module._read_pinned_file(ROOT, relative),
            expected,
        )
        with self.assertRaises(self.module.WrapperError):
            self.module._read_pinned_file(ROOT, "README.md")

    def test_execute_once_has_one_fixed_bracketed_remote_sequence(self):
        remote_labels = []
        local_labels = []
        boot_id = "fixture-boot-id"

        def snapshot(uptime):
            lines = [
                "boot_id={}".format(boot_id),
                "uptime={}".format(uptime),
                "cmdline=root=/dev/mmcblk2p1 ro",
                "unexpected_owner_count=0",
                "machine_json_sha256={}".format(
                    self.module.EXPECTED_MACHINE_JSON_SHA256
                ),
            ]
            for unit in (
                "frank.service",
                "dac.service",
                "capybara.service",
                "defibrillator.service",
            ):
                lines.append("unit_{}=masked".format(unit))
            return ("\n".join(lines) + "\n").encode("ascii")

        def fake_remote(
            evidence,
            label,
            command_id,
            stdin_data=b"",
            timeout_seconds=30.0,
        ):
            del stdin_data, timeout_seconds
            remote_labels.append((label, command_id))
            if label == "02-pre-snapshot":
                stdout = snapshot("100.0")
                stderr = b""
            elif label == "08-post-snapshot":
                stdout = snapshot("101.0")
                stderr = b""
            elif label in ("03-c0-before", "07-c0-after"):
                stdout = self.module.EXPECTED_PCAL_STATE
                stderr = b"C0_REGISTER_DATA_WRITE_BYTES=0\n"
            elif label == "04-uart-before":
                stdout = b"2: uart:IMX mmio:0 tx:28 rx:14479\n"
                stderr = b""
            elif label == "06-uart-after":
                stdout = b"2: uart:IMX mmio:0 tx:33 rx:14486\n"
                stderr = b""
            elif label == "05-ping":
                stdout = b"\x7e\x03\x81\x00\x42\x75\xe0"
                stderr = (
                    b"B2_PING_TRANSMIT_STATE=one-complete-write\n"
                    b"B2_PING_WRITE_CALLS=1\n"
                    b"B2_PING_WRITE_BYTES=5\n"
                )
            else:
                stdout = b""
                stderr = b""
            return self._fixture_invocation(
                evidence,
                label,
                stdout,
                stderr,
            )

        def fake_local(
            evidence,
            label,
            argv,
            timeout_seconds=30.0,
        ):
            del argv, timeout_seconds
            local_labels.append(label)
            stdout = (
                b"B2_PROTOCOL_OUTCOME=positive-bootloader-pong\n"
                if label == "05-ping-checker"
                else b""
            )
            return self._fixture_invocation(evidence, label, stdout)

        with tempfile.TemporaryDirectory() as temporary:
            evidence = pathlib.Path(temporary) / "evidence"
            evidence.mkdir(mode=0o700)
            with mock.patch.object(
                self.module,
                "_make_evidence_dir",
                return_value=evidence,
            ), mock.patch.object(
                self.module,
                "_local_preflight",
            ), mock.patch.object(
                self.module,
                "run_remote",
                side_effect=fake_remote,
            ), mock.patch.object(
                self.module,
                "run_local",
                side_effect=fake_local,
            ):
                returncode, returned_evidence = self.module.execute_once(ROOT)

            self.assertEqual(returncode, 0)
            self.assertEqual(returned_evidence, evidence)
            self.assertEqual(
                remote_labels,
                [
                    ("01-strict-preflight", "strict-preflight"),
                    ("02-pre-snapshot", "snapshot"),
                    ("03-c0-before", "python-helper"),
                    ("04-uart-before", "uart-counter"),
                    ("05-ping", "python-helper"),
                    ("06-uart-after", "uart-counter"),
                    ("07-c0-after", "python-helper"),
                    ("08-post-snapshot", "snapshot"),
                ],
            )
            self.assertEqual(
                local_labels,
                [
                    "03-c0-before-checker",
                    "05-ping-checker",
                    "07-c0-after-checker",
                ],
            )
            status = (evidence / "STATUS_SUCCESS").read_text()
            self.assertIn("authorization_consumed=yes\n", status)
            self.assertIn("ping_attempted=yes\n", status)
            self.assertIn("uart_tx_delta=5\n", status)
            self.assertIn("uart_rx_delta=7\n", status)

    def test_snapshot_is_read_only_by_forbidden_primitive_scan(self):
        snapshot = self.module.SNAPSHOT_SCRIPT.decode("utf-8")
        for forbidden in (
            "systemctl start",
            "systemctl unmask",
            "systemctl enable",
            "systemctl restart",
            " i2cset",
            " dd ",
            " tee ",
            " >/",
        ):
            self.assertNotIn(forbidden, snapshot)


if __name__ == "__main__":
    unittest.main()
