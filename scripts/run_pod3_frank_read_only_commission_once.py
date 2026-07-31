#!/usr/bin/env python3
"""Install and run one attended command-14-only Frank commissioning.

The fixed transaction installs six reviewed scripts and four reviewed
installation-disabled systemd units. The Frozen-reset helper is staged but
never invoked. The bridge can issue only privacy-filtered command 14.

Run this script as root while preserving the owner's SSH agent:

    sudo -n --preserve-env=SSH_AUTH_SOCK python3 -B \
        scripts/run_pod3_frank_read_only_commission_once.py \
        --execute-one-reviewed-frank-read-only-commission

This source does not grant live authority. Its exact token is accepted only
after separate owner authorization.
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
import shlex
import stat
import subprocess
import sys
import tarfile
from typing import Dict, Final, Mapping, Sequence, Tuple


EXECUTE_TOKEN: Final = (
    "--execute-one-reviewed-frank-read-only-commission"
)

SSH_EXECUTABLE: Final = "/usr/bin/ssh"
SSH_ADD_EXECUTABLE: Final = "/usr/bin/ssh-add"
SSH_DESTINATION: Final = "rewt@192.168.37.49"
SSH_PORT: Final = "8822"
KNOWN_HOSTS: Final = pathlib.Path(
    "/run/user/1000/pod3-gate-f/presented-known-hosts"
)
KNOWN_HOSTS_SHA256: Final = (
    "6efc14141cc59e638fe8a8b98f26dae5a26eda04b148cf6fb44ec661f00abb25"
)
OWNER_PUBLIC_KEY: Final = pathlib.Path(
    "/home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519.pub"
)
OWNER_PUBLIC_KEY_SHA256: Final = (
    "d1fb3ad04a55d003bce543a377d87cc23342b091730b712d135c4471d84e3241"
)
OWNER_AGENT_FINGERPRINT: Final = (
    "SHA256:jBdkDkbySxRPAsiYWqEptg++6AR29FdzeFC5GBnwa+s"
)

REPOSITORY_ROOT: Final = pathlib.Path(__file__).resolve().parents[1]
PRIVATE_SOURCE_ROOT: Final = pathlib.Path(
    "/home/ubuntu/.local/state/eight-pod3-private"
)
PRIVATE_DEVICEINFO: Final = PRIVATE_SOURCE_ROOT / "deviceinfo"
OWNER_ACCESS_STATE: Final = "/etc/eight-local/owner-access-state"
REMOTE_STAGE: Final = "/run/eight-local-commission"

MAX_ARTIFACT_BYTES: Final = 128 * 1024
MAX_REMOTE_OUTPUT_BYTES: Final = 1024 * 1024
SSH_TIMEOUT_SECONDS: Final = 180.0

# Local checkout modes are deliberately not preconditions. Exact SHA-256
# binds every public input, while these modes are assigned to archive
# members and then assigned again by remote install(1).
PINNED_ARTIFACTS: Final[
    Mapping[str, Tuple[str, int]]
] = {
    "scripts/prepare_pod3_frank_runtime_once.py": (
        "c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff",
        0o755,
    ),
    "scripts/run_pod3_frank_read_only_service.py": (
        "6ae149e9409aa114f019f53360ad7528a9aeac9b9b6f5e14d248fdb4efb80bdb",
        0o755,
    ),
    "scripts/pod3_frank_local_control.py": (
        "ad16e33bbae71f959bafd4230d484e01edb3822b3321b1dd8ae7d3bc0e343df7",
        0o755,
    ),
    "scripts/pod3_frank_unix_runtime.py": (
        "c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f",
        0o755,
    ),
    "scripts/initialize_pod3_frank_hardware_once.py": (
        "2279809f8ac0aac442e93e50363b47fb120505f5484ab8e58642f8ae0e140f1f",
        0o755,
    ),
    "scripts/hold_pod3_frank_frozen_reset_once.py": (
        "7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820",
        0o755,
    ),
    "systemd/eight-local-frank-runtime.service": (
        "1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228",
        0o644,
    ),
    "systemd/eight-local-frank-hardware.service": (
        "e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38",
        0o644,
    ),
    "systemd/eight-local-frank-bridge.service": (
        "fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4",
        0o644,
    ),
    "systemd/eight-local-frank.service": (
        "14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17",
        0o644,
    ),
}

PRIVATE_FILES: Final[Mapping[str, Tuple[str, int]]] = {
    "private/deviceinfo/device-id": ("device-id", 40),
    "private/deviceinfo/device-label": ("device-label", 23),
}

SSH_OPTIONS: Final[Tuple[str, ...]] = (
    "-F",
    "/dev/null",
    "-T",
    "-p",
    SSH_PORT,
    "-o",
    "BatchMode=yes",
    "-o",
    "PreferredAuthentications=publickey",
    "-o",
    "PasswordAuthentication=no",
    "-o",
    "KbdInteractiveAuthentication=no",
    "-o",
    "IdentitiesOnly=yes",
    "-o",
    "IdentityFile={}".format(OWNER_PUBLIC_KEY),
    "-o",
    "CertificateFile=none",
    "-o",
    "StrictHostKeyChecking=yes",
    "-o",
    "UserKnownHostsFile={}".format(KNOWN_HOSTS),
    "-o",
    "UpdateHostKeys=no",
    "-o",
    "ProxyCommand=none",
    "-o",
    "ProxyJump=none",
    "-o",
    "PermitLocalCommand=no",
    "-o",
    "CanonicalizeHostname=no",
    "-o",
    "ConnectTimeout=10",
    "-o",
    "ServerAliveInterval=5",
    "-o",
    "ServerAliveCountMax=3",
    "-o",
    "ClearAllForwardings=yes",
    "-o",
    "ForwardAgent=no",
    "-o",
    "ForwardX11=no",
    "-o",
    "ControlMaster=no",
    "-o",
    "ControlPath=none",
    "-o",
    "LogLevel=ERROR",
)


class FrankCommissionError(RuntimeError):
    """The fixed commissioning transaction could not run safely."""


class FrankCommissionRemoteError(FrankCommissionError):
    """The target returned bounded failure evidence."""

    def __init__(
        self,
        message: str,
        *,
        returncode: int,
        stdout: bytes,
        stderr: bytes,
        identities: Sequence[bytes],
    ) -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.identities = tuple(identities)


def _same_read(
    before: os.stat_result,
    after: os.stat_result,
) -> bool:
    return (
        before.st_dev == after.st_dev
        and before.st_ino == after.st_ino
        and before.st_size == after.st_size
        and before.st_mtime_ns == after.st_mtime_ns
    )


def _read_direct_file(
    path: pathlib.Path,
    *,
    maximum: int,
) -> Tuple[bytes, os.stat_result]:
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
            raise FrankCommissionError(
                "a commissioning source has unsafe metadata"
            )
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                raise FrankCommissionError(
                    "a commissioning source was truncated"
                )
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(descriptor)
    except OSError as error:
        raise FrankCommissionError(
            "a commissioning source cannot be opened safely"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not _same_read(before, after):
        raise FrankCommissionError(
            "a commissioning source changed while read"
        )
    return data, before


def _load_public_artifacts() -> Dict[str, bytes]:
    loaded = {}
    for relative, (expected_hash, _) in PINNED_ARTIFACTS.items():
        data, _ = _read_direct_file(
            REPOSITORY_ROOT / relative,
            maximum=MAX_ARTIFACT_BYTES,
        )
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise FrankCommissionError(
                "a public commissioning artifact does not match its pin"
            )
        loaded[relative] = data
    return loaded


def _require_private_directory(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    try:
        result = os.lstat(path)
    except OSError as error:
        raise FrankCommissionError(
            "the private identity directory is unavailable"
        ) from error
    if (
        not stat.S_ISDIR(result.st_mode)
        or result.st_uid != expected_uid
        or result.st_gid != expected_gid
        or stat.S_IMODE(result.st_mode) != 0o700
    ):
        raise FrankCommissionError(
            "the private identity directory metadata is not exact"
        )


def _load_private_identities(
    source_root: pathlib.Path = PRIVATE_SOURCE_ROOT,
    *,
    expected_uid: int = 0,
    expected_gid: int = 0,
) -> Dict[str, bytes]:
    source_dir = source_root / "deviceinfo"
    _require_private_directory(
        source_root,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    _require_private_directory(
        source_dir,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    loaded = {}
    for archive_name, (basename, expected_size) in PRIVATE_FILES.items():
        data, result = _read_direct_file(
            source_dir / basename,
            maximum=256,
        )
        if (
            result.st_uid != expected_uid
            or result.st_gid != expected_gid
            or stat.S_IMODE(result.st_mode) != 0o600
            or result.st_size != expected_size
        ):
            raise FrankCommissionError(
                "private identity metadata is not exact"
            )
        loaded[archive_name] = data
    return loaded


def _build_archive(
    public: Mapping[str, bytes],
    identities: Mapping[str, bytes],
) -> bytes:
    if set(public) != set(PINNED_ARTIFACTS):
        raise FrankCommissionError(
            "public commissioning inventory is not exact"
        )
    if set(identities) != set(PRIVATE_FILES):
        raise FrankCommissionError(
            "private commissioning inventory is not exact"
        )
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.USTAR_FORMAT,
    ) as archive:
        for directory in (
            "scripts",
            "systemd",
            "private",
            "private/deviceinfo",
        ):
            info = tarfile.TarInfo(directory)
            info.type = tarfile.DIRTYPE
            info.mode = 0o700
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            archive.addfile(info)
        for relative, (_, mode) in PINNED_ARTIFACTS.items():
            data = public[relative]
            info = tarfile.TarInfo(relative)
            info.size = len(data)
            info.mode = mode
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
        for relative in PRIVATE_FILES:
            data = identities[relative]
            info = tarfile.TarInfo(relative)
            info.size = len(data)
            info.mode = 0o600
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _hash_check_arguments(*, installed: bool) -> str:
    values = []
    for relative, (digest, _) in PINNED_ARTIFACTS.items():
        if installed:
            basename = pathlib.PurePosixPath(relative).name
            if relative.startswith("scripts/"):
                path = "/opt/eight-local/frank/{}".format(basename)
            else:
                path = "/etc/systemd/system/{}".format(basename)
        else:
            path = "{}/{}".format(REMOTE_STAGE, relative)
        values.extend((digest, path))
    return " \\\n    ".join(shlex.quote(value) for value in values)


def _remote_source() -> str:
    source = r"""set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL

STAGE=/run/eight-local-commission
APP=/opt/eight-local/frank
ETC=/etc/eight-local
OWNER_STATE=/etc/eight-local/owner-access-state
MARKER=/etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY
ACTIVATION_ARMED=0
COMMISSION_SUCCEEDED=0
CLEANUP_FAILED=0
START_TIME=

remove_file() {
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ -d "$path" ] && [ ! -L "$path" ]; then
            CLEANUP_FAILED=1
            return
        fi
        unlink "$path" || CLEANUP_FAILED=1
    fi
}

remove_dir() {
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ ! -d "$path" ] || [ -L "$path" ]; then
            CLEANUP_FAILED=1
            return
        fi
        rmdir "$path" || CLEANUP_FAILED=1
    fi
}

stop_custom() {
    set +e
    stop_failed=0
    systemctl stop \
        eight-local-frank.service \
        eight-local-frank-bridge.service \
        eight-local-frank-hardware.service \
        eight-local-frank-runtime.service >/dev/null 2>&1 \
        || stop_failed=1
    if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
        unlink "$MARKER" 2>/dev/null || stop_failed=1
    fi
    systemctl daemon-reload >/dev/null 2>&1 || stop_failed=1
    for unit in \
        eight-local-frank-runtime.service \
        eight-local-frank-hardware.service \
        eight-local-frank-bridge.service \
        eight-local-frank.service
    do
        [ "$(systemctl show "$unit" -p ActiveState --value)" = inactive ] \
            || stop_failed=1
    done
    if \
        [ "$stop_failed" -ne 0 ] \
        || [ -e "$MARKER" ] \
        || [ -L "$MARKER" ]
    then
        CLEANUP_FAILED=1
        printf 'FRANK_COMMISSION_STOP=failed-power-off-required\n' >&2
        return 1
    fi
    ACTIVATION_ARMED=0
    printf 'FRANK_COMMISSION_STOP=pass\n'
    return 0
}

