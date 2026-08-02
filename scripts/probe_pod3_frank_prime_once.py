#!/usr/bin/env python3
"""Prove one owned, bounded prime start, renewal, and confirmed stop.

Production execution accepts no arguments.  The helper requires a fully
inactive, water-level-OK status, sends one prime request, confirms the
priming flag, renews the service-side prime lease exactly twice at the
fixed cadence, then issues stop-all and requires a fully inactive status.
This is the first live exercise of native commands 13 and 18 through the
privileged boundary; the independent watchdog and e-stop remain armed
throughout.  Any failure attempts the fixed stop-all request and reports
only a bounded reason and whether that recovery stop was confirmed.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Callable, Final

from pod3_frank_control_ipc import (
    PRIME_LIVENESS_SECONDS,
    ControlRequest,
)
from pod3_frank_mqtt_platform import (
    FrankMqttPlatformError,
    control_request,
    resolve_service_identity,
)


RENEWAL_COUNT: Final = 2
RENEWAL_WAIT_SECONDS: Final = 10.0
if not RENEWAL_WAIT_SECONDS < PRIME_LIVENESS_SECONDS:
    raise ValueError("renewal cadence must fit inside the prime liveness")
FAILURE_REASONS: Final = frozenset(
    {
        "initial-ipc-failed",
        "initial-not-safe",
        "ipc-failed",
        "renew-ipc-failed",
        "renew-not-confirmed",
        "start-ipc-closed",
        "start-ipc-failed",
        "start-ipc-timeout",
        "start-native-failed",
        "start-native-prime-confirm-closed",
        "start-native-prime-confirm-io",
        "start-native-prime-confirm-mismatch",
        "start-native-prime-confirm-protocol",
        "start-native-prime-confirm-timeout",
        "start-native-prime-start-closed",
        "start-native-prime-start-io",
        "start-native-prime-start-protocol",
        "start-native-prime-start-timeout",
        "start-native-recovery-failed",
        "start-rejected",
        "stop-not-confirmed",
    }
)


class FrankPrimeProbeError(RuntimeError):
    """The bounded owned-prime probe did not prove its result."""

    def __init__(self, reason: str) -> None:
        if reason not in FAILURE_REASONS:
            raise ValueError("prime-probe reason is outside the allowlist")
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


def _priming(status: dict[str, object]) -> bool:
    return (
        status.get("result") == "ok"
        and status.get("available") is True
        and status.get("priming") is True
        and status.get("seconds_remaining_left") == 0
        and status.get("seconds_remaining_right") == 0
    )


def _classify_start_error(response: dict[str, object]) -> str:
    token = response.get("error")
    if type(token) is str and token.startswith("native-"):
        candidate = "start-{}".format(token)
        if candidate in FAILURE_REASONS:
            return candidate
        return "start-native-failed"
    return "start-rejected"


def _run_prime_probe(
    request: Callable[[ControlRequest], dict[str, object]],
    *,
    wait: Callable[[float], None] = time.sleep,
) -> dict[str, str]:
    if not callable(request) or not callable(wait):
        raise TypeError("prime-probe dependencies must be callable")
    try:
        initial = request(ControlRequest("status"))
    except BaseException as error:
        raise FrankPrimeProbeError("initial-ipc-failed") from error
    if (
        not _fully_inactive(initial)
        or initial.get("water_level_ok") is not True
    ):
        raise FrankPrimeProbeError("initial-not-safe")

    try:
        started = request(ControlRequest("prime"))
    except FrankMqttPlatformError as error:
        if error.reason == "timeout":
            raise FrankPrimeProbeError("start-ipc-timeout") from error
        if error.reason == "closed":
            raise FrankPrimeProbeError("start-ipc-closed") from error
        raise FrankPrimeProbeError("start-ipc-failed") from error
    except BaseException as error:
        raise FrankPrimeProbeError("start-ipc-failed") from error
    if started.get("result") == "error":
        raise FrankPrimeProbeError(_classify_start_error(started))
    if not _priming(started):
        raise FrankPrimeProbeError("start-native-prime-confirm-mismatch")

    for _renewal in range(RENEWAL_COUNT):
        wait(RENEWAL_WAIT_SECONDS)
        try:
            renewed = request(ControlRequest("prime"))
        except BaseException as error:
            raise FrankPrimeProbeError("renew-ipc-failed") from error
        if not _priming(renewed):
            raise FrankPrimeProbeError("renew-not-confirmed")

    try:
        stopped = request(ControlRequest("stop-all"))
    except BaseException as error:
        raise FrankPrimeProbeError("stop-not-confirmed") from error
    if not _fully_inactive(stopped):
        raise FrankPrimeProbeError("stop-not-confirmed")
    return {
        "FRANK_PRIME_CONFIRMED": "yes",
        "FRANK_PRIME_RENEWALS": "two",
        "FRANK_PRIME_STATUS": "pass",
        "FRANK_PRIME_STOP": "confirmed",
        "FRANK_PRIME_WINDOW": "bounded-twenty-seconds",
    }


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
        print("FRANK_PRIME_STATUS=failed", file=sys.stderr)
        print("FRANK_PRIME_REASON=arguments", file=sys.stderr)
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print("FRANK_PRIME_STATUS=failed", file=sys.stderr)
        print("FRANK_PRIME_REASON=identity", file=sys.stderr)
        return 1
    try:
        _mqtt_uid, mqtt_gid = resolve_service_identity()
    except FrankMqttPlatformError:
        print("FRANK_PRIME_STATUS=failed", file=sys.stderr)
        print("FRANK_PRIME_REASON=service-identity", file=sys.stderr)
        return 1

    request = lambda value: control_request(  # noqa: E731
        value,
        expected_client_gid=mqtt_gid,
    )
    try:
        result = _run_prime_probe(request)
    except FrankPrimeProbeError as error:
        recovery = _attempt_stop(request)
        print("FRANK_PRIME_STATUS=failed")
        print("FRANK_PRIME_REASON={}".format(error.reason))
        print("FRANK_PRIME_RECOVERY_STOP={}".format(recovery))
        return 1
    except BaseException:
        recovery = _attempt_stop(request)
        print("FRANK_PRIME_STATUS=failed")
        print("FRANK_PRIME_REASON=ipc-failed")
        print("FRANK_PRIME_RECOVERY_STOP={}".format(recovery))
        return 1

    for key in sorted(result):
        print("{}={}".format(key, result[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
