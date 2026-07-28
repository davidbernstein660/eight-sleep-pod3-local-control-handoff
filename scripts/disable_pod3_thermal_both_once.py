#!/usr/bin/env python3
"""Send one fixed two-side thermal-disable pair to this Pod's Frozen MCU.

Production execution accepts no arguments and opens exactly /dev/ttymxc2.
The application emits unsolicited telemetry, so this helper deliberately
does not require a quiet line. It observes and CRC-validates an application
stream first, rejects any pre-existing 0xc0 response, drains and revalidates
pending input, records one write boundary, makes exactly one write call with
the literal reviewed 18-byte disable pair, then receives for a fixed window.
One continuous raw stream is retained so a periodic frame may safely straddle
the write boundary. Raw bytes are emitted only after exact termios restoration
and descriptor close; metadata is emitted on stderr.

Both commands carry enabled=0 and a parked target of 27.00 C. There is no
enabled command, prime, pump, reset, I2C, service-control, frame builder,
opcode parameter, payload parameter, or retry. O_RDWR is inherently
transmit-capable; the safety boundary is one hash-pinned literal, one
os.write call, and the absence of every other transmit surface.

This source does not authorize a live run.
"""

import copy
import errno
import fcntl
import glob
import hashlib
import json
import os
import select
import signal
import stat
import sys
import termios
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple


FROZEN_DEVICE = "/dev/ttymxc2"
FROZEN_SYSFS_DEVICE = (
    "/sys/devices/platform/soc@0/soc@0:bus@30800000/30880000.serial"
)
FROZEN_DRIVER = "imx-uart"
FROZEN_MAJOR = 207
FROZEN_MINOR = 18
FROZEN_BAUD = termios.B38400
FROZEN_MACHINE_JSON = "/opt/eight/config/machine.json"
FROZEN_MACHINE_JSON_SHA256 = (
    "e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470"
)
EXPECTED_ROOT = "/dev/mmcblk2p1"
CAPYBARA_MASK = "/etc/systemd/system/capybara.service"
FRANK_MASK = "/etc/systemd/system/frank.service"
FORBIDDEN_HARDWARE_EXECUTABLES = (
    "Eight.Capybara",
    "frankenfirmware",
)

# Full literal frames: disable left, then disable right, both parked at 27 C.
DISABLE_FRAMES = (
    b"\x7e\x05\x40\x00\x00\x0a\x8c\x5f\x69"
    b"\x7e\x05\x40\x01\x00\x0a\x8c\x29\xdd"
)
DISABLE_FRAMES_SHA256 = (
    "9e6c69bb74eed11514a0834315ad4eeea64d814dcd95292f35099e115514d751"
)
PRE_BASELINE_SECONDS = 12.0
PRE_FRESHNESS_SECONDS = 12.0
POST_RESPONSE_SECONDS = 5.0
RAW_MAX_BYTES = 128 * 1024
READ_CHUNK_BYTES = 4096
POLL_SECONDS = 0.05
WRITE_READY_SECONDS = 1.0
MAX_INITIAL_FRAGMENT_BYTES = 258
APPLICATION_PRE_OPCODES = frozenset((0x07, 0x41, 0x53, 0x54, 0x55))


class ThermalDisableError(RuntimeError):
    """A fail-closed disable, validation, or cleanup error."""


class ThermalDisableInterrupted(ThermalDisableError):
    """A handled signal interrupted the disable."""

    def __init__(self, signum: int):
        super().__init__("disable interrupted by signal {}".format(signum))
        self.signum = signum


class ThermalDisableRunError(ThermalDisableError):
    """A disable failure carrying conservative transmit-attribution evidence."""

    def __init__(
        self,
        message: str,
        transmit_state: str,
        write_calls: int,
        write_bytes: int,
        signum: Optional[int] = None,
    ):
        super().__init__(message)
        self.transmit_state = transmit_state
        self.write_calls = write_calls
        self.write_bytes = write_bytes
        self.signum = signum


