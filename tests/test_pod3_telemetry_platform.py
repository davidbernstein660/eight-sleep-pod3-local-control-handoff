#!/usr/bin/env python3
"""Host-only tests for telemetry configuration/UART/privilege boundaries."""

import importlib.util
import json
import os
import pathlib
import pty
import sys
import tempfile
import termios
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "pod3_telemetry_platform.py"
SPEC = importlib.util.spec_from_file_location("pod3_telemetry_platform", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load telemetry platform module")
PLATFORM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLATFORM)
PRIVATE_TEST_IPV4 = ".".join(("10", "23", "45", "67"))


class DeploymentFileTests(unittest.TestCase):
    def make_files(self, directory, config=None, credentials=None):
        directory.mkdir(mode=0o700)
        config_path = directory / "config.json"
        credentials_path = directory / "credentials.json"
        config_path.write_text(
            json.dumps(
                config
                or {
                    "broker_host": PRIVATE_TEST_IPV4,
                    "broker_port": 1883,
                    "node_id": "pod3_local_01",
                    "transport": "plain",
                }
            ),
            encoding="utf-8",
        )
        credentials_path.write_text(
            json.dumps(
                credentials
                or {
                    "username": "telemetry-user",
                    "password": "not-a-real-password",
                }
            ),
            encoding="utf-8",
        )
        config_path.chmod(0o600)
        credentials_path.chmod(0o600)
        return config_path, credentials_path

    def load(self, config_path, credentials_path):
        return PLATFORM.load_deployment_config_from_paths(
            str(config_path),
            str(credentials_path),
            os.getuid(),
            os.getgid(),
        )

    def test_strict_files_load_without_exposing_endpoint_or_credentials(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "mqtt"
            config_path, credentials_path = self.make_files(directory)
            config = self.load(config_path, credentials_path)
            self.assertEqual(config.broker_host, PRIVATE_TEST_IPV4)
            self.assertEqual(config.broker_port, 1883)
            self.assertEqual(config.node_id, "pod3_local_01")
            self.assertEqual(config.transport, "plain")
            self.assertEqual(config.username, "telemetry-user")
            self.assertEqual(config.password, b"not-a-real-password")
            rendered = repr(config)
            self.assertNotIn(PRIVATE_TEST_IPV4, rendered)
            self.assertNotIn("telemetry-user", rendered)
            self.assertNotIn("not-a-real-password", rendered)
            self.assertIn("<redacted>", rendered)

    def test_modes_are_exact_not_merely_not_world_readable(self):
        for target, mode in (("directory", 0o750), ("file", 0o640)):
            with self.subTest(target=target, mode=oct(mode)):
                with tempfile.TemporaryDirectory() as temporary:
                    directory = pathlib.Path(temporary) / "mqtt"
                    config_path, credentials_path = self.make_files(directory)
                    if target == "directory":
                        directory.chmod(mode)
                    else:
                        config_path.chmod(mode)
                    with self.assertRaisesRegex(
                        PLATFORM.PlatformError,
                        "metadata mismatch",
                    ):
                        self.load(config_path, credentials_path)

    def test_symlinked_file_or_parent_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            real = base / "real"
            config_path, credentials_path = self.make_files(real)
            symlinked_file = real / "config-link.json"
            symlinked_file.symlink_to(config_path)
            with self.assertRaisesRegex(
                PLATFORM.PlatformError,
                "symlink",
            ):
                self.load(symlinked_file, credentials_path)

            parent_link = base / "linked"
            parent_link.symlink_to(real, target_is_directory=True)
            with self.assertRaisesRegex(
                PLATFORM.PlatformError,
                "symlink",
            ):
                self.load(
                    parent_link / "config.json",
                    parent_link / "credentials.json",
                )

    def test_duplicate_unknown_missing_nested_and_bom_json_fail(self):
        invalid_config_bytes = (
            b'{"broker_host":"192.0.2.10","broker_host":"192.0.2.11",'
            b'"broker_port":1883,"node_id":"pod","transport":"plain"}',
            b'{"broker_host":"192.0.2.10","broker_port":1883,'
            b'"node_id":"pod","transport":"plain","extra":1}',
            b'{"broker_host":"192.0.2.10","broker_port":1883,'
            b'"transport":"plain"}',
            b'{"broker_host":{"nested":"192.0.2.10"},"broker_port":1883,'
            b'"node_id":"pod","transport":"plain"}',
            b'\xef\xbb\xbf{"broker_host":"192.0.2.10"}',
        )
        for raw in invalid_config_bytes:
            with self.subTest(raw=raw[:30]):
                with tempfile.TemporaryDirectory() as temporary:
                    directory = pathlib.Path(temporary) / "mqtt"
                    config_path, credentials_path = self.make_files(directory)
                    config_path.write_bytes(raw)
                    config_path.chmod(0o600)
                    with self.assertRaises(PLATFORM.PlatformError):
                        self.load(config_path, credentials_path)

    def test_invalid_endpoint_node_transport_and_credentials_fail(self):
        invalid = (
            (
                {
                    "broker_host": "broker.local",
                    "broker_port": 1883,
                    "node_id": "pod",
                    "transport": "plain",
                },
                None,
            ),
            (
                {
                    "broker_host": PRIVATE_TEST_IPV4,
                    "broker_port": True,
                    "node_id": "pod",
                    "transport": "plain",
                },
                None,
            ),
            (
                {
                    "broker_host": PRIVATE_TEST_IPV4,
                    "broker_port": 1883,
                    "node_id": "Pod-3",
                    "transport": "plain",
                },
                None,
            ),
            (
                {
                    "broker_host": PRIVATE_TEST_IPV4,
                    "broker_port": 8883,
                    "node_id": "pod",
                    "transport": "tls",
                },
                None,
            ),
            (
                None,
                {"username": "telemetry-user", "password": ""},
            ),
        )
        for config, credentials in invalid:
            with self.subTest(config=config, credentials=credentials):
                with tempfile.TemporaryDirectory() as temporary:
                    directory = pathlib.Path(temporary) / "mqtt"
                    config_path, credentials_path = self.make_files(
                        directory,
                        config=config,
                        credentials=credentials,
                    )
                    with self.assertRaises(
                        PLATFORM.PlatformError,
                    ):
                        self.load(config_path, credentials_path)

    def test_plain_transport_requires_exact_port_1883(self):
        for port in (1, 1884, 8883, 65535, True):
            with self.subTest(port=port):
                with tempfile.TemporaryDirectory() as temporary:
                    directory = pathlib.Path(temporary) / "mqtt"
                    config_path, credentials_path = self.make_files(
                        directory,
                        config={
                            "broker_host": PRIVATE_TEST_IPV4,
                            "broker_port": port,
                            "node_id": "pod",
                            "transport": "plain",
                        },
                    )
                    with self.assertRaisesRegex(
                        PLATFORM.PlatformError,
                        "exact reviewed port 1883",
                    ):
                        self.load(config_path, credentials_path)

    def test_file_size_is_bounded_before_json_interpretation(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary) / "mqtt"
            config_path, credentials_path = self.make_files(directory)
            credentials_path.write_bytes(
                b"{" + b"x" * PLATFORM.MAX_DEPLOYMENT_FILE_BYTES + b"}"
            )
            credentials_path.chmod(0o600)
            with self.assertRaisesRegex(
                PLATFORM.PlatformError,
                "exceeds local bound",
            ):
                self.load(config_path, credentials_path)


class UartObjectTests(unittest.TestCase):
    def test_read_only_pty_read_and_byte_for_byte_restore(self):
        master, slave = pty.openpty()
        path = os.ttyname(slave)
        original = termios.tcgetattr(slave)
        os.close(slave)
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC,
        )
        uart = PLATFORM.FrozenUart(
            descriptor,
            os.fstat(descriptor).st_rdev,
            original,
        )
        configured = PLATFORM._configured_read_attributes(original)
        termios.tcsetattr(descriptor, termios.TCSANOW, configured)
        os.write(master, b"receive-only")
        self.assertEqual(uart.read(), b"receive-only")
        with mock.patch.object(
            PLATFORM,
            "_require_exclusive_owner",
        ) as owner_check:
            uart.restore_and_close()
        owner_check.assert_called_once()
        reopened = os.open(path, os.O_RDONLY | os.O_NOCTTY)
        try:
            self.assertEqual(termios.tcgetattr(reopened), original)
        finally:
            os.close(reopened)
            os.close(master)

    def test_read_rejects_oversized_request_and_closed_descriptor(self):
        master, slave = pty.openpty()
        original = termios.tcgetattr(slave)
        uart = PLATFORM.FrozenUart(
            slave,
            os.fstat(slave).st_rdev,
            original,
        )
        with self.assertRaises(ValueError):
            uart.read(4097)
        with mock.patch.object(PLATFORM, "_require_exclusive_owner"):
            uart.restore_and_close()
        with self.assertRaisesRegex(PLATFORM.PlatformError, "already closed"):
            uart.read()
        os.close(master)


