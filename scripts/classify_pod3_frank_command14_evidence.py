#!/usr/bin/env python3
"""Classify retained command-14 evidence without disclosing raw journal data.

The fixed evidence file is opened through no-follow directory descriptors.
Only counts of six exact, already-reviewed bridge failure tokens are emitted.
The command-14 status document lived in /run and was not retained, so this
classifier explicitly refuses to infer its shape.
"""

import os
import pathlib
import stat
import sys


EXECUTE_TOKEN = "--classify-reviewed-command14-evidence"
EVIDENCE_PATH = pathlib.Path(
    "/etc/eight-local/private/command14-evidence/latest-journal.log"
)
MAX_EVIDENCE_BYTES = 256 * 1024
MAX_TOKEN_COUNT = 200

TOKENS = (
    (
        "POLL_PROTOCOL_COUNT",
        b"FRANK_READ_ONLY_POLL_FAILURE="
        b"FrankProtocolError:command14-protocol-invalid",
        "protocol",
    ),
    (
        "POLL_TRANSPORT_COUNT",
        b"FRANK_READ_ONLY_POLL_FAILURE="
        b"FrankTransportError:command14-transport-failed",
        "transport",
    ),
    (
        "FATAL_PROTOCOL_COUNT",
        b"FRANK_READ_ONLY_FATAL="
        b"FrankProtocolError:command14-protocol-invalid",
        "protocol",
    ),
    (
        "FATAL_TRANSPORT_COUNT",
        b"FRANK_READ_ONLY_FATAL="
        b"FrankTransportError:command14-transport-failed",
        "transport",
    ),
    (
        "FATAL_SERVICE_BOUNDARY_COUNT",
        b"FRANK_READ_ONLY_FATAL="
        b"FrankReadOnlyServiceError:service-boundary-failed",
        "service-boundary",
    ),
    (
        "FATAL_OPERATING_SYSTEM_COUNT",
        b"FRANK_READ_ONLY_FATAL=OSError:operating-system-failed",
        "operating-system",
    ),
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


def _classify(data):
    counts = {}
    categories = set()
    for key, token, category in TOKENS:
        count = data.count(token)
        if count > MAX_TOKEN_COUNT:
            raise EvidenceClassifierError("evidence count is out of range")
        counts[key] = count
        if count:
            categories.add(category)
    if sum(counts.values()) > MAX_TOKEN_COUNT:
        raise EvidenceClassifierError("total evidence count is out of range")

    if not categories:
        classification = "indeterminate"
    elif len(categories) == 1:
        classification = next(iter(categories))
    else:
        classification = "mixed"
    return counts, classification


def _emit_success(counts, classification):
    print("FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA=1")
    print("FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS=pass")
    print("FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE=not-retained")
    for key, _token, _category in TOKENS:
        print("FRANK_COMMAND14_EVIDENCE_{}={}".format(key, counts[key]))
    print(
        "FRANK_COMMAND14_EVIDENCE_CLASSIFICATION={}".format(
            classification
        )
    )


def _emit_failure(reason):
    print("FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS=failed")
    print("FRANK_COMMAND14_EVIDENCE_CLASSIFIER_REASON={}".format(reason))


def main(argv):
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        _emit_failure("invalid-arguments")
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        _emit_failure("not-root")
        return 1
    try:
        data = _read_evidence()
        counts, classification = _classify(data)
    except EvidenceClassifierError:
        _emit_failure("unsafe-evidence")
        return 1
    _emit_success(counts, classification)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
