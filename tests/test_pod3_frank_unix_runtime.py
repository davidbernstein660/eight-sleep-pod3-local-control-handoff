#!/usr/bin/env python3
"""Host-only tests for the Frank AF_UNIX listener and read-only status path."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import socket
import stat
import sys
import tempfile
import threading
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SOURCE = SCRIPTS / "pod3_frank_unix_runtime.py"
sys.path.insert(0, str(SCRIPTS))

SPEC = importlib.util.spec_from_file_location("pod3_frank_unix_runtime", SOURCE)
assert SPEC is not None and SPEC.loader is not None
runtime = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runtime
SPEC.loader.exec_module(runtime)


STATUS_TEXT = (
    "tgHeatLevelR = 20\n"
    "tgHeatLevelL = -40\n"
    "heatTimeL = 1200\n"
    "heatLevelL = -38\n"
    "heatTimeR = 0\n"
    "heatLevelR = 17\n"
    "sensorLabel = PRIVATE-SENSOR-LABEL\n"
    "waterLevel = true\n"
    "priming = false\n"
    'settings = "BF61760162676C190190626772190190626C6200FF"'
).encode("ascii")


class FakeFrankClient:
    def __init__(self, path: pathlib.Path, response: bytes = STATUS_TEXT) -> None:
        self.path = path
        self.response = response
        self.request: bytes | None = None
        self.error: BaseException | None = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(2)
        try:
            client.connect(os.fspath(self.path))
            buffer = bytearray()
            while b"\n\n" not in buffer:
                chunk = client.recv(1024)
                if not chunk:
                    raise RuntimeError("listener closed before command")
                buffer.extend(chunk)
            end = buffer.index(b"\n\n") + 2
            self.request = bytes(buffer[:end])
            client.sendall(self.response + b"\n\n")
        except BaseException as error:
            self.error = error
        finally:
            client.close()

    def finish(self) -> None:
        self.thread.join(timeout=3)
        if self.thread.is_alive():
            raise AssertionError("fake Frank client did not finish")
        if self.error is not None:
            raise self.error


class FrankUnixRuntimeTests(unittest.TestCase):
    def test_listener_binds_exact_socket_mode_and_cleans_up(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            listener = runtime.FrankUnixListener(path)
            observed = os.lstat(path)
            self.assertTrue(stat.S_ISSOCK(observed.st_mode))
            self.assertEqual(stat.S_IMODE(observed.st_mode), 0o600)
            self.assertFalse(listener.closed)
            listener.close()
            self.assertTrue(listener.closed)
            self.assertFalse(path.exists())
            listener.close()

    def test_verified_stale_socket_is_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            stale.bind(os.fspath(path))
            stale.close()
            self.assertTrue(stat.S_ISSOCK(os.lstat(path).st_mode))

            with runtime.FrankUnixListener(path) as listener:
                self.assertEqual(listener.socket_path, path)
                self.assertTrue(stat.S_ISSOCK(os.lstat(path).st_mode))
            self.assertFalse(path.exists())

    def test_active_listener_is_refused_without_probe_connection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            active = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            active.bind(os.fspath(path))
            active.listen(1)
            active.settimeout(0.05)
            try:
                with self.assertRaisesRegex(
                    runtime.FrankListenerError,
                    "another listener is active",
                ):
                    runtime.FrankUnixListener(path)
                with self.assertRaises(socket.timeout):
                    active.accept()
            finally:
                active.close()
                path.unlink(missing_ok=True)

    def test_non_socket_and_symlink_paths_are_never_removed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            regular = root / "regular"
            regular.write_text("keep", encoding="ascii")
            with self.assertRaisesRegex(
                runtime.FrankListenerError,
                "not a socket",
            ):
                runtime.FrankUnixListener(regular)
            self.assertEqual(regular.read_text(encoding="ascii"), "keep")

            target = root / "target"
            target.write_text("keep", encoding="ascii")
            link = root / "dac.sock"
            link.symlink_to(target)
            with self.assertRaisesRegex(
                runtime.FrankListenerError,
                "not a socket",
            ):
                runtime.FrankUnixListener(link)
            self.assertTrue(link.is_symlink())
            self.assertEqual(target.read_text(encoding="ascii"), "keep")

    def test_close_does_not_unlink_a_replacement_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            listener = runtime.FrankUnixListener(path)
            path.unlink()
            path.write_text("replacement", encoding="ascii")
            listener.close()
            self.assertEqual(path.read_text(encoding="ascii"), "replacement")

    def test_read_status_sends_only_command_14_and_filters_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            listener = runtime.FrankUnixListener(path)
            client = FakeFrankClient(path)
            with runtime.FrankConnectionManager(listener) as manager:
                status = manager.read_status()
            client.finish()

            self.assertEqual(client.request, b"14\n\n")
            self.assertEqual(status.current_level_left, -38)
            self.assertEqual(status.current_level_right, 17)
            self.assertEqual(status.seconds_remaining_left, 1200)
            self.assertTrue(status.water_level_ok)
            self.assertFalse(status.priming)
            self.assertTrue(status.sensor_label_present)
            self.assertNotIn("PRIVATE-SENSOR-LABEL", repr(status))
            self.assertFalse(path.exists())

    def test_lost_session_fails_once_then_accepts_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            listener = runtime.FrankUnixListener(path)
            manager = runtime.FrankConnectionManager(listener)
            first = FakeFrankClient(path)
            first_status = manager.read_status()
            first.finish()
            self.assertFalse(first_status.priming)

            second = FakeFrankClient(path)
            with self.assertRaises(runtime.FrankTransportError):
                manager.read_status()
            second_status = manager.read_status()
            second.finish()
            manager.close()

            self.assertEqual(first.request, b"14\n\n")
            self.assertEqual(second.request, b"14\n\n")
            self.assertTrue(second_status.water_level_ok)

    def test_accept_timeout_fails_without_fabricating_a_session(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            with runtime.FrankUnixListener(
                path,
                accept_timeout_seconds=0.01,
            ) as listener:
                manager = runtime.FrankConnectionManager(listener)
                with self.assertRaisesRegex(
                    runtime.FrankTransportError,
                    "timed out waiting for Frank",
                ):
                    manager.read_status()
                manager.close()

    def test_public_adapter_has_no_control_method(self) -> None:
        public_listener_methods = {
            name
            for name in vars(runtime.FrankUnixListener)
            if not name.startswith("_")
        }
        self.assertEqual(
            public_listener_methods,
            {"socket_path", "closed", "close"},
        )
        public_manager_methods = {
            name
            for name in vars(runtime.FrankConnectionManager)
            if not name.startswith("_")
        }
        self.assertEqual(
            public_manager_methods,
            {"read_status", "close"},
        )
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "FrankController",
            "send_control",
            "prime_start_request",
            "prime_stop_request",
            "duration_request",
            "level_request",
        ):
            self.assertNotIn(forbidden, text)

    def test_invalid_paths_and_timeouts_fail_before_socket_creation(self) -> None:
        with self.assertRaisesRegex(ValueError, "absolute"):
            runtime.FrankUnixListener("relative.sock")
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "dac.sock"
            for value in (True, 0, -1, 301):
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        runtime.FrankUnixListener(
                            path,
                            accept_timeout_seconds=value,
                        )
            real_parent = pathlib.Path(directory) / "real"
            real_parent.mkdir()
            linked_parent = pathlib.Path(directory) / "linked"
            linked_parent.symlink_to(real_parent, target_is_directory=True)
            with self.assertRaisesRegex(
                runtime.FrankListenerError,
                "parent tree",
            ):
                runtime.FrankUnixListener(linked_parent / "dac.sock")
            with self.assertRaisesRegex(
                runtime.FrankListenerError,
                "unavailable",
            ):
                runtime.FrankUnixListener(
                    pathlib.Path(directory) / "missing" / "dac.sock"
                )


if __name__ == "__main__":
    unittest.main()
