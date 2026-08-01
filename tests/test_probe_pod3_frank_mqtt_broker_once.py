#!/usr/bin/env python3
"""Tests for the non-publishing deployed-broker commissioning probe."""

from __future__ import annotations

import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import probe_pod3_frank_mqtt_broker_once as probe  # noqa: E402


class FakeClient:
    def __init__(self, response=b"\xd0\x00") -> None:
        self.response = response
        self.calls = []

    def connect(self, *arguments):
        self.calls.append(("connect", arguments))

    def send_ping(self):
        self.calls.append(("ping",))

    def receive(self, timeout):
        self.calls.append(("receive", timeout))
        return self.response

    def graceful_disconnect(self):
        self.calls.append(("disconnect",))


class MqttBrokerProbeTests(unittest.TestCase):
    def test_probe_connects_pings_and_disconnects_without_publish(self) -> None:
        client = FakeClient()
        probe._run_probe(
            client,
            broker_host="192.168.37.2",
            broker_port=1883,
            username="eight-local-pod3",
            password=b"synthetic-password",
            node_id="pod3_local",
        )
        self.assertEqual(
            [item[0] for item in client.calls],
            ["connect", "ping", "receive", "disconnect"],
        )
        self.assertNotIn(
            "publish",
            [item[0] for item in client.calls],
        )
        connect = client.calls[0][1]
        self.assertEqual(connect[1], 1883)
        self.assertEqual(
            connect[-1],
            "eight_sleep/pod3_local/v1/control/availability",
        )

    def test_missing_or_malformed_pingresp_fails(self) -> None:
        for response in (None, b"\xd0\x01\x00", b"\x20\x00"):
            with self.subTest(response=response):
                with self.assertRaises(Exception):
                    probe._run_probe(
                        FakeClient(response),
                        broker_host="192.168.37.2",
                        broker_port=1883,
                        username="eight-local-pod3",
                        password=b"synthetic-password",
                        node_id="pod3_local",
                    )

    def test_source_has_no_publish_or_hardware_service_authority(self) -> None:
        text = (
            ROOT / "scripts/probe_pod3_frank_mqtt_broker_once.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "publish_retained(",
            "publish_state(",
            "ControlRequest(",
            "systemctl",
            "/dev/i2c",
            "/dev/tty",
            "subprocess",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
