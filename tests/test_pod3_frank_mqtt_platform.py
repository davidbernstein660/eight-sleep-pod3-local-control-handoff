#!/usr/bin/env python3
"""Host-only tests for the unprivileged MQTT platform boundary."""

from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pod3_frank_mqtt_platform as platform  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
