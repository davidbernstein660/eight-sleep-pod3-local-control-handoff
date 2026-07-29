#!/usr/bin/env python3
"""Dependency-free core for the Pod 3 telemetry-only bridge.

This module contains only receive-side Frozen framing, conservative payload
interpretation, ephemeral state, and MQTT payload construction.  It does not
open a UART, create a socket, read deployment credentials, publish MQTT, or
contain any actuation primitive.

The live temperature plausibility envelope remains a review gate.  The
default policy therefore never labels a nonzero numeric sample ``valid``.
"""

import binascii
import json
import os
import re
import time
from typing import Dict, List, Optional, Sequence, Tuple


WIRE_SCHEMA = "pod3.telemetry.v1"
BRIDGE_VERSION = "pod3-telemetry-bridge-core-v1"
UINT64_MAX = (1 << 64) - 1

MAX_INITIAL_FRAGMENT_BYTES = 258
MAX_FRAME_BYTES = 259
MAX_LOCK_SEARCH_BYTES = (
    MAX_INITIAL_FRAGMENT_BYTES + (2 * MAX_FRAME_BYTES)
)
MAX_FEED_CHUNK_BYTES = 4096
MAX_STREAM_BUFFER_BYTES = (
    (MAX_LOCK_SEARCH_BYTES - 1) + MAX_FEED_CHUNK_BYTES
)
MAX_APPLICATION_IDENTITY_BYTES = 64

APPLICATION_PAYLOAD_LENGTHS = {
    0x41: 9,
    0x53: 9,
    0x54: 22,
    0x55: 46,
}

NODE_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
VERSION_DIAGNOSTIC_PATTERN = re.compile(
    rb"^FW: Firmware initialized v"
    rb"((?=[0-9.]{1,64}$)[0-9]+\.[0-9]+\.[0-9]+)$"
)
# The retained Frozen firmware evidence contains ``FW: d5b41de*``.  Preserve
# the optional marker as opaque build identity; do not strip it or infer its
# semantics.  No other suffix is accepted.
BUILD_DIAGNOSTIC_PATTERN = re.compile(rb"^FW: ([0-9a-f]{7,40}\*?)$")
APPLICATION_VERSION_PATTERN = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
APPLICATION_BUILD_PATTERN = re.compile(r"^[0-9a-f]{7,40}\*?$")

DIAGNOSTIC_EVENT_TYPES = {
    b"FW: [fdc1004] failed to write config": (
        "fdc1004_config_write_failed"
    ),
    b"FW: [capwater] sensor unavailable": "capwater_unavailable",
    b"FW: [flowrate] sensor unavailable": "flowrate_unavailable",
    b"FW: tec[right] locked (pump)": "tec_right_locked_pump",
}

# This is a proposal for focused review, not an approved live policy.  It
# reuses the existing project's broad 0..125 C sensor-domain bound, excludes
# the known all-zero startup sentinel, and is deliberately distinct from any
# future control/setpoint range.
PROPOSED_TEMPERATURE_MIN_CENTIDEGREES = 1
PROPOSED_TEMPERATURE_MAX_CENTIDEGREES = 12500
TEMPERATURE_ENVELOPE_APPROVED = False


class TelemetryCoreError(RuntimeError):
    """A fail-closed telemetry-core error."""


class SynchronizationError(TelemetryCoreError):
    """Two-frame synchronization was not established within its bound."""


class FrameCrcError(TelemetryCoreError):
    """A complete post-lock frame failed CRC validation."""


class FrameShapeError(TelemetryCoreError):
    """A post-lock frame or known application payload has invalid shape."""


class CounterExhausted(TelemetryCoreError):
    """A monotonic wire counter cannot advance without wrapping."""


