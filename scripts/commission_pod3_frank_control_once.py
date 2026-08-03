#!/usr/bin/env python3
"""Install and qualify the reviewed Frank control stack in one cold boot.

This target-side transaction is fixed to the Pod, artifact inventory, service
topology, MQTT deployment paths, non-actuating lifecycle tests, independent
e-stop exercises, and one minimal autonomous-expiry probe.  It does not
accept a level, side, duration, endpoint, credential, path, unit, or command
from argv.  MQTT deployment JSON arrives as protected staged input and is
validated by the installed production boundary without being emitted.

The boot target is enabled only after every phase passes.  Success and failure
both stop the custom stack and retain bounded root-only journal evidence.
Failure removes activation links and markers.  Installed reviewed files and
the dedicated unprivileged system account are not rolled back.

This source grants no live authority.  Its exact token is accepted only by a
separately reviewed host wrapper after fresh owner authorization.
"""

from __future__ import annotations

import grp
import hashlib
import json
import os
import pathlib
import pwd
import signal
import stat
import subprocess
import sys
import time
from typing import Final


EXECUTE_TOKEN: Final = "--execute-one-reviewed-frank-control-commission"
EXPECTED_ROOT_SOURCE: Final = "/dev/mmcblk2p1"
TRANSACTION_PATH: Final = pathlib.Path(
    "/run/eight-local-control-commission-once.py"
)
STAGE_ROOT: Final = pathlib.Path("/run/eight-local-control-stage")
PAYLOAD = STAGE_ROOT / "payload"
APP = pathlib.Path("/opt/eight-local/frank")
UNIT_DIR = pathlib.Path("/etc/systemd/system")
SYSUSERS_DIR = pathlib.Path("/etc/sysusers.d")
CONFIG_DIR = pathlib.Path("/etc/eight-local/mqtt-control")
CONFIG_PATH = CONFIG_DIR / "config.json"
CREDENTIALS_PATH = CONFIG_DIR / "credentials.json"
CONTROL_MARKER = pathlib.Path(
    "/etc/eight-local/ENABLE_REVIEWED_FRANK_CONTROL"
)
ESTOP_MARKER = pathlib.Path(
    "/etc/eight-local/ENABLE_REVIEWED_FRANK_ESTOP"
)
READ_ONLY_MARKER = pathlib.Path(
    "/etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY"
)
READ_ONLY_STATUS = pathlib.Path("/run/eight-local/frank-status.json")
BOOT_WANTS = UNIT_DIR / "multi-user.target.wants"
BOOT_LINK = BOOT_WANTS / "eight-local-frank-control.target"
BOOT_LINK_TARGET: Final = "../eight-local-frank-control.target"
EVIDENCE_DIR = pathlib.Path(
    "/etc/eight-local/private/control-commission-evidence"
)
EVIDENCE_FILE = EVIDENCE_DIR / "latest-journal.log"
MQTT_ACCOUNT: Final = "eight-local-mqtt"
MQTT_BROKER_ACCOUNT: Final = "eight-local-pod3"
SYSTEMD_SYSUSERS: Final = "/bin/systemd-sysusers"
SYSTEMCTL: Final = "/bin/systemctl"
JOURNALCTL: Final = "/bin/journalctl"
FINDMNT: Final = "/usr/bin/findmnt"

RUNTIME: Final = "eight-local-frank-runtime.service"
HARDWARE: Final = "eight-local-frank-hardware.service"
WATCHDOG: Final = "eight-local-frank-watchdog.service"
BRIDGE: Final = "eight-local-frank-bridge.service"
FRANK: Final = "eight-local-frank.service"
MQTT: Final = "eight-local-frank-mqtt.service"
ESTOP: Final = "eight-local-frank-estop.service"
TARGET: Final = "eight-local-frank-control.target"
CONTROL_SERVICES: Final = (MQTT, FRANK, BRIDGE, WATCHDOG)
ALL_RUNTIME_UNITS: Final = (
    MQTT,
    FRANK,
    BRIDGE,
    WATCHDOG,
    HARDWARE,
    RUNTIME,
)

MAX_COMMAND_OUTPUT: Final = 16 * 1024
COMMAND_TIMEOUT_SECONDS: Final = 30.0
READY_TIMEOUT_SECONDS: Final = 30.0
RESTART_TIMEOUT_SECONDS: Final = 25.0
STOP_TIMEOUT_SECONDS: Final = 30.0
JOURNAL_TIMEOUT_SECONDS: Final = 10.0

