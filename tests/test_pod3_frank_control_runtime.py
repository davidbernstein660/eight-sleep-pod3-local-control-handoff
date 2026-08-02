#!/usr/bin/env python3
"""Host-only tests for the privileged Frank manager and fixed stop helper."""

from __future__ import annotations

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
unix_runtime = load(
    "pod3_frank_unix_runtime",
    "pod3_frank_unix_runtime.py",
)
control_runtime = load(
    "pod3_frank_control_runtime",
    "pod3_frank_control_runtime.py",
)
ipc = load("pod3_frank_control_ipc", "pod3_frank_control_ipc.py")
state = load("pod3_frank_watchdog_state", "pod3_frank_watchdog_state.py")
stop = load(
    "stop_pod3_frank_control_once",
    "stop_pod3_frank_control_once.py",
)


STATUS_TEXT = (
    "tgHeatLevelR = 0\n"
    "tgHeatLevelL = -1\n"
    "heatTimeL = 30\n"
    "heatLevelL = -1\n"
    "heatTimeR = 0\n"
    "heatLevelR = 0\n"
    "sensorLabel = PRIVATE\n"
    "waterLevel = true\n"
    "priming = false\n"
    'settings = "00"'
).encode("ascii")


class FakeFrank:
    def __init__(self, path: pathlib.Path, expected: list[bytes]) -> None:
        self.path = path
        self.expected = expected
        self.observed = []
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.settimeout(2)
        buffer = bytearray()
        try:
            connection.connect(os.fspath(self.path))
            while len(self.observed) < len(self.expected):
                while b"\n\n" not in buffer:
                    chunk = connection.recv(1024)
                    if not chunk:
                        raise RuntimeError("control listener closed")
                    buffer.extend(chunk)
                end = buffer.index(b"\n\n") + 2
                request = bytes(buffer[:end])
                del buffer[:end]
                self.observed.append(request)
                if request == b"14\n\n":
                    connection.sendall(STATUS_TEXT + b"\n\n")
                else:
                    connection.sendall(b"ok\n\n")
        except BaseException as error:
            self.error = error
        finally:
            connection.close()

    def finish(self):
        self.thread.join(timeout=3)
        if self.thread.is_alive():
            raise AssertionError("fake Frank did not finish")
        if self.error is not None:
            raise self.error
        if self.observed != self.expected:
            raise AssertionError(
                "observed {!r}, expected {!r}".format(
                    self.observed,
                    self.expected,
                )
            )


