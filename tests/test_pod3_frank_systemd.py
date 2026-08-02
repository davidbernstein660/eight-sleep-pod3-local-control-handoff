#!/usr/bin/env python3
"""Static host checks for the gated local Frank unit graph."""

from __future__ import annotations

import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SYSTEMD = ROOT / "systemd"
SYSUSERS = ROOT / "sysusers.d/eight-local-frank.conf"
RUNTIME = SYSTEMD / "eight-local-frank-runtime.service"
BRIDGE = SYSTEMD / "eight-local-frank-bridge.service"
HARDWARE = SYSTEMD / "eight-local-frank-hardware.service"
FRANK = SYSTEMD / "eight-local-frank.service"
ESTOP = SYSTEMD / "eight-local-frank-estop.service"
WATCHDOG = SYSTEMD / "eight-local-frank-watchdog.service"
MQTT = SYSTEMD / "eight-local-frank-mqtt.service"
CONTROL_TARGET = SYSTEMD / "eight-local-frank-control.target"
NAMESPACE_PROBE = SYSTEMD / "eight-local-frank-namespace-probe.service"
CANDIDATE_SERVICES = (
    RUNTIME,
    BRIDGE,
    HARDWARE,
    FRANK,
    ESTOP,
    WATCHDOG,
    MQTT,
    NAMESPACE_PROBE,
)
CANDIDATE_UNITS = CANDIDATE_SERVICES + (CONTROL_TARGET,)
DEPENDENCY_KEYS = {
    "After",
    "Before",
    "BindsTo",
    "Conflicts",
    "PartOf",
    "OnFailure",
    "Requires",
    "Requisite",
    "Wants",
}


sys.path.insert(
    0,
    str(pathlib.Path(__file__).resolve().parents[1] / "scripts"),
)
import pod3_frank_control_ipc as ipc  # noqa: E402


