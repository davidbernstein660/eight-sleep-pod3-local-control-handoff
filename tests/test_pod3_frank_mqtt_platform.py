#!/usr/bin/env python3
"""Host-only tests for the unprivileged MQTT platform boundary."""

from __future__ import annotations

import json
import os
import pathlib
import socket
import stat
import struct
import sys
import tempfile
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pod3_frank_mqtt_platform as platform  # noqa: E402

# Use the exact IPC module instance the platform boundary itself bound at
# import time, so enum identity checks hold under test discovery.
ipc = sys.modules[platform.ControlRequest.__module__]


class DeploymentConfigTests(unittest.TestCase):
    def make_files(self, directory: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
        os.chmod(directory, 0o750)
        config = directory / "config.json"
        credentials = directory / "credentials.json"
        config.write_text(
            json.dumps(
                {
                    "broker_host": "10.23.45.67",
                    "broker_port": 1883,
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
        credentials.write_text(
            json.dumps(
                {
                    "password": "not-a-real-password",
                    "username": "pod-control",
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
        os.chmod(config, 0o640)
        os.chmod(credentials, 0o640)
        return config, credentials

    def load(self, directory, config, credentials):
        return platform.load_deployment_config_from_paths(
            expected_uid=os.geteuid(),
            expected_gid=os.getegid(),
            config_path=config,
            credentials_path=credentials,
            expected_directory=directory,
            require_fixed_parent_chain=False,
        )

    def test_exact_private_files_load_without_secret_repr(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            config, credentials = self.make_files(directory)
            value = self.load(directory, config, credentials)
            self.assertEqual(value.broker_host, "10.23.45.67")
            self.assertEqual(value.broker_port, 1883)
            self.assertEqual(value.node_id, "pod3_local")
            self.assertEqual(value.username, "pod-control")
            self.assertEqual(value.password, b"not-a-real-password")
            rendered = repr(value)
            self.assertNotIn("10.23.45.67", rendered)
            self.assertNotIn("pod-control", rendered)
            self.assertNotIn("not-a-real-password", rendered)

    def test_metadata_symlink_duplicate_and_endpoint_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            config, credentials = self.make_files(directory)
            os.chmod(credentials, 0o600)
            with self.assertRaises(platform.FrankMqttPlatformError):
                self.load(directory, config, credentials)
            os.chmod(credentials, 0o640)

            config.write_text(
                '{"broker_host":"10.23.45.67","broker_host":"10.0.0.1",'
                '"broker_port":1883}',
                encoding="utf-8",
            )
            with self.assertRaises(platform.FrankMqttPlatformError):
                self.load(directory, config, credentials)

            config.unlink()
            config.symlink_to(credentials)
            with self.assertRaises(platform.FrankMqttPlatformError):
                self.load(directory, config, credentials)

    def test_public_or_noncanonical_broker_is_rejected(self) -> None:
        for host in ("8.8.8.8", "010.23.45.67"):
            with self.subTest(host=host):
                with tempfile.TemporaryDirectory() as temporary:
                    directory = pathlib.Path(temporary)
                    config, credentials = self.make_files(directory)
                    config.write_text(
                        json.dumps(
                            {
                                "broker_host": host,
                                "broker_port": 1883,
                            }
                        ),
                        encoding="utf-8",
                    )
                    os.chmod(config, 0o640)
                    with self.assertRaises(platform.FrankMqttPlatformError):
                        self.load(directory, config, credentials)

    def test_node_id_is_generic_and_cannot_be_supplied_by_config(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            config, credentials = self.make_files(directory)
            value = self.load(directory, config, credentials)
            self.assertEqual(value.node_id, "pod3_local")
            config.write_text(
                json.dumps(
                    {
                        "broker_host": "10.23.45.67",
                        "broker_port": 1883,
                        "node_id": "serial_like_value",
                    }
                ),
                encoding="utf-8",
            )
            os.chmod(config, 0o640)
            with self.assertRaises(platform.FrankMqttPlatformError):
                self.load(directory, config, credentials)


class FakeControlSocket:
    def __init__(self, chunks) -> None:
        self.chunks = list(chunks)
        self.timeout = None
        self.sent = b""
        self.closed = False

    def settimeout(self, value) -> None:
        self.timeout = value

    def connect(self, _path) -> None:
        pass

    def getsockopt(self, _level, _option, _length) -> bytes:
        return struct.pack("3i", 1234, 0, 0)

    def sendall(self, data: bytes) -> None:
        self.sent += data

    def shutdown(self, _flag) -> None:
        pass

    def recv(self, _length) -> bytes:
        if not self.chunks:
            return b""
        chunk = self.chunks.pop(0)
        if isinstance(chunk, BaseException):
            raise chunk
        return chunk

    def close(self) -> None:
        self.closed = True


class ControlRequestIpcTests(unittest.TestCase):
    def _socket_stat(self):
        info = mock.Mock()
        info.st_mode = stat.S_IFSOCK | 0o660
        info.st_uid = 0
        info.st_gid = 977
        return info

    def _request(self, operation, fake):
        side = None
        level = None
        if operation == "set":
            side = ipc.Side.LEFT
            level = 1
        elif operation == "stop":
            side = ipc.Side.LEFT
        request = ipc.ControlRequest(operation, side=side, level=level)
        with mock.patch.object(
            platform.os,
            "lstat",
            return_value=self._socket_stat(),
        ):
            return platform.control_request(
                request,
                expected_client_gid=977,
                socket_factory=lambda _family, _kind: fake,
            )

    def test_each_operation_uses_its_own_fixed_deadline(self) -> None:
        for operation in sorted(ipc.OPERATIONS):
            with self.subTest(operation=operation):
                fake = FakeControlSocket([ipc.encode_error("rate-limited")])
                value = self._request(operation, fake)
                self.assertEqual(value["result"], "error")
                self.assertEqual(
                    fake.timeout,
                    platform.CONTROL_OPERATION_TIMEOUT_SECONDS[operation],
                )
                self.assertTrue(fake.closed)

    def test_ipc_failures_carry_fixed_identity_free_classes(self) -> None:
        for chunks, reason in (
            ([socket.timeout("timed out")], "timeout"),
            ([ConnectionResetError(104, "reset")], "closed"),
            ([], "closed"),
            ([b"not-a-json-document\n"], "protocol"),
        ):
            with self.subTest(reason=reason):
                fake = FakeControlSocket(chunks)
                with self.assertRaises(
                    platform.FrankMqttPlatformError
                ) as caught:
                    self._request("set", fake)
                self.assertEqual(caught.exception.reason, reason)
                self.assertTrue(fake.closed)

    def test_missing_socket_is_classified_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(platform.FrankMqttPlatformError) as caught:
                platform.control_request(
                    ipc.ControlRequest("status"),
                    expected_client_gid=977,
                    socket_path=pathlib.Path(temporary) / "absent.sock",
                )
            self.assertEqual(caught.exception.reason, "unavailable")

    def test_platform_reason_allowlist_is_fixed(self) -> None:
        self.assertEqual(platform.FrankMqttPlatformError("x").reason, "failed")
        with self.assertRaises(ValueError):
            platform.FrankMqttPlatformError("x", reason="raw-bytes")


if __name__ == "__main__":
    unittest.main()
