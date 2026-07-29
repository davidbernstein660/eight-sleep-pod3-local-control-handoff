#!/usr/bin/env python3
"""Host-only consistency tests for the telemetry-only MQTT contract."""

import json
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/home-assistant-mqtt-contract.md"
FIXTURES = ROOT / "fixtures/mqtt/pod3-telemetry-v1-golden.json"

EXPECTED_TOPIC_SUFFIXES = {
    "availability/bridge",
    "availability/link",
    "availability/temperature",
    "status/bridge",
    "status/link",
    "status/application",
    "telemetry/temperatures",
    "event/diagnostic",
}


def _reject_constant(value):
    raise ValueError("non-finite JSON constant: {}".format(value))


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: {}".format(key))
        result[key] = value
    return result


def strict_json_loads(payload):
    return json.loads(
        payload,
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
    )


class HomeAssistantMqttContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract_text = CONTRACT.read_text(encoding="utf-8")
        cls.fixture_bytes = FIXTURES.read_bytes()
        cls.fixtures = strict_json_loads(cls.fixture_bytes.decode("utf-8"))

    def test_contract_and_fixture_versions_match(self):
        self.assertEqual(
            self.fixtures["source_contract_version"],
            "0.1.0-draft.3",
        )
        self.assertEqual(
            self.fixtures["wire_schema"],
            "pod3.telemetry.v1",
        )
        self.assertEqual(
            self.fixtures["fixture_format"],
            "pod3.telemetry.golden.v1",
        )
        self.assertIn(
            "document_contract_version: 0.1.0-draft.3",
            self.contract_text,
        )
        self.assertIn(
            "wire_schema: pod3.telemetry.v1",
            self.contract_text,
        )

    def test_contract_fences_and_json_examples_are_valid(self):
        self.assertEqual(self.contract_text.count("```") % 2, 0)
        blocks = re.findall(
            r"```json\n(.*?)\n```",
            self.contract_text,
            re.DOTALL,
        )
        self.assertGreaterEqual(len(blocks), 7)
        for index, block in enumerate(blocks):
            with self.subTest(block=index):
                self.assertIsInstance(strict_json_loads(block), dict)

    def test_exact_eight_topic_suffixes(self):
        suffixes = self.fixtures["topic_suffixes"]
        self.assertEqual(len(suffixes), 8)
        self.assertEqual(len(set(suffixes)), 8)
        self.assertEqual(set(suffixes), EXPECTED_TOPIC_SUFFIXES)
        self.assertNotIn("/config", "\n".join(suffixes))
        for suffix in suffixes:
            self.assertIn("<base>/{}".format(suffix), self.contract_text)

    def test_no_pod_discovery_topic_or_config_key(self):
        self.assertNotIn(
            "<discovery_prefix>/device/",
            self.contract_text,
        )
        self.assertNotIn(
            '"discovery_prefix":',
            self.contract_text,
        )
        self.assertIn(
            "There is no MQTT Discovery publication.",
            self.contract_text,
        )

    def test_fixture_case_ids_are_unique_and_topics_are_exact(self):
        cases = self.fixtures["cases"]
        ids = [case["id"] for case in cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 20)
        for case in cases:
            self.assertIn(case["topic_suffix"], EXPECTED_TOPIC_SUFFIXES)
            self.assertIn(case["contract_result"], {"accept", "reject"})
            self.assertIsInstance(case["retain"], bool)
            self.assertIsInstance(case["payload"], str)
            self.assertLessEqual(
                len(case["payload"].encode("utf-8")),
                self.fixtures["limits"]["max_payload_bytes"],
            )

    def test_json_parse_expectations_are_true(self):
        for case in self.fixtures["cases"]:
            if case["encoding"] != "json":
                continue
            with self.subTest(case=case["id"]):
                if case["json_parse"] == "reject":
                    with self.assertRaises((ValueError, json.JSONDecodeError)):
                        strict_json_loads(case["payload"])
                else:
                    value = strict_json_loads(case["payload"])
                    self.assertIsInstance(value, dict)
                    self.assertLessEqual(
                        len(value),
                        self.fixtures["limits"]["max_object_keys"],
                    )
                    if case["contract_result"] == "accept":
                        for field_value in value.values():
                            self.assertFalse(
                                isinstance(field_value, (dict, list)),
                                case["id"],
                            )

    def test_accepted_json_payloads_use_exact_schema(self):
        for case in self.fixtures["cases"]:
            if (
                case["encoding"] == "json"
                and case["contract_result"] == "accept"
            ):
                with self.subTest(case=case["id"]):
                    value = strict_json_loads(case["payload"])
                    self.assertEqual(
                        value.get("schema"),
                        "pod3.telemetry.v1",
                    )

    def test_retain_policy_overrides_are_only_negative_tests(self):
        overrides = [
            case
            for case in self.fixtures["cases"]
            if "producer_publish_result" in case
        ]
        self.assertEqual(len(overrides), 4)
        for case in overrides:
            self.assertTrue(case["retain"])
            self.assertEqual(case["contract_result"], "accept")
            self.assertEqual(case["producer_publish_result"], "reject")
            self.assertEqual(case["ha_effect"], "ignore_positive")

    def test_fixture_has_no_secret_or_private_address_material(self):
        text = self.fixture_bytes.decode("utf-8")
        for forbidden in (
            "BEGIN OPENSSH",
            "ssh-ed25519 AAAA",
            '"password"',
            '"username"',
            "broker_host",
            "192.168.",
            "10.0.",
            "172.16.",
        ):
            self.assertNotIn(forbidden, text)
        self.assertIsNone(
            re.search(r"\b[0-9a-f]{12}\b", text, re.IGNORECASE),
            "fixture must not contain a MAC-like 12-hex identifier",
        )


if __name__ == "__main__":
    unittest.main()
