#!/usr/bin/env python3
"""Confirm all local Frank actuation stopped before systemd kills Frank.

If the independently monitored state is already exactly idle, this negative
helper performs no socket operation.  Otherwise it sends the fixed local
``stop-all`` request and accepts only a fully inactive typed response.  Any
ambiguity exits nonzero so ``OnFailure=`` can assert the independent e-stop.
"""

from __future__ import annotations

import os
import socket
import sys

from pod3_frank_control_ipc import (
    DEFAULT_CONTROL_SOCKET_PATH,
    MAX_RESPONSE_BYTES,
    ControlRequest,
    encode_request,
    parse_response,
)
from pod3_frank_watchdog_state import (
    DEFAULT_STATE_PATH,
    IDLE,
    UNARMED,
    FrankWatchdogStateError,
    read_state,
)


class FrankStopHelperError(RuntimeError):
    """The fixed stop could not be positively confirmed."""


def _read_response(connection: socket.socket) -> bytes:
    document = bytearray()
    while b"\n" not in document and len(document) <= MAX_RESPONSE_BYTES:
        chunk = connection.recv(
            min(128, MAX_RESPONSE_BYTES + 1 - len(document))
        )
        if not chunk:
            break
        document.extend(chunk)
    if b"\n" not in document or len(document) > MAX_RESPONSE_BYTES:
        raise FrankStopHelperError("stop response framing is invalid")
    return bytes(document)


def stop_if_needed(*, expected_uid: int = 0, expected_gid: int = 0) -> None:
    value = read_state(
        DEFAULT_STATE_PATH,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    if value is None:
        raise FrankStopHelperError("watchdog state is unavailable")
    if value.state in {IDLE, UNARMED}:
        return
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        # The service answers a stop-all only after its full synchronous
        # native envelope (three sends, one confirmation status, and the
        # bounded confirmation settle, each exchange with a 2-second
        # deadline).  The client deadline must exceed that envelope or this
        # helper reports a false failure while the service is still
        # stopping.
        connection.settimeout(20.0)
        connection.connect(os.fspath(DEFAULT_CONTROL_SOCKET_PATH))
        connection.sendall(encode_request(ControlRequest("stop-all")))
        response = parse_response(_read_response(connection))
    except (
        FrankStopHelperError,
        OSError,
        ValueError,
    ) as error:
        if isinstance(error, FrankStopHelperError):
            raise
        raise FrankStopHelperError(
            "fixed stop request failed"
        ) from error
    finally:
        connection.close()
    if (
        response.get("result") != "ok"
        or response.get("priming") is not False
        or response.get("seconds_remaining_left") != 0
        or response.get("seconds_remaining_right") != 0
    ):
        raise FrankStopHelperError(
            "fixed stop response is not fully inactive"
        )


def main() -> int:
    if len(sys.argv) != 1:
        print(
            "FRANK_CONTROL_STOP_ERROR=helper accepts no arguments",
            file=sys.stderr,
        )
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print(
            "FRANK_CONTROL_STOP_ERROR=helper must run as root",
            file=sys.stderr,
        )
        return 1
    try:
        stop_if_needed(expected_uid=0, expected_gid=0)
    except (FrankStopHelperError, FrankWatchdogStateError):
        print(
            "FRANK_CONTROL_STOP=unconfirmed",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
