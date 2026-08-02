#!/usr/bin/env python3
"""Host and staging tests for the combined control commissioning wrapper."""

from __future__ import annotations

import hashlib
import io
import json
import os
import pathlib
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import run_pod3_frank_control_commission_once as runner  # noqa: E402


def canonical(value: dict) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        + b"\n"
    )


class ReviewedInventoryTests(unittest.TestCase):
    def test_ssh_boundary_is_reused_only_after_source_pin(self) -> None:
        boundary = runner._load_reviewed_ssh_boundary()
        self.assertTrue(boundary.SSH_DESTINATION.startswith("rewt@"))
        self.assertEqual(boundary.SSH_PORT, "8822")
        source = (
            SCRIPTS / "run_pod3_frank_control_commission_once.py"
        ).read_text(encoding="utf-8")
        self.assertNotIn(boundary.OWNER_PUBLIC_KEY_SHA256, source)
        self.assertNotIn(boundary.KNOWN_HOSTS_SHA256, source)

    def test_transaction_and_all_payload_pins_match(self) -> None:
        transaction, module = runner._load_reviewed_transaction()
        self.assertEqual(
            hashlib.sha256(transaction).hexdigest(),
            runner.TRANSACTION_SHA256,
        )
        payload = runner._load_reviewed_payload(module)
        self.assertEqual(len(payload), 31)
        self.assertEqual(set(payload), set(module.ARTIFACTS))

    def test_preflight_failure_allowlist_matches_target_reasons(self) -> None:
        _transaction, module = runner._load_reviewed_transaction()
        expected = {
            b"preflight-failed",
            *(
                b"preflight-" + reason.encode("ascii")
                for reason in module.PREFLIGHT_FAILURE_REASONS
            ),
        }
        actual = {
            value
            for value in runner.REMOTE_VALUE_ALLOWLIST[b"FAILURE"]
            if value.startswith(b"preflight-")
        }
        self.assertEqual(actual, expected)

    def test_initial_start_allowlist_matches_target_reasons(self) -> None:
        _transaction, module = runner._load_reviewed_transaction()
        expected = {
            b"initial-start-failed",
            *(
                b"initial-start-" + reason.encode("ascii")
                for reason in module.INITIAL_START_FAILURE_REASONS
            ),
        }
        actual = {
            value
            for value in runner.REMOTE_VALUE_ALLOWLIST[b"FAILURE"]
            if value.startswith(b"initial-start")
        }
        self.assertEqual(actual, expected)

    def test_expiry_allowlist_matches_target_reasons(self) -> None:
        _transaction, module = runner._load_reviewed_transaction()
        expected = {
            b"expiry-failed",
            *(
                b"expiry-" + reason.encode("ascii")
                for reason in module.EXPIRY_FAILURE_REASONS
            ),
        }
        actual = {
            value
            for value in runner.REMOTE_VALUE_ALLOWLIST[b"FAILURE"]
            if value.startswith(b"expiry-")
        }
        self.assertEqual(actual, expected)

    def test_archive_inventory_modes_and_secret_containment(self) -> None:
        transaction = b"#!/usr/bin/env python3\n"
        payload = {"file{:02d}".format(index): b"x" for index in range(31)}
        config = canonical(
            {"broker_host": "192.168.10.2", "broker_port": 1883}
        )
        secret = "commission-secret-material-123"
        credentials = canonical(
            {
                "password": secret,
                "username": runner.EXPECTED_BROKER_USERNAME,
            }
        )
        archive = runner._build_archive(
            transaction,
            payload,
            config,
            credentials,
        )
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as stream:
            members = stream.getmembers()
            self.assertEqual(len(members), 35)
            self.assertEqual(members[0].name, "payload")
            self.assertTrue(members[0].isdir())
            self.assertEqual(members[0].mode, 0o700)
            files = members[1:]
            self.assertTrue(all(member.isfile() for member in files))
            self.assertTrue(all(member.mode == 0o600 for member in files))
            self.assertEqual(
                {member.name for member in files},
                {
                    runner.TRANSACTION_MEMBER,
                    *(("payload/" + name) for name in payload),
                    "payload/" + runner.CONFIG_MEMBER,
                    "payload/" + runner.CREDENTIALS_MEMBER,
                },
            )
        bootstrap = runner._bootstrap_source(
            payload_names=(
                *payload,
                runner.CONFIG_MEMBER,
                runner.CREDENTIALS_MEMBER,
            )
        )
        self.assertNotIn(secret, bootstrap)
        self.assertNotIn(
            hashlib.sha256(credentials).hexdigest(),
            bootstrap,
        )

    def test_target_and_wrapper_parse_as_python39(self) -> None:
        import ast

        for name in (
            "commission_pod3_frank_control_once.py",
            "run_pod3_frank_control_commission_once.py",
        ):
            path = SCRIPTS / name
            ast.parse(
                path.read_text(encoding="utf-8"),
                filename=str(path),
                feature_version=(3, 9),
            )


