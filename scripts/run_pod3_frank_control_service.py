#!/usr/bin/env python3
"""Privileged finite-lease Frank control service with no MQTT or network.

Each accepted ``set`` request sends and confirms a fixed 30-second MCU lease.
No background task renews it: continued actuation requires a new validated
client request.  Before any potentially actuator-affecting exchange, this
process arms the separate watchdog state; only confirmed command-14 state may
disarm it.

The client socket is root-only in this phase.  A later unprivileged MQTT
adapter must receive a separately reviewed identity/permission boundary; it
must not weaken this service's request validation or safety authority.
"""

from __future__ import annotations

import os
import pathlib
import pwd
import re
import signal
import socket
import stat
import struct
import sys
import threading
import time
from typing import Callable, Final, Mapping

from pod3_frank_control_ipc import (
    CLIENT_LIVENESS_SECONDS,
    DEFAULT_CONTROL_SOCKET_PATH,
    ERRORS,
    FIXED_LEASE_SECONDS,
    MAX_REQUEST_BYTES,
    MINIMUM_PRIME_INTERVAL_SECONDS,
    MINIMUM_SET_INTERVAL_SECONDS,
    OPERATION_DEADLINE_SECONDS,
    PRIME_COOLDOWN_SECONDS,
    PRIME_LIVENESS_SECONDS,
    PRIME_OPERATION_DEADLINE_SECONDS,
    PRIME_SESSION_MAX_SECONDS,
    RECOVERY_DEADLINE_SECONDS,
    RECOVERY_RETRY_SECONDS,
    STATUS_POLL_SECONDS,
    ControlRequest,
    FrankControlIpcError,
    encode_error,
    encode_status,
    parse_request,
)
from pod3_frank_control_runtime import FrankControlConnectionManager
from pod3_frank_local_control import (
    PRIME_STAGES,
    SET_STAGES,
    FrankControlError,
    FrankLeaseNotConfirmedError,
    FrankPrimeNotConfirmedError,
    FrankProtocolError,
    FrankRecoveryUnconfirmedError,
    FrankStatus,
    FrankTransportError,
)
from pod3_frank_unix_runtime import (
    FrankUnixListener,
    _remove_verified_stale_socket,
)
from pod3_frank_watchdog_state import (
    ARMED,
    DEFAULT_STATE_PATH,
    IDLE,
    SAFE_STATES,
    UNCERTAIN,
    UNARMED,
    FrankWatchdogStateError,
    WatchdogStateWriter,
)
from run_pod3_frank_read_only_service import (
    STATUS_PATH,
    _response_failure_reason,
    _status_document,
    _write_status_atomic,
)


CONTROL_SOCKET_MODE: Final = 0o660
CONTROL_ACCEPT_TIMEOUT_SECONDS: Final = 0.5
CONTROL_IO_TIMEOUT_SECONDS: Final = 2.0
FRANK_ACCEPT_TIMEOUT_SECONDS: Final = 2.0
FRANK_EXCHANGE_TIMEOUT_SECONDS: Final = 2.0
MQTT_SERVICE_ACCOUNT: Final = "eight-local-mqtt"
_BOUNDED_LOG_TOKEN: Final = re.compile(r"[A-Za-z0-9_-]{1,64}")


class FrankControlServiceError(RuntimeError):
    """The privileged service could not preserve its fixed safety boundary."""


class FrankControlRateLimited(FrankControlIpcError):
    """A valid set request arrived before the fixed renewal interval."""


class FrankControlBusy(FrankControlIpcError):
    """A valid request was rejected because the other mode is active.

    ``token`` is the fixed identity-free rejection: ``prime-active`` when a
    thermal set arrives during owned prime, ``thermal-active`` when a prime
    request arrives during an owned thermal lease.  No native exchange runs
    and no watchdog state changes.
    """

    def __init__(self, token: str) -> None:
        if token not in {
            "prime-active",
            "prime-session-limit",
            "recovering",
            "thermal-active",
        }:
            raise ValueError(
                "busy rejection token is outside the fixed allowlist"
            )
        self.token = token
        super().__init__(token)


