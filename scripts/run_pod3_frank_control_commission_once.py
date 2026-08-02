#!/usr/bin/env python3
"""Stage and run one reviewed Frank control commissioning transaction.

The host wrapper owns the fixed SSH boundary, exact reviewed source tree,
protected Home Assistant broker inputs, remote staging lifetime, transaction
deadline, and exact fixed-output success gate.  It accepts no deployment
value from argv.  Broker values are read only from two fixed local files and
are never printed or placed in the remote command line.

This source grants no live authority.  Its exact token is accepted only after
fresh owner authorization for the single combined powered session.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import ipaddress
import json
import os
import pathlib
import re
import shlex
import stat
import subprocess
import sys
import tarfile
from types import ModuleType
from typing import Dict, Final, Mapping, Sequence, Tuple


EXECUTE_TOKEN: Final = "--execute-one-reviewed-frank-control-commission"

REPOSITORY_ROOT: Final = pathlib.Path(__file__).resolve().parents[1]
SSH_BOUNDARY_SOURCE: Final = (
    REPOSITORY_ROOT / "scripts/run_pod3_frank_installed_command14_once.py"
)
SSH_BOUNDARY_SOURCE_SHA256: Final = (
    "dd969c8578f24f4402c6784195b18edd5d503bfe7c4563077df72e90fc7b3e81"
)
TRANSACTION_SOURCE: Final = (
    REPOSITORY_ROOT / "scripts/commission_pod3_frank_control_once.py"
)
TRANSACTION_SHA256: Final = (
    "a482501ca583586924571d064e1fcdb2db56c8b71435c7c74ac6e03f6518fbae"
)
LOCAL_DEPLOYMENT_DIR: Final = pathlib.Path(
    "/home/ubuntu/Downloads/pod3-mqtt-control"
)
LOCAL_CONFIG_NAME: Final = "config.json"
LOCAL_CREDENTIALS_NAME: Final = "credentials.json"
EXPECTED_LOCAL_UID: Final = 1000
EXPECTED_LOCAL_GID: Final = 1000
EXPECTED_BROKER_USERNAME: Final = "eight-local-pod3"

REMOTE_STAGE: Final = "/run/eight-local-control-stage"
REMOTE_PAYLOAD: Final = REMOTE_STAGE + "/payload"
REMOTE_TRANSACTION: Final = "/run/eight-local-control-commission-once.py"
TRANSACTION_MEMBER: Final = "commission-pod3-frank-control-once.py"
CONFIG_MEMBER: Final = "mqtt-config.json"
CREDENTIALS_MEMBER: Final = "mqtt-credentials.json"

MAX_SOURCE_BYTES: Final = 256 * 1024
MAX_ARCHIVE_BYTES: Final = 2 * 1024 * 1024
MAX_REMOTE_OUTPUT_BYTES: Final = 32 * 1024
REMOTE_TRANSACTION_TIMEOUT_SECONDS: Final = 600
REMOTE_KILL_AFTER_SECONDS: Final = 120
SSH_TIMEOUT_SECONDS: Final = 750.0

ALLOWLISTED_REMOTE_LINE: Final = re.compile(
    rb"FRANK_CONTROL_COMMISSION_[A-Z0-9_]+=[a-z0-9-]+\n"
)
REMOTE_VALUE_ALLOWLIST: Final[Mapping[bytes, frozenset[bytes]]] = {
    b"ACCOUNT": frozenset({b"not-run", b"pass"}),
    b"BOOT_ENABLE": frozenset({b"not-run", b"pass"}),
    b"BROKER_PROBE": frozenset({b"not-run", b"pass"}),
    b"CLEANUP": frozenset({b"failed", b"pass"}),
    b"ESTOP_ALIVE": frozenset({b"not-run", b"pass"}),
    b"ESTOP_DEAD": frozenset({b"not-run", b"pass"}),
    b"EVIDENCE": frozenset(
        {b"failed", b"not-run", b"retained-bounded"}
    ),
    b"EXPIRY": frozenset({b"not-run", b"pass"}),
    b"FAILURE": frozenset(
        {
            b"account-failed",
            b"boot-enable-failed",
            b"broker-probe-failed",
            b"estop-failed",
            b"expiry-failed",
            b"expiry-countdown-increased",
            b"expiry-countdown-increased-stop-unconfirmed",
            b"expiry-expiry-not-observed",
            b"expiry-expiry-not-observed-stop-unconfirmed",
            b"expiry-initial-ipc-failed",
            b"expiry-initial-ipc-failed-stop-unconfirmed",
            b"expiry-initial-not-safe",
            b"expiry-initial-not-safe-stop-unconfirmed",
            b"expiry-ipc-failed",
            b"expiry-ipc-failed-stop-unconfirmed",
            b"expiry-lease-not-confirmed",
            b"expiry-lease-not-confirmed-stop-unconfirmed",
            b"expiry-poll-ipc-failed",
            b"expiry-poll-ipc-failed-stop-unconfirmed",
            b"expiry-set-ipc-closed",
            b"expiry-set-ipc-closed-stop-unconfirmed",
            b"expiry-set-ipc-failed",
            b"expiry-set-ipc-failed-stop-unconfirmed",
            b"expiry-set-ipc-timeout",
            b"expiry-set-ipc-timeout-stop-unconfirmed",
            b"expiry-set-native-confirm-closed",
            b"expiry-set-native-confirm-closed-stop-unconfirmed",
            b"expiry-set-native-confirm-io",
            b"expiry-set-native-confirm-io-stop-unconfirmed",
            b"expiry-set-native-confirm-mismatch-both",
            b"expiry-set-native-confirm-mismatch-both-stop-unconfirmed",
            b"expiry-set-native-confirm-mismatch-duration",
            b"expiry-set-native-confirm-mismatch-duration-stop-unconfirmed",
            b"expiry-set-native-confirm-mismatch-level",
            b"expiry-set-native-confirm-mismatch-level-stop-unconfirmed",
            b"expiry-set-native-confirm-protocol",
            b"expiry-set-native-confirm-protocol-stop-unconfirmed",
            b"expiry-set-native-confirm-timeout",
            b"expiry-set-native-confirm-timeout-stop-unconfirmed",
            b"expiry-set-native-duration-zero-closed",
            b"expiry-set-native-duration-zero-closed-stop-unconfirmed",
            b"expiry-set-native-duration-zero-io",
            b"expiry-set-native-duration-zero-io-stop-unconfirmed",
            b"expiry-set-native-duration-zero-protocol",
            b"expiry-set-native-duration-zero-protocol-stop-unconfirmed",
            b"expiry-set-native-duration-zero-timeout",
            b"expiry-set-native-duration-zero-timeout-stop-unconfirmed",
            b"expiry-set-native-failed",
            b"expiry-set-native-failed-stop-unconfirmed",
            b"expiry-set-native-lease-closed",
            b"expiry-set-native-lease-closed-stop-unconfirmed",
            b"expiry-set-native-lease-io",
            b"expiry-set-native-lease-io-stop-unconfirmed",
            b"expiry-set-native-lease-protocol",
            b"expiry-set-native-lease-protocol-stop-unconfirmed",
            b"expiry-set-native-lease-timeout",
            b"expiry-set-native-lease-timeout-stop-unconfirmed",
            b"expiry-set-native-level-closed",
            b"expiry-set-native-level-closed-stop-unconfirmed",
            b"expiry-set-native-level-io",
            b"expiry-set-native-level-io-stop-unconfirmed",
            b"expiry-set-native-level-protocol",
            b"expiry-set-native-level-protocol-stop-unconfirmed",
            b"expiry-set-native-level-timeout",
            b"expiry-set-native-level-timeout-stop-unconfirmed",
            b"expiry-set-native-recovery-failed",
            b"expiry-set-native-recovery-failed-stop-unconfirmed",
            b"expiry-status-became-unsafe",
            b"expiry-status-became-unsafe-stop-unconfirmed",
            b"finalization-failed",
            b"initial-start-failed",
            b"initial-start-base-ready",
            b"initial-start-base-start",
            b"initial-start-bridge-start",
            b"initial-start-daemon-reload",
            b"initial-start-frank-start",
            b"initial-start-reset-failed",
            b"initial-start-stack-ready",
            b"initial-start-watchdog-start",
            b"install-failed",
            b"markers-failed",
            b"mqtt-start-failed",
            b"none",
            b"preflight-app-directory-unavailable",
            b"preflight-app-directory-unsafe",
            b"preflight-boot-link-present",
            b"preflight-control-marker-present",
            b"preflight-custom-bridge-active",
            b"preflight-custom-frank-active",
            b"preflight-custom-hardware-active",
            b"preflight-custom-runtime-active",
            b"preflight-estop-marker-present",
            b"preflight-etc-directory-unavailable",
            b"preflight-etc-directory-unsafe",
            b"preflight-failed",
            b"preflight-not-root",
            b"preflight-p3-mounted",
            b"preflight-payload-directory-unavailable",
            b"preflight-payload-directory-unsafe",
            b"preflight-platform-query-unexpected",
            b"preflight-private-directory-unavailable",
            b"preflight-private-directory-unsafe",
            b"preflight-read-only-marker-present",
            b"preflight-root-query-unavailable",
            b"preflight-stage-directory-unavailable",
            b"preflight-stage-directory-unsafe",
            b"preflight-state-directory-unavailable",
            b"preflight-state-directory-unsafe",
            b"preflight-stock-capybara-active",
            b"preflight-stock-capybara-unmasked",
            b"preflight-stock-frank-active",
            b"preflight-stock-frank-unmasked",
            b"preflight-systemd-unit-state-unavailable",
            b"preflight-unit-directory-unavailable",
            b"preflight-unit-directory-unsafe",
            b"preflight-unexpected-hardware-owner",
            b"preflight-wrong-root",
            b"read-only-preflight-failed",
            b"restart-recovery-failed",
        }
    ),
    b"INSTALL": frozenset({b"not-run", b"pass"}),
    b"LAST_STAGE": frozenset(
        {
            b"account",
            b"boot-enable",
            b"broker-probe",
            b"estop",
            b"expiry",
            b"initial-start",
            b"install",
            b"markers",
            b"mqtt-start",
            b"pass",
            b"preflight",
            b"read-only-preflight",
            b"restart-recovery",
        }
    ),
    b"MQTT_START": frozenset({b"not-run", b"pass"}),
    b"READ_ONLY_PREFLIGHT": frozenset(
        {b"not-run", b"pass", b"resumed-pass"}
    ),
    b"RECOVERY": frozenset({b"power-off-required"}),
    b"RESTART_RECOVERY": frozenset({b"not-run", b"pass"}),
    b"START_LIMIT": frozenset({b"not-run", b"pass"}),
    b"STATUS": frozenset({b"failed", b"pass"}),
    b"STOP": frozenset({b"failed", b"not-run", b"pass"}),
    b"WATCHDOG_DISPATCH": frozenset({b"not-run", b"pass"}),
    b"STAGE_CLEANUP": frozenset({b"failed", b"pass"}),
}


class FrankControlCommissionHostError(RuntimeError):
    """The fixed host transaction could not proceed safely."""


def _same_read(before: os.stat_result, after: os.stat_result) -> bool:
    return (
        before.st_dev == after.st_dev
        and before.st_ino == after.st_ino
        and before.st_size == after.st_size
        and before.st_mtime_ns == after.st_mtime_ns
        and stat.S_IFMT(before.st_mode) == stat.S_IFMT(after.st_mode)
    )


def _read_direct_file(path: pathlib.Path, *, maximum: int) -> bytes:
    descriptor = None
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        before = os.fstat(descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_size <= 0
            or before.st_size > maximum
        ):
            raise FrankControlCommissionHostError(
                "unsafe source metadata"
            )
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                raise FrankControlCommissionHostError(
                    "source was truncated"
                )
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(descriptor)
    except OSError as error:
        raise FrankControlCommissionHostError(
            "source open failed"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not _same_read(before, after):
        raise FrankControlCommissionHostError(
            "source changed while read"
        )
    return data


def _load_reviewed_ssh_boundary() -> ModuleType:
    source = _read_direct_file(
        SSH_BOUNDARY_SOURCE,
        maximum=MAX_SOURCE_BYTES,
    )
    if hashlib.sha256(source).hexdigest() != SSH_BOUNDARY_SOURCE_SHA256:
        raise FrankControlCommissionHostError(
            "SSH boundary source hash mismatch"
        )
    spec = importlib.util.spec_from_file_location(
        "_reviewed_command14_ssh_boundary",
        SSH_BOUNDARY_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise FrankControlCommissionHostError(
            "SSH boundary source could not be loaded"
        )
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except BaseException as error:
        raise FrankControlCommissionHostError(
            "SSH boundary source import failed"
        ) from error
    if (
        getattr(module, "SSH_EXECUTABLE", None) != "/usr/bin/ssh"
        or getattr(module, "SSH_ADD_EXECUTABLE", None) != "/usr/bin/ssh-add"
    ):
        raise FrankControlCommissionHostError(
            "SSH boundary constants mismatch"
        )
    return module


def _require_ssh_trust(ssh_boundary: ModuleType) -> None:
    try:
        ssh_boundary._require_external_pin(
            ssh_boundary.KNOWN_HOSTS,
            ssh_boundary.KNOWN_HOSTS_SHA256,
        )
        public_key = ssh_boundary._require_external_pin(
            ssh_boundary.OWNER_PUBLIC_KEY,
            ssh_boundary.OWNER_PUBLIC_KEY_SHA256,
        )
        ssh_boundary._require_owner_agent_key(public_key)
    except Exception as error:
        raise FrankControlCommissionHostError(
            "SSH trust preflight failed"
        ) from error


def _load_reviewed_transaction() -> tuple[bytes, ModuleType]:
    source = _read_direct_file(
        TRANSACTION_SOURCE,
        maximum=MAX_SOURCE_BYTES,
    )
    if hashlib.sha256(source).hexdigest() != TRANSACTION_SHA256:
        raise FrankControlCommissionHostError(
            "transaction source hash mismatch"
        )
    spec = importlib.util.spec_from_file_location(
        "_reviewed_frank_control_commission",
        TRANSACTION_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise FrankControlCommissionHostError(
            "transaction source could not be loaded"
        )
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except BaseException as error:
        raise FrankControlCommissionHostError(
            "transaction source import failed"
        ) from error
    if (
        getattr(module, "EXECUTE_TOKEN", None) != EXECUTE_TOKEN
        or getattr(module, "TRANSACTION_PATH", None)
        != pathlib.Path(REMOTE_TRANSACTION)
    ):
        raise FrankControlCommissionHostError(
            "transaction boundary mismatch"
        )
    return source, module


def _repository_source(basename: str) -> pathlib.Path:
    if basename.endswith((".service", ".target")):
        return REPOSITORY_ROOT / "systemd" / basename
    if basename.endswith(".conf"):
        return REPOSITORY_ROOT / "sysusers.d" / basename
    return REPOSITORY_ROOT / "scripts" / basename


def _load_reviewed_payload(
    module: ModuleType,
) -> Dict[str, bytes]:
    artifacts = getattr(module, "ARTIFACTS", None)
    if type(artifacts) is not dict or len(artifacts) != 31:
        raise FrankControlCommissionHostError(
            "payload inventory mismatch"
        )
    loaded = {}
    for basename, value in artifacts.items():
        if (
            type(basename) is not str
            or pathlib.PurePosixPath(basename).name != basename
            or type(value) is not tuple
            or len(value) != 3
        ):
            raise FrankControlCommissionHostError(
                "payload inventory invalid"
            )
        expected_hash, _destination, mode = value
        if (
            type(expected_hash) is not str
            or re.fullmatch(r"[0-9a-f]{64}", expected_hash) is None
            or mode not in {0o644, 0o755}
        ):
            raise FrankControlCommissionHostError(
                "payload pin invalid"
            )
        data = _read_direct_file(
            _repository_source(basename),
            maximum=MAX_SOURCE_BYTES,
        )
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise FrankControlCommissionHostError(
                "payload hash mismatch"
            )
        loaded[basename] = data
    return loaded


def _require_deployment_parent_chain() -> None:
    expected = (
        (pathlib.Path("/home"), 0, 0),
        (pathlib.Path("/home/ubuntu"), EXPECTED_LOCAL_UID, EXPECTED_LOCAL_GID),
        (
            pathlib.Path("/home/ubuntu/Downloads"),
            EXPECTED_LOCAL_UID,
            EXPECTED_LOCAL_GID,
        ),
    )
    for path, uid, gid in expected:
        try:
            info = os.lstat(path)
        except OSError as error:
            raise FrankControlCommissionHostError(
                "deployment parent chain unavailable"
            ) from error
        if (
            not stat.S_ISDIR(info.st_mode)
            or stat.S_ISLNK(info.st_mode)
            or info.st_uid != uid
            or info.st_gid != gid
            or stat.S_IMODE(info.st_mode) & 0o022
        ):
            raise FrankControlCommissionHostError(
                "deployment parent chain mismatch"
            )


def _read_deployment_inputs() -> tuple[bytes, bytes]:
    _require_deployment_parent_chain()
    try:
        directory = os.open(
            LOCAL_DEPLOYMENT_DIR,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_DIRECTORY,
        )
    except OSError as error:
        raise FrankControlCommissionHostError(
            "deployment directory unavailable"
        ) from error
    try:
        info = os.fstat(directory)
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != EXPECTED_LOCAL_UID
            or info.st_gid != EXPECTED_LOCAL_GID
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            raise FrankControlCommissionHostError(
                "deployment directory metadata mismatch"
            )
        values = []
        for name in (LOCAL_CONFIG_NAME, LOCAL_CREDENTIALS_NAME):
            descriptor = os.open(
                name,
                os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
                dir_fd=directory,
            )
            try:
                opened = os.fstat(descriptor)
                if (
                    not stat.S_ISREG(opened.st_mode)
                    or opened.st_uid != EXPECTED_LOCAL_UID
                    or opened.st_gid != EXPECTED_LOCAL_GID
                    or stat.S_IMODE(opened.st_mode) != 0o600
                    or not 1 <= opened.st_size <= 4096
                ):
                    raise FrankControlCommissionHostError(
                        "deployment file metadata mismatch"
                    )
                data = os.read(descriptor, opened.st_size + 1)
                final = os.fstat(descriptor)
                if (
                    len(data) != opened.st_size
                    or not _same_read(opened, final)
                ):
                    raise FrankControlCommissionHostError(
                        "deployment file changed while read"
                    )
                values.append(data)
            finally:
                os.close(descriptor)
    except OSError as error:
        raise FrankControlCommissionHostError(
            "deployment file unavailable"
        ) from error
    finally:
        os.close(directory)
    config, credentials = values
    _validate_deployment_json(config, credentials)
    return config, credentials


def _strict_json(raw: bytes, expected: frozenset[str]) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    try:
        value = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=unique,
        )
    except (UnicodeError, ValueError) as error:
        raise FrankControlCommissionHostError(
            "deployment JSON invalid"
        ) from error
    if type(value) is not dict or set(value) != expected:
        raise FrankControlCommissionHostError(
            "deployment JSON keys mismatch"
        )
    canonical = (
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        + b"\n"
    )
    if raw != canonical:
        raise FrankControlCommissionHostError(
            "deployment JSON is not canonical"
        )
    return value


def _validate_deployment_json(config_raw: bytes, credentials_raw: bytes) -> None:
    config = _strict_json(
        config_raw,
        frozenset({"broker_host", "broker_port"}),
    )
    credentials = _strict_json(
        credentials_raw,
        frozenset({"password", "username"}),
    )
    if (
        type(config["broker_host"]) is not str
        or type(config["broker_port"]) is not int
        or config["broker_port"] != 1883
    ):
        raise FrankControlCommissionHostError(
            "broker endpoint invalid"
        )
    try:
        address = ipaddress.ip_address(config["broker_host"])
    except ValueError as error:
        raise FrankControlCommissionHostError(
            "broker endpoint invalid"
        ) from error
    private_networks = (
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
    )
    if (
        address.version != 4
        or str(address) != config["broker_host"]
        or not any(address in network for network in private_networks)
    ):
        raise FrankControlCommissionHostError(
            "broker endpoint invalid"
        )
    username = credentials["username"]
    password = credentials["password"]
    if (
        type(username) is not str
        or username != EXPECTED_BROKER_USERNAME
        or type(password) is not str
        or not 20 <= len(password) <= 128
        or not 20 <= len(password.encode("utf-8")) <= 256
        or "\x00" in password
        or "\n" in password
        or "\r" in password
    ):
        raise FrankControlCommissionHostError(
            "broker credentials invalid"
        )


def _build_archive(
    transaction: bytes,
    payload: Mapping[str, bytes],
    config: bytes,
    credentials: bytes,
) -> bytes:
    if len(payload) != 31:
        raise FrankControlCommissionHostError(
            "archive inventory mismatch"
        )
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.USTAR_FORMAT,
    ) as archive:
        directory = tarfile.TarInfo("payload")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o700
        directory.uid = 0
        directory.gid = 0
        directory.uname = "root"
        directory.gname = "root"
        directory.mtime = 0
        archive.addfile(directory)
        members = (
            (TRANSACTION_MEMBER, transaction),
            *((("payload/" + name), data) for name, data in payload.items()),
            ("payload/" + CONFIG_MEMBER, config),
            ("payload/" + CREDENTIALS_MEMBER, credentials),
        )
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o600
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
    result = buffer.getvalue()
    if len(result) > MAX_ARCHIVE_BYTES:
        raise FrankControlCommissionHostError(
            "archive is oversized"
        )
    return result


def _bootstrap_source(
    *,
    payload_names: Sequence[str],
    transaction_hash: str = TRANSACTION_SHA256,
    stage_root: str = REMOTE_STAGE,
    transaction_path: str = REMOTE_TRANSACTION,
    expected_uid: int = 0,
    expected_gid: int = 0,
    transaction_timeout_seconds: int = (
        REMOTE_TRANSACTION_TIMEOUT_SECONDS
    ),
    kill_after_seconds: int = REMOTE_KILL_AFTER_SECONDS,
) -> str:
    names = tuple(payload_names)
    if (
        len(names) != 33
        or len(set(names)) != 33
        or CONFIG_MEMBER not in names
        or CREDENTIALS_MEMBER not in names
        or any(pathlib.PurePosixPath(name).name != name for name in names)
    ):
        raise FrankControlCommissionHostError(
            "bootstrap inventory mismatch"
        )
    remove_payload = "\n".join(
        '        remove_file "$PAYLOAD/{}"'.format(name)
        for name in names
    )
    metadata = "\n".join(
        (
            '[ ! -L "$PAYLOAD/{name}" ]\n'
            "[ \"$(stat -c '%a:%u:%g:%F' \"$PAYLOAD/{name}\")\" = "
            '"600:{uid}:{gid}:regular file" ]'
        ).format(
            name=name,
            uid=expected_uid,
            gid=expected_gid,
        )
        for name in names
    )
    return """set -eu
