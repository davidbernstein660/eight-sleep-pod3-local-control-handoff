#!/usr/bin/env python3
"""Fixed identity-blind local IPC contract for privileged Frank control."""

from __future__ import annotations

import json
import pathlib
from typing import Final

from pod3_frank_local_control import (
    MAX_CONTROL_LEASE_SECONDS,
    FrankStatus,
    Side,
)


DEFAULT_CONTROL_SOCKET_PATH: Final = pathlib.Path(
    "/run/eight-local-frank-control/control.sock"
)
IPC_SCHEMA: Final = 1
MAX_REQUEST_BYTES: Final = 256
MAX_RESPONSE_BYTES: Final = 512
# The 30-second commissioning lease proved autonomous expiry but leaves
# routine use fragile: any renewal gap over one lease turns the bed off.
# Production uses a 120-second lease renewed every 30 seconds, so ordinary
# adapter or broker blips are survived while total software death still
# ends actuation autonomously within two minutes — inside the reviewed
# 900-second release-1 ceiling.
FIXED_LEASE_SECONDS: Final = 120
# This deadline is deliberately longer than the MCU lease.  If renewal stops,
# Frozen gets one bounded opportunity to expire autonomously; the independent
# watchdog then trips ten seconds later if confirmed idle state never arrives.
CLIENT_LIVENESS_SECONDS: Final = 130
MINIMUM_SET_INTERVAL_SECONDS: Final = 5
MINIMUM_PRIME_INTERVAL_SECONDS: Final = 5
# Prime has no MCU-side auto-expiry: native command 13 takes no duration.
# Owned prime is therefore leased at the service boundary only — each
# accepted prime request extends this liveness deadline, and if renewals
# stop for any reason the service fails closed toward the watchdog/e-stop.
PRIME_LIVENESS_SECONDS: Final = 25
# A renewal-leased prime would otherwise run for as long as the owner's
# switch stays on.  One session is additionally capped and the cap is
# NOT renewable: reaching it stops prime and requires a fresh owner
# action after a cooldown that outlasts any in-flight renewal.  Frank's
# own prime routine may finish sooner; this is the only bound this
# stack can guarantee.
PRIME_SESSION_MAX_SECONDS: Final = 3600
PRIME_COOLDOWN_SECONDS: Final = 60
# The uncertain-state watchdog deadline must exceed the privileged service's
# worst-case native envelope for one request or the watchdog e-stops the
# stack while a legitimate operation or its internal recovery is still in
# flight.  Worst case is ``prime``: start, confirmation status, the bounded
# confirmation settle, then an internal recovery all-stop (three sends, one
# confirmation, its own settle) over a possible replacement session — about
# 24.1 seconds at the 2-second per-exchange deadline before overhead.
# Twenty-five seconds bounds that envelope while staying below the
# 30-second MCU lease and the 40-second armed deadline.
OPERATION_DEADLINE_SECONDS: Final = 25
# Prime operations get their own uncertain deadline: the priming flag can
# lag a full internal status refresh cycle, so prime confirmation and the
# prime-clearing side of stop-all carry an extended bounded settle whose
# worst case does not fit the thermal deadline.  Prime is attended,
# pump-only actuation with no MCU lease to order against; the independent
# watchdog still bounds an unresponsive service at this deadline.
PRIME_OPERATION_DEADLINE_SECONDS: Final = 90
# A service that restarts while actuation may still be live must be able to
# outlast the worst residual MCU lease before the independent watchdog ends
# the session: a recovery window shorter than the lease can never succeed.
# This deadline is armed once when a non-safe record is inherited and is
# never extended, so an unrecoverable stack still reaches the watchdog.
RECOVERY_DEADLINE_SECONDS: Final = 180
RECOVERY_RETRY_SECONDS: Final = 5
STATUS_POLL_SECONDS: Final = 5
OPERATIONS: Final = frozenset({"prime", "set", "status", "stop", "stop-all"})
# ``native-*`` values are fixed identity-free classifications of one failed
# privileged ``set``: the stage names the exact native exchange and the
# suffix names the failure class.  ``native-recovery-failed`` means the
# actuator state is unknown; every other ``native-*`` value is reported only
# after the service confirmed the side stopped.  ``native-failed`` is the
# bounded fallback for non-set native failures.  No value carries response
# bytes, timing, or identity.
ERRORS: Final = frozenset(
    {
        "invalid-request",
        "rate-limited",
        "recovering",
        "prime-active",
        "prime-session-limit",
        "thermal-active",
        "native-prime-start-timeout",
        "native-prime-start-closed",
        "native-prime-start-io",
        "native-prime-start-protocol",
        "native-prime-confirm-timeout",
        "native-prime-confirm-closed",
        "native-prime-confirm-io",
        "native-prime-confirm-protocol",
        "native-prime-confirm-mismatch",
        "native-duration-zero-timeout",
        "native-duration-zero-closed",
        "native-duration-zero-io",
        "native-duration-zero-protocol",
        "native-level-timeout",
        "native-level-closed",
        "native-level-io",
        "native-level-protocol",
        "native-lease-timeout",
        "native-lease-closed",
        "native-lease-io",
        "native-lease-protocol",
        "native-confirm-timeout",
        "native-confirm-closed",
        "native-confirm-io",
        "native-confirm-protocol",
        "native-confirm-mismatch-both",
        "native-confirm-mismatch-duration",
        "native-confirm-mismatch-level",
        "native-recovery-failed",
        "native-failed",
        "native-stop-confirmed",
    }
)