cleanup() {
    original_status=$?
    trap - EXIT HUP INT TERM
    set +e

    if \
        [ "$ACTIVATION_ARMED" -eq 1 ] \
        && [ "$COMMISSION_SUCCEEDED" -eq 0 ]
    then
        stop_custom || true
    fi

    remove_file "$STAGE/scripts/prepare_pod3_frank_runtime_once.py"
    remove_file "$STAGE/scripts/run_pod3_frank_read_only_service.py"
    remove_file "$STAGE/scripts/pod3_frank_local_control.py"
    remove_file "$STAGE/scripts/pod3_frank_unix_runtime.py"
    remove_file "$STAGE/scripts/initialize_pod3_frank_hardware_once.py"
    remove_file "$STAGE/scripts/hold_pod3_frank_frozen_reset_once.py"
    remove_file "$STAGE/systemd/eight-local-frank-runtime.service"
    remove_file "$STAGE/systemd/eight-local-frank-hardware.service"
    remove_file "$STAGE/systemd/eight-local-frank-bridge.service"
    remove_file "$STAGE/systemd/eight-local-frank.service"
    remove_file "$STAGE/private/deviceinfo/device-id"
    remove_file "$STAGE/private/deviceinfo/device-label"
    remove_dir "$STAGE/scripts"
    remove_dir "$STAGE/systemd"
    remove_dir "$STAGE/private/deviceinfo"
    remove_dir "$STAGE/private"
    remove_dir "$STAGE"

    if [ "$CLEANUP_FAILED" -ne 0 ]; then
        if [ "$ACTIVATION_ARMED" -eq 1 ]; then
            stop_custom
        fi
        printf 'FRANK_STAGE_CLEANUP=failed-power-cycle-required\n' >&2
        exit 1
    fi
    printf 'FRANK_STAGE_CLEANUP=pass\n'
    exit "$original_status"
}