class TemperaturePolicy:
    """Explicit policy controlling whether numeric samples can be valid."""

    __slots__ = ("approved", "minimum_centidegrees", "maximum_centidegrees")

    def __init__(
        self,
        approved: bool = TEMPERATURE_ENVELOPE_APPROVED,
        minimum_centidegrees: int = PROPOSED_TEMPERATURE_MIN_CENTIDEGREES,
        maximum_centidegrees: int = PROPOSED_TEMPERATURE_MAX_CENTIDEGREES,
    ):
        if type(approved) is not bool:
            raise ValueError("temperature approval must be Boolean")
        if (
            type(minimum_centidegrees) is not int
            or type(maximum_centidegrees) is not int
            or minimum_centidegrees < 1
            or maximum_centidegrees > 65535
            or minimum_centidegrees > maximum_centidegrees
        ):
            raise ValueError("temperature envelope is invalid")
        self.approved = approved
        self.minimum_centidegrees = minimum_centidegrees
        self.maximum_centidegrees = maximum_centidegrees

    def classify(self, values: Sequence[int]) -> str:
        if len(values) != 3 or any(type(value) is not int for value in values):
            raise ValueError("temperature values must be three integers")
        if tuple(values) == (0, 0, 0):
            return "settling"
        if not self.approved:
            return "unavailable"
        if all(
            self.minimum_centidegrees
            <= value
            <= self.maximum_centidegrees
            for value in values
        ):
            return "valid"
        return "unavailable"


class FrameResult:
    """One accepted Frozen payload and its bridge-generated sequence."""

    __slots__ = ("frame_seq", "payload")

    def __init__(self, frame_seq: int, payload: bytes):
        self.frame_seq = frame_seq
        self.payload = payload


class DecodedObservation:
    """Sanitized interpretation of one accepted application payload."""

    __slots__ = ("frame_seq", "kind", "fields")

    def __init__(self, frame_seq: int, kind: str, fields: Dict):
        self.frame_seq = frame_seq
        self.kind = kind
        self.fields = fields


def _increment_uint64(value: int, label: str) -> int:
    if type(value) is not int or not 0 <= value <= UINT64_MAX:
        raise ValueError("{} is not uint64".format(label))
    if value == UINT64_MAX:
        raise CounterExhausted("{} would wrap".format(label))
    return value + 1


def _saturating_increment(value: int) -> int:
    if type(value) is not int or not 0 <= value <= UINT64_MAX:
        raise ValueError("saturating counter is not uint64")
    return min(UINT64_MAX, value + 1)


def _validate_application_identity(value, label: str) -> str:
    if not isinstance(value, str):
        raise FrameShapeError("application {} is not text".format(label))
    try:
        encoded = value.encode("ascii", errors="strict")
    except UnicodeEncodeError as exc:
        raise FrameShapeError(
            "application {} is not printable ASCII".format(label)
        ) from exc
    if not 1 <= len(encoded) <= MAX_APPLICATION_IDENTITY_BYTES:
        raise FrameShapeError(
            "application {} length is outside contract".format(label)
        )
    pattern = {
        "version": APPLICATION_VERSION_PATTERN,
        "build": APPLICATION_BUILD_PATTERN,
    }.get(label)
    if pattern is None or pattern.fullmatch(value) is None:
        raise FrameShapeError(
            "application {} format is outside contract".format(label)
        )
    return value


def _frame_candidate(raw: bytes, offset: int):
    """Return ``incomplete``, ``invalid``, or a valid payload/end tuple."""
    if offset >= len(raw):
        return "incomplete", None, None
    if raw[offset] != 0x7E:
        return "invalid", None, None
    if len(raw) - offset < 2:
        return "incomplete", None, None
    frame_end = offset + raw[offset + 1] + 4
    if frame_end > len(raw):
        return "incomplete", None, None
    payload = raw[offset + 2 : frame_end - 2]
    observed_crc = int.from_bytes(raw[frame_end - 2 : frame_end], "big")
    expected_crc = binascii.crc_hqx(payload, 0x1D0F)
    if observed_crc != expected_crc:
        return "invalid", None, None
    return "valid", payload, frame_end