class FrankControlIpcError(ValueError):
    """One local IPC message violated the fixed schema."""


class ControlRequest:
    __slots__ = ("level", "operation", "side")

    def __init__(
        self,
        operation: str,
        *,
        side: Side | None = None,
        level: int | None = None,
    ) -> None:
        if type(operation) is not str or operation not in OPERATIONS:
            raise FrankControlIpcError(
                "operation is outside the fixed allowlist"
            )
        if operation == "set":
            if type(side) is not Side:
                raise FrankControlIpcError("set requires one exact side")
            if type(level) is not int or not -100 <= level <= 100:
                raise FrankControlIpcError(
                    "set level is outside the fixed range"
                )
        elif operation == "stop":
            if type(side) is not Side or level is not None:
                raise FrankControlIpcError("stop requires one exact side")
        elif side is not None or level is not None:
            raise FrankControlIpcError(
                "operation carries an unexpected field"
            )
        object.__setattr__(self, "operation", operation)
        object.__setattr__(self, "side", side)
        object.__setattr__(self, "level", level)

    def __setattr__(self, _name: str, _value: object) -> None:
        raise AttributeError("ControlRequest is immutable")

    def __eq__(self, other: object) -> bool:
        if type(other) is not ControlRequest:
            return NotImplemented
        return (
            self.operation == other.operation
            and self.side is other.side
            and self.level == other.level
        )


def _canonical_json(value: dict[str, object], maximum: int) -> bytes:
    encoded = (
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode(
            "ascii"
        )
        + b"\n"
    )
    if len(encoded) > maximum:
        raise FrankControlIpcError("IPC message exceeds its fixed bound")
    return encoded


def encode_request(request: ControlRequest) -> bytes:
    if not isinstance(request, ControlRequest):
        raise TypeError("request must be a ControlRequest")
    value: dict[str, object] = {
        "operation": request.operation,
        "schema": IPC_SCHEMA,
    }
    if request.side is not None:
        value["side"] = request.side.value
    if request.level is not None:
        value["level"] = request.level
    return _canonical_json(value, MAX_REQUEST_BYTES)


