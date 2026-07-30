#!/usr/bin/env python3
"""Verify preserved evidence from a failed bounded Frozen prime run.

This laptop-side checker never contacts the Pod. It verifies the exact failed
metadata schema, raw-stream hash, write attribution, and either claimed
post-cancel inactive evidence or exact independent reset-hold evidence. A
verified failure remains a failure; this program has no success-acceptance
outcome.
"""

import hashlib
import importlib.util
import pathlib
import re
import sys
from typing import Dict


def _load_success_checker():
    path = pathlib.Path(__file__).with_name(
        "check_pod3_frozen_bounded_prime.py"
    )
    spec = importlib.util.spec_from_file_location(
        "pod3_bounded_prime_success_checker",
        path,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load bounded-prime checker")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SUCCESS_CHECKER = _load_success_checker()

HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
KEY_NAME = re.compile(r"^P0B_[A-Z0-9_]+$")
RESET_PRE_STATE = bytes.fromhex("fd7ffd77")
RESET_LATCH_STATE = bytes.fromhex("fc7ffd77")
RESET_FINAL_STATE = bytes.fromhex("fc7ffc77")
RESET_EVIDENCE = (
    RESET_PRE_STATE + RESET_LATCH_STATE + RESET_FINAL_STATE
)
FIXED_METADATA = {
    "P0B_STATUS": "failed",
    "P0B_FAILURE_EVIDENCE_VERSION": "2",
    "P0B_DEVICE": "/dev/ttymxc2",
    "P0B_PRIME_INTERVAL_MS": "120000",
    "P0B_START_FRAME_SHA256": (
        SUCCESS_CHECKER.PRIME_START_FRAME_SHA256
    ),
    "P0B_CANCEL_FRAME_SHA256": (
        SUCCESS_CHECKER.PRIME_CANCEL_FRAME_SHA256
    ),
}
DYNAMIC_METADATA = {
    "P0B_START_WRITE_CALLS",
    "P0B_START_WRITE_BYTES",
    "P0B_CANCEL_WRITE_CALLS",
    "P0B_CANCEL_WRITE_BYTES",
    "P0B_CANCEL_REQUIRED",
    "P0B_CANCEL_CONFIRMED",
    "P0B_ACTIVE_OBSERVED",
    "P0B_INACTIVE_AFTER_CANCEL_OBSERVED",
    "P0B_RESET_REQUIRED",
    "P0B_RESET_FALLBACK_CALLS",
    "P0B_RESET_CONFIRMED",
    "P0B_RESET_EVIDENCE_HEX",
    "P0B_RESET_EVIDENCE_SHA256",
    "P0B_STOP_CONFIRMED",
    "P0B_INTERRUPTED_SIGNAL",
    "P0B_ELAPSED_MS",
    "P0B_RAW_BYTES",
    "P0B_RAW_SHA256",
    "P0B_START_BOUNDARY_OFFSET",
    "P0B_CANCEL_BOUNDARY_OFFSET",
    "P0B_TERMIOS_BEFORE_SHA256",
    "P0B_TERMIOS_AFTER_SHA256",
    "P0B_ERROR",
}


class FailureEvidenceError(RuntimeError):
    """Failed-run evidence is incomplete, inconsistent, or altered."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_metadata(data: bytes) -> Dict[str, str]:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FailureEvidenceError("metadata is not ASCII") from exc
    parsed: Dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        key, separator, value = line.partition("=")
        if not separator or not KEY_NAME.fullmatch(key):
            raise FailureEvidenceError(
                "metadata line {} is malformed".format(line_number)
            )
        if key in parsed:
            raise FailureEvidenceError(
                "duplicate metadata key {}".format(key)
            )
        parsed[key] = value
    expected = set(FIXED_METADATA) | DYNAMIC_METADATA
    actual = set(parsed)
    prestart_complete = SUCCESS_CHECKER.PRESTART_KEYS
    prestart_offered = SUCCESS_CHECKER.PRESTART_OFFERED_KEYS
    if actual not in (
        expected,
        expected | prestart_offered,
        expected | prestart_complete,
    ):
        raise FailureEvidenceError(
            "metadata key set mismatch (missing={}, extra={})".format(
                len(expected - actual),
                len(actual - expected - prestart_complete),
            )
        )
    for key, value in FIXED_METADATA.items():
        if parsed[key] != value:
            raise FailureEvidenceError(
                "{} differs from reviewed value".format(key)
            )
    if prestart_complete <= actual:
        try:
            SUCCESS_CHECKER.validate_prestart_handoff(parsed)
        except SUCCESS_CHECKER.AcceptanceError as exc:
            raise FailureEvidenceError(str(exc)) from exc
    elif prestart_offered <= actual:
        try:
            SUCCESS_CHECKER.validate_prestart_handoff(
                parsed,
                require_ack=False,
            )
        except SUCCESS_CHECKER.AcceptanceError as exc:
            raise FailureEvidenceError(str(exc)) from exc
    if not parsed["P0B_ERROR"]:
        raise FailureEvidenceError("failed run has no error")
    return parsed


def _decimal(metadata: Dict[str, str], key: str) -> int:
    value = metadata[key]
    if not value.isdecimal():
        raise FailureEvidenceError(
            "{} is not unsigned decimal".format(key)
        )
    return int(value, 10)


def _yes_no(metadata: Dict[str, str], key: str) -> bool:
    value = metadata[key]
    if value not in ("yes", "no"):
        raise FailureEvidenceError("{} is not yes/no".format(key))
    return value == "yes"


def _validate_optional_digest(metadata: Dict[str, str], key: str) -> None:
    value = metadata[key]
    if value and not HEX_SHA256.fullmatch(value):
        raise FailureEvidenceError(
            "{} is not blank or SHA-256".format(key)
        )


def _confirm_cancel(raw: bytes, cancel_boundary: int) -> None:
    segment = raw[cancel_boundary:]
    try:
        frames, _initial, _trailing = SUCCESS_CHECKER._parse_frames(
            segment
        )
    except SUCCESS_CHECKER.ProtocolError as exc:
        raise FailureEvidenceError(
            "post-cancel evidence is invalid: {}".format(exc)
        ) from exc
    acknowledgements = [
        (start, end)
        for payload, start, end in frames
        if payload == SUCCESS_CHECKER.PRIME_ACK_PAYLOAD
    ]
    post_cancel_states = [
        (start, end, payload[1])
        for payload, start, end in frames
        if payload[0] == 0x53
    ]
    if (
        len(acknowledgements) != 1
        or not post_cancel_states
        or post_cancel_states[-1][2] != 0
        or post_cancel_states[-1][0] < acknowledgements[0][1]
    ):
        raise FailureEvidenceError(
            "latest post-cancel prime state is not confirmed inactive"
        )


def verify_failure(metadata: Dict[str, str], raw: bytes) -> Dict[str, str]:
    if len(raw) > SUCCESS_CHECKER.RAW_MAX_BYTES:
        raise FailureEvidenceError("raw stream exceeds reviewed byte cap")
    if _decimal(metadata, "P0B_RAW_BYTES") != len(raw):
        raise FailureEvidenceError("raw byte count mismatch")
    if (
        not HEX_SHA256.fullmatch(metadata["P0B_RAW_SHA256"])
        or metadata["P0B_RAW_SHA256"] != _sha256(raw)
    ):
        raise FailureEvidenceError("raw SHA-256 mismatch")

    start_calls = _decimal(metadata, "P0B_START_WRITE_CALLS")
    start_bytes = _decimal(metadata, "P0B_START_WRITE_BYTES")
    cancel_calls = _decimal(metadata, "P0B_CANCEL_WRITE_CALLS")
    cancel_bytes = _decimal(metadata, "P0B_CANCEL_WRITE_BYTES")
    if start_calls not in (0, 1) or not 0 <= start_bytes <= 5:
        raise FailureEvidenceError("start write attribution is invalid")
    if cancel_calls not in (0, 1) or not 0 <= cancel_bytes <= 6:
        raise FailureEvidenceError("cancel write attribution is invalid")
    if start_calls == 1 and not (
        SUCCESS_CHECKER.PRESTART_KEYS <= set(metadata)
    ):
        raise FailureEvidenceError(
            "started run lacks the complete pre-start timing handoff"
        )
    if start_calls == 0 and start_bytes != 0:
        raise FailureEvidenceError("start call/byte attribution conflicts")
    if cancel_calls == 0 and cancel_bytes != 0:
        raise FailureEvidenceError("cancel call/byte attribution conflicts")

    cancel_required = _yes_no(metadata, "P0B_CANCEL_REQUIRED")
    cancel_confirmed = _yes_no(metadata, "P0B_CANCEL_CONFIRMED")
    inactive_observed = _yes_no(
        metadata,
        "P0B_INACTIVE_AFTER_CANCEL_OBSERVED",
    )
    _yes_no(metadata, "P0B_ACTIVE_OBSERVED")
    if cancel_required != (start_calls == 1):
        raise FailureEvidenceError(
            "cancel obligation does not match start-call attribution"
        )
    if cancel_confirmed != inactive_observed:
        raise FailureEvidenceError(
            "cancel confirmation and inactive observation conflict"
        )
    if cancel_confirmed and not (
        cancel_calls == 1 and cancel_bytes == 6
    ):
        raise FailureEvidenceError(
            "confirmed cancel lacks one complete cancel write"
        )

    reset_required = _yes_no(metadata, "P0B_RESET_REQUIRED")
    reset_calls = _decimal(metadata, "P0B_RESET_FALLBACK_CALLS")
    reset_confirmed = _yes_no(metadata, "P0B_RESET_CONFIRMED")
    stop_confirmed = _yes_no(metadata, "P0B_STOP_CONFIRMED")
    expected_reset_required = cancel_required and not cancel_confirmed
    if reset_required != expected_reset_required:
        raise FailureEvidenceError(
            "reset obligation does not match unconfirmed UART cancel"
        )
    if reset_calls != (1 if reset_required else 0):
        raise FailureEvidenceError(
            "reset fallback call count does not match its obligation"
        )
    if reset_confirmed and not reset_required:
        raise FailureEvidenceError(
            "reset confirmation exists without a reset obligation"
        )
    evidence_hex = metadata["P0B_RESET_EVIDENCE_HEX"]
    evidence_sha256 = metadata["P0B_RESET_EVIDENCE_SHA256"]
    if reset_confirmed:
        if evidence_hex != RESET_EVIDENCE.hex():
            raise FailureEvidenceError(
                "reset evidence is not the exact held-reset sequence"
            )
        if (
            evidence_sha256 != _sha256(RESET_EVIDENCE)
            or not HEX_SHA256.fullmatch(evidence_sha256)
        ):
            raise FailureEvidenceError("reset evidence SHA-256 mismatch")
    elif evidence_hex or evidence_sha256:
        raise FailureEvidenceError(
            "unconfirmed reset carries positive reset evidence"
        )
    if stop_confirmed != (cancel_confirmed or reset_confirmed):
        raise FailureEvidenceError(
            "stop confirmation does not match cancel/reset evidence"
        )
    if reset_required:
        remove_power = "REMOVE POD POWER" in metadata["P0B_ERROR"]
        if stop_confirmed == remove_power:
            raise FailureEvidenceError(
                "physical-stop instruction conflicts with stop evidence"
            )

    start = _decimal(metadata, "P0B_START_BOUNDARY_OFFSET")
    cancel = _decimal(metadata, "P0B_CANCEL_BOUNDARY_OFFSET")
    if start_calls == 0:
        if start != 0 or cancel != 0:
            raise FailureEvidenceError(
                "pre-start failure has nonzero write boundary"
            )
    elif not 0 < start <= len(raw):
        raise FailureEvidenceError("start boundary is invalid")
    if cancel_calls == 0:
        if cancel != 0:
            raise FailureEvidenceError(
                "missing cancel call has nonzero cancel boundary"
            )
    elif not start <= cancel <= len(raw):
        raise FailureEvidenceError("cancel boundary is invalid")

    signum = _decimal(metadata, "P0B_INTERRUPTED_SIGNAL")
    if signum not in (0, 1, 2, 15):
        raise FailureEvidenceError("interrupted signal is not reviewed")
    _decimal(metadata, "P0B_ELAPSED_MS")
    _validate_optional_digest(
        metadata,
        "P0B_TERMIOS_BEFORE_SHA256",
    )
    _validate_optional_digest(
        metadata,
        "P0B_TERMIOS_AFTER_SHA256",
    )

    if cancel_confirmed:
        _confirm_cancel(raw, cancel)
    return {
        "P0B_FAILURE_EVIDENCE_STATUS": "verified",
        "P0B_FAILURE_CANCEL_CONFIRMED": (
            "yes" if cancel_confirmed else "no"
        ),
        "P0B_FAILURE_RESET_CONFIRMED": (
            "yes" if reset_confirmed else "no"
        ),
        "P0B_FAILURE_STOP_CONFIRMED": (
            "yes" if stop_confirmed else "no"
        ),
        "P0B_FAILURE_RAW_BYTES": str(len(raw)),
        "P0B_FAILURE_RAW_SHA256": _sha256(raw),
    }


def main() -> int:
    if (
        len(sys.argv) != 5
        or sys.argv[1] != "--metadata"
        or sys.argv[3] != "--raw"
    ):
        print(
            "usage: check_pod3_frozen_prime_failure.py "
            "--metadata META --raw RAW",
            file=sys.stderr,
        )
        return 64
    try:
        metadata = parse_metadata(pathlib.Path(sys.argv[2]).read_bytes())
        raw = pathlib.Path(sys.argv[4]).read_bytes()
        report = verify_failure(metadata, raw)
    except (OSError, FailureEvidenceError) as exc:
        print("P0B_FAILURE_EVIDENCE_STATUS=invalid", file=sys.stderr)
        print(
            "P0B_FAILURE_EVIDENCE_ERROR={}".format(
                str(exc).replace("\n", " ")
            ),
            file=sys.stderr,
        )
        return 1
    for key in sorted(report):
        print("{}={}".format(key, report[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
