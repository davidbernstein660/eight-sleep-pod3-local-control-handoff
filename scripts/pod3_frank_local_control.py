#!/usr/bin/env python3
"""Small, offline-testable client core for the Pod 3 Frank Unix protocol.

This module deliberately contains no executable entry point, MQTT client,
network listener, UART access, service control, firmware path, or generic
Frank-command builder. A later deployment adapter may provide an already
connected Unix-domain socket after the stock Frank startup boundary has been
reviewed separately.
"""

from __future__ import annotations

from enum import Enum
import socket
import threading
import time
from typing import Callable, Final


MESSAGE_SEPARATOR: Final = b"\n\n"
RESPONSE_SETTLE_SECONDS: Final = 0.010
MAX_RESPONSE_BYTES: Final = 4096
MAX_STATUS_LINES: Final = 64
MAX_EXTENSION_VALUE_BYTES: Final = 512
# Release-1 worst-case command duration after loss of the local controller.
# The first attended actuation test must still prove that Frozen autonomously
# expires this countdown; status reporting alone is not that proof.
MAX_CONTROL_LEASE_SECONDS: Final = 900
MAX_PRIME_INTERVAL_SECONDS: Final = 120
MAX_REPORTED_DURATION_SECONDS: Final = 2_147_483_647

_COMMAND_DURATION_LEFT: Final = 9
_COMMAND_DURATION_RIGHT: Final = 10
_COMMAND_LEVEL_LEFT: Final = 11
_COMMAND_LEVEL_RIGHT: Final = 12
_COMMAND_PRIME_START: Final = 13
_COMMAND_STATUS: Final = 14
_COMMAND_PRIME_STOP: Final = 18

_REQUIRED_STATUS_KEYS: Final = frozenset(
    {
        "tgHeatLevelR",
        "tgHeatLevelL",
        "heatTimeL",
        "heatLevelL",
        "heatTimeR",
        "heatLevelR",
        "sensorLabel",
        "waterLevel",
        "priming",
        "settings",
    }
)
_OPTIONAL_STATUS_KEYS: Final = frozenset({"doubleTap", "tripleTap", "quadTap"})

TRANSPORT_ERROR_REASONS: Final = frozenset({"closed", "io", "timeout"})
SET_STAGES: Final = ("duration-zero", "level", "lease", "confirm")
PRIME_STAGES: Final = ("prime-start", "prime-confirm")
CONFIRM_MISMATCH_FIELDS: Final = frozenset({"both", "duration", "level"})
# Frank's status document is a cache refreshed from the Frozen MCU
# asynchronously, so the status read immediately after a control sequence
# can lag the accepted state.  A bounded settle re-reads the confirmation a
# fixed number of times before the sequence fails toward off.  The count and
# spacing are sized so the worst-case set envelope stays inside the
# uncertain watchdog deadline.
CONFIRM_SETTLE_ATTEMPTS: Final = 2
CONFIRM_SETTLE_WAIT_SECONDS: Final = 0.5
# The priming flag lags far behind thermal state: one live run proved that
# a ~1-second window after an accepted command 13 never observed it.  Prime
# is attended, pump-only actuation with no MCU lease, so its confirmation
# (and the matching stop-side clearing) gets a longer bounded window that
# covers one full internal Frank/Frozen status refresh cycle.
PRIME_CONFIRM_SETTLE_ATTEMPTS: Final = 10
PRIME_CONFIRM_SETTLE_WAIT_SECONDS: Final = 1.0

PROTOCOL_ERROR_REASONS: Final = frozenset(
    {
        "boolean-format",
        "extension-value-size",
        "integer-format",
        "integer-range",
        "optional-value-size",
        "response-bom",
        "response-forbidden-byte",
        "response-frame-size",
        "response-line-count-high",
        "response-line-empty-interior",
        "response-line-empty-leading",
        "response-line-empty-trailing",
        "response-size",
        "response-utf8",
        "sensor-label-shape",
        "settings-hex",
        "settings-shape",
        "status-key-duplicate",
        "status-key-missing",
        "status-key-shape",
        "status-line-delimiter",
    }
)


class FrankProtocolError(ValueError):
    """Frank emitted data outside the documented, bounded protocol."""

    def __init__(self, reason: str) -> None:
        if type(reason) is not str or reason not in PROTOCOL_ERROR_REASONS:
            raise ValueError("protocol reason is outside the fixed allowlist")
        self.reason = reason
        super().__init__(reason)