class ThermalDisableResult:
    """Minimal fixed-disable result without optional target modules."""

    __slots__ = (
        "data",
        "write_boundary_offset",
        "baseline_boundary_offset",
        "freshness_boundary_offset",
        "baseline_complete_frames",
        "freshness_complete_frames",
        "pre_complete_frames",
        "pre_initial_fragment_bytes",
        "pre_trailing_partial_bytes",
        "elapsed_ms",
        "stop_reason",
        "write_calls",
        "write_bytes",
        "termios_before_sha256",
        "termios_after_sha256",
    )

    def __init__(
        self,
        data: bytes,
        write_boundary_offset: int,
        baseline_boundary_offset: int,
        freshness_boundary_offset: int,
        baseline_complete_frames: int,
        freshness_complete_frames: int,
        pre_complete_frames: int,
        pre_initial_fragment_bytes: int,
        pre_trailing_partial_bytes: int,
        elapsed_ms: int,
        stop_reason: str,
        write_calls: int,
        write_bytes: int,
        termios_before_sha256: str,
        termios_after_sha256: str,
    ):
        self.data = data
        self.write_boundary_offset = write_boundary_offset
        self.baseline_boundary_offset = baseline_boundary_offset
        self.freshness_boundary_offset = freshness_boundary_offset
        self.baseline_complete_frames = baseline_complete_frames
        self.freshness_complete_frames = freshness_complete_frames
        self.pre_complete_frames = pre_complete_frames
        self.pre_initial_fragment_bytes = pre_initial_fragment_bytes
        self.pre_trailing_partial_bytes = pre_trailing_partial_bytes
        self.elapsed_ms = elapsed_ms
        self.stop_reason = stop_reason
        self.write_calls = write_calls
        self.write_bytes = write_bytes
        self.termios_before_sha256 = termios_before_sha256
        self.termios_after_sha256 = termios_after_sha256


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _crc_ccitt_1d0f(payload: bytes) -> int:
    """CRC used only to validate received frames; no frame builder exists."""

    crc = 0x1D0F
    for value in payload:
        crc ^= value << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _read_text(path: str) -> str:
    return _read_bytes(path).decode("utf-8")


def _normalize_termios(value):
    if isinstance(value, bytes):
        return {"bytes_hex": value.hex()}
    if isinstance(value, (list, tuple)):
        return [_normalize_termios(item) for item in value]
    return value


