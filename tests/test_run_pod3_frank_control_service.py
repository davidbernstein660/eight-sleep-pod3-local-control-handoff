#!/usr/bin/env python3
"""Host-only tests for finite lease renewal and fail-safe control state."""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import os
import pathlib
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock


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


control = load("pod3_frank_local_control", "pod3_frank_local_control.py")
ipc = load("pod3_frank_control_ipc", "pod3_frank_control_ipc.py")
state = load("pod3_frank_watchdog_state", "pod3_frank_watchdog_state.py")
platform = load("pod3_frank_mqtt_platform", "pod3_frank_mqtt_platform.py")
service = load(
    "run_pod3_frank_control_service",
    "run_pod3_frank_control_service.py",
)


def make_status(
    *,
    left: int = 0,
    right: int = 0,
    target_left: int = 0,
    target_right: int = 0,
    priming: bool = False,
) -> control.FrankStatus:
    return control.FrankStatus(
        target_level_left=target_left,
        target_level_right=target_right,
        seconds_remaining_left=left,
        seconds_remaining_right=right,
        current_level_left=target_left,
        current_level_right=target_right,
        water_level_ok=True,
        priming=priming,
        settings_hex="00",
        sensor_label_present=False,
    )


class FakeWriter:
    def __init__(self, events):
        self.events = events
        self.sequence = 0
        self.current = None

    def write(self, name, deadline):
        self.sequence += 1
        self.current = state.WatchdogState(
            sequence=self.sequence,
            state=name,
            deadline_monotonic_ms=deadline,
        )
        self.events.append(("state", name, deadline))
        return self.current


class MutableClock:
    def __init__(self, value: int = 0) -> None:
        self.value = value

    def __call__(self) -> int:
        return self.value


class FakeManager:
    def __init__(self, events):
        self.events = events
        self.status_result = make_status()
        self.set_result = make_status(
            left=ipc.FIXED_LEASE_SECONDS,
            target_left=-1,
        )
        self.stop_side_result = make_status()
        self.stop_all_result = make_status()
        self.set_error = None
        self.fail_at_stage = None
        self.renew_result = self.set_result
        self.renew_error = None
        self.prime_result = make_status(priming=True)
        self.prime_error = None

    def status(self):
        self.events.append(("status",))
        return self.status_result

    def set_side_level(self, side, level, lease_seconds, *, on_stage=None):
        self.events.append(("set", side, level, lease_seconds))
        if on_stage is not None:
            for stage in control.SET_STAGES:
                on_stage(stage)
                if stage == self.fail_at_stage:
                    break
        if self.set_error is not None:
            raise self.set_error
        return self.set_result

    def renew_side_level(self, side, level, lease_seconds, *, on_stage=None):
        self.events.append(("renew", side, level, lease_seconds))
        if on_stage is not None:
            on_stage("lease")
            on_stage("confirm")
        if self.renew_error is not None:
            raise self.renew_error
        return self.renew_result

    def stop_side(self, side):
        self.events.append(("stop", side))
        return self.stop_side_result

    def stop_all(self):
        self.events.append(("stop-all",))
        return self.stop_all_result

    def begin_prime(self, *, on_stage=None):
        self.events.append(("prime",))
        if on_stage is not None:
            for stage in control.PRIME_STAGES:
                on_stage(stage)
        if self.prime_error is not None:
            raise self.prime_error
        return self.prime_result


class FrankControlIpcTests(unittest.TestCase):
    def test_exact_canonical_request_vocabulary(self) -> None:
        requests = (
            ipc.ControlRequest("status"),
            ipc.ControlRequest("set", side=control.Side.LEFT, level=-1),
            ipc.ControlRequest("stop", side=control.Side.RIGHT),
            ipc.ControlRequest("stop-all"),
            ipc.ControlRequest("prime"),
        )
        for request in requests:
            with self.subTest(operation=request.operation):
                document = ipc.encode_request(request)
                self.assertEqual(ipc.parse_request(document), request)
                self.assertLessEqual(len(document), ipc.MAX_REQUEST_BYTES)
        for invalid in (
            b"",
            b"{}\n",
            b'{"operation":"status","schema":true}\n',
            b'{"extra":0,"operation":"status","schema":1}\n',
            b'{"level":-1,"operation":"set","schema":1,"side":"middle"}\n',
            b'{"level":101,"operation":"set","schema":1,"side":"left"}\n',
            b'{"operation":"prime","schema":1,"side":"left"}\n',
            b'{ "operation":"status","schema":1}\n',
            b'{"operation":"status","schema":1}\nmore',
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ipc.FrankControlIpcError):
                    ipc.parse_request(invalid)

    def test_status_response_is_identity_blind_and_exact(self) -> None:
        status = make_status(left=59, target_left=-1)
        document = ipc.encode_status(status)
        value = ipc.parse_response(document)
        self.assertEqual(value["seconds_remaining_left"], 59)
        self.assertEqual(value["target_level_left"], -1)
        self.assertNotIn(b"sensor", document.lower())
        self.assertNotIn(status.settings_hex.encode("ascii"), document)
        self.assertEqual(
            ipc.parse_response(ipc.encode_error("rate-limited")),
            {
                "error": "rate-limited",
                "result": "error",
                "schema": 1,
            },
        )
        with self.assertRaises(ipc.FrankControlIpcError):
            ipc.parse_response(
                b'{"error":"rate-limited","result":"error","schema":true}\n'
            )