class FrankTransportError(RuntimeError):
    """The connected Frank socket could not complete one exchange.

    ``reason`` is a fixed identity-free class: ``timeout`` when Frank sent no
    complete response inside the exchange deadline, ``closed`` when the
    connection ended before a complete response, and ``io`` otherwise.
    """

    def __init__(self, message: str, *, reason: str = "io") -> None:
        if type(reason) is not str or reason not in TRANSPORT_ERROR_REASONS:
            raise ValueError("transport reason is outside the fixed allowlist")
        self.reason = reason
        super().__init__(message)


class FrankControlError(RuntimeError):
    """A bounded high-level control operation could not be confirmed."""


class FrankLeaseNotConfirmedError(FrankControlError):
    """Frank's status did not confirm the requested finite lease.

    Raised only after the recovery stop was positively confirmed, so the
    actuator state is known-stopped when this error is observed.
    ``mismatch`` names the fixed unconfirmed field: ``level`` when the
    target level did not match, ``duration`` when the finite lease did not
    match, and ``both`` otherwise.
    """

    def __init__(self, message: str, *, mismatch: str = "both") -> None:
        if (
            type(mismatch) is not str
            or mismatch not in CONFIRM_MISMATCH_FIELDS
        ):
            raise ValueError(
                "mismatch field is outside the fixed allowlist"
            )
        self.mismatch = mismatch
        super().__init__(message)


class FrankRecoveryUnconfirmedError(FrankControlError):
    """A control failure occurred and the recovery stop is unconfirmed.

    The actuator state is unknown when this error is observed; callers must
    fail closed toward the independent watchdog/e-stop boundary.
    """


class FrankPrimeNotConfirmedError(FrankControlError):
    """Frank's status did not confirm the requested prime state.

    Raised only after the recovery all-stop was positively confirmed, so the
    actuator state is known-stopped when this error is observed.
    """


class Side(str, Enum):
    LEFT = "left"
    RIGHT = "right"


class _ImmutableSlotsRecord:
    """Dependency-free value semantics for the two small protocol records."""

    __slots__ = ()

    def __setattr__(self, _name: str, _value: object) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable")

    def __delattr__(self, _name: str) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable")

    def __repr__(self) -> str:
        fields = ", ".join(
            f"{name}={getattr(self, name)!r}" for name in type(self).__slots__
        )
        return f"{type(self).__name__}({fields})"

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return NotImplemented
        return all(
            getattr(self, name) == getattr(other, name)
            for name in type(self).__slots__
        )

    def __hash__(self) -> int:
        return hash(
            tuple(getattr(self, name) for name in type(self).__slots__)
        )


class FrankStatus(_ImmutableSlotsRecord):
    """Privacy-filtered state returned by command 14.

    ``sensorLabel`` is validated but intentionally not retained. It may carry
    hardware identity, which is not needed for local thermal control.
    """

    __slots__ = (
        "target_level_left",
        "target_level_right",
        "seconds_remaining_left",
        "seconds_remaining_right",
        "current_level_left",
        "current_level_right",
        "water_level_ok",
        "priming",
        "settings_hex",
        "sensor_label_present",
    )

    def __init__(
        self,
        target_level_left: int,
        target_level_right: int,
        seconds_remaining_left: int,
        seconds_remaining_right: int,
        current_level_left: int,
        current_level_right: int,
        water_level_ok: bool,
        priming: bool,
        settings_hex: str,
        sensor_label_present: bool,
    ) -> None:
        object.__setattr__(self, "target_level_left", target_level_left)
        object.__setattr__(self, "target_level_right", target_level_right)
        object.__setattr__(
            self,
            "seconds_remaining_left",
            seconds_remaining_left,
        )
        object.__setattr__(
            self,
            "seconds_remaining_right",
            seconds_remaining_right,
        )
        object.__setattr__(self, "current_level_left", current_level_left)
        object.__setattr__(self, "current_level_right", current_level_right)
        object.__setattr__(self, "water_level_ok", water_level_ok)
        object.__setattr__(self, "priming", priming)
        object.__setattr__(self, "settings_hex", settings_hex)
        object.__setattr__(
            self,
            "sensor_label_present",
            sensor_label_present,
        )

    def seconds_remaining(self, side: Side) -> int:
        _require_side(side)
        if side is Side.LEFT:
            return self.seconds_remaining_left
        return self.seconds_remaining_right

    def target_level(self, side: Side) -> int:
        _require_side(side)
        if side is Side.LEFT:
            return self.target_level_left
        return self.target_level_right


