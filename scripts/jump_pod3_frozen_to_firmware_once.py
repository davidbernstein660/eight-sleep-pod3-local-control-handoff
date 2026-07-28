#!/usr/bin/env python3
"""One fixed Frozen bootloader-to-application transition for this Pod.

Production execution accepts no arguments. It opens exactly /dev/ttymxc2,
requires a quiet pre-transition window, makes exactly one write call
containing the literal reviewed JumpToFirmware frame, then receives for a
fixed interval. Raw post-transition bytes remain in memory until termios has
been restored and the descriptor has been closed. Metadata is emitted on
stderr; raw bytes are emitted on stdout.

The frame is a mode transition into the already-stored application. It is
not an MCU flash, erase, update, thermal target, pump, prime, fan, valve, or
other actuator command. This helper has no frame builder, opcode parameter,
payload parameter, retry, reset, I2C, or service-control path. O_RDWR is
inherently transmit-capable; the safety boundary is the single hash-pinned
literal and the absence of any other write surface.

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

# Full literal frame: start, payload length, JumpToFirmware, CRC-CCITT.
TRANSITION_FRAME = b"\x7e\x01\x10\xde\xad"
TRANSITION_FRAME_SHA256 = (
    "4c8da5e907870cfd37fbaf2e0a41f58aef6d695c1e025fbe7798cff715616d3a"
)
PRE_TRANSITION_QUIET_SECONDS = 0.50
RESPONSE_SECONDS = 10.0
RESPONSE_MAX_BYTES = 64 * 1024
READ_CHUNK_BYTES = 4096
POLL_SECONDS = 0.05
WRITE_READY_SECONDS = 1.0


class FirmwareTransitionError(RuntimeError):
    """A fail-closed transition, validation, or cleanup error."""


class FirmwareTransitionInterrupted(FirmwareTransitionError):
    """A handled signal interrupted the transition."""

    def __init__(self, signum: int):
        super().__init__("transition interrupted by signal {}".format(signum))
        self.signum = signum


class PreFirmwareTransitionActivity(FirmwareTransitionError):
    """Bytes arrived before the one reviewed transition was sent."""


class FirmwareTransitionRunError(FirmwareTransitionError):
    """A transition failure carrying conservative transmit-attribution evidence."""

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


class FirmwareTransitionResult:
    """Minimal fixed-transition result without optional target modules."""

    __slots__ = (
        "data",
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
        elapsed_ms: int,
        stop_reason: str,
        write_calls: int,
        write_bytes: int,
        termios_before_sha256: str,
        termios_after_sha256: str,
    ):
        self.data = data
        self.elapsed_ms = elapsed_ms
        self.stop_reason = stop_reason
        self.write_calls = write_calls
        self.write_bytes = write_bytes
        self.termios_before_sha256 = termios_before_sha256
        self.termios_after_sha256 = termios_after_sha256


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def _configured_transition_attributes(original: Sequence) -> List:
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
        raise FirmwareTransitionError("live helper must run as root")
    if len(sys.argv) != 1:
        raise FirmwareTransitionError("production helper accepts no arguments")
    if len(TRANSITION_FRAME) != 5:
        raise FirmwareTransitionError("reviewed transition frame length changed")
    if _sha256_bytes(TRANSITION_FRAME) != TRANSITION_FRAME_SHA256:
        raise FirmwareTransitionError("reviewed transition frame hash mismatch")

    command_line = _read_text("/proc/cmdline").split()
    if "root={}".format(EXPECTED_ROOT) not in command_line:
        raise FirmwareTransitionError("live root is not exact reviewed slot A")

    for mask_path, unit_name in (
        (CAPYBARA_MASK, "capybara.service"),
        (FRANK_MASK, "frank.service"),
    ):
        if (
            not os.path.islink(mask_path)
            or os.readlink(mask_path) != "/dev/null"
        ):
            raise FirmwareTransitionError(
                "{} is not exactly masked".format(unit_name)
            )

    machine_data = _read_bytes(FROZEN_MACHINE_JSON)
    if _sha256_bytes(machine_data) != FROZEN_MACHINE_JSON_SHA256:
        raise FirmwareTransitionError("slot-A machine.json hash mismatch")
    try:
        machine = json.loads(machine_data.decode("utf-8"))
        frozen_port = machine["A00"]["frozenPort"]
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise FirmwareTransitionError("machine.json Frozen mapping is unreadable") from exc
    if frozen_port != FROZEN_DEVICE:
        raise FirmwareTransitionError("machine.json Frozen port mismatch")

    device_lstat = os.lstat(FROZEN_DEVICE)
    if not stat.S_ISCHR(device_lstat.st_mode):
        raise FirmwareTransitionError("Frozen path is not a direct character device")
    if stat.S_ISLNK(device_lstat.st_mode):
        raise FirmwareTransitionError("Frozen path must not be a symlink")
    if (
        os.major(device_lstat.st_rdev) != FROZEN_MAJOR
        or os.minor(device_lstat.st_rdev) != FROZEN_MINOR
    ):
        raise FirmwareTransitionError("Frozen character-device identity mismatch")

    sysfs_device = os.path.realpath("/sys/class/tty/ttymxc2/device")
    if sysfs_device != FROZEN_SYSFS_DEVICE:
        raise FirmwareTransitionError("Frozen sysfs device mismatch")
    driver = os.path.basename(
        os.path.realpath("/sys/class/tty/ttymxc2/device/driver")
    )
    if driver != FROZEN_DRIVER:
        raise FirmwareTransitionError("Frozen UART driver mismatch")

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
        raise FirmwareTransitionError(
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
        raise FirmwareTransitionError(
            "current process has an unexpected Frozen UART descriptor "
            "(count={})".format(len(unexpected_self))
        )

    owners = _find_other_owners(target_rdev, os.getpid())
    if owners:
        raise FirmwareTransitionError(
            "Frozen UART is owned by another process (count={})".format(
                len(owners)
            )
        )


def _wait_for_quiet_input(
    descriptor: int,
    duration_seconds: float,
    owner_check: Optional[Callable[[], None]],
) -> None:
    deadline = time.monotonic() + duration_seconds
    while True:
        if owner_check is not None:
            owner_check()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        readable, _, _ = select.select(
            [descriptor],
            [],
            [],
            min(POLL_SECONDS, remaining),
        )
        if not readable:
            continue
        try:
            chunk = os.read(descriptor, READ_CHUNK_BYTES)
        except BlockingIOError:
            continue
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                continue
            raise
        if chunk:
            raise PreFirmwareTransitionActivity(
                "received {} byte(s) during quiet window; transition not sent".format(
                    len(chunk)
                )
            )


def _require_no_pending_input(descriptor: int) -> None:
    readable, _, _ = select.select([descriptor], [], [], 0)
    if not readable:
        return
    try:
        chunk = os.read(descriptor, READ_CHUNK_BYTES)
    except BlockingIOError:
        return
    except OSError as exc:
        if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
            return
        raise
    if chunk:
        raise PreFirmwareTransitionActivity(
            "received {} byte(s) in immediate pre-write check; "
            "transition not sent".format(len(chunk))
        )


def _transition_transmit_state(
    write_call_started: bool,
    write_call_returned: bool,
    write_bytes: int,
) -> str:
    if not write_call_started:
        return "not-sent"
    if not write_call_returned:
        return "write-outcome-unknown"
    if write_bytes == len(TRANSITION_FRAME):
        return "one-complete-write"
    return "short-write-returned"


def _transition_run_error(
    message: str,
    cause: BaseException,
    write_call_started: bool,
    write_call_returned: bool,
    write_calls: int,
    write_bytes: int,
) -> FirmwareTransitionRunError:
    signum = cause.signum if isinstance(cause, FirmwareTransitionInterrupted) else None
    return FirmwareTransitionRunError(
        message,
        _transition_transmit_state(
            write_call_started,
            write_call_returned,
            write_bytes,
        ),
        write_calls,
        write_bytes,
        signum=signum,
    )


def _transition_once_on_fd(
    descriptor: int,
    owner_check: Optional[Callable[[], None]] = None,
) -> FirmwareTransitionResult:
    access_mode = fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
    if access_mode != os.O_RDWR:
        raise FirmwareTransitionError("UART descriptor is not read-write")

    original = termios.tcgetattr(descriptor)
    before_digest = _termios_digest(original)
    configured = _configured_transition_attributes(original)
    captured = bytearray()
    started = time.monotonic()
    stop_reason = "timeout"
    write_calls = 0
    write_bytes = 0
    write_call_started = False
    write_call_returned = False
    primary_error: Optional[BaseException] = None

    try:
        termios.tcsetattr(descriptor, termios.TCSANOW, configured)
        _wait_for_quiet_input(
            descriptor,
            PRE_TRANSITION_QUIET_SECONDS,
            owner_check,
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
            raise FirmwareTransitionError("Frozen UART did not become writable; transition not sent")
        if owner_check is not None:
            owner_check()
        _require_no_pending_input(descriptor)

        write_calls = 1
        write_call_started = True
        write_bytes = os.write(descriptor, TRANSITION_FRAME)
        write_call_returned = True
        if write_bytes != len(TRANSITION_FRAME):
            raise FirmwareTransitionError(
                "one transition write returned {} of {} bytes; no retry".format(
                    write_bytes,
                    len(TRANSITION_FRAME),
                )
            )

        response_started = time.monotonic()
        while True:
            if owner_check is not None:
                owner_check()
            elapsed = time.monotonic() - response_started
            if elapsed >= RESPONSE_SECONDS:
                break
            remaining_bytes = RESPONSE_MAX_BYTES - len(captured)
            if remaining_bytes <= 0:
                stop_reason = "byte_limit"
                break
            readable, _, _ = select.select(
                [descriptor],
                [],
                [],
                min(POLL_SECONDS, RESPONSE_SECONDS - elapsed),
            )
            if not readable:
                continue
            try:
                chunk = os.read(
                    descriptor,
                    min(READ_CHUNK_BYTES, remaining_bytes),
                )
            except BlockingIOError:
                continue
            except OSError as exc:
                if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                    continue
                raise
            if chunk:
                captured.extend(chunk)
    except BaseException as exc:
        primary_error = exc
    finally:
        restore_error: Optional[BaseException] = None
        try:
            termios.tcsetattr(descriptor, termios.TCSANOW, original)
            restored = termios.tcgetattr(descriptor)
            if restored != original:
                raise FirmwareTransitionError("termios did not restore byte-for-byte")
        except BaseException as exc:
            restore_error = exc
            restored = []

        if restore_error is not None:
            if primary_error is not None:
                raise _transition_run_error(
                    "transition failed and termios restoration also failed",
                    primary_error,
                    write_call_started,
                    write_call_returned,
                    write_calls,
                    write_bytes,
                ) from restore_error
            raise _transition_run_error(
                "termios restoration failed",
                restore_error,
                write_call_started,
                write_call_returned,
                write_calls,
                write_bytes,
            ) from restore_error
        if primary_error is not None:
            raise _transition_run_error(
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
            raise FirmwareTransitionError("termios digest mismatch after restoration")

        return FirmwareTransitionResult(
            data=bytes(captured),
            elapsed_ms=elapsed_ms,
            stop_reason=stop_reason,
            write_calls=write_calls,
            write_bytes=write_bytes,
            termios_before_sha256=before_digest,
            termios_after_sha256=after_digest,
        )
    except FirmwareTransitionRunError:
        raise
    except BaseException as exc:
        raise _transition_run_error(
            str(exc),
            exc,
            write_call_started,
            write_call_returned,
            write_calls,
            write_bytes,
        ) from exc


def _open_and_transition_fixed_frozen() -> Tuple[FirmwareTransitionResult, Dict[str, str]]:
    device_stat = _validate_fixed_platform()
    _require_exclusive_owner(device_stat.st_rdev)

    open_flags = (
        os.O_RDWR
        | os.O_NOCTTY
        | os.O_NONBLOCK
        | os.O_CLOEXEC
    )
    descriptor = os.open(FROZEN_DEVICE, open_flags)
    result: Optional[FirmwareTransitionResult] = None
    primary_error: Optional[BaseException] = None
    close_error: Optional[BaseException] = None
    during_owner_checks = 0

    def require_only_transition_descriptor() -> None:
        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )

    def counted_during_owner_check() -> None:
        nonlocal during_owner_checks
        require_only_transition_descriptor()
        during_owner_checks += 1

    try:
        opened_stat = os.fstat(descriptor)
        if (
            not stat.S_ISCHR(opened_stat.st_mode)
            or opened_stat.st_rdev != device_stat.st_rdev
        ):
            raise FirmwareTransitionError("opened Frozen descriptor identity mismatch")
        if (
            fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
        ) != os.O_RDWR:
            raise FirmwareTransitionError("opened Frozen descriptor is not read-write")
        if not (
            fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC
        ):
            raise FirmwareTransitionError("opened Frozen descriptor lacks FD_CLOEXEC")
        require_only_transition_descriptor()
        result = _transition_once_on_fd(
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
        if isinstance(primary_error, FirmwareTransitionRunError):
            raise FirmwareTransitionRunError(
                "transition failed and Frozen descriptor close also failed",
                primary_error.transmit_state,
                primary_error.write_calls,
                primary_error.write_bytes,
                signum=primary_error.signum,
            ) from close_error
        raise FirmwareTransitionRunError(
            "pre-transition validation failed and Frozen descriptor close "
            "also failed",
            "not-sent",
            0,
            0,
            signum=(
                primary_error.signum
                if isinstance(primary_error, FirmwareTransitionInterrupted)
                else None
            ),
        ) from close_error
    if close_error is not None:
        if result is not None:
            raise FirmwareTransitionRunError(
                "Frozen descriptor close failed after one complete write",
                "one-complete-write",
                result.write_calls,
                result.write_bytes,
                signum=(
                    close_error.signum
                    if isinstance(close_error, FirmwareTransitionInterrupted)
                    else None
                ),
            ) from close_error
        raise FirmwareTransitionRunError(
            "Frozen descriptor close failed before transition",
            "not-sent",
            0,
            0,
            signum=(
                close_error.signum
                if isinstance(close_error, FirmwareTransitionInterrupted)
                else None
            ),
        ) from close_error
    if primary_error is not None:
        raise primary_error

    if result is None:
        raise FirmwareTransitionError("transition produced no result object")
    try:
        _require_exclusive_owner(device_stat.st_rdev)
    except BaseException as exc:
        raise FirmwareTransitionRunError(
            "post-close owner check failed after one complete write",
            "one-complete-write",
            result.write_calls,
            result.write_bytes,
            signum=exc.signum if isinstance(exc, FirmwareTransitionInterrupted) else None,
        ) from exc

    try:
        metadata = {
            "T1_STATUS": "success",
            "T1_DEVICE": FROZEN_DEVICE,
            "T1_BAUD": "38400",
            "T1_PRE_TRANSITION_QUIET_MS": str(
                int(PRE_TRANSITION_QUIET_SECONDS * 1000)
            ),
            "T1_RESPONSE_WINDOW_MS": str(int(RESPONSE_SECONDS * 1000)),
            "T1_RESPONSE_MAX_BYTES": str(RESPONSE_MAX_BYTES),
            "T1_ELAPSED_MS": str(result.elapsed_ms),
            "T1_STOP_REASON": result.stop_reason,
            "T1_RESPONSE_BYTES": str(len(result.data)),
            "T1_RESPONSE_SHA256": _sha256_bytes(result.data),
            "T1_TRANSITION_FRAME_SHA256": _sha256_bytes(TRANSITION_FRAME),
            "T1_TRANSITION_TRANSMIT_STATE": "one-complete-write",
            "T1_TRANSITION_WRITE_CALLS": str(result.write_calls),
            "T1_TRANSITION_WRITE_BYTES": str(result.write_bytes),
            "T1_TERMIOS_BEFORE_SHA256": result.termios_before_sha256,
            "T1_TERMIOS_AFTER_SHA256": result.termios_after_sha256,
            "T1_TERMIOS_RESTORED": "yes",
            "T1_OWNER_GATES": (
                "pre-open,post-open,pre-write,during-each-poll,post-close"
            ),
            "T1_VENDOR_HARDWARE_PROCESS_GATES": (
                "pre-open,post-open,pre-write,during-each-poll,post-close"
            ),
            "T1_DURING_OWNER_CHECKS": str(during_owner_checks),
            "T1_OWNER_SCAN_MAX_INTERVAL_MS": str(int(POLL_SECONDS * 1000)),
            "T1_UNEXPECTED_OWNER_OBSERVED": "no",
            "T1_UART_OPEN_MODE": "O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
            "T1_UART_TRANSMIT_SCOPE": "one-literal-five-byte-frame",
        }
    except BaseException as exc:
        raise FirmwareTransitionRunError(
            "post-close result metadata failed after one complete write",
            "one-complete-write",
            result.write_calls,
            result.write_bytes,
            signum=exc.signum if isinstance(exc, FirmwareTransitionInterrupted) else None,
        ) from exc
    return result, metadata


def _install_signal_handlers():
    previous = {}

    def interrupt(signum, _frame):
        raise FirmwareTransitionInterrupted(signum)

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
        "T1_STATUS=failed",
        "T1_TRANSITION_TRANSMIT_STATE={}".format(transmit_state),
        "T1_TRANSITION_WRITE_CALLS={}".format(write_calls),
        "T1_TRANSITION_WRITE_BYTES={}".format(write_bytes),
        "T1_ERROR={}".format(message.replace("\n", " ")),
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
            result, metadata = _open_and_transition_fixed_frozen()
        except FirmwareTransitionRunError as exc:
            _print_failure_best_effort(
                str(exc),
                exc.transmit_state,
                exc.write_calls,
                exc.write_bytes,
            )
            if exc.signum is not None:
                return 128 + exc.signum
            return 1
        except FirmwareTransitionInterrupted as exc:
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
        except FirmwareTransitionInterrupted as exc:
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