class ControlCoordinatorTests(unittest.TestCase):
    def _coordinator(self, clock_values):
        events = []
        manager = FakeManager(events)
        writer = FakeWriter(events)
        values = iter(clock_values)
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=lambda: next(values),
        )
        events.clear()
        return coordinator, manager, writer, events

    def test_set_arms_before_control_then_uses_fixed_short_lease(self) -> None:
        coordinator, _manager, writer, events = self._coordinator(
            (10000, 10010)
        )
        status = coordinator.handle(
            ipc.ControlRequest(
                "set",
                side=control.Side.LEFT,
                level=-1,
            )
        )
        self.assertEqual(
            events,
            [
                (
                    "state",
                    state.UNCERTAIN,
                    10000 + ipc.OPERATION_DEADLINE_SECONDS * 1000,
                ),
                (
                    "set",
                    control.Side.LEFT,
                    -1,
                    ipc.FIXED_LEASE_SECONDS,
                ),
                (
                    "state",
                    state.ARMED,
                    10010 + ipc.CLIENT_LIVENESS_SECONDS * 1000,
                ),
            ],
        )
        self.assertEqual(
            status.seconds_remaining_left,
            ipc.FIXED_LEASE_SECONDS,
        )
        self.assertEqual(writer.current.state, state.ARMED)
        self.assertLessEqual(ipc.FIXED_LEASE_SECONDS, 900)

    def test_confirmed_identical_target_renews_without_interruption(
        self,
    ) -> None:
        coordinator, manager, _writer, events = self._coordinator(
            (10000, 10010, 20000, 20010, 30000, 30010)
        )
        coordinator.handle(
            ipc.ControlRequest("set", side=control.Side.LEFT, level=-1)
        )
        events.clear()
        coordinator.handle(
            ipc.ControlRequest("set", side=control.Side.LEFT, level=-1)
        )
        kinds = [event[0] for event in events]
        self.assertIn("renew", kinds)
        self.assertNotIn("set", kinds)
        # A different level must fall back to the full fail-toward-off plan.
        manager.set_result = make_status(
            left=ipc.FIXED_LEASE_SECONDS,
            target_left=-5,
        )
        events.clear()
        coordinator.handle(
            ipc.ControlRequest("set", side=control.Side.LEFT, level=-5)
        )
        kinds = [event[0] for event in events]
        self.assertIn("set", kinds)
        self.assertNotIn("renew", kinds)

    def test_renewal_never_runs_for_an_inactive_or_primed_side(self) -> None:
        coordinator, manager, _writer, events = self._coordinator(
            (10000, 10010)
        )
        # No prior confirmed active state: the first set is always full.
        coordinator.handle(
            ipc.ControlRequest("set", side=control.Side.LEFT, level=-1)
        )
        kinds = [event[0] for event in events]
        self.assertIn("set", kinds)
        self.assertNotIn("renew", kinds)

    def test_poll_never_renews_client_liveness(self) -> None:
        coordinator, manager, writer, events = self._coordinator(
            (
                10000,
                10010,
                20000,
                10010 + ipc.CLIENT_LIVENESS_SECONDS * 1000,
            )
        )
        coordinator.handle(
            ipc.ControlRequest(
                "set",
                side=control.Side.LEFT,
                level=-1,
            )
        )
        deadline = writer.current.deadline_monotonic_ms
        events.clear()
        manager.status_result = make_status(left=40, target_left=-1)
        coordinator.poll()
        self.assertEqual(writer.current.deadline_monotonic_ms, deadline)
        self.assertEqual(
            events,
            [
                ("status",),
                ("state", state.ARMED, deadline),
            ],
        )
        with self.assertRaisesRegex(
            service.FrankControlServiceError,
            "lacks current client liveness",
        ):
            coordinator.poll()
        self.assertEqual(writer.current.state, state.UNCERTAIN)

    def test_confirmed_mcu_expiry_disarms_before_watchdog_deadline(
        self,
    ) -> None:
        coordinator, manager, writer, _events = self._coordinator(
            (10000, 10010, 40000)
        )
        coordinator.handle(
            ipc.ControlRequest(
                "set",
                side=control.Side.LEFT,
                level=-1,
            )
        )
        self.assertEqual(
            writer.current.deadline_monotonic_ms,
            10010 + ipc.CLIENT_LIVENESS_SECONDS * 1000,
        )
        manager.status_result = make_status()
        coordinator.poll()
        self.assertEqual(writer.current.state, state.IDLE)
        self.assertEqual(writer.current.deadline_monotonic_ms, 0)

    def test_chatty_set_is_rejected_without_touching_frank_or_deadline(
        self,
    ) -> None:
        coordinator, _manager, writer, events = self._coordinator(
            (10000, 10010, 12000)
        )
        request = ipc.ControlRequest(
            "set",
            side=control.Side.LEFT,
            level=-1,
        )
        coordinator.handle(request)
        deadline = writer.current.deadline_monotonic_ms
        events.clear()
        with self.assertRaises(service.FrankControlRateLimited):
            coordinator.handle(request)
        self.assertEqual(events, [])
        self.assertEqual(writer.current.deadline_monotonic_ms, deadline)

    def test_control_failure_remains_uncertain_for_external_trip(self) -> None:
        coordinator, manager, writer, events = self._coordinator((10000,))
        manager.set_error = control.FrankControlError("synthetic")
        with self.assertRaises(service.FrankControlNativeFailure) as caught:
            coordinator.handle(
                ipc.ControlRequest(
                    "set",
                    side=control.Side.LEFT,
                    level=-1,
                )
            )
        self.assertEqual(caught.exception.token, "native-failed")
        self.assertFalse(caught.exception.recovered)
        self.assertEqual(
            events,
            [
                (
                    "state",
                    state.UNCERTAIN,
                    10000 + ipc.OPERATION_DEADLINE_SECONDS * 1000,
                ),
                (
                    "set",
                    control.Side.LEFT,
                    -1,
                    ipc.FIXED_LEASE_SECONDS,
                ),
            ],
        )
        self.assertEqual(writer.current.state, state.UNCERTAIN)

    def test_stop_does_not_renew_the_other_side(self) -> None:
        coordinator, manager, writer, _events = self._coordinator(
            (10000, 10010, 20000, 20010)
        )
        coordinator.handle(
            ipc.ControlRequest(
                "set",
                side=control.Side.LEFT,
                level=-1,
            )
        )
        deadline = writer.current.deadline_monotonic_ms
        manager.stop_side_result = make_status(
            right=30,
            target_right=1,
        )
        coordinator.handle(
            ipc.ControlRequest("stop", side=control.Side.LEFT)
        )
        self.assertEqual(writer.current.state, state.ARMED)
        self.assertEqual(writer.current.deadline_monotonic_ms, deadline)

    def test_shutdown_positively_stops_before_disarming(self) -> None:
        coordinator, manager, writer, events = self._coordinator(
            (10000, 10010, 20000, 20010)
        )
        coordinator.handle(
            ipc.ControlRequest(
                "set",
                side=control.Side.LEFT,
                level=-1,
            )
        )
        events.clear()
        manager.stop_all_result = make_status()
        coordinator.shutdown()
        self.assertEqual(
            events,
            [
                (
                    "state",
                    state.UNCERTAIN,
                    20000 + ipc.OPERATION_DEADLINE_SECONDS * 1000,
                ),
                ("stop-all",),
                ("state", state.IDLE, 0),
            ],
        )
        self.assertEqual(writer.current.state, state.IDLE)

    def test_unowned_active_or_prime_state_fails_toward_estop(self) -> None:
        for observed in (
            make_status(left=30, target_left=-1),
            make_status(priming=True),
        ):
            with self.subTest(observed=observed):
                coordinator, manager, writer, _events = self._coordinator(
                    (10000,)
                )
                manager.status_result = observed
                with self.assertRaises(service.FrankControlServiceError):
                    coordinator.handle(ipc.ControlRequest("status"))
                self.assertEqual(writer.current.state, state.UNCERTAIN)

    def test_startup_state_is_unarmed_not_a_fabricated_inactive_status(
        self,
    ) -> None:
        events = []
        writer = FakeWriter(events)
        service.ControlCoordinator(
            FakeManager(events),
            writer,
            monotonic_ms=lambda: 1,
        )
        self.assertEqual(
            events,
            [("state", state.UNARMED, 0)],
        )


