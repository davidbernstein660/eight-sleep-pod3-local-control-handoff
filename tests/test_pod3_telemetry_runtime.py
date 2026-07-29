#!/usr/bin/env python3
"""Host-only tests for the bounded telemetry runtime coordinator."""

import binascii
import importlib.util
import json
import pathlib
import sys
import threading
import time
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
SOURCE = SCRIPTS / "pod3_telemetry_runtime.py"
UNIT = ROOT / "systemd" / "pod3-telemetry.service"
SPEC = importlib.util.spec_from_file_location("pod3_runtime", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load telemetry runtime")
RUNTIME = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNTIME)

PRIVATE_TEST_IPV4 = ".".join(("10", "23", "45", "67"))


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def diagnostic(text: str) -> bytes:
    encoded = text.encode("ascii")
    return b"\x07" + bytes([len(encoded)]) + encoded


def temperature(left: int, right: int, heatsink: int) -> bytes:
    return (
        b"\x41"
        + left.to_bytes(2, "big")
        + right.to_bytes(2, "big")
        + heatsink.to_bytes(2, "big")
        + b"\x09\x01"
    )


def payload_json(item):
    return json.loads(item.payload.decode("ascii"))


def wait_until(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError("condition did not become true")


class FakeUart(RUNTIME.platform.FrozenUart):
    __slots__ = ("chunks", "lock", "read_count", "restored", "trace")

    def __init__(self, chunks=(), trace=None):
        super().__init__(99, 1234, [0, 0, 0, 0, 0, 0, [0] * 32])
        self.chunks = list(chunks)
        self.lock = threading.Lock()
        self.read_count = 0
        self.restored = False
        self.trace = [] if trace is None else trace

    def append(self, chunk):
        with self.lock:
            self.chunks.append(chunk)

    def read(self, maximum_bytes=4096):
        if maximum_bytes > 4096:
            raise ValueError()
        with self.lock:
            self.read_count += 1
            if self.chunks:
                return self.chunks.pop(0)
        return b""

    def restore_and_close(self):
        if self.descriptor is None:
            return
        self.trace.append("uart_restore")
        self.restored = True
        self.descriptor = None


class FakeClient:
    def __init__(
        self,
        *,
        trace=None,
        connect_error=None,
        block_connect=False,
        block_first_publish=False,
        monotonic=time.monotonic,
    ):
        self.trace = [] if trace is None else trace
        self.connect_error = connect_error
        self.block_connect = block_connect
        self.block_first_publish = block_first_publish
        self.monotonic = monotonic
        self.connect_entered = threading.Event()
        self.connect_release = threading.Event()
        self.block_entered = threading.Event()
        self.block_release = threading.Event()
        self.connected = False
        self.connect_calls = []
        self.publications = []
        self.aborted = False
        self.disconnected = False
        self.server_keep_alive_seconds = 60
        self.ping_count = 0

    def connect(self, *arguments):
        self.connect_calls.append(arguments)
        if self.block_connect:
            self.connect_entered.set()
            if not self.connect_release.wait(3.0):
                raise RUNTIME.mqtt_transport.MqttConnectTimeout()
        if self.connect_error is not None:
            raise self.connect_error
        self.connected = True
        self.trace.append("connect")

    def publish(self, topic, payload, retain, on_sent=None):
        if on_sent is not None:
            on_sent(self.monotonic())
        if self.block_first_publish and not self.publications:
            self.block_entered.set()
            if not self.block_release.wait(3.0):
                raise RUNTIME.mqtt_transport.MqttPubackTimeout()
        self.publications.append((topic, payload, retain))
        self.trace.append(("publish", topic, payload, retain))
        return 0

    def abort(self):
        self.aborted = True
        self.connected = False
        self.trace.append("abort")

    def ping(self):
        self.ping_count += 1
        self.trace.append("ping")

    def graceful_disconnect(self):
        self.disconnected = True
        self.connected = False
        self.trace.append("disconnect")


class ClientFactory:
    def __init__(self, clients):
        self.clients = list(clients)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if not self.clients:
            raise AssertionError("unexpected extra MQTT client")
        return self.clients.pop(0)


class ControlledClock:
    def __init__(self, initial=100.0):
        self.value = initial
        self.lock = threading.Lock()

    def __call__(self):
        with self.lock:
            return self.value

    def advance(self, seconds):
        with self.lock:
            self.value += seconds


def deployment_config():
    return RUNTIME.platform.DeploymentConfig(
        PRIVATE_TEST_IPV4,
        1883,
        "pod_test",
        "plain",
        "telemetry-user",
        b"not-a-real-password",
    )


def complete_startup(coordinator, now=100.0):
    preamble = coordinator.begin_connection(now=now)
    for index, item in enumerate(preamble, start=1):
        coordinator.publish_succeeded(item, now=now + index / 10)
    coordinator.finish_connection_startup(now=now + 0.6)
    return preamble


def complete_sequential_startup_at_transport_bounds(
    coordinator,
    on_ack=None,
):
    preamble = coordinator.begin_connection(now=0.0)
    now = 0.0
    link_handoffs = []
    for item in preamble:
        handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(item, now=handoff)
        if item.key == "status_link":
            link_handoffs.append(handoff)
        now = (
            handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(item, now=now)
        if on_ack is not None:
            on_ack(item, now)
    coordinator.finish_connection_startup(now=now)
    return preamble, now, link_handoffs


class SlotTests(unittest.TestCase):
    def make_item(self, key, token, *, event=False):
        return RUNTIME.PublishItem(
            key,
            "eight_sleep/pod_test/v1/" + key,
            b"payload",
            False,
            1,
            token,
            100.0,
            event=event,
        )

    def test_state_slots_overwrite_and_event_slot_never_overwrites(self):
        slots = RUNTIME.LatestPublishSlots(
            tuple(RUNTIME.STATE_SLOT_KEYS | {RUNTIME.EVENT_SLOT_KEY})
        )
        first = self.make_item("status_link", 1)
        second = self.make_item("status_link", 2)
        self.assertTrue(slots.put(first))
        self.assertTrue(slots.put(second))
        self.assertIs(slots.take("status_link"), second)

        event_one = self.make_item(
            RUNTIME.EVENT_SLOT_KEY,
            3,
            event=True,
        )
        event_two = self.make_item(
            RUNTIME.EVENT_SLOT_KEY,
            4,
            event=True,
        )
        self.assertTrue(slots.put(event_one))
        self.assertFalse(slots.put(event_two))
        self.assertIs(slots.take(RUNTIME.EVENT_SLOT_KEY), event_one)

    def test_event_expiry_is_exact_and_bounded(self):
        slots = RUNTIME.LatestPublishSlots(
            tuple(RUNTIME.STATE_SLOT_KEYS | {RUNTIME.EVENT_SLOT_KEY})
        )
        event = self.make_item(RUNTIME.EVENT_SLOT_KEY, 1, event=True)
        slots.put(event)
        self.assertEqual(slots.expire_event(101.999, 1), 0)
        self.assertEqual(slots.expire_event(102.0, 1), 1)
        self.assertEqual(slots.keys, frozenset())

    def test_backoff_sequence_is_capped_with_bounded_jitter(self):
        for index, expected in enumerate(
            RUNTIME.RECONNECT_BACKOFF_SECONDS
        ):
            low = RUNTIME.compute_backoff_seconds(index, 0)
            high = RUNTIME.compute_backoff_seconds(index, 65535)
            self.assertGreaterEqual(
                low,
                expected * (1.0 - RUNTIME.BACKOFF_JITTER_FRACTION),
            )
            self.assertLessEqual(
                high,
                RUNTIME.RECONNECT_BACKOFF_SECONDS[-1],
            )
        self.assertEqual(
            RUNTIME.compute_backoff_seconds(100, 65535),
            60.0,
        )

    def test_negotiated_keepalive_ping_interval_is_bounded(self):
        self.assertIsNone(RUNTIME.keepalive_ping_interval(0))
        self.assertEqual(RUNTIME.keepalive_ping_interval(1), 0.5)
        self.assertEqual(RUNTIME.keepalive_ping_interval(30), 15.0)
        with self.assertRaises(ValueError):
            RUNTIME.keepalive_ping_interval(True)


class CoordinatorTests(unittest.TestCase):
    def make(self):
        return RUNTIME.RuntimeCoordinator(
            "pod_test",
            monotonic=lambda: 100.0,
        )

    def prepare_current_link(self):
        coordinator = self.make()
        complete_startup(coordinator, now=0.0)
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21),
            now=1.0,
        )
        bridge = coordinator.next_publish(now=1.0)
        coordinator.publish_started(bridge, now=1.1)
        coordinator.publish_succeeded(bridge, now=1.1)
        link = coordinator.next_publish(now=1.2)
        coordinator.publish_started(link, now=1.3)
        coordinator.publish_succeeded(link, now=1.3)
        online = coordinator.next_publish(now=1.4)
        coordinator.publish_started(online, now=1.4)
        coordinator.publish_succeeded(online, now=1.4)
        return coordinator, 1.3

    def test_post_connack_preamble_is_exact_and_cutoff_bound(self):
        coordinator = self.make()
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21),
            now=90.0,
        )
        preamble = coordinator.begin_connection(now=100.0)
        self.assertEqual(
            [item.key for item in preamble],
            [
                "availability_link",
                "availability_temperature",
                "status_bridge",
                "availability_bridge",
                "status_link",
            ],
        )
        self.assertEqual(
            [item.payload for item in preamble[:2]],
            [b"offline", b"offline"],
        )
        self.assertTrue(all(item.retain for item in preamble[:2]))
        self.assertEqual(
            payload_json(preamble[2])["state"],
            "starting",
        )
        self.assertEqual(
            preamble[3].payload,
            b"online",
        )
        self.assertTrue(preamble[3].retain)
        self.assertEqual(
            payload_json(preamble[4])["state"],
            "synchronizing",
        )
        self.assertFalse(preamble[4].retain)
        snapshot = coordinator.snapshot()
        self.assertEqual(snapshot["connection_seq"], 1)
        self.assertEqual(snapshot["cutoff_frame_seq"], 2)
        self.assertFalse(snapshot["publisher_ready"])

    def test_sequential_preamble_preserves_first_live_link_cadence(self):
        coordinator = self.make()

        def feed_after_bridge_online(item, now):
            if item.key == "availability_bridge":
                coordinator.feed_uart(
                    framed(b"\x53" + b"\x00" * 8)
                    + framed(b"\x54" + b"\x00" * 21),
                    now=now,
                )

        _, now, link_handoffs = (
            complete_sequential_startup_at_transport_bounds(
                coordinator,
                on_ack=feed_after_bridge_online,
            )
        )
        self.assertEqual(link_handoffs, [16.5])
        bridge = coordinator.next_publish(now=now)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(payload_json(bridge)["state"], "running")
        bridge_handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(bridge, now=bridge_handoff)
        now = (
            bridge_handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(bridge, now=now)

        link = coordinator.next_publish(now=now)
        self.assertEqual(link.key, "status_link")
        self.assertEqual(payload_json(link)["state"], "healthy")
        link_handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        self.assertLessEqual(
            link_handoff - link_handoffs[-1],
            RUNTIME.LINK_HEARTBEAT_SECONDS,
        )
        self.assertEqual(link_handoff - link_handoffs[-1], 8.0)

    def test_delayed_first_frame_inserts_synchronizing_cadence_barrier(self):
        coordinator = self.make()
        _, now, link_handoffs = (
            complete_sequential_startup_at_transport_bounds(coordinator)
        )
        self.assertEqual(link_handoffs, [16.5])
        frame_time = (
            link_handoffs[-1]
            + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS
            - 0.1
        )
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21),
            now=frame_time,
        )

        barrier = coordinator.next_publish(now=frame_time)
        self.assertEqual(barrier.key, "status_link")
        self.assertEqual(barrier.label, "link_synchronizing")
        self.assertEqual(payload_json(barrier)["state"], "synchronizing")
        barrier_handoff = (
            frame_time
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(barrier, now=barrier_handoff)
        link_handoffs.append(barrier_handoff)
        self.assertAlmostEqual(
            link_handoffs[-1] - link_handoffs[-2],
            8.9,
        )
        now = (
            barrier_handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(barrier, now=now)

        bridge = coordinator.next_publish(now=now)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(payload_json(bridge)["state"], "running")
        bridge_handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(bridge, now=bridge_handoff)
        now = (
            bridge_handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(bridge, now=now)

        link = coordinator.next_publish(now=now)
        self.assertEqual(link.key, "status_link")
        self.assertEqual(payload_json(link)["state"], "healthy")
        link_handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        self.assertEqual(link_handoff - link_handoffs[-1], 8.0)
        self.assertLessEqual(
            link_handoff - link_handoffs[-1],
            RUNTIME.LINK_HEARTBEAT_SECONDS,
        )

    def test_startup_cadence_barrier_brackets_direct_admission_boundary(self):
        cases = (
            (
                RUNTIME.LINK_LOWER_PRIORITY_ADMISSION_SECONDS - 0.001,
                "status_bridge",
                "running",
            ),
            (
                RUNTIME.LINK_LOWER_PRIORITY_ADMISSION_SECONDS,
                "status_bridge",
                "running",
            ),
            (
                RUNTIME.LINK_LOWER_PRIORITY_ADMISSION_SECONDS + 0.001,
                "status_link",
                "synchronizing",
            ),
        )
        for offset, expected_key, expected_state in cases:
            with self.subTest(offset=offset):
                coordinator = self.make()
                _, _, link_handoffs = (
                    complete_sequential_startup_at_transport_bounds(
                        coordinator
                    )
                )
                frame_time = link_handoffs[-1] + offset
                coordinator.feed_uart(
                    framed(b"\x53" + b"\x00" * 8)
                    + framed(b"\x54" + b"\x00" * 21),
                    now=frame_time,
                )

                selected = coordinator.next_publish(now=frame_time)
                self.assertEqual(selected.key, expected_key)
                self.assertEqual(
                    payload_json(selected)["state"],
                    expected_state,
                )

    def test_startup_first_frame_phase_sweep_preserves_link_cadence(self):
        handoff_seconds = (
            RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        puback_seconds = RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        for scheduler_delay in (
            0.0,
            RUNTIME.SCHEDULER_EXECUTION_MARGIN_SECONDS,
        ):
            for offset_tenths in range(35, 86):
                with self.subTest(
                    scheduler_delay=scheduler_delay,
                    offset_tenths=offset_tenths,
                ):
                    coordinator = self.make()
                    _, _, link_handoffs = (
                        complete_sequential_startup_at_transport_bounds(
                            coordinator
                        )
                    )
                    link_handoff = link_handoffs[-1]

                    frame_time = (
                        link_handoff + (offset_tenths / 10.0)
                    )
                    coordinator.feed_uart(
                        framed(b"\x53" + b"\x00" * 8)
                        + framed(b"\x54" + b"\x00" * 21),
                        now=frame_time,
                    )
                    now = frame_time + scheduler_delay
                    healthy_seen = False
                    for _ in range(3):
                        item = coordinator.next_publish(now=now)
                        self.assertIsNotNone(item)
                        handoff = now + handoff_seconds
                        coordinator.publish_started(item, now=handoff)
                        if item.key == "status_link":
                            self.assertLessEqual(
                                handoff - link_handoff,
                                RUNTIME.LINK_HEARTBEAT_SECONDS + 1e-9,
                            )
                            link_handoff = handoff
                            if payload_json(item)["state"] == "healthy":
                                healthy_seen = True
                        now = (
                            handoff
                            + puback_seconds
                        )
                        coordinator.publish_succeeded(item, now=now)
                        now += scheduler_delay
                        if healthy_seen:
                            break
                    self.assertTrue(healthy_seen)

    def test_startup_barrier_supersedes_pending_positive_temperature(self):
        coordinator = self.make()
        coordinator._state.temperature_policy = (
            RUNTIME.core.TemperaturePolicy(approved=True)
        )
        _, _, link_handoffs = (
            complete_sequential_startup_at_transport_bounds(coordinator)
        )
        link_handoff = link_handoffs[-1]

        frame_time = (
            link_handoff
            + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS
            - 0.1
        )
        coordinator.feed_uart(
            framed(temperature(2475, 2462, 2493))
            + framed(temperature(2475, 2462, 2493)),
            now=frame_time,
        )
        self.assertIn(
            "telemetry_temperatures",
            coordinator.snapshot()["slot_keys"],
        )

        barrier = coordinator.next_publish(now=frame_time)
        self.assertEqual(barrier.key, "status_link")
        self.assertEqual(payload_json(barrier)["state"], "synchronizing")
        self.assertNotIn(
            "telemetry_temperatures",
            coordinator.snapshot()["slot_keys"],
        )
        for key in (
            "availability_link",
            "availability_temperature",
        ):
            self.assertIsNone(coordinator._slots.get(key))

        barrier_handoff = (
            frame_time
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(barrier, now=barrier_handoff)
        now = (
            barrier_handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(barrier, now=now)
        bridge = coordinator.next_publish(now=now)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(payload_json(bridge)["state"], "running")
        bridge_handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(bridge, now=bridge_handoff)
        now = (
            bridge_handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(bridge, now=now)
        link = coordinator.next_publish(now=now)
        self.assertEqual(link.key, "status_link")
        self.assertEqual(payload_json(link)["state"], "healthy")
        link_handoff = (
            now
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        self.assertEqual(link_handoff - barrier_handoff, 8.0)

    def test_starting_and_synchronizing_heartbeats_continue_before_fresh_frame(self):
        coordinator = self.make()
        complete_startup(coordinator)
        coordinator.tick(now=110.5)
        link = coordinator.next_publish(now=110.5)
        self.assertEqual(link.key, "status_link")
        self.assertEqual(payload_json(link)["state"], "synchronizing")
        coordinator.publish_succeeded(link, now=110.6)

        coordinator.tick(now=130.5)
        reserved_link = coordinator.next_publish(now=130.5)
        self.assertEqual(reserved_link.key, "status_link")
        coordinator.publish_succeeded(reserved_link, now=130.6)
        bridge = coordinator.next_publish(now=130.6)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(payload_json(bridge)["state"], "starting")

    def test_fresh_frame_requires_bridge_running_before_dependents(self):
        coordinator = self.make()
        preamble = complete_startup(coordinator)
        coordinator.feed_uart(
            framed(diagnostic("FW: Firmware initialized v1.4.122"))
            + framed(diagnostic("FW: d5b41de*")),
            now=101.0,
        )

        bridge = coordinator.next_publish(now=101.0)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(payload_json(bridge)["state"], "running")

        before_ack = coordinator.next_publish(now=101.1)
        self.assertIsNone(before_ack)
        coordinator.publish_succeeded(bridge, now=101.2)

        link = coordinator.next_publish(now=101.3)
        self.assertEqual(link.key, "status_link")
        self.assertEqual(payload_json(link)["state"], "healthy")
        coordinator.publish_succeeded(link, now=101.4)

        link_online = coordinator.next_publish(now=101.5)
        self.assertEqual(link_online.key, "availability_link")
        self.assertEqual(link_online.payload, b"online")
        coordinator.publish_succeeded(link_online, now=101.6)

        application = coordinator.next_publish(now=101.7)
        self.assertEqual(application.key, "status_application")
        self.assertEqual(payload_json(application)["build"], "d5b41de*")
        self.assertTrue(all(item.generation == 1 for item in preamble))

    def test_nonvalid_temperature_supersedes_pending_valid_slot(self):
        coordinator = self.make()
        coordinator._state.temperature_policy = (
            RUNTIME.core.TemperaturePolicy(approved=True)
        )
        complete_startup(coordinator)
        coordinator.feed_uart(
            framed(temperature(2475, 2462, 2493))
            + framed(temperature(2475, 2462, 2493)),
            now=101.0,
        )
        self.assertIn(
            "telemetry_temperatures",
            coordinator.snapshot()["slot_keys"],
        )

        coordinator.feed_uart(
            framed(temperature(0, 0, 0)),
            now=102.0,
        )
        snapshot = coordinator.snapshot()
        self.assertNotIn("telemetry_temperatures", snapshot["slot_keys"])
        item = coordinator.next_publish(now=102.0)
        self.assertEqual(item.key, "availability_temperature")
        self.assertEqual(item.payload, b"offline")
        self.assertTrue(item.negative)

    def test_event_slot_occupancy_and_expiry_increment_visible_counter(self):
        coordinator = self.make()
        complete_startup(coordinator)
        coordinator.feed_uart(
            framed(diagnostic("FW: [capwater] sensor unavailable"))
            + framed(diagnostic("FW: [flowrate] sensor unavailable")),
            now=101.0,
        )
        self.assertEqual(
            coordinator.snapshot()["diagnostic_event_drop_total"],
            1,
        )
        coordinator.next_publish(now=103.0)
        self.assertEqual(
            coordinator.snapshot()["diagnostic_event_drop_total"],
            2,
        )

    def test_pending_link_online_tracks_overwritten_status_dependency(self):
        coordinator = self.make()
        complete_startup(coordinator)
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21),
            now=101.0,
        )
        bridge = coordinator.next_publish(now=101.0)
        coordinator.publish_succeeded(bridge, now=101.1)
        first_link = coordinator.next_publish(now=101.2)
        self.assertEqual(first_link.key, "status_link")

        coordinator.feed_uart(
            framed(temperature(0, 0, 0)),
            now=101.3,
        )
        coordinator.publish_succeeded(first_link, now=101.4)
        replacement = coordinator.next_publish(now=101.5)
        self.assertEqual(replacement.key, "status_link")
        self.assertNotEqual(first_link.token, replacement.token)
        coordinator.publish_succeeded(replacement, now=101.6)
        online = coordinator.next_publish(now=101.7)
        self.assertEqual(online.key, "availability_link")
        self.assertEqual(
            online.dependency,
            ("status_link", replacement.token),
        )

    def test_link_stale_prioritizes_both_negative_gates_and_clears_temperature(self):
        coordinator = self.make()
        coordinator._state.temperature_policy = (
            RUNTIME.core.TemperaturePolicy(approved=True)
        )
        complete_startup(coordinator)
        coordinator.feed_uart(
            framed(temperature(2475, 2462, 2493))
            + framed(temperature(2475, 2462, 2493)),
            now=101.0,
        )
        coordinator.tick(now=131.0)
        snapshot = coordinator.snapshot()
        self.assertNotIn("telemetry_temperatures", snapshot["slot_keys"])

        first = coordinator.next_publish(now=131.0)
        coordinator.publish_succeeded(first, now=131.0)
        second = coordinator.next_publish(now=131.0)
        self.assertEqual(
            {first.key, second.key},
            {
                "availability_link",
                "availability_temperature",
            },
        )
        self.assertEqual(first.payload, b"offline")
        self.assertEqual(second.payload, b"offline")

    def test_temperature_expires_while_fresh_non_temperature_frames_keep_link_healthy(self):
        coordinator = self.make()
        coordinator._state.temperature_policy = (
            RUNTIME.core.TemperaturePolicy(approved=True)
        )
        complete_startup(coordinator)
        coordinator.feed_uart(
            framed(temperature(2475, 2462, 2493))
            + framed(temperature(2475, 2462, 2493)),
            now=101.0,
        )
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8),
            now=130.0,
        )
        coordinator.tick(now=136.0)
        temperature_offline = coordinator.next_publish(now=136.0)
        self.assertEqual(
            temperature_offline.key,
            "availability_temperature",
        )
        self.assertEqual(temperature_offline.payload, b"offline")
        link_availability = coordinator._slots.get("availability_link")
        self.assertIsNotNone(link_availability)
        self.assertEqual(link_availability.payload, b"online")
        self.assertFalse(link_availability.negative)

    def test_network_fault_discards_slots_and_reconnect_uses_new_cutoff(self):
        coordinator = self.make()
        complete_startup(coordinator)
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21),
            now=101.0,
        )
        self.assertTrue(coordinator.snapshot()["slot_keys"])
        coordinator.record_network_fault("puback_timeout")
        failed = coordinator.snapshot()
        self.assertEqual(failed["slot_keys"], ())
        self.assertEqual(failed["broker_fault_total"], 1)
        self.assertEqual(failed["last_broker_fault"], "puback_timeout")

        preamble = coordinator.begin_connection(now=102.0)
        self.assertEqual(
            payload_json(preamble[2])["broker_fault_total"],
            1,
        )
        for item in preamble:
            coordinator.publish_succeeded(item, now=102.1)
        coordinator.finish_connection_startup(now=102.2)
        reconnected = coordinator.snapshot()
        self.assertEqual(reconnected["connection_seq"], 2)
        self.assertEqual(
            reconnected["cutoff_frame_seq"],
            reconnected["frame_seq"],
        )
        self.assertNotIn("status_bridge", reconnected["slot_keys"])

        coordinator.feed_uart(
            framed(b"\x55" + b"\x00" * 45),
            now=103.0,
        )
        self.assertEqual(
            coordinator.next_publish(now=103.0).key,
            "status_bridge",
        )

    def test_uart_crc_failure_is_terminal_without_resynchronization(self):
        coordinator = self.make()
        complete_startup(coordinator)
        good = framed(b"\x53" + b"\x00" * 8)
        second = framed(b"\x54" + b"\x00" * 21)
        coordinator.feed_uart(good + second, now=101.0)
        corrupt = bytearray(framed(b"\x55" + b"\x00" * 45))
        corrupt[-1] ^= 1
        with self.assertRaises(RUNTIME.core.FrameCrcError):
            coordinator.feed_uart(bytes(corrupt), now=102.0)
        self.assertEqual(coordinator.fatal_reason, "uart_crc")
        with self.assertRaises(RUNTIME.TelemetryRuntimeError):
            coordinator.feed_uart(good, now=103.0)

    def test_cutoff_waits_for_atomic_parser_and_state_commit(self):
        coordinator = self.make()
        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21),
            now=99.0,
        )
        parsed = threading.Event()
        release = threading.Event()
        inner = coordinator._parser

        class BlockingParser:
            def feed(self, chunk):
                frames = inner.feed(chunk)
                parsed.set()
                if not release.wait(2.0):
                    raise AssertionError("parser release was not supplied")
                return frames

        coordinator._parser = BlockingParser()
        reader_errors = []

        def feed_third():
            try:
                coordinator.feed_uart(
                    framed(b"\x55" + b"\x00" * 45),
                    now=100.0,
                )
            except BaseException as exc:
                reader_errors.append(exc)

        preamble = []

        def begin():
            preamble.extend(coordinator.begin_connection(now=100.1))

        reader = threading.Thread(target=feed_third)
        reader.start()
        self.assertTrue(parsed.wait(1.0))
        publisher = threading.Thread(target=begin)
        publisher.start()
        time.sleep(0.05)
        self.assertTrue(publisher.is_alive())

        release.set()
        reader.join(2.0)
        publisher.join(2.0)
        self.assertFalse(reader.is_alive())
        self.assertFalse(publisher.is_alive())
        self.assertEqual(reader_errors, [])
        self.assertEqual(coordinator.snapshot()["cutoff_frame_seq"], 3)

        for item in preamble:
            coordinator.publish_succeeded(item, now=100.2)
        coordinator.finish_connection_startup(now=100.3)
        self.assertIsNone(coordinator.next_publish(now=100.4))

        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8),
            now=101.0,
        )
        bridge = coordinator.next_publish(now=101.0)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(payload_json(bridge)["mqtt_cutoff_frame_seq"], 3)
        self.assertEqual(payload_json(bridge)["state"], "running")

    def test_link_admission_prevents_lower_priority_starvation(self):
        coordinator, prior_link_start = self.prepare_current_link()
        coordinator.feed_uart(
            framed(diagnostic("FW: [capwater] sensor unavailable")),
            now=6.1,
        )
        selected = coordinator.next_publish(now=6.1)
        self.assertEqual(selected.key, "status_link")
        self.assertEqual(
            coordinator._last_publish_started["status_link"],
            prior_link_start,
        )
        coordinator.tick(now=6.4)
        self.assertIsNone(coordinator.next_publish(now=6.4))
        self.assertNotIn(
            "status_link",
            coordinator.snapshot()["slot_keys"],
        )
        link_start = 6.5
        coordinator.publish_started(selected, now=link_start)
        self.assertEqual(
            coordinator._last_publish_started["status_link"],
            link_start,
        )
        self.assertLessEqual(link_start - prior_link_start, 10.0)

        coordinator.feed_uart(
            framed(b"\x53" + b"\x00" * 8),
            now=link_start + 4.8,
        )
        self.assertIsNone(
            coordinator.next_publish(now=link_start + 4.8)
        )
        coordinator.publish_succeeded(
            selected,
            now=link_start + 4.9,
        )
        self.assertEqual(
            coordinator._last_publish_started["status_link"],
            link_start,
        )

    def test_link_admission_blocks_review_counterexample(self):
        coordinator, prior_link_start = self.prepare_current_link()
        event_time = prior_link_start + 4.8
        coordinator.feed_uart(
            framed(diagnostic("FW: [capwater] sensor unavailable")),
            now=event_time,
        )

        link = coordinator.next_publish(now=event_time)
        self.assertEqual(link.key, "status_link")
        self.assertIn(
            "event_diagnostic",
            coordinator.snapshot()["slot_keys"],
        )

        link_start = event_time + 0.4
        coordinator.publish_started(link, now=link_start)
        self.assertLessEqual(link_start - prior_link_start, 10.0)
        link_ack = (
            link_start + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(link, now=link_ack)

        bridge = coordinator.next_publish(now=link_ack)
        self.assertEqual(bridge.key, "status_bridge")
        self.assertEqual(
            coordinator.snapshot()["diagnostic_event_drop_total"],
            1,
        )
        bridge_start = (
            link_ack
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
        )
        coordinator.publish_started(bridge, now=bridge_start)
        bridge_ack = (
            bridge_start + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
        )
        coordinator.publish_succeeded(bridge, now=bridge_ack)
        next_link = coordinator.next_publish(
            now=max(
                bridge_ack,
                link_start + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS,
            )
        )
        self.assertEqual(next_link.key, "status_link")

    def test_link_admission_allows_safe_threshold_minus_epsilon(self):
        coordinator, prior_link_start = self.prepare_current_link()
        event_selected = (
            prior_link_start
            + RUNTIME.LINK_LOWER_PRIORITY_ADMISSION_SECONDS
            - 0.1
        )
        coordinator.feed_uart(
            framed(diagnostic("FW: [capwater] sensor unavailable")),
            now=event_selected,
        )
        event = coordinator.next_publish(now=event_selected)
        self.assertEqual(event.key, "event_diagnostic")

        event_handoff = (
            event_selected
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
            - 0.1
        )
        coordinator.publish_started(event, now=event_handoff)
        event_ack = (
            event_handoff
            + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
            - 0.1
        )
        coordinator.publish_succeeded(event, now=event_ack)
        self.assertIsNone(coordinator.next_publish(now=event_ack))

        release = (
            prior_link_start
            + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS
            + 0.01
        )
        link = coordinator.next_publish(now=release)
        self.assertEqual(link.key, "status_link")
        link_start = (
            release
            + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
            - 0.1
        )
        coordinator.publish_started(link, now=link_start)
        self.assertLessEqual(link_start - prior_link_start, 10.0)

    def test_link_admission_boundary_grid_preserves_handoff_cadence(self):
        cutoff = RUNTIME.LINK_LOWER_PRIORITY_ADMISSION_SECONDS
        self.assertAlmostEqual(cutoff, 4.5)
        self.assertAlmostEqual(
            RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS,
            8.5,
        )
        offsets = (
            cutoff - 0.1,
            cutoff - 0.001,
            cutoff,
            cutoff + 0.001,
            4.8,
            8.4,
        )
        durations = (0.0, 0.25, 0.5)
        for offset in offsets:
            for lower_handoff in durations:
                for lower_ack in (
                    0.0,
                    RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS / 2.0,
                    RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS,
                ):
                    for link_handoff in durations:
                        with self.subTest(
                            offset=offset,
                            lower_handoff=lower_handoff,
                            lower_ack=lower_ack,
                            link_handoff=link_handoff,
                        ):
                            coordinator, prior = (
                                self.prepare_current_link()
                            )
                            selected_at = prior + offset
                            coordinator.feed_uart(
                                framed(
                                    diagnostic(
                                        "FW: [capwater] "
                                        "sensor unavailable"
                                    )
                                ),
                                now=selected_at,
                            )
                            item = coordinator.next_publish(
                                now=selected_at
                            )
                            if item.key == "event_diagnostic":
                                handoff = selected_at + lower_handoff
                                coordinator.publish_started(
                                    item,
                                    now=handoff,
                                )
                                ack = handoff + lower_ack
                                coordinator.publish_succeeded(
                                    item,
                                    now=ack,
                                )
                                link_selected = max(
                                    ack,
                                    prior
                                    + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS
                                    + 0.000001,
                                )
                                item = coordinator.next_publish(
                                    now=link_selected
                                )
                            else:
                                link_selected = selected_at
                            self.assertEqual(item.key, "status_link")
                            link_started = (
                                link_selected + link_handoff
                            )
                            coordinator.publish_started(
                                item,
                                now=link_started,
                            )
                            self.assertLessEqual(
                                link_started - prior,
                                RUNTIME.LINK_HEARTBEAT_SECONDS,
                            )

    def test_repeated_maximum_pubacks_serve_every_status_deadline(self):
        coordinator = self.make()
        complete_startup(coordinator, now=0.0)
        now = 1.0
        coordinator.feed_uart(
            framed(diagnostic("FW: Firmware initialized v1.4.122"))
            + framed(diagnostic("FW: d5b41de*"))
            + framed(b"\x53" + b"\x00" * 8),
            now=now,
        )
        handoffs = {
            key: []
            for key in (
                "status_bridge",
                "status_link",
                "status_application",
            )
        }

        for _ in range(160):
            coordinator.feed_uart(
                framed(b"\x53" + b"\x00" * 8)
                + framed(
                    diagnostic("FW: [capwater] sensor unavailable")
                ),
                now=now,
            )
            item = coordinator.next_publish(now=now)
            if item is None:
                delay = coordinator.publisher_wait_timeout(
                    0.05,
                    now=now,
                )
                now += delay if delay else 0.000001
                continue
            handoff = (
                now
                + RUNTIME.mqtt_transport.PUBLISH_HANDOFF_DEADLINE_SECONDS
            )
            coordinator.publish_started(item, now=handoff)
            if item.key in handoffs:
                handoffs[item.key].append(handoff)
            now = (
                handoff
                + RUNTIME.mqtt_transport.PUBACK_DEADLINE_SECONDS
            )
            coordinator.publish_succeeded(item, now=now)

        for key, maximum in RUNTIME.STATUS_HEARTBEAT_SECONDS.items():
            with self.subTest(key=key):
                observed = handoffs[key]
                self.assertGreaterEqual(len(observed), 3)
                self.assertLessEqual(
                    max(
                        later - earlier
                        for earlier, later in zip(
                            observed,
                            observed[1:],
                        )
                    ),
                    maximum,
                )

    def test_idle_wait_targets_status_release_deadline(self):
        coordinator, prior_link_start = self.prepare_current_link()
        self.assertAlmostEqual(
            coordinator.publisher_wait_timeout(
                100.0,
                now=prior_link_start,
            ),
            RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS,
        )
        just_before = (
            prior_link_start
            + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS
            - 0.001
        )
        self.assertAlmostEqual(
            coordinator.publisher_wait_timeout(
                100.0,
                now=just_before,
            ),
            0.001,
        )
        self.assertEqual(
            coordinator.publisher_wait_timeout(
                100.0,
                now=(
                    prior_link_start
                    + RUNTIME.LINK_HEARTBEAT_RELEASE_SECONDS
                ),
            ),
            0.0,
        )

    def test_fatal_shutdown_orders_negative_gates_and_fault_statuses(self):
        coordinator = self.make()
        complete_startup(coordinator)
        coordinator.mark_internal_fatal("test_terminal_fault")
        sequence = coordinator.build_shutdown_sequence(
            fatal=True,
            now=101.0,
        )
        self.assertEqual(
            [item.key for item in sequence],
            [
                "availability_temperature",
                "availability_link",
                "status_bridge",
                "status_link",
                "availability_bridge",
            ],
        )
        self.assertEqual(sequence[0].payload, b"offline")
        self.assertEqual(sequence[1].payload, b"offline")
        self.assertEqual(payload_json(sequence[2])["state"], "fault")
        self.assertEqual(payload_json(sequence[3])["state"], "fault")
        self.assertEqual(sequence[4].payload, b"offline")


class RuntimeServiceTests(unittest.TestCase):
    def run_service_in_thread(self, service, result):
        def run():
            with mock.patch.object(
                RUNTIME,
                "require_runtime_execution_identity",
                return_value=(1234, 1235),
            ):
                result.append(service.run())

        runner = threading.Thread(target=run)
        runner.start()
        return runner

    def test_source_gate_stops_before_files_uart_or_network(self):
        with (
            mock.patch.object(
                RUNTIME.platform,
                "require_service_identity_selected",
            ) as identity,
            mock.patch.object(
                RUNTIME.platform,
                "load_fixed_deployment_config",
            ) as config,
            mock.patch.object(
                RUNTIME.platform,
                "open_fixed_read_only_uart",
            ) as uart,
        ):
            with self.assertRaisesRegex(
                RUNTIME.TelemetryRuntimeError,
                "not source-approved",
            ):
                RUNTIME.initialize_fixed_service()
        identity.assert_not_called()
        config.assert_not_called()
        uart.assert_not_called()

    def test_approved_initialization_orders_identity_config_uart_drop(self):
        calls = []
        uart = FakeUart()
        config = deployment_config()

        def identity():
            calls.append("identity")
            return 1234, 1235

        def load():
            calls.append("config")
            return config

        def open_uart():
            calls.append("uart")
            return uart

        def drop(uid, gid):
            calls.append(("drop", uid, gid))

        with (
            mock.patch.object(
                RUNTIME,
                "RUNTIME_DEPLOYMENT_APPROVED",
                True,
            ),
            mock.patch.object(
                RUNTIME.core,
                "TEMPERATURE_ENVELOPE_APPROVED",
                True,
            ),
            mock.patch.object(
                RUNTIME.platform,
                "require_service_identity_selected",
                side_effect=identity,
            ),
            mock.patch.object(
                RUNTIME.platform,
                "load_fixed_deployment_config",
                side_effect=load,
            ),
            mock.patch.object(
                RUNTIME.platform,
                "open_fixed_read_only_uart",
                side_effect=open_uart,
            ),
            mock.patch.object(
                RUNTIME.platform,
                "drop_privileges_permanently",
                side_effect=drop,
            ),
        ):
            service = RUNTIME.initialize_fixed_service()
        self.assertIsInstance(service, RUNTIME.TelemetryRuntimeService)
        self.assertEqual(
            calls,
            ["identity", "config", "uart", ("drop", 1234, 1235)],
        )

    def test_uart_reader_advances_while_first_puback_is_blocked(self):
        uart = FakeUart(
            (
                framed(b"\x53" + b"\x00" * 8)
                + framed(b"\x54" + b"\x00" * 21),
            )
        )
        client = FakeClient(block_first_publish=True)
        coordinator = RUNTIME.RuntimeCoordinator("pod_test")
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=ClientFactory((client,)),
        )
        result = []
        runner = self.run_service_in_thread(service, result)
        self.assertTrue(client.block_entered.wait(2.0))
        before = coordinator.snapshot()["frame_seq"]
        uart.append(framed(b"\x55" + b"\x00" * 45))
        wait_until(lambda: coordinator.snapshot()["frame_seq"] > before)
        self.assertEqual(client.publications, [])

        service.request_stop()
        client.block_release.set()
        runner.join(5.0)
        self.assertFalse(runner.is_alive())
        self.assertEqual(result, [0])
        self.assertTrue(uart.restored)

    def test_failed_connect_recreates_client_and_reports_fault(self):
        first = FakeClient(
            connect_error=RUNTIME.mqtt_transport.MqttConnectionLost(
                "test transport loss"
            )
        )
        second = FakeClient()
        factory = ClientFactory((first, second))
        waits = []
        uart = FakeUart()
        coordinator = RUNTIME.RuntimeCoordinator("pod_test")
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=factory,
            jitter_word=lambda: 32768,
            backoff_waiter=lambda delay: waits.append(delay) or False,
        )
        result = []
        runner = self.run_service_in_thread(service, result)
        wait_until(lambda: len(second.publications) >= 5)
        service.request_stop()
        runner.join(5.0)
        self.assertFalse(runner.is_alive())
        self.assertEqual(factory.calls, 2)
        self.assertEqual(len(waits), 1)
        bridge_starting = json.loads(
            second.publications[2][1].decode("ascii")
        )
        self.assertEqual(bridge_starting["broker_fault_total"], 1)
        self.assertEqual(
            bridge_starting["last_broker_fault"],
            "transport_lost",
        )
        self.assertEqual(result, [0])

    def test_short_negotiated_keepalive_is_serviced_in_publisher_thread(self):
        clock = ControlledClock()
        uart = FakeUart()
        client = FakeClient(monotonic=clock)
        client.server_keep_alive_seconds = 2
        coordinator = RUNTIME.RuntimeCoordinator(
            "pod_test",
            monotonic=clock,
        )
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=ClientFactory((client,)),
            monotonic=clock,
        )
        result = []
        runner = self.run_service_in_thread(service, result)
        wait_until(lambda: len(client.publications) >= 5)
        clock.advance(1.1)
        wait_until(lambda: client.ping_count >= 1)
        service.request_stop()
        runner.join(5.0)
        self.assertFalse(runner.is_alive())
        self.assertEqual(result, [0])

    def test_keepalive_is_withheld_inside_link_admission_guard(self):
        clock = ControlledClock()
        uart = FakeUart()
        client = FakeClient(monotonic=clock)
        client.server_keep_alive_seconds = 2
        coordinator = RUNTIME.RuntimeCoordinator(
            "pod_test",
            monotonic=clock,
        )
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=ClientFactory((client,)),
            monotonic=clock,
        )
        result = []
        runner = self.run_service_in_thread(service, result)
        wait_until(lambda: len(client.publications) >= 5)

        clock.advance(
            RUNTIME.LINK_LOWER_PRIORITY_ADMISSION_SECONDS + 0.1
        )
        time.sleep(0.3)
        self.assertEqual(client.ping_count, 0)
        self.assertFalse(
            coordinator.auxiliary_network_allowed(now=clock())
        )

        service.request_stop()
        runner.join(5.0)
        self.assertFalse(runner.is_alive())
        self.assertEqual(result, [0])

    def test_clean_shutdown_publishes_negative_then_closes_uart_before_disconnect(self):
        trace = []
        uart = FakeUart(trace=trace)
        client = FakeClient(trace=trace)
        coordinator = RUNTIME.RuntimeCoordinator("pod_test")
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=ClientFactory((client,)),
        )
        result = []
        runner = self.run_service_in_thread(service, result)
        wait_until(lambda: len(client.publications) >= 5)
        service.request_stop()
        runner.join(5.0)
        self.assertFalse(runner.is_alive())
        final = client.publications[-4:]
        self.assertEqual(
            [entry[0] for entry in final],
            [
                coordinator.topics["availability_temperature"],
                coordinator.topics["availability_link"],
                coordinator.topics["status_bridge"],
                coordinator.topics["availability_bridge"],
            ],
        )
        self.assertEqual(final[0][1], b"offline")
        self.assertEqual(final[1][1], b"offline")
        self.assertEqual(
            json.loads(final[2][1].decode("ascii"))["state"],
            "stopping",
        )
        self.assertEqual(final[3][1], b"offline")
        self.assertLess(trace.index("uart_restore"), trace.index("disconnect"))
        self.assertEqual(result, [0])

    def test_stop_after_connack_still_clears_all_retained_gates(self):
        uart = FakeUart()
        client = FakeClient(block_connect=True)
        coordinator = RUNTIME.RuntimeCoordinator("pod_test")
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=ClientFactory((client,)),
        )
        result = []
        runner = self.run_service_in_thread(service, result)
        self.assertTrue(client.connect_entered.wait(2.0))
        service.request_stop()
        client.connect_release.set()
        runner.join(5.0)
        self.assertFalse(runner.is_alive())
        self.assertEqual(
            [entry[0] for entry in client.publications],
            [
                coordinator.topics["availability_temperature"],
                coordinator.topics["availability_link"],
                coordinator.topics["status_bridge"],
                coordinator.topics["availability_bridge"],
            ],
        )
        self.assertEqual(client.publications[0][1], b"offline")
        self.assertEqual(client.publications[1][1], b"offline")
        self.assertEqual(client.publications[3][1], b"offline")
        self.assertEqual(result, [0])

    def test_shutdown_construction_failure_aborts_without_disconnect(self):
        uart = FakeUart()
        client = FakeClient()
        client.connected = True
        coordinator = RUNTIME.RuntimeCoordinator("pod_test")
        complete_startup(coordinator)
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            coordinator,
            client_factory=ClientFactory(()),
        )
        coordinator._token = RUNTIME.core.UINT64_MAX

        service._shutdown_connected(client)

        self.assertTrue(client.aborted)
        self.assertFalse(client.disconnected)
        self.assertFalse(client.connected)
        self.assertTrue(service._cleanup_failed)
        self.assertEqual(client.publications, [])

    def test_direct_runtime_call_cannot_create_network_before_identity_proof(self):
        uart = FakeUart()
        factory = mock.Mock()
        service = RUNTIME.TelemetryRuntimeService(
            deployment_config(),
            uart,
            RUNTIME.RuntimeCoordinator("pod_test"),
            client_factory=factory,
        )
        self.assertEqual(service.run(), 1)
        factory.assert_not_called()
        self.assertTrue(uart.restored)