class PrivilegeTests(unittest.TestCase):
    def test_unselected_numeric_identity_blocks_production(self):
        self.assertIsNone(PLATFORM.SERVICE_UID)
        self.assertIsNone(PLATFORM.SERVICE_GID)
        with self.assertRaisesRegex(
            PLATFORM.PlatformError,
            "not reviewed",
        ):
            PLATFORM.require_service_identity_selected()

    def test_privilege_drop_order_and_no_regain_proof(self):
        calls = []
        uid = 1234
        gid = 1235

        def setgroups(groups):
            calls.append(("setgroups", groups))

        def setresgid(real, effective, saved):
            calls.append(("setresgid", real, effective, saved))
            if real == 0:
                raise PermissionError()

        def setresuid(real, effective, saved):
            calls.append(("setresuid", real, effective, saved))
            if real == 0:
                raise PermissionError()

        with (
            mock.patch.object(PLATFORM.os, "geteuid", side_effect=[0, uid]),
            mock.patch.object(PLATFORM.os, "getuid", return_value=uid),
            mock.patch.object(PLATFORM.os, "getgid", return_value=gid),
            mock.patch.object(PLATFORM.os, "getegid", return_value=gid),
            mock.patch.object(PLATFORM.os, "getgroups", return_value=[]),
            mock.patch.object(PLATFORM.os, "setgroups", side_effect=setgroups),
            mock.patch.object(PLATFORM.os, "setresgid", side_effect=setresgid),
            mock.patch.object(PLATFORM.os, "setresuid", side_effect=setresuid),
        ):
            PLATFORM.drop_privileges_permanently(uid, gid)

        self.assertEqual(
            calls,
            [
                ("setgroups", []),
                ("setresgid", gid, gid, gid),
                ("setresuid", uid, uid, uid),
                ("setresuid", 0, 0, 0),
                ("setresgid", 0, 0, 0),
            ],
        )

    def test_regain_success_is_terminal_failure(self):
        uid = 1234
        gid = 1235
        with (
            mock.patch.object(PLATFORM.os, "geteuid", side_effect=[0, uid]),
            mock.patch.object(PLATFORM.os, "getuid", return_value=uid),
            mock.patch.object(PLATFORM.os, "getgid", return_value=gid),
            mock.patch.object(PLATFORM.os, "getegid", return_value=gid),
            mock.patch.object(PLATFORM.os, "getgroups", return_value=[]),
            mock.patch.object(PLATFORM.os, "setgroups"),
            mock.patch.object(PLATFORM.os, "setresgid"),
            mock.patch.object(PLATFORM.os, "setresuid"),
        ):
            with self.assertRaisesRegex(
                PLATFORM.PlatformError,
                "regained",
            ):
                PLATFORM.drop_privileges_permanently(uid, gid)


class CapabilityTests(unittest.TestCase):
    def test_source_has_no_network_uart_write_or_external_execution(self):
        text = SOURCE.read_text(encoding="utf-8")
        for forbidden in (
            "import socket",
            "socket.",
            "os.write(",
            "tcflow",
            "tcflush",
            "tcsendbreak",
            "import subprocess",
            "os.system",
            "/dev/i2c",
            "smbus",
            "gpiod",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_fixed_paths_and_read_only_open_flags_are_literal(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertIn(
            'CONFIG_PATH = CONFIG_DIRECTORY + "/config.json"',
            text,
        )
        self.assertIn(
            'CREDENTIALS_PATH = CONFIG_DIRECTORY + "/credentials.json"',
            text,
        )
        self.assertIn('FROZEN_DEVICE = "/dev/ttymxc2"', text)
        self.assertIn("os.O_RDONLY", text)
        self.assertNotIn("os.O_RDWR", text)
        self.assertNotIn("os.O_WRONLY", text)

    def test_source_has_no_unavailable_dataclasses_module(self):
        self.assertNotIn(
            "dataclasses",
            SOURCE.read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