class ControlPlan(_ImmutableSlotsRecord):
    """An exact ordered group of documented Frank requests."""

    __slots__ = ("name", "requests", "deadline_seconds")

    def __init__(
        self,
        name: str,
        requests: tuple[bytes, ...],
        deadline_seconds: int | None = None,
    ) -> None:
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "requests", requests)
        object.__setattr__(self, "deadline_seconds", deadline_seconds)


def _require_side(side: Side) -> None:
    if type(side) is not Side:
        raise TypeError("side must be a Side")


def _require_plain_int(value: int, name: str) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    return value


def _encode_no_argument(command: int) -> bytes:
    return f"{command}".encode("ascii") + MESSAGE_SEPARATOR


def _encode_empty_argument(command: int) -> bytes:
    """Encode a no-value command in the reference client's exact form.

    The pinned reference client sends every command with an argument line
    and uses the literal placeholder ``empty`` when there is no value.  One
    live run proved that command 13 sent without that placeholder is
    silently ineffective, while command 14 tolerates the bare form; the
    bare form is therefore kept only where it is live-proven.
    """

    return f"{command}\nempty".encode("ascii") + MESSAGE_SEPARATOR


def _encode_integer_argument(command: int, value: int) -> bytes:
    return f"{command}\n{value}".encode("ascii") + MESSAGE_SEPARATOR