# archive basename -> (SHA-256, installed path, installed mode)
ARTIFACTS: Final = {
    "prepare_pod3_frank_runtime_once.py": (
        "8f8d221608fe01690da1a369eb1cdaec584596050106e5cce80443db88ad3ba7",
        APP / "prepare_pod3_frank_runtime_once.py",
        0o755,
    ),
    "pod3_frank_unix_runtime.py": (
        "c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f",
        APP / "pod3_frank_unix_runtime.py",
        0o755,
    ),
    "initialize_pod3_frank_hardware_once.py": (
        "c60be067fabf69f957a3df11870ee0c8adead7c869ff9ba0b547c16ae7037839",
        APP / "initialize_pod3_frank_hardware_once.py",
        0o755,
    ),
    "hold_pod3_frank_frozen_reset_once.py": (
        "7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820",
        APP / "hold_pod3_frank_frozen_reset_once.py",
        0o755,
    ),
    "release_pod3_frank_frozen_reset_once.py": (
        "fb956b271da167504c6c7c22d7d14fd81d337f48293d889f6e118ef18720e2bb",
        APP / "release_pod3_frank_frozen_reset_once.py",
        0o755,
    ),
    "pod3_frank_local_control.py": (
        "c4f95475babd3b4222aba7b2ac201ae9e8749cdfa2f25140f5b354fb4df1282d",
        APP / "pod3_frank_local_control.py",
        0o755,
    ),
    "pod3_frank_control_ipc.py": (
        "25b5b442e498eda87c7e0a0747a5e536aab74ce46bb7a80969a98d4af9064416",
        APP / "pod3_frank_control_ipc.py",
        0o755,
    ),
    "pod3_frank_control_runtime.py": (
        "a36f1c5c30b098ec19fe5d924d2f5bf47e778ece19beb7b90c432cc36bd2948a",
        APP / "pod3_frank_control_runtime.py",
        0o755,
    ),
    "pod3_frank_watchdog_state.py": (
        "93e0303872f9b63539aff08411def0f7d19bab64f15abc842408d5443064f050",
        APP / "pod3_frank_watchdog_state.py",
        0o755,
    ),
    "run_pod3_frank_read_only_service.py": (
        "59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155",
        APP / "run_pod3_frank_read_only_service.py",
        0o755,
    ),
    "run_pod3_frank_control_service.py": (
        "2cab86824cf69622eb2a6bf425c2737aea50660fa8abab0c5c1ab116accc445e",
        APP / "run_pod3_frank_control_service.py",
        0o755,
    ),
    "run_pod3_frank_control_watchdog.py": (
        "c1f537f673357b751376dc2e74df0b701f46beee03db17fc2012b636010c528c",
        APP / "run_pod3_frank_control_watchdog.py",
        0o755,
    ),
    "stop_pod3_frank_control_once.py": (
        "ec2b22393d4f0a0986aa454398eac9047da6ee81f4da43177902f9e573868917",
        APP / "stop_pod3_frank_control_once.py",
        0o755,
    ),
    "pod3_frank_mqtt_contract.py": (
        "8149a05e8044e191b188b6ade74442517b4c73254bd6d4ae801ed2f1c31f31ba",
        APP / "pod3_frank_mqtt_contract.py",
        0o755,
    ),
    "pod3_frank_mqtt_platform.py": (
        "26406cb79cab62551bc76ecbf775a55a9c6eeaa3885cbff1e52c8927d3f14288",
        APP / "pod3_frank_mqtt_platform.py",
        0o755,
    ),
    "pod3_mqtt5_control.py": (
        "864b1b7c6fcf3aae794e25e1406a2c87cf01fa61a61dcbf176a19ce7d4eb88a7",
        APP / "pod3_mqtt5_control.py",
        0o755,
    ),
    "pod3_mqtt5_control_transport.py": (
        "03319a8d58e2c7655d628ee284f8596763934f4d590f9a16a2ab46253e7b5598",
        APP / "pod3_mqtt5_control_transport.py",
        0o755,
    ),
    "pod3_mqtt5_publish_only.py": (
        "2a6b4c093f2c1501a7e7623855960f781292d2724bb350e12d21f4338f36b829",
        APP / "pod3_mqtt5_publish_only.py",
        0o755,
    ),
    "pod3_mqtt5_transport.py": (
        "ac0e18397681ff5c826dec22065791aa4aaa28831edd48f82561bc697b49550f",
        APP / "pod3_mqtt5_transport.py",
        0o755,
    ),
    "run_pod3_frank_mqtt_service.py": (
        "37f33fcee4e4e376f18302fe22866373869693755bb2836e016692327ff4a634",
        APP / "run_pod3_frank_mqtt_service.py",
        0o755,
    ),
    "probe_pod3_frank_autonomous_expiry_once.py": (
        "1454a2f02307575b292c07281bf114b70d1b950415f213d3a40d3acb87607d84",
        APP / "probe_pod3_frank_autonomous_expiry_once.py",
        0o755,
    ),
    "probe_pod3_frank_mqtt_broker_once.py": (
        "5009cc76d852c882b54ccf5b0380d2813ba20f3bf53c6873ec616d4ca81d0c4e",
        APP / "probe_pod3_frank_mqtt_broker_once.py",
        0o755,
    ),
    "eight-local-frank-runtime.service": (
        "b0948f51150413bde711569eda5d065798ac9328f15c4bad73b9190e05043b63",
        UNIT_DIR / "eight-local-frank-runtime.service",
        0o644,
    ),
    "eight-local-frank-hardware.service": (
        "38cda95bc777aa190c1f8a0eb06b1dd8764c838b22db02af429bd1c011e774c2",
        UNIT_DIR / "eight-local-frank-hardware.service",
        0o644,
    ),
    "eight-local-frank-watchdog.service": (
        "63413907d70717533897470bcdc642105fd892ddbb4221d3bdf8662a2d67beb4",
        UNIT_DIR / "eight-local-frank-watchdog.service",
        0o644,
    ),
    "eight-local-frank-bridge.service": (
        "637cd1ee52c7355cd2b1b4e4c7bb078756c678e12a93fdfa90032ab38ac46393",
        UNIT_DIR / "eight-local-frank-bridge.service",
        0o644,
    ),
    "eight-local-frank.service": (
        "27ccdbe808c0289c04ac4a31fa38bb21a76fcb9539321dae9e9e3d7dc7002c48",
        UNIT_DIR / "eight-local-frank.service",
        0o644,
    ),
    "eight-local-frank-estop.service": (
        "cd330cf6c8f4c43894d4564b64659208f3500fd7206fa6ebf227c6eaeecea3b2",
        UNIT_DIR / "eight-local-frank-estop.service",
        0o644,
    ),
    "eight-local-frank-mqtt.service": (
        "a25031c4b621c7d79121cef42ecd82c38ea595eaee5d1b0eec52bc6c3acd8a27",
        UNIT_DIR / "eight-local-frank-mqtt.service",
        0o644,
    ),
    "eight-local-frank-control.target": (
        "3d7aa56516c92eaff924755ca1936d55b882267808488207539b680681c624ee",
        UNIT_DIR / "eight-local-frank-control.target",
        0o644,
    ),
    "eight-local-frank.conf": (
        "f9f6ccf698eb8ef04ba1c12ba9dea77ecae53b5f29515986e621d38ced728e1a",
        SYSUSERS_DIR / "eight-local-frank.conf",
        0o644,
    ),
}

