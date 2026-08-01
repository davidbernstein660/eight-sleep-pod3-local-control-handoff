#!/usr/bin/env python3
"""Run the first local-Frank bridge in command-14-only commissioning mode.

The service binds Frank's fixed AF_UNIX socket through the reviewed listener,
publishes systemd readiness only after that bind/listen succeeds, and then
issues only privacy-filtered command 14 at a fixed cadence. It writes a small
identity-free status document below ``/run/eight-local`` for attended
commissioning.

This module has no MQTT, generic command, prime, temperature-control, UART,
I2C, GPIO, firmware, mount, or service-control surface. It is intentionally
not the final Home Assistant bridge; it is the read-only startup and status
gate that proves Frank can run safely before controls are enabled.
"""

from __future__ import annotations

import json
import os
import pathlib
import signal
import socket
import stat
import sys
import threading
import time
from typing import Callable, Final, Mapping

from pod3_frank_local_control import (
    FrankProtocolError,
    FrankStatus,
    FrankTransportError,
    PROTOCOL_ERROR_REASONS,
)
from pod3_frank_unix_runtime import (
    FrankConnectionManager,
    FrankUnixListener,
)


STATUS_PATH: Final = pathlib.Path("/run/eight-local/frank-status.json")
STATUS_FILE_MODE: Final = 0o600
RUNTIME_DIRECTORY_MODE: Final = 0o700
POLL_INTERVAL_SECONDS: Final = 5.0
ACCEPT_TIMEOUT_SECONDS: Final = 2.0
EXCHANGE_TIMEOUT_SECONDS: Final = 2.0
MAX_STATUS_DOCUMENT_BYTES: Final = 1024
STATUS_SCHEMA: Final = 2
MAX_STATUS_SEQUENCE: Final = (1 << 64) - 1
RESPONSE_FAILURE_REASONS: Final = frozenset(
    {"protocol-{}".format(reason) for reason in PROTOCOL_ERROR_REASONS}
    | {"transport-failed"}
)


class FrankReadOnlyServiceError(RuntimeError):
    """The command-14-only service could not maintain its fixed boundary."""


def _same_inode(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev == right.st_dev
        and left.st_ino == right.st_ino
        and stat.S_IFMT(left.st_mode) == stat.S_IFMT(right.st_mode)
    )


def _status_document(
    status: FrankStatus | None,
    *,
    sequence: int,
    generated_monotonic_ms: int,
    failure_reason: str | None = None,
) -> bytes:
    for name, number in (
        ("sequence", sequence),
        ("generated_monotonic_ms", generated_monotonic_ms),
    ):
        if (
            type(number) is not int
            or number < 0
            or number > MAX_STATUS_SEQUENCE
        ):
            raise FrankReadOnlyServiceError(
                "{} is outside the fixed unsigned range".format(name)
            )
    if failure_reason is not None and (
        type(failure_reason) is not str
        or failure_reason not in RESPONSE_FAILURE_REASONS
    ):
        raise FrankReadOnlyServiceError(
            "response failure reason is outside the fixed allowlist"
        )
    if status is not None and failure_reason is not None:
        raise FrankReadOnlyServiceError(
            "available status cannot carry a response failure reason"
        )
    if status is None:
        value = {
            "available": False,
            "generated_monotonic_ms": generated_monotonic_ms,
            "schema": STATUS_SCHEMA,
            "sequence": sequence,
        }
        if failure_reason is not None:
            value["failure_reason"] = failure_reason
    else:
        if not isinstance(status, FrankStatus):
            raise TypeError("status must be a FrankStatus")
        value = {
            "available": True,
            "current_level_left": status.current_level_left,
            "current_level_right": status.current_level_right,
            "generated_monotonic_ms": generated_monotonic_ms,
            "priming": status.priming,
            "schema": STATUS_SCHEMA,
            "seconds_remaining_left": status.seconds_remaining_left,
            "seconds_remaining_right": status.seconds_remaining_right,
            "sensor_label_present": status.sensor_label_present,
            "sequence": sequence,
            "target_level_left": status.target_level_left,
            "target_level_right": status.target_level_right,
            "water_level_ok": status.water_level_ok,
        }
    encoded = (
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("ascii")
        + b"\n"
    )
    if len(encoded) > MAX_STATUS_DOCUMENT_BYTES:
        raise FrankReadOnlyServiceError(
            "status document exceeds its fixed bound"
        )
    return encoded


