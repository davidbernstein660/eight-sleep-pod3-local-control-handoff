#!/usr/bin/env python3
"""Classify retained update evidence without disclosing raw journal data.

The fixed evidence file from the control update transaction is opened
through no-follow directory descriptors.  Only fixed bucketed counts of
exact case-insensitive keywords in non-repository journal lines are
emitted — the goal is to learn whether stock Frank's own firmware log
lines say anything about the inert native prime command.  No journal
content, timestamps, unit names, or identity ever cross this boundary.
"""

import os
import pathlib
import stat
import sys


EXECUTE_TOKEN = "--classify-reviewed-update-evidence"
EVIDENCE_PATH = pathlib.Path(
    "/etc/eight-local/private/control-update-evidence/latest-journal.log"
)
MAX_EVIDENCE_BYTES = 256 * 1024
MAX_LINES = 2000

# Lines this repository's own services print are excluded from keyword
# counting so the classification reflects foreign (stock/systemd) lines.
OWN_LINE_MARKERS = (
    b"FRANK_CONTROL_",
    b"FRANK_PRIME_",
    b"FRANK_EXPIRY_",
    b"FRANK_MQTT_",
)

KEYWORDS = (
    ("PRIME", (b"prime",)),
    ("PUMP", (b"pump",)),
    ("WATER", (b"water",)),
    ("FIRMWARE", (b"fw:",)),
    (
        "REJECTION",
        (b"unsupported", b"unknown", b"invalid", b"not supported"),
    ),
    ("FAULT", (b"error", b"failed")),
)

LINE_BUCKETS = (
    (0, "zero"),
    (50, "upto-fifty"),
    (300, "upto-three-hundred"),
)
COUNT_BUCKETS = (
    (0, "zero"),
    (1, "one"),
    (5, "few"),
)


class EvidenceClassifierError(RuntimeError):
    """The protected evidence boundary could not be proved."""


def _same_read(before, after):
    return (
        before.st_dev == after.st_dev
        and before.st_ino == after.st_ino
        and before.st_size == after.st_size
        and before.st_mtime_ns == after.st_mtime_ns
    )


def _require_private_directory(metadata, expected_uid, expected_gid):
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != expected_uid
        or metadata.st_gid != expected_gid
        or stat.S_IMODE(metadata.st_mode) != 0o700
    ):
        raise EvidenceClassifierError("unsafe evidence directory")


def _read_evidence(
    path=None,
    *,
    expected_uid=0,
    expected_gid=0,
):
    if path is None:
        path = EVIDENCE_PATH
    if not path.is_absolute() or path.name != "latest-journal.log":
        raise EvidenceClassifierError("unexpected evidence path")
    directory_parts = path.parts[1:-1]
    if len(directory_parts) < 2:
        raise EvidenceClassifierError("evidence path is too shallow")

    directory_descriptor = None
    file_descriptor = None
    try:
        directory_descriptor = os.open(
            "/",
            os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY,
        )
        for index, component in enumerate(directory_parts):
            next_descriptor = os.open(
                component,
                os.O_RDONLY
                | os.O_CLOEXEC
                | os.O_DIRECTORY
                | os.O_NOFOLLOW,
                dir_fd=directory_descriptor,
            )
            os.close(directory_descriptor)
            directory_descriptor = next_descriptor
            if index >= len(directory_parts) - 2:
                _require_private_directory(
                    os.fstat(directory_descriptor),
                    expected_uid,
                    expected_gid,
                )

        file_descriptor = os.open(
            path.name,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=directory_descriptor,
        )
        before = os.fstat(file_descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != expected_uid
            or before.st_gid != expected_gid
            or stat.S_IMODE(before.st_mode) != 0o600
            or before.st_size > MAX_EVIDENCE_BYTES
        ):
            raise EvidenceClassifierError("unsafe evidence file")

        remaining = before.st_size
        chunks = []
        while remaining:
            chunk = os.read(file_descriptor, min(65536, remaining))
            if not chunk:
                raise EvidenceClassifierError("evidence was truncated")
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(file_descriptor)
    except OSError as error:
        raise EvidenceClassifierError("evidence open failed") from error
    finally:
        if file_descriptor is not None:
            os.close(file_descriptor)
        if directory_descriptor is not None:
            os.close(directory_descriptor)

    if not _same_read(before, after):
        raise EvidenceClassifierError("evidence changed while read")
    return data


def _bucket(value, boundaries):
    for ceiling, name in boundaries:
        if value <= ceiling:
            return name
    return "many" if boundaries is COUNT_BUCKETS else "over-three-hundred"


def _classify(data):
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines = lines[:-1]
    if len(lines) > MAX_LINES:
        raise EvidenceClassifierError("evidence line count out of range")
    own_prime_mismatch = "absent"
    own_native_failure = "absent"
    foreign = []
    for line in lines:
        if b"native-prime-confirm-mismatch" in line:
            own_prime_mismatch = "present"
        if b"FRANK_CONTROL_NATIVE_FAILURE=" in line:
            own_native_failure = "present"
        if any(marker in line for marker in OWN_LINE_MARKERS):
            continue
        foreign.append(line.lower())

    result = {
        "LINES": _bucket(len(lines), LINE_BUCKETS),
        "FOREIGN_LINES": _bucket(len(foreign), LINE_BUCKETS),
        "OWN_PRIME_MISMATCH": own_prime_mismatch,
        "OWN_NATIVE_FAILURE": own_native_failure,
    }
    for name, needles in KEYWORDS:
        count = sum(
            1
            for line in foreign
            if any(needle in line for needle in needles)
        )
        result["KEYWORD_{}".format(name)] = _bucket(count, COUNT_BUCKETS)
    return result


def _emit_success(result):
    print("FRANK_UPDATE_EVIDENCE_CLASSIFIER_SCHEMA=1")
    print("FRANK_UPDATE_EVIDENCE_CLASSIFIER_STATUS=pass")
    for key in sorted(result):
        print("FRANK_UPDATE_EVIDENCE_{}={}".format(key, result[key]))


def _emit_failure(reason):
    print("FRANK_UPDATE_EVIDENCE_CLASSIFIER_STATUS=failed")
    print("FRANK_UPDATE_EVIDENCE_CLASSIFIER_REASON={}".format(reason))


def main(argv):
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        _emit_failure("invalid-arguments")
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        _emit_failure("not-root")
        return 1
    try:
        data = _read_evidence()
        result = _classify(data)
    except EvidenceClassifierError:
        _emit_failure("evidence-boundary")
        return 1
    except BaseException:
        _emit_failure("unexpected-failure")
        return 1
    _emit_success(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