# Known installed command-14 baselines. All other new destinations must be
# absent or already equal to the reviewed candidate (safe partial retry).
BASELINES: Final = {
    APP / "pod3_frank_local_control.py": frozenset(
        {
            "aac38f63ea932989edda576715cf8f878566973a0d76f1cc066e809bbf149da8",
            "b488404033a0a802c95bfa1aa8cbd392758da8eb3a692c4cc511b497eec05285",
            "18bad389709ff6e6a3e413ff8dae2776c95d1fb638f9d84e6bdc95a0cac124ac",
            "cb634fa97d1d676f175d6ee9e968b4c1db742c20a1105ae976828b4c515ea07d",
            "03d984b5fd352e74dc2750c7de63db76c85ec21dca5de50a0ad9dbc28c899b9f",
            "72944987cdf279649854b99099e6037276cef2f623dd44bbe34ff0308df62dc2",
            "42daeae853125b4e7f8ca84b424334280b80e951d3f102417a6c80ace029069d",
            "a28219b84df8046d79511a14a4d5a12a0b10bcd9e09fe4567465ca74c07881f5",
            "8c1482e6cb787853276992baca3d1cb502a71ec0b8fba03639c4f070701bfcab",
        }
    ),
    APP / "run_pod3_frank_read_only_service.py": frozenset(
        {"59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155"}
    ),
    APP / "prepare_pod3_frank_runtime_once.py": frozenset(
        {"c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff"}
    ),
    APP / "pod3_frank_unix_runtime.py": frozenset(
        {"c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f"}
    ),
    APP / "pod3_frank_control_ipc.py": frozenset(
        {
            "d16f343e25d0cce125c98930fc5ec8b4ab970df109216b47582c9420883fb513",
            "3500336681e12c4a8c083a44845df6d47d38de9a33d6dc2bb9d9aa1fb4791ffc",
            "bfb19989f33e6ad6dc3c9b5d9e16fa91a91be65d4e006f7ca309d3c1cf8021bf",
            "cb4aea1797b4bbab55146711f688edba38324cc6030dd8f22a1a622f81628f8c",
            "5c5426790abb45f4b31caad97fd9cf311f327d74a94b3fd49f994f9e157e6010",
            "e4a0746e46d735f120beb16697683ab21f56b8bd18574103688de1530aefb270",
            "c0509131a7bffdb1e1c8298e8f583040bb84bb8462b7112db20a94fa6df5eee9",
            "8244e3c11afb8936e1684bfeb2d224fc8fad1ccc591f762cde782b02dd8de41a",
            "024c5f4e8b6785eb736127c633422c0f48a5de70505891bca6f93d855ad0eaa7",
            "a4972fe1a8ca4ca39fd8dc80ec30b6532e32f68147f433b716a77b8aff6ad04b",
        }
    ),
    APP / "pod3_frank_control_runtime.py": frozenset(
        {
            "49774c4d36556af7b1b2064f8d3c5841501f2a6d89c8dc9a8111ea46ebbe5f52",
            "9ec3599add0444e4f9b50fedc95df088f1ae5f44f09ebe757c368a5c9bd97a33",
            "54f20fc77b3247ae09c183f04e1b92c42e823c9dad5727128e82e39c00c85a16",
        }
    ),
    APP / "run_pod3_frank_control_service.py": frozenset(
        {
            "e12738bd4c5c2ff5896761dd834904a821774d5432e7bcd11b18a935234ec051",
            "e83f621009965e2efbc366ebf3a887fe4229dd525b0281a3f7069340d392608f",
            "96cc9109090984d9f02e17d699f5c79a5ec478cb60b6fcfb9d00c4b70b5b1702",
            "afaa6f0eba6970c733b235d08847bb35e942d6caecf4146d3c4c9273b8840582",
            "65d673e2bff394d8ae0d133ab940fd410900110329a2457eb234bcea3a246543",
            "5033e9d90bb1913c3d889a5661066a4a4b7fb73aeaf6968d4ba638cf485d8708",
            "0ab04dd5be34836a6c562d650f44c206790e2238e09bd5d1fd318ae8a157c70b",
            "6dae926364700c1b65e5fb27312f198a31d8893524c7c43f0dee2677732ccc62",
            "25f9492bb36112fe2e506e01a1617955e10028793db931994ad97c85ad7b0f7e",
        }
    ),
    APP / "pod3_frank_mqtt_platform.py": frozenset(
        {
            "ca3415c49c821a09d086ffd45d9f802ea6abdb585eaa732217a3f0dafb0d5c75",
            "8754119d2ba97992579054ee666cc608c99d11a954f934a6f1db657ed384ee6e",
            "880c7a052b29dc3c3b175aa5c08cb700bff4b245b164acaf3a0fb6e612ed8639",
        }
    ),
    APP / "pod3_frank_mqtt_contract.py": frozenset(
        {
            "14cc9a85d5c35bfdf7b4aaf05dfee79371a1d6a281f40da0fa0d915720d0ae97",
            "5d57e221adee03010d9af01a7795598cdd30d1aeafe512ece46ba8d906c958da",
            "9420eb965ac494d0947e339c10a7080ae6718f19ff08a9fd4e29151706f0ffc5",
            "aacd91a254b76ca39173099f664224c4dbb4d79e0eac9475f86f28d690e6f8e4",
        }
    ),
    APP / "run_pod3_frank_mqtt_service.py": frozenset(
        {
            "c475a5bf191e2799583d69c7e1f89513150e75c44cb62ab81ecfe3bdcd8a363a",
            "0a3b1d6c5984e273b9e107791cdff6eefbee9e59490356cb19d0dae8ab89df7b",
            "fe47fa079bb82e7efb46fa2bea80d9642c359b50f6106519bd35196e625ea692",
            "9d9bae074cbb2904a6695b684e6be5fc064ced0afb150a3233b3d0a5bb11900e",
            "3997abcba780ee17d26d5cc2626d76d50f1c723a27b2745bb6858efb23037ec2",
            "e354916da713c874547ebb928ac8cf8de4c6df5b7ee90cb1ab6bc55443334e54",
            "e5187a8fbc2816765a7a8a3c8cb759751f9c54abd5e3ae8b7274cafa2708d382",
            "444d714844b024250087d0076584aade8c4b1a3fa3700a5d829bee77fabab8ee",
        }
    ),
    APP / "stop_pod3_frank_control_once.py": frozenset(
        {
            "c92ac4a954fa132c63384dab122a5877cd2d234d6847c0f82c0e4b19aca4611e",
            "549e2e77e5f7d0e9c9ecbf1db1345712ab7f17b819bf9b1d1415133515528d07",
            "4a3d922c47ff1c4b3c82d72855fce6c7a10d5e1ea5e6118cf947d8eed1002872",
        }
    ),
    APP / "initialize_pod3_frank_hardware_once.py": frozenset(
        {"2279809f8ac0aac442e93e50363b47fb120505f5484ab8e58642f8ae0e140f1f"}
    ),
    APP / "hold_pod3_frank_frozen_reset_once.py": frozenset(
        {"7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820"}
    ),
    APP / "probe_pod3_frank_autonomous_expiry_once.py": frozenset(
        {
            "d2721db0d3a45883ac85c003b5bd1abfeb4c9d9b58df0f75f446bfc5c0e1fa8a",
            "32139037f2342acc61bf6838d90a4be4c2c4226ab9fb5b661992f30201237d08",
            "af34d0d25ea1708f8efed2e869af1538b2286d018dbbfc7dc286ae83dde82bc7",
            "594cf87ababfc1fb62e11f073971ceaf4d20b0180ee3f40bf77e92f434cdf659",
        }
    ),
    UNIT_DIR / RUNTIME: frozenset(
        {
            "1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228",
            "5a090ff29d98aeaed745e9270b8e397c81b7073ca832be30ce4fc9889b6750d2",
            "d1fa5d82fae079ff1f28d9473d8f8f181a0830c01def101af8cf35c27ec272cc",
        }
    ),
    UNIT_DIR / HARDWARE: frozenset(
        {"e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38"}
    ),
    UNIT_DIR / BRIDGE: frozenset(
        {
            "fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4",
            "35e4e4a18f4bb0f6ea363eb59c9561e9b90f98090d6f53c94dcc20de72f90d41",
            "ce97134527958e66b0ac9ba19682577fbbdac5eaecfb15d2f1d155653985fd05",
        }
    ),
    UNIT_DIR / FRANK: frozenset(
        {"14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17"}
    ),
}

SUMMARY_KEYS: Final = (
    "account",
    "boot_enable",
    "broker_probe",
    "cleanup",
    "estop_alive",
    "estop_dead",
    "evidence",
    "expiry",
    "failure",
    "install",
    "last_stage",
    "mqtt_start",
    "read_only_preflight",
    "recovery",
    "restart_recovery",
    "start_limit",
    "status",
    "stop",
    "watchdog_dispatch",
)

PREFLIGHT_FAILURE_REASONS: Final = frozenset(
    {
        "app-directory-unavailable",
        "app-directory-unsafe",
        "boot-link-present",
        "control-marker-present",
        "custom-bridge-active",
        "custom-frank-active",
        "custom-hardware-active",
        "custom-runtime-active",
        "estop-marker-present",
        "etc-directory-unavailable",
        "etc-directory-unsafe",
        "not-root",
        "p3-mounted",
        "payload-directory-unavailable",
        "payload-directory-unsafe",
        "platform-query-unexpected",
        "private-directory-unavailable",
        "private-directory-unsafe",
        "read-only-marker-present",
        "root-query-unavailable",
        "stage-directory-unavailable",
        "stage-directory-unsafe",
        "state-directory-unavailable",
        "state-directory-unsafe",
        "stock-capybara-active",
        "stock-capybara-unmasked",
        "stock-frank-active",
        "stock-frank-unmasked",
        "systemd-unit-state-unavailable",
        "unit-directory-unavailable",
        "unit-directory-unsafe",
        "unexpected-hardware-owner",
        "wrong-root",
    }
)

INITIAL_START_FAILURE_REASONS: Final = frozenset(
    {
        "base-ready",
        "base-start",
        "bridge-start",
        "daemon-reload",
        "frank-start",
        "reset-failed",
        "stack-ready",
        "watchdog-start",
    }
)

# One fixed identity-free reason per probe outcome.  ``set-native-*`` mirrors
# the privileged service's fixed native error vocabulary; ``set-ipc-*``
# classifies a failure of the local IPC exchange itself.
EXPIRY_PROBE_REASONS: Final = frozenset(
    {
        "countdown-increased",
        "expiry-not-observed",
        "initial-ipc-failed",
        "initial-not-safe",
        "ipc-failed",
        "lease-not-confirmed",
        "poll-ipc-failed",
        "set-ipc-closed",
        "set-ipc-failed",
        "set-ipc-timeout",
        "set-native-duration-zero-timeout",
        "set-native-duration-zero-closed",
        "set-native-duration-zero-io",
        "set-native-duration-zero-protocol",
        "set-native-level-timeout",
        "set-native-level-closed",
        "set-native-level-io",
        "set-native-level-protocol",
        "set-native-lease-timeout",
        "set-native-lease-closed",
        "set-native-lease-io",
        "set-native-lease-protocol",
        "set-native-confirm-timeout",
        "set-native-confirm-closed",
        "set-native-confirm-io",
        "set-native-confirm-protocol",
        "set-native-confirm-mismatch-both",
        "set-native-confirm-mismatch-duration",
        "set-native-confirm-mismatch-level",
        "set-native-recovery-failed",
        "set-native-failed",
        "status-became-unsafe",
    }
)

EXPIRY_FAILURE_REASONS: Final = frozenset(
    {
        "{}{}".format(reason, suffix)
        for reason in EXPIRY_PROBE_REASONS
        for suffix in ("", "-stop-unconfirmed")
    }
)


class CommissionError(RuntimeError):
    """One fixed commissioning stage failed closed."""


def _sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode):
            raise CommissionError("artifact-not-regular")
        while True:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                break
            digest.update(chunk)
        final = os.fstat(descriptor)
        if (
            opened.st_dev != final.st_dev
            or opened.st_ino != final.st_ino
            or opened.st_size != final.st_size
            or opened.st_mtime_ns != final.st_mtime_ns
        ):
            raise CommissionError("artifact-changed")
    finally:
        os.close(descriptor)
    return digest.hexdigest()