class FakeConnection:
    def __init__(self, *, fail_send: bool = False) -> None:
        self.sent: list[bytes] = []
        self.closed = False
        self.fail_send = fail_send

    def sendall(self, data: bytes) -> None:
        if self.fail_send:
            raise BrokenPipeError(32, "Broken pipe")
        self.sent.append(data)

    def close(self) -> None:
        self.closed = True


class ScriptedListener:
    def __init__(self, items, stop_event) -> None:
        self._items = list(items)
        self._stop = stop_event

    def accept_request(self):
        if not self._items:
            self._stop.set()
            return None
        return self._items.pop(0)


class NativeFailureClassificationTests(unittest.TestCase):
    def test_native_set_failures_classify_stage_and_class(self) -> None:
        cases = (
            (
                "duration-zero",
                control.FrankTransportError("x", reason="timeout"),
                "native-duration-zero-timeout",
                True,
            ),
            (
                "level",
                control.FrankTransportError("x", reason="closed"),
                "native-level-closed",
                True,
            ),
            (
                "lease",
                control.FrankTransportError("x"),
                "native-lease-io",
                True,
            ),
            (
                "confirm",
                control.FrankProtocolError("response-utf8"),
                "native-confirm-protocol",
                True,
            ),
            (
                "confirm",
                control.FrankLeaseNotConfirmedError("x", mismatch="duration"),
                "native-confirm-mismatch-duration",
                True,
            ),
            (
                "confirm",
                control.FrankLeaseNotConfirmedError("x", mismatch="level"),
                "native-confirm-mismatch-level",
                True,
            ),
            (
                "confirm",
                control.FrankLeaseNotConfirmedError("x"),
                "native-confirm-mismatch-both",
                True,
            ),
            (
                "lease",
                control.FrankRecoveryUnconfirmedError("x"),
                "native-recovery-failed",
                False,
            ),
            (
                "level",
                control.FrankControlError("x"),
                "native-failed",
                False,
            ),
        )
        for stage, error, token, recovered in cases:
            with self.subTest(token=token):
                failure = service._classify_native_set_failure(stage, error)
                self.assertEqual(failure.token, token)
                self.assertEqual(failure.recovered, recovered)
                self.assertIn(failure.token, ipc.ERRORS)

    def test_native_failure_tokens_are_bounded_and_identity_free(self) -> None:
        with self.assertRaises(ValueError):
            service.FrankControlNativeFailure(
                "raw-response-bytes",
                recovered=True,
            )
        for token in sorted(ipc.ERRORS):
            with self.subTest(token=token):
                encoded = ipc.encode_error(token)
                self.assertEqual(ipc.parse_response(encoded)["error"], token)

    def test_coordinator_reports_stage_from_manager_failure(self) -> None:
        events = []
        manager = FakeManager(events)
        writer = FakeWriter(events)
        clock = iter((10000,))
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=lambda: next(clock),
        )
        manager.set_error = control.FrankTransportError("x", reason="timeout")
        manager.fail_at_stage = "lease"
        with self.assertRaises(service.FrankControlNativeFailure) as caught:
            coordinator.handle(
                ipc.ControlRequest(
                    "set",
                    side=control.Side.LEFT,
                    level=1,
                )
            )
        self.assertEqual(caught.exception.token, "native-lease-timeout")
        self.assertTrue(caught.exception.recovered)
        self.assertEqual(writer.current.state, state.UNCERTAIN)