def _validate_encoded_request(request: bytes) -> None:
    """Reject every wire request outside this module's exact command surface."""

    if type(request) is not bytes or not request.endswith(MESSAGE_SEPARATOR):
        raise TypeError("request must be an encoded Frank request")
    if request.count(MESSAGE_SEPARATOR) != 1:
        raise ValueError("request must contain exactly one terminator")
    body = request[: -len(MESSAGE_SEPARATOR)]
    try:
        text = body.decode("ascii", errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError("request must be canonical ASCII") from error
    parts = text.split("\n")
    if parts == [str(_COMMAND_STATUS)]:
        return
    if parts == [str(_COMMAND_PRIME_START), "empty"]:
        return
    if parts == [str(_COMMAND_PRIME_STOP), "empty"]:
        return
    if len(parts) != 2:
        raise ValueError("request has an invalid argument count")
    command_text, value_text = parts
    if not value_text or value_text.startswith("+"):
        raise ValueError("request argument is not canonical")
    if value_text == "-0" or value_text.startswith("0") and len(value_text) > 1:
        raise ValueError("request argument is not canonical")
    if value_text.startswith("-0"):
        raise ValueError("request argument is not canonical")
    digits = value_text[1:] if value_text.startswith("-") else value_text
    if not digits.isdigit():
        raise ValueError("request argument is not canonical")
    value = int(value_text, 10)
    if command_text in {
        str(_COMMAND_DURATION_LEFT),
        str(_COMMAND_DURATION_RIGHT),
    }:
        if 0 <= value <= MAX_CONTROL_LEASE_SECONDS:
            return
    elif command_text in {
        str(_COMMAND_LEVEL_LEFT),
        str(_COMMAND_LEVEL_RIGHT),
    }:
        if -100 <= value <= 100:
            return
    raise ValueError("request is outside the exact control allowlist")


def status_request() -> bytes:
    return _encode_no_argument(_COMMAND_STATUS)


def duration_request(side: Side, seconds: int) -> bytes:
    _require_side(side)
    seconds = _require_plain_int(seconds, "seconds")
    if not 0 <= seconds <= MAX_CONTROL_LEASE_SECONDS:
        raise ValueError(
            f"seconds must be between 0 and {MAX_CONTROL_LEASE_SECONDS}"
        )
    command = (
        _COMMAND_DURATION_LEFT if side is Side.LEFT else _COMMAND_DURATION_RIGHT
    )
    return _encode_integer_argument(command, seconds)


def level_request(side: Side, level: int) -> bytes:
    _require_side(side)
    level = _require_plain_int(level, "level")
    if not -100 <= level <= 100:
        raise ValueError("level must be between -100 and 100")
    command = _COMMAND_LEVEL_LEFT if side is Side.LEFT else _COMMAND_LEVEL_RIGHT
    return _encode_integer_argument(command, level)


def prime_start_request() -> bytes:
    return _encode_empty_argument(_COMMAND_PRIME_START)


def prime_stop_request() -> bytes:
    return _encode_empty_argument(_COMMAND_PRIME_STOP)


def side_level_plan(
    side: Side,
    level: int,
    lease_seconds: int,
) -> ControlPlan:
    """Build a finite side-control sequence from Frank's native level.

    The side is first placed at duration zero, then its target level is
    changed, then a finite lease is armed. A partial sequence therefore fails
    toward off rather than leaving an unbounded new target active.
    """

    _require_side(side)
    level = _require_plain_int(level, "level")
    if not -100 <= level <= 100:
        raise ValueError("level must be between -100 and 100")
    lease_seconds = _require_plain_int(lease_seconds, "lease_seconds")
    if not 1 <= lease_seconds <= MAX_CONTROL_LEASE_SECONDS:
        raise ValueError(
            f"lease_seconds must be between 1 and {MAX_CONTROL_LEASE_SECONDS}"
        )
    return ControlPlan(
        name=f"{side.value}_level",
        requests=(
            duration_request(side, 0),
            level_request(side, level),
            duration_request(side, lease_seconds),
        ),
        deadline_seconds=lease_seconds,
    )


def side_renew_plan(side: Side, lease_seconds: int) -> ControlPlan:
    """Extend an already-confirmed finite lease without interrupting it.

    The fresh-set plan deliberately passes through duration zero so a
    partial sequence fails toward off — but re-running that plan as a
    periodic renewal stops and restarts the thermal plant on every cycle,
    which keeps the TEC pinned at the bottom of its ramp.  A renewal of an
    already-confirmed target therefore only reloads the countdown; the
    caller must have confirmed the active target first and must fall back
    to the full plan when confirmation no longer matches.
    """

    _require_side(side)
    lease_seconds = _require_plain_int(lease_seconds, "lease_seconds")
    if not 1 <= lease_seconds <= MAX_CONTROL_LEASE_SECONDS:
        raise ValueError(
            f"lease_seconds must be between 1 and {MAX_CONTROL_LEASE_SECONDS}"
        )
    return ControlPlan(
        name=f"{side.value}_renew",
        requests=(duration_request(side, lease_seconds),),
        deadline_seconds=lease_seconds,
    )


def side_stop_plan(side: Side) -> ControlPlan:
    _require_side(side)
    return ControlPlan(
        name=f"{side.value}_stop",
        requests=(duration_request(side, 0),),
    )


def all_stop_plan() -> ControlPlan:
    """Stop prime and both finite thermal durations using exact commands."""

    return ControlPlan(
        name="all_stop",
        requests=(
            prime_stop_request(),
            duration_request(Side.LEFT, 0),
            duration_request(Side.RIGHT, 0),
        ),
    )


def bounded_prime_plan(seconds: int) -> ControlPlan:
    seconds = _require_plain_int(seconds, "seconds")
    if not 1 <= seconds <= MAX_PRIME_INTERVAL_SECONDS:
        raise ValueError(
            f"seconds must be between 1 and {MAX_PRIME_INTERVAL_SECONDS}"
        )
    return ControlPlan(
        name="bounded_prime",
        requests=(prime_start_request(), prime_stop_request()),
        deadline_seconds=seconds,
    )


def _parse_integer(
    values: dict[str, str],
    key: str,
    minimum: int,
    maximum: int,
) -> int:
    raw = values[key]
    if not raw or raw[0] == "+":
        raise FrankProtocolError("integer-format")
    if raw == "-0" or (raw[0] == "0" and len(raw) > 1):
        raise FrankProtocolError("integer-format")
    if raw.startswith("-0"):
        raise FrankProtocolError("integer-format")
    digits = raw[1:] if raw.startswith("-") else raw
    if not digits.isascii() or not digits.isdigit():
        raise FrankProtocolError("integer-format")
    value = int(raw, 10)
    if not minimum <= value <= maximum:
        raise FrankProtocolError("integer-range")
    return value


def _parse_bool(values: dict[str, str], key: str) -> bool:
    raw = values[key]
    if raw == "true":
        return True
    if raw == "false":
        return False
    raise FrankProtocolError("boolean-format")


def _parse_settings(raw: str) -> str:
    if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1]
    if not raw or len(raw) > 2048 or len(raw) % 2:
        raise FrankProtocolError("settings-shape")
    if any(character not in "0123456789abcdefABCDEF" for character in raw):
        raise FrankProtocolError("settings-hex")
    return raw.upper()


