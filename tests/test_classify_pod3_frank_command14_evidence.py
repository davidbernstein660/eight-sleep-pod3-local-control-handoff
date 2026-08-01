import ast
import contextlib
import importlib.util
import io
import os
import pathlib
import tempfile
import unittest
from unittest import mock


SCRIPT_PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "scripts"
    / "classify_pod3_frank_command14_evidence.py"
)
SPEC = importlib.util.spec_from_file_location(
    "classify_pod3_frank_command14_evidence",
    SCRIPT_PATH,
)
classifier = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(classifier)


class Command14EvidenceClassifierTests(unittest.TestCase):
    def fixture(self, data=b""):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = pathlib.Path(temporary.name)
        private = base / "private"
        evidence = private / "command14-evidence"
        private.mkdir(mode=0o700)
        evidence.mkdir(mode=0o700)
        path = evidence / "latest-journal.log"
        path.write_bytes(data)
        path.chmod(0o600)
        return path

    def read_fixture(self, path):
        return classifier._read_evidence(
            path,
            expected_uid=os.geteuid(),
            expected_gid=os.getegid(),
        )

    def test_reads_exact_private_metadata_without_disclosure(self):
        private = b"private-hostname PRIVATE-DEVICE-ID\n"
        path = self.fixture(private)
        self.assertEqual(self.read_fixture(path), private)

    def test_rejects_symlink_and_wrong_file_mode(self):
        path = self.fixture(b"evidence\n")
        link_directory = path.parent.parent / "link-evidence"
        link_directory.mkdir(mode=0o700)
        link = link_directory / "latest-journal.log"
        link.symlink_to(path)
        with self.assertRaises(classifier.EvidenceClassifierError):
            classifier._read_evidence(
                link,
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
            )
        path.chmod(0o640)
        with self.assertRaises(classifier.EvidenceClassifierError):
            self.read_fixture(path)

    def test_rejects_wrong_directory_mode_and_oversize(self):
        path = self.fixture(b"evidence\n")
        path.parent.chmod(0o755)
        with self.assertRaises(classifier.EvidenceClassifierError):
            self.read_fixture(path)
        path.parent.chmod(0o700)
        path.write_bytes(b"x" * (classifier.MAX_EVIDENCE_BYTES + 1))
        path.chmod(0o600)
        with self.assertRaises(classifier.EvidenceClassifierError):
            self.read_fixture(path)

    def test_counts_only_exact_reviewed_tokens(self):
        data = (
            b"prefix "
            b"FRANK_READ_ONLY_POLL_FAILURE="
            b"FrankProtocolError:command14-protocol-invalid\n"
            b"FRANK_READ_ONLY_FATAL="
            b"FrankProtocolError:command14-protocol-invalid\n"
            b"PRIVATE-HOST PRIVATE-STATUS-VALUE\n"
        )
        counts, classification = classifier._classify(data)
        self.assertEqual(counts["POLL_PROTOCOL_COUNT"], 1)
        self.assertEqual(counts["FATAL_PROTOCOL_COUNT"], 1)
        self.assertEqual(sum(counts.values()), 2)
        self.assertEqual(classification, "protocol")

    def test_classification_can_be_transport_mixed_or_indeterminate(self):
        transport = classifier.TOKENS[1][1]
        protocol = classifier.TOKENS[0][1]
        for data, expected in (
            (transport, "transport"),
            (transport + b"\n" + protocol, "mixed"),
            (b"arbitrary private journal data", "indeterminate"),
        ):
            with self.subTest(expected=expected):
                _counts, actual = classifier._classify(data)
                self.assertEqual(actual, expected)

    def test_rejects_unbounded_recognized_token_count(self):
        data = (classifier.TOKENS[0][1] + b"\n") * 201
        with self.assertRaises(classifier.EvidenceClassifierError):
            classifier._classify(data)
        data = (
            (classifier.TOKENS[0][1] + b"\n") * 101
            + (classifier.TOKENS[1][1] + b"\n") * 100
        )
        with self.assertRaises(classifier.EvidenceClassifierError):
            classifier._classify(data)

    def test_success_output_is_exact_and_never_contains_evidence(self):
        private = (
            b"PRIVATE-HOST PRIVATE-STATUS-VALUE\n"
            + classifier.TOKENS[1][1]
            + b"\n"
        )
        output = io.StringIO()
        with mock.patch.object(
            classifier.os,
            "geteuid",
            return_value=0,
        ), mock.patch.object(
            classifier.os,
            "getegid",
            return_value=0,
        ), mock.patch.object(
            classifier,
            "_read_evidence",
            return_value=private,
        ), contextlib.redirect_stdout(output):
            status = classifier.main(
                ["classifier", classifier.EXECUTE_TOKEN]
            )
        self.assertEqual(status, 0)
        lines = output.getvalue().splitlines()
        self.assertEqual(len(lines), 10)
        self.assertEqual(
            lines,
            [
                "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA=1",
                "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS=pass",
                "FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE=not-retained",
                "FRANK_COMMAND14_EVIDENCE_POLL_PROTOCOL_COUNT=0",
                "FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT=1",
                "FRANK_COMMAND14_EVIDENCE_FATAL_PROTOCOL_COUNT=0",
                "FRANK_COMMAND14_EVIDENCE_FATAL_TRANSPORT_COUNT=0",
                "FRANK_COMMAND14_EVIDENCE_FATAL_SERVICE_BOUNDARY_COUNT=0",
                "FRANK_COMMAND14_EVIDENCE_FATAL_OPERATING_SYSTEM_COUNT=0",
                "FRANK_COMMAND14_EVIDENCE_CLASSIFICATION=transport",
            ],
        )
        self.assertNotIn("PRIVATE", output.getvalue())

    def test_invalid_arguments_and_unsafe_evidence_fail_fixed(self):
        for argv, error, expected_status, expected_reason in (
            (
                ["classifier"],
                None,
                64,
                "invalid-arguments",
            ),
            (
                ["classifier", classifier.EXECUTE_TOKEN],
                classifier.EvidenceClassifierError("private detail"),
                1,
                "unsafe-evidence",
            ),
        ):
            with self.subTest(reason=expected_reason):
                output = io.StringIO()
                patches = [
                    mock.patch.object(
                        classifier.os,
                        "geteuid",
                        return_value=0,
                    ),
                    mock.patch.object(
                        classifier.os,
                        "getegid",
                        return_value=0,
                    ),
                ]
                if error is not None:
                    patches.append(
                        mock.patch.object(
                            classifier,
                            "_read_evidence",
                            side_effect=error,
                        )
                    )
                with patches[0], patches[1]:
                    if len(patches) == 3:
                        with patches[2], contextlib.redirect_stdout(output):
                            status = classifier.main(argv)
                    else:
                        with contextlib.redirect_stdout(output):
                            status = classifier.main(argv)
                self.assertEqual(status, expected_status)
                self.assertEqual(
                    output.getvalue().splitlines()[-1],
                    "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_REASON={}".format(
                        expected_reason
                    ),
                )
                self.assertNotIn("private detail", output.getvalue())

    def test_requires_root_before_reading_evidence(self):
        output = io.StringIO()
        with mock.patch.object(
            classifier.os,
            "geteuid",
            return_value=1000,
        ), mock.patch.object(
            classifier,
            "_read_evidence",
        ) as read_evidence, contextlib.redirect_stdout(output):
            status = classifier.main(
                ["classifier", classifier.EXECUTE_TOKEN]
            )
        self.assertEqual(status, 1)
        read_evidence.assert_not_called()
        self.assertIn(
            "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_REASON=not-root",
            output.getvalue(),
        )

    def test_source_parses_as_python39(self):
        ast.parse(
            SCRIPT_PATH.read_text(encoding="utf-8"),
            filename=str(SCRIPT_PATH),
            feature_version=(3, 9),
        )

    def test_source_has_no_write_service_or_volatile_status_path(self):
        text = SCRIPT_PATH.read_text(encoding="utf-8")
        for forbidden in (
            "subprocess",
            "os.write",
            "O_WR",
            "unlink",
            "systemctl",
            "journalctl",
            "/run/eight-local/frank-status.json",
        ):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