full_journal() {
    printf 'FRANK_JOURNAL_BEGIN\n'
    if [ -n "$START_TIME" ]; then
        journalctl \
            -u eight-local-frank-runtime.service \
            -u eight-local-frank-hardware.service \
            -u eight-local-frank-bridge.service \
            -u eight-local-frank.service \
            --since "$START_TIME" --no-pager --output=short-precise || true
    else
        journalctl \
            -u eight-local-frank-runtime.service \
            -u eight-local-frank-hardware.service \
            -u eight-local-frank-bridge.service \
            -u eight-local-frank.service \
            --no-pager --output=short-precise || true
    fi
    printf 'FRANK_JOURNAL_END\n'
}

unit_evidence() {
    for unit in \
        eight-local-frank-runtime.service \
        eight-local-frank-hardware.service \
        eight-local-frank-bridge.service \
        eight-local-frank.service
    do
        systemctl show "$unit" \
            -p Id -p LoadState -p ActiveState -p SubState \
            -p Result -p ExecMainStatus --no-pager || true
    done
}

commission_failure() {
    reason=$1
    printf 'FRANK_COMMISSION_STATUS=failed\n'
    printf 'FRANK_COMMISSION_FAILURE=%s\n' "$reason"
    printf 'FRANK_COMMISSION_RECOVERY=power-off-before-recovery\n'
    unit_evidence
    full_journal
    if [ "$ACTIVATION_ARMED" -eq 1 ]; then
        stop_custom
    fi
    exit 1
}

require_zero_control_processes() {
    frank_count=0
    capybara_count=0
    for executable in /proc/[0-9]*/exe
    do
        target=$(readlink "$executable" 2>/dev/null || true)
        case "$target" in
            */frankenfirmware) frank_count=$((frank_count + 1)) ;;
            */Eight.Capybara) capybara_count=$((capybara_count + 1)) ;;
        esac
    done
    [ "$frank_count" = 0 ]
    [ "$capybara_count" = 0 ]
}

