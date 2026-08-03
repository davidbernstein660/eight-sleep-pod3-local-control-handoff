#!/usr/bin/env python3
"""Stage and run one reviewed Frank control update transaction.

The host wrapper reuses the pinned command-14 SSH boundary, pins the exact
reviewed update transaction and artifact set, stages them under /run on the
Pod, executes the single fixed token, and accepts only the fixed
identity-free output allowlist.  It accepts no deployment value from argv
and stages no broker credential: the update transaction only replaces
already-reviewed artifacts over known baselines and validates owned prime.

This source grants no live authority.  Its exact token is accepted only
after fresh owner authorization for one powered session.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import os
import pathlib
import re
import shlex
import stat
import subprocess
import sys
import tarfile
from types import ModuleType
from typing import Final, Sequence, Tuple


EXECUTE_TOKEN: Final = "--execute-one-reviewed-frank-control-update"

REPOSITORY_ROOT: Final = pathlib.Path(__file__).resolve().parents[1]
SSH_BOUNDARY_SOURCE: Final = (
    REPOSITORY_ROOT / "scripts/run_pod3_frank_installed_command14_once.py"
)
SSH_BOUNDARY_SOURCE_SHA256: Final = "175d57d16e9af58b4cab9294e88c3a98b441e85cd53d13cfa4ece19695a0790e"
TRANSACTION_SOURCE: Final = (
    REPOSITORY_ROOT / "scripts/update_pod3_frank_control_once.py"
)
TRANSACTION_SHA256: Final = "e4a4a7612e0780a413196ff03a59713867a8ca671bb183535feb1d4f504e7c38"

REMOTE_STAGE: Final = "/run/eight-local-control-update-stage"
REMOTE_TRANSACTION: Final = "/run/eight-local-control-update-once.py"
TRANSACTION_MEMBER: Final = "update-pod3-frank-control-once.py"

MAX_SOURCE_BYTES: Final = 256 * 1024
MAX_ARCHIVE_BYTES: Final = 2 * 1024 * 1024
MAX_REMOTE_OUTPUT_BYTES: Final = 32 * 1024
REMOTE_TRANSACTION_TIMEOUT_SECONDS: Final = 600
REMOTE_KILL_AFTER_SECONDS: Final = 60
SSH_TIMEOUT_SECONDS: Final = 720.0

ALLOWLISTED_REMOTE_LINE: Final = re.compile(
    rb"FRANK_CONTROL_UPDATE_[A-Z0-9_]+=[a-z0-9-]+\n"
)


class FrankControlUpdateHostError(RuntimeError):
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
            raise FrankControlUpdateHostError("unsafe source metadata")
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                raise FrankControlUpdateHostError("source was truncated")
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(descriptor)
    except OSError as error:
        raise FrankControlUpdateHostError("source open failed") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not _same_read(before, after):
        raise FrankControlUpdateHostError("source changed while read")
    return data


def _load_pinned_module(
    path: pathlib.Path,
    expected_sha256: str,
    module_name: str,
) -> tuple[bytes, ModuleType]:
    source = _read_direct_file(path, maximum=MAX_SOURCE_BYTES)
    if hashlib.sha256(source).hexdigest() != expected_sha256:
        raise FrankControlUpdateHostError("pinned source hash mismatch")
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise FrankControlUpdateHostError("pinned source could not load")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except BaseException as error:
        raise FrankControlUpdateHostError(
            "pinned source import failed"
        ) from error
    return source, module


def _load_reviewed_ssh_boundary() -> ModuleType:
    _source, module = _load_pinned_module(
        SSH_BOUNDARY_SOURCE,
        SSH_BOUNDARY_SOURCE_SHA256,
        "_reviewed_command14_ssh_boundary_for_update",
    )
    if (
        getattr(module, "SSH_EXECUTABLE", None) != "/usr/bin/ssh"
        or getattr(module, "SSH_ADD_EXECUTABLE", None) != "/usr/bin/ssh-add"
    ):
        raise FrankControlUpdateHostError("SSH boundary constants mismatch")
    return module


def _load_reviewed_transaction() -> tuple[bytes, ModuleType]:
    source, module = _load_pinned_module(
        TRANSACTION_SOURCE,
        TRANSACTION_SHA256,
        "_reviewed_control_update_transaction",
    )
    if getattr(module, "EXECUTE_TOKEN", None) != EXECUTE_TOKEN:
        raise FrankControlUpdateHostError("transaction token mismatch")
    return source, module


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
    except BaseException as error:
        raise FrankControlUpdateHostError(
            "SSH trust preconditions failed"
        ) from error


def _build_archive(
    transaction: bytes,
    module: ModuleType,
) -> tuple[bytes, tuple[str, ...]]:
    payload_names = tuple(sorted(module.ARTIFACTS))
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.USTAR_FORMAT,
    ) as archive:
        # The payload directory must be an explicit archive member: tar
        # would otherwise auto-create it with umask-derived permissions and
        # the remote bootstrap's exact 0700 metadata gate fails closed.
        directory = tarfile.TarInfo("payload")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o700
        directory.uid = 0
        directory.gid = 0
        directory.uname = "root"
        directory.gname = "root"
        directory.mtime = 0
        archive.addfile(directory)

        def add(name: str, data: bytes) -> None:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            member.mode = 0o600
            member.uid = 0
            member.gid = 0
            member.uname = "root"
            member.gname = "root"
            member.mtime = 0
            archive.addfile(member, io.BytesIO(data))

        add(TRANSACTION_MEMBER, transaction)
        for basename in payload_names:
            expected_hash, _destination, _mode = module.ARTIFACTS[basename]
            # Unit files live beside the sources they supervise, not in the
            # script directory; the destination in the pinned inventory is
            # the authority for which is which.
            source_directory = (
                "systemd" if basename.endswith(".service") else "scripts"
            )
            data = _read_direct_file(
                REPOSITORY_ROOT / source_directory / basename,
                maximum=MAX_SOURCE_BYTES,
            )
            if hashlib.sha256(data).hexdigest() != expected_hash:
                raise FrankControlUpdateHostError(
                    "artifact pin mismatch before staging"
                )
            add("payload/" + basename, data)
    archive_bytes = buffer.getvalue()
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise FrankControlUpdateHostError("archive exceeds its fixed bound")
    return archive_bytes, payload_names


def _bootstrap_source(payload_names: Sequence[str]) -> str:
    transaction_hash = TRANSACTION_SHA256
    remove_payload = "\n".join(
        '        remove_file "$PAYLOAD/{}"'.format(name)
        for name in payload_names
    )
    metadata = "\n".join(
        '[ "$(stat -c \'%a:%u:%g:%F\' "$PAYLOAD/{name}")" = '
        '"600:0:0:regular file" ]'.format(name=name)
        for name in payload_names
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
        printf 'FRANK_CONTROL_UPDATE_STAGE_CLEANUP=failed\\n' >&4
        exit 1
    fi
    printf 'FRANK_CONTROL_UPDATE_STAGE_CLEANUP=pass\\n' >&3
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
install -d -o 0 -g 0 -m 0700 "$STAGE"
STAGE_OWNED=1
[ "$(stat -c '%a:%u:%g:%F' "$STAGE")" = "700:0:0:directory" ]
tar -xf - -C "$STAGE"
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 -type f | wc -l)" -eq 1 ]
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 -type d | wc -l)" -eq 1 ]
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 ! -type f ! -type d | wc -l)" \
    -eq 0 ]
[ "$(find "$PAYLOAD" -mindepth 1 -maxdepth 1 -type f | wc -l)" -eq \
{payload_count} ]
[ "$(find "$PAYLOAD" -mindepth 1 -maxdepth 1 ! -type f | wc -l)" -eq 0 ]
[ "$(stat -c '%a:%u:%g:%F' "$PAYLOAD")" = "700:0:0:directory" ]
[ ! -L "$STAGE/{transaction_member}" ]
[ "$(stat -c '%a:%u:%g:%F' "$STAGE/{transaction_member}")" = \
"600:0:0:regular file" ]
{metadata}
echo "{transaction_hash}  $STAGE/{transaction_member}" | sha256sum -c - \
    >/dev/null
install -o 0 -g 0 -m 0700 \
    "$STAGE/{transaction_member}" "$TRANSACTION"
TRANSACTION_OWNED=1
[ ! -L "$TRANSACTION" ]
[ "$(stat -c '%a:%u:%g:%F' "$TRANSACTION")" = \
"700:0:0:regular file" ]
echo "{transaction_hash}  $TRANSACTION" | sha256sum -c - >/dev/null
timeout -k {kill_after} {transaction_timeout} \
    /usr/bin/python3 -B "$TRANSACTION" {token} >&3 2>&4 &
REMOTE_COMMAND_PID=$!
remote_status=0
wait "$REMOTE_COMMAND_PID" || remote_status=$?
REMOTE_COMMAND_PID=
[ "$remote_status" -eq 0 ] || exit "$remote_status"
""".format(
        stage=shlex.quote(REMOTE_STAGE),
        transaction=shlex.quote(REMOTE_TRANSACTION),
        remove_payload=remove_payload,
        transaction_member=TRANSACTION_MEMBER,
        metadata=metadata,
        transaction_hash=transaction_hash,
        payload_count=len(payload_names),
        kill_after=REMOTE_KILL_AFTER_SECONDS,
        transaction_timeout=REMOTE_TRANSACTION_TIMEOUT_SECONDS,
        token=shlex.quote(EXECUTE_TOKEN),
    )