exec 3>&1 4>&2
exec >/dev/null 2>&1
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL
STAGE={stage}
PAYLOAD="$STAGE/payload"
TRANSACTION={transaction}
STAGE_OWNED=0
TRANSACTION_OWNED=0
CLEANUP_FAILED=0
REMOTE_COMMAND_PID=

remove_file() {{
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ ! -f "$path" ] || [ -L "$path" ]; then
            CLEANUP_FAILED=1
            return
        fi
        unlink "$path" || CLEANUP_FAILED=1
    fi
}}

terminate_remote_command() {{
    if [ -n "$REMOTE_COMMAND_PID" ]; then
        kill -TERM "$REMOTE_COMMAND_PID" 2>/dev/null || true
        wait "$REMOTE_COMMAND_PID" 2>/dev/null || true
        REMOTE_COMMAND_PID=
    fi
}}

stage_cleanup() {{
    original_status=$?
    trap - EXIT HUP INT TERM
    set +e
    terminate_remote_command
    if [ "$TRANSACTION_OWNED" -eq 1 ]; then
        remove_file "$TRANSACTION"
    fi
    if [ "$STAGE_OWNED" -eq 1 ]; then
{remove_payload}
        rmdir "$PAYLOAD" || CLEANUP_FAILED=1
        remove_file "$STAGE/{transaction_member}"
        rmdir "$STAGE" || CLEANUP_FAILED=1
    fi
    if [ "$CLEANUP_FAILED" -ne 0 ]; then
        printf 'FRANK_CONTROL_COMMISSION_STAGE_CLEANUP=failed\\n' >&4
        exit 1
    fi
    printf 'FRANK_CONTROL_COMMISSION_STAGE_CLEANUP=pass\\n' >&3
    exit "$original_status"
}}

