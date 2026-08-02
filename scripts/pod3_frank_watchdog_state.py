#!/usr/bin/env python3
"""Exact root-only state shared by the Frank control service and watchdog.

The control service writes ``uncertain`` before any request that could arm or
alter actuation.  Only a confirmed inactive command-14 status may write
``idle``.  The separate watchdog treats stale, corrupt, regressed, or
disappearing armed state as a trip; this module performs no service control
and has no I2C, UART, network, MQTT, or generic filesystem surface.
"""

from __future__ import annotations

import json
import os
import pathlib
import stat
from typing import Final


DEFAULT_STATE_PATH: Final = pathlib.Path(
    "/run/eight-local/frank-control-watchdog.json"
)
STATE_SCHEMA: Final = 1
STATE_FILE_MODE: Final = 0o600
STATE_DIRECTORY_MODE: Final = 0o700
MAX_STATE_BYTES: Final = 256
MAX_UNSIGNED: Final = (1 << 64) - 1
IDLE: Final = "idle"
UNARMED: Final = "unarmed"
ARMED: Final = "armed"
UNCERTAIN: Final = "uncertain"
STATES: Final = frozenset({IDLE, UNARMED, ARMED, UNCERTAIN})
SAFE_STATES: Final = frozenset({IDLE, UNARMED})


class FrankWatchdogStateError(RuntimeError):
    """The root-only watchdog state did not satisfy its exact contract."""


class WatchdogState:
    __slots__ = ("deadline_monotonic_ms", "sequence", "state")

    def __init__(
        self,
        *,
        sequence: int,
        state: str,
        deadline_monotonic_ms: int,
    ) -> None:
        if (
            type(sequence) is not int
            or sequence < 1
            or sequence > MAX_UNSIGNED
        ):
            raise FrankWatchdogStateError(
                "watchdog sequence is outside the fixed range"
            )
        if type(state) is not str or state not in STATES:
            raise FrankWatchdogStateError(
                "watchdog state is outside the fixed allowlist"
            )
        if (
            type(deadline_monotonic_ms) is not int
            or deadline_monotonic_ms < 0
            or deadline_monotonic_ms > MAX_UNSIGNED
        ):
            raise FrankWatchdogStateError(
                "watchdog deadline is outside the fixed range"
            )
        if state in SAFE_STATES and deadline_monotonic_ms != 0:
            raise FrankWatchdogStateError(
                "safe watchdog state must have a zero deadline"
            )
        if state not in SAFE_STATES and deadline_monotonic_ms == 0:
            raise FrankWatchdogStateError(
                "armed watchdog state must have a positive deadline"
            )
        object.__setattr__(self, "sequence", sequence)
        object.__setattr__(self, "state", state)
        object.__setattr__(
            self,
            "deadline_monotonic_ms",
            deadline_monotonic_ms,
        )

    def __setattr__(self, _name: str, _value: object) -> None:
        raise AttributeError("WatchdogState is immutable")

    def __eq__(self, other: object) -> bool:
        if type(other) is not WatchdogState:
            return NotImplemented
        return (
            self.sequence == other.sequence
            and self.state == other.state
            and self.deadline_monotonic_ms == other.deadline_monotonic_ms
        )

    def __repr__(self) -> str:
        return (
            "WatchdogState(sequence={!r}, state={!r}, "
            "deadline_monotonic_ms={!r})"
        ).format(
            self.sequence,
            self.state,
            self.deadline_monotonic_ms,
        )


