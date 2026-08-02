#!/usr/bin/env python3
"""Stage and run one reviewed installed command-14 transaction.

This host-side wrapper owns the fixed SSH upload, remote staging directory,
three candidate paths, remote deadline, and staging cleanup.  The staged
shell transaction owns marker/service cleanup and protected evidence.

This source grants no live authority.  Its exact execution token is accepted
only after separate owner authorization.
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
import re
import shlex
import stat
import subprocess
import sys
import tarfile
from typing import Dict, Final, Mapping, Sequence, Tuple


EXECUTE_TOKEN: Final = "--execute-one-reviewed-installed-command14"
REMOTE_EXECUTE_TOKEN: Final = EXECUTE_TOKEN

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

REPOSITORY_ROOT: Final = pathlib.Path(__file__).resolve().parents[1]
REMOTE_STAGE: Final = "/run/eight-local-command14-stage"
REMOTE_CORE_CANDIDATE: Final = "/run/eight-local-core-candidate.py"
REMOTE_BRIDGE_CANDIDATE: Final = (
    "/run/eight-local-read-only-service-candidate.py"
)
REMOTE_TRANSACTION: Final = "/run/eight-local-command14-once.sh"

MAX_ARTIFACT_BYTES: Final = 128 * 1024
MAX_REMOTE_OUTPUT_BYTES: Final = 32 * 1024
REMOTE_TRANSACTION_TIMEOUT_SECONDS: Final = 240
REMOTE_KILL_AFTER_SECONDS: Final = 120
SSH_TIMEOUT_SECONDS: Final = 390.0

# source path -> (SHA-256, archive basename, archive mode, remote path,
#                 remote mode)
ArtifactPin = Tuple[str, str, int, str, int]
PINNED_ARTIFACTS: Final[Mapping[str, ArtifactPin]] = {
    "scripts/pod3_frank_local_control.py": (
        "8c1482e6cb787853276992baca3d1cb502a71ec0b8fba03639c4f070701bfcab",
        "pod3_frank_local_control.py",
        0o600,
        REMOTE_CORE_CANDIDATE,
        0o600,
    ),
    "scripts/run_pod3_frank_read_only_service.py": (
        "59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155",
        "run_pod3_frank_read_only_service.py",
        0o600,
        REMOTE_BRIDGE_CANDIDATE,
        0o600,
    ),
    "scripts/run_pod3_frank_installed_command14_once.sh": (
        "30b912df6fac245b732cb4f9e184e5049e49222234c5259d13f7a52b3c7100ba",
        "run_pod3_frank_installed_command14_once.sh",
        0o700,
        REMOTE_TRANSACTION,
        0o700,
    ),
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

ALLOWLISTED_REMOTE_LINE: Final = re.compile(
    rb"FRANK_[A-Z0-9_]+=[a-z0-9-]+\n"
)


class Command14HostError(RuntimeError):
    """The fixed host staging transaction could not run safely."""


def _same_read(before: os.stat_result, after: os.stat_result) -> bool:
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
) -> bytes:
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
            raise Command14HostError("unsafe source metadata")
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                raise Command14HostError("source was truncated")
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(descriptor)
    except OSError as error:
        raise Command14HostError("source open failed") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not _same_read(before, after):
        raise Command14HostError("source changed while read")
    return data


def _load_artifacts(
    pins: Mapping[str, ArtifactPin] = PINNED_ARTIFACTS,
) -> Dict[str, bytes]:
    loaded = {}
    for relative, (expected_hash, _, _, _, _) in pins.items():
        data = _read_direct_file(
            REPOSITORY_ROOT / relative,
            maximum=MAX_ARTIFACT_BYTES,
        )
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise Command14HostError("artifact hash mismatch")
        loaded[relative] = data
    return loaded


def _build_archive(
    artifacts: Mapping[str, bytes],
    pins: Mapping[str, ArtifactPin] = PINNED_ARTIFACTS,
) -> bytes:
    if set(artifacts) != set(pins):
        raise Command14HostError("artifact inventory mismatch")
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.USTAR_FORMAT,
    ) as archive:
        for relative, (_, member_name, archive_mode, _, _) in pins.items():
            data = artifacts[relative]
            info = tarfile.TarInfo(member_name)
            info.size = len(data)
            info.mode = archive_mode
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _bootstrap_source(
    pins: Mapping[str, ArtifactPin] = PINNED_ARTIFACTS,
    *,
    stage_root: str = REMOTE_STAGE,
    expected_uid: int = 0,
    expected_gid: int = 0,
    transaction_timeout_seconds: int = REMOTE_TRANSACTION_TIMEOUT_SECONDS,
    kill_after_seconds: int = REMOTE_KILL_AFTER_SECONDS,
) -> str:
    members = [value[1] for value in pins.values()]
    fixed_paths = [value[3] for value in pins.values()]
    if (
        len(pins) != 3
        or len(set(members)) != 3
        or len(set(fixed_paths)) != 3
    ):
        raise Command14HostError("staging inventory is not exact")

    transaction_paths = [
        value[3]
        for relative, value in pins.items()
        if relative.endswith(
            "/run_pod3_frank_installed_command14_once.sh"
        )
    ]
    if len(transaction_paths) != 1:
        raise Command14HostError("transaction inventory is not exact")
    transaction_path = transaction_paths[0]

    remove_fixed = "\n".join(
        '        remove_file "{}"'.format(path) for path in fixed_paths
    )
    remove_stage = "\n".join(
        '        remove_file "$STAGE/{}"'.format(member)
        for member in members
    )
    require_absent = "\n".join(
        '[ ! -e "{0}" ] && [ ! -L "{0}" ]'.format(path)
        for path in fixed_paths
    )
    stage_metadata = "\n".join(
        (
            '[ ! -L "$STAGE/{member}" ]',
            (
                "[ \"$(stat -c '%a:%u:%g:%F' "
                '"$STAGE/{member}")" = '
                '"{mode}:{uid}:{gid}:regular file" ]'
            ),
        )[index].format(
            member=member,
            mode=format(archive_mode, "o"),
            uid=expected_uid,
            gid=expected_gid,
        )
        for _, member, archive_mode, _, _ in pins.values()
        for index in range(2)
    )
    stage_hashes = "\n".join(
        "{}  $STAGE/{}".format(digest, member)
        for digest, member, _, _, _ in pins.values()
    )
    install_fixed = "\n".join(
        (
            "install -o {uid} -g {gid} -m {mode} "
            '"$STAGE/{member}" "{destination}"'
        ).format(
            uid=expected_uid,
            gid=expected_gid,
            mode=format(remote_mode, "04o"),
            member=member,
            destination=destination,
        )
        for _, member, _, destination, remote_mode in pins.values()
    )
    fixed_metadata = "\n".join(
        (
            '[ ! -L "{destination}" ]\n'
            "[ \"$(stat -c '%a:%u:%g:%F' \"{destination}\")\" = "
            '"{mode}:{uid}:{gid}:regular file" ]'
        ).format(
            destination=destination,
            mode=format(remote_mode, "o"),
            uid=expected_uid,
            gid=expected_gid,
        )
        for _, _, _, destination, remote_mode in pins.values()
    )
    fixed_hashes = "\n".join(
        "{}  {}".format(digest, destination)
        for digest, _, _, destination, _ in pins.values()
    )

    return """set -eu
