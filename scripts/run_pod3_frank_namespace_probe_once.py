#!/usr/bin/env python3
"""Run one reviewed, non-actuating Frank namespace validation.

This host-side wrapper performs one fixed SSH transaction. It builds an
in-memory archive of seven hash-pinned repository artifacts, streams that
archive to a root-owned directory below ``/run``, and keeps the upload and
the remote transaction under one cleanup owner.

The remote transaction starts only
``eight-local-frank-namespace-probe.service``. It never starts Frank,
Capybara, a hardware initializer, or a production unit.

This source does not grant live authority. The exact execution token is
accepted only after separate owner authorization.
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
import stat
import subprocess
import sys
import tarfile
from typing import Dict, Final, Mapping, Sequence, Tuple


EXECUTE_TOKEN: Final = "--execute-one-reviewed-frank-namespace-probe"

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

STAGE_ROOT: Final = "/run/eight-local-namespace-probe"
REMOTE_TRANSACTION: Final = (
    STAGE_ROOT + "/scripts/pod3_frank_namespace_transaction.sh"
)
MAX_ARTIFACT_BYTES: Final = 128 * 1024
SSH_TIMEOUT_SECONDS: Final = 120.0
MAX_REMOTE_OUTPUT_BYTES: Final = 128 * 1024

REPOSITORY_ROOT: Final = pathlib.Path(__file__).resolve().parents[1]

# The order is stable and becomes the archive order.
PINNED_ARTIFACTS: Final[
    Mapping[str, Tuple[str, int]]
] = {
    "scripts/pod3_frank_namespace_transaction.sh": (
        "8036183e8402aa87ec3634e6716f6b1a268f6b449952523659c52f44f36ad97e",
        0o755,
    ),
    "scripts/check_pod3_frank_namespace_once.py": (
        "5b9f24ca97316b9e1cc8338df20ff639ca641f4323172e33fb5eb3b13e5a2152",
        0o755,
    ),
    "systemd/eight-local-frank-runtime.service": (
        "1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228",
        0o644,
    ),
    "systemd/eight-local-frank-bridge.service": (
        "ff0742f69fd5200e04ef4d72ed8cb2399f5efbeadf22d4c1b1a8607b9d73c2e8",
        0o644,
    ),
    "systemd/eight-local-frank-hardware.service": (
        "9e6d41aaf627a9942d6821f630332459bef7cbe3e5a5bbd7079ffbe44097d8ee",
        0o644,
    ),
    "systemd/eight-local-frank-namespace-probe.service": (
        "a324e0d497f76187c1d0448f2b91494c6578f4ee1c8d072454926ff3ad2346a3",
        0o644,
    ),
    "systemd/eight-local-frank.service": (
        "9946c84b7a290af5f2425daadd0120b4f64866997ff7157305acf022e73de20a",
        0o644,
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


class FrankNamespaceRunnerError(RuntimeError):
    """The fixed host transaction could not be run safely."""


class FrankNamespaceRemoteError(FrankNamespaceRunnerError):
    """The target failed and returned bounded diagnostic streams."""

    def __init__(
        self,
        message: str,
        *,
        returncode: int,
        stdout: bytes,
        stderr: bytes,
    ) -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _safe_remote_diagnostic(data: bytes) -> str:
    if not data:
        return "<empty>"
    digest = hashlib.sha256(data).hexdigest()
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        return "<withheld-non-ascii sha256={}>".format(digest)
    if any(
        character not in {"\n", "\t"}
        and not 0x20 <= ord(character) <= 0x7E
        for character in text
    ):
        return "<withheld-control-bytes sha256={}>".format(digest)
    return text


def _emit_remote_diagnostics(error: FrankNamespaceRemoteError) -> None:
    print(
        "FNSP_RUNNER_REMOTE_RETURN_CODE={}".format(error.returncode),
        file=sys.stderr,
    )
    for label, data in (
        ("STDOUT", error.stdout),
        ("STDERR", error.stderr),
    ):
        print(
            "FNSP_RUNNER_REMOTE_{}_BEGIN".format(label),
            file=sys.stderr,
        )
        text = _safe_remote_diagnostic(data)
        sys.stderr.write(text)
        if not text.endswith("\n"):
            sys.stderr.write("\n")
        print(
            "FNSP_RUNNER_REMOTE_{}_END".format(label),
            file=sys.stderr,
        )


def _read_direct_pinned_file(
    path: pathlib.Path,
    *,
    expected_sha256: str,
    expected_mode: int,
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
            or stat.S_IMODE(before.st_mode) != expected_mode
            or before.st_size <= 0
            or before.st_size > MAX_ARTIFACT_BYTES
        ):
            raise FrankNamespaceRunnerError(
                "a pinned artifact has unsafe metadata"
            )
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                raise FrankNamespaceRunnerError(
                    "a pinned artifact was truncated"
                )
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(descriptor)
    except OSError as error:
        raise FrankNamespaceRunnerError(
            "a pinned artifact cannot be opened safely"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if (
        before.st_dev != after.st_dev
        or before.st_ino != after.st_ino
        or before.st_size != after.st_size
        or before.st_mtime_ns != after.st_mtime_ns
        or hashlib.sha256(data).hexdigest() != expected_sha256
    ):
        raise FrankNamespaceRunnerError(
            "a pinned artifact does not match its reviewed bytes"
        )
    return data


def _read_external_pin(
    path: pathlib.Path,
    expected_sha256: str,
) -> None:
    descriptor = None
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        result = os.fstat(descriptor)
        if not stat.S_ISREG(result.st_mode) or result.st_size > 64 * 1024:
            raise FrankNamespaceRunnerError(
                "an SSH trust artifact has unsafe metadata"
            )
        data = os.read(descriptor, result.st_size + 1)
    except OSError as error:
        raise FrankNamespaceRunnerError(
            "an SSH trust artifact cannot be opened safely"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if (
        len(data) != result.st_size
        or hashlib.sha256(data).hexdigest() != expected_sha256
    ):
        raise FrankNamespaceRunnerError(
            "an SSH trust artifact does not match its reviewed hash"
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
        raise FrankNamespaceRunnerError(
            "the owner SSH agent cannot be inspected"
        ) from error
    if result.returncode != 0 or len(result.stdout) > 64 * 1024:
        raise FrankNamespaceRunnerError(
            "the owner SSH agent is unavailable"
        )
    fingerprints = []
    for line in result.stdout.decode("ascii", errors="strict").splitlines():
        fields = line.split()
        if len(fields) >= 2:
            fingerprints.append(fields[1])
    if fingerprints.count(OWNER_AGENT_FINGERPRINT) != 1:
        raise FrankNamespaceRunnerError(
            "the reviewed owner SSH identity is not uniquely loaded"
        )


def _load_artifacts() -> Dict[str, bytes]:
    loaded = {}
    for relative, (expected_hash, expected_mode) in PINNED_ARTIFACTS.items():
        loaded[relative] = _read_direct_pinned_file(
            REPOSITORY_ROOT / relative,
            expected_sha256=expected_hash,
            expected_mode=expected_mode,
        )
    return loaded


def _build_archive(artifacts: Mapping[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.USTAR_FORMAT,
    ) as archive:
        for relative, (_, expected_mode) in PINNED_ARTIFACTS.items():
            data = artifacts[relative]
            info = tarfile.TarInfo(relative)
            info.size = len(data)
            info.mode = expected_mode
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _bootstrap_source() -> str:
    checks = []
    for relative, (expected_hash, _) in PINNED_ARTIFACTS.items():
        checks.extend(
            (
                expected_hash,
                "{}/{}".format(STAGE_ROOT, relative),
            )
        )
    quoted_checks = " \\\n    ".join(
        "'{}'".format(value) for value in checks
    )
    return """set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL
STAGE='{stage}'
CLEANUP_FAILED=0

remove_file() {{
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ -d "$path" ] && [ ! -L "$path" ]; then
            CLEANUP_FAILED=1
            return
        fi
        unlink "$path" || CLEANUP_FAILED=1
    fi
}}

remove_dir() {{
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ ! -d "$path" ] || [ -L "$path" ]; then
            CLEANUP_FAILED=1
            return
        fi
        rmdir "$path" || CLEANUP_FAILED=1
    fi
}}

bootstrap_cleanup() {{
    original_status=$?
    trap - EXIT HUP INT TERM
    set +e
    remove_file "$STAGE/scripts/pod3_frank_namespace_transaction.sh"
    remove_file "$STAGE/scripts/check_pod3_frank_namespace_once.py"
    remove_dir "$STAGE/scripts"
    remove_file "$STAGE/systemd/eight-local-frank-runtime.service"
    remove_file "$STAGE/systemd/eight-local-frank-bridge.service"
    remove_file "$STAGE/systemd/eight-local-frank-hardware.service"
    remove_file "$STAGE/systemd/eight-local-frank-namespace-probe.service"
    remove_file "$STAGE/systemd/eight-local-frank.service"
    remove_dir "$STAGE/systemd"
    remove_dir "$STAGE"
    if [ "$CLEANUP_FAILED" -ne 0 ]; then
        printf 'FNSP_BOOTSTRAP_CLEANUP=failed-power-cycle-required\\n' >&2
        exit 1
    fi
    exit "$original_status"
}}