def parse_request(document: bytes) -> ControlRequest:
    if (
        type(document) is not bytes
        or not document
        or len(document) > MAX_REQUEST_BYTES
        or not document.endswith(b"\n")
        or document.count(b"\n") != 1
    ):
        raise FrankControlIpcError("request framing is invalid")
    try:
        value = json.loads(document.decode("ascii", errors="strict"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise FrankControlIpcError("request JSON is invalid") from error
    if type(value) is not dict or value.get("schema") != IPC_SCHEMA:
        raise FrankControlIpcError("request schema is invalid")
    if type(value["schema"]) is not int:
        raise FrankControlIpcError("request schema is invalid")
    operation = value.get("operation")
    if type(operation) is not str or operation not in OPERATIONS:
        raise FrankControlIpcError(
            "request operation is outside the allowlist"
        )
    expected = {"operation", "schema"}
    side = None
    level = None
    if operation in {"set", "stop"}:
        expected.add("side")
        raw_side = value.get("side")
        try:
            side = Side(raw_side)
        except (TypeError, ValueError) as error:
            raise FrankControlIpcError("request side is invalid") from error
    if operation == "set":
        expected.add("level")
        level = value.get("level")
    if set(value) != expected:
        raise FrankControlIpcError("request keys are not exact")
    request = ControlRequest(operation, side=side, level=level)
    if encode_request(request) != document:
        raise FrankControlIpcError("request is not canonical")
    return request


def encode_status(status: FrankStatus) -> bytes:
    if not isinstance(status, FrankStatus):
        raise TypeError("status must be a FrankStatus")
    return _canonical_json(
        {
            "available": True,
            "current_level_left": status.current_level_left,
            "current_level_right": status.current_level_right,
            "priming": status.priming,
            "result": "ok",
            "schema": IPC_SCHEMA,
            "seconds_remaining_left": status.seconds_remaining_left,
            "seconds_remaining_right": status.seconds_remaining_right,
            "target_level_left": status.target_level_left,
            "target_level_right": status.target_level_right,
            "water_level_ok": status.water_level_ok,
        },
        MAX_RESPONSE_BYTES,
    )


def encode_error(reason: str) -> bytes:
    if type(reason) is not str or reason not in ERRORS:
        raise FrankControlIpcError(
            "response error is outside the fixed allowlist"
        )
    return _canonical_json(
        {
            "error": reason,
            "result": "error",
            "schema": IPC_SCHEMA,
        },
        MAX_RESPONSE_BYTES,
    )


def parse_response(document: bytes) -> dict[str, object]:
    if (
        type(document) is not bytes
        or not document
        or len(document) > MAX_RESPONSE_BYTES
        or not document.endswith(b"\n")
        or document.count(b"\n") != 1
    ):
        raise FrankControlIpcError("response framing is invalid")
    try:
        value = json.loads(document.decode("ascii", errors="strict"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise FrankControlIpcError("response JSON is invalid") from error
    if (
        type(value) is not dict
        or type(value.get("schema")) is not int
        or value.get("schema") != IPC_SCHEMA
    ):
        raise FrankControlIpcError("response schema is invalid")
    if value.get("result") == "error":
        if (
            set(value) != {"error", "result", "schema"}
            or value.get("error") not in ERRORS
            or type(value.get("error")) is not str
        ):
            raise FrankControlIpcError("error response is invalid")
        canonical = encode_error(value["error"])
    elif value.get("result") == "ok":
        expected = {
            "available",
            "current_level_left",
            "current_level_right",
            "priming",
            "result",
            "schema",
            "seconds_remaining_left",
            "seconds_remaining_right",
            "target_level_left",
            "target_level_right",
            "water_level_ok",
        }
        if set(value) != expected or value["available"] is not True:
            raise FrankControlIpcError("status response keys are invalid")
        for name in (
            "current_level_left",
            "current_level_right",
            "target_level_left",
            "target_level_right",
        ):
            if type(value[name]) is not int or not -100 <= value[name] <= 100:
                raise FrankControlIpcError(
                    "status response integer is invalid"
                )
        for name in (
            "seconds_remaining_left",
            "seconds_remaining_right",
        ):
            if (
                type(value[name]) is not int
                or not 0 <= value[name] <= MAX_CONTROL_LEASE_SECONDS
            ):
                raise FrankControlIpcError(
                    "status response duration is invalid"
                )
        if (
            type(value["priming"]) is not bool
            or type(value["water_level_ok"]) is not bool
        ):
            raise FrankControlIpcError(
                "status response boolean is invalid"
            )
        # Re-encode directly after structural/type checks. Range enforcement
        # remains in FrankStatus before the service can emit this document.
        canonical = _canonical_json(value, MAX_RESPONSE_BYTES)
    else:
        raise FrankControlIpcError("response result is invalid")
    if canonical != document:
        raise FrankControlIpcError("response is not canonical")
    return value
