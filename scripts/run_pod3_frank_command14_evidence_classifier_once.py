#!/usr/bin/env python3
"""Run one fixed-output classifier against retained command-14 evidence.

The reviewed classifier source is streamed directly to the target Python
interpreter. Raw evidence never enters SSH; only an exact, bounded ten-line
summary is accepted or emitted. This source grants no Pod power or execution
authority.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import stat
import subprocess
import sys
from typing import Final, Mapping, Sequence, Tuple


EXECUTE_TOKEN: Final = "--run-reviewed-command14-evidence-classifier"
REMOTE_EXECUTE_TOKEN: Final = "--classify-reviewed-command14-evidence"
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
CLASSIFIER_SOURCE: Final = (
    REPOSITORY_ROOT
    / "scripts"
    / "classify_pod3_frank_command14_evidence.py"
)
CLASSIFIER_SOURCE_SHA256: Final = (
    "c49c262e5887361dd168aadc087d3e09944afd04078256452829018a899a65e3"
)
MAX_CLASSIFIER_BYTES: Final = 32 * 1024
MAX_REMOTE_OUTPUT_BYTES: Final = 4096
SSH_TIMEOUT_SECONDS: Final = 30.0
REMOTE_COMMAND: Final = (
    "sudo -n /usr/bin/python3 -B - "
    + REMOTE_EXECUTE_TOKEN
)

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
    "GlobalKnownHostsFile=/dev/null",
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
    "ServerAliveCountMax=2",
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

COUNT_KEYS: Final = (
    "FRANK_COMMAND14_EVIDENCE_POLL_PROTOCOL_COUNT",
    "FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT",
    "FRANK_COMMAND14_EVIDENCE_FATAL_PROTOCOL_COUNT",
    "FRANK_COMMAND14_EVIDENCE_FATAL_TRANSPORT_COUNT",
    "FRANK_COMMAND14_EVIDENCE_FATAL_SERVICE_BOUNDARY_COUNT",
    "FRANK_COMMAND14_EVIDENCE_FATAL_OPERATING_SYSTEM_COUNT",
)
COUNT_CATEGORIES: Final = {
    "FRANK_COMMAND14_EVIDENCE_POLL_PROTOCOL_COUNT": "protocol",
    "FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT": "transport",
    "FRANK_COMMAND14_EVIDENCE_FATAL_PROTOCOL_COUNT": "protocol",
    "FRANK_COMMAND14_EVIDENCE_FATAL_TRANSPORT_COUNT": "transport",
    "FRANK_COMMAND14_EVIDENCE_FATAL_SERVICE_BOUNDARY_COUNT": (
        "service-boundary"
    ),
    "FRANK_COMMAND14_EVIDENCE_FATAL_OPERATING_SYSTEM_COUNT": (
        "operating-system"
    ),
}
EXPECTED_KEYS: Final = frozenset(
    (
        "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA",
        "FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS",
        "FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE",
        *COUNT_KEYS,
        "FRANK_COMMAND14_EVIDENCE_CLASSIFICATION",
    )
)
LINE_PATTERN: Final = re.compile(rb"([A-Z0-9_]+)=([a-z0-9-]+)\n")
CLASSIFICATIONS: Final = frozenset(
    (
        "protocol",
        "transport",
        "service-boundary",
        "operating-system",
        "mixed",
        "indeterminate",
    )
)


class EvidenceHostError(RuntimeError):
    """The fixed host or remote classifier boundary failed closed."""


def _same_read(before: os.stat_result, after: os.stat_result) -> bool:
    return (
        before.st_dev == after.st_dev
        and before.st_ino == after.st_ino
        and before.st_size == after.st_size
        and before.st_mtime_ns == after.st_mtime_ns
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
            raise EvidenceHostError("unsafe source metadata")
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                raise EvidenceHostError("source was truncated")
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(descriptor)
    except OSError as error:
        raise EvidenceHostError("source open failed") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not _same_read(before, after):
        raise EvidenceHostError("source changed while read")
    return data


def _require_pin(
    path: pathlib.Path,
    expected_sha256: str,
    *,
    maximum: int,
) -> bytes:
    data = _read_direct_file(path, maximum=maximum)
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise EvidenceHostError("source pin mismatch")
    return data


def _public_key_identity(public_key: bytes) -> Tuple[bytes, bytes]:
    fields = public_key.strip().split()
    if len(fields) < 2 or not fields[0] or not fields[1]:
        raise EvidenceHostError("owner public key is malformed")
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
        raise EvidenceHostError("SSH agent inspection failed") from error
    if (
        result.returncode != 0
        or len(result.stdout) > 64 * 1024
        or len(result.stderr) > 64 * 1024
    ):
        raise EvidenceHostError("SSH agent is unavailable")
    expected = _public_key_identity(public_key)
    matches = 0
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 2 and (fields[0], fields[1]) == expected:
            matches += 1
    if matches != 1:
        raise EvidenceHostError("owner key is not uniquely loaded")


def _ssh_argv() -> Tuple[str, ...]:
    return (
        SSH_EXECUTABLE,
        *SSH_OPTIONS,
        SSH_DESTINATION,
        REMOTE_COMMAND,
    )


def _run_remote(classifier_source: bytes) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            _ssh_argv(),
            input=classifier_source,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=SSH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise EvidenceHostError("remote classifier deadline expired") from error
    except OSError as error:
        raise EvidenceHostError("SSH process failed to start") from error


def _parse_summary(data: bytes) -> Mapping[str, str]:
    if (
        not data
        or len(data) > MAX_REMOTE_OUTPUT_BYTES
        or not data.endswith(b"\n")
    ):
        raise EvidenceHostError("remote summary framing failed")
    values = {}
    for raw_line in data.splitlines(keepends=True):
        match = LINE_PATTERN.fullmatch(raw_line)
        if match is None:
            raise EvidenceHostError("remote summary line failed")
        key = match.group(1).decode("ascii")
        value = match.group(2).decode("ascii")
        if key in values:
            raise EvidenceHostError("remote summary key repeated")
        values[key] = value
    if set(values) != EXPECTED_KEYS:
        raise EvidenceHostError("remote summary keys failed")
    if (
        values["FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA"] != "1"
        or values["FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS"] != "pass"
        or values["FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE"]
        != "not-retained"
        or values["FRANK_COMMAND14_EVIDENCE_CLASSIFICATION"]
        not in CLASSIFICATIONS
    ):
        raise EvidenceHostError("remote summary values failed")
    for key in COUNT_KEYS:
        raw_count = values[key]
        if (
            not raw_count.isascii()
            or not raw_count.isdecimal()
            or str(int(raw_count, 10)) != raw_count
            or not 0 <= int(raw_count, 10) <= 200
        ):
            raise EvidenceHostError("remote summary count failed")
    categories = {
        COUNT_CATEGORIES[key]
        for key in COUNT_KEYS
        if int(values[key], 10) > 0
    }
    if not categories:
        expected_classification = "indeterminate"
    elif len(categories) == 1:
        expected_classification = next(iter(categories))
    else:
        expected_classification = "mixed"
    if (
        values["FRANK_COMMAND14_EVIDENCE_CLASSIFICATION"]
        != expected_classification
    ):
        raise EvidenceHostError("remote summary classification failed")
    return values


def _emit_failure(reason: str) -> int:
    print("FRANK_COMMAND14_EVIDENCE_HOST_STATUS=failed", file=sys.stderr)
    print(
        "FRANK_COMMAND14_EVIDENCE_HOST_REASON={}".format(reason),
        file=sys.stderr,
    )
    print(
        "FRANK_COMMAND14_EVIDENCE_HOST_RECOVERY=no-target-change",
        file=sys.stderr,
    )
    return 1


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        return _emit_failure("invalid-arguments") + 63
    try:
        if os.geteuid() != 0:
            raise EvidenceHostError("host runner is not root")
        _require_pin(
            KNOWN_HOSTS,
            KNOWN_HOSTS_SHA256,
            maximum=64 * 1024,
        )
        public_key = _require_pin(
            OWNER_PUBLIC_KEY,
            OWNER_PUBLIC_KEY_SHA256,
            maximum=64 * 1024,
        )
        _require_owner_agent_key(public_key)
        classifier_source = _require_pin(
            CLASSIFIER_SOURCE,
            CLASSIFIER_SOURCE_SHA256,
            maximum=MAX_CLASSIFIER_BYTES,
        )
        compile(
            classifier_source,
            str(CLASSIFIER_SOURCE),
            "exec",
            dont_inherit=True,
        )
    except (EvidenceHostError, SyntaxError):
        return _emit_failure("local-preflight-failed")

    try:
        result = _run_remote(classifier_source)
        if result.returncode != 0 or result.stderr:
            raise EvidenceHostError("remote classifier failed")
        _parse_summary(result.stdout)
    except EvidenceHostError:
        return _emit_failure("remote-classifier-failed")

    sys.stdout.buffer.write(result.stdout)
    sys.stdout.buffer.flush()
    print("FRANK_COMMAND14_EVIDENCE_HOST_STATUS=pass")
    print("FRANK_COMMAND14_EVIDENCE_HOST_RECOVERY=no-target-change")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