def _run(
    arguments,
    *,
    timeout: float = COMMAND_TIMEOUT_SECONDS,
    capture: bool = False,
    demote: tuple[int, int] | None = None,
    maximum_output: int = MAX_COMMAND_OUTPUT,
) -> subprocess.CompletedProcess:
    def drop_identity() -> None:
        if demote is None:
            return
        uid, gid = demote
        os.setgroups([])
        os.setgid(gid)
        os.setuid(uid)

    result = subprocess.run(
        arguments,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.PIPE if capture else subprocess.DEVNULL,
        timeout=timeout,
        check=False,
        preexec_fn=drop_identity if demote is not None else None,
    )
    if capture and (
        len(result.stdout) > maximum_output
        or len(result.stderr) > maximum_output
    ):
        raise CommissionError("command-output-oversized")
    return result


def _systemctl(*arguments, timeout=COMMAND_TIMEOUT_SECONDS) -> None:
    result = _run((SYSTEMCTL, *arguments), timeout=timeout)
    if result.returncode != 0:
        raise CommissionError("systemctl-failed")


def _unit_value(unit: str, property_name: str) -> str:
    result = _run(
        (SYSTEMCTL, "show", unit, "-p", property_name, "--value"),
        timeout=5.0,
        capture=True,
    )
    if result.returncode != 0 or result.stderr or not result.stdout.endswith(b"\n"):
        raise CommissionError("systemd-property-failed")
    try:
        value = result.stdout[:-1].decode("ascii", errors="strict")
    except UnicodeError as error:
        raise CommissionError("systemd-property-invalid") from error
    if "\n" in value or "\r" in value or len(value) > 256:
        raise CommissionError("systemd-property-invalid")
    return value


def _unit_state(unit: str) -> tuple[str, str]:
    return _unit_value(unit, "ActiveState"), _unit_value(unit, "SubState")


def _wait_until(predicate, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise CommissionError("state-timeout")


def _stack_ready() -> bool:
    return (
        _unit_state(RUNTIME) == ("active", "exited")
        and _unit_state(HARDWARE) == ("active", "exited")
        and _unit_state(WATCHDOG) == ("active", "running")
        and _unit_state(BRIDGE) == ("active", "running")
        and _unit_state(FRANK) == ("active", "running")
    )


def _pair_ready() -> bool:
    return (
        _unit_state(BRIDGE) == ("active", "running")
        and _unit_state(FRANK) == ("active", "running")
    )


def _require_directory(
    path: pathlib.Path,
    *,
    mode: int | None,
) -> None:
    try:
        info = os.lstat(path)
    except OSError as error:
        raise CommissionError("required-directory-unavailable") from error
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != 0
        or info.st_gid != 0
        or (
            mode is not None
            and stat.S_IMODE(info.st_mode) != mode
        )
        or (
            mode is None
            and stat.S_IMODE(info.st_mode) & 0o022
        )
    ):
        raise CommissionError("required-directory-unsafe")