class FrankControlRuntimeTests(unittest.TestCase):
    def test_control_socket_uses_the_dedicated_shared_runtime(self) -> None:
        self.assertEqual(
            ipc.DEFAULT_CONTROL_SOCKET_PATH,
            pathlib.Path(
                "/run/eight-local-frank-control/control.sock"
            ),
        )

    def test_manager_exposes_only_typed_finite_control(self) -> None:
        expected = [
            b"9\n0\n\n",
            b"11\n-1\n\n",
            b"9\n30\n\n",
            b"14\n\n",
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            listener = unix_runtime.FrankUnixListener(path)
            frank = FakeFrank(path, expected)
            with control_runtime.FrankControlConnectionManager(
                listener
            ) as manager:
                status = manager.set_side_level(
                    control.Side.LEFT,
                    -1,
                    30,
                )
            frank.finish()
        self.assertEqual(status.target_level_left, -1)
        self.assertEqual(status.seconds_remaining_left, 30)
        public = {
            name
            for name in vars(
                control_runtime.FrankControlConnectionManager
            )
            if not name.startswith("_")
        }
        self.assertEqual(
            public,
            {
                "begin_prime",
                "renew_side_level",
                "close",
                "set_side_level",
                "status",
                "stop_all",
                "stop_side",
            },
        )
        source = (
            SCRIPTS / "pod3_frank_control_runtime.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "run_bounded_prime",
            "prime_start_request",
            "prime_stop_request",
            "send_control",
        ):
            self.assertNotIn(forbidden, source)


class FixedStopHelperTests(unittest.TestCase):
    def _state_path(self, directory: str, name=state.IDLE):
        root = pathlib.Path(directory)
        os.chmod(root, 0o700)
        path = root / "watchdog.json"
        writer = state.WatchdogStateWriter(
            path,
            expected_uid=os.geteuid(),
            expected_gid=os.getegid(),
        )
        writer.write(
            name,
            0 if name in state.SAFE_STATES else 60000,
        )
        return path

    def test_idle_state_returns_without_socket_access(self) -> None:
        for name in (state.IDLE, state.UNARMED):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = self._state_path(directory, name)
                with mock.patch.object(
                    stop,
                    "DEFAULT_STATE_PATH",
                    path,
                ), mock.patch.object(
                    stop.socket,
                    "socket",
                    side_effect=AssertionError("socket must remain absent"),
                ):
                    stop.stop_if_needed(
                        expected_uid=os.geteuid(),
                        expected_gid=os.getegid(),
                    )

    def _serve_stop(self, path, response, observed):
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(os.fspath(path))
        server.listen(1)
        ready = threading.Event()
        done = threading.Event()
        error = []

        def run():
            ready.set()
            try:
                connection, _address = server.accept()
                with connection:
                    observed.append(connection.recv(256))
                    connection.sendall(response)
            except BaseException as exc:
                error.append(exc)
            finally:
                server.close()
                done.set()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        ready.wait(1)
        return done, error

    def test_armed_state_requires_exact_confirmed_stop(self) -> None:
        inactive = control.FrankStatus(
            target_level_left=0,
            target_level_right=0,
            seconds_remaining_left=0,
            seconds_remaining_right=0,
            current_level_left=0,
            current_level_right=0,
            water_level_ok=True,
            priming=False,
            settings_hex="00",
            sensor_label_present=False,
        )
        with tempfile.TemporaryDirectory() as directory:
            state_path = self._state_path(directory, state.ARMED)
            control_path = pathlib.Path(directory) / "control.sock"
            observed = []
            done, errors = self._serve_stop(
                control_path,
                ipc.encode_status(inactive),
                observed,
            )
            with mock.patch.object(
                stop,
                "DEFAULT_STATE_PATH",
                state_path,
            ), mock.patch.object(
                stop,
                "DEFAULT_CONTROL_SOCKET_PATH",
                control_path,
            ), mock.patch.object(
                stop.os,
                "geteuid",
                return_value=os.geteuid(),
            ), mock.patch.object(
                stop.os,
                "getegid",
                return_value=os.getegid(),
            ):
                stop.stop_if_needed(
                    expected_uid=os.geteuid(),
                    expected_gid=os.getegid(),
                )
            self.assertTrue(done.wait(2))
            self.assertEqual(errors, [])
            self.assertEqual(
                observed,
                [ipc.encode_request(ipc.ControlRequest("stop-all"))],
            )

    def test_active_or_unavailable_stop_response_fails_closed(self) -> None:
        active = control.FrankStatus(
            target_level_left=-1,
            target_level_right=0,
            seconds_remaining_left=30,
            seconds_remaining_right=0,
            current_level_left=-1,
            current_level_right=0,
            water_level_ok=True,
            priming=False,
            settings_hex="00",
            sensor_label_present=False,
        )
        with tempfile.TemporaryDirectory() as directory:
            state_path = self._state_path(directory, state.ARMED)
            control_path = pathlib.Path(directory) / "control.sock"
            done, _errors = self._serve_stop(
                control_path,
                ipc.encode_status(active),
                [],
            )
            with mock.patch.object(
                stop,
                "DEFAULT_STATE_PATH",
                state_path,
            ), mock.patch.object(
                stop,
                "DEFAULT_CONTROL_SOCKET_PATH",
                control_path,
            ), mock.patch.object(
                stop.os,
                "geteuid",
                return_value=os.geteuid(),
            ), mock.patch.object(
                stop.os,
                "getegid",
                return_value=os.getegid(),
            ):
                with self.assertRaisesRegex(
                    stop.FrankStopHelperError,
                    "not fully inactive",
                ):
                    stop.stop_if_needed(
                        expected_uid=os.geteuid(),
                        expected_gid=os.getegid(),
                    )
            self.assertTrue(done.wait(2))


if __name__ == "__main__":
    unittest.main()
