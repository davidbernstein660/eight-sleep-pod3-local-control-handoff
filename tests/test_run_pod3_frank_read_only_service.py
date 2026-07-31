#!/usr/bin/env python3
"""Host-only tests for the command-14-only Frank commissioning service."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import pathlib
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CORE_PATH = SCRIPTS / "pod3_frank_local_control.py"
LISTENER_PATH = SCRIPTS / "pod3_frank_unix_runtime.py"
MODULE_PATH = SCRIPTS / "run_pod3_frank_read_only_service.py"


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


control = _load("pod3_frank_local_control", CORE_PATH)
_load("pod3_frank_unix_runtime", LISTENER_PATH)
service = _load("run_pod3_frank_read_only_service", MODULE_PATH)


STATUS = control.FrankStatus(
    target_level_left=-20,
    target_level_right=30,
    seconds_remaining_left=0,
    seconds_remaining_right=12,
    current_level_left=-18,
    current_level_right=27,
    water_level_ok=True,
    priming=False,
    settings_hex="AABB",
    sensor_label_present=True,
)


class FakeListener:
    pass


class FakeManager:
    def __init__(self, listener, events, outcomes):
        self.listener = listener
        self.events = events
        self.outcomes = list(outcomes)

    def __enter__(self):
        self.events.append("manager-enter")
        return self

    def __exit__(self, _type, _value, _traceback):
        self.events.append("manager-exit")

    def read_status(self):
        self.events.append("read-status")
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FrankReadOnlyServiceTests(unittest.TestCase):
    def _status_path(self, base: pathlib.Path) -> pathlib.Path:
        os.chmod(base, 0o700)
        return base / "frank-status.json"

    def test_status_document_is_bounded_and_identity_filtered(self) -> None:
        document = service._status_document(STATUS)
        value = json.loads(document)
        self.assertTrue(value["available"])
        self.assertEqual(value["target_level_left"], -20)
        self.assertEqual(value["seconds_remaining_right"], 12)
        self.assertTrue(value["sensor_label_present"])
        self.assertNotIn("settings_hex", value)
        self.assertNotIn("sensorLabel", value)
        self.assertNotIn("private", document.decode("ascii"))
        self.assertLessEqual(
            len(document),
            service.MAX_STATUS_DOCUMENT_BYTES,
        )
        self.assertEqual(
            json.loads(service._status_document(None)),
            {"available": False, "schema": 1},
        )

    def test_ready_follows_unavailable_file_then_only_status_is_read(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            status_path = self._status_path(base)
            events = []
            manager = lambda listener: FakeManager(  # noqa: E731
                listener,
                events,
                [STATUS],
            )

            def notify():
                self.assertEqual(
                    json.loads(status_path.read_bytes()),
                    {"available": False, "schema": 1},
                )
                events.append("ready")

            def wait(_seconds):
                events.append("wait")
                return True

            service._run_read_only_loop(
                FakeListener(),
                status_path,
                threading.Event(),
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
                notify_ready=notify,
                manager_factory=manager,
                wait=wait,
            )
            self.assertEqual(
                events,
                [
                    "manager-enter",
                    "ready",
                    "read-status",
                    "wait",
                    "manager-exit",
                ],
            )
            value = json.loads(status_path.read_bytes())
            self.assertTrue(value["available"])
            self.assertEqual(
                stat.S_IMODE(os.lstat(status_path).st_mode),
                0o600,
            )

    def test_transport_failure_publishes_unavailable_then_retries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            status_path = self._status_path(base)
            events = []
            manager = lambda listener: FakeManager(  # noqa: E731
                listener,
                events,
                [
                    control.FrankTransportError("synthetic"),
                    STATUS,
                ],
            )
            waits = []

            def wait(seconds):
                waits.append(seconds)
                if len(waits) == 1:
                    self.assertEqual(
                        json.loads(status_path.read_bytes()),
                        {"available": False, "schema": 1},
                    )
                    return False
                return True

            service._run_read_only_loop(
                FakeListener(),
                status_path,
                threading.Event(),
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
                notify_ready=lambda: None,
                manager_factory=manager,
                wait=wait,
            )
            self.assertEqual(
                waits,
                [
                    service.POLL_INTERVAL_SECONDS,
                    service.POLL_INTERVAL_SECONDS,
                ],
            )
            self.assertTrue(json.loads(status_path.read_bytes())["available"])

    def test_status_symlink_is_refused_and_never_unlinked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            status_path = self._status_path(base)
            external = base / "external"
            external.write_bytes(b"outside")
            status_path.symlink_to(external)
            with self.assertRaises(service.FrankReadOnlyServiceError):
                service._write_status_atomic(
                    status_path,
                    service._status_document(None),
                    expected_uid=os.geteuid(),
                    expected_gid=os.getegid(),
                )
            self.assertTrue(status_path.is_symlink())
            self.assertEqual(external.read_bytes(), b"outside")

    def test_systemd_notify_payload_is_exact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "notify.sock"
            receiver = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            try:
                receiver.bind(os.fspath(path))
                receiver.settimeout(1)
                service._notify_ready({"NOTIFY_SOCKET": os.fspath(path)})
                self.assertEqual(
                    receiver.recv(256),
                    (
                        b"READY=1\n"
                        b"STATUS=Waiting for local Frank command-14 status"
                    ),
                )
            finally:
                receiver.close()

    def test_production_cli_rejects_arguments_before_socket_access(self) -> None:
        result = subprocess.run(
            [sys.executable, os.fspath(MODULE_PATH), "--not-allowed"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(result.returncode, 64)
        self.assertEqual(result.stdout, "")
        self.assertIn("accepts no arguments", result.stderr)

    def test_main_preserves_the_exact_fail_closed_reason(self) -> None:
        output = io.StringIO()
        failure = service.FrankReadOnlyServiceError(
            "status directory metadata is not exact"
        )
        with mock.patch.object(
            service.sys,
            "argv",
            ["run_pod3_frank_read_only_service.py"],
        ), mock.patch.object(
            service.os,
            "geteuid",
            return_value=0,
        ), mock.patch.object(
            service.os,
            "getegid",
            return_value=0,
        ), mock.patch.object(
            service,
            "FrankUnixListener",
            side_effect=failure,
        ), contextlib.redirect_stderr(output):
            self.assertEqual(service.main(), 1)
        self.assertEqual(
            output.getvalue(),
            (
                "FRANK_READ_ONLY_ERROR=FrankReadOnlyServiceError: "
                "status directory metadata is not exact\n"
            ),
        )

    def test_source_has_no_control_mqtt_uart_or_i2c_operation(self) -> None:
        text = MODULE_PATH.read_text(encoding="utf-8")
        for forbidden in (
            "send_control",
            "FrankController",
            "prime_start_request",
            "prime_stop_request",
            "level_request",
            "duration_request",
            "paho",
            "/dev/ttymxc",
            "/dev/i2c",
            "fcntl.ioctl",
        ):
            self.assertNotIn(forbidden, text)
        self.assertIn("manager.read_status()", text)


if __name__ == "__main__":
    unittest.main()