def parse_status_response(payload: bytes) -> FrankStatus:
    if type(payload) is not bytes:
        raise TypeError("payload must be bytes")
    if not payload or len(payload) > MAX_RESPONSE_BYTES:
        raise FrankProtocolError("response-size")
    if payload.startswith(b"\xef\xbb\xbf"):
        raise FrankProtocolError("response-bom")
    if b"\x00" in payload or b"\r" in payload:
        raise FrankProtocolError("response-forbidden-byte")
    try:
        text = payload.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise FrankProtocolError("response-utf8") from error

    # Frank can leave one line-ending byte ahead of the next delimiter-framed
    # response.  Treat exactly one leading LF as framing residue.  Every
    # field, line-count, delimiter, key, value, and privacy gate below remains
    # unchanged; a second leading LF still fails closed.
    if text.startswith("\n"):
        text = text[1:]

    lines = text.split("\n")
    if len(lines) > MAX_STATUS_LINES:
        raise FrankProtocolError("response-line-count-high")
    if not lines[0]:
        raise FrankProtocolError("response-line-empty-leading")
    if not lines[-1]:
        raise FrankProtocolError("response-line-empty-trailing")
    if any(not line for line in lines):
        raise FrankProtocolError("response-line-empty-interior")

    values: dict[str, str] = {}
    seen_keys: set[str] = set()
    for line in lines:
        if " = " not in line:
            raise FrankProtocolError("status-line-delimiter")
        key, value = line.split(" = ", 1)
        if (
            not key
            or not key.isascii()
            or not key[0].isalpha()
            or not key.replace("_", "").isalnum()
        ):
            raise FrankProtocolError("status-key-shape")
        if key in seen_keys:
            raise FrankProtocolError("status-key-duplicate")
        seen_keys.add(key)
        if key in _REQUIRED_STATUS_KEYS or key in _OPTIONAL_STATUS_KEYS:
            values[key] = value
            continue

        # Stock Frank may add status fields independently of this local
        # client.  Unknown fields are bounded and structurally validated, but
        # their names and values are neither retained nor exposed.  Required
        # safety fields and every known optional field remain strictly parsed
        # below.
        if len(value.encode("utf-8")) > MAX_EXTENSION_VALUE_BYTES:
            raise FrankProtocolError("extension-value-size")

    missing = _REQUIRED_STATUS_KEYS - values.keys()
    if missing:
        raise FrankProtocolError("status-key-missing")

    for optional_key in _OPTIONAL_STATUS_KEYS & values.keys():
        optional_value = values[optional_key]
        if len(optional_value.encode("utf-8")) > 512:
            raise FrankProtocolError("optional-value-size")

    sensor_label = values["sensorLabel"]
    if len(sensor_label.encode("utf-8")) > 256 or any(
        ord(character) < 0x20 for character in sensor_label
    ):
        raise FrankProtocolError("sensor-label-shape")

    return FrankStatus(
        target_level_left=_parse_integer(
            values, "tgHeatLevelL", -100, 100
        ),
        target_level_right=_parse_integer(
            values, "tgHeatLevelR", -100, 100
        ),
        seconds_remaining_left=_parse_integer(
            values,
            "heatTimeL",
            0,
            MAX_REPORTED_DURATION_SECONDS,
        ),
        seconds_remaining_right=_parse_integer(
            values,
            "heatTimeR",
            0,
            MAX_REPORTED_DURATION_SECONDS,
        ),
        current_level_left=_parse_integer(values, "heatLevelL", -100, 100),
        current_level_right=_parse_integer(values, "heatLevelR", -100, 100),
        water_level_ok=_parse_bool(values, "waterLevel"),
        priming=_parse_bool(values, "priming"),
        settings_hex=_parse_settings(values["settings"]),
        sensor_label_present=sensor_label not in {"", "null"},
    )