class FrozenFrameStream:
    """Incremental two-frame-lock parser with strict post-lock framing."""

    __slots__ = (
        "_buffer",
        "_frame_seq",
        "_initial_fragment_bytes",
        "_locked",
    )

    def __init__(self):
        self._buffer = bytearray()
        self._frame_seq = 0
        self._initial_fragment_bytes: Optional[int] = None
        self._locked = False

    @property
    def locked(self) -> bool:
        return self._locked

    @property
    def frame_seq(self) -> int:
        return self._frame_seq

    @property
    def initial_fragment_bytes(self) -> Optional[int]:
        return self._initial_fragment_bytes

    @property
    def pending_bytes(self) -> int:
        return len(self._buffer)

    def feed(self, chunk: bytes) -> List[FrameResult]:
        if not isinstance(chunk, bytes):
            raise TypeError("Frozen stream chunks must be bytes")
        if not chunk:
            return []
        if len(chunk) > MAX_FEED_CHUNK_BYTES:
            raise FrameShapeError(
                "Frozen stream chunk exceeds the reviewed read bound"
            )
        if len(self._buffer) + len(chunk) > MAX_STREAM_BUFFER_BYTES:
            raise FrameShapeError(
                "Frozen stream buffer exceeds the reviewed memory bound"
            )
        self._buffer.extend(chunk)
        if not self._locked:
            self._try_lock()
            if not self._locked:
                return []
        return self._drain_locked()

    def _try_lock(self) -> None:
        raw = bytes(self._buffer)
        search_end = min(len(raw), MAX_INITIAL_FRAGMENT_BYTES + 1)
        for offset in range(search_end):
            first_status, _, first_end = _frame_candidate(raw, offset)
            if first_status != "valid":
                continue
            second_status, _, _ = _frame_candidate(raw, first_end)
            if second_status == "valid":
                del self._buffer[:offset]
                self._initial_fragment_bytes = offset
                self._locked = True
                return

        if len(self._buffer) >= MAX_LOCK_SEARCH_BYTES:
            raise SynchronizationError(
                "no two-frame CRC-valid lock within opening boundary"
            )

    def _drain_locked(self) -> List[FrameResult]:
        accepted: List[FrameResult] = []
        while self._buffer:
            if self._buffer[0] != 0x7E:
                raise FrameShapeError(
                    "non-frame byte after Frozen synchronization"
                )
            if len(self._buffer) < 2:
                break
            frame_end = self._buffer[1] + 4
            if len(self._buffer) < frame_end:
                break
            payload = bytes(self._buffer[2 : frame_end - 2])
            observed_crc = int.from_bytes(
                self._buffer[frame_end - 2 : frame_end],
                "big",
            )
            expected_crc = binascii.crc_hqx(payload, 0x1D0F)
            if observed_crc != expected_crc:
                raise FrameCrcError(
                    "CRC mismatch after Frozen synchronization"
                )
            del self._buffer[:frame_end]
            self._frame_seq = _increment_uint64(
                self._frame_seq,
                "frame_seq",
            )
            accepted.append(FrameResult(self._frame_seq, payload))
        return accepted


def _decode_ascii_diagnostic(payload: bytes) -> bytes:
    if (
        len(payload) < 3
        or payload[0] != 0x07
        or payload[1] != len(payload) - 2
    ):
        raise FrameShapeError("diagnostic payload shape mismatch")
    text = payload[2:]
    if (
        not text.startswith(b"FW:")
        or any(byte < 0x20 or byte > 0x7E for byte in text)
    ):
        raise FrameShapeError("diagnostic is not printable FW text")
    return text


def decode_application_frame(
    frame: FrameResult,
    temperature_policy: Optional[TemperaturePolicy] = None,
) -> DecodedObservation:
    """Decode one frame without retaining or forwarding raw diagnostics."""
    if not isinstance(frame, FrameResult):
        raise TypeError("frame must be a FrameResult")
    payload = frame.payload
    if not payload:
        raise FrameShapeError("empty application payload")

    opcode = payload[0]
    if opcode == 0x07:
        text = _decode_ascii_diagnostic(payload)
        event_type = DIAGNOSTIC_EVENT_TYPES.get(text)
        if event_type is not None:
            return DecodedObservation(
                frame.frame_seq,
                "diagnostic_event",
                {"event_type": event_type},
            )
        version_match = VERSION_DIAGNOSTIC_PATTERN.fullmatch(text)
        if version_match is not None:
            return DecodedObservation(
                frame.frame_seq,
                "application_version",
                {"version": version_match.group(1).decode("ascii")},
            )
        build_match = BUILD_DIAGNOSTIC_PATTERN.fullmatch(text)
        if build_match is not None:
            return DecodedObservation(
                frame.frame_seq,
                "application_build",
                {"build": build_match.group(1).decode("ascii")},
            )
        return DecodedObservation(
            frame.frame_seq,
            "diagnostic_dropped",
            {},
        )

    expected_length = APPLICATION_PAYLOAD_LENGTHS.get(opcode)
    if expected_length is None:
        raise FrameShapeError("non-application opcode after synchronization")
    if len(payload) != expected_length:
        raise FrameShapeError(
            "opcode 0x{:02x} payload shape mismatch".format(opcode)
        )

    if opcode != 0x41:
        return DecodedObservation(
            frame.frame_seq,
            "opaque_application_frame",
            {"opcode": opcode},
        )

    values = (
        int.from_bytes(payload[1:3], "big"),
        int.from_bytes(payload[3:5], "big"),
        int.from_bytes(payload[5:7], "big"),
    )
    policy = temperature_policy or TemperaturePolicy()
    quality = policy.classify(values)
    fields = {
        "quality": quality,
        "left_centidegrees": values[0],
        "right_centidegrees": values[1],
        "heatsink_centidegrees": values[2],
    }
    return DecodedObservation(frame.frame_seq, "temperature", fields)


