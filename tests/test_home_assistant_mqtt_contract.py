#!/usr/bin/env python3
"""Host-only consistency tests for the telemetry-only MQTT contract."""

from decimal import Decimal
import json
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/home-assistant-mqtt-contract.md"
FIXTURES = ROOT / "fixtures/mqtt/pod3-telemetry-v1-golden.json"

WIRE_SCHEMA = "pod3.telemetry.v1"
UINT64_MAX = (1 << 64) - 1
MAX_JSON_NUMBER_MAGNITUDE = Decimal("1e308")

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
AVAILABILITY_TOPICS = {
    "availability/bridge",
    "availability/link",
    "availability/temperature",
}
STATUS_TOPICS = {
    "status/bridge",
    "status/link",
    "status/application",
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


def json_syntax_loads(payload):
    """Parse exact JSON syntax without binary-float rounding."""
    return json.loads(
        payload,
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
        parse_float=Decimal,
    )


def _materialize_case(case):
    representations = [
        key
        for key in ("payload_utf8", "payload_hex", "payload_utf8_fill")
        if key in case
    ]
    if len(representations) != 1:
        raise ValueError("case must have exactly one wire representation")

    representation = representations[0]
    if representation == "payload_utf8":
        value = case[representation]
        if not isinstance(value, str):
            raise ValueError("payload_utf8 must be a string")
        return value.encode("utf-8")

    if representation == "payload_hex":
        value = case[representation]
        if (
            not isinstance(value, str)
            or len(value) % 2
            or re.fullmatch(r"[0-9a-f]*", value) is None
        ):
            raise ValueError("payload_hex must be even-length lowercase hex")
        return bytes.fromhex(value)

    recipe = case[representation]
    if not isinstance(recipe, dict) or set(recipe) != {
        "prefix",
        "fill_ascii",
        "count",
        "suffix",
    }:
        raise ValueError("invalid payload_utf8_fill recipe")
    if (
        not isinstance(recipe["prefix"], str)
        or not isinstance(recipe["suffix"], str)
        or not isinstance(recipe["fill_ascii"], str)
        or len(recipe["fill_ascii"].encode("ascii")) != 1
        or type(recipe["count"]) is not int
        or recipe["count"] < 0
    ):
        raise ValueError("invalid payload_utf8_fill fields")
    return (
        recipe["prefix"].encode("utf-8")
        + recipe["fill_ascii"].encode("ascii") * recipe["count"]
        + recipe["suffix"].encode("utf-8")
    )


def _strict_wire_text(raw, limits):
    if not isinstance(raw, bytes):
        raise ValueError("wire payload must be bytes")
    if not 1 <= len(raw) <= limits["max_payload_bytes"]:
        raise ValueError("wire payload byte length out of range")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("UTF-8 BOM forbidden")
    return raw.decode("utf-8", errors="strict")


def _strict_wire_json(raw, limits):
    text = _strict_wire_text(raw, limits)
    value = json_syntax_loads(text)
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value must be an object")
    if len(value) > limits["max_object_keys"]:
        raise ValueError("too many top-level keys")
    for field_value in value.values():
        if isinstance(field_value, (dict, list)):
            raise ValueError("structured field value forbidden")
        if isinstance(field_value, Decimal):
            if (
                not field_value.is_finite()
                or abs(field_value) > MAX_JSON_NUMBER_MAGNITUDE
            ):
                raise ValueError("JSON number magnitude invalid")
    return value


def _require_uint(value, minimum=0):
    if type(value) is not int or not minimum <= value <= UINT64_MAX:
        raise ValueError("unsigned integer invalid")


def _require_ascii(value):
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 64
        or not value.isascii()
        or not value.isprintable()
    ):
        raise ValueError("printable ASCII string invalid")


def _require_common(value):
    if value.get("schema") != WIRE_SCHEMA:
        raise ValueError("schema mismatch")
    session_id = value.get("session_id")
    if (
        not isinstance(session_id, str)
        or re.fullmatch(r"[0-9a-f]{32}", session_id) is None
    ):
        raise ValueError("session_id invalid")
    _require_uint(value.get("mqtt_connection_seq"), minimum=1)


def _require_keys(value, required):
    if not required.issubset(value):
        raise ValueError("missing required field")


def _validate_bridge(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "status_seq",
        "state",
        "bridge_version",
        "uptime_s",
        "mqtt_cutoff_frame_seq",
        "broker_fault_total",
        "last_broker_fault",
        "diagnostic_event_drop_total",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["status_seq"], minimum=1)
    if value["state"] not in {"starting", "running", "fault", "stopping"}:
        raise ValueError("bridge state invalid")
    _require_ascii(value["bridge_version"])
    for field in (
        "uptime_s",
        "mqtt_cutoff_frame_seq",
        "broker_fault_total",
        "diagnostic_event_drop_total",
    ):
        _require_uint(value[field])
    if value["last_broker_fault"] not in {
        "none",
        "connect_timeout",
        "puback_timeout",
        "transport_lost",
        "protocol_error",
    }:
        raise ValueError("broker fault enum invalid")