def _require_root_platform_checks() -> None:
    def require_directory(
        path: pathlib.Path,
        *,
        mode: int | None,
        reason: str,
    ) -> None:
        try:
            _require_directory(path, mode=mode)
        except CommissionError as error:
            suffix = str(error)
            if suffix == "required-directory-unavailable":
                raise CommissionError(
                    "{}-directory-unavailable".format(reason)
                ) from error
            if suffix == "required-directory-unsafe":
                raise CommissionError(
                    "{}-directory-unsafe".format(reason)
                ) from error
            raise

    if (
        os.getuid() != 0
        or os.geteuid() != 0
        or os.getgid() != 0
        or os.getegid() != 0
    ):
        raise CommissionError("not-root")
    try:
        mountinfo = pathlib.Path("/proc/self/mountinfo").read_text(
            encoding="utf-8", errors="strict"
        )
    except (OSError, UnicodeError) as error:
        raise CommissionError("platform-query-unexpected") from error
    if mountinfo.count("/dev/mmcblk2p3") != 0:
        raise CommissionError("p3-mounted")
    require_directory(APP, mode=0o755, reason="app")
    require_directory(pathlib.Path("/etc"), mode=0o755, reason="etc")
    require_directory(UNIT_DIR, mode=0o755, reason="unit")
    require_directory(STAGE_ROOT, mode=0o700, reason="stage")
    require_directory(PAYLOAD, mode=0o700, reason="payload")
    require_directory(
        pathlib.Path("/etc/eight-local"),
        mode=None,
        reason="state",
    )
    require_directory(
        pathlib.Path("/etc/eight-local/private"),
        mode=0o700,
        reason="private",
    )
    try:
        result = _run(
            (FINDMNT, "-n", "-o", "SOURCE", "--target", "/"),
            capture=True,
            timeout=5.0,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise CommissionError("root-query-unavailable") from error
    if result.returncode != 0 or result.stdout != b"/dev/mmcblk2p1\n":
        raise CommissionError("wrong-root")
    for unit, reason in (
        ("frank.service", "stock-frank"),
        ("capybara.service", "stock-capybara"),
    ):
        try:
            active = _unit_value(unit, "ActiveState")
            unit_file = _unit_value(unit, "UnitFileState")
        except CommissionError as error:
            raise CommissionError("systemd-unit-state-unavailable") from error
        if active != "inactive":
            raise CommissionError("{}-active".format(reason))
        if unit_file != "masked":
            raise CommissionError("{}-unmasked".format(reason))
    for executable in pathlib.Path("/proc").glob("[0-9]*/exe"):
        try:
            target = os.readlink(executable)
        except OSError:
            continue
        if target.endswith(("/frankenfirmware", "/Eight.Capybara")):
            raise CommissionError("unexpected-hardware-owner")
    for unit, reason in (
        (RUNTIME, "custom-runtime-active"),
        (HARDWARE, "custom-hardware-active"),
        (BRIDGE, "custom-bridge-active"),
        (FRANK, "custom-frank-active"),
    ):
        try:
            active = _unit_value(unit, "ActiveState")
        except CommissionError as error:
            raise CommissionError("systemd-unit-state-unavailable") from error
        if active != "inactive":
            raise CommissionError(reason)
    for path, reason in (
        (BOOT_LINK, "boot-link-present"),
        (CONTROL_MARKER, "control-marker-present"),
        (ESTOP_MARKER, "estop-marker-present"),
        (READ_ONLY_MARKER, "read-only-marker-present"),
    ):
        if path.exists() or path.is_symlink():
            raise CommissionError(reason)


def _require_root_platform() -> None:
    try:
        _require_root_platform_checks()
    except CommissionError as error:
        if str(error) not in PREFLIGHT_FAILURE_REASONS:
            raise CommissionError("platform-query-unexpected") from error
        raise
    except BaseException as error:
        raise CommissionError("platform-query-unexpected") from error


def _require_exact_hash(path: pathlib.Path, expected: str) -> None:
    if _sha256(path) != expected:
        raise CommissionError("read-only-baseline-hash")


def _read_fresh_inactive_status(started_monotonic_ms: int) -> bool:
    try:
        descriptor = os.open(
            READ_ONLY_STATUS,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
    except OSError:
        return False
    try:
        metadata = os.fstat(descriptor)
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != 0
            or metadata.st_gid != 0
            or stat.S_IMODE(metadata.st_mode) != 0o600
            or not 1 <= metadata.st_size <= 1024
        ):
            return False
        raw = os.read(descriptor, 1025)
        final = os.fstat(descriptor)
    finally:
        os.close(descriptor)
    if (
        metadata.st_dev != final.st_dev
        or metadata.st_ino != final.st_ino
        or metadata.st_size != final.st_size
        or metadata.st_mtime_ns != final.st_mtime_ns
        or len(raw) != metadata.st_size
        or not raw.endswith(b"\n")
        or raw.count(b"\n") != 1
    ):
        return False
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate status key")
            value[key] = item
        return value

    try:
        value = json.loads(
            raw.decode("ascii", errors="strict"),
            object_pairs_hook=unique,
        )
    except (UnicodeError, ValueError):
        return False
    expected = {
        "available",
        "current_level_left",
        "current_level_right",
        "generated_monotonic_ms",
        "priming",
        "schema",
        "seconds_remaining_left",
        "seconds_remaining_right",
        "sensor_label_present",
        "sequence",
        "target_level_left",
        "target_level_right",
        "water_level_ok",
    }
    if type(value) is not dict or set(value) != expected:
        return False
    now = time.monotonic_ns() // 1_000_000
    generated = value["generated_monotonic_ms"]
    sequence = value["sequence"]
    if (
        value["schema"] != 2
        or type(value["schema"]) is not int
        or value["available"] is not True
        or value["priming"] is not False
        or type(value["sensor_label_present"]) is not bool
        or type(value["water_level_ok"]) is not bool
        or type(sequence) is not int
        or not 2 <= sequence < 2**64
        or type(generated) is not int
        or not started_monotonic_ms <= generated <= now
        or now - generated > 15_000
        or value["seconds_remaining_left"] != 0
        or value["seconds_remaining_right"] != 0
    ):
        return False
    for key in (
        "current_level_left",
        "current_level_right",
        "target_level_left",
        "target_level_right",
    ):
        if type(value[key]) is not int or not -100 <= value[key] <= 100:
            return False
    canonical = (
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode(
            "ascii"
        )
        + b"\n"
    )
    return raw == canonical


def _require_frank_read_only_boundary() -> None:
    pid_text = _unit_value(FRANK, "MainPID")
    if not pid_text.isdigit() or int(pid_text) <= 0:
        raise CommissionError("read-only-frank-pid")
    pid = int(pid_text)
    process = pathlib.Path("/proc") / str(pid)
    try:
        if os.readlink(process / "exe") != "/opt/eight/bin/frankenfirmware":
            raise CommissionError("read-only-frank-executable")
    except OSError as error:
        raise CommissionError("read-only-frank-executable") from error
    descriptor_directory = process / "fd"
    descriptors = tuple(descriptor_directory.iterdir())
    if not descriptors:
        raise CommissionError("read-only-empty-descriptor-scan")
    i2c = os.stat("/dev/i2c-1")
    if not stat.S_ISCHR(i2c.st_mode):
        raise CommissionError("read-only-i2c-identity")
    i2c_count = 0
    for descriptor in descriptors:
        try:
            info = os.stat(descriptor)
        except OSError as error:
            raise CommissionError("read-only-descriptor-race") from error
        if stat.S_ISCHR(info.st_mode) and info.st_rdev == i2c.st_rdev:
            i2c_count += 1
    if i2c_count != 0:
        raise CommissionError("read-only-frank-opened-i2c")
    if (process / "root/etc/eight-local/owner-access-state").exists():
        raise CommissionError("read-only-owner-state-visible")
    if (
        _unit_state(FRANK) != ("active", "running")
        or _unit_value(FRANK, "MainPID") != pid_text
    ):
        raise CommissionError("read-only-frank-changed")


def _run_read_only_preflight() -> None:
    old_hashes = {
        APP / "pod3_frank_local_control.py": (
            "aac38f63ea932989edda576715cf8f878566973a0d76f1cc066e809bbf149da8"
        ),
        APP / "run_pod3_frank_read_only_service.py": (
            "59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155"
        ),
        UNIT_DIR / RUNTIME: (
            "1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228"
        ),
        UNIT_DIR / HARDWARE: (
            "e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38"
        ),
        UNIT_DIR / BRIDGE: (
            "fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4"
        ),
        UNIT_DIR / FRANK: (
            "14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17"
        ),
    }
    for path, expected in old_hashes.items():
        _require_exact_hash(path, expected)
    if READ_ONLY_STATUS.exists() or READ_ONLY_STATUS.is_symlink():
        info = os.lstat(READ_ONLY_STATUS)
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_ISLNK(info.st_mode)
            or info.st_uid != 0
            or info.st_gid != 0
        ):
            raise CommissionError("read-only-status-unsafe")
        READ_ONLY_STATUS.unlink()
    _write_marker(
        READ_ONLY_MARKER,
        b"schema=1\npurpose=frank-read-only-preflight\n",
    )
    started = time.monotonic_ns() // 1_000_000
    _systemctl("start", RUNTIME, HARDWARE, BRIDGE, FRANK)
    _wait_until(
        lambda: (
            _unit_state(RUNTIME) == ("active", "exited")
            and _unit_state(HARDWARE) == ("active", "exited")
            and _unit_state(BRIDGE) == ("active", "running")
            and _unit_state(FRANK) == ("active", "running")
        ),
        READY_TIMEOUT_SECONDS,
    )
    _wait_until(
        lambda: _read_fresh_inactive_status(started),
        READY_TIMEOUT_SECONDS,
    )
    _require_frank_read_only_boundary()
    _systemctl("stop", FRANK, BRIDGE, timeout=STOP_TIMEOUT_SECONDS)
    _wait_until(
        lambda: (
            _unit_state(FRANK) == ("inactive", "dead")
            and _unit_state(BRIDGE) == ("inactive", "dead")
        ),
        STOP_TIMEOUT_SECONDS,
    )
    READ_ONLY_MARKER.unlink()
    if (
        _unit_state(RUNTIME) != ("active", "exited")
        or _unit_state(HARDWARE) != ("active", "exited")
    ):
        raise CommissionError("read-only-handoff-lost")


def _require_source(path: pathlib.Path, expected_hash: str) -> None:
    info = os.lstat(path)
    if (
        not stat.S_ISREG(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != 0
        or info.st_gid != 0
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_size < 1
        or info.st_size > 256 * 1024
        or _sha256(path) != expected_hash
    ):
        raise CommissionError("candidate-invalid")


def _require_destination_baseline(
    destination: pathlib.Path,
    candidate_hash: str,
) -> None:
    try:
        info = os.lstat(destination)
    except FileNotFoundError:
        if destination in BASELINES:
            raise CommissionError("baseline-missing")
        return
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise CommissionError("baseline-not-regular")
    actual = _sha256(destination)
    allowed = set(BASELINES.get(destination, ()))
    allowed.add(candidate_hash)
    if actual not in allowed:
        raise CommissionError("baseline-hash")


def _atomic_install(
    source: pathlib.Path,
    destination: pathlib.Path,
    *,
    mode: int,
    uid: int,
    gid: int,
    expected_hash: str,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.parent / (".{}.new".format(destination.name))
    if temporary.exists() or temporary.is_symlink():
        raise CommissionError("install-temp-present")
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
        mode,
    )
    source_descriptor = os.open(
        source,
        os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
    )
    try:
        while True:
            chunk = os.read(source_descriptor, 65536)
            if not chunk:
                break
            view = memoryview(chunk)
            while view:
                written = os.write(descriptor, view)
                view = view[written:]
        os.fchmod(descriptor, mode)
        os.fchown(descriptor, uid, gid)
        os.fsync(descriptor)
    finally:
        os.close(source_descriptor)
        os.close(descriptor)
    if _sha256(temporary) != expected_hash:
        temporary.unlink()
        raise CommissionError("install-temp-hash")
    os.replace(temporary, destination)
    if _sha256(destination) != expected_hash:
        raise CommissionError("installed-hash")


def _prepare_sysusers_directory() -> None:
    try:
        info = os.lstat(SYSUSERS_DIR)
    except FileNotFoundError:
        SYSUSERS_DIR.mkdir(mode=0o755)
        info = os.lstat(SYSUSERS_DIR)
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != 0
        or info.st_gid != 0
    ):
        raise CommissionError("required-directory-unsafe")
    mode = stat.S_IMODE(info.st_mode)
    if mode == 0o700:
        try:
            if any(SYSUSERS_DIR.iterdir()):
                raise CommissionError("required-directory-unsafe")
        except OSError as error:
            raise CommissionError("required-directory-unavailable") from error
        os.chmod(SYSUSERS_DIR, 0o755)
    _require_directory(SYSUSERS_DIR, mode=0o755)