class OwnedPrimeCoordinatorTests(unittest.TestCase):
    def _coordinator(self, clock_values):
        events = []
        manager = FakeManager(events)
        writer = FakeWriter(events)
        values = iter(clock_values)
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=lambda: next(values),
        )
        events.clear()
        return coordinator, manager, writer, events

    def test_prime_arms_a_service_side_liveness_lease(self) -> None:
        coordinator, _manager, writer, events = self._coordinator(
            (10000, 10010)
        )
        status = coordinator.handle(ipc.ControlRequest("prime"))
        self.assertTrue(status.priming)
        self.assertEqual(
            events,
            [
                (
                    "state",
                    state.UNCERTAIN,
                    10000 + ipc.PRIME_OPERATION_DEADLINE_SECONDS * 1000,
                ),
                ("prime",),
                (
                    "state",
                    state.ARMED,
                    10010 + ipc.PRIME_LIVENESS_SECONDS * 1000,
                ),
            ],
        )

    def test_renewal_extends_but_plain_status_does_not(self) -> None:
        coordinator, manager, writer, _events = self._coordinator(
            (10000, 10010, 16000, 16010, 22000, 22010)
        )
        coordinator.handle(ipc.ControlRequest("prime"))
        first_deadline = writer.current.deadline_monotonic_ms
        manager.status_result = make_status(priming=True)
        coordinator.handle(ipc.ControlRequest("status"))
        self.assertEqual(writer.current.state, state.ARMED)
        self.assertEqual(
            writer.current.deadline_monotonic_ms,
            first_deadline,
        )
        coordinator.handle(ipc.ControlRequest("prime"))
        self.assertEqual(
            writer.current.deadline_monotonic_ms,
            22000 + ipc.PRIME_LIVENESS_SECONDS * 1000,
        )

    def test_modes_are_mutually_exclusive_without_native_exchanges(
        self,
    ) -> None:
        coordinator, manager, _writer, events = self._coordinator(
            (10000, 10010, 16000)
        )
        coordinator.handle(ipc.ControlRequest("prime"))
        events.clear()
        with self.assertRaises(service.FrankControlBusy) as busy:
            coordinator.handle(
                ipc.ControlRequest(
                    "set",
                    side=control.Side.LEFT,
                    level=1,
                )
            )
        self.assertEqual(busy.exception.token, "prime-active")
        self.assertEqual(events, [])

        coordinator, manager, _writer, events = self._coordinator(
            (10000, 10010, 16000)
        )
        coordinator.handle(
            ipc.ControlRequest("set", side=control.Side.LEFT, level=1)
        )
        events.clear()
        with self.assertRaises(service.FrankControlBusy) as busy:
            coordinator.handle(ipc.ControlRequest("prime"))
        self.assertEqual(busy.exception.token, "thermal-active")
        self.assertEqual(events, [])

    def test_expired_prime_liveness_fails_toward_the_watchdog(self) -> None:
        expiry = 10010 + ipc.PRIME_LIVENESS_SECONDS * 1000
        coordinator, manager, writer, _events = self._coordinator(
            (10000, 10010, expiry + 1000)
        )
        coordinator.handle(ipc.ControlRequest("prime"))
        manager.status_result = make_status(priming=True)
        with self.assertRaises(service.FrankControlServiceError):
            coordinator.poll()
        self.assertEqual(writer.current.state, state.UNCERTAIN)

    def test_stop_all_ends_owned_prime_and_disarms(self) -> None:
        coordinator, manager, writer, _events = self._coordinator(
            (10000, 10010, 16000, 16010)
        )
        coordinator.handle(ipc.ControlRequest("prime"))
        manager.stop_all_result = make_status()
        coordinator.handle(ipc.ControlRequest("stop-all"))
        self.assertEqual(writer.current.state, state.IDLE)
        manager.status_result = make_status()
        # Ownership was cleared: later idle status stays idle.
        self.assertEqual(writer.current.deadline_monotonic_ms, 0)

    def test_mixed_prime_and_thermal_state_is_never_owned(self) -> None:
        coordinator, manager, writer, _events = self._coordinator(
            (10000, 10010)
        )
        manager.prime_result = make_status(priming=True, left=30)
        with self.assertRaises(service.FrankControlServiceError):
            coordinator.handle(ipc.ControlRequest("prime"))
        self.assertEqual(writer.current.state, state.UNCERTAIN)

    def _primed_session(self):
        """A prime session held open by renewals, as the adapter does."""

        events = []
        manager = FakeManager(events)
        writer = FakeWriter(events)
        clock = MutableClock(10000)
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=clock,
        )
        events.clear()
        coordinator.handle(ipc.ControlRequest("prime"))
        manager.status_result = make_status(priming=True)
        manager.stop_all_result = make_status()
        return coordinator, manager, writer, events, clock

    def _renew_until(self, coordinator, clock, elapsed_ms):
        step = ipc.PRIME_LIVENESS_SECONDS * 1000 // 2
        target = clock.value + elapsed_ms
        while clock.value + step < target:
            clock.value += step
            coordinator.handle(ipc.ControlRequest("prime"))

    def test_session_cap_stops_prime_and_requires_a_new_action(self) -> None:
        coordinator, _manager, writer, events, clock = self._primed_session()
        cap_ms = ipc.PRIME_SESSION_MAX_SECONDS * 1000
        self._renew_until(coordinator, clock, cap_ms)
        events.clear()
        clock.value += ipc.PRIME_LIVENESS_SECONDS * 1000 // 2
        with self.assertRaises(service.FrankControlBusy) as busy:
            coordinator.handle(ipc.ControlRequest("prime"))
        self.assertEqual(busy.exception.token, "prime-session-limit")
        # The cap performs a real stop and lands the watchdog record idle.
        self.assertIn(("stop-all",), events)
        self.assertEqual(writer.current.state, state.IDLE)

    def test_cooldown_blocks_immediate_restart_after_the_cap(self) -> None:
        coordinator, _manager, _writer, _events, clock = (
            self._primed_session()
        )
        self._renew_until(
            coordinator,
            clock,
            ipc.PRIME_SESSION_MAX_SECONDS * 1000,
        )
        clock.value += ipc.PRIME_LIVENESS_SECONDS * 1000 // 2
        with self.assertRaises(service.FrankControlBusy):
            coordinator.handle(ipc.ControlRequest("prime"))
        # Still inside the cooldown: a renewal in flight cannot restart it.
        clock.value += ipc.PRIME_COOLDOWN_SECONDS * 1000 // 2
        with self.assertRaises(service.FrankControlBusy) as busy:
            coordinator.handle(ipc.ControlRequest("prime"))
        self.assertEqual(busy.exception.token, "prime-session-limit")
        # After the cooldown a fresh owner action starts a new session.
        clock.value += ipc.PRIME_COOLDOWN_SECONDS * 1000
        status = coordinator.handle(ipc.ControlRequest("prime"))
        self.assertTrue(status.priming)

    def test_prime_failure_classification_reaches_the_client(self) -> None:
        coordinator, manager, _writer, _events = self._coordinator(
            (10000,)
        )
        manager.prime_error = control.FrankPrimeNotConfirmedError("x")
        with self.assertRaises(service.FrankControlNativeFailure) as caught:
            coordinator.handle(ipc.ControlRequest("prime"))
        self.assertEqual(
            caught.exception.token,
            "native-prime-confirm-mismatch",
        )
        self.assertTrue(caught.exception.recovered)