def _validate_age(value, nullable):
    if value is None and nullable:
        return
    if type(value) is not int or not 0 <= value <= 3_600_000:
        raise ValueError("age invalid")


def _validate_link(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "status_seq",
        "state",
        "frame_seq",
        "mqtt_cutoff_frame_seq",
        "last_valid_frame_age_ms",
        "last_temperature_frame_age_ms",
        "temperature_quality",
        "temperature_frame_seq",
        "crc_error_total",
        "shape_error_total",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["status_seq"], minimum=1)
    if value["state"] not in {"synchronizing", "healthy", "stale", "fault"}:
        raise ValueError("link state invalid")
    if value["temperature_quality"] not in {
        "not_observed",
        "settling",
        "valid",
        "unavailable",
    }:
        raise ValueError("temperature quality invalid")
    for field in (
        "frame_seq",
        "mqtt_cutoff_frame_seq",
        "crc_error_total",
        "shape_error_total",
    ):
        _require_uint(value[field])
    _validate_age(value["last_valid_frame_age_ms"], nullable=True)
    _validate_age(value["last_temperature_frame_age_ms"], nullable=True)
    if value["temperature_frame_seq"] is not None:
        _require_uint(value["temperature_frame_seq"])
    if value["frame_seq"] < value["mqtt_cutoff_frame_seq"]:
        raise ValueError("frame before cutoff")
    if value["state"] == "healthy":
        if (
            value["frame_seq"] <= value["mqtt_cutoff_frame_seq"]
            or value["last_valid_frame_age_ms"] is None
            or value["last_valid_frame_age_ms"] >= 30_000
        ):
            raise ValueError("healthy cross-field invariant invalid")
    if value["state"] == "stale" and (
        value["last_valid_frame_age_ms"] is None
        or value["last_valid_frame_age_ms"] < 30_000
    ):
        raise ValueError("stale cross-field invariant invalid")
    if value["temperature_quality"] == "not_observed":
        if (
            value["last_temperature_frame_age_ms"] is not None
            or value["temperature_frame_seq"] is not None
        ):
            raise ValueError("not_observed cross-field invariant invalid")
    else:
        if (
            value["last_temperature_frame_age_ms"] is None
            or value["temperature_frame_seq"] is None
            or value["temperature_frame_seq"] > value["frame_seq"]
        ):
            raise ValueError("temperature cross-field invariant invalid")
    if (
        value["temperature_quality"] == "valid"
        and value["last_temperature_frame_age_ms"] >= 35_000
    ):
        raise ValueError("valid temperature age invalid")


def _validate_celsius(value):
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError("Celsius value type invalid")
    decimal_value = Decimal(value)
    if (
        not decimal_value.is_finite()
        or abs(decimal_value) > MAX_JSON_NUMBER_MAGNITUDE
        or decimal_value * 100 != (decimal_value * 100).to_integral_value()
    ):
        raise ValueError("Celsius value invalid")


def _validate_temperature(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "frame_seq",
        "quality",
        "left_c",
        "right_c",
        "heatsink_c",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["frame_seq"], minimum=1)
    if value["quality"] != "valid":
        raise ValueError("temperature quality invalid")
    for field in ("left_c", "right_c", "heatsink_c"):
        _validate_celsius(value[field])


def _validate_application(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "status_seq",
        "frame_seq",
        "quality",
        "version",
        "build",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["status_seq"], minimum=1)
    _require_uint(value["frame_seq"], minimum=1)
    if value["quality"] != "observed":
        raise ValueError("application quality invalid")
    _require_ascii(value["version"])
    _require_ascii(value["build"])


def _validate_event(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "frame_seq",
        "event_id",
        "event_type",
        "severity",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["frame_seq"], minimum=1)
    if value["event_type"] not in {
        "fdc1004_config_write_failed",
        "capwater_unavailable",
        "flowrate_unavailable",
        "tec_right_locked_pump",
    }:
        raise ValueError("event type invalid")
    if value["severity"] != "warning":
        raise ValueError("event severity invalid")
    expected_id = "{}:{}:{}".format(
        value["session_id"],
        value["frame_seq"],
        value["event_type"],
    )
    if value["event_id"] != expected_id:
        raise ValueError("event ID invalid")


