#!/usr/bin/env python3
"""Host-only tests for renewal, debounce, and MQTT failure safety."""

from __future__ import annotations

import ast
import os
import pathlib
import socket
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SYSTEMD = ROOT / "systemd"
sys.path.insert(0, str(SCRIPTS))

import pod3_frank_mqtt_contract as contract  # noqa: E402
import pod3_frank_mqtt_platform as mqtt_platform  # noqa: E402
import pod3_mqtt5_control as codec  # noqa: E402
import run_pod3_frank_mqtt_service as service  # noqa: E402


class Clock:
    def __init__(self, value=100.0):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakeControl:
    def __init__(self):
        self.calls = []
        self.levels = {"left": 0, "right": 0}
        self.remaining = {"left": 0, "right": 0}
        self.priming = False
        self.reject_with = None

    def __call__(self, request):
        self.calls.append(request)
        if self.reject_with is not None and request.operation in {
            "prime",
            "set",
        }:
            return {
                "error": self.reject_with,
                "result": "error",
                "schema": 1,
            }
        if request.operation == "set":
            side = request.side.value
            self.levels[side] = request.level
            self.remaining[side] = 30
        elif request.operation == "stop":
            self.remaining[request.side.value] = 0
        elif request.operation == "stop-all":
            self.remaining = {"left": 0, "right": 0}
            self.priming = False
        elif request.operation == "prime":
            self.priming = True
        return {
            "available": True,
            "current_level_left": self.levels["left"],
            "current_level_right": self.levels["right"],
            "priming": self.priming,
            "result": "ok",
            "schema": 1,
            "seconds_remaining_left": self.remaining["left"],
            "seconds_remaining_right": self.remaining["right"],
            "target_level_left": self.levels["left"],
            "target_level_right": self.levels["right"],
            "water_level_ok": True,
        }


def command(coordinator, side, temperature):
    coordinator.admit_command(
        contract.Command("temperature", side, temperature)
    )


def inbound_publish(topic, payload, *, retain=False, duplicate=False, identifier=7):
    body = (
        codec.base._utf8_field(topic, "topic")
        + identifier.to_bytes(2, "big")
        + b"\x00"
        + payload
    )
    flags = 0x02 | int(retain) | (int(duplicate) << 3)
    return codec.base._fixed_packet(0x30 | flags, body)


class FakeMqtt:
    def __init__(self):
        self.acks = []
        self.published = []
        self.connected = True

    def acknowledge(self, identifier):
        self.acks.append(identifier)

    def publish_state(self, topic, payload, retain=False):
        self.published.append((topic, payload, retain))


