#!/usr/bin/env python3
"""Host-only tests for finite lease renewal and fail-safe control state."""

from __future__ import annotations

import ast
import importlib.util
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

    def status(self):
        self.events.append(("status",))
        return self.status_result

    def set_side_level(self, side, level, lease_seconds):
        self.events.append(("set", side, level, lease_seconds))
        if self.set_error is not None:
            raise self.set_error
        return self.set_result

    def stop_side(self, side):
        self.events.append(("stop", side))
        return self.stop_side_result

    def stop_all(self):
        self.events.append(("stop-all",))
        return self.stop_all_result


class FrankControlIpcTests(unittest.TestCase):
    def test_exact_canonical_request_vocabulary(self) -> None:
        requests = (
            ipc.ControlRequest("status"),
            ipc.ControlRequest("set", side=control.Side.LEFT, level=-1),
            ipc.ControlRequest("stop", side=control.Side.RIGHT),
            ipc.ControlRequest("stop-all"),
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
            b'{"operation":"prime","schema":1}\n',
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
                ("state", state.UNCERTAIN, 15000),
                (
                    "set",
                    control.Side.LEFT,
                    -1,
                    ipc.FIXED_LEASE_SECONDS,
                ),
                ("state", state.ARMED, 50010),
            ],
        )
        self.assertEqual(status.seconds_remaining_left, 30)
        self.assertEqual(writer.current.state, state.ARMED)
        self.assertEqual(
            ipc.FIXED_LEASE_SECONDS,
            30,
            "the release ceiling is not the normal renewal value",
        )

    def test_poll_never_renews_client_liveness(self) -> None:
        coordinator, manager, writer, events = self._coordinator(
            (10000, 10010, 20000, 50010)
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
        self.assertEqual(writer.current.deadline_monotonic_ms, 50010)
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
        with self.assertRaises(control.FrankControlError):
            coordinator.handle(
                ipc.ControlRequest(
                    "set",
                    side=control.Side.LEFT,
                    level=-1,
                )
            )
        self.assertEqual(
            events,
            [
                ("state", state.UNCERTAIN, 15000),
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
                ("state", state.UNCERTAIN, 25000),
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
