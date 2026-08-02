#!/usr/bin/env python3
"""Tests for the fixed attended owned-prime probe."""

from __future__ import annotations

import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pod3_frank_control_ipc as ipc  # noqa: E402
import probe_pod3_frank_prime_once as probe  # noqa: E402


def status(
    *,
    priming: bool = False,
    remaining: int = 0,
    water: bool = True,
) -> dict[str, object]:
    return {
        "available": True,
        "current_level_left": 0,
        "current_level_right": 0,
        "priming": priming,
        "result": "ok",
        "schema": 1,
        "seconds_remaining_left": remaining,
        "seconds_remaining_right": 0,
        "target_level_left": 0,
        "target_level_right": 0,
        "water_level_ok": water,
    }


class PrimeProbeTests(unittest.TestCase):
    def test_success_path_starts_renews_twice_and_confirms_stop(self) -> None:
        responses = [
            status(),
            status(priming=True),
            status(priming=True),
            status(priming=True),
            status(),
        ]
        operations = []
        waits = []

        def request(value):
            operations.append(value.operation)
            return responses.pop(0)

        result = probe._run_prime_probe(request, wait=waits.append)
        self.assertEqual(result["FRANK_PRIME_STATUS"], "pass")
        self.assertEqual(result["FRANK_PRIME_RENEWALS"], "two")
        self.assertEqual(result["FRANK_PRIME_STOP"], "confirmed")
        self.assertEqual(
            operations,
            ["status", "prime", "prime", "prime", "stop-all"],
        )
        self.assertEqual(
            waits,
            [probe.RENEWAL_WAIT_SECONDS] * probe.RENEWAL_COUNT,
        )

    def test_unsafe_or_active_initial_state_never_primes(self) -> None:
        for initial in (
            status(water=False),
            status(remaining=30),
            status(priming=True),
        ):
            with self.subTest(initial=initial):
                operations = []

                def request(value):
                    operations.append(value.operation)
                    return initial

                with self.assertRaises(probe.FrankPrimeProbeError) as caught:
                    probe._run_prime_probe(
                        request,
                        wait=lambda _seconds: None,
                    )
                self.assertEqual(
                    caught.exception.reason,
                    "initial-not-safe",
                )
                self.assertEqual(operations, ["status"])

    def test_start_failures_carry_fixed_identity_free_classes(self) -> None:
        cases = (
            (
                probe.FrankMqttPlatformError("x", reason="timeout"),
                "start-ipc-timeout",
            ),
            (
                probe.FrankMqttPlatformError("x", reason="closed"),
                "start-ipc-closed",
            ),
            (OSError("simulated"), "start-ipc-failed"),
        )
        for error, reason in cases:
            with self.subTest(reason=reason):
                calls = 0

                def request(_value):
                    nonlocal calls
                    calls += 1
                    if calls == 1:
                        return status()
                    raise error

                with self.assertRaises(probe.FrankPrimeProbeError) as caught:
                    probe._run_prime_probe(
                        request,
                        wait=lambda _seconds: None,
                    )
                self.assertEqual(caught.exception.reason, reason)

    def test_served_error_tokens_become_fixed_probe_reasons(self) -> None:
        for token, reason in (
            (
                "native-prime-start-timeout",
                "start-native-prime-start-timeout",
            ),
            (
                "native-prime-confirm-mismatch",
                "start-native-prime-confirm-mismatch",
            ),
            ("native-recovery-failed", "start-native-recovery-failed"),
            ("thermal-active", "start-rejected"),
            ("rate-limited", "start-rejected"),
        ):
            with self.subTest(token=token):
                responses = [
                    status(),
                    {"error": token, "result": "error", "schema": 1},
                ]
                with self.assertRaises(probe.FrankPrimeProbeError) as caught:
                    probe._run_prime_probe(
                        lambda _value: responses.pop(0),
                        wait=lambda _seconds: None,
                    )
                self.assertEqual(caught.exception.reason, reason)

    def test_lapsed_renewal_and_unconfirmed_stop_fail_closed(self) -> None:
        responses = [
            status(),
            status(priming=True),
            status(),
        ]
        with self.assertRaises(probe.FrankPrimeProbeError) as caught:
            probe._run_prime_probe(
                lambda _value: responses.pop(0),
                wait=lambda _seconds: None,
            )
        self.assertEqual(caught.exception.reason, "renew-not-confirmed")

        responses = [
            status(),
            status(priming=True),
            status(priming=True),
            status(priming=True),
            status(priming=True),
        ]
        with self.assertRaises(probe.FrankPrimeProbeError) as caught:
            probe._run_prime_probe(
                lambda _value: responses.pop(0),
                wait=lambda _seconds: None,
            )
        self.assertEqual(caught.exception.reason, "stop-not-confirmed")

    def test_every_prime_error_token_has_one_probe_reason(self) -> None:
        for token in sorted(ipc.ERRORS):
            if not token.startswith("native-prime-") and token not in {
                "native-recovery-failed",
                "native-failed",
            }:
                continue
            with self.subTest(token=token):
                self.assertIn(
                    "start-{}".format(token),
                    probe.FAILURE_REASONS,
                )

    def test_renewal_cadence_fits_inside_the_service_liveness(self) -> None:
        self.assertLess(
            probe.RENEWAL_WAIT_SECONDS,
            probe.PRIME_LIVENESS_SECONDS,
        )
        self.assertEqual(probe.RENEWAL_COUNT, 2)


if __name__ == "__main__":
    unittest.main()