class RecoveryTests(unittest.TestCase):
    def _recovering(self, clock_values):
        events = []
        manager = FakeManager(events)
        writer = FakeWriter(events)
        writer.current = state.WatchdogState(
            sequence=1,
            state=state.UNCERTAIN,
            deadline_monotonic_ms=1,
        )
        writer.sequence = 1
        values = iter(clock_values)
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=lambda: next(values),
        )
        return coordinator, manager, writer, events

    def test_inherited_state_arms_a_window_longer_than_the_lease(
        self,
    ) -> None:
        coordinator, _manager, writer, _events = self._recovering((1000,))
        self.assertTrue(coordinator.recovering)
        self.assertEqual(writer.current.state, state.UNCERTAIN)
        self.assertEqual(
            writer.current.deadline_monotonic_ms,
            1000 + ipc.RECOVERY_DEADLINE_SECONDS * 1000,
        )

    def test_residual_lease_defers_rather_than_failing(self) -> None:
        coordinator, manager, writer, _events = self._recovering(
            (1000, 2000, 3000)
        )
        armed = writer.current.deadline_monotonic_ms
        manager.stop_all_result = make_status(left=45, target_left=-1)
        self.assertIsNone(coordinator.recover())
        self.assertTrue(coordinator.recovering)
        # The window is never extended by a retry.
        self.assertEqual(writer.current.deadline_monotonic_ms, armed)
        manager.stop_all_result = make_status()
        settled = coordinator.recover()
        self.assertIsNotNone(settled)
        self.assertFalse(coordinator.recovering)
        self.assertEqual(writer.current.state, state.IDLE)

    def test_recovery_never_raises_for_control_class_failures(self) -> None:
        for error in (
            control.FrankControlError("ambiguous"),
            control.FrankTransportError("x", reason="timeout"),
            control.FrankProtocolError("response-utf8"),
        ):
            with self.subTest(error=type(error).__name__):
                coordinator, manager, _writer, _events = self._recovering(
                    (1000, 2000)
                )

                def failing_stop_all():
                    raise error

                manager.stop_all = failing_stop_all
                self.assertIsNone(coordinator.recover())
                self.assertTrue(coordinator.recovering)

    def test_requests_are_rejected_while_recovering(self) -> None:
        coordinator, _manager, _writer, _events = self._recovering((1000,))
        with self.assertRaises(service.FrankControlBusy) as busy:
            coordinator.handle(
                ipc.ControlRequest("set", side=control.Side.LEFT, level=-1)
            )
        self.assertEqual(busy.exception.token, "recovering")