printf 'FRANK_COMMISSION_STAGE=preflight\n'
[ "$(id -u)" = 0 ]
[ "$(findmnt -n -o SOURCE,TARGET /)" = "/dev/mmcblk2p1 /" ]
[ "$(awk '$0 ~ / - / && $0 ~ /\/dev\/mmcblk2p3([[:space:]]|$)/ {count++} END {print count+0}' /proc/self/mountinfo)" = 0 ]
[ "$(systemctl show frank.service -p ActiveState --value)" = inactive ]
[ "$(systemctl show frank.service -p UnitFileState --value)" = masked ]
[ "$(systemctl show capybara.service -p ActiveState --value)" = inactive ]
[ "$(systemctl show capybara.service -p UnitFileState --value)" = masked ]
require_zero_control_processes
for unit in \
    eight-local-frank-runtime.service \
    eight-local-frank-hardware.service \
    eight-local-frank-bridge.service \
    eight-local-frank.service
do
    [ "$(systemctl show "$unit" -p LoadState --value)" = not-found ]
    [ "$(systemctl show "$unit" -p ActiveState --value)" = inactive ]
done
[ ! -e "$STAGE" ]
[ ! -L "$STAGE" ]
[ ! -e /opt/eight-local ]
[ ! -L /opt/eight-local ]
[ "$(stat -c '%a:%u:%g:%F' "$ETC")" = "755:0:0:directory" ]
[ "$(find "$ETC" -mindepth 1 -maxdepth 1 -print | wc -l)" = 1 ]
[ ! -L "$OWNER_STATE" ]
[ "$(stat -c '%a:%u:%g:%F' "$OWNER_STATE")" = "600:0:0:regular file" ]

printf 'FRANK_OWNER_ACCESS_STATE_READ=no\n'
printf 'FRANK_COMMISSION_STAGE=stage\n'
trap cleanup EXIT HUP INT TERM
install -d -m 0700 "$STAGE"
tar -xf - -C "$STAGE"
[ "$(find "$STAGE" -type f -print | wc -l)" = 12 ]
for path in \
    "$STAGE/scripts/prepare_pod3_frank_runtime_once.py" \
    "$STAGE/scripts/run_pod3_frank_read_only_service.py" \
    "$STAGE/scripts/pod3_frank_local_control.py" \
    "$STAGE/scripts/pod3_frank_unix_runtime.py" \
    "$STAGE/scripts/initialize_pod3_frank_hardware_once.py" \
    "$STAGE/scripts/hold_pod3_frank_frozen_reset_once.py" \
    "$STAGE/systemd/eight-local-frank-runtime.service" \
    "$STAGE/systemd/eight-local-frank-hardware.service" \
    "$STAGE/systemd/eight-local-frank-bridge.service" \
    "$STAGE/systemd/eight-local-frank.service" \
    "$STAGE/private/deviceinfo/device-id" \
    "$STAGE/private/deviceinfo/device-label"
do
    [ -f "$path" ]
    [ ! -L "$path" ]
done
printf '%s  %s\n' \
    __STAGED_HASH_CHECKS__ \
    | sha256sum -c - >/dev/null
[ "$(stat -c '%a:%u:%g:%s' "$STAGE/private/deviceinfo/device-id")" = "600:0:0:40" ]
[ "$(stat -c '%a:%u:%g:%s' "$STAGE/private/deviceinfo/device-label")" = "600:0:0:23" ]

printf 'FRANK_COMMISSION_STAGE=install\n'
install -d -m 0755 /opt/eight-local "$APP"
install -d -m 0700 "$ETC/private" "$ETC/private/deviceinfo"
for script in \
    prepare_pod3_frank_runtime_once.py \
    run_pod3_frank_read_only_service.py \
    pod3_frank_local_control.py \
    pod3_frank_unix_runtime.py \
    initialize_pod3_frank_hardware_once.py \
    hold_pod3_frank_frozen_reset_once.py
do
    install -o root -g root -m 0755 \
        "$STAGE/scripts/$script" "$APP/$script"