def _termios_digest(attributes: Sequence) -> str:
    encoded = json.dumps(
        _normalize_termios(attributes),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return _sha256_bytes(encoded)


def _configured_disable_attributes(original: Sequence) -> List:
    configured = copy.deepcopy(list(original))
    configured[0] = 0
    configured[1] = 0
    configured[2] &= ~(
        termios.CSIZE
        | termios.PARENB
        | termios.PARODD
        | termios.CSTOPB
        | termios.HUPCL
        | getattr(termios, "CRTSCTS", 0)
    )
    configured[2] |= termios.CS8 | termios.CREAD | termios.CLOCAL
    configured[3] = 0
    configured[4] = FROZEN_BAUD
    configured[5] = FROZEN_BAUD
    configured[6][termios.VMIN] = 0
    configured[6][termios.VTIME] = 0
    return configured


def _validate_fixed_platform() -> os.stat_result:
    if os.geteuid() != 0:
        raise ThermalDisableError("live helper must run as root")
    if len(sys.argv) != 1:
        raise ThermalDisableError("production helper accepts no arguments")
    if len(DISABLE_FRAMES) != 18:
        raise ThermalDisableError("reviewed disable frame-pair length changed")
    if _sha256_bytes(DISABLE_FRAMES) != DISABLE_FRAMES_SHA256:
        raise ThermalDisableError("reviewed disable frame-pair hash mismatch")

    command_line = _read_text("/proc/cmdline").split()
    if "root={}".format(EXPECTED_ROOT) not in command_line:
        raise ThermalDisableError("live root is not exact reviewed slot A")

    for mask_path, unit_name in (
        (CAPYBARA_MASK, "capybara.service"),
        (FRANK_MASK, "frank.service"),
    ):
        if (
            not os.path.islink(mask_path)
            or os.readlink(mask_path) != "/dev/null"
        ):
            raise ThermalDisableError(
                "{} is not exactly masked".format(unit_name)
            )

    machine_data = _read_bytes(FROZEN_MACHINE_JSON)
    if _sha256_bytes(machine_data) != FROZEN_MACHINE_JSON_SHA256:
        raise ThermalDisableError("slot-A machine.json hash mismatch")
    try:
        machine = json.loads(machine_data.decode("utf-8"))
        frozen_port = machine["A00"]["frozenPort"]
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise ThermalDisableError("machine.json Frozen mapping is unreadable") from exc
    if frozen_port != FROZEN_DEVICE:
        raise ThermalDisableError("machine.json Frozen port mismatch")

    device_lstat = os.lstat(FROZEN_DEVICE)
    if not stat.S_ISCHR(device_lstat.st_mode):
        raise ThermalDisableError("Frozen path is not a direct character device")
    if stat.S_ISLNK(device_lstat.st_mode):
        raise ThermalDisableError("Frozen path must not be a symlink")
    if (
        os.major(device_lstat.st_rdev) != FROZEN_MAJOR
        or os.minor(device_lstat.st_rdev) != FROZEN_MINOR
    ):
        raise ThermalDisableError("Frozen character-device identity mismatch")

    sysfs_device = os.path.realpath("/sys/class/tty/ttymxc2/device")
    if sysfs_device != FROZEN_SYSFS_DEVICE:
        raise ThermalDisableError("Frozen sysfs device mismatch")
    driver = os.path.basename(
        os.path.realpath("/sys/class/tty/ttymxc2/device/driver")
    )
    if driver != FROZEN_DRIVER:
        raise ThermalDisableError("Frozen UART driver mismatch")

    return device_lstat


def _matching_descriptors(
    process_dir: str,
    target_rdev: int,
    excluded_descriptors: Sequence[int] = (),
) -> List[int]:
    excluded = set(excluded_descriptors)
    matches = []
    for descriptor_path in glob.glob(os.path.join(process_dir, "fd", "*")):
        try:
            descriptor = int(os.path.basename(descriptor_path))
        except ValueError:
            continue
        if descriptor in excluded:
            continue
        try:
            descriptor_stat = os.stat(descriptor_path)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if (
            stat.S_ISCHR(descriptor_stat.st_mode)
            and descriptor_stat.st_rdev == target_rdev
        ):
            matches.append(descriptor)
    return sorted(matches)


def _find_other_owners(target_rdev: int, excluded_pid: int) -> List[int]:
    owners = set()
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            pid = int(os.path.basename(process_dir))
        except ValueError:
            continue
        if pid == excluded_pid:
            continue
        if _matching_descriptors(process_dir, target_rdev):
            owners.add(pid)
    return sorted(owners)


def _require_vendor_hardware_processes_absent() -> None:
    matches = []
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            executable = os.path.basename(
                os.path.realpath(os.path.join(process_dir, "exe"))
            )
        except (FileNotFoundError, PermissionError):
            continue
        if executable in FORBIDDEN_HARDWARE_EXECUTABLES:
            matches.append(process_dir)
    if matches:
        raise ThermalDisableError(
            "a forbidden vendor hardware process is running (count={})".format(
                len(matches)
            )
        )


def _require_exclusive_owner(
    target_rdev: int,
    allowed_self_descriptors: Sequence[int] = (),
) -> None:
    _require_vendor_hardware_processes_absent()

    unexpected_self = _matching_descriptors(
        "/proc/self",
        target_rdev,
        excluded_descriptors=allowed_self_descriptors,
    )
    if unexpected_self:
        raise ThermalDisableError(
            "current process has an unexpected Frozen UART descriptor "
            "(count={})".format(len(unexpected_self))
        )

    owners = _find_other_owners(target_rdev, os.getpid())
    if owners:
        raise ThermalDisableError(
            "Frozen UART is owned by another process (count={})".format(
                len(owners)
            )
        )


def _complete_frame_at(raw: bytes, offset: int):
    if offset >= len(raw) or raw[offset] != 0x7E:
        return None
    if len(raw) - offset < 4:
        return None
    payload_length = raw[offset + 1]
    end = offset + payload_length + 4
    if end > len(raw):
        return None
    payload = raw[offset + 2 : offset + 2 + payload_length]
    observed_crc = int.from_bytes(raw[end - 2 : end], "big")
    if observed_crc != _crc_ccitt_1d0f(payload):
        return None
    return payload, end


def _require_no_forbidden_complete_preframe(raw: bytes) -> None:
    """Inspect every offset, including bytes skipped before two-frame lock."""

    for offset in range(len(raw)):
        parsed = _complete_frame_at(raw, offset)
        if parsed is None:
            continue
        payload, _ = parsed
        if not payload or payload[0] not in APPLICATION_PRE_OPCODES:
            raise ThermalDisableError(
                "forbidden complete frame before disable; not sent"
            )
        if payload[0] == 0x07 and (
            len(payload) < 3
            or payload[1] != len(payload) - 2
            or not payload[2:].startswith(b"FW:")
        ):
            raise ThermalDisableError(
                "non-firmware diagnostic before disable; not sent"
            )


def _parse_pretransmit_application(raw: bytes) -> Tuple[int, int, int]:
    """Require a strict active-application stream and no stale response.

    One bounded opening fragment and one incomplete closing fragment are
    allowed. Synchronization needs two consecutive valid frames. Once locked,
    every complete frame is CRC-checked and no re-synchronization occurs.
    """

    _require_no_forbidden_complete_preframe(raw)

    first_frame_offset = None
    search_end = min(len(raw), MAX_INITIAL_FRAGMENT_BYTES + 1)
    for offset in range(search_end):
        first = _complete_frame_at(raw, offset)
        if first is None:
            continue
        _, next_offset = first
        if _complete_frame_at(raw, next_offset) is not None:
            first_frame_offset = offset
            break
    if first_frame_offset is None:
        raise ThermalDisableError(
            "no two-frame application lock before disable; not sent"
        )

    complete_frames = 0
    application_evidence = 0
    offset = first_frame_offset
    trailing_partial_bytes = 0
    while offset < len(raw):
        if raw[offset] != 0x7E:
            raise ThermalDisableError(
                "non-frame byte after pre-disable synchronization; not sent"
            )
        remaining = len(raw) - offset
        if remaining < 4:
            trailing_partial_bytes = remaining
            break
        payload_length = raw[offset + 1]
        end = offset + payload_length + 4
        if end > len(raw):
            trailing_partial_bytes = remaining
            break
        parsed = _complete_frame_at(raw, offset)
        if parsed is None:
            raise ThermalDisableError(
                "CRC failure after pre-disable synchronization; not sent"
            )
        payload, offset = parsed
        complete_frames += 1
        if not payload or payload[0] not in APPLICATION_PRE_OPCODES:
            raise ThermalDisableError(
                "unexpected pre-disable opcode; not sent"
            )
        if payload[0] == 0x07 and (
            len(payload) < 3
            or payload[1] != len(payload) - 2
            or not payload[2:].startswith(b"FW:")
        ):
            raise ThermalDisableError(
                "non-firmware diagnostic before disable; not sent"
            )
        application_evidence += payload[0] in (0x41, 0x53, 0x54, 0x55)

    if complete_frames < 2 or application_evidence == 0:
        raise ThermalDisableError(
            "insufficient application-mode evidence before disable; not sent"
        )
    return (
        complete_frames,
        first_frame_offset,
        trailing_partial_bytes,
    )


def _read_available(
    descriptor: int,
    captured: bytearray,
    max_bytes: int,
) -> int:
    added = 0
    while True:
        if len(captured) >= max_bytes:
            return added
        readable, _, _ = select.select([descriptor], [], [], 0)
        if not readable:
            return added
        try:
            chunk = os.read(
                descriptor,
                min(READ_CHUNK_BYTES, max_bytes - len(captured)),
            )
        except BlockingIOError:
            return added
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                return added
            raise
        if not chunk:
            return added
        captured.extend(chunk)
        added += len(chunk)


def _capture_until(
    descriptor: int,
    captured: bytearray,
    duration_seconds: float,
    max_bytes: int,
    owner_check: Optional[Callable[[], None]],
) -> str:
    deadline = time.monotonic() + duration_seconds
    while True:
        if owner_check is not None:
            owner_check()
        if len(captured) >= max_bytes:
            return "byte_limit"
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return "timeout"
        readable, _, _ = select.select(
            [descriptor],
            [],
            [],
            min(POLL_SECONDS, remaining),
        )
        if not readable:
            continue
        try:
            chunk = os.read(
                descriptor,
                min(READ_CHUNK_BYTES, max_bytes - len(captured)),
            )
        except BlockingIOError:
            continue
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                continue
            raise
        if chunk:
            captured.extend(chunk)


def _disable_transmit_state(
    write_call_started: bool,
    write_call_returned: bool,
    write_bytes: int,
) -> str:
    if not write_call_started:
        return "not-sent"
    if not write_call_returned:
        return "write-outcome-unknown"
    if write_bytes == len(DISABLE_FRAMES):
        return "one-complete-write"
    return "short-write-returned"


def _disable_run_error(
    message: str,
    cause: BaseException,
    write_call_started: bool,
    write_call_returned: bool,
    write_calls: int,
    write_bytes: int,
) -> ThermalDisableRunError:
    signum = cause.signum if isinstance(cause, ThermalDisableInterrupted) else None
    return ThermalDisableRunError(
        message,
        _disable_transmit_state(
            write_call_started,
            write_call_returned,
            write_bytes,
        ),
        write_calls,
        write_bytes,
        signum=signum,
    )


def _disable_once_on_fd(
    descriptor: int,
    owner_check: Optional[Callable[[], None]] = None,
) -> ThermalDisableResult:
    access_mode = fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
    if access_mode != os.O_RDWR:
        raise ThermalDisableError("UART descriptor is not read-write")

    original = termios.tcgetattr(descriptor)
    before_digest = _termios_digest(original)
    configured = _configured_disable_attributes(original)
    captured = bytearray()
    started = time.monotonic()
    stop_reason = "timeout"
    write_boundary_offset = 0
    baseline_boundary_offset = 0
    freshness_boundary_offset = 0
    baseline_complete_frames = 0
    freshness_complete_frames = 0
    pre_complete_frames = 0
    pre_initial_fragment_bytes = 0
    pre_trailing_partial_bytes = 0
    write_calls = 0
    write_bytes = 0
    write_call_started = False
    write_call_returned = False
    primary_error: Optional[BaseException] = None

    try:
        termios.tcsetattr(descriptor, termios.TCSANOW, configured)
        pre_stop_reason = _capture_until(
            descriptor,
            captured,
            PRE_BASELINE_SECONDS,
            RAW_MAX_BYTES,
            owner_check,
        )
        if pre_stop_reason != "timeout":
            raise ThermalDisableError(
                "pre-disable observation reached byte cap; not sent"
            )
        (
            baseline_complete_frames,
            pre_initial_fragment_bytes,
            pre_trailing_partial_bytes,
        ) = _parse_pretransmit_application(bytes(captured))
        baseline_boundary_offset = len(captured)

        fresh_stop_reason = _capture_until(
            descriptor,
            captured,
            PRE_FRESHNESS_SECONDS,
            RAW_MAX_BYTES,
            owner_check,
        )
        if fresh_stop_reason != "timeout":
            raise ThermalDisableError(
                "pre-disable freshness observation reached byte cap; not sent"
            )
        (
            freshness_complete_frames,
            pre_initial_fragment_bytes,
            pre_trailing_partial_bytes,
        ) = _parse_pretransmit_application(bytes(captured))
        freshness_boundary_offset = len(captured)
        if freshness_complete_frames <= baseline_complete_frames:
            raise ThermalDisableError(
                "no new complete application frame in freshness window; "
                "not sent"
            )

        if owner_check is not None:
            owner_check()
        _, writable, _ = select.select(
            [],
            [descriptor],
            [],
            WRITE_READY_SECONDS,
        )
        if not writable:
            raise ThermalDisableError("Frozen UART did not become writable; disable not sent")
        if owner_check is not None:
            owner_check()

        # Application telemetry is expected. Drain it into the same evidence
        # stream and re-run the complete precondition immediately before the
        # fixed write. A partial periodic frame may cross the boundary.
        _read_available(descriptor, captured, RAW_MAX_BYTES)
        if len(captured) >= RAW_MAX_BYTES:
            raise ThermalDisableError(
                "pre-disable drain reached byte cap; not sent"
            )
        (
            pre_complete_frames,
            pre_initial_fragment_bytes,
            pre_trailing_partial_bytes,
        ) = _parse_pretransmit_application(bytes(captured))
        write_boundary_offset = len(captured)

        write_calls = 1
        write_call_started = True
        write_bytes = os.write(descriptor, DISABLE_FRAMES)
        write_call_returned = True
        if write_bytes != len(DISABLE_FRAMES):
            raise ThermalDisableError(
                "one disable-pair write returned {} of {} bytes; no retry".format(
                    write_bytes,
                    len(DISABLE_FRAMES),
                )
            )

        stop_reason = _capture_until(
            descriptor,
            captured,
            POST_RESPONSE_SECONDS,
            RAW_MAX_BYTES,
            owner_check,
        )
    except BaseException as exc:
        primary_error = exc
    finally:
        restore_error: Optional[BaseException] = None
        try:
            termios.tcsetattr(descriptor, termios.TCSANOW, original)
            restored = termios.tcgetattr(descriptor)
            if restored != original:
                raise ThermalDisableError("termios did not restore byte-for-byte")
        except BaseException as exc:
            restore_error = exc
            restored = []

        if restore_error is not None:
            if primary_error is not None:
                raise _disable_run_error(
                    "disable failed and termios restoration also failed",
                    primary_error,
                    write_call_started,
                    write_call_returned,
                    write_calls,
                    write_bytes,
                ) from restore_error
            raise _disable_run_error(
                "termios restoration failed",
                restore_error,
                write_call_started,
                write_call_returned,
                write_calls,
                write_bytes,
            ) from restore_error
        if primary_error is not None:
            raise _disable_run_error(
                str(primary_error),
                primary_error,
                write_call_started,
                write_call_returned,
                write_calls,
                write_bytes,
            ) from primary_error

    try:
        elapsed_ms = int(round((time.monotonic() - started) * 1000))
        after_digest = _termios_digest(restored)
        if before_digest != after_digest:
            raise ThermalDisableError("termios digest mismatch after restoration")

        return ThermalDisableResult(
            data=bytes(captured),
            write_boundary_offset=write_boundary_offset,
            baseline_boundary_offset=baseline_boundary_offset,
            freshness_boundary_offset=freshness_boundary_offset,
            baseline_complete_frames=baseline_complete_frames,
            freshness_complete_frames=freshness_complete_frames,
            pre_complete_frames=pre_complete_frames,
            pre_initial_fragment_bytes=pre_initial_fragment_bytes,
            pre_trailing_partial_bytes=pre_trailing_partial_bytes,
            elapsed_ms=elapsed_ms,
            stop_reason=stop_reason,
            write_calls=write_calls,
            write_bytes=write_bytes,
            termios_before_sha256=before_digest,
            termios_after_sha256=after_digest,
        )
    except ThermalDisableRunError:
        raise
    except BaseException as exc:
        raise _disable_run_error(
            str(exc),
            exc,
            write_call_started,
            write_call_returned,
            write_calls,
            write_bytes,
        ) from exc


def _open_and_disable_fixed_frozen() -> Tuple[ThermalDisableResult, Dict[str, str]]:
    device_stat = _validate_fixed_platform()
    _require_exclusive_owner(device_stat.st_rdev)

    open_flags = (
        os.O_RDWR
        | os.O_NOCTTY
        | os.O_NONBLOCK
        | os.O_CLOEXEC
    )
    descriptor = os.open(FROZEN_DEVICE, open_flags)
    result: Optional[ThermalDisableResult] = None
    primary_error: Optional[BaseException] = None
    close_error: Optional[BaseException] = None
    during_owner_checks = 0

    def require_only_disable_descriptor() -> None:
        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )

    def counted_during_owner_check() -> None:
        nonlocal during_owner_checks
        require_only_disable_descriptor()
        during_owner_checks += 1

    try:
        opened_stat = os.fstat(descriptor)
        if (
            not stat.S_ISCHR(opened_stat.st_mode)
            or opened_stat.st_rdev != device_stat.st_rdev
        ):
            raise ThermalDisableError("opened Frozen descriptor identity mismatch")
        if (
            fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
        ) != os.O_RDWR:
            raise ThermalDisableError("opened Frozen descriptor is not read-write")
        if not (
            fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC
        ):
            raise ThermalDisableError("opened Frozen descriptor lacks FD_CLOEXEC")
        require_only_disable_descriptor()
        result = _disable_once_on_fd(
            descriptor,
            owner_check=counted_during_owner_check,
        )
    except BaseException as exc:
        primary_error = exc
    finally:
        try:
            os.close(descriptor)
        except BaseException as exc:
            close_error = exc

    if primary_error is not None and close_error is not None:
        if isinstance(primary_error, ThermalDisableRunError):
            raise ThermalDisableRunError(
                "disable failed and Frozen descriptor close also failed",
                primary_error.transmit_state,
                primary_error.write_calls,
                primary_error.write_bytes,
                signum=primary_error.signum,
            ) from close_error
        raise ThermalDisableRunError(
            "pre-disable validation failed and Frozen descriptor close "
            "also failed",
            "not-sent",
            0,
            0,
            signum=(
                primary_error.signum
                if isinstance(primary_error, ThermalDisableInterrupted)
                else None
            ),
        ) from close_error
    if close_error is not None:
        if result is not None:
            raise ThermalDisableRunError(
                "Frozen descriptor close failed after one complete write",
                "one-complete-write",
                result.write_calls,
                result.write_bytes,
                signum=(
                    close_error.signum
                    if isinstance(close_error, ThermalDisableInterrupted)
                    else None
                ),
            ) from close_error
        raise ThermalDisableRunError(
            "Frozen descriptor close failed before disable",
            "not-sent",
            0,
            0,
            signum=(
                close_error.signum
                if isinstance(close_error, ThermalDisableInterrupted)
                else None
            ),
        ) from close_error
    if primary_error is not None:
        raise primary_error

    if result is None:
        raise ThermalDisableError("disable produced no result object")
    try:
        _require_exclusive_owner(device_stat.st_rdev)
    except BaseException as exc:
        raise ThermalDisableRunError(
            "post-close owner check failed after one complete write",
            "one-complete-write",
            result.write_calls,
            result.write_bytes,
            signum=exc.signum if isinstance(exc, ThermalDisableInterrupted) else None,
        ) from exc

    try:
        metadata = {
            "S0_STATUS": "success",
            "S0_DEVICE": FROZEN_DEVICE,
            "S0_BAUD": "38400",
            "S0_PRE_BASELINE_MS": str(int(PRE_BASELINE_SECONDS * 1000)),
            "S0_PRE_FRESHNESS_MS": str(
                int(PRE_FRESHNESS_SECONDS * 1000)
            ),
            "S0_POST_RESPONSE_WINDOW_MS": str(
                int(POST_RESPONSE_SECONDS * 1000)
            ),
            "S0_RAW_MAX_BYTES": str(RAW_MAX_BYTES),
            "S0_ELAPSED_MS": str(result.elapsed_ms),
            "S0_STOP_REASON": result.stop_reason,
            "S0_RAW_BYTES": str(len(result.data)),
            "S0_RAW_SHA256": _sha256_bytes(result.data),
            "S0_WRITE_BOUNDARY_OFFSET": str(
                result.write_boundary_offset
            ),
            "S0_BASELINE_BOUNDARY_OFFSET": str(
                result.baseline_boundary_offset
            ),
            "S0_FRESHNESS_BOUNDARY_OFFSET": str(
                result.freshness_boundary_offset
            ),
            "S0_PRE_BYTES": str(result.write_boundary_offset),
            "S0_PRE_SHA256": _sha256_bytes(
                result.data[: result.write_boundary_offset]
            ),
            "S0_POST_BYTES": str(
                len(result.data) - result.write_boundary_offset
            ),
            "S0_POST_SHA256": _sha256_bytes(
                result.data[result.write_boundary_offset :]
            ),
            "S0_PRE_COMPLETE_FRAME_COUNT": str(
                result.pre_complete_frames
            ),
            "S0_BASELINE_COMPLETE_FRAME_COUNT": str(
                result.baseline_complete_frames
            ),
            "S0_FRESHNESS_COMPLETE_FRAME_COUNT": str(
                result.freshness_complete_frames
            ),
            "S0_FRESHNESS_COMPLETE_FRAME_DELTA": str(
                result.freshness_complete_frames
                - result.baseline_complete_frames
            ),
            "S0_PRE_INITIAL_FRAGMENT_BYTES": str(
                result.pre_initial_fragment_bytes
            ),
            "S0_PRE_TRAILING_PARTIAL_BYTES": str(
                result.pre_trailing_partial_bytes
            ),
            "S0_PRE_APPLICATION_EVIDENCE": "yes",
            "S0_PRE_C0_COMPLETE_FRAME_COUNT": "0",
            "S0_DISABLE_FRAMES_SHA256": _sha256_bytes(DISABLE_FRAMES),
            "S0_DISABLE_TRANSMIT_STATE": "one-complete-write",
            "S0_DISABLE_WRITE_CALLS": str(result.write_calls),
            "S0_DISABLE_WRITE_BYTES": str(result.write_bytes),
            "S0_TERMIOS_BEFORE_SHA256": result.termios_before_sha256,
            "S0_TERMIOS_AFTER_SHA256": result.termios_after_sha256,
            "S0_TERMIOS_RESTORED": "yes",
            "S0_OWNER_GATES": (
                "pre-open,post-open,pre-write,during-each-poll,post-close"
            ),
            "S0_VENDOR_HARDWARE_PROCESS_GATES": (
                "pre-open,post-open,pre-write,during-each-poll,post-close"
            ),
            "S0_DURING_OWNER_CHECKS": str(during_owner_checks),
            "S0_OWNER_SCAN_MAX_INTERVAL_MS": str(int(POLL_SECONDS * 1000)),
            "S0_UNEXPECTED_OWNER_OBSERVED": "no",
            "S0_UART_OPEN_MODE": "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
            "S0_UART_TRANSMIT_SCOPE": (
                "one-literal-eighteen-byte-two-disable-frame-write"
            ),
        }
    except BaseException as exc:
        raise ThermalDisableRunError(
            "post-close result metadata failed after one complete write",
            "one-complete-write",
            result.write_calls,
            result.write_bytes,
            signum=exc.signum if isinstance(exc, ThermalDisableInterrupted) else None,
        ) from exc
    return result, metadata