def _install_artifacts() -> None:
    _prepare_sysusers_directory()
    for basename, (expected_hash, destination, mode) in ARTIFACTS.items():
        source = PAYLOAD / basename
        _require_source(source, expected_hash)
        _require_destination_baseline(destination, expected_hash)
    for basename, (expected_hash, destination, mode) in ARTIFACTS.items():
        _atomic_install(
            PAYLOAD / basename,
            destination,
            mode=mode,
            uid=0,
            gid=0,
            expected_hash=expected_hash,
        )


def _candidate_install_can_resume() -> bool:
    for _basename, (expected_hash, destination, mode) in ARTIFACTS.items():
        try:
            info = os.lstat(destination)
        except FileNotFoundError:
            return False
        allowed_hashes = set(BASELINES.get(destination, ()))
        allowed_hashes.add(expected_hash)
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_ISLNK(info.st_mode)
            or info.st_uid != 0
            or info.st_gid != 0
            or stat.S_IMODE(info.st_mode) != mode
            or _sha256(destination) not in allowed_hashes
        ):
            return False
    return True


def _resolve_mqtt_account() -> tuple[int, int]:
    result = _run(
        (SYSTEMD_SYSUSERS, os.fspath(SYSUSERS_DIR / "eight-local-frank.conf")),
        timeout=10.0,
    )
    if result.returncode != 0:
        raise CommissionError("sysusers-failed")
    try:
        account = pwd.getpwnam(MQTT_ACCOUNT)
        group = grp.getgrnam(MQTT_ACCOUNT)
    except KeyError as error:
        raise CommissionError("mqtt-account-missing") from error
    if (
        account.pw_name != MQTT_ACCOUNT
        or account.pw_uid <= 0
        or account.pw_gid <= 0
        or account.pw_gid != group.gr_gid
        or group.gr_name != MQTT_ACCOUNT
        or account.pw_dir != "/nonexistent"
        or account.pw_shell != "/usr/sbin/nologin"
        or group.gr_mem
    ):
        raise CommissionError("mqtt-account-invalid")
    return account.pw_uid, account.pw_gid


def _install_mqtt_config(mqtt_gid: int) -> None:
    config_source = PAYLOAD / "mqtt-config.json"
    credentials_source = PAYLOAD / "mqtt-credentials.json"
    for source in (config_source, credentials_source):
        info = os.lstat(source)
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_ISLNK(info.st_mode)
            or info.st_uid != 0
            or info.st_gid != 0
            or stat.S_IMODE(info.st_mode) != 0o600
            or not 1 <= info.st_size <= 4096
        ):
            raise CommissionError("mqtt-input-invalid")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    os.chown(CONFIG_DIR, 0, mqtt_gid)
    os.chmod(CONFIG_DIR, 0o750)
    for source, destination in (
        (config_source, CONFIG_PATH),
        (credentials_source, CREDENTIALS_PATH),
    ):
        if destination.exists() or destination.is_symlink():
            info = os.lstat(destination)
            if (
                not stat.S_ISREG(info.st_mode)
                or stat.S_ISLNK(info.st_mode)
                or info.st_uid != 0
                or info.st_gid != mqtt_gid
                or stat.S_IMODE(info.st_mode) != 0o640
                or _sha256(destination) != _sha256(source)
            ):
                raise CommissionError("mqtt-installed-input-changed")
        _atomic_install(
            source,
            destination,
            mode=0o640,
            uid=0,
            gid=mqtt_gid,
            expected_hash=_sha256(source),
        )
    sys.path.insert(0, os.fspath(APP))
    from pod3_frank_mqtt_platform import (  # pylint: disable=import-outside-toplevel
        load_deployment_config,
    )

    config = load_deployment_config(expected_gid=mqtt_gid)
    if (
        config.node_id != "pod3_local"
        or config.broker_port != 1883
        or config.username != MQTT_BROKER_ACCOUNT
    ):
        raise CommissionError("mqtt-config-boundary")


def _write_marker(path: pathlib.Path, content: bytes) -> None:
    source = PAYLOAD / ".fixed-marker"
    source.write_bytes(content)
    os.chown(source, 0, 0)
    os.chmod(source, 0o600)
    _atomic_install(
        source,
        path,
        mode=0o600,
        uid=0,
        gid=0,
        expected_hash=hashlib.sha256(content).hexdigest(),
    )
    source.unlink()


def _remove_activation() -> bool:
    success = True
    for path in (
        BOOT_LINK,
        CONTROL_MARKER,
        ESTOP_MARKER,
        READ_ONLY_MARKER,
    ):
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            continue
        try:
            if path == BOOT_LINK:
                if not stat.S_ISLNK(info.st_mode):
                    success = False
                    continue
            elif not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                success = False
                continue
            path.unlink()
        except OSError:
            success = False
    return success


def _arm_markers() -> None:
    if BOOT_LINK.exists() or BOOT_LINK.is_symlink():
        raise CommissionError("boot-link-present")
    for marker in (CONTROL_MARKER, ESTOP_MARKER):
        if marker.exists() or marker.is_symlink():
            raise CommissionError("marker-present")
    _write_marker(CONTROL_MARKER, b"schema=1\npurpose=frank-control\n")
    _write_marker(ESTOP_MARKER, b"schema=1\npurpose=frank-estop\n")


def _initial_systemctl(reason: str, *arguments) -> None:
    try:
        _systemctl(*arguments)
    except CommissionError as error:
        raise CommissionError(reason) from error


def _initial_wait(reason: str, predicate) -> None:
    try:
        _wait_until(predicate, READY_TIMEOUT_SECONDS)
    except CommissionError as error:
        raise CommissionError(reason) from error


def _reset_failed_units(*units: str) -> None:
    for unit in units:
        if _unit_value(unit, "ActiveState") == "failed":
            _systemctl("reset-failed", unit)


def _start_initial_stack(*, resume_after_install: bool) -> None:
    _initial_systemctl("daemon-reload", "daemon-reload")
    if resume_after_install:
        _initial_systemctl("base-start", "start", RUNTIME, HARDWARE)
        _initial_wait(
            "base-ready",
            lambda: (
                _unit_state(RUNTIME) == ("active", "exited")
                and _unit_state(HARDWARE) == ("active", "exited")
            ),
        )
    elif (
        _unit_state(RUNTIME) != ("active", "exited")
        or _unit_state(HARDWARE) != ("active", "exited")
    ):
        raise CommissionError("read-only-handoff-unavailable")
    try:
        _reset_failed_units(WATCHDOG, BRIDGE, FRANK, MQTT, ESTOP)
    except CommissionError as error:
        raise CommissionError("reset-failed") from error
    _initial_systemctl("watchdog-start", "start", WATCHDOG)
    _initial_systemctl("bridge-start", "start", BRIDGE)
    _initial_systemctl("frank-start", "start", FRANK)
    _initial_wait("stack-ready", _stack_ready)


def _start_pair() -> None:
    # Both members are loaded after the bounded restart exercise.  Frank may
    # be inactive (rather than failed) while still carrying an exhausted
    # start-rate counter, so reset the pair together before restarting it.
    _systemctl("reset-failed", BRIDGE, FRANK)
    _reset_failed_units(WATCHDOG, MQTT, ESTOP)
    _systemctl("start", WATCHDOG)
    _systemctl("start", BRIDGE)
    _systemctl("start", FRANK)
    _wait_until(_stack_ready, READY_TIMEOUT_SECONDS)


def _stop_control_services() -> None:
    _systemctl("stop", *CONTROL_SERVICES, timeout=STOP_TIMEOUT_SECONDS)
    _wait_until(
        lambda: all(_unit_value(unit, "ActiveState") != "active"
                    for unit in CONTROL_SERVICES),
        STOP_TIMEOUT_SECONDS,
    )


