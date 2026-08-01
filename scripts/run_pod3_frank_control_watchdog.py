#!/usr/bin/env python3
"""Monitor Frank control liveness and fail by triggering systemd OnFailure.

This process never renews a lease and cannot send a Frank command.  Its unit's
``OnFailure=`` edge is the only dispatch mechanism: a stale/corrupt armed
record or an unexpected watchdog failure causes systemd to start the
independent reset-hold e-stop unit.
"""

from __future__ import annotations

import os
import signal
import socket
import sys
import threading
import time
from typing import Callable, Final, Mapping

from pod3_frank_watchdog_state import (
    ARMED,
    DEFAULT_STATE_PATH,
    IDLE,
    UNARMED,
    UNCERTAIN,
    FrankWatchdogStateError,
    WatchdogState,
    read_state,
)


POLL_INTERVAL_SECONDS: Final = 0.25


class FrankControlWatchdogTrip(RuntimeError):
    """The independent watchdog must enter its systemd failure path."""

    def __init__(self, reason: str) -> None:
        if reason not in {
            "armed-state-missing",
            "deadline-expired",
            "sequence-regression",
            "unsafe-state",
        }:
            raise ValueError("watchdog trip reason is outside the allowlist")
        self.reason = reason
        super().__init__(reason)


def _monotonic_ms() -> int:
    return time.monotonic_ns() // 1_000_000


def _notify_ready(environment: Mapping[str, str] = os.environ) -> None:
    raw_address = environment.get("NOTIFY_SOCKET")
    if not raw_address or "\x00" in raw_address:
        raise FrankControlWatchdogTrip("unsafe-state")
    if raw_address.startswith("@"):
        address = "\x00" + raw_address[1:]
    elif raw_address.startswith("/"):
        address = raw_address
    else:
        raise FrankControlWatchdogTrip("unsafe-state")
    notifier = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        notifier.sendto(
            b"READY=1\nSTATUS=Monitoring Frank control liveness",
            address,
        )
    except OSError as error:
        raise FrankControlWatchdogTrip("unsafe-state") from error
    finally:
        notifier.close()


def _evaluate_state(
    value: WatchdogState | None,
    *,
    last_sequence: int,
    armed_seen: bool,
    now_monotonic_ms: int,
) -> tuple[int, bool]:
    if value is None:
        if armed_seen:
            raise FrankControlWatchdogTrip("armed-state-missing")
        return last_sequence, False
    if value.sequence < last_sequence:
        raise FrankControlWatchdogTrip("sequence-regression")
    if value.state in {IDLE, UNARMED}:
        return value.sequence, False
    if value.state not in {ARMED, UNCERTAIN}:
        raise FrankControlWatchdogTrip("unsafe-state")
    if now_monotonic_ms >= value.deadline_monotonic_ms:
        raise FrankControlWatchdogTrip("deadline-expired")
    return value.sequence, True


def _run_watchdog(
    stop_event: threading.Event,
    *,
    notify_ready: Callable[[], None],
    state_reader: Callable[[], WatchdogState | None],
    wait: Callable[[float], bool] | None = None,
    monotonic_ms: Callable[[], int] = _monotonic_ms,
) -> None:
    if wait is None:
        wait = stop_event.wait
    last_sequence = 0
    armed_seen = False
    notify_ready()
    while not stop_event.is_set():
        try:
            value = state_reader()
        except FrankWatchdogStateError as error:
            raise FrankControlWatchdogTrip("unsafe-state") from error
        last_sequence, armed_seen = _evaluate_state(
            value,
            last_sequence=last_sequence,
            armed_seen=armed_seen,
            now_monotonic_ms=monotonic_ms(),
        )
        if wait(POLL_INTERVAL_SECONDS):
            break


def main() -> int:
    if len(sys.argv) != 1:
        print(
            "FRANK_CONTROL_WATCHDOG_ERROR=service accepts no arguments",
            file=sys.stderr,
        )
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print(
            "FRANK_CONTROL_WATCHDOG_ERROR=service must run as root",
            file=sys.stderr,
        )
        return 1
    stop_event = threading.Event()

    def request_stop(_signal_number, _frame) -> None:
        stop_event.set()

    signal.signal(signal.SIGHUP, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    try:
        _run_watchdog(
            stop_event,
            notify_ready=_notify_ready,
            state_reader=lambda: read_state(
                DEFAULT_STATE_PATH,
                expected_uid=0,
                expected_gid=0,
                missing_ok=True,
            ),
        )
    except FrankControlWatchdogTrip as error:
        print(
            "FRANK_CONTROL_WATCHDOG=trip:{}".format(error.reason),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
