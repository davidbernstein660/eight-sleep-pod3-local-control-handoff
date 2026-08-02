#!/usr/bin/env python3
"""Control-capable Frank connection manager with no listener of its own.

The command-14-only runtime stays read-only.  This separate adapter is used
only by the privileged control service and exposes the finite, typed
``FrankController`` surface—never a raw session or generic command builder.
"""

from __future__ import annotations

import threading

from pod3_frank_local_control import (
    FrankController,
    FrankSession,
    FrankStatus,
    FrankTransportError,
    Side,
)
from pod3_frank_unix_runtime import FrankUnixListener


class FrankControlConnectionManager:
    """Retain or replace Frank's session behind the typed control surface."""

    def __init__(self, listener: FrankUnixListener) -> None:
        if not isinstance(listener, FrankUnixListener):
            raise TypeError("listener must be a FrankUnixListener")
        self._listener = listener
        self._session: FrankSession | None = None
        self._lock = threading.Lock()
        self._closed = False
        self._controller = FrankController(self._current_or_accept_session)

    def _current_or_accept_session(self) -> FrankSession:
        with self._lock:
            if self._closed:
                raise FrankTransportError(
                    "control connection manager is closed"
                )
            if self._session is None or self._session.closed:
                self._session = self._listener._accept_session()
            return self._session

    def status(self) -> FrankStatus:
        return self._controller.status()

    def set_side_level(
        self,
        side: Side,
        level: int,
        lease_seconds: int,
        *,
        on_stage=None,
    ) -> FrankStatus:
        return self._controller.set_side_level(
            side,
            level,
            lease_seconds,
            on_stage=on_stage,
        )

    def stop_side(self, side: Side) -> FrankStatus:
        return self._controller.stop_side(side)

    def stop_all(self) -> FrankStatus:
        return self._controller.stop_all()

    def renew_side_level(
        self,
        side: Side,
        level: int,
        lease_seconds: int,
        *,
        on_stage=None,
    ) -> FrankStatus:
        return self._controller.renew_side_level(
            side,
            level,
            lease_seconds,
            on_stage=on_stage,
        )

    def begin_prime(self, *, on_stage=None) -> FrankStatus:
        return self._controller.begin_prime(on_stage=on_stage)

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._session is not None:
                self._session.close()
                self._session = None
            self._listener.close()

    def __enter__(self) -> "FrankControlConnectionManager":
        return self

    def __exit__(self, _type, _value, _traceback) -> None:
        self.close()