class TimeBudgetTests(unittest.TestCase):
    def test_budgets_cover_worst_case_native_envelopes(self) -> None:
        exchange = (
            service.FRANK_EXCHANGE_TIMEOUT_SECONDS
            + control.RESPONSE_SETTLE_SECONDS
        )
        accept = service.FRANK_ACCEPT_TIMEOUT_SECONDS
        # set: duration-zero, level, lease, confirm, the bounded
        # confirmation settle, then internal recovery over a replacement
        # session (accept, stop, confirmation status).
        settle = control.CONFIRM_SETTLE_ATTEMPTS * (
            exchange + control.CONFIRM_SETTLE_WAIT_SECONDS
        )
        prime_settle = control.PRIME_CONFIRM_SETTLE_ATTEMPTS * (
            exchange + control.PRIME_CONFIRM_SETTLE_WAIT_SECONDS
        )
        stop_all_envelope = 4 * exchange + prime_settle
        set_envelope = 4 * exchange + settle + accept + 2 * exchange
        prime_envelope = (
            2 * exchange + prime_settle + accept + stop_all_envelope
        )
        self.assertLess(set_envelope, ipc.OPERATION_DEADLINE_SECONDS)
        self.assertLess(
            prime_envelope,
            ipc.PRIME_OPERATION_DEADLINE_SECONDS,
        )
        self.assertLess(
            stop_all_envelope + accept,
            ipc.PRIME_OPERATION_DEADLINE_SECONDS,
        )
        timeouts = platform.CONTROL_OPERATION_TIMEOUT_SECONDS
        self.assertEqual(set(timeouts), set(ipc.OPERATIONS))
        self.assertGreater(timeouts["set"], ipc.OPERATION_DEADLINE_SECONDS)
        self.assertGreater(
            timeouts["prime"],
            ipc.PRIME_OPERATION_DEADLINE_SECONDS,
        )
        self.assertGreater(timeouts["status"], exchange)
        self.assertGreater(timeouts["stop"], 2 * exchange + accept)
        self.assertGreater(timeouts["stop-all"], stop_all_envelope + accept)
        # Prime is leased at the service boundary only (no MCU auto-expiry):
        # its liveness must stay comfortably under the armed thermal
        # deadline and the renewal cadence must fit inside it.
        self.assertLess(
            ipc.PRIME_LIVENESS_SECONDS,
            ipc.CLIENT_LIVENESS_SECONDS,
        )
        self.assertGreater(
            ipc.PRIME_LIVENESS_SECONDS,
            2 * ipc.MINIMUM_PRIME_INTERVAL_SECONDS,
        )
        # Recovery must be able to outlast the worst residual actuation it
        # inherits, or a restart mid-lease can never confirm a stop.
        self.assertGreater(
            ipc.RECOVERY_DEADLINE_SECONDS,
            ipc.FIXED_LEASE_SECONDS,
        )
        self.assertGreater(
            ipc.RECOVERY_DEADLINE_SECONDS,
            ipc.PRIME_LIVENESS_SECONDS,
        )
        self.assertLess(
            ipc.RECOVERY_RETRY_SECONDS * 4,
            ipc.RECOVERY_DEADLINE_SECONDS,
        )
        # The uncertain deadline stays below the MCU lease and the armed
        # client-liveness deadline, so the layered failsafes keep their
        # relative order.
        self.assertLess(
            ipc.OPERATION_DEADLINE_SECONDS,
            ipc.FIXED_LEASE_SECONDS,
        )
        self.assertLess(
            ipc.FIXED_LEASE_SECONDS,
            ipc.CLIENT_LIVENESS_SECONDS,
        )