def _validate_case_contract(case, raw, limits):
    topic = case["topic_suffix"]
    if topic in AVAILABILITY_TOPICS:
        if _strict_wire_text(raw, limits) not in {"online", "offline"}:
            raise ValueError("availability payload invalid")
        return

    value = _strict_wire_json(raw, limits)
    if topic == "status/bridge":
        _validate_bridge(value)
    elif topic == "status/link":
        _validate_link(value)
    elif topic == "status/application":
        _validate_application(value)
    elif topic == "telemetry/temperatures":
        _validate_temperature(value)
    elif topic == "event/diagnostic":
        _validate_event(value)
    else:
        raise ValueError("unexpected topic")


class HomeAssistantMqttContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract_text = CONTRACT.read_text(encoding="utf-8")
        cls.fixture_bytes = FIXTURES.read_bytes()
        cls.fixtures = json_syntax_loads(cls.fixture_bytes.decode("utf-8"))
        cls.cases_by_id = {
            case["id"]: case for case in cls.fixtures["cases"]
        }

    def test_contract_and_fixture_versions_match(self):
        self.assertEqual(
            self.fixtures["source_contract_version"],
            "0.1.0-draft.4",
        )
        self.assertEqual(self.fixtures["wire_schema"], WIRE_SCHEMA)
        self.assertEqual(
            self.fixtures["fixture_format"],
            "pod3.telemetry.golden.v2",
        )
        self.assertIn(
            "document_contract_version: 0.1.0-draft.4",
            self.contract_text,
        )
        self.assertIn("wire_schema: {}".format(WIRE_SCHEMA), self.contract_text)

    def test_contract_fences_and_json_examples_are_valid(self):
        self.assertEqual(self.contract_text.count("```") % 2, 0)
        blocks = re.findall(
            r"```json\n(.*?)\n```",
            self.contract_text,
            re.DOTALL,
        )
        self.assertGreaterEqual(len(blocks), 8)
        for index, block in enumerate(blocks):
            with self.subTest(block=index):
                self.assertIsInstance(json_syntax_loads(block), dict)

    def test_contract_wire_schema_examples_validate(self):
        blocks = re.findall(
            r"```json\n(.*?)\n```",
            self.contract_text,
            re.DOTALL,
        )
        wire_examples = [
            json_syntax_loads(block)
            for block in blocks
            if '"schema": "pod3.telemetry.v1"' in block
        ]
        self.assertEqual(len(wire_examples), 5)
        for value in wire_examples:
            with self.subTest(fields=sorted(value)):
                if "bridge_version" in value:
                    _validate_bridge(value)
                elif "temperature_quality" in value:
                    _validate_link(value)
                elif "left_c" in value:
                    _validate_temperature(value)
                elif "version" in value:
                    _validate_application(value)
                elif "event_type" in value:
                    _validate_event(value)
                else:
                    self.fail("unrecognized wire schema example")

    def test_exact_eight_topic_suffixes(self):
        suffixes = self.fixtures["topic_suffixes"]
        self.assertEqual(len(suffixes), 8)
        self.assertEqual(len(set(suffixes)), 8)
        self.assertEqual(set(suffixes), EXPECTED_TOPIC_SUFFIXES)
        self.assertNotIn("/config", "\n".join(suffixes))
        for suffix in suffixes:
            self.assertIn("<base>/{}".format(suffix), self.contract_text)

    def test_no_pod_discovery_topic_or_config_key(self):
        self.assertNotIn("<discovery_prefix>/device/", self.contract_text)
        self.assertNotIn('"discovery_prefix":', self.contract_text)
        self.assertIn(
            "There is no MQTT Discovery publication.",
            self.contract_text,
        )

    def test_fixture_case_ids_and_wire_representations(self):
        cases = self.fixtures["cases"]
        ids = [case["id"] for case in cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 45)
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertIn(case["topic_suffix"], EXPECTED_TOPIC_SUFFIXES)
                self.assertIn(case["contract_result"], {"accept", "reject"})
                self.assertIsInstance(case["retain"], bool)
                self.assertIsInstance(_materialize_case(case), bytes)

    def test_envelope_expectations_are_mechanically_true(self):
        limits = self.fixtures["limits"]
        for case in self.fixtures["cases"]:
            raw = _materialize_case(case)
            expected = case.get("envelope_result", "accept")
            with self.subTest(case=case["id"]):
                parser = (
                    _strict_wire_text
                    if case["encoding"] == "text"
                    else _strict_wire_json
                )
                if expected == "reject":
                    with self.assertRaises(
                        (UnicodeDecodeError, ValueError, json.JSONDecodeError)
                    ):
                        parser(raw, limits)
                else:
                    parser(raw, limits)

    def test_json_syntax_expectations_are_mechanically_true(self):
        for case in self.fixtures["cases"]:
            if case["encoding"] != "json":
                continue
            expectation = case["json_parse"]
            self.assertIn(expectation, {"accept", "reject", "not_reached"})
            if expectation == "not_reached":
                continue
            with self.subTest(case=case["id"]):
                raw = _materialize_case(case)
                text = raw.decode("utf-8", errors="strict")
                if expectation == "reject":
                    with self.assertRaises(
                        (ValueError, json.JSONDecodeError)
                    ):
                        json_syntax_loads(text)
                else:
                    self.assertIsInstance(json_syntax_loads(text), dict)

    def test_contract_results_are_mechanically_true(self):
        limits = self.fixtures["limits"]
        for case in self.fixtures["cases"]:
            raw = _materialize_case(case)
            with self.subTest(case=case["id"]):
                if case["contract_result"] == "reject":
                    with self.assertRaises(
                        (UnicodeDecodeError, ValueError, json.JSONDecodeError)
                    ):
                        _validate_case_contract(case, raw, limits)
                else:
                    _validate_case_contract(case, raw, limits)

    def test_exact_byte_and_object_boundaries(self):
        limits = self.fixtures["limits"]
        exact = _materialize_case(
            self.cases_by_id["bridge_exact_2048_bytes"]
        )
        over = _materialize_case(self.cases_by_id["bridge_2049_bytes"])
        self.assertEqual(len(exact), limits["max_payload_bytes"])
        self.assertEqual(len(over), limits["max_payload_bytes"] + 1)

        exact_keys = _strict_wire_json(
            _materialize_case(self.cases_by_id["bridge_exact_32_keys"]),
            limits,
        )
        self.assertEqual(len(exact_keys), limits["max_object_keys"])
        over_text = _strict_wire_text(
            _materialize_case(self.cases_by_id["bridge_33_keys"]),
            limits,
        )
        self.assertEqual(len(json_syntax_loads(over_text)), 33)

    def test_required_negative_wire_cases_exist(self):
        required = {
            "bridge_empty_payload",
            "bridge_invalid_utf8",
            "bridge_utf8_bom",
            "bridge_exact_2048_bytes",
            "bridge_2049_bytes",
            "bridge_exact_32_keys",
            "bridge_33_keys",
            "temperature_nonfinite",
            "temperature_infinity_constant",
            "temperature_exponent_overflow",
            "bridge_uint64_maximum",
            "bridge_uint64_overflow",
            "temperature_sub_centidegree_precision",
        }
        self.assertTrue(required.issubset(self.cases_by_id))

    def test_status_payloads_require_status_sequence(self):
        limits = self.fixtures["limits"]
        accepted_statuses = [
            case
            for case in self.fixtures["cases"]
            if case["topic_suffix"] in STATUS_TOPICS
            and case["contract_result"] == "accept"
        ]
        self.assertGreaterEqual(len(accepted_statuses), 15)
        for case in accepted_statuses:
            with self.subTest(case=case["id"]):
                value = _strict_wire_json(_materialize_case(case), limits)
                _require_uint(value["status_seq"], minimum=1)

    def test_tuple_and_status_sequence_scenarios_are_pinned(self):
        scenarios = self.fixtures["scenarios"]
        scenario_ids = [scenario["id"] for scenario in scenarios]
        self.assertEqual(len(scenario_ids), len(set(scenario_ids)))
        self.assertEqual(
            set(scenario_ids),
            {
                "tuple_a_to_b_to_late_a",
                "same_session_connection_increases",
                "bridge_status_duplicate_then_regression",
                "link_status_duplicate_then_regression",
                "application_status_duplicate_then_regression",
            },
        )
        for scenario in scenarios:
            self.assertTrue(scenario["required_result"])
            for case_id in scenario["case_ids"]:
                self.assertIn(case_id, self.cases_by_id)

    def test_duplicate_status_fixtures_are_byte_identical(self):
        pairs = (
            ("bridge_status_seq_three", "bridge_status_seq_three_duplicate"),
            ("link_status_seq_three", "link_status_seq_three_duplicate"),
            (
                "application_status_seq_two",
                "application_status_seq_two_duplicate",
            ),
        )
        for original, duplicate in pairs:
            with self.subTest(topic=original):
                self.assertEqual(
                    _materialize_case(self.cases_by_id[original]),
                    _materialize_case(self.cases_by_id[duplicate]),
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

    def test_contract_requires_raw_subscriptions_and_nonrestoring_entities(self):
        self.assertIn("encoding=None", self.contract_text)
        self.assertIn('"dependencies": ["mqtt"]', self.contract_text)
        self.assertIn("must not use or inherit `EventEntity`", self.contract_text)
        self.assertIn(
            "`last_fresh_message_received_at`",
            self.contract_text,
        )

    def test_contract_requires_transactional_setup_and_rollback(self):
        for phrase in (
            "Setup is transactional.",
            "cleanup stack",
            "invoke every acquired unsubscribe/listener cleanup in reverse",
            "Tests must inject a failure after",
            "every acquisition and forwarding boundary",
        ):
            self.assertIn(phrase, self.contract_text)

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