class FrankControlNativeFailure(FrankControlServiceError):
    """One native operation failed with a fixed identity-free class.

    ``token`` is always a member of the fixed IPC error allowlist so it can
    cross the client boundary and the journal without exposing response
    bytes.  ``recovered`` is ``True`` only when the side was positively
    confirmed stopped before this failure was raised; ``False`` means the
    actuator state is unknown and the service must fail closed.
    """

    def __init__(self, token: str, *, recovered: bool) -> None:
        if type(token) is not str or token not in ERRORS:
            raise ValueError(
                "native failure token is outside the fixed allowlist"
            )
        if type(recovered) is not bool:
            raise ValueError("native failure recovery flag must be a bool")
        self.token = token
        self.recovered = recovered
        super().__init__(token)


def _classify_native_set_failure(
    stage: str,
    error: BaseException,
) -> FrankControlNativeFailure:
    if type(stage) is not str or (
        stage not in SET_STAGES and stage not in PRIME_STAGES
    ):
        raise FrankControlServiceError(
            "native failure stage is outside the fixed allowlist"
        )
    if isinstance(error, FrankRecoveryUnconfirmedError):
        return FrankControlNativeFailure(
            "native-recovery-failed",
            recovered=False,
        )
    if isinstance(error, FrankLeaseNotConfirmedError):
        return FrankControlNativeFailure(
            "native-confirm-mismatch-{}".format(error.mismatch),
            recovered=True,
        )
    if isinstance(error, FrankPrimeNotConfirmedError):
        return FrankControlNativeFailure(
            "native-prime-confirm-mismatch",
            recovered=True,
        )
    if isinstance(error, FrankProtocolError):
        classification = "protocol"
    elif isinstance(error, FrankTransportError):
        classification = error.reason
    else:
        # A bare control error of unknown provenance must not claim the
        # recovery-stop confirmation that the typed re-raise path proves.
        return FrankControlNativeFailure("native-failed", recovered=False)
    return FrankControlNativeFailure(
        "native-{}-{}".format(stage, classification),
        recovered=True,
    )


def _resolve_mqtt_peer(
    account_name: str = MQTT_SERVICE_ACCOUNT,
) -> tuple[int, int]:
    if type(account_name) is not str or account_name != MQTT_SERVICE_ACCOUNT:
        raise FrankControlServiceError(
            "MQTT service account name is not exact"
        )
    try:
        account = pwd.getpwnam(account_name)
    except KeyError as error:
        raise FrankControlServiceError(
            "MQTT service account is unavailable"
        ) from error
    if (
        account.pw_name != account_name
        or account.pw_uid <= 0
        or account.pw_gid <= 0
    ):
        raise FrankControlServiceError(
            "MQTT service identity is invalid"
        )
    return account.pw_uid, account.pw_gid


def _same_inode(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev == right.st_dev
        and left.st_ino == right.st_ino
        and stat.S_IFMT(left.st_mode) == stat.S_IFMT(right.st_mode)
    )


