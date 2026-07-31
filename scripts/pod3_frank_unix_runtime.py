#!/usr/bin/env python3
"""Small AF_UNIX server adapter for the Pod 3 Frank protocol core.

Frank is the client. This module binds and listens before Frank starts,
accepts one current connection, and supplies privacy-filtered command-14
status reads through :mod:`pod3_frank_local_control`.

It contains no MQTT, UART, I2C, service-control, firmware, prime,
temperature, duration, generic command, or public raw-session surface. Its
only protocol operation is the privacy-filtered ``read_status`` method.
"""

from __future__ import annotations

import os
import pathlib
import socket
import stat
import threading
from typing import Final

from pod3_frank_local_control import (
    FrankSession,
    FrankStatus,
    FrankTransportError,
)


DEFAULT_SOCKET_PATH: Final = "/run/eight-local/dac.sock"
SOCKET_MODE: Final = 0o600
DEFAULT_ACCEPT_TIMEOUT_SECONDS: Final = 30.0
DEFAULT_EXCHANGE_TIMEOUT_SECONDS: Final = 2.0


class FrankListenerError(FrankTransportError):
    """The fixed Unix listener could not be established safely."""


def _require_timeout(value: float, name: str, maximum: float) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not 0 < value <= maximum
    ):
        raise ValueError(
            "{} must be greater than 0 and at most {}".format(name, maximum)
        )
    return float(value)


def _require_socket_path(value: str | os.PathLike[str]) -> pathlib.Path:
    try:
        path = pathlib.Path(value)
    except TypeError as error:
        raise TypeError("socket_path must be a filesystem path") from error
    if (
        not path.is_absolute()
        or path.name in {"", ".", ".."}
        or any(part in {".", ".."} for part in path.parts)
    ):
        raise ValueError("socket_path must be an absolute file path")
    encoded = os.fsencode(path)
    if b"\x00" in encoded or len(encoded) > 100:
        raise ValueError("socket_path is invalid or too long")
    current = path.parent
    while True:
        try:
            parent_stat = os.lstat(current)
        except OSError as error:
            raise FrankListenerError(
                "socket parent tree is unavailable"
            ) from error
        if not stat.S_ISDIR(parent_stat.st_mode):
            raise FrankListenerError(
                "socket parent tree contains a non-directory"
            )
        if current == current.parent:
            break
        current = current.parent
    return path


def _same_inode(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev == right.st_dev
        and left.st_ino == right.st_ino
        and stat.S_IFMT(left.st_mode) == stat.S_IFMT(right.st_mode)
    )


def _socket_path_is_live(path: pathlib.Path) -> bool:
    """Check Linux's Unix-socket table without connecting to the listener."""

    try:
        with open("/proc/net/unix", "r", encoding="ascii") as handle:
            for line in handle:
                fields = line.rstrip("\n").split(maxsplit=7)
                if len(fields) == 8 and fields[7] == os.fspath(path):
                    return True
    except (OSError, UnicodeError) as error:
        raise FrankListenerError(
            "could not inspect the Unix socket table"
        ) from error
    return False


def _remove_verified_stale_socket(path: pathlib.Path) -> None:
    """Remove only a stable, same-owner socket absent from /proc/net/unix."""

    try:
        initial = os.lstat(path)
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(initial.st_mode):
        raise FrankListenerError("existing socket path is not a socket")
    if initial.st_uid != os.geteuid():
        raise FrankListenerError("existing socket has an unexpected owner")

    if _socket_path_is_live(path):
        raise FrankListenerError("another listener is active")

    try:
        current = os.lstat(path)
    except FileNotFoundError:
        return
    if not _same_inode(initial, current):
        raise FrankListenerError("socket identity changed during stale check")
    os.unlink(path)


class FrankUnixListener:
    """Own exactly one filesystem AF_UNIX listening socket."""

    def __init__(
        self,
        socket_path: str | os.PathLike[str] = DEFAULT_SOCKET_PATH,
        *,
        accept_timeout_seconds: float = DEFAULT_ACCEPT_TIMEOUT_SECONDS,
        exchange_timeout_seconds: float = DEFAULT_EXCHANGE_TIMEOUT_SECONDS,
    ) -> None:
        self._path = _require_socket_path(socket_path)
        self._accept_timeout = _require_timeout(
            accept_timeout_seconds,
            "accept_timeout_seconds",
            300.0,
        )
        self._exchange_timeout = _require_timeout(
            exchange_timeout_seconds,
            "exchange_timeout_seconds",
            10.0,
        )
        self._listener: socket.socket | None = None
        self._bound_stat: os.stat_result | None = None
        self._closed = False

        _remove_verified_stale_socket(self._path)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            listener.settimeout(self._accept_timeout)
            listener.bind(os.fspath(self._path))
            bound_stat = os.lstat(self._path)
            if not stat.S_ISSOCK(bound_stat.st_mode):
                raise FrankListenerError("bound path is not a socket")
            os.chmod(self._path, SOCKET_MODE)
            listener.listen(1)
            ready_stat = os.lstat(self._path)
            if (
                not _same_inode(bound_stat, ready_stat)
                or stat.S_IMODE(ready_stat.st_mode) != SOCKET_MODE
            ):
                raise FrankListenerError(
                    "bound socket identity or mode is not exact"
                )
        except BaseException:
            listener.close()
            try:
                current = os.lstat(self._path)
            except FileNotFoundError:
                current = None
            if (
                current is not None
                and "bound_stat" in locals()
                and _same_inode(bound_stat, current)
            ):
                os.unlink(self._path)
            raise
        self._listener = listener
        self._bound_stat = bound_stat

    @property
    def socket_path(self) -> pathlib.Path:
        return self._path

    @property
    def closed(self) -> bool:
        return self._closed

    def _accept_session(self) -> FrankSession:
        if self._closed or self._listener is None:
            raise FrankListenerError("listener is closed")
        try:
            connection, _address = self._listener.accept()
        except socket.timeout as error:
            raise FrankTransportError("timed out waiting for Frank") from error
        except OSError as error:
            raise FrankTransportError("Frank accept failed") from error
        try:
            return FrankSession(
                connection,
                timeout_seconds=self._exchange_timeout,
            )
        except BaseException:
            connection.close()
            raise

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._listener is not None:
            self._listener.close()
            self._listener = None
        if self._bound_stat is None:
            return
        try:
            current = os.lstat(self._path)
        except FileNotFoundError:
            return
        if _same_inode(self._bound_stat, current):
            os.unlink(self._path)

    def __enter__(self) -> "FrankUnixListener":
        return self

    def __exit__(self, _type, _value, _traceback) -> None:
        self.close()


class FrankConnectionManager:
    """Retain one current Frank session and accept a replacement after loss."""

    def __init__(self, listener: FrankUnixListener) -> None:
        if not isinstance(listener, FrankUnixListener):
            raise TypeError("listener must be a FrankUnixListener")
        self._listener = listener
        self._session: FrankSession | None = None
        self._lock = threading.Lock()
        self._closed = False

    def _current_or_accept_session(self) -> FrankSession:
        with self._lock:
            if self._closed:
                raise FrankTransportError("connection manager is closed")
            if self._session is None or self._session.closed:
                self._session = self._listener._accept_session()
            return self._session

    def read_status(self) -> FrankStatus:
        """Send only command 14 and return the core's privacy-filtered state."""

        return self._current_or_accept_session().get_status()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._session is not None:
                self._session.close()
                self._session = None
            self._listener.close()

    def __enter__(self) -> "FrankConnectionManager":
        return self

    def __exit__(self, _type, _value, _traceback) -> None:
        self.close()
