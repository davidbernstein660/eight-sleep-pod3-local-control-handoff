#!/usr/bin/env python3
"""Tie the sanitized HA broker ACL manifest to the reviewed MQTT code."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
MANIFEST = ROOT / "docs/frank-mqtt-ha-acl-manifest-v1.json"
sys.path.insert(0, str(SCRIPTS))

from pod3_frank_mqtt_contract import (  # noqa: E402
    DISCOVERY_PREFIX,
    command_topics,
    discovery_messages,
    state_messages,
    topic_map,
)


def status() -> dict[str, object]:
    return {
        "available": True,
        "current_level_left": -1,
        "current_level_right": 1,
        "priming": False,
        "result": "ok",
        "seconds_remaining_left": 0,
        "seconds_remaining_right": 30,
        "target_level_left": -1,
        "target_level_right": 1,
        "water_level_ok": True,
    }


class FrankMqttHaAclManifestTests(unittest.TestCase):
    def load(self) -> dict:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate manifest key")
                result[key] = value
            return result

        return json.loads(
            MANIFEST.read_text(encoding="utf-8"),
            object_pairs_hook=unique,
        )

    def test_exact_topic_sets_directions_and_no_wildcards(self) -> None:
        value = self.load()
        self.assertEqual(
            set(value),
            {
                "broker_account",
                "direction_definition",
                "discovery_prefix",
                "node_id",
                "schema",
                "subscription_options",
                "supersedes",
                "topics",
                "wildcards_allowed",
            },
        )
        self.assertEqual(value["schema"], "eight-local.frank-mqtt-acl.v1")
        self.assertEqual(value["broker_account"], "eight-local-pod3")
        self.assertEqual(value["node_id"], "pod3_local")
        self.assertEqual(value["discovery_prefix"], DISCOVERY_PREFIX)
        self.assertFalse(value["wildcards_allowed"])
        self.assertEqual(
            value["direction_definition"],
            "access is from the eight-local-pod3 broker account perspective",
        )

        entries = value["topics"]
        self.assertEqual(len(entries), 38)
        for entry in entries:
            expected_keys = (
                {"access", "role", "subscribe_qos", "topic"}
                if entry["role"] == "command"
                else {"access", "publish_qos", "retain", "role", "topic"}
            )
            self.assertEqual(set(entry), expected_keys)
        by_topic = {entry["topic"]: entry for entry in entries}
        self.assertEqual(len(by_topic), 38)
        self.assertTrue(
            all(
                "+" not in topic and "#" not in topic
                for topic in by_topic
            )
        )

        reads = {
            topic
            for topic, entry in by_topic.items()
            if entry["access"] == "read"
        }
        writes = {
            topic
            for topic, entry in by_topic.items()
            if entry["access"] == "write"
        }
        self.assertEqual(reads, command_topics("pod3_local"))
        self.assertEqual(len(reads), 7)
        self.assertEqual(len(writes), 31)
        self.assertFalse(reads & writes)

        topics = topic_map("pod3_local")
        state_and_availability = set(topics.values()) - reads
        discovery = {
            topic for topic, _payload in discovery_messages("pod3_local")
        }
        self.assertEqual(writes, state_and_availability | discovery)
        self.assertEqual(len(state_and_availability), 19)
        self.assertEqual(len(discovery), 12)

    def test_qos_retain_and_subscription_semantics_match_runtime(self) -> None:
        value = self.load()
        self.assertEqual(
            value["subscription_options"],
            {
                "no_local": True,
                "qos": 1,
                "retain_as_published": True,
                "retain_handling": 0,
                "retained_commands": "reject",
            },
        )
        by_topic = {
            entry["topic"]: entry for entry in value["topics"]
        }
        for topic in command_topics("pod3_local"):
            self.assertEqual(
                by_topic[topic],
                {
                    "access": "read",
                    "role": "command",
                    "subscribe_qos": 1,
                    "topic": topic,
                },
            )

        availability = topic_map("pod3_local")["availability"]
        self.assertEqual(
            by_topic[availability],
            {
                "access": "write",
                "publish_qos": 0,
                "retain": True,
                "role": "availability",
                "topic": availability,
            },
        )
        state_topics = {
            topic for topic, _payload in state_messages("pod3_local", status())
        }
        self.assertEqual(len(state_topics), 18)
        for topic in state_topics:
            self.assertEqual(by_topic[topic]["publish_qos"], 0)
            self.assertFalse(by_topic[topic]["retain"])
            self.assertEqual(by_topic[topic]["role"], "state")

        discovery_topics = {
            topic for topic, _payload in discovery_messages("pod3_local")
        }
        for topic in discovery_topics:
            self.assertEqual(by_topic[topic]["publish_qos"], 1)
            self.assertTrue(by_topic[topic]["retain"])
            self.assertEqual(by_topic[topic]["role"], "discovery")

    def test_manifest_explicitly_supersedes_the_parked_contract(self) -> None:
        value = self.load()
        self.assertEqual(
            value["supersedes"],
            "pod3.telemetry.v1 custom-integration contract for release 1",
        )
        parked = (
            ROOT / "docs/home-assistant-mqtt-contract.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Parked historical contract", parked)
        self.assertIn("It is not the first-release interface", parked)

        digest = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
        candidate = (
            ROOT
            / "notes/pod3-frank-control-commissioning-candidate-20260801.md"
        ).read_text(encoding="utf-8")
        self.assertIn(digest, candidate)


if __name__ == "__main__":
    unittest.main()