class RootControlListener:
    """One-request-per-connection exact-peer AF_UNIX listener."""

    def __init__(
        self,
        path: pathlib.Path = DEFAULT_CONTROL_SOCKET_PATH,
        *,
        expected_uid: int = 0,
        expected_gid: int = 0,
        socket_gid: int | None = None,
        allowed_peers: frozenset[tuple[int, int]] | None = None,
    ) -> None:
        if not isinstance(path, pathlib.Path) or not path.is_absolute():
            raise TypeError("control path must be an absolute pathlib.Path")
        if (
            type(expected_uid) is not int
            or expected_uid < 0
            or type(expected_gid) is not int
            or expected_gid < 0
        ):
            raise ValueError("expected peer identity is invalid")
        if socket_gid is None:
            socket_gid = expected_gid
        if type(socket_gid) is not int or socket_gid < 0:
            raise ValueError("control socket group is invalid")
        if allowed_peers is None:
            allowed_peers = frozenset({(expected_uid, expected_gid)})
        if (
            type(allowed_peers) is not frozenset
            or not allowed_peers
            or any(
                type(peer) is not tuple
                or len(peer) != 2
                or type(peer[0]) is not int
                or peer[0] < 0
                or type(peer[1]) is not int
                or peer[1] < 0
                for peer in allowed_peers
            )
        ):
            raise ValueError("allowed control peers are invalid")
        self._path = path
        self._socket_uid = expected_uid
        self._socket_gid = socket_gid
        self._allowed_peers = allowed_peers
        self._listener: socket.socket | None = None
        self._bound_stat: os.stat_result | None = None
        self._closed = False
        _remove_verified_stale_socket(path)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            listener.settimeout(CONTROL_ACCEPT_TIMEOUT_SECONDS)
            listener.bind(os.fspath(path))
            bound = os.lstat(path)
            if not stat.S_ISSOCK(bound.st_mode):
                raise FrankControlServiceError(
                    "control path is not a socket"
                )
            os.chown(path, expected_uid, socket_gid)
            os.chmod(path, CONTROL_SOCKET_MODE)
            listener.listen(4)
            ready = os.lstat(path)
            if (
                not _same_inode(bound, ready)
                or ready.st_uid != expected_uid
                or ready.st_gid != socket_gid
                or stat.S_IMODE(ready.st_mode) != CONTROL_SOCKET_MODE
            ):
                raise FrankControlServiceError(
                    "control socket metadata is not exact"
                )
        except BaseException:
            listener.close()
            try:
                current = os.lstat(path)
            except FileNotFoundError:
                current = None
            if (
                current is not None
                and "bound" in locals()
                and _same_inode(bound, current)
            ):
                os.unlink(path)
            raise
        self._listener = listener
        self._bound_stat = bound

    def accept_request(self) -> tuple[socket.socket, ControlRequest] | None:
        if self._closed or self._listener is None:
            raise FrankControlServiceError("control listener is closed")
        try:
            connection, _address = self._listener.accept()
        except socket.timeout:
            return None
        except OSError as error:
            raise FrankControlServiceError(
                "control accept failed"
            ) from error
        try:
            connection.settimeout(CONTROL_IO_TIMEOUT_SECONDS)
            peer = connection.getsockopt(
                socket.SOL_SOCKET,
                socket.SO_PEERCRED,
                struct.calcsize("3i"),
            )
            peer_pid, peer_uid, peer_gid = struct.unpack("3i", peer)
            if (
                peer_pid < 1
                or (peer_uid, peer_gid) not in self._allowed_peers
            ):
                raise FrankControlIpcError(
                    "control peer credentials are not exact"
                )
            document = bytearray()
            while b"\n" not in document and len(document) <= MAX_REQUEST_BYTES:
                chunk = connection.recv(
                    min(128, MAX_REQUEST_BYTES + 1 - len(document))
                )
                if not chunk:
                    break
                document.extend(chunk)
            request = parse_request(bytes(document))
            return connection, request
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

    def __enter__(self) -> "RootControlListener":
        return self

    def __exit__(self, _type, _value, _traceback) -> None:
        self.close()


