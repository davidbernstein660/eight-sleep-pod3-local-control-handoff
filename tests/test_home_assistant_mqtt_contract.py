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
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self.retired_sessions = set()
        self.session_frame_high_water = None
        self.session_cutoff_high_water = None
        self.session_uptime_high_water = None
        self._broker_fault_high_water = None
        self._event_drop_high_water = None
        self._crc_error_high_water = None
        self._shape_error_high_water = None
        self._temperature_frame_high_water = None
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
        }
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

    def _invalidate_link(self):
        self.link_ready = False
        self.temperature_ready = False

    def _clear_connection_state(self):
        self.bridge_ready = False
        self.link_ready = False
        self.application_ready = False
        self.temperature_ready = False
        for topic in self._status_seq:
            self._status_seq[topic] = None
            self._status_raw[topic] = None
            self._refreshes[topic] = 0

    def _clear_session_state(self):
        self.session_frame_high_water = None
        self.session_cutoff_high_water = None
        self.session_uptime_high_water = None
        self._broker_fault_high_water = None
        self._event_drop_high_water = None
        self._crc_error_high_water = None
        self._shape_error_high_water = None
        self._temperature_frame_high_water = None
        self._bridge_version = None
        self.application_identity = None

    @staticmethod
    def _nondecreasing(value, high_water):
        return high_water is None or value >= high_water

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
                self._invalidate_bridge()
                self.last_outcome = "reject_bridge_session_regression"
                return

        self.active_cutoff = value["mqtt_cutoff_frame_seq"]
        self._update_bridge_high_water(value)
        self._refreshes["bridge"] += 1

        if value["state"] == "stopping":
            self.retired_sessions.add(self._alias(self.active_session))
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
        if self.active_session is not None:
            self.retired_sessions.add(self._alias(self.active_session))
        self._clear_connection_state()
        self._clear_session_state()
        self.active_session = value["session_id"]
        self.active_connection = value["mqtt_connection_seq"]
        self.active_cutoff = value["mqtt_cutoff_frame_seq"]
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self._accept_bridge(value, raw, new_connection=True)
        self.last_outcome = (
            "adopt_initial_session" if initial else "adopt_new_session"
        )

    def _apply_bridge(self, value, raw):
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
                self.retired_sessions.add(alias)
                self._invalidate_bridge()
                self.last_outcome = (
                    "reject_and_retire_unarmed_foreign_session"
                )
            return

        connection = value["mqtt_connection_seq"]
        if connection < self.active_connection:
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
            self._invalidate_bridge()
            self.last_outcome = "reject_connection_high_water_regression"
            return

        self._clear_connection_state()
        self.active_connection = connection
        self.active_cutoff = value["mqtt_cutoff_frame_seq"]
        self.session_change_arm = "none"
        self.current_tuple_terminal = False
        self._accept_bridge(value, raw, new_connection=True)
        self.last_outcome = "advance_same_session_connection"

    def _identity_matches_active(self, value):
        return (
            self.active_session is not None
            and value["session_id"] == self.active_session
            and value["mqtt_connection_seq"] == self.active_connection
            and not self.current_tuple_terminal
        )

    def _apply_link(self, value, raw):
        if not self._identity_matches_active(value) or not self.bridge_ready:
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
            or (
                value["temperature_frame_seq"] is not None
                and not self._nondecreasing(
                    value["temperature_frame_seq"],
                    self._temperature_frame_high_water,
                )
            )
        ):
            self._invalidate_link()
            self.last_outcome = "reject_link_session_regression"
            return

        self._crc_error_high_water = value["crc_error_total"]
        self._shape_error_high_water = value["shape_error_total"]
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
        self.link_ready = value["state"] == "healthy"
        if not self.link_ready:
            self.temperature_ready = False
        self.last_outcome = "accept_link"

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
            self.application_ready = False
            self.last_outcome = (
                "reject_session_application_identity_change"
            )
            return

        if value["frame_seq"] <= self.active_cutoff:
            self.application_ready = False
            self.last_outcome = "reject_application_before_cutoff"
            return

        if self.application_identity is None:
            self.application_identity = identity
        self.session_frame_high_water = (
            value["frame_seq"]
            if self.session_frame_high_water is None
            else max(self.session_frame_high_water, value["frame_seq"])
        )
        self._refreshes["application"] += 1
        self.application_ready = True
        self.last_outcome = "accept_application"

    def apply_case(self, case, raw, value):
        topic = case["topic_suffix"]
        if topic == "availability/bridge":
            text = raw.decode("utf-8")
            if text != "offline":
                raise ValueError("scenario bridge availability must be offline")
            self._invalidate_bridge()
            if self.active_session is not None:
                self.current_tuple_terminal = True
                self.session_change_arm = "offline"
            self.last_outcome = "bridge_offline_terminalized_tuple"
            return
        if topic == "status/bridge":
            self._apply_bridge(value, raw)
            return
        if topic == "status/link":
            self._apply_link(value, raw)
            return
        if topic == "status/application":
            self._apply_application(value, raw)
            return
        raise ValueError("unsupported coordinator scenario topic")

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
            "session_frame_high_water": self.session_frame_high_water,
            "session_cutoff_high_water": self.session_cutoff_high_water,
            "session_uptime_high_water": self.session_uptime_high_water,
            "broker_fault_high_water": self._broker_fault_high_water,
            "event_drop_high_water": self._event_drop_high_water,
            "crc_error_high_water": self._crc_error_high_water,
            "shape_error_high_water": self._shape_error_high_water,
            "bridge_status_seq": self._status_seq["bridge"],
            "link_status_seq": self._status_seq["link"],
            "application_status_seq": self._status_seq["application"],
            "bridge_refreshes": self._refreshes["bridge"],
            "link_refreshes": self._refreshes["link"],
            "application_refreshes": self._refreshes["application"],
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
        self.last_outcome = "initial"

    def apply_action(self, step):
        action = step["action"]
        if action == "pod_setup":
            if self.coordinator_count or self.pod_lifecycle != "not_loaded":
                raise ValueError("duplicate Pod coordinator")
            if self.mqtt_entry_state != "loaded":
                raise ValueError("Pod setup requires loaded MQTT")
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
            self.mqtt_connection_listener_count = 0
            self.current_client_subscription_count = 0
            self.pod_subscriptions_to_restore_count = 0
            self.entities_available = False
            self.last_outcome = "detached_before_mqtt_snapshot"
            return
        if action == "mqtt_unload_failed":
            if self.current_client_subscription_count:
                raise ValueError("failed unload retained Pod subscriptions")
            self.mqtt_entry_state = "failed_unload"
            self.pod_lifecycle = "waiting_mqtt"
            self.entities_available = False
            self.last_outcome = "mqtt_failed_unload_stays_detached"
            return
        if action == "mqtt_loaded":
            if self.current_client_subscription_count:
                raise ValueError("reacquire would duplicate subscriptions")
            self.mqtt_entry_state = "loaded"
            self.mqtt_client_id = step["mqtt_client_id"]
            self.pod_lifecycle = "running"
            self.mqtt_connection_listener_count = 1
            self.current_client_subscription_count = 8
            self.entities_available = False
            self.last_outcome = "mqtt_client_reacquired"
            return
        if action == "pod_unload":
            self.pod_lifecycle = "not_loaded"
            self.mqtt_state_listener_count = 0
            self.mqtt_connection_listener_count = 0
            self.current_client_subscription_count = 0
            self.coordinator_count = 0
            self.entities_available = False
            self.last_outcome = "pod_unloaded_without_residue"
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
            "0.1.0-draft.5",
        )
        self.assertEqual(self.fixtures["wire_schema"], WIRE_SCHEMA)
        self.assertEqual(
            self.fixtures["fixture_format"],
            "pod3.telemetry.golden.v3",
        )
        self.assertIn(
            "document_contract_version: 0.1.0-draft.5",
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
        self.assertGreaterEqual(len(ids), 65)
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
        }
        self.assertTrue(required.issubset(self.cases_by_id))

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
                "mqtt_reload_then_pod_unload_and_retry",
                "mqtt_unload_failure_then_recovery",
            },
        )

        for scenario in scenarios:
            with self.subTest(scenario=scenario["id"]):
                self.assertIn(
                    scenario["initial_state"],
                    self.fixtures["initial_states"],
                )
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
                self._assert_expected_snapshot(oracle.snapshot(), initial)

                for index, step in enumerate(scenario["steps"]):
                    with self.subTest(step=index):
                        self.assertEqual(
                            int("case_id" in step) + int("action" in step),
                            1,
                        )
                        if "case_id" in step:
                            case = self.cases_by_id[step["case_id"]]
                            raw = _materialize_case(case)
                            _validate_case_contract(
                                case,
                                raw,
                                self.fixtures["limits"],
                            )
                            value = (
                                None
                                if case["topic_suffix"]
                                in AVAILABILITY_TOPICS
                                else _strict_wire_json(
                                    raw,
                                    self.fixtures["limits"],
                                )
                            )
                            oracle.apply_case(case, raw, value)
                        elif scenario["model"] == "coordinator":
                            oracle.apply_action(step["action"])
                        else:
                            oracle.apply_action(step)
                        self._assert_expected_snapshot(
                            oracle.snapshot(),
                            step["expect"],
                        )

    def _assert_expected_snapshot(self, actual, expected):
        for field, value in expected.items():
            self.assertIn(field, actual)
            self.assertEqual(actual[field], value, field)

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
        self.assertEqual(len(overrides), 4)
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
