#!/usr/bin/env python3
"""Prove one minimal finite lease expires without renewal or a stop request.

Production execution accepts no arguments and is fixed to the left side,
native level +1, and the privileged service's 30-second lease.  The helper
first requires a fully inactive, water-level-OK status, sends one set request,
then sends status requests only.  Status cannot renew the lease.

Success requires a non-increasing countdown that reaches a fully inactive
status within six seconds past the fixed lease.  The independent watchdog
remains armed at the client-liveness deadline throughout.  Any failure attempts the fixed stop-all request and
reports only a bounded reason and whether that recovery stop was confirmed.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Callable, Final

from pod3_frank_control_ipc import (
    CLIENT_LIVENESS_SECONDS,
    FIXED_LEASE_SECONDS,
    ControlRequest,
    Side,
)
from pod3_frank_mqtt_platform import (
    FrankMqttPlatformError,
    control_request,
    resolve_service_identity,
)


PROBE_SIDE: Final = Side.LEFT
PROBE_LEVEL: Final = 1
POLL_SECONDS: Final = 1.0
EXPIRY_DEADLINE_SECONDS: Final = float(FIXED_LEASE_SECONDS + 6)
# ``set-native-*`` mirrors the privileged service's fixed ``native-*`` error
# vocabulary: the stage names the exact native exchange that failed and the
# suffix names the fixed failure class.  ``set-ipc-timeout``/``set-ipc-closed``
# classify a failure of the local IPC exchange itself.  Every reason remains
# identity-free and carries no response bytes.
FAILURE_REASONS: Final = frozenset(
    {
        "countdown-increased",
        "expiry-not-observed",
        "initial-ipc-failed",
        "initial-not-safe",
        "ipc-failed",
        "lease-not-confirmed",
        "poll-ipc-failed",
        "set-ipc-closed",
        "set-ipc-failed",
        "set-ipc-timeout",
        "set-native-duration-zero-timeout",
        "set-native-duration-zero-closed",
        "set-native-duration-zero-io",
        "set-native-duration-zero-protocol",
        "set-native-level-timeout",
        "set-native-level-closed",
        "set-native-level-io",
        "set-native-level-protocol",
        "set-native-lease-timeout",
        "set-native-lease-closed",
        "set-native-lease-io",
        "set-native-lease-protocol",
        "set-native-confirm-timeout",
        "set-native-confirm-closed",
        "set-native-confirm-io",
        "set-native-confirm-protocol",
        "set-native-confirm-mismatch-both",
        "set-native-confirm-mismatch-duration",
        "set-native-confirm-mismatch-level",
        "set-native-recovery-failed",
        "set-native-failed",
        "status-became-unsafe",
    }
)


class FrankExpiryProbeError(RuntimeError):
    """The bounded autonomous-expiry probe did not prove its result."""

    def __init__(self, reason: str) -> None:
        if reason not in FAILURE_REASONS:
            raise ValueError("expiry-probe reason is outside the allowlist")
        self.reason = reason
        super().__init__(reason)


def _fully_inactive(status: dict[str, object]) -> bool:
    return (
        status.get("result") == "ok"
        and status.get("available") is True
        and status.get("priming") is False
        and status.get("seconds_remaining_left") == 0
        and status.get("seconds_remaining_right") == 0
    )


def _run_expiry_probe(
    request: Callable[[ControlRequest], dict[str, object]],
    *,
    monotonic: Callable[[], float] = time.monotonic,
    wait: Callable[[float], None] = time.sleep,
) -> dict[str, str]:
    if not callable(request) or not callable(monotonic) or not callable(wait):
        raise TypeError("expiry-probe dependencies must be callable")
    try:
        initial = request(ControlRequest("status"))
    except BaseException as error:
        raise FrankExpiryProbeError("initial-ipc-failed") from error
    if (
        not _fully_inactive(initial)
        or initial.get("water_level_ok") is not True
    ):
        raise FrankExpiryProbeError("initial-not-safe")

    try:
        armed = request(
            ControlRequest(
                "set",
                side=PROBE_SIDE,
                level=PROBE_LEVEL,
            )
        )
    except FrankMqttPlatformError as error:
        if error.reason == "timeout":
            raise FrankExpiryProbeError("set-ipc-timeout") from error
        if error.reason == "closed":
            raise FrankExpiryProbeError("set-ipc-closed") from error
        raise FrankExpiryProbeError("set-ipc-failed") from error
    except BaseException as error:
        raise FrankExpiryProbeError("set-ipc-failed") from error
    if armed.get("result") == "error":
        token = armed.get("error")
        if type(token) is str and token.startswith("native-"):
            candidate = "set-{}".format(token)
            if candidate in FAILURE_REASONS:
                raise FrankExpiryProbeError(candidate)
        raise FrankExpiryProbeError("lease-not-confirmed")
    remaining = armed.get("seconds_remaining_left")
    if (
        armed.get("result") != "ok"
        or armed.get("available") is not True
        or armed.get("priming") is not False
        or armed.get("water_level_ok") is not True
        or armed.get("target_level_left") != PROBE_LEVEL
        or type(remaining) is not int
        or not 0 < remaining <= FIXED_LEASE_SECONDS
        or armed.get("seconds_remaining_right") != 0
    ):
        raise FrankExpiryProbeError("lease-not-confirmed")

    started = monotonic()
    previous = remaining
    decrease_seen = False
    while monotonic() - started < EXPIRY_DEADLINE_SECONDS:
        wait(POLL_SECONDS)
        try:
            status = request(ControlRequest("status"))
        except BaseException as error:
            raise FrankExpiryProbeError("poll-ipc-failed") from error
        current = status.get("seconds_remaining_left")
        if (
            status.get("result") != "ok"
            or status.get("available") is not True
            or status.get("priming") is not False
            or status.get("water_level_ok") is not True
            or type(current) is not int
            or status.get("seconds_remaining_right") != 0
        ):
            raise FrankExpiryProbeError("status-became-unsafe")
        if current > previous:
            raise FrankExpiryProbeError("countdown-increased")
        if current < previous:
            decrease_seen = True
        if current == 0:
            if not _fully_inactive(status) or not decrease_seen:
                raise FrankExpiryProbeError("status-became-unsafe")
            return {
                "FRANK_EXPIRY_AUTONOMOUS_ZERO": "yes",
                "FRANK_EXPIRY_COUNTDOWN_NONINCREASING": "yes",
                "FRANK_EXPIRY_LEVEL": "plus-one",
                "FRANK_EXPIRY_RECOVERY_STOP_SENT": "no",
                "FRANK_EXPIRY_SIDE": "left",
                "FRANK_EXPIRY_STATUS": "pass",
                "FRANK_EXPIRY_WATCHDOG_MARGIN": "before-liveness-deadline",
            }
        previous = current
    raise FrankExpiryProbeError("expiry-not-observed")


def _attempt_stop(
    request: Callable[[ControlRequest], dict[str, object]],
) -> str:
    try:
        status = request(ControlRequest("stop-all"))
    except BaseException:
        return "unconfirmed"
    return "confirmed" if _fully_inactive(status) else "unconfirmed"


def main() -> int:
    if len(sys.argv) != 1:
        print("FRANK_EXPIRY_STATUS=failed", file=sys.stderr)
        print("FRANK_EXPIRY_REASON=arguments", file=sys.stderr)
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print("FRANK_EXPIRY_STATUS=failed", file=sys.stderr)
        print("FRANK_EXPIRY_REASON=identity", file=sys.stderr)
        return 1
    try:
        _mqtt_uid, mqtt_gid = resolve_service_identity()
    except FrankMqttPlatformError:
        print("FRANK_EXPIRY_STATUS=failed", file=sys.stderr)
        print("FRANK_EXPIRY_REASON=service-identity", file=sys.stderr)
        return 1

    request = lambda value: control_request(  # noqa: E731
        value,
        expected_client_gid=mqtt_gid,
    )
    try:
        result = _run_expiry_probe(request)
    except FrankExpiryProbeError as error:
        recovery = _attempt_stop(request)
        print("FRANK_EXPIRY_STATUS=failed")
        print("FRANK_EXPIRY_REASON={}".format(error.reason))
        print("FRANK_EXPIRY_RECOVERY_STOP={}".format(recovery))
        return 1
    except BaseException:
        recovery = _attempt_stop(request)
        print("FRANK_EXPIRY_STATUS=failed")
        print("FRANK_EXPIRY_REASON=ipc-failed")
        print("FRANK_EXPIRY_RECOVERY_STOP={}".format(recovery))
        return 1

    for key in sorted(result):
        print("{}={}".format(key, result[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