def encode_state(value: WatchdogState) -> bytes:
    if not isinstance(value, WatchdogState):
        raise TypeError("value must be a WatchdogState")
    encoded = (
        json.dumps(
            {
                "deadline_monotonic_ms": value.deadline_monotonic_ms,
                "schema": STATE_SCHEMA,
                "sequence": value.sequence,
                "state": value.state,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("ascii")
        + b"\n"
    )
    if len(encoded) > MAX_STATE_BYTES:
        raise FrankWatchdogStateError(
            "watchdog state exceeds its fixed bound"
        )
    return encoded


def parse_state(document: bytes) -> WatchdogState:
    if (
        type(document) is not bytes
        or not document
        or len(document) > MAX_STATE_BYTES
        or not document.endswith(b"\n")
        or document.count(b"\n") != 1
    ):
        raise FrankWatchdogStateError(
            "watchdog state document framing is invalid"
        )
    try:
        value = json.loads(document.decode("ascii", errors="strict"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise FrankWatchdogStateError(
            "watchdog state document is invalid"
        ) from error
    if type(value) is not dict or set(value) != {
        "deadline_monotonic_ms",
        "schema",
        "sequence",
        "state",
    }:
        raise FrankWatchdogStateError(
            "watchdog state keys are not exact"
        )
    if value["schema"] != STATE_SCHEMA or type(value["schema"]) is not int:
        raise FrankWatchdogStateError(
            "watchdog state schema is invalid"
        )
    state = WatchdogState(
        sequence=value["sequence"],
        state=value["state"],
        deadline_monotonic_ms=value["deadline_monotonic_ms"],
    )
    if encode_state(state) != document:
        raise FrankWatchdogStateError(
            "watchdog state document is not canonical"
        )
    return state


def _same_file(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev == right.st_dev
        and left.st_ino == right.st_ino
        and left.st_size == right.st_size
        and left.st_mtime_ns == right.st_mtime_ns
        and stat.S_IFMT(left.st_mode) == stat.S_IFMT(right.st_mode)
    )


def _require_parent(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    try:
        parent = os.lstat(path.parent)
    except OSError as error:
        raise FrankWatchdogStateError(
            "watchdog state directory is unavailable"
        ) from error
    if (
        not stat.S_ISDIR(parent.st_mode)
        or parent.st_uid != expected_uid
        or parent.st_gid != expected_gid
        or stat.S_IMODE(parent.st_mode) != STATE_DIRECTORY_MODE
    ):
        raise FrankWatchdogStateError(
            "watchdog state directory metadata is not exact"
        )


def read_state(
    path: pathlib.Path = DEFAULT_STATE_PATH,
    *,
    expected_uid: int,
    expected_gid: int,
    missing_ok: bool = False,
) -> WatchdogState | None:
    if not isinstance(path, pathlib.Path) or not path.is_absolute():
        raise TypeError("path must be an absolute pathlib.Path")
    _require_parent(
        path,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    descriptor = None
    try:
        try:
            descriptor = os.open(
                path,
                os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
            )
        except FileNotFoundError:
            if missing_ok:
                return None
            raise FrankWatchdogStateError(
                "watchdog state is missing"
            )
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_uid != expected_uid
            or opened.st_gid != expected_gid
            or stat.S_IMODE(opened.st_mode) != STATE_FILE_MODE
            or opened.st_size < 1
            or opened.st_size > MAX_STATE_BYTES
        ):
            raise FrankWatchdogStateError(
                "watchdog state metadata is not exact"
            )
        chunks = bytearray()
        while len(chunks) < opened.st_size:
            chunk = os.read(descriptor, opened.st_size - len(chunks))
            if not chunk:
                break
            chunks.extend(chunk)
        if len(chunks) != opened.st_size or os.read(descriptor, 1):
            raise FrankWatchdogStateError(
                "watchdog state size changed while reading"
            )
        final = os.fstat(descriptor)
        if not _same_file(opened, final):
            raise FrankWatchdogStateError(
                "watchdog state identity changed while reading"
            )
        return parse_state(bytes(chunks))
    except OSError as error:
        raise FrankWatchdogStateError(
            "watchdog state could not be read"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)


class WatchdogStateWriter:
    """Atomically advance one exact watchdog state file."""

    def __init__(
        self,
        path: pathlib.Path = DEFAULT_STATE_PATH,
        *,
        expected_uid: int,
        expected_gid: int,
        accept_active_state: bool = False,
    ) -> None:
        if not isinstance(path, pathlib.Path) or not path.is_absolute():
            raise TypeError("path must be an absolute pathlib.Path")
        if type(accept_active_state) is not bool:
            raise TypeError("accept_active_state must be a bool")
        self._path = path
        self._uid = expected_uid
        self._gid = expected_gid
        existing = read_state(
            path,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            missing_ok=True,
        )
        if (
            existing is not None
            and existing.state not in SAFE_STATES
            and not accept_active_state
        ):
            # Default callers must never adopt an armed or uncertain record.
            # The control service opts in explicitly and is then required to
            # reconcile toward a confirmed stop before serving requests; the
            # independent watchdog still bounds the recovery window.
            raise FrankWatchdogStateError(
                "existing watchdog state is not safely idle"
            )
        self._sequence = 0 if existing is None else existing.sequence
        self._state = existing

    @property
    def current(self) -> WatchdogState | None:
        return self._state

    def write(self, state: str, deadline_monotonic_ms: int) -> WatchdogState:
        if self._sequence == MAX_UNSIGNED:
            raise FrankWatchdogStateError(
                "watchdog state sequence is exhausted"
            )
        value = WatchdogState(
            sequence=self._sequence + 1,
            state=state,
            deadline_monotonic_ms=deadline_monotonic_ms,
        )
        document = encode_state(value)
        _require_parent(
            self._path,
            expected_uid=self._uid,
            expected_gid=self._gid,
        )
        temporary_name = ".{}.tmp".format(self._path.name)
        directory_descriptor = None
        file_descriptor = None
        renamed = False
        try:
            directory_descriptor = os.open(
                self._path.parent,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
            )
            file_descriptor = os.open(
                temporary_name,
                os.O_WRONLY
                | os.O_CREAT
                | os.O_EXCL
                | os.O_CLOEXEC
                | os.O_NOFOLLOW,
                STATE_FILE_MODE,
                dir_fd=directory_descriptor,
            )
            offset = 0
            while offset < len(document):
                written = os.write(file_descriptor, document[offset:])
                if written <= 0:
                    raise OSError("short watchdog state write")
                offset += written
            os.fchmod(file_descriptor, STATE_FILE_MODE)
            os.fsync(file_descriptor)
            opened = os.fstat(file_descriptor)
            if (
                not stat.S_ISREG(opened.st_mode)
                or opened.st_uid != self._uid
                or opened.st_gid != self._gid
                or stat.S_IMODE(opened.st_mode) != STATE_FILE_MODE
                or opened.st_size != len(document)
            ):
                raise FrankWatchdogStateError(
                    "watchdog temporary metadata is not exact"
                )
            os.close(file_descriptor)
            file_descriptor = None
            os.replace(
                temporary_name,
                self._path.name,
                src_dir_fd=directory_descriptor,
                dst_dir_fd=directory_descriptor,
            )
            renamed = True
            os.fsync(directory_descriptor)
        except OSError as error:
            raise FrankWatchdogStateError(
                "watchdog state could not be written atomically"
            ) from error
        finally:
            if file_descriptor is not None:
                os.close(file_descriptor)
            if directory_descriptor is not None:
                if not renamed:
                    try:
                        os.unlink(
                            temporary_name,
                            dir_fd=directory_descriptor,
                        )
                    except FileNotFoundError:
                        pass
                os.close(directory_descriptor)
        confirmed = read_state(
            self._path,
            expected_uid=self._uid,
            expected_gid=self._gid,
        )
        if confirmed != value:
            raise FrankWatchdogStateError(
                "watchdog state readback differs"
            )
        self._sequence = value.sequence
        self._state = value
        return value
