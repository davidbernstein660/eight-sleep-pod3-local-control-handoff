#!/usr/bin/env python3
"""Tests for the fixed minimal autonomous-expiry commissioning probe."""

from __future__ import annotations

import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pod3_frank_control_ipc as ipc  # noqa: E402
import probe_pod3_frank_autonomous_expiry_once as probe  # noqa: E402


def status(
    remaining: int,
    *,
    target: int = 1,
    water: bool = True,
) -> dict[str, object]:
    return {
        "available": True,
        "current_level_left": 0,
        "current_level_right": 0,
        "priming": False,
        "result": "ok",
        "schema": 1,
        "seconds_remaining_left": remaining,
        "seconds_remaining_right": 0,
        "target_level_left": target,
        "target_level_right": 0,
        "water_level_ok": water,
    }


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def monotonic(self) -> float:
        return self.now

    def wait(self, seconds: float) -> None:
        self.now += seconds


class ExpiryProbeTests(unittest.TestCase):
    def test_one_set_then_status_only_reaches_autonomous_zero(self) -> None:
        responses = [
            status(0, target=0),
            status(30),
            status(29),
            status(8),
            status(0),
        ]
        requests = []

        def request(value):
            requests.append(value)
            return responses.pop(0)

        clock = FakeClock()
        result = probe._run_expiry_probe(
            request,
            monotonic=clock.monotonic,
            wait=clock.wait,
        )
        self.assertEqual(result["FRANK_EXPIRY_STATUS"], "pass")
        self.assertEqual(result["FRANK_EXPIRY_RECOVERY_STOP_SENT"], "no")
        self.assertEqual(
            [item.operation for item in requests],
            ["status", "set", "status", "status", "status"],
        )
        self.assertEqual(requests[1].side.value, "left")
        self.assertEqual(requests[1].level, 1)

    def test_countdown_increase_fails_and_stop_can_be_confirmed(self) -> None:
        responses = [
            status(0, target=0),
            status(20),
            status(21),
        ]
        clock = FakeClock()
        with self.assertRaises(probe.FrankExpiryProbeError) as caught:
            probe._run_expiry_probe(
                lambda _value: responses.pop(0),
                monotonic=clock.monotonic,
                wait=clock.wait,
            )
        self.assertEqual(caught.exception.reason, "countdown-increased")
        self.assertEqual(
            probe._attempt_stop(lambda _request: status(0)),
            "confirmed",
        )

    def test_no_expiry_before_deadline_fails_without_renewing(self) -> None:
        operations = []

        def request(value):
            operations.append(value.operation)
            if len(operations) == 1:
                return status(0, target=0)
            return status(30)

        clock = FakeClock()
        with self.assertRaises(probe.FrankExpiryProbeError) as caught:
            probe._run_expiry_probe(
                request,
                monotonic=clock.monotonic,
                wait=clock.wait,
            )
        self.assertEqual(caught.exception.reason, "expiry-not-observed")
        self.assertEqual(operations.count("set"), 1)
        self.assertNotIn("stop", operations)
        self.assertNotIn("stop-all", operations)

    def test_initial_or_later_unsafe_status_fails_closed(self) -> None:
        for responses, reason in (
            ([status(0, target=0, water=False)], "initial-not-safe"),
            (
                [
                    status(0, target=0),
                    status(30),
                    status(29, water=False),
                ],
                "status-became-unsafe",
            ),
        ):
            with self.subTest(reason=reason):
                clock = FakeClock()
                with self.assertRaises(probe.FrankExpiryProbeError) as caught:
                    probe._run_expiry_probe(
                        lambda _value: responses.pop(0),
                        monotonic=clock.monotonic,
                        wait=clock.wait,
                    )
                self.assertEqual(caught.exception.reason, reason)

    def test_ipc_failures_are_attributed_to_exact_probe_stage(self) -> None:
        cases = (
            (0, "initial-ipc-failed"),
            (1, "set-ipc-failed"),
            (2, "poll-ipc-failed"),
        )
        for fail_at, reason in cases:
            with self.subTest(reason=reason):
                calls = 0

                def request(_value):
                    nonlocal calls
                    current = calls
                    calls += 1
                    if current == fail_at:
                        raise OSError("simulated IPC failure")
                    if current == 0:
                        return status(0, target=0)
                    return status(30)

                clock = FakeClock()
                with self.assertRaises(probe.FrankExpiryProbeError) as caught:
                    probe._run_expiry_probe(
                        request,
                        monotonic=clock.monotonic,
                        wait=clock.wait,
                    )
                self.assertEqual(caught.exception.reason, reason)

    def test_set_ipc_failures_use_fixed_platform_classes(self) -> None:
        cases = (
            (
                probe.FrankMqttPlatformError("x", reason="timeout"),
                "set-ipc-timeout",
            ),
            (
                probe.FrankMqttPlatformError("x", reason="closed"),
                "set-ipc-closed",
            ),
            (
                probe.FrankMqttPlatformError("x", reason="unavailable"),
                "set-ipc-failed",
            ),
            (OSError("simulated"), "set-ipc-failed"),
        )
        for error, reason in cases:
            with self.subTest(reason=reason):
                calls = 0

                def request(_value):
                    nonlocal calls
                    calls += 1
                    if calls == 1:
                        return status(0, target=0)
                    raise error

                clock = FakeClock()
                with self.assertRaises(probe.FrankExpiryProbeError) as caught:
                    probe._run_expiry_probe(
                        request,
                        monotonic=clock.monotonic,
                        wait=clock.wait,
                    )
                self.assertEqual(caught.exception.reason, reason)

    def test_served_native_error_tokens_become_fixed_probe_reasons(
        self,
    ) -> None:
        for token, reason in (
            ("native-lease-timeout", "set-native-lease-timeout"),
            (
                "native-confirm-mismatch-duration",
                "set-native-confirm-mismatch-duration",
            ),
            ("native-recovery-failed", "set-native-recovery-failed"),
            ("rate-limited", "lease-not-confirmed"),
        ):
            with self.subTest(token=token):
                responses = [
                    status(0, target=0),
                    {"error": token, "result": "error", "schema": 1},
                ]
                clock = FakeClock()
                with self.assertRaises(probe.FrankExpiryProbeError) as caught:
                    probe._run_expiry_probe(
                        lambda _value: responses.pop(0),
                        monotonic=clock.monotonic,
                        wait=clock.wait,
                    )
                self.assertEqual(caught.exception.reason, reason)

    def test_every_service_native_token_has_one_probe_reason(self) -> None:
        for token in sorted(ipc.ERRORS):
            if not token.startswith("native-"):
                continue
            if token.startswith("native-prime-") or token.startswith(
                "native-stop-"
            ):
                # The expiry probe issues neither a prime nor a bare stop
                # during its set, so those tokens cannot answer one; an
                # unexpected one still maps to the bounded
                # lease-not-confirmed fallback.
                continue
            with self.subTest(token=token):
                self.assertIn(
                    "set-{}".format(token),
                    probe.FAILURE_REASONS,
                )

    def test_constants_preserve_watchdog_margin(self) -> None:
        self.assertEqual(probe.PROBE_LEVEL, 1)
        self.assertLessEqual(probe.FIXED_LEASE_SECONDS, 900)
        self.assertGreater(
            probe.CLIENT_LIVENESS_SECONDS,
            probe.FIXED_LEASE_SECONDS,
        )
        self.assertLess(
            probe.EXPIRY_DEADLINE_SECONDS,
            probe.CLIENT_LIVENESS_SECONDS,
        )


if __name__ == "__main__":
    unittest.main()