class CoordinatorTests(unittest.TestCase):
    def make(self):
        clock = Clock()
        control = FakeControl()
        coordinator = service.AdapterCoordinator(
            "pod_local",
            expected_gid=1000,
            request=control,
            monotonic=clock,
        )
        return coordinator, control, clock

    def test_status_and_stops_never_create_renewal_intent(self) -> None:
        coordinator, control, _clock = self.make()
        coordinator.status()
        coordinator.stop_side("left")
        coordinator.stop_all()
        self.assertFalse(coordinator.has_renewal_intent)
        self.assertEqual(
            [request.operation for request in control.calls],
            ["status", "stop", "stop-all"],
        )

    def test_only_confirmed_set_renews_at_the_fixed_interval(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -10)
        results = coordinator.process_due()
        self.assertEqual(len(results), 2)  # due status, then confirmed set
        self.assertTrue(coordinator.has_renewal_intent)
        self.assertEqual(
            [request.operation for request in control.calls],
            ["status", "set"],
        )
        clock.advance(service.RENEWAL_INTERVAL_SECONDS - 0.001)
        coordinator.process_due()
        self.assertEqual(
            [request.operation for request in control.calls].count("set"),
            1,
        )
        clock.advance(0.002)
        coordinator.process_due()
        self.assertEqual(
            [request.operation for request in control.calls].count("set"),
            2,
        )

    def test_chatty_commands_coalesce_and_two_sides_are_serialized(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -10)
        command(coordinator, "left", -9)
        command(coordinator, "left", -8)
        command(coordinator, "right", 10)
        coordinator.process_due()
        sets = [item for item in control.calls if item.operation == "set"]
        self.assertEqual([(item.side.value, item.level) for item in sets], [
            ("left", -8),
        ])
        clock.advance(4.999)
        coordinator.process_due()
        self.assertEqual(
            len([item for item in control.calls if item.operation == "set"]),
            1,
        )
        clock.advance(0.001)
        coordinator.process_due()
        sets = [item for item in control.calls if item.operation == "set"]
        self.assertEqual([(item.side.value, item.level) for item in sets], [
            ("left", -8),
            ("right", 10),
        ])

    def test_chatty_side_cannot_starve_other_side_renewal(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -10)
        command(coordinator, "right", 10)
        coordinator.process_due()
        clock.advance(5)
        coordinator.process_due()
        clock.advance(service.RENEWAL_INTERVAL_SECONDS - 5)
        command(coordinator, "right", 11)
        command(coordinator, "right", 12)
        coordinator.process_due()
        sets = [item for item in control.calls if item.operation == "set"]
        self.assertEqual(
            [(item.side.value, item.level) for item in sets],
            [("left", -10), ("right", 10), ("left", -10)],
        )
        clock.advance(5)
        coordinator.process_due()
        sets = [item for item in control.calls if item.operation == "set"]
        self.assertEqual(
            [(item.side.value, item.level) for item in sets][-1],
            ("right", 12),
        )

    def test_control_unavailable_holds_intent_and_defers_retry(self) -> None:
        coordinator, _control, clock = self.make()
        command(coordinator, "left", -10)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)
        coordinator.mark_control_unavailable()
        # A privileged-control transient is not owner-oversight loss: the
        # setpoint survives and is re-applied when control returns.
        self.assertTrue(coordinator.has_renewal_intent)
        self.assertEqual(coordinator.next_due_in(), 5.0)
        clock.advance(4.999)
        self.assertAlmostEqual(coordinator.next_due_in(), 0.001, places=6)
        clock.advance(0.001)
        self.assertEqual(coordinator.next_due_in(), 0.0)

    def test_retryable_rejection_holds_intent_and_reapplies(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -10)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)
        control.reject_with = "recovering"
        clock.advance(service.RENEWAL_INTERVAL_SECONDS)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)
        control.reject_with = None
        clock.advance(service.RENEWAL_INTERVAL_SECONDS)
        coordinator.process_due()
        sets = [item for item in control.calls if item.operation == "set"]
        self.assertEqual(
            (sets[-1].side.value, sets[-1].level),
            ("left", -10),
        )

    def test_conflict_rejection_still_drops_the_offending_intent(
        self,
    ) -> None:
        coordinator, control, clock = self.make()
        control.reject_with = "prime-active"
        command(coordinator, "left", -10)
        coordinator.process_due()
        self.assertFalse(coordinator.has_renewal_intent)

    def test_broker_loss_still_clears_every_intent(self) -> None:
        coordinator, _control, _clock = self.make()
        command(coordinator, "left", -10)
        coordinator.process_due()
        coordinator.clear_renewal_intent()
        self.assertFalse(coordinator.has_renewal_intent)

    def test_prime_intent_survives_a_retryable_rejection(self) -> None:
        coordinator, control, clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        control.reject_with = "recovering"
        coordinator.process_due()
        self.assertTrue(coordinator.prime_expected)
        control.reject_with = None
        clock.advance(service.PRIME_SPACING_SECONDS + 0.1)
        coordinator.process_due()
        self.assertTrue(control.priming)

    def test_level_step_commands_map_to_native_levels(self) -> None:
        coordinator, control, _clock = self.make()
        coordinator.admit_command(contract.Command("level", "left", 3))
        coordinator.process_due()
        sets = [item for item in control.calls if item.operation == "set"]
        self.assertEqual((sets[-1].side.value, sets[-1].level), ("left", 30))

    def test_zero_level_step_stops_the_side(self) -> None:
        coordinator, control, _clock = self.make()
        coordinator.admit_command(contract.Command("level", "left", -4))
        coordinator.process_due()
        coordinator.admit_command(contract.Command("level", "left", 0))
        self.assertEqual(
            [item.operation for item in control.calls][-1],
            "stop",
        )
        self.assertFalse(coordinator.has_renewal_intent)

    def test_prime_session_limit_is_terminal_for_the_switch(self) -> None:
        coordinator, control, _clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        control.reject_with = "prime-session-limit"
        coordinator.process_due()
        self.assertFalse(coordinator.prime_expected)
        self.assertFalse(coordinator.has_renewal_intent)

    # --- Native-zero normalization (authorized firmware disposition) ---

    def test_1_eighty_two_point_five_parses_to_native_zero(self) -> None:
        topics = contract.topic_map("pod_local")
        for payload in (b"82.5", b"82.4", b"82.6"):
            with self.subTest(payload=payload):
                command = contract.parse_command(
                    "pod_local",
                    topics["left_command_temperature"],
                    payload,
                )
                self.assertEqual(command.level, 0)

    def test_2_native_zero_from_idle_stops_and_creates_no_intent(
        self,
    ) -> None:
        for command in (
            contract.Command("level", "left", 0),
            contract.Command("temperature", "left", 0),
        ):
            with self.subTest(kind=command.kind):
                coordinator, control, _clock = self.make()
                coordinator.admit_command(command)
                operations = [item.operation for item in control.calls]
                self.assertIn("stop", operations)
                self.assertNotIn("set", operations)
                self.assertFalse(coordinator.has_renewal_intent)
                coordinator.process_due()
                self.assertNotIn(
                    "set",
                    [item.operation for item in control.calls],
                )

    def test_3_pending_nonzero_is_superseded_by_native_zero(self) -> None:
        coordinator, control, _clock = self.make()
        command(coordinator, "left", -30)
        coordinator.admit_command(contract.Command("temperature", "left", 0))
        coordinator.process_due()
        self.assertNotIn(
            "set",
            [item.operation for item in control.calls],
        )
        self.assertFalse(coordinator.has_renewal_intent)

    def test_4_active_nonzero_then_zero_clears_all_state(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -30)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)
        coordinator.admit_command(contract.Command("level", "left", 0))
        self.assertFalse(coordinator.has_renewal_intent)
        clock.advance(service.RENEWAL_INTERVAL_SECONDS * 2)
        before = len([i for i in control.calls if i.operation == "set"])
        coordinator.process_due()
        after = len([i for i in control.calls if i.operation == "set"])
        self.assertEqual(before, after)

    def test_5_zero_on_one_side_leaves_the_other_intact(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -30)
        coordinator.process_due()
        clock.advance(service.SET_SPACING_SECONDS + 0.1)
        command(coordinator, "right", 30)
        coordinator.process_due()
        coordinator.admit_command(contract.Command("temperature", "left", 0))
        self.assertTrue(coordinator.has_renewal_intent)
        clock.advance(service.RENEWAL_INTERVAL_SECONDS)
        coordinator.process_due()
        sets = [i for i in control.calls if i.operation == "set"]
        self.assertEqual(sets[-1].side.value, "right")
        self.assertEqual(sets[-1].level, 30)

    def test_6_adjacent_nonzero_targets_still_issue_ordinary_sets(
        self,
    ) -> None:
        topics = contract.topic_map("pod_local")
        for native in (-9, -5, -1, 1, 5, 9):
            with self.subTest(native=native):
                coordinator, control, _clock = self.make()
                coordinator.admit_command(
                    contract.Command("temperature", "left", native)
                )
                coordinator.process_due()
                sets = [i for i in control.calls if i.operation == "set"]
                self.assertEqual(len(sets), 1)
                self.assertEqual(sets[-1].level, native)
                self.assertTrue(coordinator.has_renewal_intent)
                projected = dict(
                    contract.state_messages(
                        "pod_local",
                        {
                            "available": True,
                            "current_level_left": native,
                            "current_level_right": 0,
                            "priming": False,
                            "result": "ok",
                            "schema": 1,
                            "seconds_remaining_left": 120,
                            "seconds_remaining_right": 0,
                            "target_level_left": native,
                            "target_level_right": 0,
                            "water_level_ok": True,
                        },
                    )
                )[topics["left_level_step"]]
                self.assertEqual(
                    projected,
                    b"1" if native > 0 else b"-1",
                )

    def test_7_injected_active_zero_status_is_reported_honestly(self) -> None:
        topics = contract.topic_map("pod_local")
        published = dict(
            contract.state_messages(
                "pod_local",
                {
                    "available": True,
                    "current_level_left": 0,
                    "current_level_right": 0,
                    "priming": False,
                    "result": "ok",
                    "schema": 1,
                    "seconds_remaining_left": 120,
                    "seconds_remaining_right": 0,
                    "target_level_left": 0,
                    "target_level_right": 0,
                    "water_level_ok": True,
                },
            )
        )
        # An externally observed active zero lease stays honest rather than
        # being reported as off; the UI presents it as a neutral lease.
        self.assertEqual(published[topics["left_mode"]], b"auto")
        self.assertEqual(published[topics["left_action"]], b"idle")
        self.assertEqual(published[topics["left_lease"]], b"120")
        self.assertEqual(published[topics["left_level_step"]], b"0")

    def test_8_retained_and_duplicate_zero_commands_never_replay(
        self,
    ) -> None:
        coordinator, control, _clock = self.make()
        mqtt = FakeMqtt()
        topic = coordinator.topics["left_command_level"]
        retained = inbound_publish(topic, b"0", retain=True, identifier=1)
        service._handle_packet(mqtt, coordinator, retained)
        self.assertEqual(control.calls, [])
        first = inbound_publish(topic, b"0", identifier=2)
        duplicate = inbound_publish(
            topic,
            b"0",
            duplicate=True,
            identifier=2,
        )
        service._handle_packet(mqtt, coordinator, first)
        service._handle_packet(mqtt, coordinator, duplicate)
        self.assertEqual(
            [item.operation for item in control.calls].count("stop"),
            1,
        )
        self.assertEqual(mqtt.acks, [1, 2, 2])

    def test_9_stop_failure_never_reasserts_the_previous_target(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -30)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)

        def failing(request):
            control.calls.append(request)
            if request.operation == "stop":
                raise service.FrankMqttServiceError("synthetic stop failure")
            return {"available": True, "current_level_left": -30,
                    "current_level_right": 0, "priming": False,
                    "result": "ok", "schema": 1,
                    "seconds_remaining_left": 30,
                    "seconds_remaining_right": 0,
                    "target_level_left": -30, "target_level_right": 0,
                    "water_level_ok": True}

        coordinator._request = failing
        with self.assertRaises(service.FrankMqttServiceError):
            coordinator.admit_command(
                contract.Command("temperature", "left", 0)
            )
        # The intent was cleared before the request, so a failed stop can
        # never resurrect the previous target.
        self.assertFalse(coordinator.has_renewal_intent)
        before = len([i for i in control.calls if i.operation == "set"])
        clock.advance(service.RENEWAL_INTERVAL_SECONDS * 2)
        coordinator._request = control
        coordinator.process_due()
        after = len([i for i in control.calls if i.operation == "set"])
        self.assertEqual(before, after)

    def test_10_native_zero_during_prime_never_leases_or_disturbs_prime(
        self,
    ) -> None:
        coordinator, control, _clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        coordinator.process_due()
        self.assertTrue(control.priming)
        coordinator.admit_command(contract.Command("temperature", "left", 0))
        operations = [item.operation for item in control.calls]
        self.assertIn("stop", operations)
        self.assertNotIn("set", operations)
        # Prime intent and prime state both survive the stop.
        self.assertTrue(coordinator.prime_expected)
        self.assertTrue(control.priming)

    def test_auto_mode_never_acts_and_off_confirms_stop(self) -> None:
        coordinator, control, _clock = self.make()
        coordinator.admit_command(
            contract.Command("mode", "left", mode="auto")
        )
        coordinator.admit_command(
            contract.Command("mode", "left", mode="auto")
        )
        self.assertEqual(control.calls, [])
        coordinator.admit_command(
            contract.Command("mode", "left", mode="off")
        )
        self.assertEqual(
            [request.operation for request in control.calls],
            ["stop"],
        )
        self.assertFalse(coordinator.has_renewal_intent)

    def test_mismatched_or_expired_status_cancels_renewal(self) -> None:
        coordinator, control, clock = self.make()
        command(coordinator, "left", -10)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)
        control.levels["left"] = -9
        clock.advance(5)
        coordinator.process_due()
        self.assertFalse(coordinator.has_renewal_intent)

    def test_qos_duplicate_and_retained_commands_never_replay(self) -> None:
        coordinator, control, _clock = self.make()
        mqtt = FakeMqtt()
        topic = coordinator.topics["left_command_temperature"]
        retained = inbound_publish(topic, b"79.75", retain=True, identifier=1)
        service._handle_packet(mqtt, coordinator, retained)
        self.assertEqual(mqtt.acks, [1])
        self.assertEqual(control.calls, [])
        first = inbound_publish(topic, b"79.75", identifier=2)
        duplicate = inbound_publish(
            topic,
            b"79.75",
            duplicate=True,
            identifier=2,
        )
        service._handle_packet(mqtt, coordinator, first)
        service._handle_packet(mqtt, coordinator, duplicate)
        coordinator.process_due()
        self.assertEqual(
            [item.operation for item in control.calls],
            ["status", "set"],
        )
        self.assertEqual(mqtt.acks, [1, 2, 2])

    def test_prime_switch_renews_a_service_side_lease(self) -> None:
        coordinator, control, clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        self.assertTrue(coordinator.has_renewal_intent)
        self.assertTrue(coordinator.prime_expected)
        results = coordinator.process_due()
        self.assertEqual(len(results), 2)  # due status, then confirmed prime
        self.assertEqual(
            [request.operation for request in control.calls],
            ["status", "prime"],
        )
        clock.advance(9.999)
        coordinator.process_due()
        self.assertEqual(
            [r.operation for r in control.calls].count("prime"),
            1,
        )
        clock.advance(0.002)
        coordinator.process_due()
        self.assertEqual(
            [r.operation for r in control.calls].count("prime"),
            2,
        )

    def test_prime_off_confirms_stop_all_and_clears_intent(self) -> None:
        coordinator, control, clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        coordinator.process_due()
        self.assertTrue(control.priming)
        response = coordinator.admit_command(
            contract.Command("prime", None, mode="off")
        )
        self.assertEqual(response["result"], "ok")
        self.assertFalse(response["priming"])
        self.assertFalse(coordinator.has_renewal_intent)
        self.assertFalse(coordinator.prime_expected)

    def test_busy_rejection_drops_prime_intent_without_unavailability(
        self,
    ) -> None:
        coordinator, control, _clock = self.make()
        control.reject_with = "thermal-active"
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        results = coordinator.process_due()
        self.assertEqual(len(results), 1)  # only the due status
        self.assertFalse(coordinator.prime_expected)
        self.assertFalse(coordinator.has_renewal_intent)

    def test_thermal_targets_are_dropped_while_priming(self) -> None:
        coordinator, control, _clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        coordinator.process_due()
        command(coordinator, "left", -10)
        coordinator.process_due()
        self.assertEqual(
            [r.operation for r in control.calls].count("set"),
            0,
        )

    def test_externally_ended_prime_is_not_restarted(self) -> None:
        coordinator, control, clock = self.make()
        coordinator.admit_command(contract.Command("prime", None, mode="on"))
        coordinator.process_due()
        self.assertTrue(coordinator.prime_expected)
        control.priming = False
        clock.advance(5.5)
        coordinator.status()
        self.assertFalse(coordinator.prime_expected)
        clock.advance(10.0)
        coordinator.process_due()
        self.assertEqual(
            [r.operation for r in control.calls].count("prime"),
            1,
        )

    def test_disconnect_safety_clears_intent_and_attempts_stop_all(self) -> None:
        coordinator, control, _clock = self.make()
        command(coordinator, "left", -10)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)
        service._safe_stop_all(coordinator)
        self.assertFalse(coordinator.has_renewal_intent)
        self.assertEqual(control.calls[-1].operation, "stop-all")


