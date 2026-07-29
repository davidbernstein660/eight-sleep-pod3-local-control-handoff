#!/usr/bin/env python3
"""Host-only tests for the dependency-free telemetry bridge core."""

import ast
import binascii
import importlib.util
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "pod3_telemetry_bridge_core.py"
SPEC = importlib.util.spec_from_file_location("pod3_telemetry_core", SOURCE)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load telemetry bridge core")
CORE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CORE)

# Exact text bytes independently re-derived from the retained firmware
# transition evidence.  Keep this byte fixture independent of text encoding
# helpers so a future normalization cannot silently remove the marker.
LIVE_BUILD_DIAGNOSTIC_TEXT = bytes.fromhex(
    "46573a20643562343164652a"
)


def framed(payload: bytes) -> bytes:
    crc = binascii.crc_hqx(payload, 0x1D0F)
    return b"\x7e" + bytes([len(payload)]) + payload + crc.to_bytes(2, "big")


def diagnostic(text: str) -> bytes:
    return diagnostic_bytes(text.encode("ascii"))


def diagnostic_bytes(text: bytes) -> bytes:
    if not isinstance(text, bytes):
        raise TypeError("diagnostic text must be bytes")
    return b"\x07" + bytes([len(text)]) + text


def temperature(
    left: int,
    right: int,
    heatsink: int,
    auxiliary: int = 9,
    counter: int = 1,
) -> bytes:
    return (
        b"\x41"
        + left.to_bytes(2, "big")
        + right.to_bytes(2, "big")
        + heatsink.to_bytes(2, "big")
        + bytes([auxiliary, counter])
    )


def json_payload(raw: bytes):
    return json.loads(raw.decode("ascii"))


class FrozenStreamTests(unittest.TestCase):
    def test_two_frame_lock_accepts_fragmented_input_and_counts_both(self):
        first = framed(b"\x53" + b"\x00" * 8)
        second = framed(b"\x54" + b"\x00" * 21)
        parser = CORE.FrozenFrameStream()

        accepted = []
        raw = b"opening-fragment" + first + second
        for byte in raw:
            accepted.extend(parser.feed(bytes([byte])))

        self.assertTrue(parser.locked)
        self.assertEqual(parser.initial_fragment_bytes, len(b"opening-fragment"))
        self.assertEqual([item.frame_seq for item in accepted], [1, 2])
        self.assertEqual([item.payload for item in accepted], [
            b"\x53" + b"\x00" * 8,
            b"\x54" + b"\x00" * 21,
        ])
        self.assertEqual(parser.pending_bytes, 0)

    def test_lone_valid_decoy_does_not_create_lock(self):
        decoy = framed(b"\x53" + b"\x00" * 8)
        first = framed(b"\x54" + b"\x00" * 21)
        second = framed(b"\x55" + b"\x00" * 45)
        parser = CORE.FrozenFrameStream()
        accepted = parser.feed(decoy + b"not-a-frame" + first + second)
        self.assertEqual(len(accepted), 2)
        self.assertEqual(
            parser.initial_fragment_bytes,
            len(decoy) + len(b"not-a-frame"),
        )

    def test_lock_fails_after_bounded_opening_window(self):
        parser = CORE.FrozenFrameStream()
        with self.assertRaisesRegex(CORE.SynchronizationError, "opening"):
            parser.feed(b"x" * CORE.MAX_LOCK_SEARCH_BYTES)

    def test_feed_and_transient_buffer_are_literally_bounded(self):
        parser = CORE.FrozenFrameStream()
        with self.assertRaisesRegex(CORE.FrameShapeError, "read bound"):
            parser.feed(b"x" * (CORE.MAX_FEED_CHUNK_BYTES + 1))
        self.assertEqual(parser.pending_bytes, 0)

        with self.assertRaises(CORE.SynchronizationError):
            parser.feed(b"x" * CORE.MAX_LOCK_SEARCH_BYTES)
        with self.assertRaisesRegex(CORE.FrameShapeError, "memory bound"):
            parser.feed(b"x" * CORE.MAX_FEED_CHUNK_BYTES)
        self.assertLessEqual(
            parser.pending_bytes,
            CORE.MAX_STREAM_BUFFER_BYTES,
        )

    def test_crc_failure_after_lock_is_terminal(self):
        first = framed(b"\x53" + b"\x00" * 8)
        second = framed(b"\x54" + b"\x00" * 21)
        corrupt = bytearray(framed(b"\x55" + b"\x00" * 45))
        corrupt[-1] ^= 1
        parser = CORE.FrozenFrameStream()
        parser.feed(first + second)
        with self.assertRaisesRegex(CORE.FrameCrcError, "CRC mismatch"):
            parser.feed(bytes(corrupt))

    def test_nonframe_byte_after_lock_is_terminal(self):
        parser = CORE.FrozenFrameStream()
        parser.feed(
            framed(b"\x53" + b"\x00" * 8)
            + framed(b"\x54" + b"\x00" * 21)
        )
        with self.assertRaisesRegex(CORE.FrameShapeError, "non-frame"):
            parser.feed(b"x")

    def test_trailing_partial_is_held_until_complete(self):
        parser = CORE.FrozenFrameStream()
        first = framed(b"\x53" + b"\x00" * 8)
        second = framed(b"\x54" + b"\x00" * 21)
        third = framed(b"\x55" + b"\x00" * 45)
        accepted = parser.feed(first + second + third[:-1])
        self.assertEqual(len(accepted), 2)
        self.assertGreater(parser.pending_bytes, 0)
        accepted = parser.feed(third[-1:])
        self.assertEqual(len(accepted), 1)
        self.assertEqual(accepted[0].frame_seq, 3)