on_hup() {{
    trap - HUP
    terminate_remote_command
    exit 129
}}

on_int() {{
    trap - INT
    terminate_remote_command
    exit 130
}}

on_term() {{
    trap - TERM
    terminate_remote_command
    exit 143
}}

trap stage_cleanup EXIT
trap on_hup HUP
trap on_int INT
trap on_term TERM
[ ! -e "$STAGE" ] && [ ! -L "$STAGE" ]
[ ! -e "$TRANSACTION" ] && [ ! -L "$TRANSACTION" ]
install -d -o {uid} -g {gid} -m 0700 "$STAGE"
STAGE_OWNED=1
[ "$(stat -c '%a:%u:%g:%F' "$STAGE")" = "700:{uid}:{gid}:directory" ]
tar -xf - -C "$STAGE"
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 -type f | wc -l)" -eq 1 ]
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 -type d | wc -l)" -eq 1 ]
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 ! -type f ! -type d | wc -l)" -eq 0 ]
[ "$(find "$PAYLOAD" -mindepth 1 -maxdepth 1 -type f | wc -l)" -eq 33 ]
[ "$(find "$PAYLOAD" -mindepth 1 -maxdepth 1 ! -type f | wc -l)" -eq 0 ]
[ "$(stat -c '%a:%u:%g:%F' "$PAYLOAD")" = "700:{uid}:{gid}:directory" ]
[ ! -L "$STAGE/{transaction_member}" ]
[ "$(stat -c '%a:%u:%g:%F' "$STAGE/{transaction_member}")" = \
"600:{uid}:{gid}:regular file" ]
{metadata}
echo "{transaction_hash}  $STAGE/{transaction_member}" | sha256sum -c - \
    >/dev/null
