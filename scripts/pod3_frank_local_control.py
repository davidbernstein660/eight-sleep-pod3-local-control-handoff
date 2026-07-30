#!/usr/bin/env python3
"""Small, offline-testable client core for the Pod 3 Frank Unix protocol.

This module deliberately contains no executable entry point, MQTT client,
network listener, UART access, service control, firmware path, or generic
Frank-command builder. A later deployment adapter may provide an already
connected Unix-domain socket after the stock Frank startup boundary has been
reviewed separately.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_FLOOR
from enum import Enum
import socket
import threading
from typing import Callable, Final


MESSAGE_SEPARATOR: Final = b"\n\n"
MAX_RESPONSE_BYTES: Final = 4096
MAX_STATUS_LINES: Final = 16
MAX_CONTROL_LEASE_SECONDS: Final = 7200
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


class FrankProtocolError(ValueError):
    """Frank emitted data outside the documented, bounded protocol."""


class FrankTransportError(RuntimeError):
    """The connected Frank socket could not complete one exchange."""


class FrankControlError(RuntimeError):
    """A bounded high-level control operation could not be confirmed."""


class Side(str, Enum):
    LEFT = "left"
    RIGHT = "right"


class TemperatureUnit(str, Enum):
    CELSIUS = "C"
    FAHRENHEIT = "F"


@dataclass(frozen=True)
class FrankStatus:
    """Privacy-filtered state returned by command 14.

    ``sensorLabel`` is validated but intentionally not retained. It may carry
    hardware identity, which is not needed for local thermal control.
    """

    target_level_left: int
    target_level_right: int
    seconds_remaining_left: int
    seconds_remaining_right: int
    current_level_left: int
    current_level_right: int
    water_level_ok: bool
    priming: bool
    settings_hex: str
    sensor_label_present: bool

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


@dataclass(frozen=True)
class ControlPlan:
    """An exact ordered group of documented Frank requests."""

    name: str
    requests: tuple[bytes, ...]
    deadline_seconds: int | None = None


def _require_side(side: Side) -> None:
    if type(side) is not Side:
        raise TypeError("side must be a Side")


def _require_plain_int(value: int, name: str) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    return value


def _encode_no_argument(command: int) -> bytes:
    return f"{command}".encode("ascii") + MESSAGE_SEPARATOR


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
    if parts == [str(_COMMAND_PRIME_START)]:
        return
    if parts == [str(_COMMAND_PRIME_STOP)]:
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
    return _encode_no_argument(_COMMAND_PRIME_START)


def prime_stop_request() -> bytes:
    return _encode_no_argument(_COMMAND_PRIME_STOP)


def _to_decimal(value: int | Decimal, name: str) -> Decimal:
    if type(value) is int:
        return Decimal(value)
    if type(value) is Decimal and value.is_finite():
        return value
    raise TypeError(f"{name} must be an integer or finite Decimal")


def fahrenheit_to_level(temperature_f: int | Decimal) -> int:
    """Map 55-110 F onto Frank's documented -100 to 100 level scale."""

    value = _to_decimal(temperature_f, "temperature_f")
    if not Decimal(55) <= value <= Decimal(110):
        raise ValueError("temperature_f must be between 55 and 110")
    raw = (value - Decimal("82.5")) * Decimal(100) / Decimal("27.5")
    # Match JavaScript Math.round used by the reviewed local implementation:
    # floor(x + 0.5), including for negative ties.
    return int((raw + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR))


def celsius_to_level(temperature_c: int | Decimal) -> int:
    """Map an exact Celsius temperature through the documented F scale."""

    value = _to_decimal(temperature_c, "temperature_c")
    fahrenheit = value * Decimal(9) / Decimal(5) + Decimal(32)
    return fahrenheit_to_level(fahrenheit)


def level_to_fahrenheit(level: int) -> Decimal:
    level = _require_plain_int(level, "level")
    if not -100 <= level <= 100:
        raise ValueError("level must be between -100 and 100")
    return Decimal("82.5") + Decimal(level) * Decimal("27.5") / Decimal(100)


def level_to_celsius(level: int) -> Decimal:
    fahrenheit = level_to_fahrenheit(level)
    return (fahrenheit - Decimal(32)) * Decimal(5) / Decimal(9)


def temperature_level(
    temperature: int | Decimal,
    unit: TemperatureUnit,
) -> int:
    if type(unit) is not TemperatureUnit:
        raise TypeError("unit must be a TemperatureUnit")
    if unit is TemperatureUnit.FAHRENHEIT:
        return fahrenheit_to_level(temperature)
    return celsius_to_level(temperature)


def side_temperature_plan(
    side: Side,
    temperature: int | Decimal,
    unit: TemperatureUnit,
    lease_seconds: int,
) -> ControlPlan:
    """Build a finite side-control sequence.

    The side is first placed at duration zero, then its target level is
    changed, then a finite lease is armed. A partial sequence therefore fails
    toward off rather than leaving an unbounded new target active.
    """

    _require_side(side)
    lease_seconds = _require_plain_int(lease_seconds, "lease_seconds")
    if not 1 <= lease_seconds <= MAX_CONTROL_LEASE_SECONDS:
        raise ValueError(
            f"lease_seconds must be between 1 and {MAX_CONTROL_LEASE_SECONDS}"
        )
    level = temperature_level(temperature, unit)
    return ControlPlan(
        name=f"{side.value}_temperature",
        requests=(
            duration_request(side, 0),
            level_request(side, level),
            duration_request(side, lease_seconds),
        ),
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
        raise FrankProtocolError(f"{key} is not a canonical integer")
    if raw == "-0" or (raw[0] == "0" and len(raw) > 1):
        raise FrankProtocolError(f"{key} is not a canonical integer")
    if raw.startswith("-0"):
        raise FrankProtocolError(f"{key} is not a canonical integer")
    digits = raw[1:] if raw.startswith("-") else raw
    if not digits.isascii() or not digits.isdigit():
        raise FrankProtocolError(f"{key} is not a canonical integer")
    value = int(raw, 10)
    if not minimum <= value <= maximum:
        raise FrankProtocolError(f"{key} is out of range")
    return value


def _parse_bool(values: dict[str, str], key: str) -> bool:
    raw = values[key]
    if raw == "true":
        return True
    if raw == "false":
        return False
    raise FrankProtocolError(f"{key} is not true or false")


def _parse_settings(raw: str) -> str:
    if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1]
    if not raw or len(raw) > 2048 or len(raw) % 2:
        raise FrankProtocolError("settings is not bounded even-length hex")
    if any(character not in "0123456789abcdefABCDEF" for character in raw):
        raise FrankProtocolError("settings is not hexadecimal")
    return raw.upper()


