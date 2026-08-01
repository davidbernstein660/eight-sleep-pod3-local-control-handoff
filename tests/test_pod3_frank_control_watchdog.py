#!/usr/bin/env python3
"""Host-only tests for the independent Frank control watchdog boundary."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import stat
import sys
import tempfile
import threading
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


state = load("pod3_frank_watchdog_state", "pod3_frank_watchdog_state.py")
watchdog = load(
    "run_pod3_frank_control_watchdog",
    "run_pod3_frank_control_watchdog.py",
)


class WatchdogStateTests(unittest.TestCase):
    def _path(self, directory: str) -> pathlib.Path:
        root = pathlib.Path(directory)
        os.chmod(root, 0o700)
        return root / "state.json"

    def test_canonical_state_round_trip_and_exact_invariants(self) -> None:
        values = (
            state.WatchdogState(
                sequence=1,
                state=state.IDLE,
                deadline_monotonic_ms=0,
            ),
            state.WatchdogState(
                sequence=2,
                state=state.UNARMED,
                deadline_monotonic_ms=0,
            ),
            state.WatchdogState(
                sequence=3,
                state=state.ARMED,
                deadline_monotonic_ms=30000,
            ),
            state.WatchdogState(
                sequence=4,
                state=state.UNCERTAIN,
                deadline_monotonic_ms=5000,
            ),
        )
        for value in values:
            with self.subTest(value=value):
                document = state.encode_state(value)
                self.assertEqual(state.parse_state(document), value)
                self.assertLessEqual(len(document), state.MAX_STATE_BYTES)
                self.assertEqual(document.count(b"\n"), 1)
        for invalid in (
            b"",
            b"{}\n",
            b'{"deadline_monotonic_ms":0,"schema":true,'
            b'"sequence":1,"state":"idle"}\n',
            b'{"deadline_monotonic_ms":1,"schema":1,'
            b'"sequence":1,"state":"idle"}\n',
            b'{"deadline_monotonic_ms":0,"schema":1,'
            b'"sequence":1,"state":"armed"}\n',
            b'{"deadline_monotonic_ms":0, "schema":1,'
            b'"sequence":1,"state":"idle"}\n',
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(state.FrankWatchdogStateError):
                    state.parse_state(invalid)

    def test_writer_is_atomic_exact_and_refuses_armed_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._path(directory)
            writer = state.WatchdogStateWriter(
                path,
                expected_uid=os.geteuid(),
                expected_gid=os.getegid(),
            )
            idle = writer.write(state.IDLE, 0)
            armed = writer.write(state.ARMED, 40000)
            observed = os.lstat(path)
            self.assertTrue(stat.S_ISREG(observed.st_mode))
            self.assertEqual(stat.S_IMODE(observed.st_mode), 0o600)
            self.assertEqual(
                state.read_state(
                    path,
                    expected_uid=os.geteuid(),
                    expected_gid=os.getegid(),
                ),
                armed,
            )
            self.assertEqual(armed.sequence, idle.sequence + 1)
            with self.assertRaisesRegex(
                state.FrankWatchdogStateError,
                "not safely idle",
            ):
                state.WatchdogStateWriter(
                    path,
                    expected_uid=os.geteuid(),
                    expected_gid=os.getegid(),
                )

    def test_state_symlink_and_wrong_metadata_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._path(directory)
            target = path.parent / "target"
            target.write_bytes(
                state.encode_state(
                    state.WatchdogState(
                        sequence=1,
                        state=state.IDLE,
                        deadline_monotonic_ms=0,
                    )
                )
            )
            os.chmod(target, 0o600)
            path.symlink_to(target)
            with self.assertRaises(state.FrankWatchdogStateError):
                state.read_state(
                    path,
                    expected_uid=os.geteuid(),
                    expected_gid=os.getegid(),
                )
            self.assertTrue(path.is_symlink())
            os.chmod(path.parent, 0o755)
            with self.assertRaisesRegex(
                state.FrankWatchdogStateError,
                "directory metadata",
            ):
                state.read_state(
                    target,
                    expected_uid=os.geteuid(),
                    expected_gid=os.getegid(),
                )


class IndependentWatchdogTests(unittest.TestCase):
    def test_missing_is_safe_only_before_any_armed_state(self) -> None:
        self.assertEqual(
            watchdog._evaluate_state(
                None,
                last_sequence=0,
                armed_seen=False,
                now_monotonic_ms=1,
            ),
            (0, False),
        )
        with self.assertRaisesRegex(
            watchdog.FrankControlWatchdogTrip,
            "armed-state-missing",
        ):
            watchdog._evaluate_state(
                None,
                last_sequence=2,
                armed_seen=True,
                now_monotonic_ms=1,
            )

    def test_deadline_and_sequence_regression_trip(self) -> None:
        armed = state.WatchdogState(
            sequence=5,
            state=state.ARMED,
            deadline_monotonic_ms=30000,
        )
        self.assertEqual(
            watchdog._evaluate_state(
                armed,
                last_sequence=4,
                armed_seen=False,
                now_monotonic_ms=29999,
            ),
            (5, True),
        )
        with self.assertRaisesRegex(
            watchdog.FrankControlWatchdogTrip,
            "deadline-expired",
        ):
            watchdog._evaluate_state(
                armed,
                last_sequence=5,
                armed_seen=True,
                now_monotonic_ms=30000,
            )
        with self.assertRaisesRegex(
            watchdog.FrankControlWatchdogTrip,
            "sequence-regression",
        ):
            watchdog._evaluate_state(
                state.WatchdogState(
                    sequence=4,
                    state=state.IDLE,
                    deadline_monotonic_ms=0,
                ),
                last_sequence=5,
                armed_seen=True,
                now_monotonic_ms=1,
            )

    def test_positive_idle_record_disarms_after_armed_state(self) -> None:
        last, armed = watchdog._evaluate_state(
            state.WatchdogState(
                sequence=1,
                state=state.ARMED,
                deadline_monotonic_ms=100,
            ),
            last_sequence=0,
            armed_seen=False,
            now_monotonic_ms=1,
        )
        self.assertTrue(armed)
        self.assertEqual(
            watchdog._evaluate_state(
                state.WatchdogState(
                    sequence=2,
                    state=state.IDLE,
                    deadline_monotonic_ms=0,
                ),
                last_sequence=last,
                armed_seen=armed,
                now_monotonic_ms=2,
            ),
            (2, False),
        )
        self.assertEqual(
            watchdog._evaluate_state(
                state.WatchdogState(
                    sequence=3,
                    state=state.UNARMED,
                    deadline_monotonic_ms=0,
                ),
                last_sequence=2,
                armed_seen=False,
                now_monotonic_ms=3,
            ),
            (3, False),
        )

    def test_loop_has_no_renewal_or_dispatch_capability(self) -> None:
        stop = threading.Event()
        records = iter(
            (
                None,
                state.WatchdogState(
                    sequence=1,
                    state=state.IDLE,
                    deadline_monotonic_ms=0,
                ),
            )
        )
        events = []
        waits = 0

        def wait(_seconds):
            nonlocal waits
            events.append("wait")
            waits += 1
            if waits == 2:
                stop.set()
                return True
            return False

        watchdog._run_watchdog(
            stop,
            notify_ready=lambda: events.append("ready"),
            state_reader=lambda: next(records),
            wait=wait,
            monotonic_ms=lambda: 1,
        )
        self.assertEqual(events, ["ready", "wait", "wait"])
        source = (
            SCRIPTS / "run_pod3_frank_control_watchdog.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "FrankController",
            "send_control",
            "set_side_level",
            "duration_request",
            "level_request",
            "systemctl",
            "/dev/i2c",
            "mqtt",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source.lower())


if __name__ == "__main__":
    unittest.main()