trap bootstrap_cleanup EXIT HUP INT TERM
[ ! -e "$STAGE" ]
[ ! -L "$STAGE" ]
install -d -m 0700 "$STAGE"
tar -xf - -C "$STAGE"
printf '%s  %s\\n' \\
    {checks} \\
    | sha256sum -c - >/dev/null
/bin/sh '{transaction}'
""".format(
        stage=STAGE_ROOT,
        checks=quoted_checks,
        transaction=REMOTE_TRANSACTION,
    )


def _ssh_argv(bootstrap: str) -> Tuple[str, ...]:
    return (
        SSH_EXECUTABLE,
        *SSH_OPTIONS,
        SSH_DESTINATION,
        "sudo -n /bin/sh -c '{}'".format(
            bootstrap.replace("'", "'\"'\"'")
        ),
    )


def _run_once(archive: bytes) -> Tuple[bytes, bytes]:
    bootstrap = _bootstrap_source()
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
        raise FrankNamespaceRunnerError(
            "the fixed SSH transaction exceeded its deadline; "
            "power-cycle the Pod before retry"
        ) from error
    except OSError as error:
        raise FrankNamespaceRunnerError(
            "the fixed SSH transaction could not start"
        ) from error
    if (
        len(result.stdout) > MAX_REMOTE_OUTPUT_BYTES
        or len(result.stderr) > MAX_REMOTE_OUTPUT_BYTES
    ):
        raise FrankNamespaceRunnerError(
            "the fixed SSH transaction exceeded its output bound"
        )
    if result.returncode != 0:
        raise FrankNamespaceRemoteError(
            "the target namespace transaction failed; "
            "bounded diagnostics follow",
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    required = (
        b"FNSP_TRANSACTION_STATUS=pass\n",
        b"FNSP_STATUS=pass\n",
        b"FNSP_TRANSACTION_CLEANUP=pass\n",
    )
    if any(result.stdout.count(marker) != 1 for marker in required):
        raise FrankNamespaceRemoteError(
            "the target namespace transaction returned incomplete evidence; "
            "bounded diagnostics follow",
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    return result.stdout, result.stderr


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        print(
            "usage: run_pod3_frank_namespace_probe_once.py "
            + EXECUTE_TOKEN,
            file=sys.stderr,
        )
        return 64
    try:
        _read_external_pin(KNOWN_HOSTS, KNOWN_HOSTS_SHA256)
        _read_external_pin(OWNER_PUBLIC_KEY, OWNER_PUBLIC_KEY_SHA256)
        _require_owner_agent_identity()
        artifacts = _load_artifacts()
        archive = _build_archive(artifacts)
        stdout, stderr = _run_once(archive)
    except FrankNamespaceRemoteError as error:
        print("FNSP_RUNNER_STATUS=failed", file=sys.stderr)
        print("FNSP_RUNNER_ERROR={}".format(error), file=sys.stderr)
        _emit_remote_diagnostics(error)
        return 1
    except (FrankNamespaceRunnerError, UnicodeDecodeError) as error:
        print("FNSP_RUNNER_STATUS=failed", file=sys.stderr)
        print("FNSP_RUNNER_ERROR={}".format(error), file=sys.stderr)
        return 1
    sys.stdout.buffer.write(stdout)
    if stderr:
        sys.stderr.buffer.write(stderr)
    sys.stdout.buffer.write(b"FNSP_RUNNER_STATUS=pass\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