exec 3>&1 4>&2
exec >/dev/null 2>&1
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL
STAGE={stage}
STAGE_OWNED=0
FIXED_OWNED=0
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
    if [ "$FIXED_OWNED" -eq 1 ]; then
{remove_fixed}
    fi
    if [ "$STAGE_OWNED" -eq 1 ]; then
{remove_stage}
        rmdir "$STAGE" || CLEANUP_FAILED=1
    fi
    if [ "$CLEANUP_FAILED" -ne 0 ]; then
        printf 'FRANK_COMMAND14_STAGE_CLEANUP=failed-power-off-required\\n' >&4
        exit 1
    fi
    printf 'FRANK_COMMAND14_STAGE_CLEANUP=pass\\n' >&3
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
{require_absent}
install -d -o {uid} -g {gid} -m 0700 "$STAGE"
STAGE_OWNED=1
[ "$(stat -c '%a:%u:%g:%F' "$STAGE")" = \
"700:{uid}:{gid}:directory" ]
tar -xf - -C "$STAGE"
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 -type f | wc -l)" -eq 3 ]
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 ! -type f | wc -l)" -eq 0 ]
{stage_metadata}
sha256sum -c <<HASHES >/dev/null
{stage_hashes}
HASHES
FIXED_OWNED=1
{install_fixed}
{fixed_metadata}
sha256sum -c <<HASHES >/dev/null
{fixed_hashes}
HASHES
timeout -k {kill_after} {transaction_timeout} \
    /bin/sh {transaction} {token} >&3 2>&4 &
