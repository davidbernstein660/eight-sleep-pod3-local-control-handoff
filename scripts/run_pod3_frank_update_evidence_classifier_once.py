#!/usr/bin/env python3
"""Run one reviewed, read-only classification of retained update evidence.

The host wrapper reuses the pinned command-14 SSH boundary, pins the exact
classifier source, streams it to the Pod over stdin, and accepts only the
fixed identity-free summary vocabulary.  It stages no file, installs
nothing, starts or stops no service, and performs no actuation.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import pathlib
import re
import stat
import subprocess
import sys
from types import ModuleType
from typing import Final, Mapping


EXECUTE_TOKEN: Final = "--run-reviewed-update-evidence-classifier"
REMOTE_EXECUTE_TOKEN: Final = "--classify-reviewed-update-evidence"

REPOSITORY_ROOT: Final = pathlib.Path(__file__).resolve().parents[1]
SSH_BOUNDARY_SOURCE: Final = (
    REPOSITORY_ROOT / "scripts/run_pod3_frank_installed_command14_once.py"
)
SSH_BOUNDARY_SOURCE_SHA256: Final = "175d57d16e9af58b4cab9294e88c3a98b441e85cd53d13cfa4ece19695a0790e"
CLASSIFIER_SOURCE: Final = (
    REPOSITORY_ROOT / "scripts/classify_pod3_frank_update_evidence_once.py"
)
CLASSIFIER_SOURCE_SHA256: Final = "bebf0357b19a198f000c6a8fbad53f0fe9bb29e13f700687c36ceb4d478f7aaa"

MAX_SOURCE_BYTES: Final = 256 * 1024
MAX_REMOTE_OUTPUT_BYTES: Final = 4096
SSH_TIMEOUT_SECONDS: Final = 60.0

LINE_PATTERN: Final = re.compile(
    rb"FRANK_UPDATE_EVIDENCE_([A-Z0-9_]+)=([a-z0-9-]+)\n"
)
BUCKETS: Final = frozenset({"zero", "one", "few", "many"})
LINE_BUCKETS: Final = frozenset(
    {"zero", "upto-fifty", "upto-three-hundred", "over-three-hundred"}
)
PRESENCE: Final = frozenset({"absent", "present"})
EXPECTED_VALUES: Final[Mapping[str, frozenset]] = {
    "CLASSIFIER_SCHEMA": frozenset({"1"}),
    "CLASSIFIER_STATUS": frozenset({"pass"}),
    "FOREIGN_LINES": LINE_BUCKETS,
    "KEYWORD_FAULT": BUCKETS,
    "KEYWORD_FIRMWARE": BUCKETS,
    "KEYWORD_PRIME": BUCKETS,
    "KEYWORD_PUMP": BUCKETS,
    "KEYWORD_REJECTION": BUCKETS,
    "KEYWORD_WATER": BUCKETS,
    "LINES": LINE_BUCKETS,
    "OWN_NATIVE_FAILURE": PRESENCE,
    "OWN_PRIME_MISMATCH": PRESENCE,
}


class EvidenceHostError(RuntimeError):
    """The fixed host classification could not proceed safely."""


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


def _load_reviewed_ssh_boundary() -> ModuleType:
    source = _read_direct_file(
        SSH_BOUNDARY_SOURCE,
        maximum=MAX_SOURCE_BYTES,
    )
    if hashlib.sha256(source).hexdigest() != SSH_BOUNDARY_SOURCE_SHA256:
        raise EvidenceHostError("SSH boundary source hash mismatch")
    spec = importlib.util.spec_from_file_location(
        "_reviewed_command14_ssh_boundary_for_evidence",
        SSH_BOUNDARY_SOURCE,
    )
    if spec is None or spec.loader is None:
        raise EvidenceHostError("SSH boundary source could not load")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except BaseException as error:
        raise EvidenceHostError("SSH boundary import failed") from error
    if (
        getattr(module, "SSH_EXECUTABLE", None) != "/usr/bin/ssh"
        or getattr(module, "SSH_ADD_EXECUTABLE", None) != "/usr/bin/ssh-add"
    ):
        raise EvidenceHostError("SSH boundary constants mismatch")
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
    except BaseException as error:
        raise EvidenceHostError("SSH trust preconditions failed") from error


def _run_remote(
    classifier_source: bytes,
    ssh_boundary: ModuleType,
) -> subprocess.CompletedProcess:
    argv = (
        ssh_boundary.SSH_EXECUTABLE,
        *ssh_boundary.SSH_OPTIONS,
        ssh_boundary.SSH_DESTINATION,
        "sudo -n /usr/bin/python3 -B - " + REMOTE_EXECUTE_TOKEN,
    )
    try:
        return subprocess.run(
            argv,
            input=classifier_source,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=SSH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise EvidenceHostError(
            "remote classifier deadline expired"
        ) from error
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
    if set(values) != set(EXPECTED_VALUES):
        raise EvidenceHostError("remote summary keys failed")
    for key, allowed in EXPECTED_VALUES.items():
        if values[key] not in allowed:
            raise EvidenceHostError("remote summary values failed")
    return values


def _emit_failure(reason: str) -> int:
    print("FRANK_UPDATE_EVIDENCE_HOST_STATUS=failed", file=sys.stderr)
    print(
        "FRANK_UPDATE_EVIDENCE_HOST_REASON={}".format(reason),
        file=sys.stderr,
    )
    print(
        "FRANK_UPDATE_EVIDENCE_HOST_RECOVERY=no-target-change",
        file=sys.stderr,
    )
    return 1


def main(argv) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        return _emit_failure("execution-token-required")
    if os.geteuid() != 0:
        return _emit_failure("root-required")
    try:
        ssh_boundary = _load_reviewed_ssh_boundary()
        _require_ssh_trust(ssh_boundary)
        classifier_source = _read_direct_file(
            CLASSIFIER_SOURCE,
            maximum=MAX_SOURCE_BYTES,
        )
        if (
            hashlib.sha256(classifier_source).hexdigest()
            != CLASSIFIER_SOURCE_SHA256
        ):
            raise EvidenceHostError("classifier source hash mismatch")
        result = _run_remote(classifier_source, ssh_boundary)
        if result.returncode != 0 or result.stderr:
            raise EvidenceHostError("remote classifier failed")
        values = _parse_summary(result.stdout)
    except EvidenceHostError as error:
        del error
        return _emit_failure("classification-failed")
    sys.stdout.write(result.stdout.decode("ascii", errors="strict"))
    print("FRANK_UPDATE_EVIDENCE_HOST_STATUS=pass")
    print("FRANK_UPDATE_EVIDENCE_HOST_RECOVERY=no-target-change")
    del values
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
