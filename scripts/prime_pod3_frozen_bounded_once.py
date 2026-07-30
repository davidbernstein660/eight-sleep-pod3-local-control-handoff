#!/usr/bin/env python3
"""Run one fixed, bounded prime interval on this Pod's Frozen MCU.

The production helper accepts no arguments. It requires the exact reviewed
Pod platform, masked vendor hardware services, exclusive ownership of
/dev/ttymxc2, a live CRC-valid application stream, and a fresh 0x53
prime-inactive report. It then makes one literal prime-start write, waits no
longer than the source-frozen interval, and makes one literal prime-cancel
write. A handled signal shortens the interval to cancellation.

Once the start write call is entered, cancellation is armed even if that
write returns short or raises with an ambiguous outcome. Start is never
retried and cancel is never retried. Cancel is sent only while the same
application stream remains fresh. If cancel cannot be sent or positively
confirmed, the separately reviewed PCAL P0_0 helper is invoked exactly once
and must prove the exact held-reset readback without using UART. Reset stays
held. Physical power removal is required only if neither stop path is
positively confirmed.

This file contains no frame builder, target, thermal opcode, side selector,
duration argument, service control, generic I2C write surface, or generic
serial endpoint. It must be delivered with pod3_frozen_uart_read_guard.py
and hold_pod3_frozen_reset_once.py. This source does not itself authorize a
live run.
"""

import errno
import datetime
import fcntl
import hashlib
import importlib.util
import os
import pathlib
import select
import signal
import stat
import sys
import termios
import time
from typing import Callable, List, Optional, Sequence, Tuple


