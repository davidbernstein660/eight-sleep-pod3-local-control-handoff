#!/usr/bin/env python3
"""Host-only consistency tests for the telemetry-only MQTT contract."""

from decimal import Decimal
import json
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/home-assistant-mqtt-contract.md"
FIXTURES = ROOT / "fixtures/mqtt/pod3-telemetry-v1-golden.json"

WIRE_SCHEMA = "pod3.telemetry.v1"
UINT64_MAX = (1 << 64) - 1
MAX_RETIRED_SESSIONS = 64
MAX_JSON_NUMBER_MAGNITUDE = Decimal("1e308")

EXPECTED_TOPIC_SUFFIXES = {
    "availability/bridge",
    "availability/link",
    "availability/temperature",
    "status/bridge",
    "status/link",
    "status/application",
    "telemetry/temperatures",
    "event/diagnostic",
}
AVAILABILITY_TOPICS = {
    "availability/bridge",
    "availability/link",
    "availability/temperature",
}
STATUS_TOPICS = {
    "status/bridge",
    "status/link",
    "status/application",
}


def _reject_constant(value):
    raise ValueError("non-finite JSON constant: {}".format(value))


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: {}".format(key))
        result[key] = value
    return result


def json_syntax_loads(payload):
    """Parse exact JSON syntax without binary-float rounding."""
    return json.loads(
        payload,
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
        parse_float=Decimal,
    )


def _materialize_case(case):
    representations = [
        key
        for key in ("payload_utf8", "payload_hex", "payload_utf8_fill")
        if key in case
    ]
    if len(representations) != 1:
        raise ValueError("case must have exactly one wire representation")

    representation = representations[0]
    if representation == "payload_utf8":
        value = case[representation]
        if not isinstance(value, str):
            raise ValueError("payload_utf8 must be a string")
        return value.encode("utf-8")

    if representation == "payload_hex":
        value = case[representation]
        if (
            not isinstance(value, str)
            or len(value) % 2
            or re.fullmatch(r"[0-9a-f]*", value) is None
        ):
            raise ValueError("payload_hex must be even-length lowercase hex")
        return bytes.fromhex(value)

    recipe = case[representation]
    if not isinstance(recipe, dict) or set(recipe) != {
        "prefix",
        "fill_ascii",
        "count",
        "suffix",
    }:
        raise ValueError("invalid payload_utf8_fill recipe")
    if (
        not isinstance(recipe["prefix"], str)
        or not isinstance(recipe["suffix"], str)
        or not isinstance(recipe["fill_ascii"], str)
        or len(recipe["fill_ascii"].encode("ascii")) != 1
        or type(recipe["count"]) is not int
        or recipe["count"] < 0
    ):
        raise ValueError("invalid payload_utf8_fill fields")
    return (
        recipe["prefix"].encode("utf-8")
        + recipe["fill_ascii"].encode("ascii") * recipe["count"]
        + recipe["suffix"].encode("utf-8")
    )


def _strict_wire_text(raw, limits):
    if not isinstance(raw, bytes):
        raise ValueError("wire payload must be bytes")
    if not 1 <= len(raw) <= limits["max_payload_bytes"]:
        raise ValueError("wire payload byte length out of range")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("UTF-8 BOM forbidden")
    return raw.decode("utf-8", errors="strict")


def _strict_wire_json(raw, limits):
    text = _strict_wire_text(raw, limits)
    value = json_syntax_loads(text)
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value must be an object")
    if len(value) > limits["max_object_keys"]:
        raise ValueError("too many top-level keys")
    for field_value in value.values():
        if isinstance(field_value, (dict, list)):
            raise ValueError("structured field value forbidden")
        if isinstance(field_value, Decimal):
            if (
                not field_value.is_finite()
                or abs(field_value) > MAX_JSON_NUMBER_MAGNITUDE
            ):
                raise ValueError("JSON number magnitude invalid")
    return value


def _require_uint(value, minimum=0):
    if type(value) is not int or not minimum <= value <= UINT64_MAX:
        raise ValueError("unsigned integer invalid")


def _require_ascii(value):
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 64
        or not value.isascii()
        or not value.isprintable()
    ):
        raise ValueError("printable ASCII string invalid")


def _require_common(value):
    if value.get("schema") != WIRE_SCHEMA:
        raise ValueError("schema mismatch")
    session_id = value.get("session_id")
    if (
        not isinstance(session_id, str)
        or re.fullmatch(r"[0-9a-f]{32}", session_id) is None
    ):
        raise ValueError("session_id invalid")
    _require_uint(value.get("mqtt_connection_seq"), minimum=1)


def _require_keys(value, required):
    if not required.issubset(value):
        raise ValueError("missing required field")


def _validate_bridge(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "status_seq",
        "state",
        "bridge_version",
        "uptime_s",
        "mqtt_cutoff_frame_seq",
        "broker_fault_total",
        "last_broker_fault",
        "diagnostic_event_drop_total",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["status_seq"], minimum=1)
    if value["state"] not in {"starting", "running", "fault", "stopping"}:
        raise ValueError("bridge state invalid")
    _require_ascii(value["bridge_version"])
    for field in (
        "uptime_s",
        "mqtt_cutoff_frame_seq",
        "broker_fault_total",
        "diagnostic_event_drop_total",
    ):
        _require_uint(value[field])
    if value["last_broker_fault"] not in {
        "none",
        "connect_timeout",
        "puback_timeout",
        "transport_lost",
        "protocol_error",
    }:
        raise ValueError("broker fault enum invalid")


def _validate_age(value, nullable):
    if value is None and nullable:
        return
    if type(value) is not int or not 0 <= value <= 3_600_000:
        raise ValueError("age invalid")


def _validate_link(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "status_seq",
        "state",
        "frame_seq",
        "mqtt_cutoff_frame_seq",
        "last_valid_frame_age_ms",
        "last_temperature_frame_age_ms",
        "temperature_quality",
        "temperature_frame_seq",
        "crc_error_total",
        "shape_error_total",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["status_seq"], minimum=1)
    if value["state"] not in {"synchronizing", "healthy", "stale", "fault"}:
        raise ValueError("link state invalid")
    if value["temperature_quality"] not in {
        "not_observed",
        "settling",
        "valid",
        "unavailable",
    }:
        raise ValueError("temperature quality invalid")
    for field in (
        "frame_seq",
        "mqtt_cutoff_frame_seq",
        "crc_error_total",
        "shape_error_total",
    ):
        _require_uint(value[field])
    _validate_age(value["last_valid_frame_age_ms"], nullable=True)
    _validate_age(value["last_temperature_frame_age_ms"], nullable=True)
    if value["temperature_frame_seq"] is not None:
        _require_uint(value["temperature_frame_seq"])
    if value["frame_seq"] < value["mqtt_cutoff_frame_seq"]:
        raise ValueError("frame before cutoff")
    if value["state"] == "healthy":
        if (
            value["frame_seq"] <= value["mqtt_cutoff_frame_seq"]
            or value["last_valid_frame_age_ms"] is None
            or value["last_valid_frame_age_ms"] >= 30_000
        ):
            raise ValueError("healthy cross-field invariant invalid")
    if value["state"] == "stale" and (
        value["last_valid_frame_age_ms"] is None
        or value["last_valid_frame_age_ms"] < 30_000
    ):
        raise ValueError("stale cross-field invariant invalid")
    if value["temperature_quality"] == "not_observed":
        if (
            value["last_temperature_frame_age_ms"] is not None
            or value["temperature_frame_seq"] is not None
        ):
            raise ValueError("not_observed cross-field invariant invalid")
    else:
        if (
            value["last_temperature_frame_age_ms"] is None
            or value["temperature_frame_seq"] is None
            or value["temperature_frame_seq"] > value["frame_seq"]
        ):
            raise ValueError("temperature cross-field invariant invalid")
    if (
        value["temperature_quality"] == "valid"
        and value["last_temperature_frame_age_ms"] >= 35_000
    ):
        raise ValueError("valid temperature age invalid")


def _validate_celsius(value):
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError("Celsius value type invalid")
    decimal_value = Decimal(value)
    if (
        not decimal_value.is_finite()
        or abs(decimal_value) > MAX_JSON_NUMBER_MAGNITUDE
        or decimal_value * 100 != (decimal_value * 100).to_integral_value()
    ):
        raise ValueError("Celsius value invalid")


def _validate_temperature(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "frame_seq",
        "quality",
        "left_c",
        "right_c",
        "heatsink_c",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["frame_seq"], minimum=1)
    if value["quality"] != "valid":
        raise ValueError("temperature quality invalid")
    for field in ("left_c", "right_c", "heatsink_c"):
        _validate_celsius(value[field])


def _validate_application(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "status_seq",
        "frame_seq",
        "quality",
        "version",
        "build",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["status_seq"], minimum=1)
    _require_uint(value["frame_seq"], minimum=1)
    if value["quality"] != "observed":
        raise ValueError("application quality invalid")
    _require_ascii(value["version"])
    _require_ascii(value["build"])


def _validate_event(value):
    required = {
        "schema",
        "session_id",
        "mqtt_connection_seq",
        "frame_seq",
        "event_id",
        "event_type",
        "severity",
    }
    _require_keys(value, required)
    _require_common(value)
    _require_uint(value["frame_seq"], minimum=1)
    if value["event_type"] not in {
        "fdc1004_config_write_failed",
        "capwater_unavailable",
        "flowrate_unavailable",
        "tec_right_locked_pump",
    }:
        raise ValueError("event type invalid")
    if value["severity"] != "warning":
        raise ValueError("event severity invalid")
    expected_id = "{}:{}:{}".format(
        value["session_id"],
        value["frame_seq"],
        value["event_type"],
    )
    if value["event_id"] != expected_id:
        raise ValueError("event ID invalid")


def _validate_case_contract(case, raw, limits):
    topic = case["topic_suffix"]
    if topic in AVAILABILITY_TOPICS:
        if _strict_wire_text(raw, limits) not in {"online", "offline"}:
            raise ValueError("availability payload invalid")
        return

    value = _strict_wire_json(raw, limits)
    if topic == "status/bridge":
        _validate_bridge(value)
    elif topic == "status/link":
        _validate_link(value)
    elif topic == "status/application":
        _validate_application(value)
    elif topic == "telemetry/temperatures":
        _validate_temperature(value)
    elif topic == "event/diagnostic":
        _validate_event(value)
    else:
        raise ValueError("unexpected topic")