class StaticBoundaryTests(unittest.TestCase):
    def test_runtime_has_no_uart_write_subscribe_control_or_secret_log(self):
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "os.write(",
            "os.O_RDWR",
            "os.O_WRONLY",
            "build_subscribe",
            "SUBSCRIBE",
            "subprocess",
            "os.system",
            "/dev/i2c",
            "gpiod",
            "tcsendbreak",
            "print(",
            "logging.",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_production_runtime_cannot_override_temperature_policy(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("approved=", text)
        self.assertIn("core.TelemetryState()", text)
        self.assertIn("RUNTIME_DEPLOYMENT_APPROVED = False", text)

    def test_service_unit_is_disabled_first_and_read_only_uart_bounded(self):
        text = UNIT.read_text(encoding="utf-8")
        self.assertIn(
            "ConditionPathExists=/etc/eight-local/mqtt/"
            "ENABLE_REVIEWED_TELEMETRY",
            text,
        )
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn("DeviceAllow=/dev/ttymxc2 r", text)
        self.assertNotIn("DeviceAllow=/dev/ttymxc2 rw", text)
        self.assertIn("NoNewPrivileges=yes", text)
        self.assertIn("TimeoutStopSec=35", text)
        self.assertNotIn("ExecStartPre=", text)
        self.assertNotIn("ExecStartPost=", text)

    def test_network_fault_classification_is_exact(self):
        self.assertEqual(
            RUNTIME.classify_network_fault(
                RUNTIME.mqtt_transport.MqttConnectTimeout()
            ),
            "connect_timeout",
        )
        self.assertEqual(
            RUNTIME.classify_network_fault(
                RUNTIME.mqtt_transport.MqttPubackTimeout()
            ),
            "puback_timeout",
        )
        self.assertEqual(
            RUNTIME.classify_network_fault(
                RUNTIME.mqtt_transport.MqttProtocolError()
            ),
            "protocol_error",
        )
        self.assertEqual(
            RUNTIME.classify_network_fault(
                RUNTIME.mqtt_transport.MqttConnectionLost()
            ),
            "transport_lost",
        )
        self.assertEqual(
            RUNTIME.classify_network_fault(
                RUNTIME.mqtt_transport.MqttPublishHandoffTimeout()
            ),
            "transport_lost",
        )
        self.assertEqual(
            RUNTIME.classify_network_fault(
                RUNTIME.mqtt_transport.MqttPingrespTimeout()
            ),
            "transport_lost",
        )


if __name__ == "__main__":
    unittest.main()