def _load_guard_module():
    path = pathlib.Path(__file__).with_name(
        "pod3_frozen_uart_read_guard.py"
    )
    spec = importlib.util.spec_from_file_location(
        "pod3_frozen_uart_guard",
        path,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load reviewed Frozen UART guard")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_reset_hold_module():
    path = pathlib.Path(__file__).with_name(
        "hold_pod3_frozen_reset_once.py"
    )
    spec = importlib.util.spec_from_file_location(
        "pod3_frozen_reset_hold",
        path,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load reviewed Frozen reset helper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GUARD = _load_guard_module()
RESET_HOLD = _load_reset_hold_module()

PRIME_START_FRAME = b"\x7e\x01\x52\xb6\x2b"
PRIME_CANCEL_FRAME = b"\x7e\x02\x52\x01\xfc\x3c"
PRIME_START_FRAME_SHA256 = (
    "8e3dddd9ef1b43cb78007ebe1f9da7f23a07dffbe53a02966b7fa166184e4019"
)
PRIME_CANCEL_FRAME_SHA256 = (
    "ea92e18ded726c0ff065ef825b51a2dd67b81e8112046c59e55de586212e50c7"
)

# Frozen in source: the first run cannot be lengthened from the command line.
PRIME_INTERVAL_SECONDS = 120.0
PRECONDITION_SECONDS = 15.0
POST_CANCEL_SECONDS = 15.0
APPLICATION_FRESHNESS_SECONDS = 12.0
# A new application lock can arrive only with the MCU's roughly ten-second
# telemetry batch. Allow one full reviewed cadence plus scheduling margin.
APPLICATION_RECOVERY_SECONDS = 12.0
POLL_SECONDS = 0.05
WRITE_READY_SECONDS = 1.0
OPERATOR_ACK_SECONDS = 30.0
RESERVOIR_ABORT_ACTION = (
    "WATCH_CONTINUOUSLY_REMOVE_POD_POWER_NOW_IF_LEVEL_APPROACHES_"
    "PUMP_INLET_TOP_UP_BEFORE_ANY_FURTHER_PRIME"
)
RAW_MAX_BYTES = 128 * 1024
READ_CHUNK_BYTES = 4096
APPLICATION_OPCODES = frozenset((0x07, 0x41, 0x53, 0x54, 0x55))
APPLICATION_PAYLOAD_LENGTHS = {
    0x41: 9,
    0x53: 9,
    0x54: 22,
    0x55: 46,
}
PRIME_ACK_PAYLOAD = b"\xd2\x00"

_pending_signal: Optional[int] = None


class PrimeError(RuntimeError):
    """A fail-closed bounded-prime validation or runtime error."""


class ApplicationModeError(PrimeError):
    """A valid frame proves that the stream is not the reviewed application."""


class RecoverableApplicationPayloadError(PrimeError):
    """A known application opcode has a corrupt reviewed payload shape."""


class RecoverableApplicationStreamError(PrimeError):
    """Framing was lost without positive evidence of another MCU mode."""

    def __init__(
        self,
        message: str,
        offset: int,
        recovery_offset: int,
    ):
        super().__init__(message)
        self.offset = offset
        self.recovery_offset = recovery_offset


class PrimeRunError(PrimeError):
    """A prime failure with conservative write-attribution evidence."""

    def __init__(
        self,
        message: str,
        start_write_calls: int,
        start_write_bytes: int,
        cancel_write_calls: int,
        cancel_write_bytes: int,
        cancel_required: bool,
        cancel_confirmed: bool,
        signum: Optional[int] = None,
        data: bytes = b"",
        start_boundary_offset: int = 0,
        cancel_boundary_offset: int = 0,
        observed_active: bool = False,
        elapsed_ms: int = 0,
        termios_before_sha256: str = "",
        termios_after_sha256: str = "",
        reset_required: bool = False,
        reset_fallback_calls: int = 0,
        reset_confirmed: bool = False,
        reset_evidence: bytes = b"",
    ):
        super().__init__(message)
        self.start_write_calls = start_write_calls
        self.start_write_bytes = start_write_bytes
        self.cancel_write_calls = cancel_write_calls
        self.cancel_write_bytes = cancel_write_bytes
        self.cancel_required = cancel_required
        self.cancel_confirmed = cancel_confirmed
        self.signum = signum
        self.data = data
        self.start_boundary_offset = start_boundary_offset
        self.cancel_boundary_offset = cancel_boundary_offset
        self.observed_active = observed_active
        self.elapsed_ms = elapsed_ms
        self.termios_before_sha256 = termios_before_sha256
        self.termios_after_sha256 = termios_after_sha256
        self.reset_required = reset_required
        self.reset_fallback_calls = reset_fallback_calls
        self.reset_confirmed = reset_confirmed
        self.reset_evidence = reset_evidence


def _prestart_handoff_metadata(
    prime_deadline: float,
    wall_time: Optional[float] = None,
    monotonic_now: Optional[float] = None,
) -> List[Tuple[str, str]]:
    """Build the fixed operator timing handoff without touching the UART."""

    if monotonic_now is None:
        monotonic_now = time.monotonic()
    if wall_time is None:
        wall_time = time.time()
    remaining = max(0.0, prime_deadline - monotonic_now)
    expected_cancel = datetime.datetime.fromtimestamp(
        wall_time + remaining,
        datetime.timezone.utc,
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [
        ("P0B_PRESTART_EVIDENCE_VERSION", "1"),
        (
            "P0B_PRESTART_AUTHORIZED_DURATION_SECONDS",
            str(int(PRIME_INTERVAL_SECONDS)),
        ),
        (
            "P0B_PRESTART_MONOTONIC_DEADLINE_NS",
            str(int(round(prime_deadline * 1_000_000_000))),
        ),
        ("P0B_PRESTART_EXPECTED_CANCEL_UTC", expected_cancel),
        (
            "P0B_PRESTART_START_FRAME_SHA256",
            PRIME_START_FRAME_SHA256,
        ),
        (
            "P0B_PRESTART_CANCEL_FRAME_SHA256",
            PRIME_CANCEL_FRAME_SHA256,
        ),
        ("P0B_PRESTART_CANCEL_ARMED", "yes"),
        ("P0B_PRESTART_OPERATOR_ACK_REQUIRED", "yes"),
        (
            "P0B_PRESTART_OWNER_STOPWATCH",
            "START_NOW_FOR_120_SECONDS_AND_EXPECT_AUTOMATIC_CANCEL",
        ),
        (
            "P0B_PRESTART_RESERVOIR_ABORT_ACTION",
            RESERVOIR_ABORT_ACTION,
        ),
        ("P0B_PRESTART_READY", "yes"),
    ]


def _operator_ack_bytes(prime_deadline: float) -> bytes:
    deadline_ns = int(round(prime_deadline * 1_000_000_000))
    return "P0B_OPERATOR_VISIBLE_ACK={}\n".format(deadline_ns).encode(
        "ascii"
    )


def _await_operator_visibility_ack(prime_deadline: float) -> None:
    """Require the laptop to acknowledge the displayed timing record."""

    expected = _operator_ack_bytes(prime_deadline)
    descriptor = sys.stdin.fileno()
    deadline = time.monotonic() + OPERATOR_ACK_SECONDS
    received = bytearray()
    while len(received) < len(expected):
        if _pending_signal is not None:
            raise PrimeError(
                "interrupted during operator-visible timing acknowledgement"
            )
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise PrimeError(
                "operator-visible timing acknowledgement timed out"
            )
        readable, _, _ = select.select(
            [descriptor],
            [],
            [],
            min(POLL_SECONDS, remaining),
        )
        if not readable:
            continue
        chunk = os.read(descriptor, len(expected) - len(received))
        if not chunk:
            raise PrimeError(
                "operator-visible timing acknowledgement reached EOF"
            )
        received.extend(chunk)
    if bytes(received) != expected:
        raise PrimeError(
            "operator-visible timing acknowledgement mismatch"
        )


def _emit_prestart_handoff(prime_deadline: float) -> None:
    """Flush timing, then require the laptop's causal visibility ACK."""

    lines = [
        "{}={}".format(key, value)
        for key, value in _prestart_handoff_metadata(prime_deadline)
    ]
    sys.stderr.write("\n".join(lines) + "\n")
    sys.stderr.flush()
    _await_operator_visibility_ack(prime_deadline)
    sys.stderr.write("P0B_PRESTART_OPERATOR_ACK_RECEIVED=yes\n")
    sys.stderr.flush()


class PrimeResult:
    """Bounded-prime evidence retained only until post-close output."""

    __slots__ = (
        "data",
        "start_boundary_offset",
        "cancel_boundary_offset",
        "observed_active",
        "observed_inactive_after_cancel",
        "start_write_calls",
        "start_write_bytes",
        "cancel_write_calls",
        "cancel_write_bytes",
        "interrupted_signum",
        "elapsed_ms",
        "termios_before_sha256",
        "termios_after_sha256",
    )

    def __init__(
        self,
        data: bytes,
        start_boundary_offset: int,
        cancel_boundary_offset: int,
        observed_active: bool,
        observed_inactive_after_cancel: bool,
        start_write_calls: int,
        start_write_bytes: int,
        cancel_write_calls: int,
        cancel_write_bytes: int,
        interrupted_signum: Optional[int],
        elapsed_ms: int,
        termios_before_sha256: str,
        termios_after_sha256: str,
    ):
        self.data = data
        self.start_boundary_offset = start_boundary_offset
        self.cancel_boundary_offset = cancel_boundary_offset
        self.observed_active = observed_active
        self.observed_inactive_after_cancel = (
            observed_inactive_after_cancel
        )
        self.start_write_calls = start_write_calls
        self.start_write_bytes = start_write_bytes
        self.cancel_write_calls = cancel_write_calls
        self.cancel_write_bytes = cancel_write_bytes
        self.interrupted_signum = interrupted_signum
        self.elapsed_ms = elapsed_ms
        self.termios_before_sha256 = termios_before_sha256
        self.termios_after_sha256 = termios_after_sha256


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _validate_literals() -> None:
    if len(PRIME_START_FRAME) != 5:
        raise PrimeError("reviewed prime-start frame length changed")
    if len(PRIME_CANCEL_FRAME) != 6:
        raise PrimeError("reviewed prime-cancel frame length changed")
    if _sha256_bytes(PRIME_START_FRAME) != PRIME_START_FRAME_SHA256:
        raise PrimeError("reviewed prime-start frame hash mismatch")
    if _sha256_bytes(PRIME_CANCEL_FRAME) != PRIME_CANCEL_FRAME_SHA256:
        raise PrimeError("reviewed prime-cancel frame hash mismatch")


def _assert_frozen_reset_hold() -> bytes:
    """Invoke fixed R-0 and require its exact independent readback."""

    result, metadata = RESET_HOLD._hold_fixed_frozen_reset()
    evidence = bytes(result.raw)
    expected = (
        RESET_HOLD.EXPECTED_PRE_STATE
        + RESET_HOLD.EXPECTED_LATCH_STATE
        + RESET_HOLD.EXPECTED_FINAL_STATE
    )
    if evidence != expected:
        raise PrimeError("automatic reset evidence is not the exact R-0 state")
    required_metadata = {
        "R0_STATUS": "success",
        "R0_DATA_WRITE_TRANSACTIONS": "2",
        "R0_PORT1_REGISTER_DATA_WRITE_BYTES": "0",
        "R0_RESET_FINAL": "output-low-held",
        "R0_COMM_FINAL": "output-low-enabled",
        "R0_FINAL_STATE": RESET_HOLD.EXPECTED_FINAL_STATE.hex(),
    }
    for key, expected_value in required_metadata.items():
        if metadata.get(key) != expected_value:
            raise PrimeError(
                "automatic reset metadata mismatch: {}".format(key)
            )
    return evidence


def _validate_application_payload(payload: bytes) -> None:
    if not payload or (
        payload[0] not in APPLICATION_OPCODES
        and payload != PRIME_ACK_PAYLOAD
    ):
        raise ApplicationModeError(
            "unexpected opcode in application stream"
        )
    if payload[0] == 0x07 and (
        len(payload) < 3
        or payload[1] != len(payload) - 2
        or not payload[2:].startswith(b"FW:")
    ):
        raise ApplicationModeError(
            "non-firmware diagnostic in application stream"
        )
    expected_length = APPLICATION_PAYLOAD_LENGTHS.get(payload[0])
    if expected_length is not None and len(payload) != expected_length:
        raise RecoverableApplicationPayloadError(
            "application payload has invalid reviewed length"
        )
    if payload[0] == 0x53 and payload[1] not in (0, 1):
        raise RecoverableApplicationPayloadError(
            "prime-status payload has invalid reviewed shape"
        )


def _application_frames(raw: bytes) -> List[Tuple[int, int, bytes]]:
    """Strictly parse locked application frames with exact byte boundaries."""

    # Inspect every offset, including bytes before the two-frame lock. The
    # reviewed disable guard cannot be reused here because it intentionally
    # rejects every command response; prime legitimately returns 0xd2 0x00.
    for candidate_offset in range(len(raw)):
        candidate = GUARD._complete_frame_at(raw, candidate_offset)
        if candidate is None:
            continue
        candidate_payload, _candidate_end = candidate
        try:
            _validate_application_payload(candidate_payload)
        except RecoverableApplicationPayloadError as exc:
            raise RecoverableApplicationStreamError(
                str(exc),
                candidate_offset,
                _candidate_end,
            ) from exc
    first_frame_offset = None
    search_end = min(len(raw), GUARD.MAX_INITIAL_FRAGMENT_BYTES + 1)
    for offset in range(search_end):
        first = GUARD._complete_frame_at(raw, offset)
        if first is None:
            continue
        _, next_offset = first
        if GUARD._complete_frame_at(raw, next_offset) is not None:
            first_frame_offset = offset
            break
    if first_frame_offset is None:
        return []

    frames = []
    offset = first_frame_offset
    while offset < len(raw):
        frame_offset = offset
        if raw[offset] != 0x7E:
            raise RecoverableApplicationStreamError(
                "non-frame byte after application synchronization",
                offset,
                offset + 1,
            )
        remaining = len(raw) - offset
        if remaining < 4:
            break
        payload_length = raw[offset + 1]
        end = offset + payload_length + 4
        if end > len(raw):
            break
        parsed = GUARD._complete_frame_at(raw, offset)
        if parsed is None:
            raise RecoverableApplicationStreamError(
                "CRC failure after application synchronization",
                offset,
                end,
            )
        payload, offset = parsed
        try:
            _validate_application_payload(payload)
        except RecoverableApplicationPayloadError as exc:
            raise RecoverableApplicationStreamError(
                str(exc),
                frame_offset,
                offset,
            ) from exc
        frames.append((frame_offset, offset, payload))
    return frames


def _recovery_application_lock(
    raw: bytes,
    search_offset: int,
) -> List[Tuple[int, int, bytes]]:
    """Find two adjacent valid application frames after framing loss.

    Every complete CRC-valid frame in the recovery region is still validated.
    A valid bootloader/unknown frame therefore blocks application cancellation;
    only bytes that cannot form a valid frame are eligible to be skipped.
    """

    start = max(0, search_offset)
    for candidate_offset in range(start, len(raw)):
        candidate = GUARD._complete_frame_at(raw, candidate_offset)
        if candidate is None:
            continue
        candidate_payload, _candidate_end = candidate
        try:
            _validate_application_payload(candidate_payload)
        except RecoverableApplicationPayloadError:
            continue

    for offset in range(start, len(raw)):
        first = GUARD._complete_frame_at(raw, offset)
        if first is None:
            continue
        first_payload, second_offset = first
        try:
            _validate_application_payload(first_payload)
        except RecoverableApplicationPayloadError:
            continue
        second = GUARD._complete_frame_at(raw, second_offset)
        if second is None:
            continue
        second_payload, end = second
        try:
            _validate_application_payload(second_payload)
        except RecoverableApplicationPayloadError:
            continue
        if not any(
            payload[0] in APPLICATION_OPCODES
            for payload in (first_payload, second_payload)
        ):
            continue
        frames = [
            (offset, second_offset, first_payload),
            (second_offset, end, second_payload),
        ]
        cursor = end
        tail_is_clean = True
        while cursor < len(raw):
            if raw[cursor] != 0x7E:
                tail_is_clean = False
                break
            if len(raw) - cursor < 4:
                break
            candidate_end = cursor + raw[cursor + 1] + 4
            if candidate_end > len(raw):
                break
            parsed = GUARD._complete_frame_at(raw, cursor)
            if parsed is None:
                tail_is_clean = False
                break
            payload, candidate_end = parsed
            try:
                _validate_application_payload(payload)
            except RecoverableApplicationPayloadError:
                tail_is_clean = False
                break
            frames.append((cursor, candidate_end, payload))
            cursor = candidate_end
        if tail_is_clean:
            return frames
    return []


def _application_frames_after(
    raw: bytes,
    boundary: int,
) -> List[Tuple[int, int, bytes]]:
    """Strictly parse a fresh segment and retain absolute byte offsets."""

    segment = raw[boundary:]
    return [
        (boundary + start, boundary + end, payload)
        for start, end, payload in _application_frames(segment)
    ]


def _application_payloads(raw: bytes) -> List[bytes]:
    return [payload for _start, _end, payload in _application_frames(raw)]


def _latest_prime_state(payloads: Sequence[bytes]) -> Optional[int]:
    states = [payload[1] for payload in payloads if payload[0] == 0x53]
    if not states:
        return None
    if any(state not in (0, 1) for state in states):
        raise RecoverableApplicationPayloadError(
            "prime-status active byte is not Boolean"
        )
    return states[-1]


def _read_once(
    descriptor: int,
    captured: bytearray,
    timeout: float,
) -> int:
    if len(captured) >= RAW_MAX_BYTES:
        raise PrimeError("bounded raw capture reached byte limit")
    readable, _, _ = select.select(
        [descriptor],
        [],
        [],
        max(0.0, timeout),
    )
    if not readable:
        return 0
    try:
        chunk = os.read(
            descriptor,
            min(READ_CHUNK_BYTES, RAW_MAX_BYTES - len(captured)),
        )
    except BlockingIOError:
        return 0
    except OSError as exc:
        if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
            return 0
        raise
    if chunk:
        captured.extend(chunk)
    return len(chunk)


def _drain_available(descriptor: int, captured: bytearray) -> None:
    while _read_once(descriptor, captured, 0.0):
        pass


def _wait_writable(descriptor: int) -> None:
    _, writable, _ = select.select(
        [],
        [descriptor],
        [],
        WRITE_READY_SECONDS,
    )
    if not writable:
        raise PrimeError("Frozen UART did not become writable")


def _prime_run_error(
    message: str,
    start_write_calls: int,
    start_write_bytes: int,
    cancel_write_calls: int,
    cancel_write_bytes: int,
    cancel_required: bool,
    cancel_confirmed: bool,
    signum: Optional[int],
    data: bytes = b"",
    start_boundary_offset: int = 0,
    cancel_boundary_offset: int = 0,
    observed_active: bool = False,
    elapsed_ms: int = 0,
    termios_before_sha256: str = "",
    termios_after_sha256: str = "",
    reset_required: bool = False,
    reset_fallback_calls: int = 0,
    reset_confirmed: bool = False,
    reset_evidence: bytes = b"",
) -> PrimeRunError:
    return PrimeRunError(
        message,
        start_write_calls,
        start_write_bytes,
        cancel_write_calls,
        cancel_write_bytes,
        cancel_required,
        cancel_confirmed,
        signum=signum,
        data=data,
        start_boundary_offset=start_boundary_offset,
        cancel_boundary_offset=cancel_boundary_offset,
        observed_active=observed_active,
        elapsed_ms=elapsed_ms,
        termios_before_sha256=termios_before_sha256,
        termios_after_sha256=termios_after_sha256,
        reset_required=reset_required,
        reset_fallback_calls=reset_fallback_calls,
        reset_confirmed=reset_confirmed,
        reset_evidence=reset_evidence,
    )


def _prime_once_on_fd(
    descriptor: int,
    *,
    timing_handoff: Callable[[float], None],
    owner_check: Optional[Callable[[], None]] = None,
) -> PrimeResult:
    """Execute one fixed interval and one mandatory cancellation attempt."""

    if (fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE) != os.O_RDWR:
        raise PrimeError("UART descriptor is not read-write")

    global _pending_signal
    original = termios.tcgetattr(descriptor)
    before_digest = GUARD._termios_digest(original)
    configured = GUARD._configured_uart_attributes(original)
    captured = bytearray()
    started = time.monotonic()
    frame_count = 0
    last_application_frame_at: Optional[float] = None
    post_start_application_evidence = False
    start_boundary_offset = 0
    cancel_boundary_offset = 0
    start_write_calls = 0
    start_write_bytes = 0
    cancel_write_calls = 0
    cancel_write_bytes = 0
    cancel_required = False
    cancel_confirmed = False
    reset_required = False
    reset_fallback_calls = 0
    reset_confirmed = False
    reset_evidence = b""
    observed_active = False
    interrupted_signum: Optional[int] = None
    primary_error: Optional[BaseException] = None
    prime_deadline: Optional[float] = None
    restored = []

    def check_owner() -> None:
        if owner_check is not None:
            owner_check()

    def sample_signal() -> None:
        nonlocal interrupted_signum
        if _pending_signal is not None:
            interrupted_signum = _pending_signal

    def observe_new_frames() -> List[Tuple[int, int, bytes]]:
        nonlocal frame_count
        nonlocal last_application_frame_at
        nonlocal post_start_application_evidence
        frames = _application_frames(bytes(captured))
        if len(frames) > frame_count:
            new_frames = frames[frame_count:]
            if any(
                payload[0] in APPLICATION_OPCODES
                for _start, _end, payload in new_frames
            ):
                last_application_frame_at = time.monotonic()
            if any(
                frame_start >= start_boundary_offset
                and payload[0] in APPLICATION_OPCODES
                for frame_start, _frame_end, payload in new_frames
            ):
                post_start_application_evidence = True
            frame_count = len(frames)
            return new_frames
        return []

    def has_post_start_application_evidence() -> bool:
        return cancel_required and post_start_application_evidence

    def recover_application_lock(
        stream_error: RecoverableApplicationStreamError,
    ) -> None:
        """Re-prove application mode after structural framing loss."""

        nonlocal last_application_frame_at
        nonlocal post_start_application_evidence

        recovery_deadline = (
            time.monotonic() + APPLICATION_RECOVERY_SECONDS
        )
        while True:
            check_owner()
            recovered = _recovery_application_lock(
                bytes(captured),
                stream_error.recovery_offset,
            )
            if recovered:
                if not any(
                    frame_start >= start_boundary_offset
                    and payload[0] in APPLICATION_OPCODES
                    for frame_start, _frame_end, payload in recovered
                ):
                    raise PrimeError(
                        "recovered lock lacks post-start application evidence"
                    )
                post_start_application_evidence = True
                last_application_frame_at = time.monotonic()
                return
            now = time.monotonic()
            if now >= recovery_deadline:
                raise PrimeError(
                    "application stream did not re-lock after framing loss"
                )
            _read_once(
                descriptor,
                captured,
                min(
                    POLL_SECONDS,
                    max(0.0, recovery_deadline - now),
                ),
            )
            sample_signal()

    def record_cancellation_error(exc: BaseException) -> None:
        nonlocal primary_error
        if primary_error is None:
            primary_error = exc
        else:
            primary_error = PrimeError(
                "{}; cancellation path also failed: {}".format(
                    primary_error,
                    exc,
                )
            )

    def attempt_cancel_once() -> None:
        """Attempt the sole cancel after fresh post-start mode evidence."""

        nonlocal cancel_boundary_offset
        nonlocal cancel_write_calls, cancel_write_bytes

        if not cancel_required or cancel_write_calls:
            return
        try:
            sample_signal()
            if prime_deadline is None:
                raise PrimeError("prime deadline was not armed")
            if isinstance(primary_error, ApplicationModeError):
                raise PrimeError(
                    "valid non-application evidence blocks application cancel"
                )
            recovering_stream = isinstance(
                primary_error,
                RecoverableApplicationStreamError,
            )
            if recovering_stream:
                recover_application_lock(primary_error)

            evidence_deadline = prime_deadline
            if primary_error is not None:
                evidence_deadline = min(
                    evidence_deadline,
                    time.monotonic() + APPLICATION_RECOVERY_SECONDS,
                )
            while not has_post_start_application_evidence():
                check_owner()
                now = time.monotonic()
                if now >= evidence_deadline:
                    break
                _read_once(
                    descriptor,
                    captured,
                    min(
                        POLL_SECONDS,
                        max(0.0, evidence_deadline - now),
                    ),
                )
                observe_new_frames()
                sample_signal()

            if not has_post_start_application_evidence():
                raise PrimeError(
                    "fresh post-start application evidence was not "
                    "observed; cancel withheld and Pod power must be removed"
                )
            if last_application_frame_at is None or (
                time.monotonic() - last_application_frame_at
                > APPLICATION_FRESHNESS_SECONDS
            ):
                raise PrimeError(
                    "post-start application evidence became stale before "
                    "cancel"
                )

            check_owner()
            _drain_available(descriptor, captured)
            if recovering_stream:
                recovered = _recovery_application_lock(
                    bytes(captured),
                    primary_error.recovery_offset,
                )
                if not recovered:
                    raise PrimeError(
                        "application stream recovery vanished before cancel"
                    )
            else:
                observe_new_frames()
                _application_payloads(bytes(captured))
            _wait_writable(descriptor)
            check_owner()
            sample_signal()
            _drain_available(descriptor, captured)
            if recovering_stream:
                recovered = _recovery_application_lock(
                    bytes(captured),
                    primary_error.recovery_offset,
                )
                if not recovered:
                    raise PrimeError(
                        "application stream recovery vanished at cancel "
                        "boundary"
                    )
            else:
                observe_new_frames()
                _application_payloads(bytes(captured))
            if not has_post_start_application_evidence():
                raise PrimeError(
                    "post-start application evidence vanished before cancel"
                )
            if last_application_frame_at is None or (
                time.monotonic() - last_application_frame_at
                > APPLICATION_FRESHNESS_SECONDS
            ):
                raise PrimeError(
                    "application evidence became stale at cancel write "
                    "boundary"
                )
            # The final parse is also a scheduling boundary. Never send even
            # the fixed cancel after ownership changed during that parse.
            check_owner()

            cancel_boundary_offset = len(captured)
            cancel_write_calls = 1
            cancel_write_bytes = os.write(descriptor, PRIME_CANCEL_FRAME)
            sample_signal()
            if cancel_write_bytes != len(PRIME_CANCEL_FRAME):
                raise PrimeError(
                    "prime-cancel write returned {} of {} bytes".format(
                        cancel_write_bytes,
                        len(PRIME_CANCEL_FRAME),
                    )
                )
        except BaseException as exc:
            record_cancellation_error(exc)

    try:
        termios.tcsetattr(descriptor, termios.TCSANOW, configured)

        precondition_deadline = time.monotonic() + PRECONDITION_SECONDS
        latest_state = None
        while time.monotonic() < precondition_deadline:
            check_owner()
            remaining = precondition_deadline - time.monotonic()
            _read_once(
                descriptor,
                captured,
                min(POLL_SECONDS, max(0.0, remaining)),
            )
            observe_new_frames()
            payloads = _application_payloads(bytes(captured))
            if len(payloads) >= 2:
                if PRIME_ACK_PAYLOAD in payloads:
                    raise PrimeError(
                        "stale prime acknowledgement before start"
                    )
                latest_state = _latest_prime_state(payloads)
                if latest_state == 0:
                    break
            if _pending_signal is not None:
                interrupted_signum = _pending_signal
                raise PrimeError("interrupted before prime start")
        if latest_state != 0:
            raise PrimeError(
                "fresh inactive prime state was not observed; start not sent"
            )

        check_owner()
        _drain_available(descriptor, captured)
        observe_new_frames()
        payloads = _application_payloads(bytes(captured))
        if PRIME_ACK_PAYLOAD in payloads:
            raise PrimeError("stale prime acknowledgement before start")
        if _latest_prime_state(payloads) != 0:
            raise PrimeError(
                "prime state changed before start; start not sent"
            )
        _wait_writable(descriptor)
        check_owner()
        _drain_available(descriptor, captured)
        observe_new_frames()
        payloads = _application_payloads(bytes(captured))
        if PRIME_ACK_PAYLOAD in payloads:
            raise PrimeError("stale prime acknowledgement before start")
        if _latest_prime_state(payloads) != 0:
            raise PrimeError(
                "prime state changed at write boundary; start not sent"
            )
        check_owner()
        if _pending_signal is not None:
            interrupted_signum = _pending_signal
            raise PrimeError("interrupted before prime start")
        prime_deadline = time.monotonic() + PRIME_INTERVAL_SECONDS

        # Arm cancellation before entering the one possibly ambiguous write.
        cancel_required = True
        try:
            timing_handoff(prime_deadline)
            # The handoff can take up to its fixed acknowledgement bound.
            # Re-prove signal, owner, mode, inactive state, and writability;
            # no frame received during the handoff may count as post-start
            # cancellation evidence.
            check_owner()
            if _pending_signal is not None:
                interrupted_signum = _pending_signal
                raise PrimeError("interrupted during pre-start handoff")
            _drain_available(descriptor, captured)
            observe_new_frames()
            payloads = _application_payloads(bytes(captured))
            if PRIME_ACK_PAYLOAD in payloads:
                raise PrimeError(
                    "stale prime acknowledgement during pre-start handoff"
                )
            if _latest_prime_state(payloads) != 0:
                raise PrimeError(
                    "prime state changed during pre-start handoff"
                )
            _wait_writable(descriptor)
            check_owner()
            if _pending_signal is not None:
                interrupted_signum = _pending_signal
                raise PrimeError("interrupted at final start boundary")
            _drain_available(descriptor, captured)
            observe_new_frames()
            payloads = _application_payloads(bytes(captured))
            if PRIME_ACK_PAYLOAD in payloads:
                raise PrimeError(
                    "stale prime acknowledgement at final start boundary"
                )
            if _latest_prime_state(payloads) != 0:
                raise PrimeError(
                    "prime state changed at final start boundary"
                )
            # Parsing itself is a scheduling boundary. Re-prove both
            # ownership and signal state after it, immediately before the
            # start boundary can be attributed.
            check_owner()
            if _pending_signal is not None:
                interrupted_signum = _pending_signal
                raise PrimeError(
                    "interrupted after final pre-start parse"
                )
        except BaseException:
            # The start was not attempted. Clear the runtime obligation so
            # failure evidence does not claim an ambiguous actuation.
            cancel_required = False
            raise

        start_boundary_offset = len(captured)
        # Pre-start frames proved mode for admission, not for cancellation.
        # Cancellation requires application evidence observed after this
        # final post-handoff write boundary.
        post_start_application_evidence = False
        start_write_calls = 1
        try:
            start_write_bytes = os.write(descriptor, PRIME_START_FRAME)
            if start_write_bytes != len(PRIME_START_FRAME):
                raise PrimeError(
                    "prime-start write returned {} of {} bytes".format(
                        start_write_bytes,
                        len(PRIME_START_FRAME),
                    )
                )
        except BaseException as exc:
            primary_error = exc

        # This finally is the load-bearing bounded-stop path. Any exception
        # after the start call is entered still reaches exactly one cancel
        # attempt, provided new post-start application evidence proves mode.
        try:
            if primary_error is None:
                while time.monotonic() < prime_deadline:
                    check_owner()
                    remaining = prime_deadline - time.monotonic()
                    _read_once(
                        descriptor,
                        captured,
                        min(POLL_SECONDS, max(0.0, remaining)),
                    )
                    new_frames = observe_new_frames()
                    if any(
                        frame_start >= start_boundary_offset
                        and payload[0] == 0x53
                        and payload[1] == 1
                        for frame_start, _frame_end, payload in new_frames
                    ):
                        observed_active = True
                    if _pending_signal is not None:
                        interrupted_signum = _pending_signal
                        break
        except BaseException as exc:
            if primary_error is None:
                primary_error = exc
        finally:
            attempt_cancel_once()

        if cancel_write_bytes == len(PRIME_CANCEL_FRAME):
            post_deadline = time.monotonic() + POST_CANCEL_SECONDS
            try:
                while time.monotonic() < post_deadline:
                    sample_signal()
                    check_owner()
                    remaining = post_deadline - time.monotonic()
                    _read_once(
                        descriptor,
                        captured,
                        min(POLL_SECONDS, max(0.0, remaining)),
                    )
                    sample_signal()
                    frames = _application_frames_after(
                        bytes(captured),
                        cancel_boundary_offset,
                    )
                    cancel_acks = [
                        (frame_start, frame_end)
                        for frame_start, frame_end, payload in frames
                        if frame_start >= cancel_boundary_offset
                        and payload == PRIME_ACK_PAYLOAD
                    ]
                    post_cancel_states = [
                        (frame_start, frame_end, payload[1])
                        for frame_start, frame_end, payload in frames
                        if frame_start >= cancel_boundary_offset
                        and payload[0] == 0x53
                    ]
                    if (
                        len(cancel_acks) == 1
                        and post_cancel_states
                        and post_cancel_states[-1][2] == 0
                        and post_cancel_states[-1][0]
                        >= cancel_acks[0][1]
                    ):
                        cancel_confirmed = True
                        break
                sample_signal()
            except BaseException as exc:
                if primary_error is None:
                    primary_error = exc

        sample_signal()
        if primary_error is None:
            frames = _application_frames(bytes(captured))
            start_acks = [
                (frame_start, frame_end)
                for frame_start, frame_end, payload in frames
                if payload == PRIME_ACK_PAYLOAD
                and frame_start >= start_boundary_offset
                and frame_end <= cancel_boundary_offset
            ]
            active_frames = [
                (frame_start, frame_end)
                for frame_start, frame_end, payload in frames
                if frame_start >= start_boundary_offset
                and frame_end <= cancel_boundary_offset
                and payload[0] == 0x53
                and payload[1] == 1
            ]
            cancel_acks = [
                (frame_start, frame_end)
                for frame_start, frame_end, payload in frames
                if payload == PRIME_ACK_PAYLOAD
                and frame_start >= cancel_boundary_offset
            ]
            post_cancel_states = [
                (frame_start, frame_end, payload[1])
                for frame_start, frame_end, payload in frames
                if frame_start >= cancel_boundary_offset
                and payload[0] == 0x53
            ]
            if len(start_acks) != 1 or len(cancel_acks) != 1:
                primary_error = PrimeError(
                    "exact start/cancel acknowledgement pair was not "
                    "observed"
                )
            elif not any(
                active_start >= start_acks[0][1]
                for active_start, _active_end in active_frames
            ):
                primary_error = PrimeError(
                    "prime-active status was not observed after start "
                    "acknowledgement"
                )
            elif (
                not post_cancel_states
                or post_cancel_states[-1][2] != 0
                or post_cancel_states[-1][0] < cancel_acks[0][1]
            ):
                primary_error = PrimeError(
                    "latest post-cancel prime state was not inactive after "
                    "acknowledgement"
                )
            else:
                observed_active = True
                cancel_confirmed = True
    except BaseException as exc:
        if primary_error is None:
            primary_error = exc
    finally:
        # Stop takes priority over UART cleanup. The fallback is not placed
        # behind termios restoration or any further UART-dependent gate.
        reset_required = cancel_required and not cancel_confirmed
        if reset_required:
            if primary_error is None:
                primary_error = PrimeError(
                    "UART cancellation ended without positive stop "
                    "confirmation"
                )
            reset_fallback_calls = 1
            try:
                reset_evidence = _assert_frozen_reset_hold()
                reset_confirmed = True
            except BaseException as exc:
                primary_error = PrimeError(
                    "{}; automatic PCAL P0_0 reset fallback failed: "
                    "{}".format(primary_error, exc)
                )

        restore_error: Optional[BaseException] = None
        try:
            termios.tcsetattr(descriptor, termios.TCSANOW, original)
            restored = termios.tcgetattr(descriptor)
            if restored != original:
                raise PrimeError("termios did not restore byte-for-byte")
        except BaseException as exc:
            restore_error = exc
        if restore_error is not None:
            if primary_error is None:
                primary_error = restore_error
            else:
                primary_error = PrimeError(
                    "{}; termios restoration also failed".format(
                        primary_error
                    )
                )
        sample_signal()

    if primary_error is not None:
        if reset_required and reset_confirmed:
            suffix = (
                "; UART CANCEL NOT POSITIVELY CONFIRMED; "
                "AUTOMATIC PCAL P0_0 RESET HOLD CONFIRMED"
            )
        elif reset_required:
            suffix = (
                "; UART CANCEL AND AUTOMATIC RESET HOLD NOT POSITIVELY "
                "CONFIRMED--REMOVE POD POWER"
            )
        else:
            suffix = ""
        after_digest = (
            GUARD._termios_digest(restored) if restored else ""
        )
        raise _prime_run_error(
            "{}{}".format(primary_error, suffix),
            start_write_calls,
            start_write_bytes,
            cancel_write_calls,
            cancel_write_bytes,
            cancel_required,
            cancel_confirmed,
            interrupted_signum,
            data=bytes(captured),
            start_boundary_offset=start_boundary_offset,
            cancel_boundary_offset=cancel_boundary_offset,
            observed_active=observed_active,
            elapsed_ms=int(
                round((time.monotonic() - started) * 1000)
            ),
            termios_before_sha256=before_digest,
            termios_after_sha256=after_digest,
            reset_required=reset_required,
            reset_fallback_calls=reset_fallback_calls,
            reset_confirmed=reset_confirmed,
            reset_evidence=reset_evidence,
        ) from primary_error

    after_digest = GUARD._termios_digest(restored)
    if after_digest != before_digest:
        raise _prime_run_error(
            "termios digest mismatch after restoration",
            start_write_calls,
            start_write_bytes,
            cancel_write_calls,
            cancel_write_bytes,
            cancel_required,
            cancel_confirmed,
            interrupted_signum,
            data=bytes(captured),
            start_boundary_offset=start_boundary_offset,
            cancel_boundary_offset=cancel_boundary_offset,
            observed_active=observed_active,
            elapsed_ms=int(
                round((time.monotonic() - started) * 1000)
            ),
            termios_before_sha256=before_digest,
            termios_after_sha256=after_digest,
        )
    return PrimeResult(
        data=bytes(captured),
        start_boundary_offset=start_boundary_offset,
        cancel_boundary_offset=cancel_boundary_offset,
        observed_active=observed_active,
        observed_inactive_after_cancel=cancel_confirmed,
        start_write_calls=start_write_calls,
        start_write_bytes=start_write_bytes,
        cancel_write_calls=cancel_write_calls,
        cancel_write_bytes=cancel_write_bytes,
        interrupted_signum=interrupted_signum,
        elapsed_ms=int(round((time.monotonic() - started) * 1000)),
        termios_before_sha256=before_digest,
        termios_after_sha256=after_digest,
    )


def _open_and_prime_fixed_frozen() -> PrimeResult:
    _validate_literals()
    try:
        device_stat = GUARD._validate_fixed_platform()
        GUARD._require_exclusive_owner(device_stat.st_rdev)
    except BaseException as exc:
        raise _prime_run_error(
            str(exc), 0, 0, 0, 0, False, False, _pending_signal
        ) from exc

    descriptor = os.open(
        GUARD.FROZEN_DEVICE,
        os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC,
    )
    result: Optional[PrimeResult] = None
    primary_error: Optional[BaseException] = None
    close_error: Optional[BaseException] = None

    def require_only_this_descriptor() -> None:
        GUARD._require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )

    try:
        opened_stat = os.fstat(descriptor)
        if (
            not stat.S_ISCHR(opened_stat.st_mode)
            or opened_stat.st_rdev != device_stat.st_rdev
        ):
            raise PrimeError("opened Frozen descriptor identity mismatch")
        if (
            fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
        ) != os.O_RDWR:
            raise PrimeError("opened Frozen descriptor is not read-write")
        if not (
            fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC
        ):
            raise PrimeError("opened Frozen descriptor lacks FD_CLOEXEC")
        require_only_this_descriptor()
        result = _prime_once_on_fd(
            descriptor,
            timing_handoff=_emit_prestart_handoff,
            owner_check=require_only_this_descriptor,
        )
    except BaseException as exc:
        primary_error = exc
    finally:
        try:
            os.close(descriptor)
        except BaseException as exc:
            close_error = exc

    if close_error is not None:
        if isinstance(primary_error, PrimeRunError):
            raise _prime_run_error(
                "{}; Frozen descriptor close also failed".format(
                    primary_error
                ),
                primary_error.start_write_calls,
                primary_error.start_write_bytes,
                primary_error.cancel_write_calls,
                primary_error.cancel_write_bytes,
                primary_error.cancel_required,
                primary_error.cancel_confirmed,
                primary_error.signum,
                data=primary_error.data,
                start_boundary_offset=(
                    primary_error.start_boundary_offset
                ),
                cancel_boundary_offset=(
                    primary_error.cancel_boundary_offset
                ),
                observed_active=primary_error.observed_active,
                elapsed_ms=primary_error.elapsed_ms,
                termios_before_sha256=(
                    primary_error.termios_before_sha256
                ),
                termios_after_sha256=(
                    primary_error.termios_after_sha256
                ),
                reset_required=primary_error.reset_required,
                reset_fallback_calls=(
                    primary_error.reset_fallback_calls
                ),
                reset_confirmed=primary_error.reset_confirmed,
                reset_evidence=primary_error.reset_evidence,
            ) from close_error
        if result is not None:
            raise _prime_run_error(
                "Frozen descriptor close failed after bounded prime",
                result.start_write_calls,
                result.start_write_bytes,
                result.cancel_write_calls,
                result.cancel_write_bytes,
                True,
                result.observed_inactive_after_cancel,
                result.interrupted_signum,
                data=result.data,
                start_boundary_offset=result.start_boundary_offset,
                cancel_boundary_offset=result.cancel_boundary_offset,
                observed_active=result.observed_active,
                elapsed_ms=result.elapsed_ms,
                termios_before_sha256=result.termios_before_sha256,
                termios_after_sha256=result.termios_after_sha256,
            ) from close_error
        if primary_error is None:
            primary_error = close_error

    if primary_error is not None:
        if isinstance(primary_error, PrimeRunError):
            raise primary_error
        raise _prime_run_error(
            str(primary_error),
            0,
            0,
            0,
            0,
            False,
            False,
            _pending_signal,
        ) from primary_error
    if result is None:
        raise PrimeError("bounded prime produced no result")
    try:
        GUARD._require_exclusive_owner(device_stat.st_rdev)
    except BaseException as exc:
        raise _prime_run_error(
            "post-close owner check failed: {}".format(exc),
            result.start_write_calls,
            result.start_write_bytes,
            result.cancel_write_calls,
            result.cancel_write_bytes,
            True,
            result.observed_inactive_after_cancel,
            result.interrupted_signum,
            data=result.data,
            start_boundary_offset=result.start_boundary_offset,
            cancel_boundary_offset=result.cancel_boundary_offset,
            observed_active=result.observed_active,
            elapsed_ms=result.elapsed_ms,
            termios_before_sha256=result.termios_before_sha256,
            termios_after_sha256=result.termios_after_sha256,
        ) from exc
    return result


def _install_signal_handlers():
    previous = {}

    def request_cancel(signum, _frame):
        global _pending_signal
        if _pending_signal is None:
            _pending_signal = signum

    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        previous[signum] = signal.getsignal(signum)
        signal.signal(signum, request_cancel)
    return previous


def _restore_signal_handlers(previous) -> None:
    for signum, handler in previous.items():
        signal.signal(signum, handler)


def _ascii_metadata_value(value: object) -> str:
    """Render one metadata value as printable, single-line ASCII."""

    text = str(value).encode(
        "ascii",
        errors="backslashreplace",
    ).decode("ascii")
    rendered = []
    for character in text:
        codepoint = ord(character)
        if character in "\r\n\t":
            rendered.append(" ")
        elif 0x20 <= codepoint <= 0x7E:
            rendered.append(character)
        else:
            rendered.append("\\x{:02x}".format(codepoint))
    return "".join(rendered)


def _print_failure(exc: PrimeRunError) -> None:
    metadata = {
        "P0B_STATUS": "failed",
        "P0B_FAILURE_EVIDENCE_VERSION": "2",
        "P0B_DEVICE": GUARD.FROZEN_DEVICE,
        "P0B_PRIME_INTERVAL_MS": str(
            int(PRIME_INTERVAL_SECONDS * 1000)
        ),
        "P0B_START_FRAME_SHA256": PRIME_START_FRAME_SHA256,
        "P0B_CANCEL_FRAME_SHA256": PRIME_CANCEL_FRAME_SHA256,
        "P0B_START_WRITE_CALLS": str(exc.start_write_calls),
        "P0B_START_WRITE_BYTES": str(exc.start_write_bytes),
        "P0B_CANCEL_WRITE_CALLS": str(exc.cancel_write_calls),
        "P0B_CANCEL_WRITE_BYTES": str(exc.cancel_write_bytes),
        "P0B_CANCEL_REQUIRED": (
            "yes" if exc.cancel_required else "no"
        ),
        "P0B_CANCEL_CONFIRMED": (
            "yes" if exc.cancel_confirmed else "no"
        ),
        "P0B_ACTIVE_OBSERVED": (
            "yes" if exc.observed_active else "no"
        ),
        "P0B_INACTIVE_AFTER_CANCEL_OBSERVED": (
            "yes" if exc.cancel_confirmed else "no"
        ),
        "P0B_RESET_REQUIRED": (
            "yes" if exc.reset_required else "no"
        ),
        "P0B_RESET_FALLBACK_CALLS": str(
            exc.reset_fallback_calls
        ),
        "P0B_RESET_CONFIRMED": (
            "yes" if exc.reset_confirmed else "no"
        ),
        "P0B_RESET_EVIDENCE_HEX": exc.reset_evidence.hex(),
        "P0B_RESET_EVIDENCE_SHA256": (
            _sha256_bytes(exc.reset_evidence)
            if exc.reset_evidence
            else ""
        ),
        "P0B_STOP_CONFIRMED": (
            "yes"
            if exc.cancel_confirmed or exc.reset_confirmed
            else "no"
        ),
        "P0B_INTERRUPTED_SIGNAL": str(exc.signum or 0),
        "P0B_ELAPSED_MS": str(exc.elapsed_ms),
        "P0B_RAW_BYTES": str(len(exc.data)),
        "P0B_RAW_SHA256": _sha256_bytes(exc.data),
        "P0B_START_BOUNDARY_OFFSET": str(
            exc.start_boundary_offset
        ),
        "P0B_CANCEL_BOUNDARY_OFFSET": str(
            exc.cancel_boundary_offset
        ),
        "P0B_TERMIOS_BEFORE_SHA256": (
            exc.termios_before_sha256
        ),
        "P0B_TERMIOS_AFTER_SHA256": (
            exc.termios_after_sha256
        ),
        "P0B_ERROR": _ascii_metadata_value(exc),
    }
    for key in sorted(metadata):
        print(
            "{}={}".format(key, _ascii_metadata_value(metadata[key])),
            file=sys.stderr,
        )


def main() -> int:
    if len(sys.argv) != 1:
        _print_failure(
            _prime_run_error(
                "production helper accepts no arguments",
                0,
                0,
                0,
                0,
                False,
                False,
                None,
            )
        )
        return 64

    global _pending_signal
    _pending_signal = None
    previous = _install_signal_handlers()
    handlers_active = True
    try:
        try:
            result = _open_and_prime_fixed_frozen()
        except PrimeRunError as exc:
            signal_snapshot = exc.signum or _pending_signal
            _restore_signal_handlers(previous)
            handlers_active = False
            _print_failure(exc)
            sys.stderr.flush()
            sys.stdout.buffer.write(exc.data)
            sys.stdout.buffer.flush()
            return (
                128 + signal_snapshot
                if signal_snapshot is not None
                else 1
            )
        except BaseException as exc:
            signal_snapshot = _pending_signal
            wrapped = _prime_run_error(
                str(exc), 0, 0, 0, 0, False, False, signal_snapshot
            )
            _restore_signal_handlers(previous)
            handlers_active = False
            _print_failure(wrapped)
            sys.stderr.flush()
            sys.stdout.buffer.write(wrapped.data)
            sys.stdout.buffer.flush()
            return (
                128 + signal_snapshot
                if signal_snapshot is not None
                else 1
            )

        if (
            _pending_signal is not None
            and result.interrupted_signum is None
        ):
            result.interrupted_signum = _pending_signal
        signal_snapshot = result.interrupted_signum

        # This is the explicit attribution cutoff. Evidence emission runs
        # under the caller's original handlers, and this immutable snapshot
        # controls both metadata and the normal return code.
        _restore_signal_handlers(previous)
        handlers_active = False
        metadata = {
            "P0B_STATUS": "success",
            "P0B_DEVICE": GUARD.FROZEN_DEVICE,
            "P0B_PRIME_INTERVAL_MS": str(
                int(PRIME_INTERVAL_SECONDS * 1000)
            ),
            "P0B_START_FRAME_SHA256": PRIME_START_FRAME_SHA256,
            "P0B_CANCEL_FRAME_SHA256": PRIME_CANCEL_FRAME_SHA256,
            "P0B_START_WRITE_CALLS": str(result.start_write_calls),
            "P0B_START_WRITE_BYTES": str(result.start_write_bytes),
            "P0B_CANCEL_WRITE_CALLS": str(result.cancel_write_calls),
            "P0B_CANCEL_WRITE_BYTES": str(result.cancel_write_bytes),
            "P0B_ACTIVE_OBSERVED": (
                "yes" if result.observed_active else "no"
            ),
            "P0B_INACTIVE_AFTER_CANCEL_OBSERVED": (
                "yes" if result.observed_inactive_after_cancel else "no"
            ),
            "P0B_RESET_REQUIRED": "no",
            "P0B_RESET_FALLBACK_CALLS": "0",
            "P0B_RESET_CONFIRMED": "no",
            "P0B_RESET_EVIDENCE_HEX": "",
            "P0B_RESET_EVIDENCE_SHA256": "",
            "P0B_STOP_CONFIRMED": "yes",
            "P0B_INTERRUPTED_SIGNAL": str(
                signal_snapshot or 0
            ),
            "P0B_ELAPSED_MS": str(result.elapsed_ms),
            "P0B_RAW_BYTES": str(len(result.data)),
            "P0B_RAW_SHA256": _sha256_bytes(result.data),
            "P0B_START_BOUNDARY_OFFSET": str(
                result.start_boundary_offset
            ),
            "P0B_CANCEL_BOUNDARY_OFFSET": str(
                result.cancel_boundary_offset
            ),
            "P0B_TERMIOS_BEFORE_SHA256": (
                result.termios_before_sha256
            ),
            "P0B_TERMIOS_AFTER_SHA256": result.termios_after_sha256,
        }
        for key in sorted(metadata):
            print("{}={}".format(key, metadata[key]), file=sys.stderr)
        sys.stderr.flush()
        sys.stdout.buffer.write(result.data)
        sys.stdout.buffer.flush()
        if signal_snapshot is not None:
            return 128 + signal_snapshot
        return 0
    finally:
        if handlers_active:
            _restore_signal_handlers(previous)


if __name__ == "__main__":
    raise SystemExit(main())