class TelemetryState:
    """Ephemeral producer state shared with a future bounded publisher."""

    __slots__ = (
        "application_build",
        "application_identity_conflict",
        "application_version",
        "broker_fault_total",
        "connection_seq",
        "crc_error_total",
        "cutoff_frame_seq",
        "diagnostic_event_drop_total",
        "dropped_diagnostic_total",
        "frame_seq",
        "last_broker_fault",
        "last_frame_monotonic",
        "last_temperature",
        "last_temperature_frame_seq",
        "last_temperature_monotonic",
        "mqtt_started_monotonic",
        "session_id",
        "shape_error_total",
        "started_monotonic",
        "status_sequences",
        "temperature_policy",
        "temperature_quality",
    )

    def __init__(
        self,
        temperature_policy: Optional[TemperaturePolicy] = None,
        session_id: Optional[str] = None,
        monotonic_now: Optional[float] = None,
    ):
        generated = session_id or os.urandom(16).hex()
        if re.fullmatch(r"[0-9a-f]{32}", generated) is None:
            raise ValueError("session_id must be 128-bit lowercase hex")
        now = time.monotonic() if monotonic_now is None else monotonic_now
        self.session_id = generated
        self.started_monotonic = now
        self.mqtt_started_monotonic = now
        self.temperature_policy = temperature_policy or TemperaturePolicy()
        self.frame_seq = 0
        self.connection_seq = 0
        self.crc_error_total = 0
        self.shape_error_total = 0
        self.cutoff_frame_seq = 0
        self.status_sequences = {
            "bridge": 0,
            "link": 0,
            "application": 0,
        }
        self.last_frame_monotonic: Optional[float] = None
        self.last_temperature_monotonic: Optional[float] = None
        self.last_temperature_frame_seq: Optional[int] = None
        self.last_temperature: Optional[Tuple[int, int, int]] = None
        self.temperature_quality = "not_observed"
        self.application_version: Optional[str] = None
        self.application_build: Optional[str] = None
        self.application_identity_conflict = False
        self.dropped_diagnostic_total = 0
        self.diagnostic_event_drop_total = 0
        self.broker_fault_total = 0
        self.last_broker_fault = "none"

    def accept(
        self,
        observation: DecodedObservation,
        monotonic_now: Optional[float] = None,
    ) -> Optional[DecodedObservation]:
        if not isinstance(observation, DecodedObservation):
            raise TypeError("observation must be decoded")
        if observation.frame_seq <= self.frame_seq:
            raise FrameShapeError("accepted frame sequence did not increase")
        if observation.kind == "application_version":
            value = _validate_application_identity(
                observation.fields.get("version"),
                "version",
            )
            if (
                self.application_version is not None
                and self.application_version != value
            ):
                self.application_identity_conflict = True
                raise FrameShapeError(
                    "application version changed within one session"
                )
        elif observation.kind == "application_build":
            value = _validate_application_identity(
                observation.fields.get("build"),
                "build",
            )
            if (
                self.application_build is not None
                and self.application_build != value
            ):
                self.application_identity_conflict = True
                raise FrameShapeError(
                    "application build changed within one session"
                )
        now = time.monotonic() if monotonic_now is None else monotonic_now
        self.frame_seq = observation.frame_seq
        self.last_frame_monotonic = now

        if observation.kind == "temperature":
            values = (
                observation.fields["left_centidegrees"],
                observation.fields["right_centidegrees"],
                observation.fields["heatsink_centidegrees"],
            )
            self.last_temperature_monotonic = now
            self.last_temperature_frame_seq = observation.frame_seq
            self.temperature_quality = observation.fields["quality"]
            if self.temperature_quality == "valid":
                self.last_temperature = values
            else:
                self.last_temperature = None
            return observation

        if observation.kind == "application_version":
            self.application_version = value
            return observation
        if observation.kind == "application_build":
            self.application_build = value
            return observation
        if observation.kind == "diagnostic_dropped":
            self.dropped_diagnostic_total = _saturating_increment(
                self.dropped_diagnostic_total
            )
            return None
        return observation

    def begin_mqtt_connection(
        self,
        monotonic_now: Optional[float] = None,
    ) -> None:
        self.connection_seq = _increment_uint64(
            self.connection_seq,
            "mqtt_connection_seq",
        )
        self.cutoff_frame_seq = self.frame_seq
        self.status_sequences = {
            "bridge": 0,
            "link": 0,
            "application": 0,
        }
        now = time.monotonic() if monotonic_now is None else monotonic_now
        self.mqtt_started_monotonic = now

    def record_uart_fault(self, fault_kind: str) -> None:
        if fault_kind == "crc":
            self.crc_error_total = _saturating_increment(self.crc_error_total)
        elif fault_kind == "shape":
            self.shape_error_total = _saturating_increment(
                self.shape_error_total
            )
        else:
            raise ValueError("UART fault kind is invalid")
        self.temperature_quality = "unavailable"
        self.last_temperature = None

    def record_broker_fault(self, fault_kind: str) -> None:
        if fault_kind not in (
            "connect_timeout",
            "puback_timeout",
            "transport_lost",
            "protocol_error",
        ):
            raise ValueError("broker fault kind is invalid")
        self.broker_fault_total = _saturating_increment(
            self.broker_fault_total
        )
        self.last_broker_fault = fault_kind

    def record_diagnostic_event_drop(self) -> None:
        self.diagnostic_event_drop_total = _saturating_increment(
            self.diagnostic_event_drop_total
        )

    def _require_connection(self) -> None:
        if self.connection_seq < 1:
            raise TelemetryCoreError("MQTT connection has not begun")

    def _next_status_seq(self, topic: str) -> int:
        current = self.status_sequences[topic]
        updated = _increment_uint64(current, "{} status_seq".format(topic))
        self.status_sequences[topic] = updated
        return updated

    def _age_ms(
        self,
        observed_at: Optional[float],
        monotonic_now: float,
    ) -> Optional[int]:
        if observed_at is None:
            return None
        return min(
            3600000,
            max(0, int((monotonic_now - observed_at) * 1000)),
        )

    def bridge_status(
        self,
        state: str,
        monotonic_now: Optional[float] = None,
    ) -> bytes:
        if state not in ("starting", "running", "fault", "stopping"):
            raise ValueError("bridge state is invalid")
        self._require_connection()
        if state == "running" and self.frame_seq <= self.cutoff_frame_seq:
            raise TelemetryCoreError(
                "running requires a post-cutoff Frozen frame"
            )
        now = time.monotonic() if monotonic_now is None else monotonic_now
        payload = {
            "schema": WIRE_SCHEMA,
            "session_id": self.session_id,
            "mqtt_connection_seq": self.connection_seq,
            "status_seq": self._next_status_seq("bridge"),
            "state": state,
            "bridge_version": BRIDGE_VERSION,
            "uptime_s": max(0, int(now - self.started_monotonic)),
            "mqtt_cutoff_frame_seq": self.cutoff_frame_seq,
            "broker_fault_total": self.broker_fault_total,
            "last_broker_fault": self.last_broker_fault,
            "diagnostic_event_drop_total": (
                self.diagnostic_event_drop_total
            ),
        }
        return compact_json(payload)

    def link_status(
        self,
        state: str,
        monotonic_now: Optional[float] = None,
    ) -> bytes:
        if state not in ("synchronizing", "healthy", "stale", "fault"):
            raise ValueError("link state is invalid")
        self._require_connection()
        now = time.monotonic() if monotonic_now is None else monotonic_now
        frame_age = self._age_ms(self.last_frame_monotonic, now)
        temperature_age = self._age_ms(
            self.last_temperature_monotonic,
            now,
        )

        connection_temperature_is_observed = (
            self.last_temperature_frame_seq is not None
            and self.last_temperature_frame_seq > self.cutoff_frame_seq
        )
        if connection_temperature_is_observed:
            temperature_quality = self.temperature_quality
            temperature_frame_seq = self.last_temperature_frame_seq
        else:
            temperature_quality = "not_observed"
            temperature_frame_seq = None
            temperature_age = None

        if temperature_quality == "valid" and (
            temperature_age is None or temperature_age >= 35000
        ):
            temperature_quality = "unavailable"

        if state == "healthy" and (
            self.frame_seq <= self.cutoff_frame_seq
            or frame_age is None
            or frame_age >= 30000
        ):
            raise TelemetryCoreError(
                "healthy requires a fresh post-cutoff Frozen frame"
            )
        if state == "stale" and (
            frame_age is None or frame_age < 30000
        ):
            raise TelemetryCoreError(
                "stale requires at least 30000 ms frame age"
            )

        payload = {
            "schema": WIRE_SCHEMA,
            "session_id": self.session_id,
            "mqtt_connection_seq": self.connection_seq,
            "status_seq": self._next_status_seq("link"),
            "state": state,
            "frame_seq": self.frame_seq,
            "mqtt_cutoff_frame_seq": self.cutoff_frame_seq,
            "last_valid_frame_age_ms": frame_age,
            "last_temperature_frame_age_ms": temperature_age,
            "temperature_quality": temperature_quality,
            "temperature_frame_seq": temperature_frame_seq,
            "crc_error_total": self.crc_error_total,
            "shape_error_total": self.shape_error_total,
        }
        return compact_json(payload)

    def temperature_payload(
        self,
        monotonic_now: Optional[float] = None,
    ) -> Optional[bytes]:
        self._require_connection()
        now = time.monotonic() if monotonic_now is None else monotonic_now
        temperature_age = self._age_ms(
            self.last_temperature_monotonic,
            now,
        )
        if (
            self.last_temperature is None
            or self.temperature_quality != "valid"
            or self.last_temperature_frame_seq is None
            or self.last_temperature_frame_seq <= self.cutoff_frame_seq
            or temperature_age is None
            or temperature_age >= 35000
        ):
            return None
        left, right, heatsink = self.last_temperature
        payload = {
            "schema": WIRE_SCHEMA,
            "session_id": self.session_id,
            "mqtt_connection_seq": self.connection_seq,
            "frame_seq": self.last_temperature_frame_seq,
            "quality": "valid",
            "left_c": left / 100,
            "right_c": right / 100,
            "heatsink_c": heatsink / 100,
        }
        return compact_json(payload)

    def application_status(self) -> Optional[bytes]:
        self._require_connection()
        if (
            self.application_version is None
            or self.application_build is None
            or self.application_identity_conflict
            or self.frame_seq <= self.cutoff_frame_seq
        ):
            return None
        payload = {
            "schema": WIRE_SCHEMA,
            "session_id": self.session_id,
            "mqtt_connection_seq": self.connection_seq,
            "status_seq": self._next_status_seq("application"),
            "frame_seq": self.frame_seq,
            "quality": "observed",
            "version": self.application_version,
            "build": self.application_build,
        }
        return compact_json(payload)

    def diagnostic_event(
        self,
        observation: DecodedObservation,
    ) -> Optional[bytes]:
        self._require_connection()
        if (
            observation.kind != "diagnostic_event"
            or observation.frame_seq <= self.cutoff_frame_seq
        ):
            return None
        event_type = observation.fields["event_type"]
        payload = {
            "schema": WIRE_SCHEMA,
            "session_id": self.session_id,
            "mqtt_connection_seq": self.connection_seq,
            "frame_seq": observation.frame_seq,
            "event_id": "{}:{}:{}".format(
                self.session_id,
                observation.frame_seq,
                event_type,
            ),
            "event_type": event_type,
            "severity": "warning",
        }
        return compact_json(payload)


def validate_node_id(node_id: str) -> str:
    if not isinstance(node_id, str) or NODE_ID_PATTERN.fullmatch(node_id) is None:
        raise ValueError("node_id does not match the reviewed grammar")
    return node_id


def topic_map(node_id: str) -> Dict[str, str]:
    valid_node_id = validate_node_id(node_id)
    base = "eight_sleep/{}/v1".format(valid_node_id)
    return {
        "availability_bridge": base + "/availability/bridge",
        "availability_link": base + "/availability/link",
        "availability_temperature": base + "/availability/temperature",
        "status_bridge": base + "/status/bridge",
        "status_link": base + "/status/link",
        "status_application": base + "/status/application",
        "telemetry_temperatures": base + "/telemetry/temperatures",
        "event_diagnostic": base + "/event/diagnostic",
    }


def compact_json(value: Dict) -> bytes:
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")
    if not 1 <= len(encoded) <= 2048:
        raise TelemetryCoreError("wire JSON length is outside contract")
    return encoded