def parse_status_response(payload: bytes) -> FrankStatus:
    if type(payload) is not bytes:
        raise TypeError("payload must be bytes")
    if not payload or len(payload) > MAX_RESPONSE_BYTES:
        raise FrankProtocolError("status response size is invalid")
    if payload.startswith(b"\xef\xbb\xbf"):
        raise FrankProtocolError("status response has a UTF-8 BOM")
    if b"\x00" in payload or b"\r" in payload:
        raise FrankProtocolError("status response contains a forbidden byte")
    try:
        text = payload.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise FrankProtocolError("status response is not strict UTF-8") from error

    lines = text.split("\n")
    if not 1 <= len(lines) <= MAX_STATUS_LINES or any(not line for line in lines):
        raise FrankProtocolError("status response line count is invalid")

    values: dict[str, str] = {}
    for line in lines:
        if " = " not in line:
            raise FrankProtocolError("status line lacks the exact delimiter")
        key, value = line.split(" = ", 1)
        if (
            not key
            or not key.isascii()
            or not key[0].isalpha()
            or not key.replace("_", "").isalnum()
        ):
            raise FrankProtocolError("status key is malformed")
        if key in values:
            raise FrankProtocolError(f"duplicate status key: {key}")
        if key not in _REQUIRED_STATUS_KEYS and key not in _OPTIONAL_STATUS_KEYS:
            raise FrankProtocolError(f"unknown status key: {key}")
        values[key] = value

    missing = _REQUIRED_STATUS_KEYS - values.keys()
    if missing:
        raise FrankProtocolError(
            f"status response is missing: {', '.join(sorted(missing))}"
        )

    for optional_key in _OPTIONAL_STATUS_KEYS & values.keys():
        optional_value = values[optional_key]
        if len(optional_value.encode("utf-8")) > 512:
            raise FrankProtocolError(f"{optional_key} is too large")

    sensor_label = values["sensorLabel"]
    if len(sensor_label.encode("utf-8")) > 256 or any(
        ord(character) < 0x20 for character in sensor_label
    ):
        raise FrankProtocolError("sensorLabel is malformed")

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
                    raise FrankProtocolError("Frank response is too large")
                return payload
            if len(self._buffer) > MAX_RESPONSE_BYTES + len(MESSAGE_SEPARATOR):
                raise FrankProtocolError("Frank response is too large")
            chunk = self._connection.recv(1024)
            if not chunk:
                raise FrankTransportError("Frank closed before responding")
            self._buffer.extend(chunk)

    def _exchange(self, request: bytes) -> bytes:
        _validate_encoded_request(request)
        with self._lock:
            if self._closed:
                raise FrankTransportError("Frank session is closed")
            try:
                self._connection.sendall(request)
                return self._read_response()
            except (OSError, FrankProtocolError, FrankTransportError) as error:
                self.close()
                if isinstance(error, FrankProtocolError):
                    raise
                if isinstance(error, FrankTransportError):
                    raise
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

    def __init__(self, session_provider: Callable[[], FrankSession]) -> None:
        if not callable(session_provider):
            raise TypeError("session_provider must be callable")
        self._session_provider = session_provider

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
        if (
            status.priming
            or status.seconds_remaining_left != 0
            or status.seconds_remaining_right != 0
        ):
            if send_errors:
                raise FrankControlError(
                    "all-stop had an ambiguous result"
                ) from send_errors[-1]
            raise FrankControlError("Pod did not report fully stopped")
        return status

    def set_side_temperature(
        self,
        side: Side,
        temperature: int | Decimal,
        unit: TemperatureUnit,
        lease_seconds: int,
    ) -> FrankStatus:
        plan = side_temperature_plan(side, temperature, unit, lease_seconds)
        expected_level = temperature_level(temperature, unit)
        try:
            for request in plan.requests:
                self._send_control(request)
            status = self.status()
        except BaseException as operation_error:
            try:
                self._send_control(duration_request(side, 0))
            except BaseException as stop_error:
                raise FrankControlError(
                    f"{side.value} could not be stopped after a control failure"
                ) from stop_error
            raise operation_error.with_traceback(operation_error.__traceback__)
        remaining = status.seconds_remaining(side)
        confirmed = (
            status.target_level(side) == expected_level
            and 0 < remaining <= lease_seconds
        )
        if not confirmed:
            try:
                self._send_control(duration_request(side, 0))
            except BaseException as stop_error:
                raise FrankControlError(
                    f"{side.value} could not be stopped after failed confirmation"
                ) from stop_error
            raise FrankControlError(
                f"{side.value} did not confirm the requested finite lease"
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