class RealPathCommandTests(unittest.TestCase):
    """Drive genuine MQTT PUBLISH bytes through the packet handler.

    The coordinator-level tests construct Command objects directly, which
    cannot catch a payload format Home Assistant actually publishes nor a
    failure that escapes the packet handler.  These exercise the real
    path for every command topic.
    """

    def make(self):
        clock = Clock()
        control = FakeControl()
        coordinator = service.AdapterCoordinator(
            "pod_local",
            expected_gid=1000,
            request=control,
            monotonic=clock,
        )
        return coordinator, control, clock, FakeMqtt()

    def test_home_assistant_payload_formats_are_accepted(self) -> None:
        cases = (
            ("left_command_temperature", b"79.75", "set", -10),
            ("left_command_temperature", b"83.0", "set", 2),
            ("left_command_level", b"-3", "set", -30),
            ("left_command_level", b"-3.0", "set", -30),
            ("right_command_level", b"3.00", "set", 30),
        )
        for key, payload, operation, level in cases:
            with self.subTest(key=key, payload=payload):
                coordinator, control, _clock, mqtt = self.make()
                packet = inbound_publish(
                    coordinator.topics[key],
                    payload,
                    identifier=5,
                )
                service._handle_packet(mqtt, coordinator, packet)
                coordinator.process_due()
                matching = [
                    item for item in control.calls
                    if item.operation == operation
                ]
                self.assertTrue(matching)
                self.assertEqual(matching[-1].level, level)

    def test_zero_and_off_payload_formats_stop_the_side(self) -> None:
        for key, payload in (
            ("left_command_level", b"0"),
            ("left_command_level", b"0.0"),
            ("left_command_level", b"-0.0"),
            ("left_command_temperature", b"82.5"),
            ("left_command_mode", b"off"),
        ):
            with self.subTest(key=key, payload=payload):
                coordinator, control, _clock, mqtt = self.make()
                packet = inbound_publish(
                    coordinator.topics[key],
                    payload,
                    identifier=6,
                )
                service._handle_packet(mqtt, coordinator, packet)
                operations = [item.operation for item in control.calls]
                self.assertIn("stop", operations)
                self.assertNotIn("set", operations)

    def test_prime_and_mode_payloads_take_effect(self) -> None:
        coordinator, control, _clock, mqtt = self.make()
        service._handle_packet(
            mqtt,
            coordinator,
            inbound_publish(coordinator.topics["prime_command"], b"on"),
        )
        self.assertTrue(coordinator.prime_expected)
        service._handle_packet(
            mqtt,
            coordinator,
            inbound_publish(
                coordinator.topics["prime_command"],
                b"off",
                identifier=8,
            ),
        )
        self.assertFalse(coordinator.prime_expected)
        self.assertIn(
            "stop-all",
            [item.operation for item in control.calls],
        )
        service._handle_packet(
            mqtt,
            coordinator,
            inbound_publish(
                coordinator.topics["left_command_mode"],
                b"auto",
                identifier=9,
            ),
        )
        self.assertNotIn(
            "set",
            [item.operation for item in control.calls],
        )

    def test_malformed_payloads_never_end_the_session(self) -> None:
        rejects = (
            ("left_command_temperature", b"79.7500"),
            ("left_command_temperature", b"nonsense"),
            ("left_command_level", b"-3.5"),
            ("left_command_level", b"11"),
            ("left_command_level", b"1e1"),
            ("left_command_mode", b"heat"),
            ("right_command_mode", b"ON"),
            ("prime_command", b"true"),
        )
        for key, payload in rejects:
            with self.subTest(key=key, payload=payload):
                coordinator, control, _clock, mqtt = self.make()
                packet = inbound_publish(
                    coordinator.topics[key],
                    payload,
                    identifier=11,
                )
                # Must return normally: a rejected command drops only
                # itself and is acknowledged so it is never redelivered.
                self.assertFalse(
                    service._handle_packet(mqtt, coordinator, packet)
                )
                self.assertEqual(control.calls, [])
                self.assertEqual(mqtt.acks, [11])
                self.assertFalse(coordinator.has_renewal_intent)

    def test_control_failure_during_a_command_keeps_the_session(
        self,
    ) -> None:
        coordinator, control, clock, mqtt = self.make()
        command(coordinator, "right", -30)
        coordinator.process_due()
        self.assertTrue(coordinator.has_renewal_intent)

        def failing(request):
            raise service.FrankMqttPlatformError(
                "control socket is unavailable",
                reason="unavailable",
            )

        coordinator._request = failing
        # A native-zero command reaches the privileged boundary inside
        # admit_command, so this exercises the command-path failure.
        packet = inbound_publish(
            coordinator.topics["left_command_temperature"],
            b"82.5",
            identifier=12,
        )
        # No exception escapes, availability is published honestly, and the
        # other side's target survives for re-application.
        self.assertFalse(
            service._handle_packet(mqtt, coordinator, packet)
        )
        self.assertTrue(coordinator.has_renewal_intent)
        self.assertIn(
            (coordinator.topics["availability"], b"offline", True),
            mqtt.published,
        )

    def test_empty_retained_clear_never_ends_the_session(self) -> None:
        # Clearing a retained command topic publishes a zero-length payload;
        # it must be ignored rather than treated as a session failure.
        for key in (
            "left_command_temperature",
            "left_command_level",
            "left_command_mode",
            "prime_command",
        ):
            with self.subTest(key=key):
                coordinator, control, _clock, mqtt = self.make()
                packet = inbound_publish(
                    coordinator.topics[key],
                    b"",
                    retain=True,
                    identifier=15,
                )
                self.assertFalse(
                    service._handle_packet(mqtt, coordinator, packet)
                )
                self.assertEqual(control.calls, [])
                self.assertFalse(coordinator.has_renewal_intent)

    def test_retained_and_duplicate_are_dropped_on_every_topic(self) -> None:
        for key, payload in (
            ("left_command_temperature", b"79.75"),
            ("left_command_level", b"-3.0"),
            ("left_command_mode", b"off"),
            ("prime_command", b"on"),
        ):
            with self.subTest(key=key):
                coordinator, control, _clock, mqtt = self.make()
                topic = coordinator.topics[key]
                service._handle_packet(
                    mqtt,
                    coordinator,
                    inbound_publish(
                        topic,
                        payload,
                        retain=True,
                        identifier=13,
                    ),
                )
                self.assertEqual(control.calls, [])
                self.assertFalse(coordinator.has_renewal_intent)
                first = inbound_publish(topic, payload, identifier=14)
                duplicate = inbound_publish(
                    topic,
                    payload,
                    duplicate=True,
                    identifier=14,
                )
                service._handle_packet(mqtt, coordinator, first)
                service._handle_packet(mqtt, coordinator, duplicate)
                stops = [
                    item for item in control.calls
                    if item.operation in {"stop", "stop-all"}
                ]
                self.assertLessEqual(len(stops), 1)