def _stop_all_units() -> bool:
    try:
        loaded = []
        for unit in ALL_RUNTIME_UNITS:
            load_state = _unit_value(unit, "LoadState")
            if load_state == "not-found":
                continue
            if load_state not in {"loaded", "masked"}:
                return False
            loaded.append(unit)
        if loaded:
            _systemctl("stop", *loaded, timeout=STOP_TIMEOUT_SECONDS)
        _wait_until(
            lambda: all(
                _unit_value(unit, "ActiveState") != "active"
                for unit in loaded
            ),
            STOP_TIMEOUT_SECONDS,
        )
        return True
    except BaseException:
        return False


def _exercise_restart_limit() -> None:
    initial_bridge_pid = _unit_value(BRIDGE, "MainPID")
    initial_frank_pid = _unit_value(FRANK, "MainPID")
    _systemctl("kill", "--kill-who=main", "--signal=KILL", BRIDGE)
    _wait_until(
        lambda: (
            _pair_ready()
            and _unit_value(BRIDGE, "MainPID") != initial_bridge_pid
            and _unit_value(FRANK, "MainPID") != initial_frank_pid
        ),
        RESTART_TIMEOUT_SECONDS,
    )

    # One more kill than the unit's StartLimitBurst so the bounded
    # failure remains observable after the restart headroom widened.
    for _attempt in range(11):
        if not _pair_ready():
            break
        before_bridge_pid = _unit_value(BRIDGE, "MainPID")
        _systemctl("kill", "--kill-who=main", "--signal=KILL", BRIDGE)
        _wait_until(
            lambda: (
                _unit_value(BRIDGE, "ActiveState") == "failed"
                or (
                    _pair_ready()
                    and _unit_value(BRIDGE, "MainPID")
                    != before_bridge_pid
                )
            ),
            RESTART_TIMEOUT_SECONDS,
        )
    time.sleep(6.0)
    if _pair_ready():
        raise CommissionError("start-limit-not-reached")
    if (
        _unit_value(BRIDGE, "ActiveState") != "failed"
        and _unit_value(FRANK, "ActiveState") != "failed"
    ):
        raise CommissionError("start-limit-not-visible")
    _start_pair()


def _estop_active() -> bool:
    return _unit_state(ESTOP) == ("active", "exited")


def _release_estop() -> None:
    _systemctl("stop", ESTOP)
    result = _run(
        (
            "/usr/bin/python3",
            "-B",
            os.fspath(APP / "release_pod3_frank_frozen_reset_once.py"),
        ),
        timeout=20.0,
        capture=True,
    )
    if (
        result.returncode != 0
        or len(result.stdout) != 8
        or b"FR1_STATUS=success\n" not in result.stderr
        or b"FR1_FINAL_STATE=fc7ffd75\n" not in result.stderr
    ):
        raise CommissionError("estop-release-failed")


def _exercise_estops() -> None:
    frank_pid = _unit_value(FRANK, "MainPID")
    _systemctl("start", ESTOP)
    if not _estop_active() or _unit_value(FRANK, "MainPID") != frank_pid:
        raise CommissionError("estop-alive-not-proved")
    _stop_control_services()
    _release_estop()
    _start_pair()

    _stop_control_services()
    if any(
        target.endswith(("/frankenfirmware", "/Eight.Capybara"))
        for target in _process_targets()
    ):
        raise CommissionError("estop-dead-owner-present")
    _systemctl("start", ESTOP)
    if not _estop_active():
        raise CommissionError("estop-dead-not-proved")
    _release_estop()
    _start_pair()

    _systemctl("kill", "--kill-who=main", "--signal=KILL", WATCHDOG)
    _wait_until(
        lambda: (
            _estop_active()
            and _unit_value(BRIDGE, "ActiveState") != "active"
            and _unit_value(FRANK, "ActiveState") != "active"
        ),
        READY_TIMEOUT_SECONDS,
    )
    _release_estop()
    _start_pair()


def _process_targets() -> tuple[str, ...]:
    targets = []
    for executable in pathlib.Path("/proc").glob("[0-9]*/exe"):
        try:
            targets.append(os.readlink(executable))
        except OSError:
            pass
    return tuple(targets)


def _run_fixed_probe(
    path: pathlib.Path,
    expected_lines: tuple[bytes, ...],
    *,
    demote: tuple[int, int] | None = None,
    timeout: float,
) -> None:
    result = _run(
        ("/usr/bin/python3", "-B", os.fspath(path)),
        timeout=timeout,
        capture=True,
        demote=demote,
    )
    lines = tuple(result.stdout.splitlines())
    if (
        result.returncode != 0
        or result.stderr
        or sorted(lines) != sorted(expected_lines)
    ):
        raise CommissionError("fixed-probe-failed")


def _probe_broker(mqtt_uid: int, mqtt_gid: int) -> None:
    _run_fixed_probe(
        APP / "probe_pod3_frank_mqtt_broker_once.py",
        (
            b"FRANK_MQTT_PROBE_AUTH=pass",
            b"FRANK_MQTT_PROBE_KEEPALIVE=pass",
            b"FRANK_MQTT_PROBE_PUBLISH=none",
            b"FRANK_MQTT_PROBE_STATUS=pass",
        ),
        demote=(mqtt_uid, mqtt_gid),
        timeout=15.0,
    )


def _probe_expiry() -> None:
    success = (
        b"FRANK_EXPIRY_AUTONOMOUS_ZERO=yes",
        b"FRANK_EXPIRY_COUNTDOWN_NONINCREASING=yes",
        b"FRANK_EXPIRY_LEVEL=plus-one",
        b"FRANK_EXPIRY_RECOVERY_STOP_SENT=no",
        b"FRANK_EXPIRY_SIDE=left",
        b"FRANK_EXPIRY_STATUS=pass",
        b"FRANK_EXPIRY_WATCHDOG_MARGIN=before-liveness-deadline",
    )
    result = _run(
        (
            "/usr/bin/python3",
            "-B",
            os.fspath(APP / "probe_pod3_frank_autonomous_expiry_once.py"),
        ),
        # Worst case: one status (6 s), one set including the service's
        # bounded internal recovery and 30-second client deadline, the
        # lease-plus-six expiry window with one trailing poll, and one
        # recovery stop-all (45 s).
        timeout=240.0,
        capture=True,
    )
    lines = tuple(result.stdout.splitlines())
    if (
        result.returncode == 0
        and not result.stderr
        and sorted(lines) == sorted(success)
    ):
        return
    if result.returncode == 1 and not result.stderr and len(lines) == 3:
        values = {}
        for line in lines:
            if b"=" not in line:
                break
            key, value = line.split(b"=", 1)
            if key in values:
                break
            values[key] = value
        else:
            reason = values.get(b"FRANK_EXPIRY_REASON", b"").decode(
                "ascii",
                errors="strict",
            )
            recovery = values.get(b"FRANK_EXPIRY_RECOVERY_STOP", b"")
            if (
                values.get(b"FRANK_EXPIRY_STATUS") == b"failed"
                and reason in EXPIRY_PROBE_REASONS
                and recovery in {b"confirmed", b"unconfirmed"}
            ):
                if recovery == b"unconfirmed":
                    reason += "-stop-unconfirmed"
                raise CommissionError(reason)
    raise CommissionError("fixed-probe-failed")


def _exercise_mqtt_service() -> None:
    _systemctl("start", MQTT)
    _wait_until(
        lambda: _unit_state(MQTT) == ("active", "running"),
        10.0,
    )
    time.sleep(5.0)
    if _unit_state(MQTT) != ("active", "running"):
        raise CommissionError("mqtt-service-not-stable")
    _systemctl("stop", MQTT)
    result = _run(
        (
            "/usr/bin/python3",
            "-B",
            os.fspath(APP / "stop_pod3_frank_control_once.py"),
        ),
        timeout=60.0,
    )
    if result.returncode != 0:
        raise CommissionError("mqtt-stop-not-confirmed")