class ControlCoordinator:
    """Couple typed Frank operations to independently monitored state."""

    def __init__(
        self,
        manager: FrankControlConnectionManager,
        state_writer: WatchdogStateWriter,
        *,
        monotonic_ms: Callable[[], int],
    ) -> None:
        if not callable(monotonic_ms):
            raise TypeError("monotonic_ms must be callable")
        self._manager = manager
        self._writer = state_writer
        self._monotonic_ms = monotonic_ms
        self._active_deadline_ms = 0
        self._last_set_ms = None
        self._prime_deadline_ms = 0
        self._last_prime_ms = None
        self._prime_session_start_ms = 0
        self._prime_locked_until_ms = 0
        self._last_status: FrankStatus | None = None
        existing = self._writer.current
        if existing is not None and existing.state not in SAFE_STATES:
            # A prior process died while actuation was possibly live.  Keep
            # failing closed toward the watchdog, but grant this process one
            # bounded window to reconcile with a confirmed stop before
            # serving.  The window must exceed the worst residual MCU lease
            # or recovery can never outlast the actuation it is waiting on;
            # it is armed exactly once here and never extended, so a stack
            # that cannot recover still reaches the independent watchdog.
            self._recovering = True
            self._begin_uncertain(
                monotonic_ms(),
                deadline_seconds=RECOVERY_DEADLINE_SECONDS,
            )
        else:
            self._recovering = False
            # Frank cannot connect until this notify service reports ready.
            # This startup record means only that this process has issued no
            # local actuation; it does not fabricate a confirmed inactive
            # MCU status.
            self._writer.write(UNARMED, 0)

    @property
    def recovering(self) -> bool:
        return self._recovering

    def enter_recovery(self) -> None:
        """Fail closed into supervised recovery instead of exiting.

        Losing the process drops the control socket, blanks every Home
        Assistant entity, and costs a systemd restart before anything tries
        to stop the Pod again.  Entering recovery reconciles in place: the
        uncertain record is re-armed for the bounded recovery window,
        requests answer ``recovering``, and the loop retries a confirmed
        stop-all.  The independent watchdog still bounds the window.
        """

        if self._recovering:
            return
        self._recovering = True
        self._active_deadline_ms = 0
        self._prime_deadline_ms = 0
        self._prime_session_start_ms = 0
        self._begin_uncertain(
            self._monotonic_ms(),
            deadline_seconds=RECOVERY_DEADLINE_SECONDS,
        )

    def _classify_stop_failure(
        self,
        error: BaseException,
        side: Side | None,
    ) -> FrankControlNativeFailure:
        """Judge a failed stop by re-reading the actuator state."""

        try:
            status = self._manager.status()
        except (
            FrankControlError,
            FrankProtocolError,
            FrankTransportError,
        ):
            return FrankControlNativeFailure("native-failed", recovered=False)
        stopped = not status.priming and (
            status.seconds_remaining_left == 0
            and status.seconds_remaining_right == 0
            if side is None
            else status.seconds_remaining(side) == 0
        )
        if stopped:
            # The stop actually took effect; only its confirmation was
            # late.  Report it as a bounded, already-recovered failure.
            self._record_confirmed(
                status,
                now=self._monotonic_ms(),
                new_client_lease=False,
            )
            return FrankControlNativeFailure(
                "native-stop-confirmed",
                recovered=True,
            )
        del error
        return FrankControlNativeFailure("native-failed", recovered=False)

    def recover(self) -> FrankStatus | None:
        """Attempt one reconciliation of an inherited non-safe state.

        Returns the confirmed inactive status once recovery succeeds, or
        ``None`` when this attempt could not confirm — including while a
        residual MCU lease is still counting down, which is an expected
        condition rather than a failure.  The recovery deadline armed at
        construction is never extended here, so repeated inability to
        confirm still reaches the independent watchdog.  Only genuinely
        unexpected errors propagate.
        """

        if not self._recovering:
            raise FrankControlServiceError(
                "recovery was requested without an inherited state"
            )
        try:
            status = self._manager.stop_all()
        except (
            FrankControlError,
            FrankProtocolError,
            FrankTransportError,
        ):
            return None
        if (
            status.priming
            or status.seconds_remaining_left > 0
            or status.seconds_remaining_right > 0
        ):
            self._last_status = status
            return None
        self._last_status = status
        self._active_deadline_ms = 0
        self._prime_deadline_ms = 0
        self._writer.write(IDLE, 0)
        self._recovering = False
        return status

    @property
    def watchdog_state(self) -> str:
        current = self._writer.current
        if current is None:
            raise FrankControlServiceError(
                "watchdog state was not initialized"
            )
        return current.state

    def _operation_deadline(self, now: int) -> int:
        return now + OPERATION_DEADLINE_SECONDS * 1000

    def _begin_uncertain(
        self,
        now: int,
        *,
        deadline_seconds: int = OPERATION_DEADLINE_SECONDS,
    ) -> None:
        self._writer.write(UNCERTAIN, now + deadline_seconds * 1000)

    def _record_confirmed(
        self,
        status: FrankStatus,
        *,
        now: int,
        new_client_lease: bool,
        new_prime_lease: bool = False,
    ) -> FrankStatus:
        if not isinstance(status, FrankStatus):
            raise TypeError("status must be a FrankStatus")
        active = (
            status.priming
            or status.seconds_remaining_left > 0
            or status.seconds_remaining_right > 0
        )
        self._last_status = status
        if not active:
            self._active_deadline_ms = 0
            self._prime_deadline_ms = 0
            self._prime_session_start_ms = 0
            self._writer.write(IDLE, 0)
            return status
        if status.priming:
            if (
                status.seconds_remaining_left > 0
                or status.seconds_remaining_right > 0
            ):
                # Simultaneous prime and thermal state is never owned by
                # this service and fails closed.
                self._begin_uncertain(now)
                raise FrankControlServiceError(
                    "unowned prime state is not accepted"
                )
            if new_prime_lease:
                self._prime_deadline_ms = (
                    now + PRIME_LIVENESS_SECONDS * 1000
                )
            if (
                self._prime_deadline_ms == 0
                or now >= self._prime_deadline_ms
            ):
                self._begin_uncertain(now)
                raise FrankControlServiceError(
                    "unowned prime state is not accepted"
                )
            self._writer.write(ARMED, self._prime_deadline_ms)
            return status
        self._prime_deadline_ms = 0
        self._prime_session_start_ms = 0
        if new_client_lease:
            self._active_deadline_ms = (
                now + CLIENT_LIVENESS_SECONDS * 1000
            )
        if (
            self._active_deadline_ms == 0
            or now >= self._active_deadline_ms
        ):
            self._begin_uncertain(now)
            raise FrankControlServiceError(
                "active state lacks current client liveness"
            )
        self._writer.write(ARMED, self._active_deadline_ms)
        return status

    def handle(self, request: ControlRequest) -> FrankStatus:
        if not isinstance(request, ControlRequest):
            raise TypeError("request must be a ControlRequest")
        if self._recovering:
            raise FrankControlBusy("recovering")
        now = self._monotonic_ms()
        if request.operation == "status":
            status = self._manager.status()
            return self._record_confirmed(
                status,
                now=now,
                new_client_lease=False,
            )
        if request.operation == "prime":
            if (
                self._last_prime_ms is not None
                and now - self._last_prime_ms
                < MINIMUM_PRIME_INTERVAL_SECONDS * 1000
            ):
                raise FrankControlRateLimited(
                    "prime request arrived before its renewal interval"
                )
            if (
                self._prime_deadline_ms == 0
                and self._active_deadline_ms != 0
                and now < self._active_deadline_ms
            ):
                raise FrankControlBusy("thermal-active")
            if now < self._prime_locked_until_ms:
                # The non-renewable session cap was reached; a new session
                # requires a fresh owner action after this cooldown, which
                # outlasts any renewal already in flight.
                raise FrankControlBusy("prime-session-limit")
            session_active = (
                self._prime_deadline_ms != 0
                and now < self._prime_deadline_ms
            )
            if (
                session_active
                and self._prime_session_start_ms != 0
                and now - self._prime_session_start_ms
                >= PRIME_SESSION_MAX_SECONDS * 1000
            ):
                self._begin_uncertain(
                    now,
                    deadline_seconds=PRIME_OPERATION_DEADLINE_SECONDS,
                )
                status = self._manager.stop_all()
                self._prime_deadline_ms = 0
                self._prime_session_start_ms = 0
                self._prime_locked_until_ms = (
                    self._monotonic_ms() + PRIME_COOLDOWN_SECONDS * 1000
                )
                self._record_confirmed(
                    status,
                    now=self._monotonic_ms(),
                    new_client_lease=False,
                )
                _log_bounded("FRANK_CONTROL_PRIME_SESSION", "capped")
                raise FrankControlBusy("prime-session-limit")
            self._begin_uncertain(
                now,
                deadline_seconds=PRIME_OPERATION_DEADLINE_SECONDS,
            )
            if session_active:
                # Owned renewal: confirm the priming flag from fresh status
                # and extend the service-side liveness deadline.  Plain
                # status requests never renew it.
                status = self._manager.status()
                confirmed_at = self._monotonic_ms()
                result = self._record_confirmed(
                    status,
                    now=confirmed_at,
                    new_client_lease=False,
                    new_prime_lease=status.priming,
                )
                self._last_prime_ms = confirmed_at
                return result
            stage_seen = [PRIME_STAGES[0]]

            def observe_prime_stage(name: str) -> None:
                stage_seen[0] = name

            try:
                status = self._manager.begin_prime(
                    on_stage=observe_prime_stage,
                )
            except (
                FrankControlError,
                FrankProtocolError,
                FrankTransportError,
            ) as error:
                raise _classify_native_set_failure(
                    stage_seen[0],
                    error,
                ) from error
            confirmed_at = self._monotonic_ms()
            result = self._record_confirmed(
                status,
                now=confirmed_at,
                new_client_lease=False,
                new_prime_lease=True,
            )
            self._prime_session_start_ms = confirmed_at
            self._last_prime_ms = confirmed_at
            return result
        if request.operation == "set":
            if (
                self._last_set_ms is not None
                and now - self._last_set_ms
                < MINIMUM_SET_INTERVAL_SECONDS * 1000
            ):
                raise FrankControlRateLimited(
                    "set request arrived before its renewal interval"
                )
            if (
                self._prime_deadline_ms != 0
                and now < self._prime_deadline_ms
            ):
                raise FrankControlBusy("prime-active")
            # A renewal of an already-confirmed identical target only
            # reloads the countdown, so the firmware's thermal regulation
            # is never interrupted; every other request keeps the full
            # fail-toward-off fresh-set sequence.
            renewal = (
                self._active_deadline_ms != 0
                and now < self._active_deadline_ms
                and self._last_status is not None
                and not self._last_status.priming
                and self._last_status.target_level(request.side)
                == request.level
                and self._last_status.seconds_remaining(request.side) > 0
            )
            self._begin_uncertain(now)
            stage_seen = [SET_STAGES[0]]

            def observe_stage(name: str) -> None:
                stage_seen[0] = name

            try:
                if renewal:
                    status = self._manager.renew_side_level(
                        request.side,
                        request.level,
                        FIXED_LEASE_SECONDS,
                        on_stage=observe_stage,
                    )
                else:
                    status = self._manager.set_side_level(
                        request.side,
                        request.level,
                        FIXED_LEASE_SECONDS,
                        on_stage=observe_stage,
                    )
            except (
                FrankControlError,
                FrankProtocolError,
                FrankTransportError,
            ) as error:
                raise _classify_native_set_failure(
                    stage_seen[0],
                    error,
                ) from error
            confirmed_at = self._monotonic_ms()
            result = self._record_confirmed(
                status,
                now=confirmed_at,
                new_client_lease=True,
            )
            self._last_set_ms = confirmed_at
            return result
        prime_owned = (
            self._prime_deadline_ms != 0 and now < self._prime_deadline_ms
        )
        stop_deadline = (
            PRIME_OPERATION_DEADLINE_SECONDS
            if prime_owned
            else OPERATION_DEADLINE_SECONDS
        )
        if request.operation in {"stop", "stop-all"}:
            self._begin_uncertain(now, deadline_seconds=stop_deadline)
            side = request.side if request.operation == "stop" else None
            try:
                if side is None:
                    status = self._manager.stop_all()
                else:
                    status = self._manager.stop_side(side)
            except (
                FrankControlError,
                FrankProtocolError,
                FrankTransportError,
            ) as error:
                raise self._classify_stop_failure(error, side) from error
            return self._record_confirmed(
                status,
                now=self._monotonic_ms(),
                new_client_lease=False,
            )
        raise FrankControlServiceError("request operation became invalid")

    def poll(self) -> FrankStatus:
        status = self._manager.status()
        return self._record_confirmed(
            status,
            now=self._monotonic_ms(),
            new_client_lease=False,
        )

    def shutdown(self) -> None:
        if self.watchdog_state in SAFE_STATES:
            return
        if self._recovering:
            self.recover()
        else:
            self.handle(ControlRequest("stop-all"))
        if self.watchdog_state != IDLE:
            raise FrankControlServiceError(
                "shutdown did not leave watchdog idle"
            )