class ControlLoopFailureContainmentTests(unittest.TestCase):
    def _loop(self, items, clock_values):
        events = []
        manager = FakeManager(events)
        writer = FakeWriter(events)
        if callable(clock_values):
            clock = clock_values
        else:
            values = iter(clock_values)
            clock = lambda: next(values)  # noqa: E731
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=clock,
        )
        events.clear()
        stop_event = threading.Event()
        listener = ScriptedListener(items, stop_event)
        published = []
        return (
            manager,
            writer,
            coordinator,
            listener,
            stop_event,
            published,
        )

    def _run(self, listener, coordinator, stop_event, published) -> None:
        service._run_control_loop(
            listener,
            coordinator,
            stop_event,
            notify_ready=lambda: None,
            monotonic_ms=lambda: 0,
            publish_status=lambda status, reason=None: published.append(
                (status, reason)
            ),
        )

    def test_departed_client_never_stops_the_service(self) -> None:
        connection = FakeConnection(fail_send=True)
        request = ipc.ControlRequest("status")
        manager, writer, coordinator, listener, stop_event, published = (
            self._loop([(connection, request)], (1000, 2000))
        )
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self._run(listener, coordinator, stop_event, published)
        self.assertTrue(connection.closed)
        self.assertEqual(writer.current.state, state.IDLE)
        self.assertIn(
            "FRANK_CONTROL_CLIENT_GONE=status",
            errors.getvalue(),
        )

    def test_recovered_native_failure_answers_and_keeps_serving(self) -> None:
        connection = FakeConnection()
        request = ipc.ControlRequest(
            "set",
            side=control.Side.LEFT,
            level=1,
        )
        manager, writer, coordinator, listener, stop_event, published = (
            self._loop([(connection, request)], (1000, 2000, 3000))
        )
        manager.set_error = control.FrankTransportError("x", reason="timeout")
        manager.fail_at_stage = "lease"
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self._run(listener, coordinator, stop_event, published)
        self.assertEqual(
            connection.sent,
            [ipc.encode_error("native-lease-timeout")],
        )
        self.assertTrue(connection.closed)
        self.assertEqual(writer.current.state, state.IDLE)
        self.assertEqual(len(published), 2)
        self.assertIn(
            "FRANK_CONTROL_NATIVE_FAILURE=native-lease-timeout",
            errors.getvalue(),
        )
        self.assertIn(
            "FRANK_CONTROL_NATIVE_RECOVERY=confirmed",
            errors.getvalue(),
        )

    def test_unconfirmed_recovery_enters_supervised_recovery(self) -> None:
        connection = FakeConnection()
        request = ipc.ControlRequest("set", side=control.Side.LEFT, level=1)
        manager, writer, coordinator, listener, stop_event, published = (
            self._loop([(connection, request)], MutableClock(1000))
        )
        manager.set_error = control.FrankRecoveryUnconfirmedError("x")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            # No exception escapes: the process stays up and reconciles.
            self._run(listener, coordinator, stop_event, published)
        self.assertEqual(
            connection.sent,
            [ipc.encode_error("native-recovery-failed")],
        )
        self.assertTrue(connection.closed)
        self.assertIn(
            "FRANK_CONTROL_NATIVE_RECOVERY=unconfirmed",
            errors.getvalue(),
        )
        self.assertIn("FRANK_CONTROL_RECOVERY=confirmed", errors.getvalue())
        self.assertFalse(coordinator.recovering)
        self.assertEqual(writer.current.state, state.IDLE)

    def test_unconfirmable_recovery_stays_bounded_and_rejects(self) -> None:
        connection = FakeConnection()
        request = ipc.ControlRequest("set", side=control.Side.LEFT, level=1)
        manager, writer, coordinator, listener, stop_event, published = (
            self._loop([(connection, request)], MutableClock(1000))
        )
        manager.set_error = control.FrankRecoveryUnconfirmedError("x")

        def failing_stop_all():
            raise control.FrankTransportError("x", reason="timeout")

        manager.stop_all = failing_stop_all
        with contextlib.redirect_stderr(io.StringIO()):
            self._run(listener, coordinator, stop_event, published)
        self.assertTrue(coordinator.recovering)
        self.assertEqual(writer.current.state, state.UNCERTAIN)
        with self.assertRaises(service.FrankControlBusy) as busy:
            coordinator.handle(ipc.ControlRequest("status"))
        self.assertEqual(busy.exception.token, "recovering")

    def test_unconfirmable_stop_recovers_in_place(self) -> None:
        connection = FakeConnection()
        request = ipc.ControlRequest("stop-all")
        manager, writer, coordinator, listener, stop_event, published = (
            self._loop([(connection, request)], MutableClock(1000))
        )

        def failing_stop_all():
            raise control.FrankTransportError("x", reason="timeout")

        manager.stop_all = failing_stop_all
        manager.status_result = make_status(left=30, target_left=-1)
        with contextlib.redirect_stderr(io.StringIO()):
            # The process survives rather than exiting and dropping the
            # socket that every Home Assistant entity depends on.
            self._run(listener, coordinator, stop_event, published)
        self.assertEqual(
            connection.sent,
            [ipc.encode_error("native-failed")],
        )
        self.assertTrue(connection.closed)
        self.assertTrue(coordinator.recovering)
        self.assertEqual(writer.current.state, state.UNCERTAIN)

    def test_late_confirmed_stop_is_reported_without_recovery(self) -> None:
        connection = FakeConnection()
        request = ipc.ControlRequest("stop", side=control.Side.LEFT)
        manager, writer, coordinator, listener, stop_event, published = (
            self._loop([(connection, request)], MutableClock(1000))
        )

        def late_stop_side(_side):
            raise control.FrankControlError("left did not report stopped")

        manager.stop_side = late_stop_side
        manager.status_result = make_status()
        with contextlib.redirect_stderr(io.StringIO()):
            self._run(listener, coordinator, stop_event, published)
        # The stop did take effect; only its confirmation was late.
        self.assertEqual(
            connection.sent,
            [ipc.encode_error("native-stop-confirmed")],
        )
        self.assertFalse(coordinator.recovering)
        self.assertEqual(writer.current.state, state.IDLE)