done
for unit in \
    eight-local-frank-runtime.service \
    eight-local-frank-hardware.service \
    eight-local-frank-bridge.service \
    eight-local-frank.service
do
    install -o root -g root -m 0644 \
        "$STAGE/systemd/$unit" "/etc/systemd/system/$unit"
done
install -o root -g root -m 0600 \
    "$STAGE/private/deviceinfo/device-id" \
    "$ETC/private/deviceinfo/device-id"
install -o root -g root -m 0600 \
    "$STAGE/private/deviceinfo/device-label" \
    "$ETC/private/deviceinfo/device-label"
cmp -s \
    "$STAGE/private/deviceinfo/device-id" \
    "$ETC/private/deviceinfo/device-id"
cmp -s \
    "$STAGE/private/deviceinfo/device-label" \
    "$ETC/private/deviceinfo/device-label"
printf '%s  %s\n' \
    __INSTALLED_HASH_CHECKS__ \
    | sha256sum -c - >/dev/null
[ "$(find "$ETC" -mindepth 1 -maxdepth 1 -print | wc -l)" = 2 ]
[ "$(stat -c '%a:%u:%g:%F' "$OWNER_STATE")" = "600:0:0:regular file" ]
[ "$(stat -c '%a:%u:%g:%F' "$ETC/private")" = "700:0:0:directory" ]
[ "$(stat -c '%a:%u:%g:%F' "$ETC/private/deviceinfo")" = "700:0:0:directory" ]

install -o root -g root -m 0400 /dev/null "$MARKER"
ACTIVATION_ARMED=1
systemctl daemon-reload

printf 'FRANK_HOLD_HELPER_INVOKED=no\n'
printf 'FRANK_COMMISSION_STAGE=start\n'
START_TIME=$(date '+%Y-%m-%d %H:%M:%S')
if ! systemctl start \
    eight-local-frank-runtime.service \
    eight-local-frank-hardware.service \
    eight-local-frank-bridge.service \
    eight-local-frank.service
then
    commission_failure systemctl-start
fi

for unit in \
    eight-local-frank-runtime.service \
    eight-local-frank-hardware.service \
    eight-local-frank-bridge.service \
    eight-local-frank.service
do
    [ "$(systemctl show "$unit" -p ActiveState --value)" = active ] \
        || commission_failure "$unit-not-active"
done

printf 'FRANK_COMMISSION_STAGE=first-status\n'
first_status=
count=0
while [ "$count" -lt 30 ]
do
    if \
        [ -s /run/eight-local/frank-status.json ] \
        && grep -Fq '"available":true' \
            /run/eight-local/frank-status.json
    then
        first_status=$(cat /run/eight-local/frank-status.json)
        break
    fi
    count=$((count + 1))
    sleep 1
done
[ -n "$first_status" ] \
    || commission_failure no-command-14-status

frank_pid=$(systemctl show eight-local-frank.service -p MainPID --value)
case "$frank_pid" in
    ''|0|*[!0-9]*) commission_failure invalid-frank-pid ;;