def _value_allowlist(module: ModuleType) -> dict[bytes, frozenset]:
    failures = frozenset(
        reason.encode("ascii") for reason in module.FAILURE_REASONS
    )
    passfail = frozenset({b"not-run", b"pass"})
    return {
        b"EVIDENCE": frozenset({b"failed", b"not-run", b"retained-bounded"}),
        b"FAILURE": failures,
        b"FINAL_STOP": frozenset({b"failed", b"not-run", b"pass"}),
        b"INSTALL": passfail,
        b"LAST_STAGE": frozenset(
            {
                b"install",
                b"pass",
                b"preflight",
                b"restart",
                b"stop",
                b"verify",
            }
        ),
        b"PREFLIGHT": passfail,
        b"VERIFY": passfail,
        b"RECOVERY": frozenset({b"power-off-required"}),
        b"RESTART": passfail,
        b"STATUS": frozenset({b"failed", b"pass"}),
        b"STOP": passfail,
        b"STAGE_CLEANUP": frozenset({b"failed", b"pass"}),
    }


def _remote_output_is_allowlisted(
    data: bytes,
    module: ModuleType,
) -> bool:
    if not data:
        return True
    if len(data) > MAX_REMOTE_OUTPUT_BYTES or not data.endswith(b"\n"):
        return False
    allowlist = _value_allowlist(module)
    prefix = b"FRANK_CONTROL_UPDATE_"
    for line in data.splitlines():
        if ALLOWLISTED_REMOTE_LINE.fullmatch(line + b"\n") is None:
            return False
        key, value = line[len(prefix):].split(b"=", 1)
        if key not in allowlist or value not in allowlist[key]:
            return False
    return True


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