class StaticBoundaryTests(unittest.TestCase):
    def test_account_socket_mode_and_path_match_privileged_boundary(
        self,
    ) -> None:
        import pod3_frank_control_ipc as ipc
        import run_pod3_frank_control_service as control_service

        self.assertEqual(
            mqtt_platform.SERVICE_ACCOUNT_NAME,
            control_service.MQTT_SERVICE_ACCOUNT,
        )
        self.assertEqual(
            mqtt_platform.CONTROL_SOCKET_MODE,
            control_service.CONTROL_SOCKET_MODE,
        )
        self.assertEqual(
            mqtt_platform.DEFAULT_CONTROL_SOCKET_PATH,
            ipc.DEFAULT_CONTROL_SOCKET_PATH,
        )
        self.assertEqual(
            service.SET_SPACING_SECONDS,
            ipc.MINIMUM_SET_INTERVAL_SECONDS,
        )
        self.assertLess(
            service.RENEWAL_INTERVAL_SECONDS,
            ipc.FIXED_LEASE_SECONDS,
        )
        unit = (
            SYSTEMD / "eight-local-frank-mqtt.service"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "User={}".format(mqtt_platform.SERVICE_ACCOUNT_NAME),
            unit,
        )
        self.assertIn(
            "Group={}".format(mqtt_platform.SERVICE_ACCOUNT_NAME),
            unit,
        )

    def test_all_target_sources_are_python39_and_defer_annotations(self) -> None:
        sources = (
            "pod3_frank_mqtt_contract.py",
            "pod3_mqtt5_control.py",
            "pod3_mqtt5_control_transport.py",
            "pod3_frank_mqtt_platform.py",
            "run_pod3_frank_mqtt_service.py",
        )
        for filename in sources:
            with self.subTest(filename=filename):
                text = (SCRIPTS / filename).read_text(encoding="utf-8")
                ast.parse(text, filename=filename, feature_version=(3, 9))
                self.assertIn("from __future__ import annotations", text)

    def test_adapter_has_no_hardware_service_or_lease_authority(self) -> None:
        source = (
            SCRIPTS / "run_pod3_frank_mqtt_service.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "/dev/i2c",
            "ttymxc",
            "termios",
            "systemctl",
            "subprocess",
            "FIXED_LEASE_SECONDS",
            "MAX_CONTROL_LEASE_SECONDS",
            "OnFailure",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_systemd_unit_is_unprivileged_network_only_and_not_enabled(self) -> None:
        text = (
            SYSTEMD / "eight-local-frank-mqtt.service"
        ).read_text(encoding="utf-8")
        self.assertIn("User=eight-local-mqtt", text)
        self.assertIn("Group=eight-local-mqtt", text)
        self.assertIn("CapabilityBoundingSet=\n", text)
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn("RestrictAddressFamilies=AF_UNIX AF_INET", text)
        self.assertIn("ReadOnlyPaths=/run", text)
        self.assertNotIn("DeviceAllow=", text)
        self.assertNotIn("OnFailure=", text)
        self.assertNotIn("[Install]", text)

    def test_privileged_listener_rejects_an_unlisted_peer(self) -> None:
        import run_pod3_frank_control_service as control_service

        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "control.sock"
            listener = control_service.RootControlListener(
                path,
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
                allowed_peers=frozenset({(0, 0)}),
            )
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                client.connect(os.fspath(path))
                client.sendall(b'{"operation":"status","schema":1}\n')
                with self.assertRaises(
                    control_service.FrankControlIpcError
                ):
                    listener.accept_request()
            finally:
                client.close()
                listener.close()


if __name__ == "__main__":
    unittest.main()