class ApplicationDecodeTests(unittest.TestCase):
    def frame(self, sequence: int, payload: bytes):
        return CORE.FrameResult(sequence, payload)

    def test_default_policy_never_marks_numeric_temperature_valid(self):
        observation = CORE.decode_application_frame(
            self.frame(1, temperature(2475, 2462, 2493))
        )
        self.assertEqual(observation.kind, "temperature")
        self.assertEqual(observation.fields["quality"], "unavailable")

    def test_all_zero_startup_temperature_is_settling(self):
        observation = CORE.decode_application_frame(
            self.frame(1, temperature(0, 0, 0))
        )
        self.assertEqual(observation.fields["quality"], "settling")

    def test_proposed_approved_sensor_envelope_has_exact_boundaries(self):
        policy = CORE.TemperaturePolicy(approved=True)
        for values, expected in (
            ((1, 1, 1), "valid"),
            ((12500, 12500, 12500), "valid"),
            ((0, 1, 1), "unavailable"),
            ((12501, 2500, 2500), "unavailable"),
            ((0, 0, 0), "settling"),
        ):
            with self.subTest(values=values):
                self.assertEqual(policy.classify(values), expected)

    def test_nonzero_auxiliary_byte_does_not_claim_sensor_failure(self):
        policy = CORE.TemperaturePolicy(approved=True)
        observation = CORE.decode_application_frame(
            self.frame(1, temperature(2581, 2562, 2593, auxiliary=9)),
            policy,
        )
        self.assertEqual(observation.fields["quality"], "valid")
        self.assertNotIn("auxiliary", observation.fields)

    def test_known_payload_shapes_are_exact(self):
        for opcode, length in CORE.APPLICATION_PAYLOAD_LENGTHS.items():
            with self.subTest(opcode=opcode):
                bad = bytes([opcode]) + b"\x00" * (length - 2)
                with self.assertRaisesRegex(
                    CORE.FrameShapeError,
                    "shape mismatch",
                ):
                    CORE.decode_application_frame(self.frame(1, bad))

    def test_unknown_and_empty_application_payloads_fail_closed(self):
        for payload in (b"", b"\x99\x00"):
            with self.subTest(payload=payload):
                with self.assertRaises(CORE.FrameShapeError):
                    CORE.decode_application_frame(self.frame(1, payload))

    def test_diagnostic_requires_exact_fw_shape_and_printable_ascii(self):
        for payload in (
            b"\x07\x02FW: length mismatch",
            b"\x07\x04BL: x",
            b"\x07\x05FW:\n",
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(CORE.FrameShapeError):
                    CORE.decode_application_frame(self.frame(1, payload))

    def test_allowlisted_diagnostics_map_only_to_sanitized_codes(self):
        for text, expected in CORE.DIAGNOSTIC_EVENT_TYPES.items():
            with self.subTest(text=text):
                observation = CORE.decode_application_frame(
                    self.frame(1, diagnostic(text.decode("ascii")))
                )
                self.assertEqual(observation.kind, "diagnostic_event")
                self.assertEqual(
                    observation.fields,
                    {"event_type": expected},
                )

    def test_unknown_and_hardware_diagnostics_are_dropped_without_raw_text(self):
        sensitive = "FW: HWINFO serial=secret-device-identity"
        observation = CORE.decode_application_frame(
            self.frame(1, diagnostic(sensitive))
        )
        self.assertEqual(observation.kind, "diagnostic_dropped")
        self.assertEqual(observation.fields, {})
        self.assertNotIn(sensitive, repr(observation.fields))

    def test_version_and_build_are_narrowly_extracted(self):
        version = CORE.decode_application_frame(
            self.frame(1, diagnostic("FW: Firmware initialized v1.4.122"))
        )
        build = CORE.decode_application_frame(
            self.frame(
                2,
                diagnostic_bytes(LIVE_BUILD_DIAGNOSTIC_TEXT),
            )
        )
        self.assertEqual(version.fields, {"version": "1.4.122"})
        self.assertEqual(
            LIVE_BUILD_DIAGNOSTIC_TEXT,
            b"FW: d5b41de*",
        )
        self.assertEqual(build.fields, {"build": "d5b41de*"})

        clean_build = CORE.decode_application_frame(
            self.frame(3, diagnostic("FW: d5b41de"))
        )
        self.assertEqual(clean_build.fields, {"build": "d5b41de"})

        for sequence, text in enumerate(
            (
                "FW: d5b41de**",
                "FW: d5b41de* ",
                "FW: D5B41DE*",
                "FW: d5b41de serial-secret",
            ),
            start=4,
        ):
            with self.subTest(text=text):
                rejected_suffix = CORE.decode_application_frame(
                    self.frame(sequence, diagnostic(text))
                )
                self.assertEqual(
                    rejected_suffix.kind,
                    "diagnostic_dropped",
                )

        maximum_version = "1." + ("1" * 60) + ".1"
        self.assertEqual(len(maximum_version), 64)
        accepted_maximum = CORE.decode_application_frame(
            self.frame(
                8,
                diagnostic(
                    "FW: Firmware initialized v" + maximum_version
                ),
            )
        )
        self.assertEqual(
            accepted_maximum.fields,
            {"version": maximum_version},
        )

        overlong_version = "1." + ("1" * 61) + ".1"
        self.assertEqual(len(overlong_version), 65)
        rejected_overlong = CORE.decode_application_frame(
            self.frame(
                9,
                diagnostic(
                    "FW: Firmware initialized v" + overlong_version
                ),
            )
        )
        self.assertEqual(rejected_overlong.kind, "diagnostic_dropped")


class TelemetryStateTests(unittest.TestCase):
    SESSION = "0123456789abcdef0123456789abcdef"

    def approved_state(self):
        return CORE.TelemetryState(
            CORE.TemperaturePolicy(approved=True),
            session_id=self.SESSION,
            monotonic_now=100.0,
        )

    def accept_payload(self, state, sequence, payload, now):
        observation = CORE.decode_application_frame(
            CORE.FrameResult(sequence, payload),
            state.temperature_policy,
        )
        return state.accept(observation, monotonic_now=now)

    def test_connection_cutoff_blocks_preconnection_temperature(self):
        state = self.approved_state()
        self.accept_payload(
            state,
            1,
            temperature(2475, 2462, 2493),
            101.0,
        )
        state.begin_mqtt_connection(monotonic_now=102.0)
        self.assertEqual(state.cutoff_frame_seq, 1)
        self.assertIsNone(state.temperature_payload(monotonic_now=102.0))

        self.accept_payload(
            state,
            2,
            b"\x53" + b"\x00" * 8,
            103.0,
        )
        self.assertIsNone(state.temperature_payload(monotonic_now=103.0))

        self.accept_payload(
            state,
            3,
            temperature(2476, 2463, 2494),
            104.0,
        )
        payload = json_payload(
            state.temperature_payload(monotonic_now=104.0)
        )
        self.assertEqual(payload["frame_seq"], 3)
        self.assertEqual(payload["left_c"], 24.76)
        self.assertEqual(payload["right_c"], 24.63)
        self.assertEqual(payload["heatsink_c"], 24.94)

    def test_nonvalid_temperature_atomically_clears_latest_valid_sample(self):
        state = self.approved_state()
        state.begin_mqtt_connection(monotonic_now=100.0)
        self.accept_payload(
            state,
            1,
            temperature(2475, 2462, 2493),
            101.0,
        )
        self.assertIsNotNone(
            state.temperature_payload(monotonic_now=101.0)
        )

        self.accept_payload(
            state,
            2,
            temperature(0, 0, 0),
            102.0,
        )
        self.assertEqual(state.temperature_quality, "settling")
        self.assertIsNone(state.last_temperature)
        self.assertIsNone(state.temperature_payload(monotonic_now=102.0))

    def test_link_status_masks_pre_cutoff_temperature_as_not_observed(self):
        state = self.approved_state()
        self.accept_payload(
            state,
            1,
            temperature(2475, 2462, 2493),
            101.0,
        )
        state.begin_mqtt_connection(monotonic_now=102.0)
        payload = json_payload(
            state.link_status("synchronizing", monotonic_now=102.0)
        )
        self.assertEqual(payload["temperature_quality"], "not_observed")
        self.assertIsNone(payload["temperature_frame_seq"])
        self.assertIsNone(payload["last_temperature_frame_age_ms"])

    def test_application_identity_requires_observation_and_post_cutoff_frame(self):
        state = self.approved_state()
        self.accept_payload(
            state,
            1,
            diagnostic("FW: Firmware initialized v1.4.122"),
            101.0,
        )
        self.accept_payload(
            state,
            2,
            diagnostic_bytes(LIVE_BUILD_DIAGNOSTIC_TEXT),
            101.1,
        )
        state.begin_mqtt_connection(monotonic_now=102.0)
        self.assertIsNone(state.application_status())

        self.accept_payload(
            state,
            3,
            b"\x53" + b"\x00" * 8,
            103.0,
        )
        payload = json_payload(state.application_status())
        self.assertEqual(payload["version"], "1.4.122")
        self.assertEqual(payload["build"], "d5b41de*")
        self.assertEqual(payload["frame_seq"], 3)

    def test_application_identity_conflict_is_atomic_and_never_mixes(self):
        state = self.approved_state()
        self.accept_payload(
            state,
            1,
            diagnostic("FW: Firmware initialized v1.4.122"),
            101.0,
        )
        self.accept_payload(
            state,
            2,
            diagnostic_bytes(LIVE_BUILD_DIAGNOSTIC_TEXT),
            102.0,
        )
        state.begin_mqtt_connection(monotonic_now=103.0)
        self.accept_payload(
            state,
            3,
            b"\x53" + b"\x00" * 8,
            104.0,
        )

        for sequence, payload, expected in (
            (
                4,
                diagnostic("FW: Firmware initialized v1.4.123"),
                "version changed",
            ),
            (
                4,
                diagnostic("FW: deadbee"),
                "build changed",
            ),
        ):
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(
                    CORE.FrameShapeError,
                    expected,
                ):
                    self.accept_payload(
                        state,
                        sequence,
                        payload,
                        105.0,
                    )
                self.assertEqual(state.frame_seq, 3)
                self.assertEqual(state.application_version, "1.4.122")
                self.assertEqual(state.application_build, "d5b41de*")
                self.assertTrue(state.application_identity_conflict)

        self.assertIsNone(state.application_status())

    def test_bridge_and_link_payloads_are_schema_bounded(self):
        state = self.approved_state()
        state.begin_mqtt_connection(monotonic_now=100.0)
        bridge = json_payload(
            state.bridge_status("starting", monotonic_now=101.0)
        )
        link = json_payload(
            state.link_status("synchronizing", monotonic_now=101.0)
        )
        self.assertEqual(bridge["schema"], CORE.WIRE_SCHEMA)
        self.assertEqual(bridge["mqtt_connection_seq"], 1)
        self.assertEqual(bridge["status_seq"], 1)
        self.assertEqual(link["status_seq"], 1)
        self.assertEqual(link["frame_seq"], 0)

    def test_positive_states_require_fresh_post_cutoff_evidence(self):
        state = self.approved_state()
        state.begin_mqtt_connection(monotonic_now=100.0)
        with self.assertRaisesRegex(
            CORE.TelemetryCoreError,
            "post-cutoff",
        ):
            state.bridge_status("running", monotonic_now=100.0)
        with self.assertRaisesRegex(
            CORE.TelemetryCoreError,
            "fresh post-cutoff",
        ):
            state.link_status("healthy", monotonic_now=100.0)

        self.accept_payload(
            state,
            1,
            b"\x53" + b"\x00" * 8,
            101.0,
        )
        self.assertEqual(
            json_payload(
                state.bridge_status("running", monotonic_now=101.0)
            )["state"],
            "running",
        )
        self.assertEqual(
            json_payload(
                state.link_status("healthy", monotonic_now=101.0)
            )["state"],
            "healthy",
        )

    def test_stale_temperature_cannot_be_serialized_or_stay_valid_in_link(self):
        state = self.approved_state()
        state.begin_mqtt_connection(monotonic_now=100.0)
        self.accept_payload(
            state,
            1,
            temperature(1601, 2462, 2493),
            101.0,
        )
        self.assertIsNone(
            state.temperature_payload(monotonic_now=136.0)
        )
        link = json_payload(
            state.link_status("stale", monotonic_now=136.0)
        )
        self.assertEqual(link["temperature_quality"], "unavailable")
        self.assertEqual(link["last_temperature_frame_age_ms"], 35000)

    def test_uart_fault_counters_saturate_and_clear_temperature(self):
        state = self.approved_state()
        state.begin_mqtt_connection(monotonic_now=100.0)
        self.accept_payload(
            state,
            1,
            temperature(2475, 2462, 2493),
            101.0,
        )
        state.record_uart_fault("crc")
        state.record_uart_fault("shape")
        link = json_payload(
            state.link_status("fault", monotonic_now=101.0)
        )
        self.assertEqual(link["crc_error_total"], 1)
        self.assertEqual(link["shape_error_total"], 1)
        self.assertEqual(link["temperature_quality"], "unavailable")
        self.assertIsNone(
            state.temperature_payload(monotonic_now=101.0)
        )

    def test_broker_fault_and_event_drop_counters_are_bounded(self):
        state = self.approved_state()
        for fault_kind in (
            "connect_timeout",
            "puback_timeout",
            "transport_lost",
            "protocol_error",
        ):
            state.record_broker_fault(fault_kind)
            self.assertEqual(state.last_broker_fault, fault_kind)
        self.assertEqual(state.broker_fault_total, 4)

        state.record_diagnostic_event_drop()
        self.assertEqual(state.diagnostic_event_drop_total, 1)

        state.broker_fault_total = CORE.UINT64_MAX
        state.diagnostic_event_drop_total = CORE.UINT64_MAX
        state.record_broker_fault("transport_lost")
        state.record_diagnostic_event_drop()
        self.assertEqual(state.broker_fault_total, CORE.UINT64_MAX)
        self.assertEqual(
            state.diagnostic_event_drop_total,
            CORE.UINT64_MAX,
        )

        with self.assertRaises(ValueError):
            state.record_broker_fault("uart_fault")

    def test_wire_temperature_keeps_exact_centidegree_literals(self):
        state = self.approved_state()
        state.begin_mqtt_connection(monotonic_now=100.0)
        self.accept_payload(
            state,
            1,
            temperature(1601, 1307, 7),
            101.0,
        )
        raw = state.temperature_payload(monotonic_now=101.0)
        self.assertIn(b'"left_c":16.01', raw)
        self.assertIn(b'"right_c":13.07', raw)
        self.assertIn(b'"heatsink_c":0.07', raw)

    def test_diagnostic_event_is_never_published_at_or_before_cutoff(self):
        state = self.approved_state()
        event = CORE.decode_application_frame(
            CORE.FrameResult(
                1,
                diagnostic("FW: [fdc1004] failed to write config"),
            )
        )
        state.accept(event, monotonic_now=101.0)
        state.begin_mqtt_connection(monotonic_now=102.0)
        self.assertIsNone(state.diagnostic_event(event))

        later = CORE.decode_application_frame(
            CORE.FrameResult(
                2,
                diagnostic("FW: [capwater] sensor unavailable"),
            )
        )
        state.accept(later, monotonic_now=103.0)
        payload = json_payload(state.diagnostic_event(later))
        self.assertEqual(payload["event_type"], "capwater_unavailable")
        self.assertEqual(
            payload["event_id"],
            self.SESSION + ":2:capwater_unavailable",
        )

    def test_unknown_diagnostic_only_increments_local_saturating_count(self):
        state = self.approved_state()
        result = self.accept_payload(
            state,
            1,
            diagnostic("FW: HWINFO serial=do-not-forward"),
            101.0,
        )
        self.assertIsNone(result)
        self.assertEqual(state.dropped_diagnostic_total, 1)

    def test_state_rejects_sequence_regression(self):
        state = self.approved_state()
        self.accept_payload(
            state,
            2,
            b"\x53" + b"\x00" * 8,
            101.0,
        )
        with self.assertRaisesRegex(CORE.FrameShapeError, "did not increase"):
            self.accept_payload(
                state,
                1,
                b"\x54" + b"\x00" * 21,
                102.0,
            )


class CapabilityAndTopicTests(unittest.TestCase):
    def test_exact_eight_topics_and_node_id_grammar(self):
        topics = CORE.topic_map("pod3_local_01")
        self.assertEqual(len(topics), 8)
        self.assertEqual(len(set(topics.values())), 8)
        self.assertTrue(
            all(
                topic.startswith("eight_sleep/pod3_local_01/v1/")
                for topic in topics.values()
            )
        )
        for invalid in (
            "",
            "Pod3",
            "3pod",
            "pod-3",
            "a" * 33,
            "pod/3",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    CORE.topic_map(invalid)

    def test_source_has_no_uart_network_process_or_actuation_primitive(self):
        text = SOURCE.read_text(encoding="utf-8")
        forbidden = (
            "os.write(",
            "socket.",
            "import socket",
            "subprocess",
            "termios.",
            "import termios",
            "fcntl.",
            "import fcntl",
            "I2C",
            "GPIO",
            "tcsendbreak",
            "PUBLISH packet",
            "SUBSCRIBE packet",
        )
        for token in forbidden:
            with self.subTest(token=token):
                self.assertNotIn(token, text)

    def test_source_uses_no_unavailable_dataclasses_module(self):
        self.assertNotIn(
            "dataclasses",
            SOURCE.read_text(encoding="utf-8"),
        )

    def test_default_temperature_policy_is_fail_closed(self):
        self.assertFalse(CORE.TEMPERATURE_ENVELOPE_APPROVED)
        policy = CORE.TemperaturePolicy()
        self.assertFalse(policy.approved)
        self.assertEqual(policy.classify((2475, 2462, 2493)), "unavailable")

    def test_no_production_call_site_overrides_temperature_approval(self):
        for path in sorted((ROOT / "scripts").glob("pod3_*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                self.assertFalse(
                    any(keyword.arg == "approved" for keyword in node.keywords),
                    "{} contains a production approved= override".format(path),
                )
                function_name = getattr(node.func, "id", None)
                if function_name is None:
                    function_name = getattr(node.func, "attr", None)
                if function_name == "TemperaturePolicy":
                    self.assertFalse(
                        node.args or node.keywords,
                        "{} constructs a nondefault production policy".format(
                            path
                        ),
                    )


if __name__ == "__main__":
    unittest.main()