class FrankSession:
    """Sequential request/response exchanges over an existing AF_UNIX socket."""

    def __init__(
        self,
        connection: socket.socket,
        *,
        timeout_seconds: float = 2.0,
    ) -> None:
        if not isinstance(connection, socket.socket):
            raise TypeError("connection must be a socket")
        if connection.family != socket.AF_UNIX:
            raise ValueError("connection must be an AF_UNIX socket")
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not 0 < timeout_seconds <= 10
        ):
            raise ValueError("timeout_seconds must be greater than 0 and at most 10")
        self._connection = connection
        self._connection.settimeout(float(timeout_seconds))
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._connection.close()

    def _read_response(self) -> bytes:
        while True:
            separator_at = self._buffer.find(MESSAGE_SEPARATOR)
            if separator_at >= 0:
                payload = bytes(self._buffer[:separator_at])
                del self._buffer[: separator_at + len(MESSAGE_SEPARATOR)]
                if len(payload) > MAX_RESPONSE_BYTES:
                    raise FrankProtocolError("response-frame-size")
                return payload
            if len(self._buffer) > MAX_RESPONSE_BYTES + len(MESSAGE_SEPARATOR):
                raise FrankProtocolError("response-frame-size")
            chunk = self._connection.recv(1024)
            if not chunk:
                raise FrankTransportError(
                    "Frank closed before responding",
                    reason="closed",
                )
            self._buffer.extend(chunk)

    def _exchange(self, request: bytes) -> bytes:
        _validate_encoded_request(request)
        with self._lock:
            if self._closed:
                raise FrankTransportError("Frank session is closed")
            try:
                self._connection.sendall(request)
                response = self._read_response()
                # The reviewed reference client gives stock Frank 10 ms
                # after every complete response before another command can
                # enter the same session.  This is load-bearing for the
                # three-command finite-lease sequence, not an actuation
                # delay or a relaxed response-validation boundary.
                time.sleep(RESPONSE_SETTLE_SECONDS)
                return response
            except (OSError, FrankProtocolError, FrankTransportError) as error:
                self.close()
                if isinstance(error, FrankProtocolError):
                    raise
                if isinstance(error, FrankTransportError):
                    raise
                if isinstance(error, socket.timeout):
                    raise FrankTransportError(
                        "Frank exchange timed out",
                        reason="timeout",
                    ) from error
                raise FrankTransportError("Frank exchange failed") from error

    def get_status(self) -> FrankStatus:
        return parse_status_response(self._exchange(status_request()))

    def send_control(self, request: bytes) -> None:
        _validate_encoded_request(request)
        if request == status_request():
            raise ValueError("status must use the privacy-filtering get_status method")
        # Frank's control response is intentionally discarded. A later status
        # request confirms load-bearing state without exposing opaque bytes.
        self._exchange(request)