def _monotonic_ms() -> int:
    return time.monotonic_ns() // 1_000_000


def _notify_ready(environment: Mapping[str, str] = os.environ) -> None:
    raw_address = environment.get("NOTIFY_SOCKET")
    if not raw_address or "\x00" in raw_address:
        raise FrankControlServiceError(
            "systemd notify socket is unavailable"
        )
    if raw_address.startswith("@"):
        address = "\x00" + raw_address[1:]
    elif raw_address.startswith("/"):
        address = raw_address
    else:
        raise FrankControlServiceError(
            "systemd notify socket path is invalid"
        )
    notifier = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        notifier.sendto(
            b"READY=1\nSTATUS=Waiting for bounded local control requests",
            address,
        )
    except OSError as error:
        raise FrankControlServiceError(
            "systemd readiness notification failed"
        ) from error
    finally:
        notifier.close()


def _publish_status(status: FrankStatus | None, failure_reason=None) -> None:
    _publish_status.sequence += 1
    _write_status_atomic(
        STATUS_PATH,
        _status_document(
            status,
            sequence=_publish_status.sequence,
            generated_monotonic_ms=_monotonic_ms(),
            failure_reason=failure_reason,
        ),
        expected_uid=0,
        expected_gid=0,
    )


_publish_status.sequence = 0


