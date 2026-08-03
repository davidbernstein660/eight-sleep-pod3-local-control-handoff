#!/usr/bin/env python3
"""Host-only tests for the identity-blind Home Assistant MQTT contract."""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
SOURCE = SCRIPTS / "pod3_frank_mqtt_contract.py"
SPEC = importlib.util.spec_from_file_location("pod3_frank_mqtt_contract", SOURCE)
assert SPEC is not None and SPEC.loader is not None
contract = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = contract
SPEC.loader.exec_module(contract)


def status(**changes):
    value = {
        "available": True,
        "current_level_left": -10,
        "current_level_right": 20,
        "priming": False,
        "result": "ok",
        "schema": 1,
        "seconds_remaining_left": 30,
        "seconds_remaining_right": 0,
        "target_level_left": -10,
        "target_level_right": 20,
        "water_level_ok": True,
    }
    value.update(changes)
    return value


class ConversionAndCommandTests(unittest.TestCase):
    def test_level_conversion_is_exact_and_bounded(self) -> None:
        self.assertEqual(contract.level_to_effective_f(-100), b"55")
        self.assertEqual(contract.level_to_effective_f(0), b"82.5")
        self.assertEqual(contract.level_to_effective_f(100), b"110")
        self.assertEqual(contract.level_to_effective_f(1), b"82.775")
        self.assertEqual(contract.effective_f_to_level(b"55"), -100)
        self.assertEqual(contract.effective_f_to_level(b"82.5"), 0)
        self.assertEqual(contract.effective_f_to_level(b"110.000"), 100)
        with self.assertRaises(contract.FrankMqttContractError):
            contract.level_to_effective_f(101)
        for invalid in (
            b"",
            b"54.999",
            b"110.001",
            b"+82.5",
            b"082.5",
            b"nan",
            b"82.5000",
            b"82.5\n",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(contract.FrankMqttContractError):
                    contract.effective_f_to_level(invalid)

    def test_exact_topics_and_payloads_are_the_only_commands(self) -> None:
        topics = contract.topic_map("pod_local")
        command = contract.parse_command(
            "pod_local",
            topics["left_command_temperature"],
            b"79.75",
        )
        self.assertEqual((command.kind, command.side, command.level), (
            "temperature",
            "left",
            -10,
        ))
        off = contract.parse_command(
            "pod_local",
            topics["right_command_mode"],
            b"off",
        )
        self.assertEqual((off.kind, off.side, off.mode), (
            "mode",
            "right",
            "off",
        ))
        for topic, payload in (
            (topics["left_command_mode"], b"on"),
            (topics["left_command_mode"] + "/extra", b"off"),
            ("homeassistant/status", b"online"),
        ):
            with self.subTest(topic=topic, payload=payload):
                with self.assertRaises(contract.FrankMqttContractError):
                    contract.parse_command("pod_local", topic, payload)


class LevelStepAndWaterTests(unittest.TestCase):
    def test_level_step_commands_are_bounded_integers(self) -> None:
        topics = contract.topic_map("pod_local")
        for payload, expected in ((b"-10", -10), (b"0", 0), (b"7", 7)):
            with self.subTest(payload=payload):
                command = contract.parse_command(
                    "pod_local",
                    topics["left_command_level"],
                    payload,
                )
                self.assertEqual(
                    (command.kind, command.side, command.level),
                    ("level", "left", expected),
                )
        for payload in (b"", b"11", b"-11", b"1.5", b"+3", b"07", b"x"):
            with self.subTest(payload=payload):
                with self.assertRaises(contract.FrankMqttContractError):
                    contract.parse_command(
                        "pod_local",
                        topics["left_command_level"],
                        payload,
                    )

    def test_level_step_state_tracks_the_stock_scale(self) -> None:
        topics = contract.topic_map("pod_local")
        messages = dict(contract.state_messages("pod_local", status()))
        # target_level_left is -10 native, i.e. one stock step below zero.
        self.assertEqual(messages[topics["left_level_step"]], b"-1")
        # The right side is idle here, so its slider reads exactly zero.
        self.assertEqual(messages[topics["right_level_step"]], b"0")

    def test_active_side_never_projects_the_off_position(self) -> None:
        topics = contract.topic_map("pod_local")
        # Zero on the slider means stop, so an active side must never show
        # it however small the native target is.
        for native in (-9, -5, -1, 1, 5, 9):
            with self.subTest(native=native):
                messages = dict(
                    contract.state_messages(
                        "pod_local",
                        status(
                            target_level_left=native,
                            current_level_left=native,
                            seconds_remaining_left=120,
                        ),
                    )
                )
                value = messages[topics["left_level_step"]]
                self.assertNotEqual(value, b"0")
                self.assertEqual(
                    value,
                    b"1" if native > 0 else b"-1",
                )

    def test_level_step_projection_rounds_to_nearest(self) -> None:
        topics = contract.topic_map("pod_local")
        for native, expected in (
            (-16, b"-2"),
            (-14, b"-1"),
            (14, b"1"),
            (16, b"2"),
            (25, b"3"),
            (100, b"10"),
        ):
            with self.subTest(native=native):
                messages = dict(
                    contract.state_messages(
                        "pod_local",
                        status(
                            target_level_left=native,
                            current_level_left=native,
                            seconds_remaining_left=120,
                        ),
                    )
                )
                self.assertEqual(messages[topics["left_level_step"]], expected)

    def test_idle_side_projects_the_off_position(self) -> None:
        topics = contract.topic_map("pod_local")
        messages = dict(
            contract.state_messages(
                "pod_local",
                status(
                    target_level_left=0,
                    current_level_left=0,
                    seconds_remaining_left=0,
                ),
            )
        )
        self.assertEqual(messages[topics["left_level_step"]], b"0")

    def test_water_state_is_a_device_wide_binary(self) -> None:
        topics = contract.topic_map("pod_local")
        ok = dict(contract.state_messages("pod_local", status()))
        low = dict(
            contract.state_messages(
                "pod_local",
                status(water_level_ok=False),
            )
        )
        self.assertEqual(ok[topics["water_state"]], b"ok")
        self.assertEqual(low[topics["water_state"]], b"low")
        water = [
            json.loads(payload)
            for topic, payload in contract.discovery_messages("pod_local")
            if "/binary_sensor/" in topic
        ]
        self.assertEqual(len(water), 1)
        self.assertEqual(water[0]["device_class"], "problem")
        self.assertEqual(water[0]["payload_on"], "low")
        self.assertEqual(water[0]["payload_off"], "ok")

    def test_number_entities_expose_the_stock_scale(self) -> None:
        numbers = [
            json.loads(payload)
            for topic, payload in contract.discovery_messages("pod_local")
            if "/number/" in topic
        ]
        self.assertEqual(len(numbers), 2)
        for value in numbers:
            self.assertEqual(value["min"], contract.MIN_LEVEL_STEP)
            self.assertEqual(value["max"], contract.MAX_LEVEL_STEP)
            self.assertEqual(value["step"], 1)
            self.assertFalse(value["retain"])


class DiscoveryAndStateTests(unittest.TestCase):
    def test_discovery_is_retained_contract_data_without_identity(self) -> None:
        messages = contract.discovery_messages("pod_local")
        self.assertEqual(len(messages), 12)
        self.assertEqual(len({topic for topic, _payload in messages}), 12)
        switches = [
            json.loads(payload)
            for topic, payload in messages
            if "/switch/" in topic
        ]
        self.assertEqual(len(switches), 1)
        self.assertEqual(
            switches[0]["command_topic"],
            contract.topic_map("pod_local")["prime_command"],
        )
        self.assertFalse(switches[0]["retain"])
        self.assertEqual(switches[0]["qos"], 1)
        climate = [
            json.loads(payload)
            for topic, payload in messages
            if "/climate/" in topic
        ]
        self.assertEqual(len(climate), 2)
        for value in climate:
            self.assertEqual(value["temperature_unit"], "F")
            self.assertEqual(value["min_temp"], 55.0)
            self.assertEqual(value["max_temp"], 110.0)
            self.assertEqual(value["modes"], ["off", "auto"])
            self.assertIn("level-derived", value["name"])
            self.assertFalse(value["retain"])
            self.assertEqual(value["qos"], 1)
        joined = b"\n".join(payload for _topic, payload in messages).lower()
        for forbidden in (
            b"sensorlabel",
            b"device-id",
            b"device-label",
            b"serial",
            b"mac",
            b"password",
        ):
            self.assertNotIn(forbidden, joined)

    def test_confirmed_status_maps_to_nonidentity_state(self) -> None:
        messages = dict(contract.state_messages("pod_local", status()))
        topics = contract.topic_map("pod_local")
        self.assertEqual(
            messages[topics["left_current_temperature"]],
            b"79.75",
        )
        self.assertEqual(messages[topics["left_mode"]], b"auto")
        self.assertEqual(messages[topics["left_action"]], b"cooling")
        self.assertEqual(messages[topics["left_lease"]], b"30")
        self.assertEqual(messages[topics["right_mode"]], b"off")
        self.assertEqual(messages[topics["water_state"]], b"ok")
        self.assertEqual(messages[topics["right_action"]], b"idle")
        self.assertEqual(messages[topics["left_fault"]], b"none")
        self.assertEqual(messages[topics["prime_state"]], b"off")
        self.assertEqual(len(messages), 18)

    def test_faults_are_fixed_slugs_and_never_raw_values(self) -> None:
        topics = contract.topic_map("pod_local")
        water = dict(
            contract.state_messages(
                "pod_local",
                status(water_level_ok=False),
            )
        )
        prime = dict(
            contract.state_messages(
                "pod_local",
                status(priming=True),
            )
        )
        self.assertEqual(water[topics["left_fault"]], b"water-level")
        self.assertEqual(prime[topics["left_fault"]], b"unexpected-prime")

    def test_node_id_and_status_shape_fail_closed(self) -> None:
        for node in ("", "Pod", "../pod", "pod-local", "a" * 33):
            with self.subTest(node=node):
                with self.assertRaises(contract.FrankMqttContractError):
                    contract.topic_map(node)
        with self.assertRaises(contract.FrankMqttContractError):
            contract.state_messages("pod_local", {"result": "error"})
        with self.assertRaises(contract.FrankMqttContractError):
            contract.state_messages(
                "pod_local",
                status(current_level_left=True),
            )


if __name__ == "__main__":
    unittest.main()