class _ReferenceCoordinator:
    """Pure test oracle for the contract's identity/sequence state machine."""

    def __init__(self, aliases):
        self._alias_by_session = {
            session_id: alias for alias, session_id in aliases.items()
        }
        self.active_session = None
        self.active_connection = None
        self.active_cutoff = None
        self.bridge_ready = False
        self.link_ready = False
        self.application_ready = False
        self.temperature_ready = False
        self._temperature_quality_valid = False
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self.retired_sessions = set()
        self.retired_session_overflow = False
        self.session_frame_high_water = None
        self.session_cutoff_high_water = None
        self.session_uptime_high_water = None
        self._broker_fault_high_water = None
        self._event_drop_high_water = None
        self._crc_error_high_water = None
        self._shape_error_high_water = None
        self._temperature_frame_high_water = None
        self._link_frame_high_water = None
        self._application_frame_high_water = None
        self._temperature_payload_frame_high_water = None
        self._temperature_payload_raw = None
        self._diagnostic_event_frame_high_water = None
        self._diagnostic_event_raw_by_id = {}
        self._bridge_version = None
        self.application_identity = None
        self._status_seq = {
            "bridge": None,
            "link": None,
            "application": None,
        }
        self._status_raw = {
            "bridge": None,
            "link": None,
            "application": None,
        }
        self._refreshes = {
            "bridge": 0,
            "link": 0,
            "application": 0,
            "temperature": 0,
            "diagnostic_event": 0,
        }
        self.invalid_message_count = 0
        self.last_outcome = "initial"

    def _alias(self, session_id):
        try:
            return self._alias_by_session[session_id]
        except KeyError as exc:
            raise ValueError("scenario uses unknown session ID") from exc

    def _invalidate_bridge(self):
        self.bridge_ready = False
        self.link_ready = False
        self.application_ready = False
        self.temperature_ready = False
        self._temperature_quality_valid = False

    def _invalidate_link(self):
        self.link_ready = False
        self.temperature_ready = False
        self._temperature_quality_valid = False

    def _clear_connection_state(self):
        self.bridge_ready = False
        self.link_ready = False
        self.application_ready = False
        self.temperature_ready = False
        self._temperature_quality_valid = False
        for topic in self._status_seq:
            self._status_seq[topic] = None
            self._status_raw[topic] = None
            self._refreshes[topic] = 0
        self._refreshes["temperature"] = 0
        self._refreshes["diagnostic_event"] = 0
        self._diagnostic_event_raw_by_id.clear()

    def _clear_session_state(self):
        self.session_frame_high_water = None
        self.session_cutoff_high_water = None
        self.session_uptime_high_water = None
        self._broker_fault_high_water = None
        self._event_drop_high_water = None
        self._crc_error_high_water = None
        self._shape_error_high_water = None
        self._temperature_frame_high_water = None
        self._link_frame_high_water = None
        self._application_frame_high_water = None
        self._temperature_payload_frame_high_water = None
        self._temperature_payload_raw = None
        self._diagnostic_event_frame_high_water = None
        self._diagnostic_event_raw_by_id.clear()
        self._bridge_version = None
        self.application_identity = None

    @staticmethod
    def _nondecreasing(value, high_water):
        return high_water is None or value >= high_water

    def _increment_invalid_message_count(self):
        self.invalid_message_count = min(
            UINT64_MAX,
            self.invalid_message_count + 1,
        )

    def _retire_session_alias(self, alias):
        if alias in self.retired_sessions:
            return True
        if len(self.retired_sessions) >= MAX_RETIRED_SESSIONS:
            self.retired_session_overflow = True
            self._invalidate_bridge()
            self.last_outcome = "reject_retired_session_overflow"
            return False
        self.retired_sessions.add(alias)
        return True

    def _process_status_sequence(self, topic, value, raw):
        sequence = value["status_seq"]
        previous = self._status_seq[topic]
        if previous is None or sequence > previous:
            self._status_seq[topic] = sequence
            self._status_raw[topic] = raw
            return True
        if sequence == previous:
            if raw == self._status_raw[topic]:
                self.last_outcome = "ignore_{}_duplicate".format(topic)
            else:
                self._increment_invalid_message_count()
                if topic == "bridge":
                    self._invalidate_bridge()
                elif topic == "link":
                    self._invalidate_link()
                else:
                    self.application_ready = False
                self.last_outcome = "reject_{}_conflicting_duplicate".format(
                    topic
                )
            return False
        self._increment_invalid_message_count()
        if topic == "bridge":
            self._invalidate_bridge()
        elif topic == "link":
            self._invalidate_link()
        else:
            self.application_ready = False
        self.last_outcome = "reject_{}_status_regression".format(topic)
        return False

    def _bridge_payload_preserves_session_fields(self, value):
        return all(
            (
                self._nondecreasing(
                    value["mqtt_cutoff_frame_seq"],
                    self.session_cutoff_high_water,
                ),
                self._nondecreasing(
                    value["uptime_s"],
                    self.session_uptime_high_water,
                ),
                self._nondecreasing(
                    value["broker_fault_total"],
                    self._broker_fault_high_water,
                ),
                self._nondecreasing(
                    value["diagnostic_event_drop_total"],
                    self._event_drop_high_water,
                ),
                self._bridge_version is None
                or value["bridge_version"] == self._bridge_version,
            )
        )

    def _bridge_candidate_preserves_session(self, value):
        return (
            self._bridge_payload_preserves_session_fields(value)
            and (
                self.session_frame_high_water is None
                or value["mqtt_cutoff_frame_seq"]
                >= self.session_frame_high_water
            )
        )

    def _update_bridge_high_water(self, value):
        cutoff = value["mqtt_cutoff_frame_seq"]
        self.session_cutoff_high_water = (
            cutoff
            if self.session_cutoff_high_water is None
            else max(self.session_cutoff_high_water, cutoff)
        )
        self.session_uptime_high_water = (
            value["uptime_s"]
            if self.session_uptime_high_water is None
            else max(self.session_uptime_high_water, value["uptime_s"])
        )
        self._broker_fault_high_water = (
            value["broker_fault_total"]
            if self._broker_fault_high_water is None
            else max(
                self._broker_fault_high_water,
                value["broker_fault_total"],
            )
        )
        self._event_drop_high_water = (
            value["diagnostic_event_drop_total"]
            if self._event_drop_high_water is None
            else max(
                self._event_drop_high_water,
                value["diagnostic_event_drop_total"],
            )
        )
        if self._bridge_version is None:
            self._bridge_version = value["bridge_version"]

    def _accept_bridge(self, value, raw, new_connection):
        if not self._process_status_sequence("bridge", value, raw):
            return
        if not new_connection:
            if (
                value["mqtt_cutoff_frame_seq"] != self.active_cutoff
                or not self._bridge_payload_preserves_session_fields(value)
            ):
                self._increment_invalid_message_count()
                self._invalidate_bridge()
                self.last_outcome = "reject_bridge_session_regression"
                return

        self.active_cutoff = value["mqtt_cutoff_frame_seq"]
        self._update_bridge_high_water(value)
        self._refreshes["bridge"] += 1

        if value["state"] == "stopping":
            if not self._retire_session_alias(
                self._alias(self.active_session)
            ):
                return
            self._invalidate_bridge()
            self.active_session = None
            self.active_connection = None
            self.active_cutoff = None
            self.current_tuple_terminal = False
            self.session_change_arm = "stopping"
            self.last_outcome = "retire_stopping_session"
            return

        if value["state"] != "running":
            self._invalidate_bridge()
            self.last_outcome = "accept_bridge_nonrunning"
            return

        recovered_deadline = self.session_change_arm == "deadline"
        self.bridge_ready = True
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self.last_outcome = (
            "recover_deadline_current_tuple"
            if recovered_deadline
            else "accept_bridge"
        )

    def _adopt_new_session(self, value, raw, initial):
        if self.active_session is not None and not self._retire_session_alias(
            self._alias(self.active_session)
        ):
            return
        self._clear_connection_state()
        self._clear_session_state()
        self.active_session = value["session_id"]
        self.active_connection = value["mqtt_connection_seq"]
        self.active_cutoff = value["mqtt_cutoff_frame_seq"]
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self._accept_bridge(value, raw, new_connection=True)
        if self.last_outcome == "accept_bridge":
            self.last_outcome = (
                "adopt_initial_session" if initial else "adopt_new_session"
            )
        elif (
            self.last_outcome == "accept_bridge_nonrunning"
            and not initial
        ):
            self.last_outcome = "adopt_new_session_nonrunning"

    def _apply_bridge(self, value, raw):
        if self.retired_session_overflow:
            self._invalidate_bridge()
            self.last_outcome = "reject_retired_session_overflow"
            return
        alias = self._alias(value["session_id"])
        if alias in self.retired_sessions:
            self._invalidate_bridge()
            self.last_outcome = "reject_retired_session"
            return

        if self.active_session is None:
            self._adopt_new_session(
                value,
                raw,
                initial=not self.retired_sessions
                and self.session_change_arm == "none",
            )
            return

        if value["session_id"] != self.active_session:
            if self.session_change_arm != "none":
                self._adopt_new_session(value, raw, initial=False)
            else:
                self._invalidate_bridge()
                if self._retire_session_alias(alias):
                    self.last_outcome = (
                        "reject_and_retire_unarmed_foreign_session"
                    )
            return

        connection = value["mqtt_connection_seq"]
        if connection < self.active_connection:
            self._increment_invalid_message_count()
            self._invalidate_bridge()
            self.last_outcome = "reject_connection_regression"
            return
        if connection == self.active_connection:
            if self.current_tuple_terminal:
                self._invalidate_bridge()
                self.last_outcome = "reject_terminal_tuple"
                return
            self._accept_bridge(value, raw, new_connection=False)
            return

        if not self._bridge_candidate_preserves_session(value):
            self._increment_invalid_message_count()
            self._invalidate_bridge()
            self.last_outcome = "reject_connection_high_water_regression"
            return

        self._clear_connection_state()
        self.active_connection = connection
        self.active_cutoff = value["mqtt_cutoff_frame_seq"]
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self._accept_bridge(value, raw, new_connection=True)
        if self.last_outcome == "accept_bridge":
            self.last_outcome = "advance_same_session_connection"
        elif self.last_outcome == "accept_bridge_nonrunning":
            self.last_outcome = (
                "advance_same_session_connection_nonrunning"
            )

    def _identity_matches_active(self, value):
        return (
            self.active_session is not None
            and value["session_id"] == self.active_session
            and value["mqtt_connection_seq"] == self.active_connection
            and not self.current_tuple_terminal
        )

    def _apply_link(self, value, raw):
        if not self._identity_matches_active(value):
            self._invalidate_link()
            self.last_outcome = "reject_link_identity_or_bridge"
            return
        if not self._process_status_sequence("link", value, raw):
            return
        if (
            value["mqtt_cutoff_frame_seq"] != self.active_cutoff
            or not self._nondecreasing(
                value["crc_error_total"],
                self._crc_error_high_water,
            )
            or not self._nondecreasing(
                value["shape_error_total"],
                self._shape_error_high_water,
            )
            or not self._nondecreasing(
                value["frame_seq"],
                self._link_frame_high_water,
            )
            or (
                value["temperature_frame_seq"] is not None
                and not self._nondecreasing(
                    value["temperature_frame_seq"],
                    self._temperature_frame_high_water,
                )
            )
        ):
            self._increment_invalid_message_count()
            self._invalidate_link()
            self.last_outcome = "reject_link_session_regression"
            return

        self._crc_error_high_water = value["crc_error_total"]
        self._shape_error_high_water = value["shape_error_total"]
        self._link_frame_high_water = value["frame_seq"]
        if value["temperature_frame_seq"] is not None:
            self._temperature_frame_high_water = value[
                "temperature_frame_seq"
            ]
        self.session_frame_high_water = (
            value["frame_seq"]
            if self.session_frame_high_water is None
            else max(self.session_frame_high_water, value["frame_seq"])
        )
        self._refreshes["link"] += 1
        self.link_ready = (
            self.bridge_ready and value["state"] == "healthy"
        )
        self._temperature_quality_valid = (
            self.link_ready and value["temperature_quality"] == "valid"
        )
        if not self._temperature_quality_valid:
            self.temperature_ready = False
        self.last_outcome = (
            "accept_link" if self.link_ready else "accept_link_nonhealthy"
        )

    def _apply_application(self, value, raw):
        if not self._identity_matches_active(value) or not self.bridge_ready:
            self.application_ready = False
            self.last_outcome = "reject_application_identity_or_bridge"
            return
        if not self._process_status_sequence("application", value, raw):
            return

        identity = (value["version"], value["build"])
        if (
            self.application_identity is not None
            and identity != self.application_identity
        ):
            self._increment_invalid_message_count()
            self.application_ready = False
            self.last_outcome = (
                "reject_session_application_identity_change"
            )
            return

        if value["frame_seq"] <= self.active_cutoff:
            self._increment_invalid_message_count()
            self.application_ready = False
            self.last_outcome = "reject_application_before_cutoff"
            return
        if not self._nondecreasing(
            value["frame_seq"],
            self._application_frame_high_water,
        ):
            self._increment_invalid_message_count()
            self.application_ready = False
            self.last_outcome = "reject_application_frame_regression"
            return

        if self.application_identity is None:
            self.application_identity = identity
        self._application_frame_high_water = value["frame_seq"]
        self.session_frame_high_water = (
            value["frame_seq"]
            if self.session_frame_high_water is None
            else max(self.session_frame_high_water, value["frame_seq"])
        )
        self._refreshes["application"] += 1
        self.application_ready = True
        self.last_outcome = "accept_application"

    def _apply_temperature(self, value, raw):
        if (
            not self._identity_matches_active(value)
            or not self.bridge_ready
            or not self.link_ready
            or not self._temperature_quality_valid
        ):
            self.temperature_ready = False
            self.last_outcome = "reject_temperature_identity_or_gate"
            return

        frame_seq = value["frame_seq"]
        if frame_seq <= self.active_cutoff:
            self._increment_invalid_message_count()
            self.temperature_ready = False
            self.last_outcome = "reject_temperature_before_cutoff"
            return

        previous = self._temperature_payload_frame_high_water
        if previous is not None and frame_seq <= previous:
            if (
                frame_seq == previous
                and raw == self._temperature_payload_raw
            ):
                self.last_outcome = "ignore_temperature_duplicate"
                return
            self._increment_invalid_message_count()
            self.temperature_ready = False
            if frame_seq == previous:
                self.last_outcome = "reject_temperature_conflicting_duplicate"
            else:
                self.last_outcome = "reject_temperature_frame_regression"
            return

        self._temperature_payload_frame_high_water = frame_seq
        self._temperature_payload_raw = raw
        self.session_frame_high_water = (
            frame_seq
            if self.session_frame_high_water is None
            else max(self.session_frame_high_water, frame_seq)
        )
        self._refreshes["temperature"] += 1
        self.temperature_ready = True
        self.last_outcome = "accept_temperature"

    def _apply_diagnostic_event(self, value, raw):
        if not self._identity_matches_active(value) or not self.bridge_ready:
            self._increment_invalid_message_count()
            self.last_outcome = "reject_event_identity_or_bridge"
            return

        frame_seq = value["frame_seq"]
        if frame_seq <= self.active_cutoff:
            self._increment_invalid_message_count()
            self.last_outcome = "reject_event_before_cutoff"
            return

        event_id = value["event_id"]
        previous = self._diagnostic_event_raw_by_id.get(event_id)
        if previous is not None:
            if previous != raw:
                self._increment_invalid_message_count()
            self.last_outcome = (
                "ignore_event_duplicate"
                if previous == raw
                else "reject_event_conflicting_duplicate"
            )
            return

        self._diagnostic_event_raw_by_id[event_id] = raw
        self._diagnostic_event_frame_high_water = (
            frame_seq
            if self._diagnostic_event_frame_high_water is None
            else max(self._diagnostic_event_frame_high_water, frame_seq)
        )
        self.session_frame_high_water = (
            frame_seq
            if self.session_frame_high_water is None
            else max(self.session_frame_high_water, frame_seq)
        )
        self._refreshes["diagnostic_event"] += 1
        self.last_outcome = "accept_diagnostic_event"

    def _apply_valid_case(self, case, raw, value):
        topic = case["topic_suffix"]
        if topic in AVAILABILITY_TOPICS:
            text = raw.decode("utf-8")
            if text == "online":
                self.last_outcome = "ignore_availability_online"
                return "ignore_positive"
            if topic == "availability/bridge":
                self._invalidate_bridge()
                if self.active_session is not None:
                    self.current_tuple_terminal = True
                    self.session_change_arm = "offline"
                    self.last_outcome = "bridge_offline_terminalized_tuple"
                    return "invalidate_bridge_and_arm_new_session"
                self.last_outcome = "bridge_offline_without_active_tuple"
                return "invalidate_bridge"
            if topic == "availability/link":
                self._invalidate_link()
                self.last_outcome = "link_offline_invalidated"
                return "invalidate_link"
            self.temperature_ready = False
            self.last_outcome = "temperature_offline_invalidated"
            return "invalidate_temperature"
        if topic == "status/bridge":
            self._apply_bridge(value, raw)
        elif topic == "status/link":
            self._apply_link(value, raw)
        elif topic == "status/application":
            self._apply_application(value, raw)
        elif topic == "telemetry/temperatures":
            self._apply_temperature(value, raw)
        elif topic == "event/diagnostic":
            self._apply_diagnostic_event(value, raw)
        else:
            raise ValueError("unsupported coordinator scenario topic")

    def _apply_invalid_case(self, topic):
        self._increment_invalid_message_count()
        if topic in {"availability/bridge", "status/bridge"}:
            self._invalidate_bridge()
            self.last_outcome = "reject_malformed_bridge"
            return "invalidate_bridge"
        if topic in {"availability/link", "status/link"}:
            self._invalidate_link()
            self.last_outcome = "reject_malformed_link"
            return "invalidate_link"
        if topic in {
            "availability/temperature",
            "telemetry/temperatures",
        }:
            self.temperature_ready = False
            self.last_outcome = "reject_malformed_temperature"
            return "invalidate_temperature"
        if topic == "status/application":
            self.application_ready = False
            self.last_outcome = "reject_malformed_application"
            return "invalidate_application"
        if topic == "event/diagnostic":
            self.last_outcome = "drop_malformed_event"
            return "drop_event_and_count"
        raise ValueError("unsupported malformed coordinator topic")

    def _effect_for_valid_case(self, value, before):
        outcome = self.last_outcome
        direct = {
            "adopt_initial_session": "adopt_active_identity",
            "adopt_new_session": "retire_session_a_and_adopt_session_b",
            "adopt_new_session_nonrunning": (
                "retire_session_a_and_adopt_session_b_unavailable"
            ),
            "advance_same_session_connection": (
                "retire_old_tuple_and_adopt_newer_connection"
            ),
            "advance_same_session_connection_nonrunning": (
                "retire_old_tuple_and_adopt_newer_connection_unavailable"
            ),
            "accept_bridge": "refresh_bridge",
            "recover_deadline_current_tuple": (
                "recover_current_tuple_and_disarm_deadline"
            ),
            "retire_stopping_session": (
                "retire_entire_session_and_arm_stopping"
            ),
            "reject_connection_high_water_regression": (
                "invalidate_bridge_without_adopting_regressed_connection"
            ),
            "reject_connection_regression": (
                "invalidate_bridge_without_adopting_regressed_connection"
            ),
            "reject_retired_session": (
                "invalidate_bridge_without_readopting_retired_session"
            ),
            "reject_terminal_tuple": (
                "invalidate_bridge_without_reviving_terminal_tuple"
            ),
            "reject_retired_session_overflow": (
                "fail_closed_retired_session_overflow"
            ),
            "reject_and_retire_unarmed_foreign_session": (
                "invalidate_bridge"
            ),
            "reject_bridge_conflicting_duplicate": (
                "invalidate_bridge_on_conflicting_duplicate"
            ),
            "reject_bridge_status_regression": (
                "invalidate_bridge_on_status_regression"
            ),
            "reject_bridge_session_regression": "invalidate_bridge",
            "ignore_bridge_duplicate": "ignore_duplicate_without_refresh",
            "reject_link_identity_or_bridge": "invalidate_link",
            "reject_link_conflicting_duplicate": (
                "invalidate_link_on_conflicting_duplicate"
            ),
            "reject_link_status_regression": (
                "invalidate_link_on_status_regression"
            ),
            "ignore_link_duplicate": "ignore_duplicate_without_refresh",
            "reject_application_identity_or_bridge": (
                "invalidate_application"
            ),
            "reject_application_conflicting_duplicate": (
                "invalidate_application_on_conflicting_duplicate"
            ),
            "reject_application_status_regression": (
                "invalidate_application_on_status_regression"
            ),
            "reject_application_frame_regression": (
                "invalidate_application_on_frame_regression"
            ),
            "reject_application_before_cutoff": (
                "invalidate_application"
            ),
            "reject_session_application_identity_change": (
                "invalidate_application_on_session_identity_change"
            ),
            "ignore_application_duplicate": (
                "ignore_duplicate_without_refresh"
            ),
            "accept_temperature": "establish_temperature_gate",
            "reject_temperature_identity_or_gate": "invalidate_temperature",
            "reject_temperature_before_cutoff": "invalidate_temperature",
            "reject_temperature_conflicting_duplicate": (
                "invalidate_temperature_on_conflicting_duplicate"
            ),
            "reject_temperature_frame_regression": (
                "invalidate_temperature_on_frame_regression"
            ),
            "ignore_temperature_duplicate": (
                "ignore_duplicate_without_refresh"
            ),
            "accept_diagnostic_event": (
                "update_diagnostic_observation_sensor"
            ),
            "ignore_event_duplicate": "ignore_duplicate_without_refresh",
            "reject_event_conflicting_duplicate": "drop_event_and_count",
            "reject_event_identity_or_bridge": "drop_event_and_count",
            "reject_event_before_cutoff": "drop_event_and_count",
        }
        if outcome == "accept_link":
            if value["temperature_quality"] != "valid":
                return "invalidate_temperature"
            return (
                "refresh_link"
                if before["link_ready"]
                else "establish_link_gate"
            )
        if outcome == "accept_bridge_nonrunning":
            return (
                "adopt_nonrunning_bridge_identity"
                if before["active_tuple"] is None
                else "invalidate_bridge"
            )
        if outcome == "accept_link_nonhealthy":
            return (
                "invalidate_link"
                if before["link_ready"] or before["temperature_ready"]
                else "keep_link_unavailable"
            )
        if outcome == "reject_link_session_regression":
            if (
                before["link_frame_high_water"] is not None
                and value["frame_seq"] < before["link_frame_high_water"]
            ):
                return "invalidate_link_on_frame_regression"
            return "invalidate_link_on_session_counter_regression"
        if outcome == "accept_application":
            return (
                "refresh_application"
                if before["application_ready"]
                else "establish_application_state"
            )
        try:
            return direct[outcome]
        except KeyError as exc:
            raise ValueError(
                "no HA-effect mapping for coordinator outcome {}".format(
                    outcome
                )
            ) from exc

    def consume_wire_case(self, case, raw, limits):
        """Apply one exact MQTT delivery and return its derived HA effect."""
        before = self.snapshot()
        try:
            _validate_case_contract(case, raw, limits)
        except (UnicodeDecodeError, ValueError, json.JSONDecodeError):
            return self._apply_invalid_case(case["topic_suffix"])

        topic = case["topic_suffix"]
        value = (
            None
            if topic in AVAILABILITY_TOPICS
            else _strict_wire_json(raw, limits)
        )
        if case["retain"]:
            if (
                topic not in AVAILABILITY_TOPICS
                or raw.decode("utf-8") == "online"
            ):
                self.last_outcome = "ignore_retained_positive"
                return "ignore_positive"

        direct_effect = self._apply_valid_case(case, raw, value)
        if direct_effect is not None:
            return direct_effect
        return self._effect_for_valid_case(value, before)

    def apply_action(self, action):
        if action != "bridge_deadline_expired":
            raise ValueError("unsupported coordinator action")
        if self.active_session is None:
            raise ValueError("cannot expire bridge without active tuple")
        self._invalidate_bridge()
        self.session_change_arm = "deadline"
        self.current_tuple_terminal = False
        self.last_outcome = "bridge_deadline_armed"

    def snapshot(self):
        active_tuple = (
            None
            if self.active_session is None
            else "{}/{}".format(
                self._alias(self.active_session),
                self.active_connection,
            )
        )
        return {
            "active_tuple": active_tuple,
            "bridge_ready": self.bridge_ready,
            "link_ready": self.link_ready,
            "application_ready": self.application_ready,
            "temperature_ready": self.temperature_ready,
            "session_change_arm": self.session_change_arm,
            "current_tuple_terminal": self.current_tuple_terminal,
            "retired_sessions": sorted(self.retired_sessions),
            "retired_session_overflow": self.retired_session_overflow,
            "session_frame_high_water": self.session_frame_high_water,
            "session_cutoff_high_water": self.session_cutoff_high_water,
            "session_uptime_high_water": self.session_uptime_high_water,
            "broker_fault_high_water": self._broker_fault_high_water,
            "event_drop_high_water": self._event_drop_high_water,
            "crc_error_high_water": self._crc_error_high_water,
            "shape_error_high_water": self._shape_error_high_water,
            "temperature_frame_high_water": (
                self._temperature_frame_high_water
            ),
            "link_frame_high_water": self._link_frame_high_water,
            "application_frame_high_water": (
                self._application_frame_high_water
            ),
            "temperature_payload_frame_high_water": (
                self._temperature_payload_frame_high_water
            ),
            "diagnostic_event_frame_high_water": (
                self._diagnostic_event_frame_high_water
            ),
            "bridge_version": self._bridge_version,
            "bridge_status_seq": self._status_seq["bridge"],
            "link_status_seq": self._status_seq["link"],
            "application_status_seq": self._status_seq["application"],
            "bridge_refreshes": self._refreshes["bridge"],
            "link_refreshes": self._refreshes["link"],
            "application_refreshes": self._refreshes["application"],
            "temperature_refreshes": self._refreshes["temperature"],
            "invalid_message_count": self.invalid_message_count,
            "diagnostic_event_count": self._refreshes[
                "diagnostic_event"
            ],
            "diagnostic_event_ids": sorted(
                self._diagnostic_event_raw_by_id
            ),
            "application_identity": (
                None
                if self.application_identity is None
                else "{}/{}".format(*self.application_identity)
            ),
            "last_outcome": self.last_outcome,
        }