def _log_bounded(key: str, value: str) -> None:
    """Emit one fixed identity-free evidence line to the unit journal."""

    if not _BOUNDED_LOG_TOKEN.fullmatch(key) or not _BOUNDED_LOG_TOKEN.fullmatch(
        value
    ):
        raise FrankControlServiceError(
            "journal evidence line is outside the fixed shape"
        )
    print("{}={}".format(key, value), file=sys.stderr, flush=True)


def _safe_send(
    connection: socket.socket,
    document: bytes,
    operation: str,
) -> None:
    """Send one response; a departed client must never stop the service."""

    try:
        connection.sendall(document)
    except OSError:
        _log_bounded("FRANK_CONTROL_CLIENT_GONE", operation)


def _run_control_loop(
    control_listener: RootControlListener,
    coordinator: ControlCoordinator,
    stop_event: threading.Event,
    *,
    notify_ready: Callable[[], None],
    monotonic_ms: Callable[[], int] = _monotonic_ms,
    publish_status: Callable[[FrankStatus | None, str | None], None]
    | None = None,
) -> None:
    if publish_status is None:
        publish_status = lambda status, reason=None: _publish_status(  # noqa: E731
            status,
            reason,
        )
    publish_status(None, None)
    notify_ready()
    next_poll_ms = monotonic_ms() + STATUS_POLL_SECONDS * 1000
    # Zero means the first recovery attempt is due immediately; the clock is
    # only read inside the recovering branch.
    next_recovery_ms = 0
    while not stop_event.is_set():
        accepted = None
        try:
            accepted = control_listener.accept_request()
        except FrankControlIpcError:
            continue
        if accepted is not None:
            connection, request = accepted
            try:
                try:
                    status = coordinator.handle(request)
                except FrankControlRateLimited:
                    _safe_send(
                        connection,
                        encode_error("rate-limited"),
                        request.operation,
                    )
                except FrankControlBusy as busy:
                    _safe_send(
                        connection,
                        encode_error(busy.token),
                        request.operation,
                    )
                except FrankControlNativeFailure as failure:
                    _log_bounded(
                        "FRANK_CONTROL_NATIVE_FAILURE",
                        failure.token,
                    )
                    _log_bounded(
                        "FRANK_CONTROL_NATIVE_RECOVERY",
                        "confirmed" if failure.recovered else "unconfirmed",
                    )
                    _safe_send(
                        connection,
                        encode_error(failure.token),
                        request.operation,
                    )
                    if not failure.recovered:
                        # Actuator state is unknown.  Fail closed in place:
                        # supervised recovery keeps trying a confirmed stop
                        # under the same watchdog bound, without dropping
                        # the socket and blanking every entity.
                        coordinator.enter_recovery()
                        continue
                    # The side was positively confirmed stopped.  One
                    # ordinary poll settles the watchdog record from the
                    # confirmed status; if even that fails the service
                    # exits and the watchdog deadline stands.
                    settled = coordinator.poll()
                    publish_status(settled, None)
                except (
                    FrankControlError,
                    FrankControlServiceError,
                    FrankProtocolError,
                    FrankTransportError,
                ):
                    # Non-set native failures remain fatal fail-closed, but
                    # the client still receives one bounded reason instead
                    # of a silent connection loss.
                    _log_bounded(
                        "FRANK_CONTROL_NATIVE_FAILURE",
                        "native-failed",
                    )
                    _safe_send(
                        connection,
                        encode_error("native-failed"),
                        request.operation,
                    )
                    coordinator.enter_recovery()
                    continue
                else:
                    publish_status(status, None)
                    _safe_send(
                        connection,
                        encode_status(status),
                        request.operation,
                    )
            finally:
                connection.close()
        if coordinator.recovering:
            now = monotonic_ms()
            if now < next_recovery_ms:
                continue
            next_recovery_ms = now + RECOVERY_RETRY_SECONDS * 1000
            settled = coordinator.recover()
            if settled is None:
                # Not confirmed yet: a residual lease may still be counting
                # down at the MCU.  Retry on the fixed backoff; the recovery
                # deadline armed at construction still bounds the attempt.
                _log_bounded("FRANK_CONTROL_RECOVERY", "pending")
                continue
            _log_bounded("FRANK_CONTROL_RECOVERY", "confirmed")
            publish_status(settled, None)
            next_poll_ms = monotonic_ms() + STATUS_POLL_SECONDS * 1000
        now = monotonic_ms()
        if now < next_poll_ms:
            continue
        next_poll_ms = now + STATUS_POLL_SECONDS * 1000
        try:
            status = coordinator.poll()
        except FrankControlServiceError:
            # An active state this process cannot account for — for example
            # a residual lease after a restart — is reconciled by supervised
            # recovery rather than by exiting.
            _log_bounded("FRANK_CONTROL_RECOVERY", "entered")
            coordinator.enter_recovery()
            continue
        except (FrankProtocolError, FrankTransportError) as error:
            if coordinator.watchdog_state not in SAFE_STATES:
                current = coordinator._writer.current
                deadline = (
                    now + OPERATION_DEADLINE_SECONDS * 1000
                    if current is None or current.state in SAFE_STATES
                    else current.deadline_monotonic_ms
                )
                coordinator._writer.write(UNCERTAIN, deadline)
                raise
            publish_status(None, _response_failure_reason(error))
        else:
            publish_status(status, None)