def _run_once(
    archive: bytes,
    payload_names: Sequence[str],
    ssh_boundary: ModuleType,
) -> subprocess.CompletedProcess:
    bootstrap = _bootstrap_source(payload_names)
    syntax = subprocess.run(
        ["/bin/sh", "-n"],
        input=bootstrap.encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if syntax.returncode != 0:
        raise FrankControlUpdateHostError("remote staging syntax failed")
    try:
        return subprocess.run(
            _ssh_argv(bootstrap, ssh_boundary),
            input=archive,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=SSH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise FrankControlUpdateHostError(
            "remote transaction timed out"
        ) from error


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] != EXECUTE_TOKEN:
        print(
            "FRANK_CONTROL_UPDATE_HOST_STATUS=failed",
            file=sys.stderr,
        )
        print(
            "FRANK_CONTROL_UPDATE_HOST_REASON=execution-token-required",
            file=sys.stderr,
        )
        return 64
    if os.geteuid() != 0:
        print(
            "FRANK_CONTROL_UPDATE_HOST_STATUS=failed",
            file=sys.stderr,
        )
        print(
            "FRANK_CONTROL_UPDATE_HOST_REASON=root-required",
            file=sys.stderr,
        )
        return 1
    try:
        ssh_boundary = _load_reviewed_ssh_boundary()
        _require_ssh_trust(ssh_boundary)
        transaction, module = _load_reviewed_transaction()
        archive, payload_names = _build_archive(transaction, module)
        result = _run_once(archive, payload_names, ssh_boundary)
    except FrankControlUpdateHostError as error:
        print(
            "FRANK_CONTROL_UPDATE_HOST_STATUS=failed",
            file=sys.stderr,
        )
        print(
            "FRANK_CONTROL_UPDATE_HOST_REASON=local-preflight-failed",
            file=sys.stderr,
        )
        print(
            "FRANK_CONTROL_UPDATE_HOST_RECOVERY=power-off-required",
            file=sys.stderr,
        )
        del error
        return 1
    stdout_ok = _remote_output_is_allowlisted(result.stdout, module)
    stderr_ok = _remote_output_is_allowlisted(result.stderr, module)
    if stdout_ok:
        sys.stdout.write(result.stdout.decode("ascii", errors="strict"))
    if stderr_ok and result.stderr:
        sys.stderr.write(result.stderr.decode("ascii", errors="strict"))
    if (
        result.returncode != 0
        or not stdout_ok
        or not stderr_ok
        or b"FRANK_CONTROL_UPDATE_STATUS=pass\n" not in result.stdout
    ):
        print("FRANK_CONTROL_UPDATE_HOST_STATUS=failed")
        print("FRANK_CONTROL_UPDATE_HOST_REASON=remote-transaction-failed")
        print(
            "FRANK_CONTROL_UPDATE_HOST_REMOTE_EXIT={}".format(
                int(result.returncode)
            )
        )
        print("FRANK_CONTROL_UPDATE_HOST_RECOVERY=power-off-required")
        return 1
    print("FRANK_CONTROL_UPDATE_HOST_STATUS=pass")
    print("FRANK_CONTROL_UPDATE_HOST_RECOVERY=power-off-required")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