class _ReferenceMqttLifecycle:
    """Pure test oracle for MQTT-client subscription ownership."""

    def __init__(self):
        self.pod_lifecycle = "not_loaded"
        self.mqtt_entry_state = "loaded"
        self.mqtt_client_id = "C1"
        self.mqtt_state_listener_count = 0
        self.mqtt_connection_listener_count = 0
        self.current_client_subscription_count = 0
        self.pod_subscriptions_to_restore_count = 0
        self.orphan_callback_count = 0
        self.coordinator_count = 0
        self.entities_available = False
        self.restart_required = False
        self.process_generation = 1
        self.reacquire_scheduled = False
        self.detach_cleanup_error_count = 0
        self.last_outcome = "initial"

    def apply_action(self, step):
        action = step["action"]
        if action in {
            "pod_setup_rejected_restart_required",
            "mqtt_loaded_rejected_restart_required",
            "mqtt_reacquire_partial_rejected_restart_required",
        }:
            if not self.restart_required:
                raise ValueError("rejected action requires restart_required")
            if self.pod_lifecycle != "not_loaded":
                raise ValueError("rejected action requires Pod unloaded")
            self.last_outcome = action
            return
        if action == "pod_setup":
            if self.coordinator_count or self.pod_lifecycle != "not_loaded":
                raise ValueError("duplicate Pod coordinator")
            if self.mqtt_entry_state != "loaded":
                raise ValueError("Pod setup requires loaded MQTT")
            if self.restart_required:
                raise ValueError("Pod setup requires a fresh HA process")
            self.pod_lifecycle = "running"
            self.mqtt_state_listener_count = 1
            self.mqtt_connection_listener_count = 1
            self.current_client_subscription_count = 8
            self.coordinator_count = 1
            self.entities_available = False
            self.last_outcome = "pod_setup_committed"
            return
        if action == "mqtt_unload_in_progress":
            self.mqtt_entry_state = "unload_in_progress"
            self.pod_lifecycle = "waiting_mqtt"
            self.reacquire_scheduled = False
            self.mqtt_connection_listener_count = 0
            self.current_client_subscription_count = 0
            self.pod_subscriptions_to_restore_count = 0
            self.entities_available = False
            self.last_outcome = "detached_before_mqtt_snapshot"
            return
        if action == "mqtt_unload_in_progress_cleanup_failure":
            failed_resource = step["failed_resource"]
            if failed_resource == "mqtt_connection_listener":
                failed_subscription_count = 0
                failed_connection_listener_count = 1
            elif failed_resource.startswith("subscription_"):
                failed_subscription_count = 1
                failed_connection_listener_count = 0
            else:
                raise ValueError("invalid failed cleanup resource")
            self.mqtt_entry_state = "unload_in_progress"
            self.pod_lifecycle = "restart_required"
            self.reacquire_scheduled = False
            self.mqtt_connection_listener_count = (
                failed_connection_listener_count
            )
            self.current_client_subscription_count = (
                failed_subscription_count
            )
            self.pod_subscriptions_to_restore_count = (
                failed_subscription_count
            )
            self.orphan_callback_count = 1
            self.entities_available = False
            self.restart_required = True
            self.detach_cleanup_error_count += 1
            self.last_outcome = "detach_cleanup_failed_requires_restart"
            return
        if action == "mqtt_unload_failed":
            if self.current_client_subscription_count:
                raise ValueError("failed unload retained Pod subscriptions")
            self.mqtt_entry_state = "failed_unload"
            self.pod_lifecycle = "restart_required"
            self.restart_required = True
            self.entities_available = False
            self.last_outcome = "mqtt_failed_unload_requires_ha_restart"
            return
        if action == "mqtt_reload_rejected":
            if (
                self.mqtt_entry_state != "failed_unload"
                or not self.restart_required
            ):
                raise ValueError("reload rejection requires FAILED_UNLOAD")
            self.last_outcome = "mqtt_reload_rejected_nonrecoverable"
            return
        if action == "mqtt_loaded_after_detach_failure":
            if not self.restart_required or not self.orphan_callback_count:
                raise ValueError("detach-failure load requires inert orphan")
            self.mqtt_entry_state = "loaded"
            self.mqtt_client_id = step["mqtt_client_id"]
            self.pod_subscriptions_to_restore_count = 0
            self.pod_lifecycle = "restart_required"
            self.entities_available = False
            if self.mqtt_connection_listener_count:
                self.current_client_subscription_count = 0
                self.last_outcome = (
                    "global_listener_orphan_remains_inert_until_restart"
                )
            else:
                self.current_client_subscription_count = (
                    self.orphan_callback_count
                )
                self.last_outcome = (
                    "copied_orphan_remains_inert_until_restart"
                )
            return
        if action == "ha_process_restart":
            if not self.restart_required:
                raise ValueError("HA restart fixture requires restart_required")
            self.pod_lifecycle = "not_loaded"
            self.mqtt_entry_state = "loaded"
            self.mqtt_client_id = step["mqtt_client_id"]
            self.mqtt_state_listener_count = 0
            self.mqtt_connection_listener_count = 0
            self.current_client_subscription_count = 0
            self.pod_subscriptions_to_restore_count = 0
            self.orphan_callback_count = 0
            self.coordinator_count = 0
            self.entities_available = False
            self.restart_required = False
            self.reacquire_scheduled = False
            self.detach_cleanup_error_count = 0
            self.process_generation += 1
            self.last_outcome = "ha_restart_destroyed_old_coordinator"
            return
        if action == "mqtt_loaded_reacquire_scheduled":
            if self.restart_required:
                raise ValueError("restart-required process cannot reacquire")
            if self.mqtt_entry_state != "unload_in_progress":
                raise ValueError("scheduled reacquire requires prior detach")
            self.mqtt_entry_state = "loaded"
            self.mqtt_client_id = step["mqtt_client_id"]
            self.pod_lifecycle = "waiting_mqtt"
            self.reacquire_scheduled = True
            self.last_outcome = "mqtt_reacquire_scheduled"
            return
        if action == "mqtt_reacquire_partial":
            if self.restart_required:
                raise ValueError("restart-required process cannot reacquire")
            if self.mqtt_entry_state == "unload_in_progress":
                self.mqtt_entry_state = "loaded"
                self.mqtt_client_id = step["mqtt_client_id"]
            elif self.mqtt_entry_state != "loaded":
                raise ValueError("partial reacquire requires loaded MQTT")
            acquired = step["subscriptions_acquired"]
            if not 0 <= acquired <= 8:
                raise ValueError("invalid partial subscription count")
            self.pod_lifecycle = "reacquiring"
            self.reacquire_scheduled = False
            self.mqtt_connection_listener_count = 1
            self.current_client_subscription_count = acquired
            self.entities_available = False
            self.last_outcome = "mqtt_reacquire_partial"
            return
        if action == "mqtt_reacquire_failed":
            if self.pod_lifecycle != "reacquiring":
                raise ValueError("reacquire failure requires partial state")
            self.pod_lifecycle = "waiting_mqtt"
            self.mqtt_connection_listener_count = 0
            self.current_client_subscription_count = 0
            self.reacquire_scheduled = False
            self.entities_available = False
            self.last_outcome = "mqtt_reacquire_failure_rolled_back"
            return
        if action == "run_obsolete_reacquire":
            if self.pod_lifecycle != "not_loaded":
                raise ValueError("obsolete task must run after Pod unload")
            self.last_outcome = "obsolete_reacquire_rejected_by_token"
            return
        if action == "mqtt_loaded":
            if self.current_client_subscription_count:
                raise ValueError("reacquire would duplicate subscriptions")
            if self.restart_required:
                raise ValueError("FAILED_UNLOAD cannot recover in-process")
            if self.mqtt_entry_state != "unload_in_progress":
                raise ValueError("replacement load requires prior detach")
            self.mqtt_entry_state = "loaded"
            self.mqtt_client_id = step["mqtt_client_id"]
            self.pod_lifecycle = "running"
            self.reacquire_scheduled = False
            self.mqtt_connection_listener_count = 1
            self.current_client_subscription_count = 8
            self.entities_available = False
            self.last_outcome = "mqtt_client_reacquired"
            return
        if action == "pod_unload":
            restart_latched = self.restart_required
            self.pod_lifecycle = "not_loaded"
            self.reacquire_scheduled = False
            self.mqtt_state_listener_count = 0
            if not restart_latched:
                self.mqtt_connection_listener_count = 0
                self.current_client_subscription_count = 0
            self.coordinator_count = 0
            self.entities_available = False
            self.last_outcome = (
                "pod_unloaded_restart_latch_preserved"
                if restart_latched
                else "pod_unloaded_without_residue"
            )
            return
        raise ValueError("unsupported MQTT lifecycle action")

    def snapshot(self):
        return {
            "pod_lifecycle": self.pod_lifecycle,
            "mqtt_entry_state": self.mqtt_entry_state,
            "mqtt_client_id": self.mqtt_client_id,
            "mqtt_state_listener_count": self.mqtt_state_listener_count,
            "mqtt_connection_listener_count": (
                self.mqtt_connection_listener_count
            ),
            "current_client_subscription_count": (
                self.current_client_subscription_count
            ),
            "pod_subscriptions_to_restore_count": (
                self.pod_subscriptions_to_restore_count
            ),
            "orphan_callback_count": self.orphan_callback_count,
            "coordinator_count": self.coordinator_count,
            "entities_available": self.entities_available,
            "restart_required": self.restart_required,
            "process_generation": self.process_generation,
            "reacquire_scheduled": self.reacquire_scheduled,
            "detach_cleanup_error_count": self.detach_cleanup_error_count,
            "last_outcome": self.last_outcome,
        }


class HomeAssistantMqttContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract_text = CONTRACT.read_text(encoding="utf-8")
        cls.fixture_bytes = FIXTURES.read_bytes()
        cls.fixtures = json_syntax_loads(cls.fixture_bytes.decode("utf-8"))
        cls.cases_by_id = {
            case["id"]: case for case in cls.fixtures["cases"]
        }

    def test_contract_and_fixture_versions_match(self):
        self.assertEqual(
            self.fixtures["source_contract_version"],
            "0.1.0-draft.11",
        )
        self.assertEqual(self.fixtures["wire_schema"], WIRE_SCHEMA)
        self.assertEqual(
            self.fixtures["fixture_format"],
            "pod3.telemetry.golden.v9",
        )
        self.assertIn(
            "document_contract_version: 0.1.0-draft.11",
            self.contract_text,
        )
        self.assertIn("wire_schema: {}".format(WIRE_SCHEMA), self.contract_text)

    def test_contract_fences_and_json_examples_are_valid(self):
        self.assertEqual(self.contract_text.count("```") % 2, 0)
        blocks = re.findall(
            r"```json\n(.*?)\n```",
            self.contract_text,
            re.DOTALL,
        )
        self.assertGreaterEqual(len(blocks), 8)
        for index, block in enumerate(blocks):
            with self.subTest(block=index):
                self.assertIsInstance(json_syntax_loads(block), dict)

    def test_contract_wire_schema_examples_validate(self):
        blocks = re.findall(
            r"```json\n(.*?)\n```",
            self.contract_text,
            re.DOTALL,
        )
        wire_examples = [
            json_syntax_loads(block)
            for block in blocks
            if '"schema": "pod3.telemetry.v1"' in block
        ]
        self.assertEqual(len(wire_examples), 5)
        for value in wire_examples:
            with self.subTest(fields=sorted(value)):
                if "bridge_version" in value:
                    _validate_bridge(value)
                elif "temperature_quality" in value:
                    _validate_link(value)
                elif "left_c" in value:
                    _validate_temperature(value)
                elif "version" in value:
                    _validate_application(value)
                elif "event_type" in value:
                    _validate_event(value)
                else:
                    self.fail("unrecognized wire schema example")

    def test_exact_eight_topic_suffixes(self):
        suffixes = self.fixtures["topic_suffixes"]
        self.assertEqual(len(suffixes), 8)
        self.assertEqual(len(set(suffixes)), 8)
        self.assertEqual(set(suffixes), EXPECTED_TOPIC_SUFFIXES)
        self.assertNotIn("/config", "\n".join(suffixes))
        for suffix in suffixes:
            self.assertIn("<base>/{}".format(suffix), self.contract_text)

    def test_no_pod_discovery_topic_or_config_key(self):
        self.assertNotIn("<discovery_prefix>/device/", self.contract_text)
        self.assertNotIn('"discovery_prefix":', self.contract_text)
        self.assertIn(
            "There is no MQTT Discovery publication.",
            self.contract_text,
        )

    def test_fixture_case_ids_and_wire_representations(self):
        cases = self.fixtures["cases"]
        ids = [case["id"] for case in cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 100)
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertIn(case["topic_suffix"], EXPECTED_TOPIC_SUFFIXES)
                self.assertIn(case["contract_result"], {"accept", "reject"})
                self.assertIsInstance(case["retain"], bool)
                self.assertIsInstance(_materialize_case(case), bytes)

    def test_envelope_expectations_are_mechanically_true(self):
        limits = self.fixtures["limits"]
        for case in self.fixtures["cases"]:
            raw = _materialize_case(case)
            expected = case.get("envelope_result", "accept")
            with self.subTest(case=case["id"]):
                parser = (
                    _strict_wire_text
                    if case["encoding"] == "text"
                    else _strict_wire_json
                )
                if expected == "reject":
                    with self.assertRaises(
                        (UnicodeDecodeError, ValueError, json.JSONDecodeError)
                    ):
                        parser(raw, limits)
                else:
                    parser(raw, limits)

    def test_json_syntax_expectations_are_mechanically_true(self):
        for case in self.fixtures["cases"]:
            if case["encoding"] != "json":
                continue
            expectation = case["json_parse"]
            self.assertIn(expectation, {"accept", "reject", "not_reached"})
            if expectation == "not_reached":
                continue
            with self.subTest(case=case["id"]):
                raw = _materialize_case(case)
                text = raw.decode("utf-8", errors="strict")
                if expectation == "reject":
                    with self.assertRaises(
                        (ValueError, json.JSONDecodeError)
                    ):
                        json_syntax_loads(text)
                else:
                    self.assertIsInstance(json_syntax_loads(text), dict)

    def test_contract_results_are_mechanically_true(self):
        limits = self.fixtures["limits"]
        for case in self.fixtures["cases"]:
            raw = _materialize_case(case)
            with self.subTest(case=case["id"]):
                if case["contract_result"] == "reject":
                    with self.assertRaises(
                        (UnicodeDecodeError, ValueError, json.JSONDecodeError)
                    ):
                        _validate_case_contract(case, raw, limits)
                else:
                    _validate_case_contract(case, raw, limits)

    def test_exact_byte_and_object_boundaries(self):
        limits = self.fixtures["limits"]
        exact = _materialize_case(
            self.cases_by_id["bridge_exact_2048_bytes"]
        )
        over = _materialize_case(self.cases_by_id["bridge_2049_bytes"])
        self.assertEqual(len(exact), limits["max_payload_bytes"])
        self.assertEqual(len(over), limits["max_payload_bytes"] + 1)

        exact_keys = _strict_wire_json(
            _materialize_case(self.cases_by_id["bridge_exact_32_keys"]),
            limits,
        )
        self.assertEqual(len(exact_keys), limits["max_object_keys"])
        over_text = _strict_wire_text(
            _materialize_case(self.cases_by_id["bridge_33_keys"]),
            limits,
        )
        self.assertEqual(len(json_syntax_loads(over_text)), 33)

    def test_required_negative_wire_cases_exist(self):
        required = {
            "bridge_empty_payload",
            "bridge_invalid_utf8",
            "bridge_utf8_bom",
            "bridge_exact_2048_bytes",
            "bridge_2049_bytes",
            "bridge_exact_32_keys",
            "bridge_33_keys",
            "temperature_nonfinite",
            "temperature_infinity_constant",
            "temperature_exponent_overflow",
            "bridge_uint64_maximum",
            "bridge_uint64_overflow",
            "temperature_sub_centidegree_precision",
            "temperature_decimal_sensitive_exact_accept",
            "link_frame_150",
            "link_frame_140_regression",
            "application_frame_150",
            "application_frame_140_regression",
            "temperature_frame_200",
            "event_frame_200",
            "link_wrong_schema",
            "application_wrong_schema",
            "bridge_live_starting_valid",
            "bridge_live_fault_valid",
            "bridge_same_session_connection_two_starting",
            "bridge_new_session_b_starting",
            "link_live_synchronizing_valid",
            "link_connection_two_synchronizing",
            "link_new_session_b_synchronizing",
            "link_live_stale_valid",
            "link_live_fault_valid",
            "bridge_retained_wrong_schema",
            "availability_bridge_live_online",
            "availability_link_retained_online",
            "availability_link_live_online",
            "availability_temperature_live_online",
            "event_retained_valid_ignored",
            "event_live_valid_duplicate",
            "event_live_valid_conflict",
            "event_identity_mismatch",
            "event_before_cutoff",
            "temperature_frame_123_conflict",
            "temperature_frame_122_regression",
            "link_active_cutoff_mismatch",
            "application_frame_at_active_cutoff",
            "temperature_frame_at_active_cutoff",
        }
        self.assertTrue(required.issubset(self.cases_by_id))

    def test_all_valid_nonrunning_state_enums_are_executable(self):
        bridge_states = {
            _strict_wire_json(
                _materialize_case(case),
                self.fixtures["limits"],
            )["state"]
            for case in self.fixtures["cases"]
            if case["topic_suffix"] == "status/bridge"
            and not case["retain"]
            and case["contract_result"] == "accept"
        }
        link_states = {
            _strict_wire_json(
                _materialize_case(case),
                self.fixtures["limits"],
            )["state"]
            for case in self.fixtures["cases"]
            if case["topic_suffix"] == "status/link"
            and not case["retain"]
            and case["contract_result"] == "accept"
        }
        self.assertEqual(
            bridge_states,
            {"starting", "running", "fault", "stopping"},
        )
        self.assertEqual(
            link_states,
            {"synchronizing", "healthy", "stale", "fault"},
        )

    def test_decimal_sensitive_accept_fixture_detects_float_regression(self):
        case = self.cases_by_id[
            "temperature_decimal_sensitive_exact_accept"
        ]
        raw = _materialize_case(case)
        exact = _strict_wire_json(raw, self.fixtures["limits"])
        self.assertEqual(exact["left_c"], Decimal("16.01"))
        self.assertEqual(exact["left_c"] * 100, Decimal(1601))
        _validate_temperature(exact)

        binary_float = json.loads(raw)
        self.assertEqual(binary_float["left_c"], 16.01)
        self.assertEqual(
            repr(binary_float["left_c"] * 100),
            "1601.0000000000002",
        )
        self.assertFalse((binary_float["left_c"] * 100).is_integer())

    def test_status_payloads_require_status_sequence(self):
        limits = self.fixtures["limits"]
        accepted_statuses = [
            case
            for case in self.fixtures["cases"]
            if case["topic_suffix"] in STATUS_TOPICS
            and case["contract_result"] == "accept"
        ]
        self.assertGreaterEqual(len(accepted_statuses), 15)
        for case in accepted_statuses:
            with self.subTest(case=case["id"]):
                value = _strict_wire_json(_materialize_case(case), limits)
                _require_uint(value["status_seq"], minimum=1)

    def test_lifecycle_failure_injection_boundaries_are_fail_closed(self):
        requirements = self.fixtures["scenario_expectation_requirements"]
        expected_boundaries = [
            "mqtt_connection_listener",
            *["subscription_{}".format(index) for index in range(1, 9)],
        ]
        self.assertEqual(
            requirements["detach_failure_injection_boundaries"],
            expected_boundaries,
        )
        self.assertEqual(
            requirements["reacquisition_failure_injection_boundaries"],
            expected_boundaries,
        )

        for boundary in expected_boundaries:
            with self.subTest(detach_boundary=boundary):
                oracle = _ReferenceMqttLifecycle()
                oracle.apply_action({"action": "pod_setup"})
                oracle.apply_action(
                    {
                        "action": "mqtt_unload_in_progress_cleanup_failure",
                        "failed_resource": boundary,
                    }
                )
                snapshot = oracle.snapshot()
                self.assertEqual(snapshot["pod_lifecycle"], "restart_required")
                self.assertTrue(snapshot["restart_required"])
                self.assertFalse(snapshot["entities_available"])
                self.assertEqual(snapshot["orphan_callback_count"], 1)
                self.assertEqual(snapshot["detach_cleanup_error_count"], 1)

        for boundary in expected_boundaries:
            with self.subTest(reacquire_boundary=boundary):
                oracle = _ReferenceMqttLifecycle()
                oracle.apply_action({"action": "pod_setup"})
                oracle.apply_action({"action": "mqtt_unload_in_progress"})
                acquired = (
                    0
                    if boundary == "mqtt_connection_listener"
                    else int(boundary.rsplit("_", 1)[1])
                )
                oracle.apply_action(
                    {
                        "action": "mqtt_reacquire_partial",
                        "mqtt_client_id": "C2",
                        "subscriptions_acquired": acquired,
                    }
                )
                oracle.apply_action({"action": "mqtt_reacquire_failed"})
                snapshot = oracle.snapshot()
                self.assertEqual(snapshot["pod_lifecycle"], "waiting_mqtt")
                self.assertEqual(
                    snapshot["mqtt_connection_listener_count"],
                    0,
                )
                self.assertEqual(
                    snapshot["current_client_subscription_count"],
                    0,
                )
                self.assertFalse(snapshot["entities_available"])
                self.assertFalse(snapshot["restart_required"])

    def test_pod_unload_cannot_clear_any_detach_failure_latch(self):
        boundaries = self.fixtures["scenario_expectation_requirements"][
            "detach_failure_injection_boundaries"
        ]
        for boundary in boundaries:
            with self.subTest(boundary=boundary):
                oracle = _ReferenceMqttLifecycle()
                oracle.apply_action({"action": "pod_setup"})
                oracle.apply_action(
                    {
                        "action": "mqtt_unload_in_progress_cleanup_failure",
                        "failed_resource": boundary,
                    }
                )
                oracle.apply_action({"action": "pod_unload"})
                snapshot = oracle.snapshot()
                self.assertEqual(snapshot["pod_lifecycle"], "not_loaded")
                self.assertTrue(snapshot["restart_required"])
                self.assertEqual(snapshot["orphan_callback_count"], 1)
                self.assertEqual(snapshot["detach_cleanup_error_count"], 1)
                self.assertEqual(snapshot["coordinator_count"], 0)
                self.assertEqual(
                    snapshot["last_outcome"],
                    "pod_unloaded_restart_latch_preserved",
                )
                if boundary == "mqtt_connection_listener":
                    self.assertEqual(
                        snapshot["mqtt_connection_listener_count"],
                        1,
                    )
                    self.assertEqual(
                        snapshot["current_client_subscription_count"],
                        0,
                    )
                else:
                    self.assertEqual(
                        snapshot["mqtt_connection_listener_count"],
                        0,
                    )
                    self.assertEqual(
                        snapshot["current_client_subscription_count"],
                        1,
                    )

                for rejected_action in (
                    "pod_setup_rejected_restart_required",
                    "mqtt_loaded_rejected_restart_required",
                    "mqtt_reacquire_partial_rejected_restart_required",
                ):
                    before = oracle.snapshot()
                    oracle.apply_action({"action": rejected_action})
                    after = oracle.snapshot()
                    self.assertTrue(after["restart_required"])
                    self.assertEqual(after["orphan_callback_count"], 1)
                    self.assertEqual(
                        {
                            key: value
                            for key, value in after.items()
                            if key != "last_outcome"
                        },
                        {
                            key: value
                            for key, value in before.items()
                            if key != "last_outcome"
                        },
                    )

    def test_all_retained_positive_cases_cannot_arm_clean_coordinator(self):
        retained_positive = [
            case
            for case in self.fixtures["cases"]
            if case["retain"] and case["ha_effect"] == "ignore_positive"
        ]
        self.assertEqual(len(retained_positive), 8)
        for case in retained_positive:
            with self.subTest(case=case["id"]):
                oracle = _ReferenceCoordinator(
                    self.fixtures["session_aliases"]
                )
                effect = oracle.consume_wire_case(
                    case,
                    _materialize_case(case),
                    self.fixtures["limits"],
                )
                snapshot = oracle.snapshot()
                self.assertEqual(effect, "ignore_positive")
                self.assertIsNone(snapshot["active_tuple"])
                self.assertFalse(snapshot["bridge_ready"])
                self.assertFalse(snapshot["link_ready"])
                self.assertFalse(snapshot["application_ready"])
                self.assertFalse(snapshot["temperature_ready"])
                self.assertEqual(
                    snapshot["last_outcome"],
                    "ignore_retained_positive",
                )

    def test_all_live_online_availability_cases_cannot_arm_clean_coordinator(
        self,
    ):
        live_online = [
            case
            for case in self.fixtures["cases"]
            if case["topic_suffix"] in AVAILABILITY_TOPICS
            and not case["retain"]
            and _materialize_case(case) == b"online"
        ]
        self.assertEqual(len(live_online), 3)
        for case in live_online:
            with self.subTest(case=case["id"]):
                oracle = _ReferenceCoordinator(
                    self.fixtures["session_aliases"]
                )
                effect = oracle.consume_wire_case(
                    case,
                    _materialize_case(case),
                    self.fixtures["limits"],
                )
                snapshot = oracle.snapshot()
                self.assertEqual(effect, "ignore_positive")
                self.assertIsNone(snapshot["active_tuple"])
                self.assertFalse(snapshot["bridge_ready"])
                self.assertFalse(snapshot["link_ready"])
                self.assertFalse(snapshot["application_ready"])
                self.assertFalse(snapshot["temperature_ready"])
                self.assertEqual(
                    snapshot["last_outcome"],
                    "ignore_availability_online",
                )

    def test_retained_malformed_payload_is_validated_before_suppression(self):
        oracle = _ReferenceCoordinator(self.fixtures["session_aliases"])
        prime = self.cases_by_id["bridge_live_running_valid"]
        oracle.consume_wire_case(
            prime,
            _materialize_case(prime),
            self.fixtures["limits"],
        )
        malformed = self.cases_by_id["bridge_retained_wrong_schema"]
        effect = oracle.consume_wire_case(
            malformed,
            _materialize_case(malformed),
            self.fixtures["limits"],
        )
        snapshot = oracle.snapshot()
        self.assertTrue(malformed["retain"])
        self.assertEqual(effect, "invalidate_bridge")
        self.assertFalse(snapshot["bridge_ready"])
        self.assertEqual(snapshot["invalid_message_count"], 1)
        self.assertEqual(
            snapshot["last_outcome"],
            "reject_malformed_bridge",
        )

    def test_all_rejected_cases_apply_declared_fail_closed_effect(self):
        rejected = [
            case
            for case in self.fixtures["cases"]
            if case["contract_result"] == "reject"
        ]
        self.assertEqual(len(rejected), 22)
        for case in rejected:
            with self.subTest(case=case["id"]):
                oracle = _ReferenceCoordinator(
                    self.fixtures["session_aliases"]
                )
                for prime_id in (
                    "bridge_live_running_valid",
                    "link_live_healthy_valid",
                    "application_live_observed_valid",
                    "temperature_live_valid",
                ):
                    prime = self.cases_by_id[prime_id]
                    oracle.consume_wire_case(
                        prime,
                        _materialize_case(prime),
                        self.fixtures["limits"],
                    )

                effect = oracle.consume_wire_case(
                    case,
                    _materialize_case(case),
                    self.fixtures["limits"],
                )
                snapshot = oracle.snapshot()
                self.assertEqual(effect, case["ha_effect"])
                self.assertEqual(snapshot["invalid_message_count"], 1)
                if effect == "invalidate_bridge":
                    self.assertFalse(snapshot["bridge_ready"])
                    self.assertFalse(snapshot["link_ready"])
                    self.assertFalse(snapshot["application_ready"])
                    self.assertFalse(snapshot["temperature_ready"])
                elif effect == "invalidate_link":
                    self.assertTrue(snapshot["bridge_ready"])
                    self.assertFalse(snapshot["link_ready"])
                    self.assertTrue(snapshot["application_ready"])
                    self.assertFalse(snapshot["temperature_ready"])
                elif effect == "invalidate_temperature":
                    self.assertTrue(snapshot["bridge_ready"])
                    self.assertTrue(snapshot["link_ready"])
                    self.assertTrue(snapshot["application_ready"])
                    self.assertFalse(snapshot["temperature_ready"])
                elif effect == "invalidate_application":
                    self.assertTrue(snapshot["bridge_ready"])
                    self.assertTrue(snapshot["link_ready"])
                    self.assertFalse(snapshot["application_ready"])
                    self.assertTrue(snapshot["temperature_ready"])
                elif effect == "drop_event_and_count":
                    self.assertTrue(snapshot["bridge_ready"])
                    self.assertTrue(snapshot["link_ready"])
                    self.assertTrue(snapshot["application_ready"])
                    self.assertTrue(snapshot["temperature_ready"])
                else:
                    self.fail("unexpected rejected-case effect")

    def test_connection_listener_orphan_is_not_a_topic_subscription(self):
        oracle = _ReferenceMqttLifecycle()
        oracle.apply_action({"action": "pod_setup"})
        oracle.apply_action(
            {
                "action": "mqtt_unload_in_progress_cleanup_failure",
                "failed_resource": "mqtt_connection_listener",
            }
        )
        oracle.apply_action(
            {
                "action": "mqtt_loaded_after_detach_failure",
                "mqtt_client_id": "C2",
            }
        )
        snapshot = oracle.snapshot()
        self.assertEqual(snapshot["mqtt_connection_listener_count"], 1)
        self.assertEqual(snapshot["current_client_subscription_count"], 0)
        self.assertEqual(snapshot["pod_subscriptions_to_restore_count"], 0)
        self.assertEqual(snapshot["orphan_callback_count"], 1)
        self.assertTrue(snapshot["restart_required"])
        self.assertEqual(
            snapshot["last_outcome"],
            "global_listener_orphan_remains_inert_until_restart",
        )

    def test_invalid_message_counter_saturates(self):
        oracle = _ReferenceCoordinator(self.fixtures["session_aliases"])
        oracle.invalid_message_count = UINT64_MAX
        case = self.cases_by_id["bridge_invalid_utf8"]
        effect = oracle.consume_wire_case(
            case,
            _materialize_case(case),
            self.fixtures["limits"],
        )
        self.assertEqual(effect, "invalidate_bridge")
        self.assertEqual(
            oracle.snapshot()["invalid_message_count"],
            UINT64_MAX,
        )

    def test_sequence_error_scenarios_require_diagnostic_increments(self):
        expected = {
            "bridge_status_duplicate_conflict_and_regression": {
                "bridge_status_seq_three_conflict": 1,
                "bridge_status_seq_two_regression": 2,
            },
            "link_status_duplicate_conflict_and_regression": {
                "link_status_seq_three_conflict": 1,
                "link_status_seq_two_regression": 2,
            },
            "application_status_duplicate_conflict_and_regression": {
                "application_status_seq_two_conflict": 1,
                "application_status_seq_one_regression": 2,
            },
            "temperature_sequence_conflict_and_regression_are_counted": {
                "temperature_frame_123_conflict": 1,
                "temperature_frame_122_regression": 2,
            },
        }
        scenarios = {
            scenario["id"]: scenario
            for scenario in self.fixtures["scenarios"]
        }
        for scenario_id, case_counts in expected.items():
            steps = {
                step["case_id"]: step
                for step in scenarios[scenario_id]["steps"]
                if "case_id" in step
            }
            for case_id, count in case_counts.items():
                with self.subTest(
                    scenario=scenario_id,
                    case=case_id,
                ):
                    self.assertEqual(
                        steps[case_id]["expect"][
                            "invalid_message_count"
                        ],
                        count,
                    )

    def test_online_after_offline_composition_is_explicit(self):
        scenarios = {
            scenario["id"]: scenario
            for scenario in self.fixtures["scenarios"]
        }
        scenario = scenarios["bridge_online_after_offline_cannot_rearm"]
        self.assertEqual(
            [step["case_id"] for step in scenario["steps"]],
            [
                "bridge_live_running_valid",
                "availability_bridge_live_offline_arm",
                "availability_bridge_live_online",
                "availability_bridge_retained_online",
                "bridge_status_seq_six_after_offline",
            ],
        )
        for step in scenario["steps"][2:4]:
            self.assertEqual(step["expect"]["session_change_arm"], "offline")
            self.assertTrue(step["expect"]["current_tuple_terminal"])
            self.assertFalse(step["expect"]["bridge_ready"])
        self.assertEqual(
            scenario["steps"][-1]["expect"]["last_outcome"],
            "reject_terminal_tuple",
        )

        retired = scenarios[
            "retired_session_survives_online_after_new_session"
        ]
        self.assertEqual(
            [step["case_id"] for step in retired["steps"]],
            [
                "bridge_live_running_valid",
                "availability_bridge_live_offline_arm",
                "bridge_new_session_b",
                "availability_bridge_live_offline_arm",
                "availability_bridge_live_online",
                "availability_bridge_retained_online",
                "bridge_late_retired_session_a",
            ],
        )
        for step in retired["steps"][3:]:
            self.assertEqual(step["expect"]["active_tuple"], "B/1")
            self.assertEqual(step["expect"]["retired_sessions"], ["A"])
            self.assertEqual(
                step["expect"]["session_change_arm"],
                "offline",
            )
            self.assertTrue(step["expect"]["current_tuple_terminal"])
            self.assertFalse(step["expect"]["bridge_ready"])
        self.assertEqual(
            retired["steps"][-1]["expect"]["last_outcome"],
            "reject_retired_session",
        )

    def test_new_process_startup_covers_offline_and_deadline_arms(self):
        scenarios = {
            scenario["id"]: scenario
            for scenario in self.fixtures["scenarios"]
        }
        for scenario_id in (
            "new_process_startup_after_offline",
            "new_process_startup_after_deadline",
        ):
            with self.subTest(scenario=scenario_id):
                scenario = scenarios[scenario_id]
                self.assertEqual(
                    [
                        step["case_id"]
                        for step in scenario["steps"][:5]
                    ],
                    [
                        "bridge_live_running_valid",
                        "link_live_healthy_valid",
                        "application_live_observed_valid",
                        "temperature_live_valid",
                        "event_live_valid",
                    ],
                )
                primed = scenario["steps"][4]["expect"]
                self.assertTrue(primed["bridge_ready"])
                self.assertTrue(primed["link_ready"])
                self.assertTrue(primed["application_ready"])
                self.assertTrue(primed["temperature_ready"])
                self.assertEqual(
                    primed["application_identity"],
                    "1.4.122/d5b41de",
                )
                self.assertEqual(primed["diagnostic_event_count"], 1)
                start, sync, running = scenario["steps"][-3:]
                self.assertEqual(
                    [
                        start["case_id"],
                        sync["case_id"],
                        running["case_id"],
                    ],
                    [
                        "bridge_new_session_b_starting",
                        "link_new_session_b_synchronizing",
                        "bridge_new_session_b",
                    ],
                )
                self.assertEqual(start["expect"]["active_tuple"], "B/1")
                self.assertEqual(start["expect"]["retired_sessions"], ["A"])
                self.assertFalse(start["expect"]["bridge_ready"])
                for field in (
                    "session_frame_high_water",
                    "crc_error_high_water",
                    "shape_error_high_water",
                    "temperature_frame_high_water",
                    "link_frame_high_water",
                    "application_frame_high_water",
                    "temperature_payload_frame_high_water",
                    "diagnostic_event_frame_high_water",
                    "link_status_seq",
                    "application_status_seq",
                    "application_identity",
                ):
                    self.assertIsNone(start["expect"][field], field)
                for field in (
                    "link_refreshes",
                    "application_refreshes",
                    "temperature_refreshes",
                    "diagnostic_event_count",
                ):
                    self.assertEqual(start["expect"][field], 0, field)
                self.assertEqual(
                    start["expect"]["diagnostic_event_ids"],
                    [],
                )
                self.assertFalse(sync["expect"]["bridge_ready"])
                self.assertTrue(running["expect"]["bridge_ready"])

    def test_bridge_fault_clears_primed_dependent_readiness(self):
        scenario = next(
            scenario
            for scenario in self.fixtures["scenarios"]
            if scenario["id"] == "valid_bridge_starting_and_fault_states"
        )
        before_fault = scenario["steps"][-2]["expect"]
        fault = scenario["steps"][-1]["expect"]
        self.assertTrue(before_fault["bridge_ready"])
        self.assertTrue(before_fault["link_ready"])
        self.assertTrue(before_fault["application_ready"])
        self.assertTrue(before_fault["temperature_ready"])
        self.assertFalse(fault["bridge_ready"])
        self.assertFalse(fault["link_ready"])
        self.assertFalse(fault["application_ready"])
        self.assertFalse(fault["temperature_ready"])

    def test_diagnostic_event_dedup_and_rejection_counts_are_explicit(self):
        original = self.cases_by_id["event_live_valid"]
        duplicate = self.cases_by_id["event_live_valid_duplicate"]
        conflict = self.cases_by_id["event_live_valid_conflict"]
        original_raw = _materialize_case(original)
        duplicate_raw = _materialize_case(duplicate)
        conflict_raw = _materialize_case(conflict)
        self.assertEqual(original_raw, duplicate_raw)
        self.assertNotEqual(original_raw, conflict_raw)
        original_value = _strict_wire_json(
            original_raw,
            self.fixtures["limits"],
        )
        conflict_value = _strict_wire_json(
            conflict_raw,
            self.fixtures["limits"],
        )
        self.assertEqual(
            original_value["event_id"],
            conflict_value["event_id"],
        )
        identity_mismatch = _strict_wire_json(
            _materialize_case(
                self.cases_by_id["event_identity_mismatch"]
            ),
            self.fixtures["limits"],
        )
        self.assertNotEqual(
            identity_mismatch["session_id"],
            original_value["session_id"],
        )
        self.assertGreater(identity_mismatch["frame_seq"], 120)

        scenarios = {
            scenario["id"]: scenario
            for scenario in self.fixtures["scenarios"]
        }
        dedup = scenarios["diagnostic_event_duplicate_conflict"]["steps"]
        self.assertNotIn("invalid_message_count", dedup[2]["expect"])
        self.assertEqual(dedup[2]["expect"]["diagnostic_event_count"], 1)
        self.assertEqual(dedup[3]["expect"]["invalid_message_count"], 1)
        self.assertEqual(dedup[3]["expect"]["diagnostic_event_count"], 1)
        self.assertEqual(dedup[4]["case_id"], "event_live_valid")
        self.assertEqual(
            dedup[4]["expect"]["last_outcome"],
            "ignore_event_duplicate",
        )
        self.assertEqual(dedup[4]["expect"]["invalid_message_count"], 1)
        self.assertEqual(dedup[4]["expect"]["diagnostic_event_count"], 1)

        rejected = scenarios[
            "diagnostic_event_rejections_are_counted"
        ]["steps"]
        self.assertEqual(rejected[1]["case_id"], "event_live_valid")
        self.assertEqual(rejected[1]["expect"]["diagnostic_event_count"], 1)
        self.assertEqual(rejected[2]["expect"]["invalid_message_count"], 1)
        self.assertEqual(rejected[3]["expect"]["invalid_message_count"], 2)
        for step in rejected[2:]:
            self.assertEqual(step["expect"]["diagnostic_event_count"], 1)
            self.assertEqual(
                step["expect"]["diagnostic_event_ids"],
                [
                    "0123456789abcdef0123456789abcdef:"
                    "123:fdc1004_config_write_failed"
                ],
            )

    def test_failed_unload_cannot_reacquire_without_process_restart(self):
        oracle = _ReferenceMqttLifecycle()
        oracle.apply_action({"action": "pod_setup"})
        oracle.apply_action({"action": "mqtt_unload_in_progress"})
        oracle.apply_action({"action": "mqtt_unload_failed"})
        with self.assertRaisesRegex(
            ValueError,
            "FAILED_UNLOAD cannot recover in-process",
        ):
            oracle.apply_action(
                {
                    "action": "mqtt_loaded",
                    "mqtt_client_id": "C2",
                }
            )

    def test_omitted_changed_scenario_field_is_rejected(self):
        before = _ReferenceCoordinator(
            self.fixtures["session_aliases"]
        ).snapshot()
        actual = dict(before)
        actual["session_frame_high_water"] = 200
        actual["last_outcome"] = "bridge_deadline_armed"
        expected = {
            "active_tuple": None,
            "bridge_ready": False,
            "link_ready": False,
            "application_ready": False,
            "temperature_ready": False,
            "session_change_arm": "none",
            "current_tuple_terminal": False,
            "retired_sessions": [],
            "last_outcome": "bridge_deadline_armed",
        }
        with self.assertRaisesRegex(
            AssertionError,
            "changed field omitted",
        ):
            self._assert_expected_transition(
                "coordinator",
                None,
                "bridge_deadline_expired",
                before,
                actual,
                expected,
            )

    def _execute_retired_session_cap_scenario(self, scenario):
        self.assertEqual(
            scenario["retired_limit"],
            MAX_RETIRED_SESSIONS,
        )
        start = scenario["generated_counter_start"]
        count = scenario["generated_count"]
        overflow_counter = scenario["overflow_counter"]
        self.assertEqual(count, MAX_RETIRED_SESSIONS + 1)
        self.assertEqual(
            overflow_counter,
            start + MAX_RETIRED_SESSIONS,
        )

        alias_width = scenario["generated_alias_decimal_width"]
        session_width = scenario["generated_session_id_hex_width"]
        prefix = scenario["generated_alias_prefix"]
        aliases = dict(self.fixtures["session_aliases"])
        generated = []
        for counter in range(start, start + count):
            alias = "{}{:0{}d}".format(prefix, counter, alias_width)
            session_id = "{:0{}x}".format(counter, session_width)
            self.assertEqual(len(session_id), session_width)
            self.assertNotIn(alias, aliases)
            self.assertNotIn(session_id, aliases.values())
            aliases[alias] = session_id
            generated.append((counter, alias, session_id))

        oracle = _ReferenceCoordinator(aliases)
        self.assertEqual(
            oracle.snapshot(),
            self.fixtures["initial_states"][scenario["initial_state"]],
        )

        prime = self.cases_by_id[scenario["prime_case_id"]]
        self.assertEqual(
            oracle.consume_wire_case(
                prime,
                _materialize_case(prime),
                self.fixtures["limits"],
            ),
            prime["ha_effect"],
        )
        self.assertEqual(oracle.snapshot()["active_tuple"], "A/1")

        base = self.cases_by_id[
            scenario["foreign_bridge_base_case_id"]
        ]
        base_raw = _materialize_case(base)
        base_session = self.fixtures["session_aliases"][
            scenario["foreign_base_alias"]
        ].encode("ascii")
        self.assertEqual(base_raw.count(base_session), 1)

        for index, (counter, alias, session_id) in enumerate(
            generated,
            start=1,
        ):
            raw = base_raw.replace(base_session, session_id.encode("ascii"))
            effect = oracle.consume_wire_case(
                base,
                raw,
                self.fixtures["limits"],
            )
            snapshot = oracle.snapshot()
            if counter < overflow_counter:
                self.assertEqual(effect, "invalidate_bridge")
                self.assertFalse(snapshot["retired_session_overflow"])
                self.assertEqual(len(snapshot["retired_sessions"]), index)
                self.assertIn(alias, snapshot["retired_sessions"])
                self.assertEqual(
                    snapshot["last_outcome"],
                    "reject_and_retire_unarmed_foreign_session",
                )
            else:
                self.assertEqual(
                    effect,
                    "fail_closed_retired_session_overflow",
                )
                self.assertTrue(snapshot["retired_session_overflow"])
                self.assertEqual(
                    len(snapshot["retired_sessions"]),
                    MAX_RETIRED_SESSIONS,
                )
                self.assertNotIn(alias, snapshot["retired_sessions"])
                self.assertEqual(
                    snapshot["last_outcome"],
                    "reject_retired_session_overflow",
                )

        probe = self.cases_by_id[
            scenario["post_overflow_probe_case_id"]
        ]
        self.assertEqual(
            oracle.consume_wire_case(
                probe,
                _materialize_case(probe),
                self.fixtures["limits"],
            ),
            "fail_closed_retired_session_overflow",
        )
        self.assertEqual(oracle.snapshot(), scenario["expected_final"])

    def test_ordered_scenarios_are_executed_by_reference_oracles(self):
        scenarios = self.fixtures["scenarios"]
        scenario_ids = [scenario["id"] for scenario in scenarios]
        self.assertEqual(len(scenario_ids), len(set(scenario_ids)))
        self.assertEqual(
            set(scenario_ids),
            {
                "tuple_a_to_b_to_late_a",
                "same_session_high_water_survives_connection_advance",
                "offline_terminalizes_tuple_then_higher_connection_recovers",
                "deadline_recovery_disarms_delayed_session",
                "stopping_retires_entire_session",
                "bridge_status_duplicate_conflict_and_regression",
                "link_status_duplicate_conflict_and_regression",
                "application_status_duplicate_conflict_and_regression",
                "bridge_counter_high_water_survives_connection_candidate",
                "link_counter_high_water_survives_connection_advance",
                "link_frame_regression_invalidates",
                "application_frame_regression_invalidates",
                "temperature_frame_high_water_blocks_connection_rollback",
                "event_frame_high_water_blocks_connection_rollback",
                "mqtt_reload_then_pod_unload_and_retry",
                "mqtt_unload_failure_requires_process_restart",
                "detach_cleanup_failure_requires_restart",
                "pod_unload_cancels_scheduled_reacquisition",
                "mqtt_unload_during_partial_reacquisition",
                "reacquisition_failure_rolls_back",
                "retained_positive_chain_never_arms",
                "temperature_quality_is_load_bearing",
                "malformed_and_negative_inputs_invalidate_current_state",
                "connection_listener_detach_failure_requires_restart",
                "bridge_online_after_offline_cannot_rearm",
                "retired_session_survives_online_after_new_session",
                "new_process_startup_after_offline",
                "new_process_startup_after_deadline",
                "same_session_reconnect_startup_sequence",
                "valid_bridge_starting_and_fault_states",
                "valid_link_synchronizing_stale_and_fault_states",
                "temperature_sequence_conflict_and_regression_are_counted",
                "live_online_availability_never_arms",
                "retained_malformed_validates_before_suppression",
                "diagnostic_event_duplicate_conflict",
                "diagnostic_event_rejections_are_counted",
                "terminal_tuple_rejects_delayed_link_without_advancing_trackers",
                "link_active_cutoff_mismatch_is_counted_and_classified",
                "application_frame_at_cutoff_is_counted",
                "temperature_frame_at_cutoff_is_counted",
                "healthy_link_before_running_remains_nonready",
                "retired_session_cap_fails_closed",
                "pod_unload_preserves_subscription_orphan_restart_latch",
                "pod_unload_preserves_connection_listener_orphan_restart_latch",
            },
        )

        for scenario in scenarios:
            with self.subTest(scenario=scenario["id"]):
                self.assertIn(
                    scenario["initial_state"],
                    self.fixtures["initial_states"],
                )
                if scenario["model"] == "coordinator_retirement_cap":
                    self._execute_retired_session_cap_scenario(scenario)
                    continue
                if scenario["model"] == "coordinator":
                    oracle = _ReferenceCoordinator(
                        self.fixtures["session_aliases"]
                    )
                elif scenario["model"] == "mqtt_lifecycle":
                    oracle = _ReferenceMqttLifecycle()
                else:
                    self.fail("unknown scenario model")

                initial = self.fixtures["initial_states"][
                    scenario["initial_state"]
                ]
                self.assertEqual(oracle.snapshot(), initial)

                for index, step in enumerate(scenario["steps"]):
                    with self.subTest(step=index):
                        before = oracle.snapshot()
                        case_topic = None
                        self.assertEqual(
                            int("case_id" in step) + int("action" in step),
                            1,
                        )
                        if "case_id" in step:
                            case = self.cases_by_id[step["case_id"]]
                            case_topic = case["topic_suffix"]
                            raw = _materialize_case(case)
                            actual_ha_effect = oracle.consume_wire_case(
                                case,
                                raw,
                                self.fixtures["limits"],
                            )
                            self.assertEqual(
                                actual_ha_effect,
                                step.get("ha_effect", case["ha_effect"]),
                                "declared HA effect mismatch for {}".format(
                                    case["id"]
                                ),
                            )
                        elif scenario["model"] == "coordinator":
                            oracle.apply_action(step["action"])
                        else:
                            oracle.apply_action(step)
                        self._assert_expected_transition(
                            scenario["model"],
                            case_topic,
                            step.get("action"),
                            before,
                            oracle.snapshot(),
                            step["expect"],
                        )

    def _assert_expected_transition(
        self,
        model,
        case_topic,
        action,
        before,
        actual,
        expected,
    ):
        requirements = self.fixtures["scenario_expectation_requirements"]
        if model == "mqtt_lifecycle":
            required = set(requirements["mqtt_lifecycle"])
        else:
            required = set(requirements["coordinator_common"])
            if case_topic is not None:
                required.update(
                    requirements["coordinator_case_topic"][case_topic]
                )
            else:
                required.update(requirements["coordinator_action"][action])
        self.assertTrue(
            required.issubset(expected),
            "scenario expectation omits required fields: {}".format(
                sorted(required - set(expected))
            ),
        )
        declared = dict(expected)
        if model == "coordinator":
            outcome = expected["last_outcome"]
            invariant = self.fixtures[
                "coordinator_outcome_invariants"
            ].get(outcome, {})
            for field, value in invariant.items():
                if field in declared:
                    self.assertEqual(declared[field], value, field)
                else:
                    declared[field] = value
        for field, value in declared.items():
            self.assertIn(field, actual)
            self.assertEqual(actual[field], value, field)
        for field in actual.keys() - declared.keys():
            self.assertEqual(
                actual[field],
                before[field],
                "changed field omitted from scenario expectation: {}".format(
                    field
                ),
            )

    def test_duplicate_status_fixtures_are_byte_identical(self):
        pairs = (
            ("bridge_status_seq_three", "bridge_status_seq_three_duplicate"),
            ("link_status_seq_three", "link_status_seq_three_duplicate"),
            (
                "application_status_seq_two",
                "application_status_seq_two_duplicate",
            ),
        )
        for original, duplicate in pairs:
            with self.subTest(topic=original):
                self.assertEqual(
                    _materialize_case(self.cases_by_id[original]),
                    _materialize_case(self.cases_by_id[duplicate]),
                )

    def test_conflicting_status_fixtures_share_sequence_but_not_bytes(self):
        triples = (
            (
                "bridge_status_seq_three",
                "bridge_status_seq_three_conflict",
            ),
            (
                "link_status_seq_three",
                "link_status_seq_three_conflict",
            ),
            (
                "application_status_seq_two",
                "application_status_seq_two_conflict",
            ),
        )
        for original_id, conflict_id in triples:
            with self.subTest(case=conflict_id):
                original_raw = _materialize_case(
                    self.cases_by_id[original_id]
                )
                conflict_raw = _materialize_case(
                    self.cases_by_id[conflict_id]
                )
                self.assertNotEqual(original_raw, conflict_raw)
                original = _strict_wire_json(
                    original_raw,
                    self.fixtures["limits"],
                )
                conflict = _strict_wire_json(
                    conflict_raw,
                    self.fixtures["limits"],
                )
                self.assertEqual(
                    original["status_seq"],
                    conflict["status_seq"],
                )

    def test_retain_policy_overrides_are_only_negative_tests(self):
        overrides = [
            case
            for case in self.fixtures["cases"]
            if "producer_publish_result" in case
        ]
        self.assertEqual(len(overrides), 5)
        for case in overrides:
            self.assertTrue(case["retain"])
            self.assertEqual(case["contract_result"], "accept")
            self.assertEqual(case["producer_publish_result"], "reject")
            self.assertEqual(case["ha_effect"], "ignore_positive")

    def test_contract_requires_raw_subscriptions_and_nonrestoring_entities(self):
        self.assertIn("encoding=None", self.contract_text)
        self.assertIn('"dependencies": ["mqtt"]', self.contract_text)
        self.assertIn("must not use or inherit `EventEntity`", self.contract_text)
        self.assertIn(
            "`last_fresh_message_received_at`",
            self.contract_text,
        )

    def test_contract_requires_transactional_setup_and_rollback(self):
        for phrase in (
            "Setup is transactional.",
            "cleanup stack",
            "invoke every acquired cleanup in reverse order",
            "Tests must inject a failure after",
            "every acquisition and forwarding boundary",
            "async_on_state_change",
            "UNLOAD_IN_PROGRESS",
            "subscriptions_to_restore",
            "FAILED_UNLOAD",
            "detach before HA takes that snapshot",
        ):
            self.assertIn(phrase, self.contract_text)

    def test_status_cadence_uses_socket_handoff_not_puback_completion(self):
        normalized = " ".join(self.contract_text.split())
        for phrase in (
            "completion of the socket `send`/`sendall` handoff",
            "It does not mean the later `PUBACK`",
            "must not start the cadence clock before the packet",
            "bounds each MQTT `PUBLISH` socket handoff to 0.5 seconds",
            "anchors the independent 3.5-second `PUBACK` deadline",
            "passes that same timestamp to the coordinator",
            "After 4.5 seconds from the preceding link handoff",
            "link heartbeat is released at 8.5 seconds",
            "condition wait is bounded by the earliest status-release",
            "earliest-deadline-first service",
            "Replacing an unsent status payload must not move its service "
            "deadline",
            "released 12 seconds after their preceding handoff",
            "link `synchronizing` publication is intentionally the final "
            "preamble item",
            "anchors the first post-cutoff "
            "`bridge running -> link healthy` chain",
            "derived 4.5-second lower-priority admission interval",
            "another non-running link `synchronizing` cadence barrier",
            "maximum accepted handoff gap "
            "from that barrier is eight seconds",
            "atomically discards any unsent "
            "link-online, temperature-online, or numeric-temperature slots",
            "fixed preamble already received PUBACKs for retained link and "
            "temperature `offline`",
            "protected tail suppresses keepalive `PINGREQ`",
        ):
            self.assertIn(phrase, normalized)

    def test_contract_names_executable_consumer_safety_boundaries(self):
        for phrase in (
            "inspect the real `ReceiveMessage.retain` flag",
            "The two detach-failure continuations are distinct",
            "`link state == \"healthy\"` and "
            "`temperature_quality == \"valid\"` are separate",
            "The fixture currently contains `100` exact cases, `44` ordered "
            "scenarios",
            "firmware-side verifier sends exact fixture bytes",
            "pre-validating only accepted cases",
        ):
            self.assertIn(phrase, self.contract_text)

    def test_fixture_has_no_secret_or_private_address_material(self):
        text = self.fixture_bytes.decode("utf-8")
        for forbidden in (
            "BEGIN OPENSSH",
            "ssh-ed25519 AAAA",
            '"password"',
            '"username"',
            "broker_host",
            "192.168.",
            "10.0.",
            "172.16.",
        ):
            self.assertNotIn(forbidden, text)
        self.assertIsNone(
            re.search(r"\b[0-9a-f]{12}\b", text, re.IGNORECASE),
            "fixture must not contain a MAC-like 12-hex identifier",
        )


if __name__ == "__main__":
    unittest.main()