def _prepare_boot_wants() -> None:
    try:
        os.mkdir(BOOT_WANTS, 0o755)
    except FileExistsError:
        pass
    else:
        os.chown(BOOT_WANTS, 0, 0)
        os.chmod(BOOT_WANTS, 0o755)
    info = os.lstat(BOOT_WANTS)
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != 0
        or info.st_gid != 0
        or stat.S_IMODE(info.st_mode) & 0o022
    ):
        raise CommissionError("boot-wants-unsafe")


def _enable_boot_target() -> None:
    _prepare_boot_wants()
    temporary = BOOT_WANTS / ".eight-local-frank-control.target.new"
    if temporary.exists() or temporary.is_symlink():
        raise CommissionError("boot-link-temp-present")
    os.symlink(BOOT_LINK_TARGET, temporary)
    os.replace(temporary, BOOT_LINK)
    if not BOOT_LINK.is_symlink() or os.readlink(BOOT_LINK) != BOOT_LINK_TARGET:
        raise CommissionError("boot-link-invalid")
    _systemctl("daemon-reload")
    if _unit_value(TARGET, "UnitFileState") != "enabled":
        raise CommissionError("boot-target-not-enabled")


def _collect_evidence(started_wall: str) -> bool:
    try:
        _require_directory(EVIDENCE_DIR.parent, mode=0o700)
        EVIDENCE_DIR.mkdir(exist_ok=True)
        _require_directory(EVIDENCE_DIR, mode=None)
        os.chown(EVIDENCE_DIR, 0, 0)
        os.chmod(EVIDENCE_DIR, 0o700)
        temporary = EVIDENCE_DIR / ".latest-journal.log.new"
        if temporary.exists() or temporary.is_symlink():
            return False
        result = _run(
            (
                JOURNALCTL,
                "-u",
                RUNTIME,
                "-u",
                HARDWARE,
                "-u",
                WATCHDOG,
                "-u",
                BRIDGE,
                "-u",
                FRANK,
                "-u",
                MQTT,
                "-u",
                ESTOP,
                "--since",
                started_wall,
                "-n",
                "300",
                "--no-pager",
                "--output=short-precise",
            ),
            timeout=JOURNAL_TIMEOUT_SECONDS,
            capture=True,
            maximum_output=256 * 1024,
        )
        if (
            result.returncode != 0
            or result.stderr
            or len(result.stdout) > 256 * 1024
        ):
            return False
        temporary.write_bytes(result.stdout)
        os.chown(temporary, 0, 0)
        os.chmod(temporary, 0o600)
        os.replace(temporary, EVIDENCE_FILE)
        return (
            stat.S_IMODE(os.lstat(EVIDENCE_FILE).st_mode) == 0o600
            and os.lstat(EVIDENCE_FILE).st_uid == 0
            and os.lstat(EVIDENCE_FILE).st_gid == 0
        )
    except BaseException:
        return False


def _default_summary() -> dict[str, str]:
    return {
        "account": "not-run",
        "boot_enable": "not-run",
        "broker_probe": "not-run",
        "cleanup": "not-run",
        "estop_alive": "not-run",
        "estop_dead": "not-run",
        "evidence": "not-run",
        "expiry": "not-run",
        "failure": "none",
        "install": "not-run",
        "last_stage": "preflight",
        "mqtt_start": "not-run",
        "read_only_preflight": "not-run",
        "recovery": "power-off-required",
        "restart_recovery": "not-run",
        "start_limit": "not-run",
        "status": "failed",
        "stop": "not-run",
        "watchdog_dispatch": "not-run",
    }


def _emit_summary(summary: dict[str, str]) -> None:
    if tuple(sorted(summary)) != tuple(sorted(SUMMARY_KEYS)):
        return
    for key in SUMMARY_KEYS:
        print(
            "FRANK_CONTROL_COMMISSION_{}={}".format(
                key.upper(),
                summary[key],
            )
        )


def main() -> int:
    if sys.argv != [os.fspath(TRANSACTION_PATH), EXECUTE_TOKEN]:
        return 64
    original_umask = os.umask(0o077)
    def interrupted(_signal_number, _frame) -> None:
        raise CommissionError("signal")

    signal.signal(signal.SIGHUP, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    summary = _default_summary()
    started_wall = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    activation_started = False
    preserve_activation = False
    actuation_possible = False
    try:
        _require_root_platform()
        resume_after_install = _candidate_install_can_resume()
        activation_started = True
        if resume_after_install:
            summary["read_only_preflight"] = "resumed-pass"
            summary["last_stage"] = "install"
            _install_artifacts()
            summary["install"] = "pass"
        else:
            summary["last_stage"] = "read-only-preflight"
            _run_read_only_preflight()
            summary["read_only_preflight"] = "pass"

            summary["last_stage"] = "install"
            _install_artifacts()
            summary["install"] = "pass"

        summary["last_stage"] = "account"
        mqtt_uid, mqtt_gid = _resolve_mqtt_account()
        _install_mqtt_config(mqtt_gid)
        summary["account"] = "pass"

        summary["last_stage"] = "markers"
        _arm_markers()
        activation_started = True

        summary["last_stage"] = "initial-start"
        _start_initial_stack(
            resume_after_install=resume_after_install,
        )

        summary["last_stage"] = "restart-recovery"
        _exercise_restart_limit()
        summary["restart_recovery"] = "pass"
        summary["start_limit"] = "pass"

        summary["last_stage"] = "estop"
        _exercise_estops()
        summary["estop_alive"] = "pass"
        summary["estop_dead"] = "pass"
        summary["watchdog_dispatch"] = "pass"

        summary["last_stage"] = "broker-probe"
        _probe_broker(mqtt_uid, mqtt_gid)
        summary["broker_probe"] = "pass"

        summary["last_stage"] = "expiry"
        actuation_possible = True
        _probe_expiry()
        actuation_possible = False
        summary["expiry"] = "pass"

        summary["last_stage"] = "mqtt-start"
        actuation_possible = True
        _exercise_mqtt_service()
        actuation_possible = False
        summary["mqtt_start"] = "pass"

        summary["last_stage"] = "boot-enable"
        _enable_boot_target()
        summary["boot_enable"] = "pass"
        preserve_activation = True
        summary["last_stage"] = "pass"
        summary["status"] = "pass"
    except CommissionError as error:
        reason = str(error)
        if (
            summary["last_stage"] == "preflight"
            and reason in PREFLIGHT_FAILURE_REASONS
        ):
            summary["failure"] = "preflight-{}".format(reason)
        elif (
            summary["last_stage"] == "initial-start"
            and reason in INITIAL_START_FAILURE_REASONS
        ):
            summary["failure"] = "initial-start-{}".format(reason)
        elif (
            summary["last_stage"] == "expiry"
            and reason in EXPIRY_FAILURE_REASONS
        ):
            summary["failure"] = "expiry-{}".format(reason)
        else:
            summary["failure"] = "{}-failed".format(summary["last_stage"])
        summary["status"] = "failed"
    except BaseException:
        summary["failure"] = "{}-failed".format(summary["last_stage"])
        summary["status"] = "failed"
    finally:
        if actuation_possible and activation_started:
            try:
                _systemctl("start", ESTOP, timeout=20.0)
            except BaseException:
                pass
        stopped = _stop_all_units() if activation_started else True
        summary["stop"] = "pass" if stopped else "failed"
        if activation_started:
            evidence = _collect_evidence(started_wall)
            summary["evidence"] = (
                "retained-bounded" if evidence else "failed"
            )
        else:
            evidence = True
        if not stopped or not evidence:
            summary["status"] = "failed"
            if summary["failure"] == "none":
                summary["failure"] = "finalization-failed"
        keep_activation = (
            preserve_activation
            and summary["status"] == "pass"
            and stopped
            and evidence
        )
        if keep_activation or not activation_started:
            cleanup = True
        else:
            cleanup = _remove_activation()
        summary["cleanup"] = "pass" if cleanup else "failed"
        if summary["cleanup"] != "pass":
            summary["status"] = "failed"
            if summary["failure"] == "none":
                summary["failure"] = "finalization-failed"
        if summary["status"] == "pass":
            summary["failure"] = "none"
        os.umask(original_umask)
        _emit_summary(summary)
    return 0 if summary["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
