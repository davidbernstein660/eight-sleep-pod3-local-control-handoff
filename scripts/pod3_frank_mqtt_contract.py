#!/usr/bin/env python3
"""Identity-blind Home Assistant MQTT contract for local Frank control.

Only level-derived effective temperatures cross this boundary.  They are not
physical temperature measurements.  Vendor extension fields and Pod identity
never enter this module.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Final, Mapping


CONTRACT_VERSION: Final = 1
DISCOVERY_PREFIX: Final = "homeassistant"
SIDES: Final = ("left", "right")
MIN_LEVEL: Final = -100
MAX_LEVEL: Final = 100
MIN_EFFECTIVE_F: Final = Decimal("55")
MAX_EFFECTIVE_F: Final = Decimal("110")
LEVEL_ZERO_F: Final = Decimal("82.5")
DEGREES_F_PER_LEVEL: Final = Decimal("0.275")
MAX_COMMAND_PAYLOAD_BYTES: Final = 16
MAX_DISCOVERY_PAYLOAD_BYTES: Final = 4096
NODE_ID_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
TEMPERATURE_PATTERN: Final = re.compile(
    rb"^(?:[1-9][0-9]{1,2})(?:\.[0-9]{1,3})?$"
)
# The device takes one signed setpoint that drives both heating and
# cooling, so a mode is derived rather than commanded.  Publishing
# off/auto keeps the Home Assistant surface honest; the action topic
# still reports heating, cooling, or idle.
MODES: Final = ("off", "auto")
PRIME_MODES: Final = ("on", "off")
# The stock application exposed a coarse integer scale; one step is ten
# native levels.  The climate entity keeps the fine-grained surface.
MIN_LEVEL_STEP: Final = -10
MAX_LEVEL_STEP: Final = 10
LEVELS_PER_STEP: Final = 10
# Home Assistant number entities publish their value float-formatted
# ("-3.0"), so an integral decimal part is accepted and normalized.
# A genuine fraction is still refused: this control has a step of one.
LEVEL_STEP_PATTERN: Final = re.compile(rb"^-?(?:[0-9]|10)(?:\.0+)?$")


class FrankMqttContractError(ValueError):
    """One MQTT topic, payload, or derived state violated the fixed contract."""


class Command:
    __slots__ = ("kind", "level", "mode", "side")

    def __init__(
        self,
        kind: str,
        side: str | None,
        level: int | None = None,
        mode: str | None = None,
    ) -> None:
        if kind not in {"level", "mode", "prime", "temperature"}:
            raise FrankMqttContractError("command kind or side is invalid")
        if kind == "prime":
            if side is not None or level is not None:
                raise FrankMqttContractError(
                    "prime command carries an invalid value"
                )
            if mode not in PRIME_MODES:
                raise FrankMqttContractError(
                    "prime command carries an invalid value"
                )
        elif side not in SIDES:
            raise FrankMqttContractError("command kind or side is invalid")
        elif kind == "temperature":
            if (
                type(level) is not int
                or not MIN_LEVEL <= level <= MAX_LEVEL
                or mode is not None
            ):
                raise FrankMqttContractError("command level is invalid")
        elif kind == "level":
            if (
                type(level) is not int
                or not MIN_LEVEL_STEP <= level <= MAX_LEVEL_STEP
                or mode is not None
            ):
                raise FrankMqttContractError("command level is invalid")
        elif level is not None or mode not in MODES:
            raise FrankMqttContractError(
                "mode command carries an invalid value"
            )
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "side", side)
        object.__setattr__(self, "level", level)
        object.__setattr__(self, "mode", mode)

    def __setattr__(self, _name: str, _value: object) -> None:
        raise AttributeError("Command is immutable")


def validate_node_id(value: str) -> str:
    if type(value) is not str or NODE_ID_PATTERN.fullmatch(value) is None:
        raise FrankMqttContractError("node ID is invalid")
    return value


def topic_map(node_id: str) -> dict[str, str]:
    node = validate_node_id(node_id)
    base = "eight_sleep/{}/v1/control".format(node)
    topics = {
        "availability": base + "/availability",
        "prime_command": base + "/prime/command",
        "prime_state": base + "/prime/state/active",
        "water_state": base + "/state/water-level-ok",
    }
    for side in SIDES:
        prefix = base + "/" + side
        topics.update(
            {
                "{}_command_mode".format(side): prefix + "/command/mode",
                "{}_command_level".format(side): (
                    prefix + "/command/level-step"
                ),
                "{}_command_temperature".format(side): (
                    prefix + "/command/temperature"
                ),
                "{}_level_step".format(side): (
                    prefix + "/state/level-step"
                ),
                "{}_action".format(side): prefix + "/state/action",
                "{}_current_temperature".format(side): (
                    prefix + "/state/current-effective-temperature-f"
                ),
                "{}_fault".format(side): prefix + "/state/fault",
                "{}_lease".format(side): (
                    prefix + "/state/lease-remaining-seconds"
                ),
                "{}_level".format(side): (
                    prefix + "/state/native-effective-level"
                ),
                "{}_mode".format(side): prefix + "/state/mode",
                "{}_target_temperature".format(side): (
                    prefix + "/state/target-effective-temperature-f"
                ),
            }
        )
    return topics


def command_topics(node_id: str) -> frozenset[str]:
    topics = topic_map(node_id)
    return frozenset(
        {topics["prime_command"]}
        | {
            topics["{}_command_{}".format(side, kind)]
            for side in SIDES
            for kind in ("level", "mode", "temperature")
        }
    )


def _decimal_text(value: Decimal) -> bytes:
    fixed = format(value.quantize(Decimal("0.001")), "f")
    if "." in fixed:
        fixed = fixed.rstrip("0").rstrip(".")
    return fixed.encode("ascii")


def level_to_effective_f(level: int) -> bytes:
    if type(level) is not int or not MIN_LEVEL <= level <= MAX_LEVEL:
        raise FrankMqttContractError("native level is outside the fixed range")
    return _decimal_text(
        LEVEL_ZERO_F + Decimal(level) * DEGREES_F_PER_LEVEL
    )


def effective_f_to_level(payload: bytes) -> int:
    if (
        type(payload) is not bytes
        or not 1 <= len(payload) <= MAX_COMMAND_PAYLOAD_BYTES
        or TEMPERATURE_PATTERN.fullmatch(payload) is None
    ):
        raise FrankMqttContractError(
            "effective-temperature payload is invalid"
        )
    try:
        value = Decimal(payload.decode("ascii"))
    except (InvalidOperation, UnicodeError) as error:
        raise FrankMqttContractError(
            "effective-temperature payload is invalid"
        ) from error
    if not MIN_EFFECTIVE_F <= value <= MAX_EFFECTIVE_F:
        raise FrankMqttContractError(
            "effective temperature is outside the fixed range"
        )
    level = int(
        ((value - LEVEL_ZERO_F) / DEGREES_F_PER_LEVEL).to_integral_value(
            rounding=ROUND_HALF_UP
        )
    )
    return max(MIN_LEVEL, min(MAX_LEVEL, level))


def parse_command(node_id: str, topic: str, payload: bytes) -> Command:
    topics = topic_map(node_id)
    if type(topic) is not str or type(payload) is not bytes:
        raise FrankMqttContractError("command topic or payload type is invalid")
    if topic == topics["prime_command"]:
        try:
            prime_mode = payload.decode("ascii", errors="strict")
        except UnicodeError as error:
            raise FrankMqttContractError(
                "prime payload is invalid"
            ) from error
        if prime_mode not in PRIME_MODES:
            raise FrankMqttContractError(
                "prime payload is outside the allowlist"
            )
        return Command("prime", None, mode=prime_mode)
    for side in SIDES:
        if topic == topics["{}_command_level".format(side)]:
            if (
                not 1 <= len(payload) <= MAX_COMMAND_PAYLOAD_BYTES
                or LEVEL_STEP_PATTERN.fullmatch(payload) is None
            ):
                raise FrankMqttContractError("level-step payload is invalid")
            return Command(
                "level",
                side,
                int(payload.decode("ascii").split(".", 1)[0], 10),
            )
        if topic == topics["{}_command_temperature".format(side)]:
            return Command(
                "temperature",
                side,
                effective_f_to_level(payload),
            )
        if topic == topics["{}_command_mode".format(side)]:
            try:
                mode = payload.decode("ascii", errors="strict")
            except UnicodeError as error:
                raise FrankMqttContractError(
                    "mode payload is invalid"
                ) from error
            if mode not in MODES:
                raise FrankMqttContractError(
                    "mode payload is outside the allowlist"
                )
            # The actual mode is confirmed from command-14 state.  Heat/cool
            # are non-actuating hints; only "off" becomes a stop request.
            return Command("mode", side, mode=mode)
    raise FrankMqttContractError("command topic is outside the allowlist")


def mode_payload(payload: bytes) -> str:
    try:
        mode = payload.decode("ascii", errors="strict")
    except UnicodeError as error:
        raise FrankMqttContractError("mode payload is invalid") from error
    if mode not in MODES:
        raise FrankMqttContractError("mode payload is outside the allowlist")
    return mode


def _canonical_json(value: Mapping[str, object]) -> bytes:
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    if not 1 <= len(encoded) <= MAX_DISCOVERY_PAYLOAD_BYTES:
        raise FrankMqttContractError(
            "discovery payload is outside the fixed bound"
        )
    return encoded


def _device(node_id: str) -> dict[str, object]:
    return {
        "identifiers": ["eight_local_{}".format(node_id)],
        "manufacturer": "Eight Sleep",
        "model": "Pod 3 via stock Frank",
        "name": "Eight Sleep Pod 3 local control",
    }


def _origin() -> dict[str, str]:
    return {
        "name": "eight-sleep-pod3-local-control",
        "sw_version": str(CONTRACT_VERSION),
    }


def discovery_messages(node_id: str) -> tuple[tuple[str, bytes], ...]:
    node = validate_node_id(node_id)
    topics = topic_map(node)
    result = []
    device = _device(node)
    origin = _origin()
    prime_unique = "eight_local_{}_prime".format(node)
    prime_switch = {
        "availability_topic": topics["availability"],
        "command_topic": topics["prime_command"],
        "device": device,
        "enabled_by_default": True,
        "icon": "mdi:water-sync",
        "name": "Prime water loop",
        "object_id": prime_unique,
        "origin": origin,
        "payload_available": "online",
        "payload_not_available": "offline",
        "payload_off": "off",
        "payload_on": "on",
        "qos": 1,
        "retain": False,
        "state_off": "off",
        "state_on": "on",
        "state_topic": topics["prime_state"],
        "unique_id": prime_unique,
    }
    result.append(
        (
            "{}/switch/{}/config".format(DISCOVERY_PREFIX, prime_unique),
            _canonical_json(prime_switch),
        )
    )
    water_unique = "eight_local_{}_water".format(node)
    water_sensor = {
        "availability_topic": topics["availability"],
        "device": device,
        "device_class": "problem",
        "enabled_by_default": True,
        "name": "Water level",
        "object_id": water_unique,
        "origin": origin,
        "payload_available": "online",
        "payload_not_available": "offline",
        "payload_off": "ok",
        "payload_on": "low",
        "qos": 1,
        "state_topic": topics["water_state"],
        "unique_id": water_unique,
    }
    result.append(
        (
            "{}/binary_sensor/{}/config".format(
                DISCOVERY_PREFIX,
                water_unique,
            ),
            _canonical_json(water_sensor),
        )
    )
    for side in SIDES:
        title = side.capitalize()
        entity_base = "eight_local_{}_{}".format(node, side)
        climate = {
            "action_topic": topics["{}_action".format(side)],
            "availability_topic": topics["availability"],
            "current_temperature_topic": topics[
                "{}_current_temperature".format(side)
            ],
            "device": device,
            "enabled_by_default": True,
            "mode_command_topic": topics["{}_command_mode".format(side)],
            "mode_state_topic": topics["{}_mode".format(side)],
            "modes": list(MODES),
            "name": "{} effective temperature (level-derived)".format(title),
            "object_id": "{}_climate".format(entity_base),
            "origin": origin,
            "payload_available": "online",
            "payload_not_available": "offline",
            "precision": 0.1,
            "qos": 1,
            "retain": False,
            "temperature_command_topic": topics[
                "{}_command_temperature".format(side)
            ],
            "temperature_state_topic": topics[
                "{}_target_temperature".format(side)
            ],
            "temperature_unit": "F",
            "temp_step": 0.5,
            "min_temp": 55.0,
            "max_temp": 110.0,
            "unique_id": "{}_climate".format(entity_base),
        }
        result.append(
            (
                "{}/climate/{}_climate/config".format(
                    DISCOVERY_PREFIX,
                    entity_base,
                ),
                _canonical_json(climate),
            )
        )
        sensors = (
            (
                "native_level",
                "{} native effective level".format(title),
                topics["{}_level".format(side)],
                None,
                None,
            ),
            (
                "lease_remaining",
                "{} lease remaining".format(title),
                topics["{}_lease".format(side)],
                "duration",
                "s",
            ),
            (
                "fault",
                "{} control fault".format(title),
                topics["{}_fault".format(side)],
                None,
                None,
            ),
        )
        for suffix, name, state_topic, device_class, unit in sensors:
            unique = "{}_{}".format(entity_base, suffix)
            sensor = {
                "availability_topic": topics["availability"],
                "device": device,
                "enabled_by_default": True,
                "name": name,
                "object_id": unique,
                "origin": origin,
                "payload_available": "online",
                "payload_not_available": "offline",
                "qos": 1,
                "state_topic": state_topic,
                "unique_id": unique,
            }
            if device_class is not None:
                sensor["device_class"] = device_class
            if unit is not None:
                sensor["unit_of_measurement"] = unit
            result.append(
                (
                    "{}/sensor/{}/config".format(DISCOVERY_PREFIX, unique),
                    _canonical_json(sensor),
                )
            )
        step_unique = "{}_level_step".format(entity_base)
        step_number = {
            "availability_topic": topics["availability"],
            "command_topic": topics["{}_command_level".format(side)],
            "device": device,
            "enabled_by_default": True,
            "icon": "mdi:thermometer-lines",
            "max": MAX_LEVEL_STEP,
            "min": MIN_LEVEL_STEP,
            "mode": "slider",
            "name": "{} level step".format(title),
            "object_id": step_unique,
            "origin": origin,
            "payload_available": "online",
            "payload_not_available": "offline",
            "qos": 1,
            "retain": False,
            "state_topic": topics["{}_level_step".format(side)],
            "step": 1,
            "unique_id": step_unique,
        }
        result.append(
            (
                "{}/number/{}/config".format(DISCOVERY_PREFIX, step_unique),
                _canonical_json(step_number),
            )
        )
    return tuple(result)


def _level_step_state(target: int, remaining: int) -> bytes:
    """Project a fine native target onto the coarse stock-scale slider.

    Zero is reserved for a genuinely idle side, because zero on the
    control surface means stop.  An active side therefore never publishes
    zero: its projection rounds away from zero to the nearest step of at
    least unit magnitude, so the slider can never show "off" while the
    side is running.  The projection stays coarse by construction — the
    slider spans twenty-one positions over two hundred and one native
    levels — so the climate entity remains the exact surface.
    """

    if remaining <= 0:
        return b"0"
    exact = Decimal(target) / Decimal(LEVELS_PER_STEP)
    step = int(exact.to_integral_value(rounding=ROUND_HALF_UP))
    if step == 0:
        step = 1 if target > 0 else -1 if target < 0 else 0
    return str(
        max(MIN_LEVEL_STEP, min(MAX_LEVEL_STEP, step))
    ).encode("ascii")


def state_messages(
    node_id: str,
    status: Mapping[str, object],
    *,
    prime_expected: bool = False,
) -> tuple[tuple[str, bytes], ...]:
    topics = topic_map(node_id)
    if type(prime_expected) is not bool:
        raise FrankMqttContractError("prime expectation must be a bool")
    if (
        type(status) is not dict
        or status.get("result") != "ok"
        or status.get("available") is not True
        or type(status.get("priming")) is not bool
        or type(status.get("water_level_ok")) is not bool
    ):
        raise FrankMqttContractError("control status is not successful")
    result = [
        (
            topics["prime_state"],
            b"on" if status.get("priming") is True else b"off",
        ),
        (
            topics["water_state"],
            b"ok" if status.get("water_level_ok") is True else b"low",
        ),
    ]
    for side in SIDES:
        current = status["current_level_{}".format(side)]
        target = status["target_level_{}".format(side)]
        remaining = status["seconds_remaining_{}".format(side)]
        if (
            type(current) is not int
            or type(target) is not int
            or type(remaining) is not int
            or not MIN_LEVEL <= current <= MAX_LEVEL
            or not MIN_LEVEL <= target <= MAX_LEVEL
            or remaining < 0
        ):
            raise FrankMqttContractError(
                "control status carries an invalid numeric value"
            )
        if status.get("priming") is True and not prime_expected:
            fault = b"unexpected-prime"
        elif status.get("water_level_ok") is not True:
            fault = b"water-level"
        else:
            fault = b"none"
        if remaining == 0:
            mode = b"off"
            action = b"idle"
        else:
            # One signed setpoint drives both directions, so the published
            # mode is simply "auto" while a lease is active; the action
            # still distinguishes heating, cooling, and idle.
            mode = b"auto"
            if target < 0:
                action = b"cooling"
            else:
                action = b"heating" if target > 0 else b"idle"
        values = {
            "action": action,
            "current_temperature": level_to_effective_f(current),
            "fault": fault,
            "lease": str(remaining).encode("ascii"),
            "level": str(current).encode("ascii"),
            "level_step": _level_step_state(target, remaining),
            "mode": mode,
            "target_temperature": level_to_effective_f(target),
        }
        for suffix, payload in values.items():
            result.append(
                (topics["{}_{}".format(side, suffix)], payload)
            )
    return tuple(result)