class DeploymentInputTests(unittest.TestCase):
    def make_inputs(
        self,
        root: pathlib.Path,
        *,
        username: str = runner.EXPECTED_BROKER_USERNAME,
        password: str = "a-strong-local-password-123",
        host: str = "192.168.10.2",
    ) -> tuple[bytes, bytes]:
        root.chmod(0o700)
        config = canonical({"broker_host": host, "broker_port": 1883})
        credentials = canonical(
            {"password": password, "username": username}
        )
        for name, data in (
            (runner.LOCAL_CONFIG_NAME, config),
            (runner.LOCAL_CREDENTIALS_NAME, credentials),
        ):
            path = root / name
            path.write_bytes(data)
            path.chmod(0o600)
        return config, credentials

    def test_exact_private_canonical_inputs_load(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            expected = self.make_inputs(root)
            with (
                mock.patch.object(runner, "LOCAL_DEPLOYMENT_DIR", root),
                mock.patch.object(
                    runner,
                    "_require_deployment_parent_chain",
                ),
                mock.patch.object(
                    runner,
                    "EXPECTED_LOCAL_UID",
                    os.geteuid(),
                ),
                mock.patch.object(
                    runner,
                    "EXPECTED_LOCAL_GID",
                    os.getegid(),
                ),
            ):
                self.assertEqual(runner._read_deployment_inputs(), expected)

    def test_metadata_endpoint_username_and_canonicality_fail_closed(
        self,
    ) -> None:
        cases = ("mode", "public-host", "username", "noncanonical")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                self.make_inputs(
                    root,
                    username=(
                        "wrong-account"
                        if case == "username"
                        else runner.EXPECTED_BROKER_USERNAME
                    ),
                    host="8.8.8.8" if case == "public-host" else "10.1.2.3",
                )
                if case == "mode":
                    (root / runner.LOCAL_CONFIG_NAME).chmod(0o640)
                if case == "noncanonical":
                    path = root / runner.LOCAL_CONFIG_NAME
                    path.write_text(
                        '{"broker_port": 1883, "broker_host": "10.1.2.3"}',
                        encoding="utf-8",
                    )
                    path.chmod(0o600)
                with (
                    mock.patch.object(
                        runner,
                        "LOCAL_DEPLOYMENT_DIR",
                        root,
                    ),
                    mock.patch.object(
                        runner,
                        "_require_deployment_parent_chain",
                    ),
                    mock.patch.object(
                        runner,
                        "EXPECTED_LOCAL_UID",
                        os.geteuid(),
                    ),
                    mock.patch.object(
                        runner,
                        "EXPECTED_LOCAL_GID",
                        os.getegid(),
                    ),
                ):
                    with self.assertRaises(
                        runner.FrankControlCommissionHostError
                    ):
                        runner._read_deployment_inputs()


class OutputBoundaryTests(unittest.TestCase):
    def success_result(self) -> subprocess.CompletedProcess:
        lines = [
            b"FRANK_CONTROL_COMMISSION_ACCOUNT=pass",
            b"FRANK_CONTROL_COMMISSION_BOOT_ENABLE=pass",
            b"FRANK_CONTROL_COMMISSION_BROKER_PROBE=pass",
            b"FRANK_CONTROL_COMMISSION_CLEANUP=pass",
            b"FRANK_CONTROL_COMMISSION_ESTOP_ALIVE=pass",
            b"FRANK_CONTROL_COMMISSION_ESTOP_DEAD=pass",
            b"FRANK_CONTROL_COMMISSION_EVIDENCE=retained-bounded",
            b"FRANK_CONTROL_COMMISSION_EXPIRY=pass",
            b"FRANK_CONTROL_COMMISSION_FAILURE=none",
            b"FRANK_CONTROL_COMMISSION_INSTALL=pass",
            b"FRANK_CONTROL_COMMISSION_LAST_STAGE=pass",
            b"FRANK_CONTROL_COMMISSION_MQTT_START=pass",
            b"FRANK_CONTROL_COMMISSION_READ_ONLY_PREFLIGHT=pass",
            b"FRANK_CONTROL_COMMISSION_RECOVERY=power-off-required",
            b"FRANK_CONTROL_COMMISSION_RESTART_RECOVERY=pass",
            b"FRANK_CONTROL_COMMISSION_START_LIMIT=pass",
            b"FRANK_CONTROL_COMMISSION_STATUS=pass",
            b"FRANK_CONTROL_COMMISSION_STOP=pass",
            b"FRANK_CONTROL_COMMISSION_WATCHDOG_DISPATCH=pass",
            b"FRANK_CONTROL_COMMISSION_STAGE_CLEANUP=pass",
        ]
        return subprocess.CompletedProcess(
            args=(),
            returncode=0,
            stdout=b"\n".join(lines) + b"\n",
            stderr=b"",
        )

    def test_success_requires_the_exact_fixed_multiset(self) -> None:
        result = self.success_result()
        self.assertTrue(runner._has_exact_success(result))
        self.assertTrue(runner._remote_output_is_allowlisted(result.stdout))
        result.stdout += b"FRANK_CONTROL_COMMISSION_STATUS=pass\n"
        self.assertFalse(runner._has_exact_success(result))

    def test_exact_success_accepts_the_reviewed_resume_disposition(
        self,
    ) -> None:
        result = self.success_result()
        result.stdout = result.stdout.replace(
            b"FRANK_CONTROL_COMMISSION_READ_ONLY_PREFLIGHT=pass\n",
            b"FRANK_CONTROL_COMMISSION_READ_ONLY_PREFLIGHT=resumed-pass\n",
        )
        self.assertTrue(runner._remote_output_is_allowlisted(result.stdout))
        self.assertTrue(runner._has_exact_success(result))

    def test_non_allowlisted_or_secret_output_is_rejected(self) -> None:
        self.assertFalse(
            runner._remote_output_is_allowlisted(
                b"FRANK_CONTROL_COMMISSION_STATUS=pass\n"
                b"password=secret\n"
            )
        )
        self.assertFalse(
            runner._remote_output_is_allowlisted(
                b"FRANK_CONTROL_COMMISSION_PRIVATE_VALUE=pass\n"
            )
        )
        self.assertFalse(
            runner._remote_output_is_allowlisted(
                b"FRANK_CONTROL_COMMISSION_STATUS=unknown\n"
            )
        )


FAKE_TRANSACTION = b"""#!/usr/bin/env python3
import os
import pathlib
import signal
import sys
import time

pathlib.Path(os.environ["FAKE_TRANSACTION_PID"]).write_text(
    str(os.getpid()), encoding="ascii"
)

def on_term(_number, _frame):
    raise SystemExit(143)

signal.signal(signal.SIGTERM, on_term)
while True:
    time.sleep(1)
"""


class BootstrapSignalTests(unittest.TestCase):
    def make_archive(self) -> tuple[bytes, dict[str, bytes]]:
        payload = {"file{:02d}".format(index): b"x" for index in range(31)}
        archive = runner._build_archive(
            FAKE_TRANSACTION,
            payload,
            b"{}\n",
            b"{}\n",
        )
        return archive, payload

    def run_signal_case(self, signum: int, process_group: bool) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            stage = root / "stage"
            transaction = root / "transaction.py"
            pid_file = root / "transaction.pid"
            archive, payload = self.make_archive()
            bootstrap = runner._bootstrap_source(
                payload_names=(
                    *payload,
                    runner.CONFIG_MEMBER,
                    runner.CREDENTIALS_MEMBER,
                ),
                transaction_hash=hashlib.sha256(
                    FAKE_TRANSACTION
                ).hexdigest(),
                stage_root=str(stage),
                transaction_path=str(transaction),
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
                transaction_timeout_seconds=60,
                kill_after_seconds=2,
            )
            syntax = subprocess.run(
                ["/bin/sh", "-n"],
                input=bootstrap.encode("ascii"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(syntax.returncode, 0, syntax.stderr)
            process = subprocess.Popen(
                ["/bin/sh", "-c", bootstrap],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={
                    **os.environ,
                    "FAKE_TRANSACTION_PID": str(pid_file),
                },
                start_new_session=True,
            )
            transaction_pid = None
            try:
                assert process.stdin is not None
                process.stdin.write(archive)
                process.stdin.close()
                deadline = time.monotonic() + 5.0
                pid_text = ""
                while time.monotonic() < deadline:
                    try:
                        pid_text = pid_file.read_text(
                            encoding="ascii"
                        )
                    except FileNotFoundError:
                        pid_text = ""
                    if pid_text.isdigit():
                        break
                    time.sleep(0.01)
                self.assertTrue(pid_text.isdigit())
                transaction_pid = int(pid_text)
                if process_group:
                    os.killpg(process.pid, signum)
                else:
                    os.kill(process.pid, signum)
                self.assertEqual(
                    process.wait(timeout=5.0),
                    128 + signum,
                )
                assert process.stdout is not None
                assert process.stderr is not None
                output = process.stdout.read() + process.stderr.read()
                self.assertIn(
                    b"FRANK_CONTROL_COMMISSION_STAGE_CLEANUP=pass\n",
                    output,
                )
                self.assertFalse(stage.exists())
                self.assertFalse(transaction.exists())
                with self.assertRaises(ProcessLookupError):
                    os.kill(transaction_pid, 0)
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=3.0)
                for stream in (
                    process.stdin,
                    process.stdout,
                    process.stderr,
                ):
                    if stream is not None and not stream.closed:
                        stream.close()

    def test_all_signals_cleanup_for_direct_and_group_delivery(self) -> None:
        for process_group in (False, True):
            for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
                with self.subTest(
                    process_group=process_group,
                    signum=signum,
                ):
                    self.run_signal_case(signum, process_group)


if __name__ == "__main__":
    unittest.main()