class FrankController:
    """Small high-level wrapper with finite leases and fail-toward-off order."""

    def __init__(
        self,
        session_provider: Callable[[], FrankSession],
        *,
        wait: Callable[[float], None] = time.sleep,
    ) -> None:
        if not callable(session_provider):
            raise TypeError("session_provider must be callable")
        if not callable(wait):
            raise TypeError("wait must be callable")
        self._session_provider = session_provider
        self._wait = wait

    def _session(self) -> FrankSession:
        session = self._session_provider()
        if not isinstance(session, FrankSession):
            raise TypeError("session_provider must return a FrankSession")
        if session.closed:
            raise FrankTransportError("session_provider returned a closed session")
        return session

    def _send_control(self, request: bytes) -> None:
        self._session().send_control(request)

    def status(self) -> FrankStatus:
        return self._session().get_status()

    def stop_side(self, side: Side) -> FrankStatus:
        send_error: BaseException | None = None
        try:
            self._send_control(duration_request(side, 0))
        except BaseException as error:
            # The write may have reached Frank even when its response was
            # lost. Confirm over the provider's current/fresh connection.
            send_error = error
        status = self.status()
        # Frank's status document lags an accepted command, so a single
        # early read can still show the previous countdown.  This is the
        # same bounded settle every other control operation performs; its
        # absence here turned ordinary stops — and the recovery stop inside
        # a failed set — into unconfirmable failures.
        settles_left = CONFIRM_SETTLE_ATTEMPTS
        while status.seconds_remaining(side) != 0 and settles_left > 0:
            settles_left -= 1
            self._wait(CONFIRM_SETTLE_WAIT_SECONDS)
            status = self.status()
        if status.seconds_remaining(side) != 0:
            if send_error is not None:
                raise FrankControlError(
                    f"{side.value} stop had an ambiguous result"
                ) from send_error
            raise FrankControlError(f"{side.value} did not report stopped")
        return status

    def stop_all(self) -> FrankStatus:
        send_errors: list[BaseException] = []
        for request in all_stop_plan().requests:
            try:
                self._send_control(request)
            except BaseException as error:
                # Continue through the other independent negative commands.
                send_errors.append(error)
        status = self.status()

        def stopped(observed: FrankStatus) -> bool:
            return (
                not observed.priming
                and observed.seconds_remaining_left == 0
                and observed.seconds_remaining_right == 0
            )

        # The prime flag, like an arming lease, can lag the accepted stop in
        # Frank's cached status — and it lags much longer than thermal
        # state.  When priming is the only unmet condition the settle uses
        # the extended prime window; otherwise the short thermal settle.
        settles_left = CONFIRM_SETTLE_ATTEMPTS
        prime_settles_left = PRIME_CONFIRM_SETTLE_ATTEMPTS
        while not stopped(status):
            only_prime_unmet = (
                status.priming
                and status.seconds_remaining_left == 0
                and status.seconds_remaining_right == 0
            )
            if only_prime_unmet:
                if prime_settles_left <= 0:
                    break
                prime_settles_left -= 1
                wait_seconds = PRIME_CONFIRM_SETTLE_WAIT_SECONDS
            else:
                if settles_left <= 0:
                    break
                settles_left -= 1
                wait_seconds = CONFIRM_SETTLE_WAIT_SECONDS
            try:
                self._wait(wait_seconds)
                status = self.status()
            except BaseException as error:
                send_errors.append(error)
                break
        if not stopped(status):
            if send_errors:
                raise FrankControlError(
                    "all-stop had an ambiguous result"
                ) from send_errors[-1]
            raise FrankControlError("Pod did not report fully stopped")
        return status

    def begin_prime(
        self,
        *,
        on_stage: Callable[[str], None] | None = None,
    ) -> FrankStatus:
        """Start prime and confirm the priming flag with the bounded settle.

        This deliberately does not wait out a prime interval and does not
        stop prime on success: the caller owns a liveness deadline and must
        either renew with confirmed status or issue ``stop_all``.  Any error
        re-raised from here is re-raised only after a confirmed recovery
        all-stop; an unconfirmed recovery raises
        :class:`FrankRecoveryUnconfirmedError` instead.
        """

        if on_stage is not None and not callable(on_stage):
            raise TypeError("on_stage must be callable")
        try:
            if on_stage is not None:
                on_stage(PRIME_STAGES[0])
            self._send_control(prime_start_request())
            if on_stage is not None:
                on_stage(PRIME_STAGES[1])
            status = self.status()
            settles_left = PRIME_CONFIRM_SETTLE_ATTEMPTS
            while not status.priming and settles_left > 0:
                settles_left -= 1
                self._wait(PRIME_CONFIRM_SETTLE_WAIT_SECONDS)
                status = self.status()
        except BaseException as operation_error:
            try:
                self.stop_all()
            except BaseException as stop_error:
                raise FrankRecoveryUnconfirmedError(
                    "prime stop could not be confirmed "
                    "after a control failure"
                ) from stop_error
            raise operation_error.with_traceback(operation_error.__traceback__)
        if not status.priming:
            try:
                self.stop_all()
            except BaseException as stop_error:
                raise FrankRecoveryUnconfirmedError(
                    "prime stop could not be confirmed "
                    "after failed prime confirmation"
                ) from stop_error
            raise FrankPrimeNotConfirmedError(
                "prime was not confirmed; stop was confirmed"
            )
        return status

    def set_side_level(
        self,
        side: Side,
        level: int,
        lease_seconds: int,
        *,
        on_stage: Callable[[str], None] | None = None,
    ) -> FrankStatus:
        """Arm one finite side lease; ``on_stage`` observes fixed stage names.

        ``on_stage`` receives each ``SET_STAGES`` name immediately before its
        native exchange, so a caller can attribute a raised error to the exact
        stage that failed without this module exposing response bytes.  Any
        transport or protocol error re-raised from here is re-raised only
        after the recovery stop was positively confirmed; an unconfirmed
        recovery raises :class:`FrankRecoveryUnconfirmedError` instead.
        """

        if on_stage is not None and not callable(on_stage):
            raise TypeError("on_stage must be callable")
        plan = side_level_plan(side, level, lease_seconds)
        try:
            for stage, request in zip(SET_STAGES, plan.requests):
                if on_stage is not None:
                    on_stage(stage)
                self._send_control(request)
            if on_stage is not None:
                on_stage(SET_STAGES[-1])
            status = self.status()
        except BaseException as operation_error:
            try:
                self.stop_side(side)
            except BaseException as stop_error:
                raise FrankRecoveryUnconfirmedError(
                    f"{side.value} stop could not be confirmed "
                    "after a control failure"
                ) from stop_error
            raise operation_error.with_traceback(operation_error.__traceback__)

        def unconfirmed_field(observed: FrankStatus) -> str | None:
            level_confirmed = observed.target_level(side) == level
            remaining = observed.seconds_remaining(side)
            duration_confirmed = 0 < remaining <= lease_seconds
            if level_confirmed and duration_confirmed:
                return None
            if level_confirmed:
                return "duration"
            if duration_confirmed:
                return "level"
            return "both"

        mismatch = unconfirmed_field(status)
        settles_left = CONFIRM_SETTLE_ATTEMPTS
        while mismatch is not None and settles_left > 0:
            settles_left -= 1
            try:
                self._wait(CONFIRM_SETTLE_WAIT_SECONDS)
                status = self.status()
            except BaseException as operation_error:
                try:
                    self.stop_side(side)
                except BaseException as stop_error:
                    raise FrankRecoveryUnconfirmedError(
                        f"{side.value} stop could not be confirmed "
                        "after a control failure"
                    ) from stop_error
                raise operation_error.with_traceback(
                    operation_error.__traceback__
                )
            mismatch = unconfirmed_field(status)
        if mismatch is not None:
            try:
                self.stop_side(side)
            except BaseException as stop_error:
                raise FrankRecoveryUnconfirmedError(
                    f"{side.value} stop could not be confirmed "
                    "after failed lease confirmation"
                ) from stop_error
            raise FrankLeaseNotConfirmedError(
                f"{side.value} did not confirm the requested finite lease; "
                "stop was confirmed",
                mismatch=mismatch,
            )
        return status

    def renew_side_level(
        self,
        side: Side,
        level: int,
        lease_seconds: int,
        *,
        on_stage: Callable[[str], None] | None = None,
    ) -> FrankStatus:
        """Reload the countdown of an already-confirmed active lease.

        The caller asserts the side was last confirmed active at exactly
        ``level``.  Only the duration command is sent, so the firmware's
        thermal regulation continues uninterrupted.  If confirmation then
        shows a different target or an inactive side, the recovery stop is
        performed and :class:`FrankLeaseNotConfirmedError` is raised so
        the caller re-issues a full fresh set on its next request.
        """

        if on_stage is not None and not callable(on_stage):
            raise TypeError("on_stage must be callable")
        plan = side_renew_plan(side, lease_seconds)
        try:
            if on_stage is not None:
                on_stage("lease")
            self._send_control(plan.requests[0])
            if on_stage is not None:
                on_stage("confirm")
            status = self.status()
        except BaseException as operation_error:
            try:
                self.stop_side(side)
            except BaseException as stop_error:
                raise FrankRecoveryUnconfirmedError(
                    f"{side.value} stop could not be confirmed "
                    "after a control failure"
                ) from stop_error
            raise operation_error.with_traceback(operation_error.__traceback__)

        def unconfirmed_field(observed: FrankStatus) -> str | None:
            level_confirmed = observed.target_level(side) == level
            remaining = observed.seconds_remaining(side)
            duration_confirmed = 0 < remaining <= lease_seconds
            if level_confirmed and duration_confirmed:
                return None
            if level_confirmed:
                return "duration"
            if duration_confirmed:
                return "level"
            return "both"

        mismatch = unconfirmed_field(status)
        settles_left = CONFIRM_SETTLE_ATTEMPTS
        while mismatch is not None and settles_left > 0:
            settles_left -= 1
            try:
                self._wait(CONFIRM_SETTLE_WAIT_SECONDS)
                status = self.status()
            except BaseException as operation_error:
                try:
                    self.stop_side(side)
                except BaseException as stop_error:
                    raise FrankRecoveryUnconfirmedError(
                        f"{side.value} stop could not be confirmed "
                        "after a control failure"
                    ) from stop_error
                raise operation_error.with_traceback(
                    operation_error.__traceback__
                )
            mismatch = unconfirmed_field(status)
        if mismatch is not None:
            try:
                self.stop_side(side)
            except BaseException as stop_error:
                raise FrankRecoveryUnconfirmedError(
                    f"{side.value} stop could not be confirmed "
                    "after failed lease confirmation"
                ) from stop_error
            raise FrankLeaseNotConfirmedError(
                f"{side.value} did not confirm the requested finite lease; "
                "stop was confirmed",
                mismatch=mismatch,
            )
        return status

    def run_bounded_prime(
        self,
        seconds: int,
        *,
        wait: Callable[[float], None],
    ) -> FrankStatus:
        plan = bounded_prime_plan(seconds)
        if not callable(wait):
            raise TypeError("wait must be callable")
        operation_error: BaseException | None = None
        try:
            self._send_control(plan.requests[0])
            wait(float(seconds))
        except BaseException as error:
            operation_error = error
        try:
            # This deliberately asks the provider again. If start reached
            # Frank but its reply/socket was lost, the deployment adapter can
            # supply Frank's replacement AF_UNIX connection for cancellation.
            self._send_control(plan.requests[1])
        except BaseException as cancel_error:
            raise FrankControlError(
                "prime cancellation could not be sent after start was attempted"
            ) from cancel_error
        if operation_error is not None:
            raise operation_error.with_traceback(operation_error.__traceback__)
        status = self.status()
        if status.priming:
            raise FrankControlError("prime did not report stopped")
        return status