def main() -> int:
    if len(sys.argv) != 1:
        print(
            "FRANK_CONTROL_ERROR=service accepts no arguments",
            file=sys.stderr,
        )
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print(
            "FRANK_CONTROL_ERROR=service must run as root",
            file=sys.stderr,
        )
        return 1
    stop_event = threading.Event()
    try:
        mqtt_uid, mqtt_gid = _resolve_mqtt_peer()
    except FrankControlServiceError:
        print(
            "FRANK_CONTROL_FATAL=control-boundary-failed",
            file=sys.stderr,
        )
        return 1

    def request_stop(_signal_number, _frame) -> None:
        stop_event.set()

    signal.signal(signal.SIGHUP, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    coordinator = None
    try:
        state_writer = WatchdogStateWriter(
            DEFAULT_STATE_PATH,
            expected_uid=0,
            expected_gid=0,
            accept_active_state=True,
        )
        with FrankUnixListener(
            accept_timeout_seconds=FRANK_ACCEPT_TIMEOUT_SECONDS,
            exchange_timeout_seconds=FRANK_EXCHANGE_TIMEOUT_SECONDS,
        ) as frank_listener, RootControlListener(
            socket_gid=mqtt_gid,
            allowed_peers=frozenset(
                {
                    (0, 0),
                    (mqtt_uid, mqtt_gid),
                }
            ),
        ) as control_listener, (
            FrankControlConnectionManager(frank_listener)
        ) as manager:
            coordinator = ControlCoordinator(
                manager,
                state_writer,
                monotonic_ms=_monotonic_ms,
            )
            _run_control_loop(
                control_listener,
                coordinator,
                stop_event,
                notify_ready=_notify_ready,
            )
            coordinator.shutdown()
    except (
        FrankControlError,
        FrankControlIpcError,
        FrankControlServiceError,
        FrankProtocolError,
        FrankTransportError,
        FrankWatchdogStateError,
        OSError,
    ):
        print(
            "FRANK_CONTROL_FATAL=control-boundary-failed",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