esac
i2c_count=0
for descriptor in /proc/"$frank_pid"/fd/*
do
    target=$(readlink "$descriptor" 2>/dev/null || true)
    if [ "$target" = /dev/i2c-1 ]; then
        i2c_count=$((i2c_count + 1))
    fi
done
[ "$i2c_count" = 0 ] \
    || commission_failure frank-opened-i2c
[ ! -e "/proc/$frank_pid/root$OWNER_STATE" ] \
    || commission_failure frank-can-see-owner-access-state

bridge_pid=$(
    systemctl show eight-local-frank-bridge.service -p MainPID --value
)
case "$bridge_pid" in
    ''|0|*[!0-9]*) commission_failure invalid-bridge-pid ;;
esac
[ ! -e "/proc/$bridge_pid/root$OWNER_STATE" ] \
    || commission_failure bridge-can-see-owner-access-state

printf 'FRANK_COMMISSION_STATUS=pass\n'
printf 'FRANK_MAIN_PID=%s\n' "$frank_pid"
printf 'FRANK_I2C_DESCRIPTOR_COUNT=%s\n' "$i2c_count"
printf 'FRANK_OWNER_ACCESS_STATE_VISIBLE_TO_FRANK=no\n'
printf 'FRANK_OWNER_ACCESS_STATE_VISIBLE_TO_BRIDGE=no\n'
printf 'FIRST_COMMAND14_STATUS_BEGIN\n'
printf '%s\n' "$first_status"
printf 'FIRST_COMMAND14_STATUS_END\n'
unit_evidence
full_journal
COMMISSION_SUCCEEDED=1
"""
    return (
        source.replace(
            "__STAGED_HASH_CHECKS__",
            _hash_check_arguments(installed=False),
        ).replace(
            "__INSTALLED_HASH_CHECKS__",
            _hash_check_arguments(installed=True),
        )
    )


def _ssh_argv(remote_source: str) -> Tuple[str, ...]:
    return (
        SSH_EXECUTABLE,
        *SSH_OPTIONS,
        SSH_DESTINATION,
        "sudo -n /bin/sh -c {}".format(shlex.quote(remote_source)),
    )


def _read_external_pin(
    path: pathlib.Path,
    expected_sha256: str,
) -> None:
    data, result = _read_direct_file(path, maximum=64 * 1024)
    if (
        result.st_size != len(data)
        or hashlib.sha256(data).hexdigest() != expected_sha256
    ):
        raise FrankCommissionError(
            "an SSH trust artifact does not match its pin"
        )


def _require_owner_agent_identity() -> None:
    try:
        result = subprocess.run(
            [SSH_ADD_EXECUTABLE, "-l"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=5.0,
            env={
                "LC_ALL": "C",
                "PATH": "/usr/bin:/bin",
                "SSH_AUTH_SOCK": os.environ.get("SSH_AUTH_SOCK", ""),
            },
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise FrankCommissionError(
            "the owner SSH agent cannot be inspected"
        ) from error
    if result.returncode != 0 or len(result.stdout) > 64 * 1024:
        raise FrankCommissionError(
            "the owner SSH agent is unavailable"
        )
    try:
        lines = result.stdout.decode("ascii").splitlines()
    except UnicodeDecodeError as error:
        raise FrankCommissionError(
            "the owner SSH agent output is not ASCII"
        ) from error
    fingerprints = []
    for line in lines:
        fields = line.split()
        if len(fields) >= 2:
            fingerprints.append(fields[1])
    if fingerprints.count(OWNER_AGENT_FINGERPRINT) != 1:
        raise FrankCommissionError(
            "the reviewed owner SSH identity is not uniquely loaded"
        )


def _redact_and_escape(
    data: bytes,
    identities: Sequence[bytes],
) -> Tuple[str, int]:
    redactions = 0
    for index, identity in enumerate(identities, start=1):
        replacement = (
            "<redacted-device-identity-{}>".format(index).encode("ascii")
        )
        redactions += data.count(identity)
        data = data.replace(identity, replacement)
    pieces = []
    for value in data:
        if value in (0x09, 0x0A) or 0x20 <= value <= 0x7E:
            pieces.append(chr(value))
        else:
            pieces.append("\\x{:02x}".format(value))
    return "".join(pieces), redactions


def _emit_stream(
    label: str,
    data: bytes,
    identities: Sequence[bytes],
    *,
    destination: object,
) -> int:
    text, redactions = _redact_and_escape(data, identities)
    print(
        "FRANK_COMMISSION_REMOTE_{}_BEGIN".format(label),
        file=destination,
    )
    destination.write(text)
    if not text.endswith("\n"):
        destination.write("\n")
    print(
        "FRANK_COMMISSION_REMOTE_{}_END".format(label),
        file=destination,
    )
    return redactions


def _run_once(
    archive: bytes,
    identities: Sequence[bytes],
) -> Tuple[bytes, bytes]:
    remote_source = _remote_source()
    syntax = subprocess.run(
        ["/bin/sh", "-n"],
        input=remote_source.encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if syntax.returncode != 0:
        raise FrankCommissionError(
            "the embedded remote transaction failed syntax validation"
        )
    try:
        result = subprocess.run(
            _ssh_argv(remote_source),
            input=archive,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=SSH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise FrankCommissionError(
            "commissioning exceeded its deadline; power off the Pod"
        ) from error
    except OSError as error:
        raise FrankCommissionError(
            "the commissioning SSH process could not start"
        ) from error
    if (
        len(result.stdout) > MAX_REMOTE_OUTPUT_BYTES
        or len(result.stderr) > MAX_REMOTE_OUTPUT_BYTES
    ):
        raise FrankCommissionError(
            "commissioning exceeded its output bound; power off the Pod"
        )
    if result.returncode != 0:
        raise FrankCommissionRemoteError(
            "the target commissioning transaction failed",
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            identities=identities,
        )
    required = (
        b"FRANK_COMMISSION_STATUS=pass\n",
        b"FRANK_HOLD_HELPER_INVOKED=no\n",
        b"FRANK_OWNER_ACCESS_STATE_READ=no\n",
        b"FRANK_I2C_DESCRIPTOR_COUNT=0\n",
        b"FIRST_COMMAND14_STATUS_BEGIN\n",
        b"FIRST_COMMAND14_STATUS_END\n",
        b"FRANK_JOURNAL_BEGIN\n",
        b"FRANK_JOURNAL_END\n",
        b"FRANK_STAGE_CLEANUP=pass\n",
    )
    if any(result.stdout.count(marker) != 1 for marker in required):
        raise FrankCommissionRemoteError(
            "commissioning returned incomplete success evidence",
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            identities=identities,
        )
    return result.stdout, result.stderr


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        print(
            "usage: run_pod3_frank_read_only_commission_once.py "
            + EXECUTE_TOKEN,
            file=sys.stderr,
        )
        return 64
    print(
        "FRANK_COMMISSION_RUNNER_STATUS=retired-use-installed-command14-path",
        file=sys.stderr,
    )
    return 1

    # Retained historical implementation below is intentionally unreachable.
    # Its absent/not-found retry preflight contradicts the installed target
    # state. Do not restore reachability.
    try:
        if os.geteuid() != 0:
            raise FrankCommissionError(
                "commissioning runner must execute as root"
            )
        _read_external_pin(KNOWN_HOSTS, KNOWN_HOSTS_SHA256)
        _read_external_pin(OWNER_PUBLIC_KEY, OWNER_PUBLIC_KEY_SHA256)
        _require_owner_agent_identity()
        public = _load_public_artifacts()
        identities = _load_private_identities()
        archive = _build_archive(public, identities)
        identity_values = tuple(identities.values())
        stdout, stderr = _run_once(archive, identity_values)
    except FrankCommissionRemoteError as error:
        print("FRANK_COMMISSION_RUNNER_STATUS=failed", file=sys.stderr)
        print(
            "FRANK_COMMISSION_RUNNER_ERROR={}".format(error),
            file=sys.stderr,
        )
        print(
            "FRANK_COMMISSION_REMOTE_RETURN_CODE={}".format(
                error.returncode
            ),
            file=sys.stderr,
        )
        redactions = _emit_stream(
            "STDOUT",
            error.stdout,
            error.identities,
            destination=sys.stderr,
        )
        redactions += _emit_stream(
            "STDERR",
            error.stderr,
            error.identities,
            destination=sys.stderr,
        )
        print(
            "FRANK_COMMISSION_IDENTITY_REDACTIONS={}".format(redactions),
            file=sys.stderr,
        )
        return 1
    except (FrankCommissionError, UnicodeDecodeError) as error:
        print("FRANK_COMMISSION_RUNNER_STATUS=failed", file=sys.stderr)
        print(
            "FRANK_COMMISSION_RUNNER_ERROR={}".format(error),
            file=sys.stderr,
        )
        return 1
    redactions = _emit_stream(
        "STDOUT",
        stdout,
        identity_values,
        destination=sys.stdout,
    )
    redactions += _emit_stream(
        "STDERR",
        stderr,
        identity_values,
        destination=sys.stderr,
    )
    print(
        "FRANK_COMMISSION_IDENTITY_REDACTIONS={}".format(redactions)
    )
    print("FRANK_COMMISSION_RUNNER_STATUS=pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