REMOTE_COMMAND_PID=$!
remote_status=0
wait "$REMOTE_COMMAND_PID" || remote_status=$?
REMOTE_COMMAND_PID=
[ "$remote_status" -eq 0 ] || exit "$remote_status"
""".format(
        stage=shlex.quote(stage_root),
        remove_fixed=remove_fixed,
        remove_stage=remove_stage,
        require_absent=require_absent,
        uid=expected_uid,
        gid=expected_gid,
        stage_metadata=stage_metadata,
        stage_hashes=stage_hashes,
        install_fixed=install_fixed,
        fixed_metadata=fixed_metadata,
        fixed_hashes=fixed_hashes,
        kill_after=kill_after_seconds,
        transaction_timeout=transaction_timeout_seconds,
        transaction=shlex.quote(transaction_path),
        token=shlex.quote(REMOTE_EXECUTE_TOKEN),
    )


def _ssh_argv(bootstrap: str) -> Tuple[str, ...]:
    return (
        SSH_EXECUTABLE,
        *SSH_OPTIONS,
        SSH_DESTINATION,
        "sudo -n /bin/sh -c {}".format(shlex.quote(bootstrap)),
    )


def _require_external_pin(
    path: pathlib.Path,
    expected_sha256: str,
) -> bytes:
    data = _read_direct_file(path, maximum=64 * 1024)
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise Command14HostError("SSH trust pin mismatch")
    return data


def _public_key_identity(public_key: bytes) -> Tuple[bytes, bytes]:
    fields = public_key.strip().split()
    if len(fields) < 2 or not fields[0] or not fields[1]:
        raise Command14HostError("owner public key is malformed")
    return fields[0], fields[1]


def _require_owner_agent_key(public_key: bytes) -> None:
    try:
        result = subprocess.run(
            [SSH_ADD_EXECUTABLE, "-L"],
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
        raise Command14HostError("SSH agent inspection failed") from error
    if (
        result.returncode != 0
        or len(result.stdout) > 64 * 1024
        or len(result.stderr) > 64 * 1024
    ):
        raise Command14HostError("SSH agent is unavailable")
    expected = _public_key_identity(public_key)
    matches = 0
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 2 and (fields[0], fields[1]) == expected:
            matches += 1
    if matches != 1:
        raise Command14HostError("owner key is not uniquely loaded")


def _remote_output_is_allowlisted(data: bytes) -> bool:
    if not data:
        return True
    if len(data) > MAX_REMOTE_OUTPUT_BYTES or not data.endswith(b"\n"):
        return False
    return all(
        ALLOWLISTED_REMOTE_LINE.fullmatch(line + b"\n") is not None
        for line in data.splitlines()
    )


def _run_once(archive: bytes) -> subprocess.CompletedProcess:
    bootstrap = _bootstrap_source()
    syntax = subprocess.run(
        ["/bin/sh", "-n"],
        input=bootstrap.encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if syntax.returncode != 0:
        raise Command14HostError("remote staging syntax failed")
    try:
        result = subprocess.run(
            _ssh_argv(bootstrap),
            input=archive,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=SSH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise Command14HostError("remote staging deadline expired") from error
    except OSError as error:
        raise Command14HostError("SSH process failed to start") from error
    if not (
        _remote_output_is_allowlisted(result.stdout)
        and _remote_output_is_allowlisted(result.stderr)
    ):
        raise Command14HostError("remote output was not allowlisted")
    return result


def _emit_remote(result: subprocess.CompletedProcess) -> None:
    sys.stdout.buffer.write(result.stdout)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(result.stderr)
    sys.stderr.buffer.flush()


def _has_exact_success(result: subprocess.CompletedProcess) -> bool:
    expected = (
        b"FRANK_COMMAND14_STATUS=pass\n",
        b"FRANK_COMMAND14_LAST_STAGE=pass\n",
        b"FRANK_COMMAND14_FAILURE=none\n",
        b"FRANK_COMMAND14_STOP=pass\n",
        b"FRANK_COMMAND14_EVIDENCE=retained-bounded\n",
        b"FRANK_COMMAND14_OBSERVED_INACTIVE=yes\n",
        b"FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=0\n",
        b"FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none\n",
        b"FRANK_HOLD_HELPER_INVOKED=no\n",
        b"FRANK_COMMAND14_RECOVERY=power-off-required\n",
        b"FRANK_COMMAND14_CLEANUP=pass\n",
        b"FRANK_COMMAND14_STAGE_CLEANUP=pass\n",
    )
    lines = tuple(
        line + b"\n"
        for line in (result.stdout + result.stderr).splitlines()
    )
    return result.returncode == 0 and sorted(lines) == sorted(expected)


def _host_failure(reason: str, *, power_off: bool) -> int:
    print("FRANK_COMMAND14_HOST_STATUS=failed", file=sys.stderr)
    print("FRANK_COMMAND14_HOST_REASON={}".format(reason), file=sys.stderr)
    if power_off:
        print(
            "FRANK_COMMAND14_HOST_RECOVERY=power-off-required",
            file=sys.stderr,
        )
    else:
        print(
            "FRANK_COMMAND14_HOST_RECOVERY=not-required-preactivation",
            file=sys.stderr,
        )
    return 1


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        return _host_failure("invalid-arguments", power_off=False) + 63
    try:
        if os.geteuid() != 0:
            raise Command14HostError("host runner is not root")
        _require_external_pin(KNOWN_HOSTS, KNOWN_HOSTS_SHA256)
        public_key = _require_external_pin(
            OWNER_PUBLIC_KEY,
            OWNER_PUBLIC_KEY_SHA256,
        )
        _require_owner_agent_key(public_key)
        artifacts = _load_artifacts()
        archive = _build_archive(artifacts)
    except Command14HostError:
        return _host_failure("local-preflight-failed", power_off=False)
    try:
        result = _run_once(archive)
    except Command14HostError:
        return _host_failure("remote-transaction-uncertain", power_off=True)
    _emit_remote(result)
    if not _has_exact_success(result):
        return _host_failure("remote-transaction-failed", power_off=True)
    print("FRANK_COMMAND14_HOST_STATUS=pass")
    print("FRANK_COMMAND14_HOST_RECOVERY=power-off-required")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
