#!/usr/bin/env python3
"""Host-only tests for the update-evidence classifier and its wrapper."""

from __future__ import annotations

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


classifier = load(
    "classify_pod3_frank_update_evidence_once",
    "classify_pod3_frank_update_evidence_once.py",
)
wrapper = load(
    "run_pod3_frank_update_evidence_classifier_once",
    "run_pod3_frank_update_evidence_classifier_once.py",
)


def journal(*lines: bytes) -> bytes:
    return b"\n".join(lines) + b"\n"


class ClassifierTests(unittest.TestCase):
    def test_own_lines_are_anchored_but_excluded_from_keywords(self) -> None:
        data = journal(
            b"host svc[1]: FRANK_CONTROL_NATIVE_FAILURE="
            b"native-prime-confirm-mismatch",
            b"host svc[1]: FRANK_CONTROL_NATIVE_RECOVERY=confirmed",
            b"host systemd[1]: Started bridge unit.",
        )
        result = classifier._classify(data)
        self.assertEqual(result["OWN_PRIME_MISMATCH"], "present")
        self.assertEqual(result["OWN_NATIVE_FAILURE"], "present")
        # "prime" appears only inside this repository's own token line and
        # must not count as a foreign keyword.
        self.assertEqual(result["KEYWORD_PRIME"], "zero")
        self.assertEqual(result["FOREIGN_LINES"], "upto-fifty")

    def test_foreign_keywords_bucket_case_insensitively(self) -> None:
        data = journal(
            b"host frank[9]: FW: Prime request ignored",
            b"host frank[9]: FW: pump interlock",
            b"host frank[9]: FW: PUMP again",
            b"host frank[9]: unknown command",
        )
        result = classifier._classify(data)
        self.assertEqual(result["KEYWORD_PRIME"], "one")
        self.assertEqual(result["KEYWORD_PUMP"], "few")
        self.assertEqual(result["KEYWORD_FIRMWARE"], "few")
        self.assertEqual(result["KEYWORD_REJECTION"], "one")
        self.assertEqual(result["OWN_PRIME_MISMATCH"], "absent")

    def test_emitted_vocabulary_is_exactly_the_wrapper_allowlist(
        self,
    ) -> None:
        result = classifier._classify(journal(b"host x[1]: quiet"))
        keys = {"CLASSIFIER_SCHEMA", "CLASSIFIER_STATUS"} | set(result)
        self.assertEqual(keys, set(wrapper.EXPECTED_VALUES))
        for key, value in result.items():
            self.assertIn(value, wrapper.EXPECTED_VALUES[key])

    def test_oversized_line_count_fails_closed(self) -> None:
        data = b"line\n" * (classifier.MAX_LINES + 1)
        with self.assertRaises(classifier.EvidenceClassifierError):
            classifier._classify(data)


class WrapperTests(unittest.TestCase):
    def test_pins_match_repository_sources(self) -> None:
        self.assertEqual(
            hashlib.sha256(
                (SCRIPTS / "classify_pod3_frank_update_evidence_once.py")
                .read_bytes()
            ).hexdigest(),
            wrapper.CLASSIFIER_SOURCE_SHA256,
        )
        self.assertEqual(
            hashlib.sha256(
                (SCRIPTS / "run_pod3_frank_installed_command14_once.py")
                .read_bytes()
            ).hexdigest(),
            wrapper.SSH_BOUNDARY_SOURCE_SHA256,
        )

    def test_summary_validation_is_closed(self) -> None:
        result = classifier._classify(journal(b"host x[1]: quiet"))
        lines = ["FRANK_UPDATE_EVIDENCE_CLASSIFIER_SCHEMA=1",
                 "FRANK_UPDATE_EVIDENCE_CLASSIFIER_STATUS=pass"]
        for key in sorted(result):
            lines.append(
                "FRANK_UPDATE_EVIDENCE_{}={}".format(key, result[key])
            )
        valid = ("\n".join(lines) + "\n").encode("ascii")
        values = wrapper._parse_summary(valid)
        self.assertEqual(values["CLASSIFIER_STATUS"], "pass")
        for invalid in (
            b"",
            valid + b"raw journal line\n",
            valid.replace(b"=pass", b"=maybe", 1),
            valid + b"FRANK_UPDATE_EVIDENCE_EXTRA=zero\n",
        ):
            with self.subTest(invalid=invalid[:40]):
                with self.assertRaises(wrapper.EvidenceHostError):
                    wrapper._parse_summary(invalid)

    def test_wrapper_is_read_only_by_construction(self) -> None:
        source = (
            SCRIPTS / "run_pod3_frank_update_evidence_classifier_once.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "tarfile",
            "systemctl",
            "tar -xf",
            "os.replace",
            "ControlRequest",
            "credentials",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