install -o {uid} -g {gid} -m 0700 \
    "$STAGE/{transaction_member}" "$TRANSACTION"
TRANSACTION_OWNED=1
[ ! -L "$TRANSACTION" ]
[ "$(stat -c '%a:%u:%g:%F' "$TRANSACTION")" = \
"700:{uid}:{gid}:regular file" ]
echo "{transaction_hash}  $TRANSACTION" | sha256sum -c - >/dev/null
timeout -k {kill_after} {transaction_timeout} \
    /usr/bin/python3 -B "$TRANSACTION" {token} >&3 2>&4 &
REMOTE_COMMAND_PID=$!
remote_status=0
wait "$REMOTE_COMMAND_PID" || remote_status=$?
REMOTE_COMMAND_PID=
[ "$remote_status" -eq 0 ] || exit "$remote_status"
""".format(
        stage=shlex.quote(stage_root),
        transaction=shlex.quote(transaction_path),
        uid=expected_uid,
        gid=expected_gid,
        remove_payload=remove_payload,
        transaction_member=TRANSACTION_MEMBER,
        metadata=metadata,
        transaction_hash=transaction_hash,
        kill_after=kill_after_seconds,
        transaction_timeout=transaction_timeout_seconds,
        token=shlex.quote(EXECUTE_TOKEN),
    )


def _ssh_argv(
    bootstrap: str,
    ssh_boundary: ModuleType,
) -> Tuple[str, ...]:
    return (
        ssh_boundary.SSH_EXECUTABLE,
        *ssh_boundary.SSH_OPTIONS,
        ssh_boundary.SSH_DESTINATION,
        "sudo -n /bin/sh -c {}".format(shlex.quote(bootstrap)),
    )


def _remote_output_is_allowlisted(data: bytes) -> bool:
    if not data:
        return True
    if len(data) > MAX_REMOTE_OUTPUT_BYTES or not data.endswith(b"\n"):
        return False
    prefix = b"FRANK_CONTROL_COMMISSION_"
    for line in data.splitlines():
        if ALLOWLISTED_REMOTE_LINE.fullmatch(line + b"\n") is None:
            return False
        key, value = line[len(prefix):].split(b"=", 1)
        if (
            key not in REMOTE_VALUE_ALLOWLIST
            or value not in REMOTE_VALUE_ALLOWLIST[key]
        ):
            return False
    return True


def _run_once(
    archive: bytes,
    payload_names: Sequence[str],
    ssh_boundary: ModuleType,
) -> subprocess.CompletedProcess:
    bootstrap = _bootstrap_source(payload_names=payload_names)
    syntax = subprocess.run(
        ["/bin/sh", "-n"],
        input=bootstrap.encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if syntax.returncode != 0:
        raise FrankControlCommissionHostError(
            "remote staging syntax failed"
        )
    try:
        result = subprocess.run(
            _ssh_argv(bootstrap, ssh_boundary),
            input=archive,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=SSH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise FrankControlCommissionHostError(
            "remote staging deadline expired"
        ) from error
    except OSError as error:
        raise FrankControlCommissionHostError(
            "SSH process failed to start"
        ) from error
    if not (
        _remote_output_is_allowlisted(result.stdout)
        and _remote_output_is_allowlisted(result.stderr)
    ):
        raise FrankControlCommissionHostError(
            "remote output was not allowlisted"
        )
    return result


def _emit_remote(result: subprocess.CompletedProcess) -> None:
    sys.stdout.buffer.write(result.stdout)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(result.stderr)
    sys.stderr.buffer.flush()


def _has_exact_success(result: subprocess.CompletedProcess) -> bool:
    expected = (
        b"FRANK_CONTROL_COMMISSION_ACCOUNT=pass\n",
        b"FRANK_CONTROL_COMMISSION_BOOT_ENABLE=pass\n",
        b"FRANK_CONTROL_COMMISSION_BROKER_PROBE=pass\n",
        b"FRANK_CONTROL_COMMISSION_CLEANUP=pass\n",
        b"FRANK_CONTROL_COMMISSION_ESTOP_ALIVE=pass\n",
        b"FRANK_CONTROL_COMMISSION_ESTOP_DEAD=pass\n",
        b"FRANK_CONTROL_COMMISSION_EVIDENCE=retained-bounded\n",
        b"FRANK_CONTROL_COMMISSION_EXPIRY=pass\n",
        b"FRANK_CONTROL_COMMISSION_FAILURE=none\n",
        b"FRANK_CONTROL_COMMISSION_INSTALL=pass\n",
        b"FRANK_CONTROL_COMMISSION_LAST_STAGE=pass\n",
        b"FRANK_CONTROL_COMMISSION_MQTT_START=pass\n",
        b"FRANK_CONTROL_COMMISSION_READ_ONLY_PREFLIGHT=pass\n",
        b"FRANK_CONTROL_COMMISSION_RECOVERY=power-off-required\n",
        b"FRANK_CONTROL_COMMISSION_RESTART_RECOVERY=pass\n",
        b"FRANK_CONTROL_COMMISSION_START_LIMIT=pass\n",
        b"FRANK_CONTROL_COMMISSION_STATUS=pass\n",
        b"FRANK_CONTROL_COMMISSION_STOP=pass\n",
        b"FRANK_CONTROL_COMMISSION_WATCHDOG_DISPATCH=pass\n",
        b"FRANK_CONTROL_COMMISSION_STAGE_CLEANUP=pass\n",
    )
    lines = tuple(
        line + b"\n"
        for line in (result.stdout + result.stderr).splitlines()
    )
    lines = tuple(
        (
            b"FRANK_CONTROL_COMMISSION_READ_ONLY_PREFLIGHT=pass\n"
            if line
            == b"FRANK_CONTROL_COMMISSION_READ_ONLY_PREFLIGHT=resumed-pass\n"
            else line
        )
        for line in lines
    )
    return result.returncode == 0 and sorted(lines) == sorted(expected)


def _host_failure(reason: str, *, power_off: bool) -> int:
    print("FRANK_CONTROL_COMMISSION_HOST_STATUS=failed", file=sys.stderr)
    print(
        "FRANK_CONTROL_COMMISSION_HOST_REASON={}".format(reason),
        file=sys.stderr,
    )
    print(
        "FRANK_CONTROL_COMMISSION_HOST_RECOVERY={}".format(
            "power-off-required"
            if power_off
            else "not-required-preactivation"
        ),
        file=sys.stderr,
    )
    return 1


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        return _host_failure(
            "invalid-arguments",
            power_off=False,
        ) + 63
    try:
        if (
            os.getuid() != 0
            or os.geteuid() != 0
            or os.getgid() != 0
            or os.getegid() != 0
        ):
            raise FrankControlCommissionHostError(
                "host runner is not root"
            )
        ssh_boundary = _load_reviewed_ssh_boundary()
        _require_ssh_trust(ssh_boundary)
        transaction, module = _load_reviewed_transaction()
        payload = _load_reviewed_payload(module)
        config, credentials = _read_deployment_inputs()
        archive = _build_archive(
            transaction,
            payload,
            config,
            credentials,
        )
    except FrankControlCommissionHostError:
        return _host_failure(
            "local-preflight-failed",
            power_off=False,
        )
    payload_names = (*payload, CONFIG_MEMBER, CREDENTIALS_MEMBER)
    try:
        result = _run_once(archive, payload_names, ssh_boundary)
    except FrankControlCommissionHostError:
        return _host_failure(
            "remote-transaction-uncertain",
            power_off=True,
        )
    _emit_remote(result)
    if not _has_exact_success(result):
        return _host_failure(
            "remote-transaction-failed",
            power_off=True,
        )
    print("FRANK_CONTROL_COMMISSION_HOST_STATUS=pass")
    print(
        "FRANK_CONTROL_COMMISSION_HOST_RECOVERY=power-off-required"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