class FrankSystemdTests(unittest.TestCase):
    def test_candidate_set_covers_every_local_frank_unit(self) -> None:
        discovered = set(SYSTEMD.glob("eight-local-frank*.service"))
        discovered.update(SYSTEMD.glob("eight-local-frank*.target"))
        self.assertEqual(discovered, set(CANDIDATE_UNITS))

    def test_only_control_target_has_an_install_section(self) -> None:
        for path in CANDIDATE_SERVICES:
            with self.subTest(path=path.name):
                self.assertNotIn(
                    "[Install]",
                    path.read_text(encoding="utf-8"),
                )
        target = CONTROL_TARGET.read_text(encoding="utf-8")
        self.assertEqual(target.count("[Install]"), 1)
        self.assertIn("WantedBy=multi-user.target", target)

    def test_control_target_is_marker_gated_and_excludes_estop(self) -> None:
        text = CONTROL_TARGET.read_text(encoding="utf-8")
        self.assertIn(
            "ConditionPathExists="
            "/etc/eight-local/ENABLE_REVIEWED_FRANK_CONTROL",
            text,
        )
        for unit in (RUNTIME, HARDWARE, WATCHDOG, BRIDGE, FRANK):
            self.assertIn("Requires={}".format(unit.name), text)
        self.assertIn("Wants={}".format(MQTT.name), text)
        self.assertNotIn(ESTOP.name, text)
        self.assertNotIn("ENABLE_REVIEWED_FRANK_ESTOP", text)

    def test_mqtt_sysusers_contract_is_fixed_and_unprivileged(self) -> None:
        self.assertEqual(
            SYSUSERS.read_text(encoding="utf-8"),
            'u eight-local-mqtt - "Eight Local MQTT adapter" '
            "/nonexistent /usr/sbin/nologin\n",
        )

    def test_explicit_unit_dependencies_form_a_closed_subgraph(self) -> None:
        candidate_names = {path.name for path in CANDIDATE_UNITS}
        observed_dependencies = set()
        for path in CANDIDATE_UNITS:
            for line in path.read_text(encoding="utf-8").splitlines():
                key, separator, value = line.partition("=")
                if separator and key in DEPENDENCY_KEYS:
                    observed_dependencies.update(value.split())
        self.assertTrue(observed_dependencies)
        self.assertLessEqual(observed_dependencies, candidate_names)

    def test_units_are_installation_disabled_and_marker_gated(self) -> None:
        for path in (RUNTIME, BRIDGE, HARDWARE, FRANK, WATCHDOG, MQTT):
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("[Install]", text)
                self.assertIn(
                    "ConditionPathExists="
                    "/etc/eight-local/ENABLE_REVIEWED_FRANK_CONTROL",
                    text,
                )
                self.assertNotIn(
                    "ENABLE_REVIEWED_FRANK_READ_ONLY",
                    text,
                )

        estop_text = ESTOP.read_text(encoding="utf-8")
        self.assertNotIn("[Install]", estop_text)
        self.assertIn(
            "ConditionPathExists="
            "/etc/eight-local/ENABLE_REVIEWED_FRANK_ESTOP",
            estop_text,
        )
        self.assertNotIn(
            "ENABLE_REVIEWED_FRANK_READ_ONLY",
            estop_text,
        )

    def test_mqtt_adapter_is_unprivileged_and_has_no_safety_edge(self) -> None:
        text = MQTT.read_text(encoding="utf-8")
        self.assertIn("After=eight-local-frank-bridge.service", text)
        self.assertNotIn("Requires=", text)
        self.assertIn("User=eight-local-mqtt", text)
        self.assertIn("Group=eight-local-mqtt", text)
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/opt/eight-local/frank/run_pod3_frank_mqtt_service.py",
            text,
        )
        self.assertIn("RestrictAddressFamilies=AF_UNIX AF_INET", text)
        self.assertIn("DevicePolicy=closed", text)
        self.assertNotIn("DeviceAllow=", text)
        self.assertNotIn("OnFailure=", text)
        self.assertNotIn("BindsTo=", text)

    def test_runtime_preparer_is_separate_and_root_only(self) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        self.assertIn("Type=oneshot", text)
        self.assertIn(
            "RuntimeDirectory=eight-local "
            "eight-local-frank-control",
            text,
        )
        self.assertIn("RuntimeDirectoryMode=0700", text)
        self.assertIn(
            "SupplementaryGroups=eight-local-mqtt",
            text,
        )
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/opt/eight-local/frank/prepare_pod3_frank_runtime_once.py",
            text,
        )
        self.assertIn(
            "ReadOnlyPaths=/etc/eight-local/private/deviceinfo",
            text,
        )
        self.assertIn("CapabilityBoundingSet=\n", text)
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn(
            "ReadWritePaths=/run/eight-local-frank-control",
            text,
        )

    def test_bridge_requires_watchdog_and_notifies_ready(self) -> None:
        text = BRIDGE.read_text(encoding="utf-8")
        self.assertIn(
            "SupplementaryGroups=eight-local-mqtt",
            text,
        )
        self.assertIn(
            "Requires=eight-local-frank-runtime.service "
            "eight-local-frank-watchdog.service",
            text,
        )
        self.assertIn(
            "After=eight-local-frank-runtime.service "
            "eight-local-frank-watchdog.service",
            text,
        )
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/opt/eight-local/frank/run_pod3_frank_control_service.py",
            text,
        )
        self.assertIn("Type=notify", text)
        self.assertIn("RestrictAddressFamilies=AF_UNIX", text)
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn("CapabilityBoundingSet=\n", text)
        self.assertIn(
            "ReadWritePaths=/run/eight-local-frank-control",
            text,
        )
        self.assertIn(
            "InaccessiblePaths=/etc/eight-local",
            text,
        )
        self.assertNotIn(
            "InaccessiblePaths=/etc/eight-local/private",
            text,
        )
        self.assertNotIn("prepare_pod3_frank_runtime_once.py", text)
        self.assertNotIn("OnFailure=", text)

    def test_hardware_initializer_is_separate_and_only_i2c_capable(self) -> None:
        text = HARDWARE.read_text(encoding="utf-8")
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/opt/eight-local/frank/initialize_pod3_frank_hardware_once.py",
            text,
        )
        self.assertIn("Type=oneshot", text)
        self.assertIn("RemainAfterExit=yes", text)
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn("DeviceAllow=/dev/i2c-1 rw", text)
        self.assertNotIn("ttymxc", text)
        self.assertNotIn("frankenfirmware", text)
        self.assertIn(
            "InaccessiblePaths=/etc/eight-local",
            text,
        )
        self.assertNotIn(
            "InaccessiblePaths=/etc/eight-local/private",
            text,
        )

    def test_frank_binds_volatile_views_and_cannot_see_update_payloads(self) -> None:
        text = FRANK.read_text(encoding="utf-8")
        # Preserve the exact readiness contract carried by the retained
        # stock frank.service and frankenfirmware binary.
        self.assertIn("Type=notify", text)
        self.assertIn("NotifyAccess=main", text)
        self.assertNotIn("Type=exec", text)
        self.assertIn(
            "BindsTo=eight-local-frank-bridge.service",
            text,
        )
        self.assertIn(
            "After=eight-local-frank-hardware.service "
            "eight-local-frank-bridge.service",
            text,
        )
        self.assertIn(
            "ExecStop=/usr/bin/python3 -B "
            "/opt/eight-local/frank/stop_pod3_frank_control_once.py",
            text,
        )
        self.assertNotIn("OnFailure=", text)
        self.assertIn(
            "Environment=DAC_SOCKET=/run/eight-local/dac.sock",
            text,
        )
        self.assertIn(
            "BindPaths=/run/eight-local/persistent:/persistent",
            text,
        )
        self.assertIn(
            "BindReadOnlyPaths="
            "/run/eight-local/persistent/deviceinfo:/deviceinfo",
            text,
        )
        self.assertIn(
            "InaccessiblePaths=/opt/eight/lib/subsystem_updates",
            text,
        )
        self.assertIn("CapabilityBoundingSet=~CAP_SYS_ADMIN", text)
        self.assertIn(
            "InaccessiblePaths=/etc/eight-local",
            text,
        )
        self.assertNotIn(
            "InaccessiblePaths=/etc/eight-local/private",
            text,
        )
        for bundle in (
            "firmware-frozen.bbin",
            "firmware-sensor-legacy.bbin",
            "firmware-sensor.bbin",
            "firmware-sensor-g0.bbin",
        ):
            self.assertIn(
                "ExecStartPre=/usr/bin/test ! -e "
                "/opt/eight/lib/subsystem_updates/{}".format(bundle),
                text,
            )

    def test_frank_has_only_two_uart_devices_and_no_i2c(self) -> None:
        text = FRANK.read_text(encoding="utf-8")
        self.assertIn("DevicePolicy=closed", text)
        allows = [
            line
            for line in text.splitlines()
            if line.startswith("DeviceAllow=")
        ]
        self.assertEqual(
            allows,
            [
                "DeviceAllow=/dev/ttymxc0 rw",
                "DeviceAllow=/dev/ttymxc2 rw",
            ],
        )
        self.assertNotIn("/dev/i2c", text)
        self.assertIn("RestrictAddressFamilies=AF_UNIX", text)

    def test_frank_and_bridge_are_a_bounded_restart_pair(self) -> None:
        bridge_text = BRIDGE.read_text(encoding="utf-8")
        frank_text = FRANK.read_text(encoding="utf-8")
        self.assertIn(
            "BindsTo=eight-local-frank.service "
            "eight-local-frank-watchdog.service",
            bridge_text,
        )
        self.assertIn(
            "BindsTo=eight-local-frank-bridge.service",
            frank_text,
        )
        self.assertIn(
            "Before=eight-local-frank.service",
            bridge_text,
        )
        self.assertIn(
            "After=eight-local-frank-hardware.service "
            "eight-local-frank-bridge.service",
            frank_text,
        )
        for text in (bridge_text, frank_text):
            self.assertIn("Restart=on-failure", text)
            self.assertIn("RestartSec=10", text)
            # The restart headroom must let a supervised recovery that has
            # to outlast a residual MCU lease retry several times before
            # systemd disables the pair; a tighter window turned one
            # transient into a permanent lockout in field use.
            self.assertIn("StartLimitIntervalSec=300", text)
            self.assertIn("StartLimitBurst=10", text)
            burst = 10
            restart_seconds = 10
            self.assertGreater(
                burst * restart_seconds,
                ipc.RECOVERY_DEADLINE_SECONDS / 2,
            )

    def test_watchdog_is_separate_and_failure_dispatches_estop(self) -> None:
        text = WATCHDOG.read_text(encoding="utf-8")
        self.assertIn("Type=notify", text)
        self.assertIn("Restart=no", text)
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/opt/eight-local/frank/"
            "run_pod3_frank_control_watchdog.py",
            text,
        )
        self.assertIn(
            "OnFailure=eight-local-frank-estop.service",
            text,
        )
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn("CapabilityBoundingSet=\n", text)
        self.assertIn("RestrictAddressFamilies=AF_UNIX", text)
        for forbidden in (
            "DeviceAllow=",
            "Restart=on-",
            "frankenfirmware",
            "run_pod3_frank_control_service.py",
            "hold_pod3_frank_frozen_reset_once.py",
            "AF_INET",
            "mqtt",
            "ttymxc",
            "/dev/i2c",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_estop_is_root_only_direct_i2c_and_stack_independent(self) -> None:
        text = ESTOP.read_text(encoding="utf-8")
        self.assertIn("Type=oneshot", text)
        self.assertIn("User=root", text)
        self.assertIn("Group=root", text)
        self.assertIn("RemainAfterExit=yes", text)
        self.assertIn("SyslogIdentifier=eight-local-frank-estop", text)
        self.assertIn(
            "ExecStart=/usr/bin/python3 -B "
            "/opt/eight-local/frank/"
            "hold_pod3_frank_frozen_reset_once.py",
            text,
        )
        self.assertIn("StandardOutput=null", text)
        self.assertIn("DevicePolicy=closed", text)
        self.assertIn("DeviceAllow=/dev/i2c-1 rw", text)
        self.assertIn("RestrictAddressFamilies=AF_UNIX", text)
        dependency_keys = {
            line.partition("=")[0]
            for line in text.splitlines()
            if "=" in line
        } & DEPENDENCY_KEYS
        self.assertEqual(dependency_keys, set())
        for forbidden in (
            "Restart=",
            "ExecStop=",
            "ttymxc",
            "run_pod3_frank_read_only_service.py",
            "frankenfirmware",
            "eight-local-frank-bridge.service",
            "eight-local-frank.service",
            "AF_INET",
            "mqtt",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_no_unit_enables_or_contacts_network_or_vendor_dependencies(self) -> None:
        combined = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (RUNTIME, BRIDGE, HARDWARE, FRANK, ESTOP, WATCHDOG)
        )
        local_group = "SupplementaryGroups=eight-local-mqtt\n"
        self.assertEqual(combined.count(local_group), 2)
        network_surface = combined.replace(local_group, "")
        for forbidden in (
            "WantedBy=",
            "network-online.target",
            "persistent-manager.service",
            "capybara.service",
            "dac.service",
            "AF_INET",
            "mqtt",
            "ExecStartPost=",
        ):
            self.assertNotIn(forbidden, network_surface)
        self.assertEqual(combined.count("ExecStop="), 1)
        self.assertEqual(
            combined.count(
                "OnFailure=eight-local-frank-estop.service"
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