def _install_signal_handlers():
    previous = {}

    def interrupt(signum, _frame):
        raise ThermalDisableInterrupted(signum)

    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        previous[signum] = signal.getsignal(signum)
        signal.signal(signum, interrupt)
    return previous


def _restore_signal_handlers(previous) -> None:
    for signum, handler in previous.items():
        signal.signal(signum, handler)


def _print_failure(
    message: str,
    transmit_state: str,
    write_calls: int,
    write_bytes: int,
) -> None:
    print(
        "S0_STATUS=failed",
        "S0_DISABLE_TRANSMIT_STATE={}".format(transmit_state),
        "S0_DISABLE_WRITE_CALLS={}".format(write_calls),
        "S0_DISABLE_WRITE_BYTES={}".format(write_bytes),
        "S0_ERROR={}".format(message.replace("\n", " ")),
        sep="\n",
        file=sys.stderr,
    )


def _print_failure_best_effort(
    message: str,
    transmit_state: str,
    write_calls: int,
    write_bytes: int,
) -> None:
    try:
        _print_failure(
            message,
            transmit_state,
            write_calls,
            write_bytes,
        )
        sys.stderr.flush()
    except BaseException:
        # A broken SSH/output channel can prevent evidence delivery. The
        # nonzero process exit remains the only locally available signal.
        pass