def _require_status_parent(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    try:
        parent = os.lstat(path.parent)
    except OSError as error:
        raise FrankReadOnlyServiceError(
            "status directory is unavailable"
        ) from error
    if (
        not stat.S_ISDIR(parent.st_mode)
        or parent.st_uid != expected_uid
        or parent.st_gid != expected_gid
        or stat.S_IMODE(parent.st_mode) != RUNTIME_DIRECTORY_MODE
    ):
        raise FrankReadOnlyServiceError(
            "status directory metadata is not exact"
        )


def _require_existing_status(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    try:
        existing = os.lstat(path)
    except FileNotFoundError:
        return
    except OSError as error:
        raise FrankReadOnlyServiceError(
            "status destination could not be inspected"
        ) from error
    if (
        not stat.S_ISREG(existing.st_mode)
        or existing.st_uid != expected_uid
        or existing.st_gid != expected_gid
        or stat.S_IMODE(existing.st_mode) != STATUS_FILE_MODE
    ):
        raise FrankReadOnlyServiceError(
            "status destination metadata is not exact"
        )


def _write_status_atomic(
    path: pathlib.Path,
    document: bytes,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    if type(document) is not bytes or not document:
        raise FrankReadOnlyServiceError("status document is invalid")
    _require_status_parent(
        path,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    _require_existing_status(
        path,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    temporary_name = ".{}.tmp".format(path.name)
    if os.path.lexists(path.parent / temporary_name):
        raise FrankReadOnlyServiceError(
            "status temporary path already exists"
        )

    directory_descriptor = None
    file_descriptor = None
    renamed = False
    try:
        directory_descriptor = os.open(
            path.parent,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        file_descriptor = os.open(
            temporary_name,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_CLOEXEC
            | os.O_NOFOLLOW,
            0o600,
            dir_fd=directory_descriptor,
        )
        offset = 0
        while offset < len(document):
            written = os.write(file_descriptor, document[offset:])
            if written <= 0:
                raise OSError("short status write")
            offset += written
        os.fchmod(file_descriptor, STATUS_FILE_MODE)
        os.fsync(file_descriptor)
        temporary_stat = os.fstat(file_descriptor)
        if (
            not stat.S_ISREG(temporary_stat.st_mode)
            or temporary_stat.st_uid != expected_uid
            or temporary_stat.st_gid != expected_gid
            or stat.S_IMODE(temporary_stat.st_mode) != STATUS_FILE_MODE
            or temporary_stat.st_size != len(document)
        ):
            raise FrankReadOnlyServiceError(
                "status temporary metadata is not exact"
            )
        os.close(file_descriptor)
        file_descriptor = None
        os.replace(
            temporary_name,
            path.name,
            src_dir_fd=directory_descriptor,
            dst_dir_fd=directory_descriptor,
        )
        renamed = True
        os.fsync(directory_descriptor)
    except (OSError, FrankReadOnlyServiceError) as error:
        if isinstance(error, FrankReadOnlyServiceError):
            raise
        raise FrankReadOnlyServiceError(
            "status document could not be written atomically"
        ) from error
    finally:
        if file_descriptor is not None:
            os.close(file_descriptor)
        if directory_descriptor is not None:
            if not renamed:
                try:
                    os.unlink(temporary_name, dir_fd=directory_descriptor)
                except FileNotFoundError:
                    pass
            os.close(directory_descriptor)

    _require_existing_status(
        path,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )


def _notify_ready(environment: Mapping[str, str] = os.environ) -> None:
    raw_address = environment.get("NOTIFY_SOCKET")
    if not raw_address or "\x00" in raw_address:
        raise FrankReadOnlyServiceError(
            "systemd notify socket is unavailable"
        )
    if raw_address.startswith("@"):
        address = "\x00" + raw_address[1:]
    elif raw_address.startswith("/"):
        address = raw_address
    else:
        raise FrankReadOnlyServiceError(
            "systemd notify socket path is invalid"
        )
    notifier = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        notifier.sendto(
            b"READY=1\nSTATUS=Waiting for local Frank command-14 status",
            address,
        )
    except OSError as error:
        raise FrankReadOnlyServiceError(
            "systemd readiness notification failed"
        ) from error
    finally:
        notifier.close()


def _monotonic_ms() -> int:
    return time.monotonic_ns() // 1_000_000


def _response_failure_reason(error: BaseException) -> str:
    if isinstance(error, FrankProtocolError):
        reason = "protocol-{}".format(error.reason)
    elif isinstance(error, FrankTransportError):
        reason = "transport-failed"
    else:
        raise TypeError("response failure type is not allowlisted")
    if reason not in RESPONSE_FAILURE_REASONS:
        raise FrankReadOnlyServiceError(
            "response failure reason is outside the fixed allowlist"
        )
    return reason


def _report_poll_failure(error: BaseException) -> None:
    if isinstance(error, FrankProtocolError):
        error_name = "FrankProtocolError"
        reason = "command14-protocol-invalid"
    elif isinstance(error, FrankTransportError):
        error_name = "FrankTransportError"
        reason = "command14-transport-failed"
    else:
        raise TypeError("poll failure type is not allowlisted")
    print(
        "FRANK_READ_ONLY_POLL_FAILURE={}:{}".format(
            error_name,
            reason,
        ),
        file=sys.stderr,
    )


def _report_fatal_failure(error: BaseException) -> None:
    if isinstance(error, FrankProtocolError):
        error_name = "FrankProtocolError"
        reason = "command14-protocol-invalid"
    elif isinstance(error, FrankTransportError):
        error_name = "FrankTransportError"
        reason = "command14-transport-failed"
    elif isinstance(error, FrankReadOnlyServiceError):
        error_name = "FrankReadOnlyServiceError"
        reason = "service-boundary-failed"
    elif isinstance(error, OSError):
        error_name = "OSError"
        reason = "operating-system-failed"
    else:
        raise TypeError("fatal failure type is not allowlisted")
    print(
        "FRANK_READ_ONLY_FATAL={}:{}".format(error_name, reason),
        file=sys.stderr,
    )


def _run_read_only_loop(
    listener: FrankUnixListener,
    status_path: pathlib.Path,
    stop_event: threading.Event,
    *,
    expected_uid: int,
    expected_gid: int,
    notify_ready: Callable[[], None],
    manager_factory=FrankConnectionManager,
    wait: Callable[[float], bool] | None = None,
    monotonic_ms: Callable[[], int] = _monotonic_ms,
    report_failure: Callable[[BaseException], None] = _report_poll_failure,
) -> None:
    if wait is None:
        wait = stop_event.wait
    sequence = 1
    _write_status_atomic(
        status_path,
        _status_document(
            None,
            sequence=sequence,
            generated_monotonic_ms=monotonic_ms(),
        ),
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    with manager_factory(listener) as manager:
        notify_ready()
        while not stop_event.is_set():
            failure_reason = None
            try:
                status = manager.read_status()
            except (FrankProtocolError, FrankTransportError) as error:
                report_failure(error)
                failure_reason = _response_failure_reason(error)
                status = None
            if sequence == MAX_STATUS_SEQUENCE:
                raise FrankReadOnlyServiceError(
                    "status sequence exhausted its fixed range"
                )
            sequence += 1
            if status is None:
                document = _status_document(
                    None,
                    sequence=sequence,
                    generated_monotonic_ms=monotonic_ms(),
                    failure_reason=failure_reason,
                )
            else:
                document = _status_document(
                    status,
                    sequence=sequence,
                    generated_monotonic_ms=monotonic_ms(),
                )
            _write_status_atomic(
                status_path,
                document,
                expected_uid=expected_uid,
                expected_gid=expected_gid,
            )
            if wait(POLL_INTERVAL_SECONDS):
                break


def main() -> int:
    if len(sys.argv) != 1:
        print(
            "FRANK_READ_ONLY_ERROR=service accepts no arguments",
            file=sys.stderr,
        )
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print(
            "FRANK_READ_ONLY_ERROR=service must run as root",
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
        with FrankUnixListener(
            accept_timeout_seconds=ACCEPT_TIMEOUT_SECONDS,
            exchange_timeout_seconds=EXCHANGE_TIMEOUT_SECONDS,
        ) as listener:
            _run_read_only_loop(
                listener,
                STATUS_PATH,
                stop_event,
                expected_uid=0,
                expected_gid=0,
                notify_ready=_notify_ready,
            )
    except (
        FrankProtocolError,
        FrankReadOnlyServiceError,
        FrankTransportError,
        OSError,
    ) as error:
        _report_fatal_failure(error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
