#!/usr/bin/env python3
"""Update the commissioned Frank control stack and verify idle health.

This target-side transaction runs only against a Pod whose commissioning
already completed: both control markers present, the boot target link
present, and the stock services still masked.  It stops the custom stack,
atomically installs the exact reviewed artifact set over known baselines,
restarts the stack, verifies one full confirmed idle round-trip through
the running service, stops the stack again, and retains bounded root-only
journal evidence.  Prime itself is field-validated and exercised from Home
Assistant; this transaction deliberately performs no actuation.  Boot enablement is not changed.

This source grants no live authority.  Its exact token is accepted only by
a separately reviewed host wrapper after fresh owner authorization.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import signal
import stat
import subprocess
import sys
import time
from typing import Final


EXECUTE_TOKEN: Final = "--execute-one-reviewed-frank-control-update"
EXPECTED_ROOT_SOURCE: Final = "/dev/mmcblk2p1"
TRANSACTION_PATH: Final = pathlib.Path(
    "/run/eight-local-control-update-once.py"
)
STAGE_ROOT: Final = pathlib.Path("/run/eight-local-control-update-stage")
PAYLOAD = STAGE_ROOT / "payload"
APP = pathlib.Path("/opt/eight-local/frank")
UNIT_DIR = pathlib.Path("/etc/systemd/system")
CONTROL_MARKER = pathlib.Path(
    "/etc/eight-local/ENABLE_REVIEWED_FRANK_CONTROL"
)
ESTOP_MARKER = pathlib.Path(
    "/etc/eight-local/ENABLE_REVIEWED_FRANK_ESTOP"
)
BOOT_LINK = UNIT_DIR / "multi-user.target.wants/eight-local-frank-control.target"
BOOT_LINK_TARGET: Final = "../eight-local-frank-control.target"
EVIDENCE_DIR = pathlib.Path(
    "/etc/eight-local/private/control-update-evidence"
)
EVIDENCE_FILE = EVIDENCE_DIR / "latest-journal.log"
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
STOCK_FRANK: Final = "frank.service"
STOCK_CAPYBARA: Final = "capybara.service"
CONTROL_SERVICES: Final = (MQTT, FRANK, BRIDGE, WATCHDOG)
ALL_JOURNAL_UNITS: Final = (
    RUNTIME,
    HARDWARE,
    WATCHDOG,
    BRIDGE,
    FRANK,
    MQTT,
    ESTOP,
)

MAX_COMMAND_OUTPUT: Final = 16 * 1024
COMMAND_TIMEOUT_SECONDS: Final = 30.0
READY_TIMEOUT_SECONDS: Final = 30.0
STOP_TIMEOUT_SECONDS: Final = 30.0
JOURNAL_TIMEOUT_SECONDS: Final = 10.0
STOP_HELPER_TIMEOUT_SECONDS: Final = 60.0
VERIFY_IDLE_TIMEOUT_SECONDS: Final = 60.0
WATCHDOG_STATE_PATH = pathlib.Path(
    "/run/eight-local/frank-control-watchdog.json"
)

# archive basename -> (SHA-256, installed path, installed mode)
ARTIFACTS: Final = {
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
    "run_pod3_frank_control_service.py": (
        "2cab86824cf69622eb2a6bf425c2737aea50660fa8abab0c5c1ab116accc445e",
        APP / "run_pod3_frank_control_service.py",
        0o755,
    ),
    "pod3_frank_mqtt_platform.py": (
        "26406cb79cab62551bc76ecbf775a55a9c6eeaa3885cbff1e52c8927d3f14288",
        APP / "pod3_frank_mqtt_platform.py",
        0o755,
    ),
    "pod3_frank_mqtt_contract.py": (
        "8149a05e8044e191b188b6ade74442517b4c73254bd6d4ae801ed2f1c31f31ba",
        APP / "pod3_frank_mqtt_contract.py",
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
    "probe_pod3_frank_prime_once.py": (
        "a65d53fdc32df317816b72d13d3bc46c74ae5b0f3a57283f5f9a8a4c7e09370b",
        APP / "probe_pod3_frank_prime_once.py",
        0o755,
    ),
    "pod3_frank_watchdog_state.py": (
        "93e0303872f9b63539aff08411def0f7d19bab64f15abc842408d5443064f050",
        APP / "pod3_frank_watchdog_state.py",
        0o755,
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
    "stop_pod3_frank_control_once.py": (
        "ec2b22393d4f0a0986aa454398eac9047da6ee81f4da43177902f9e573868917",
        APP / "stop_pod3_frank_control_once.py",
        0o755,
    ),
}

# Every hash this update may replace: the version each artifact had at any
# reviewed state that could currently be installed.
BASELINES: Final = {
    APP / "pod3_frank_local_control.py": frozenset(
        {
            "cb634fa97d1d676f175d6ee9e968b4c1db742c20a1105ae976828b4c515ea07d",
            "03d984b5fd352e74dc2750c7de63db76c85ec21dca5de50a0ad9dbc28c899b9f",
            "72944987cdf279649854b99099e6037276cef2f623dd44bbe34ff0308df62dc2",
            "42daeae853125b4e7f8ca84b424334280b80e951d3f102417a6c80ace029069d",
            "a28219b84df8046d79511a14a4d5a12a0b10bcd9e09fe4567465ca74c07881f5",
            "8c1482e6cb787853276992baca3d1cb502a71ec0b8fba03639c4f070701bfcab",
        }
    ),
    APP / "pod3_frank_control_ipc.py": frozenset(
        {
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
            "9ec3599add0444e4f9b50fedc95df088f1ae5f44f09ebe757c368a5c9bd97a33",
            "54f20fc77b3247ae09c183f04e1b92c42e823c9dad5727128e82e39c00c85a16",
        }
    ),
    APP / "run_pod3_frank_control_service.py": frozenset(
        {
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
    APP / "probe_pod3_frank_autonomous_expiry_once.py": frozenset(
        {
            "af34d0d25ea1708f8efed2e869af1538b2286d018dbbfc7dc286ae83dde82bc7",
            "594cf87ababfc1fb62e11f073971ceaf4d20b0180ee3f40bf77e92f434cdf659",
        }
    ),
    UNIT_DIR / "eight-local-frank-bridge.service": frozenset(
        {"628fed92bc2525662fa27c16d2fda3ef5eccea2d3a0cf7bf25d2e6729695484a"}
    ),
    UNIT_DIR / "eight-local-frank.service": frozenset(
        {"572f02c423e3eb3c7cc3f8db801894f79955492bf14e99c22aab189c53770a83"}
    ),
    APP / "pod3_frank_watchdog_state.py": frozenset(
        {"4689b1d007d3d9dba64cad170cb31840415baf13b251ec257f8ff771eece30a8"}
    ),
    APP / "stop_pod3_frank_control_once.py": frozenset(
        {
            "549e2e77e5f7d0e9c9ecbf1db1345712ab7f17b819bf9b1d1415133515528d07",
            "4a3d922c47ff1c4b3c82d72855fce6c7a10d5e1ea5e6118cf947d8eed1002872",
        }
    ),
}

FAILURE_REASONS: Final = frozenset(
    {
        "none",
        "artifact-not-regular",
        "command-output-overflow",
        "evidence-failed",
        "final-stop-failed",
        "install-baseline-hash",
        "install-baseline-not-regular",
        "install-payload-hash",
        "install-readback-hash",
        "install-temp-present",
        "preflight-app-directory-unavailable",
        "preflight-boot-link-missing",
        "preflight-control-marker-missing",
        "preflight-estop-marker-missing",
        "preflight-not-root",
        "preflight-root-query-unavailable",
        "preflight-stock-capybara-active",
        "preflight-stock-capybara-unmasked",
        "preflight-stock-frank-active",
        "preflight-stock-frank-unmasked",
        "preflight-wrong-root",
        "restart-not-ready",
        "restart-reload-failed",
        "restart-start-failed",
        "stop-not-confirmed",
        "stop-unit-still-active",
        "systemctl-failed",
        "systemd-unit-state-unavailable",
        "unexpected-failure",
        "verify-not-idle",
        "wait-timeout",
    }
)


class UpdateError(RuntimeError):
    """One fixed update stage failed closed."""


def _run(
    argv,
    *,
    timeout: float,
    capture: bool = False,
    maximum_output: int = MAX_COMMAND_OUTPUT,
) -> subprocess.CompletedProcess:
    result = subprocess.run(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    if capture and (
        len(result.stdout) > maximum_output
        or len(result.stderr) > maximum_output
    ):
        raise UpdateError("command-output-overflow")
    return result


def _systemctl(*arguments, timeout: float = COMMAND_TIMEOUT_SECONDS) -> None:
    result = _run((SYSTEMCTL, *arguments), timeout=timeout)
    if result.returncode != 0:
        raise UpdateError("systemctl-failed")


def _unit_value(unit: str, key: str) -> str:
    result = _run(
        (SYSTEMCTL, "show", unit, "-p", key, "--value"),
        timeout=5.0,
        capture=True,
    )
    if result.returncode != 0:
        raise UpdateError("systemd-unit-state-unavailable")
    return result.stdout.decode("ascii", errors="strict").strip()


def _unit_state(unit: str) -> tuple[str, str]:
    return (
        _unit_value(unit, "ActiveState"),
        _unit_value(unit, "SubState"),
    )


def _wait_until(condition, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.5)
    if not condition():
        raise UpdateError("wait-timeout")


def _sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode):
            raise UpdateError("artifact-not-regular")
        while True:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                break
            digest.update(chunk)
    finally:
        os.close(descriptor)
    return digest.hexdigest()


def _preflight() -> None:
    if os.geteuid() != 0 or os.getegid() != 0:
        raise UpdateError("preflight-not-root")
    result = _run(
        (FINDMNT, "-n", "-o", "SOURCE", "/"),
        timeout=10.0,
        capture=True,
    )
    if result.returncode != 0:
        raise UpdateError("preflight-root-query-unavailable")
    if result.stdout.decode("ascii", "strict").strip() != EXPECTED_ROOT_SOURCE:
        raise UpdateError("preflight-wrong-root")
    for marker, reason in (
        (CONTROL_MARKER, "preflight-control-marker-missing"),
        (ESTOP_MARKER, "preflight-estop-marker-missing"),
    ):
        try:
            info = os.lstat(marker)
        except OSError as error:
            raise UpdateError(reason) from error
        if not stat.S_ISREG(info.st_mode):
            raise UpdateError(reason)
    if (
        not BOOT_LINK.is_symlink()
        or os.readlink(BOOT_LINK) != BOOT_LINK_TARGET
    ):
        raise UpdateError("preflight-boot-link-missing")
    for unit, unmasked, active in (
        (
            STOCK_FRANK,
            "preflight-stock-frank-unmasked",
            "preflight-stock-frank-active",
        ),
        (
            STOCK_CAPYBARA,
            "preflight-stock-capybara-unmasked",
            "preflight-stock-capybara-active",
        ),
    ):
        if _unit_value(unit, "LoadState") != "masked":
            raise UpdateError(unmasked)
        if _unit_value(unit, "ActiveState") == "active":
            raise UpdateError(active)
    try:
        info = os.lstat(APP)
    except OSError as error:
        raise UpdateError("preflight-app-directory-unavailable") from error
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0:
        raise UpdateError("preflight-app-directory-unavailable")


def _stop_stack() -> None:
    if _unit_state(BRIDGE) == ("active", "running"):
        result = _run(
            (
                "/usr/bin/python3",
                "-B",
                os.fspath(APP / "stop_pod3_frank_control_once.py"),
            ),
            timeout=STOP_HELPER_TIMEOUT_SECONDS,
        )
        if result.returncode != 0:
            raise UpdateError("stop-not-confirmed")
    _systemctl(
        "stop",
        *CONTROL_SERVICES,
        timeout=STOP_TIMEOUT_SECONDS,
    )
    for unit in CONTROL_SERVICES:
        if _unit_value(unit, "ActiveState") == "active":
            raise UpdateError("stop-unit-still-active")
    # Clear any failed-state residue (for example a boot-time restart-pair
    # race) so a later start is judged on its own merits.  Best effort:
    # reset-failed on units with nothing to reset is not an error here.
    _run(
        (SYSTEMCTL, "reset-failed", *CONTROL_SERVICES),
        timeout=COMMAND_TIMEOUT_SECONDS,
    )


def _install_artifacts() -> None:
    for basename, (expected_hash, destination, mode) in sorted(
        ARTIFACTS.items()
    ):
        source = PAYLOAD / basename
        if _sha256(source) != expected_hash:
            raise UpdateError("install-payload-hash")
        try:
            info = os.lstat(destination)
        except FileNotFoundError:
            info = None
        if info is not None:
            if not stat.S_ISREG(info.st_mode):
                raise UpdateError("install-baseline-not-regular")
            actual = _sha256(destination)
            allowed = set(BASELINES.get(destination, ()))
            allowed.add(expected_hash)
            if actual not in allowed:
                raise UpdateError("install-baseline-hash")
        temporary = destination.parent / (".{}.new".format(destination.name))
        if temporary.exists() or temporary.is_symlink():
            raise UpdateError("install-temp-present")
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
            | os.O_NOFOLLOW,
            mode,
        )
        try:
            data = source.read_bytes()
            offset = 0
            while offset < len(data):
                offset += os.write(descriptor, data[offset:])
            os.fchmod(descriptor, mode)
            os.fchown(descriptor, 0, 0)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        os.replace(temporary, destination)
        if _sha256(destination) != expected_hash:
            raise UpdateError("install-readback-hash")


def _restart_stack() -> None:
    result = _run((SYSTEMCTL, "daemon-reload"), timeout=COMMAND_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise UpdateError("restart-reload-failed")

    def ready() -> bool:
        return (
            _unit_state(WATCHDOG) == ("active", "running")
            and _unit_state(BRIDGE) == ("active", "running")
            and _unit_state(FRANK) == ("active", "running")
        )

    for attempt in (1, 2):
        _run(
            (SYSTEMCTL, "reset-failed", WATCHDOG, BRIDGE, FRANK),
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
        result = _run(
            (SYSTEMCTL, "start", WATCHDOG, BRIDGE, FRANK),
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
        if result.returncode == 0:
            break
        if attempt == 2:
            raise UpdateError("restart-start-failed")
        time.sleep(10.0)
    try:
        _wait_until(ready, READY_TIMEOUT_SECONDS)
    except UpdateError as error:
        raise UpdateError("restart-not-ready") from error


def _verify_idle() -> None:
    """Require one confirmed idle round-trip through the running service.

    The privileged service writes the watchdog record ``idle`` only after a
    confirmed fully inactive command-14 status, so observing it proves the
    installed stack completed a full native round-trip without any
    actuation being requested.
    """

    import json

    deadline = time.monotonic() + VERIFY_IDLE_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        try:
            raw = WATCHDOG_STATE_PATH.read_bytes()
            value = json.loads(raw.decode("ascii", errors="strict"))
            if value.get("state") == "idle":
                return
        except (OSError, ValueError):
            pass
        time.sleep(1.0)
    raise UpdateError("verify-not-idle")


def _collect_evidence(started_wall: str) -> bool:
    try:
        parent = EVIDENCE_DIR.parent
        info = os.lstat(parent)
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            return False
        EVIDENCE_DIR.mkdir(exist_ok=True)
        os.chown(EVIDENCE_DIR, 0, 0)
        os.chmod(EVIDENCE_DIR, 0o700)
        temporary = EVIDENCE_DIR / ".latest-journal.log.new"
        if temporary.exists() or temporary.is_symlink():
            return False
        arguments = [JOURNALCTL]
        for unit in ALL_JOURNAL_UNITS:
            arguments.extend(("-u", unit))
        arguments.extend(
            (
                "--since",
                started_wall,
                "-n",
                "300",
                "--no-pager",
                "--output=short-precise",
            )
        )
        result = _run(
            tuple(arguments),
            timeout=JOURNAL_TIMEOUT_SECONDS,
            capture=True,
            maximum_output=256 * 1024,
        )
        if result.returncode != 0 or result.stderr:
            return False
        temporary.write_bytes(result.stdout)
        os.chown(temporary, 0, 0)
        os.chmod(temporary, 0o600)
        os.replace(temporary, EVIDENCE_FILE)
        final = os.lstat(EVIDENCE_FILE)
        return (
            stat.S_IMODE(final.st_mode) == 0o600
            and final.st_uid == 0
            and final.st_gid == 0
        )
    except BaseException:
        return False


def _emit(summary: dict[str, str]) -> None:
    for key in sorted(summary):
        print(
            "FRANK_CONTROL_UPDATE_{}={}".format(
                key.upper().replace("-", "_"),
                summary[key],
            )
        )


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] != EXECUTE_TOKEN:
        print(
            "FRANK_CONTROL_UPDATE_ERROR=execution-token-required",
            file=sys.stderr,
        )
        return 64
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    started_wall = time.strftime("%Y-%m-%d %H:%M:%S")
    summary = {
        "evidence": "not-run",
        "failure": "none",
        "final-stop": "not-run",
        "install": "not-run",
        "last-stage": "preflight",
        "preflight": "not-run",
        "verify": "not-run",
        "recovery": "power-off-required",
        "restart": "not-run",
        "status": "failed",
        "stop": "not-run",
    }
    stack_started = False
    try:
        _preflight()
        summary["preflight"] = "pass"
        summary["last-stage"] = "stop"
        _stop_stack()
        summary["stop"] = "pass"
        summary["last-stage"] = "install"
        _install_artifacts()
        summary["install"] = "pass"
        summary["last-stage"] = "restart"
        _restart_stack()
        stack_started = True
        summary["restart"] = "pass"
        summary["last-stage"] = "verify"
        _verify_idle()
        summary["verify"] = "pass"
        summary["last-stage"] = "pass"
        summary["status"] = "pass"
    except UpdateError as error:
        summary["failure"] = str(error)
    except BaseException:
        summary["failure"] = "unexpected-failure"
    finally:
        if stack_started or summary["stop"] == "pass":
            try:
                _stop_stack()
                summary["final-stop"] = "pass"
            except BaseException:
                summary["final-stop"] = "failed"
                summary["status"] = "failed"
                if summary["failure"] == "none":
                    summary["failure"] = "final-stop-failed"
            summary["evidence"] = (
                "retained-bounded"
                if _collect_evidence(started_wall)
                else "failed"
            )
            if summary["evidence"] == "failed":
                summary["status"] = "failed"
                if summary["failure"] == "none":
                    summary["failure"] = "evidence-failed"
        _emit(summary)
    return 0 if summary["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