def main() -> int:
    if len(sys.argv) != 1:
        _print_failure(
            "production helper accepts no arguments",
            "not-sent",
            0,
            0,
        )
        return 64

    previous_handlers = _install_signal_handlers()
    try:
        try:
            result, metadata = _open_and_disable_fixed_frozen()
        except ThermalDisableRunError as exc:
            _print_failure_best_effort(
                str(exc),
                exc.transmit_state,
                exc.write_calls,
                exc.write_bytes,
            )
            if exc.signum is not None:
                return 128 + exc.signum
            return 1
        except ThermalDisableInterrupted as exc:
            _print_failure_best_effort(
                "handled signal {}".format(exc.signum),
                "not-sent",
                0,
                0,
            )
            return 128 + exc.signum
        except BaseException as exc:
            _print_failure_best_effort(
                str(exc),
                "not-sent",
                0,
                0,
            )
            return 1

        try:
            for key in sorted(metadata):
                print("{}={}".format(key, metadata[key]), file=sys.stderr)
            sys.stderr.flush()

            # The UART descriptor is restored and closed before this output.
            sys.stdout.buffer.write(result.data)
            sys.stdout.buffer.flush()
        except ThermalDisableInterrupted as exc:
            _print_failure_best_effort(
                "post-close output interrupted after one complete write",
                "one-complete-write",
                result.write_calls,
                result.write_bytes,
            )
            return 128 + exc.signum
        except BaseException:
            _print_failure_best_effort(
                "post-close output failed after one complete write",
                "one-complete-write",
                result.write_calls,
                result.write_bytes,
            )
            return 1
        return 0
    finally:
        _restore_signal_handlers(previous_handlers)


if __name__ == "__main__":
    raise SystemExit(main())