class ControlServiceBoundaryTests(unittest.TestCase):
    def test_mqtt_peer_identity_is_named_positive_and_exact(self) -> None:
        entry = type(
            "Entry",
            (),
            {
                "pw_name": service.MQTT_SERVICE_ACCOUNT,
                "pw_uid": 2345,
                "pw_gid": 2346,
            },
        )()
        with mock.patch.object(service.pwd, "getpwnam", return_value=entry):
            self.assertEqual(service._resolve_mqtt_peer(), (2345, 2346))
        for bad in (
            type(
                "Entry",
                (),
                {"pw_name": "other", "pw_uid": 2345, "pw_gid": 2346},
            )(),
            type(
                "Entry",
                (),
                {
                    "pw_name": service.MQTT_SERVICE_ACCOUNT,
                    "pw_uid": 0,
                    "pw_gid": 2346,
                },
            )(),
        ):
            with self.subTest(bad=bad.pw_name):
                with mock.patch.object(
                    service.pwd,
                    "getpwnam",
                    return_value=bad,
                ):
                    with self.assertRaises(
                        service.FrankControlServiceError
                    ):
                        service._resolve_mqtt_peer()

    def test_startup_transport_wait_does_not_fabricate_actuation_or_trip(
        self,
    ) -> None:
        events = []
        writer = FakeWriter(events)
        manager = FakeManager(events)

        def fail_status():
            events.append(("status",))
            raise control.FrankTransportError("Frank not connected yet")

        manager.status = fail_status
        clock = iter((0, 5000))
        coordinator = service.ControlCoordinator(
            manager,
            writer,
            monotonic_ms=lambda: next(clock),
        )
        events.clear()
        stop_event = threading.Event()
        published = []

        def publish(status, reason):
            published.append((status, reason))
            if reason is not None:
                stop_event.set()

        class NoClient:
            @staticmethod
            def accept_request():
                return None

        service._run_control_loop(
            NoClient(),
            coordinator,
            stop_event,
            notify_ready=lambda: events.append(("ready",)),
            monotonic_ms=lambda: next(clock),
            publish_status=publish,
        )
        self.assertEqual(writer.current.state, state.UNARMED)
        self.assertEqual(
            published,
            [
                (None, None),
                (None, "transport-failed"),
            ],
        )

    def test_root_listener_is_one_request_per_connection_and_cleans_up(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "control.sock"
            listener = service.RootControlListener(
                path,
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
            )
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.connect(os.fspath(path))
            request = ipc.ControlRequest(
                "set",
                side=control.Side.RIGHT,
                level=1,
            )
            client.sendall(ipc.encode_request(request))
            accepted = listener.accept_request()
            self.assertIsNotNone(accepted)
            server, observed = accepted
            self.assertEqual(observed, request)
            server.close()
            client.close()
            listener.close()
            self.assertFalse(path.exists())

    def test_target_sources_parse_as_python39_and_defer_annotations(
        self,
    ) -> None:
        sources = (
            "pod3_frank_control_ipc.py",
            "pod3_frank_control_runtime.py",
            "pod3_frank_watchdog_state.py",
            "run_pod3_frank_control_service.py",
            "run_pod3_frank_control_watchdog.py",
            "stop_pod3_frank_control_once.py",
        )
        for filename in sources:
            with self.subTest(filename=filename):
                text = (SCRIPTS / filename).read_text(encoding="utf-8")
                ast.parse(text, filename=filename, feature_version=(3, 9))
                self.assertIn(
                    "from __future__ import annotations",
                    text,
                )

    def test_control_service_has_no_mqtt_network_i2c_or_prime_surface(
        self,
    ) -> None:
        source = (
            SCRIPTS / "run_pod3_frank_control_service.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "AF_INET",
            "AF_INET6",
            "paho",
            "mosquitto",
            "systemctl",
            "/dev/i2c",
            "prime_start_request",
            "run_bounded_prime",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
