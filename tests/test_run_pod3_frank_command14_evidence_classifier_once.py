import ast
import hashlib
import importlib.util
import io
import os
import pathlib
import subprocess
import unittest
from unittest import mock


SCRIPT_PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_pod3_frank_command14_evidence_classifier_once.py"
)
SPEC = importlib.util.spec_from_file_location(
    "run_pod3_frank_command14_evidence_classifier_once",
    SCRIPT_PATH,
)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class Capture:
    def __init__(self):
        self.buffer = io.BytesIO()

    def write(self, value):
        self.buffer.write(value.encode("utf-8"))
        return len(value)

    def flush(self):
        return None

    def getvalue(self):
        return self.buffer.getvalue()


class Command14EvidenceClassifierHostTests(unittest.TestCase):
    def summary(self, **overrides):
        values = {
            "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA": "1",
            "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS": "pass",
            "FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE": "not-retained",
            "FRANK_COMMAND14_EVIDENCE_POLL_PROTOCOL_COUNT": "0",
            "FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT": "6",
            "FRANK_COMMAND14_EVIDENCE_FATAL_PROTOCOL_COUNT": "0",
            "FRANK_COMMAND14_EVIDENCE_FATAL_TRANSPORT_COUNT": "0",
            "FRANK_COMMAND14_EVIDENCE_FATAL_SERVICE_BOUNDARY_COUNT": "0",
            "FRANK_COMMAND14_EVIDENCE_FATAL_OPERATING_SYSTEM_COUNT": "0",
            "FRANK_COMMAND14_EVIDENCE_CLASSIFICATION": "transport",
        }
        values.update(overrides)
        return "".join(
            "{}={}\n".format(key, value)
            for key, value in values.items()
        ).encode("ascii")

    def test_classifier_source_pin_is_current(self):
        source = runner.CLASSIFIER_SOURCE.read_bytes()
        self.assertEqual(
            hashlib.sha256(source).hexdigest(),
            runner.CLASSIFIER_SOURCE_SHA256,
        )
        self.assertLessEqual(len(source), runner.MAX_CLASSIFIER_BYTES)

    def test_fixed_ssh_boundary_has_no_forwarding_or_host_fallback(self):
        argv = runner._ssh_argv()
        self.assertEqual(argv[0], "/usr/bin/ssh")
        self.assertEqual(argv[-2], "rewt@192.168.37.49")
        self.assertEqual(argv[-1], runner.REMOTE_COMMAND)
        self.assertIn("StrictHostKeyChecking=yes", argv)
        self.assertIn(
            "UserKnownHostsFile={}".format(runner.KNOWN_HOSTS),
            argv,
        )
        self.assertIn("GlobalKnownHostsFile=/dev/null", argv)
        self.assertIn("ClearAllForwardings=yes", argv)
        self.assertIn("ForwardAgent=no", argv)
        self.assertIn("ProxyCommand=none", argv)
        self.assertEqual(
            runner.REMOTE_COMMAND,
            "sudo -n /usr/bin/python3 -B - "
            "--classify-reviewed-command14-evidence",
        )
        for forbidden in (
            "journalctl",
            "systemctl",
            "install",
            "unlink",
            "rm ",
            "cat ",
        ):
            self.assertNotIn(forbidden, runner.REMOTE_COMMAND)

    def test_remote_run_streams_only_classifier_source(self):
        source = b"reviewed classifier source\n"
        completed = subprocess.CompletedProcess(
            args=runner._ssh_argv(),
            returncode=0,
            stdout=self.summary(),
            stderr=b"",
        )
        with mock.patch.object(
            runner.subprocess,
            "run",
            return_value=completed,
        ) as run:
            result = runner._run_remote(source)
        self.assertIs(result, completed)
        _args, kwargs = run.call_args
        self.assertEqual(kwargs["input"], source)
        self.assertEqual(kwargs["timeout"], runner.SSH_TIMEOUT_SECONDS)
        self.assertEqual(kwargs["stdout"], subprocess.PIPE)
        self.assertEqual(kwargs["stderr"], subprocess.PIPE)

    def test_parser_accepts_exact_summary_and_indeterminate(self):
        parsed = runner._parse_summary(self.summary())
        self.assertEqual(
            parsed["FRANK_COMMAND14_EVIDENCE_CLASSIFICATION"],
            "transport",
        )
        indeterminate = self.summary(
            FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT="0",
            FRANK_COMMAND14_EVIDENCE_CLASSIFICATION="indeterminate",
        )
        self.assertEqual(
            runner._parse_summary(indeterminate)[
                "FRANK_COMMAND14_EVIDENCE_CLASSIFICATION"
            ],
            "indeterminate",
        )

    def test_parser_rejects_unknown_duplicate_and_noncanonical_values(self):
        cases = (
            self.summary() + b"UNEXPECTED=value\n",
            self.summary().replace(
                b"FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA=1\n",
                b"FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA=1\n"
                b"FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA=1\n",
            ),
            self.summary(
                FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT="06",
            ),
            self.summary(
                FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT="201",
            ),
            self.summary(
                FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE="four-key",
            ),
            self.summary(
                FRANK_COMMAND14_EVIDENCE_CLASSIFICATION="protocol",
            ),
            b"PRIVATE RAW JOURNAL\n",
        )
        for index, data in enumerate(cases):
            with self.subTest(index=index):
                with self.assertRaises(runner.EvidenceHostError):
                    runner._parse_summary(data)

    def test_invalid_argument_rejects_before_platform_access(self):
        stdout = Capture()
        stderr = Capture()
        with mock.patch.object(
            runner.os,
            "geteuid",
            side_effect=AssertionError("platform access"),
        ), mock.patch.object(
            runner.sys,
            "stdout",
            stdout,
        ), mock.patch.object(
            runner.sys,
            "stderr",
            stderr,
        ):
            status = runner.main(["runner"])
        self.assertEqual(status, 64)
        self.assertEqual(stdout.getvalue(), b"")
        self.assertIn(
            b"FRANK_COMMAND14_EVIDENCE_HOST_REASON=invalid-arguments\n",
            stderr.getvalue(),
        )

    def test_success_emits_only_validated_summary_and_host_result(self):
        summary = self.summary()
        completed = subprocess.CompletedProcess(
            args=runner._ssh_argv(),
            returncode=0,
            stdout=summary,
            stderr=b"",
        )
        classifier_source = runner.CLASSIFIER_SOURCE.read_bytes()
        pin_values = (
            b"known hosts",
            b"ssh-ed25519 PUBLIC owner\n",
            classifier_source,
        )
        stdout = Capture()
        stderr = Capture()
        with mock.patch.object(
            runner.os,
            "geteuid",
            return_value=0,
        ), mock.patch.object(
            runner,
            "_require_pin",
            side_effect=pin_values,
        ), mock.patch.object(
            runner,
            "_require_owner_agent_key",
        ), mock.patch.object(
            runner,
            "_run_remote",
            return_value=completed,
        ) as remote, mock.patch.object(
            runner.sys,
            "stdout",
            stdout,
        ), mock.patch.object(
            runner.sys,
            "stderr",
            stderr,
        ):
            status = runner.main(["runner", runner.EXECUTE_TOKEN])
        self.assertEqual(status, 0)
        remote.assert_called_once_with(classifier_source)
        self.assertEqual(stderr.getvalue(), b"")
        self.assertEqual(
            stdout.getvalue(),
            summary
            + b"FRANK_COMMAND14_EVIDENCE_HOST_STATUS=pass\n"
            + b"FRANK_COMMAND14_EVIDENCE_HOST_RECOVERY=no-target-change\n",
        )

    def test_remote_failure_never_emits_remote_private_streams(self):
        completed = subprocess.CompletedProcess(
            args=runner._ssh_argv(),
            returncode=1,
            stdout=b"PRIVATE-STATUS-VALUE\n",
            stderr=b"PRIVATE-HOSTNAME\n",
        )
        classifier_source = runner.CLASSIFIER_SOURCE.read_bytes()
        stdout = Capture()
        stderr = Capture()
        with mock.patch.object(
            runner.os,
            "geteuid",
            return_value=0,
        ), mock.patch.object(
            runner,
            "_require_pin",
            side_effect=(
                b"known hosts",
                b"ssh-ed25519 PUBLIC owner\n",
                classifier_source,
            ),
        ), mock.patch.object(
            runner,
            "_require_owner_agent_key",
        ), mock.patch.object(
            runner,
            "_run_remote",
            return_value=completed,
        ), mock.patch.object(
            runner.sys,
            "stdout",
            stdout,
        ), mock.patch.object(
            runner.sys,
            "stderr",
            stderr,
        ):
            status = runner.main(["runner", runner.EXECUTE_TOKEN])
        self.assertEqual(status, 1)
        combined = stdout.getvalue() + stderr.getvalue()
        self.assertNotIn(b"PRIVATE", combined)
        self.assertIn(
            b"FRANK_COMMAND14_EVIDENCE_HOST_REASON="
            b"remote-classifier-failed\n",
            combined,
        )

    def test_local_pin_failure_never_contacts_target(self):
        stdout = Capture()
        stderr = Capture()
        with mock.patch.object(
            runner.os,
            "geteuid",
            return_value=0,
        ), mock.patch.object(
            runner,
            "_require_pin",
            side_effect=runner.EvidenceHostError("private path"),
        ), mock.patch.object(
            runner,
            "_run_remote",
        ) as remote, mock.patch.object(
            runner.sys,
            "stdout",
            stdout,
        ), mock.patch.object(
            runner.sys,
            "stderr",
            stderr,
        ):
            status = runner.main(["runner", runner.EXECUTE_TOKEN])
        self.assertEqual(status, 1)
        remote.assert_not_called()
        self.assertNotIn(
            b"private path",
            stdout.getvalue() + stderr.getvalue(),
        )

    def test_source_parses_as_python39(self):
        ast.parse(
            SCRIPT_PATH.read_text(encoding="utf-8"),
            filename=str(SCRIPT_PATH),
            feature_version=(3, 9),
        )


if __name__ == "__main__":
    unittest.main()
