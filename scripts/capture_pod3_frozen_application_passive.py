#!/usr/bin/env python3
"""Fixed passive capture from this Pod's running Frozen application.

Production execution accepts no arguments and opens exactly /dev/ttymxc2
with a read-only, non-controlling descriptor. It contains no userspace UART
write primitive. A read-only tty can nevertheless emit kernel
line-discipline echo before raw mode is applied, so this source does not
establish a physically receive-only path. Raw bytes remain in memory while
the descriptor is open and are emitted on stdout only after termios
restoration and descriptor close. Metadata is emitted on stderr.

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
FORBIDDEN_HARDWARE_EXECUTABLES = frozenset(
    ("Eight.Capybara", "frankenfirmware")
)
CAPTURE_SECONDS = 180.0
CAPTURE_MAX_BYTES = 1024 * 1024
READ_CHUNK_BYTES = 4096
POLL_SECONDS = 0.20


class CaptureError(RuntimeError):
    """A fail-closed capture or cleanup error."""


class CaptureInterrupted(CaptureError):
    """A handled signal interrupted the capture."""

    def __init__(self, signum: int):
        super().__init__("capture interrupted by signal {}".format(signum))
        self.signum = signum


class CaptureResult:
    """Minimal capture record without optional target modules."""

    __slots__ = (
        "data",
        "elapsed_ms",
        "stop_reason",
        "termios_before_sha256",
        "termios_after_sha256",
    )

    def __init__(
        self,
        data: bytes,
        elapsed_ms: int,
        stop_reason: str,
        termios_before_sha256: str,
        termios_after_sha256: str,
    ):
        self.data = data
        self.elapsed_ms = elapsed_ms
        self.stop_reason = stop_reason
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


def _configured_read_attributes(original: Sequence) -> List:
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
        raise CaptureError("live helper must run as root")
    if len(sys.argv) != 1:
        raise CaptureError("production helper accepts no arguments")

    command_line = _read_text("/proc/cmdline").split()
    if "root={}".format(EXPECTED_ROOT) not in command_line:
        raise CaptureError("live root is not exact reviewed slot A")

    for mask_path, unit_name in (
        (CAPYBARA_MASK, "capybara.service"),
        (FRANK_MASK, "frank.service"),
    ):
        if (
            not os.path.islink(mask_path)
            or os.readlink(mask_path) != "/dev/null"
        ):
            raise CaptureError(
                "{} is not exactly masked".format(unit_name)
            )

    machine_data = _read_bytes(FROZEN_MACHINE_JSON)
    if _sha256_bytes(machine_data) != FROZEN_MACHINE_JSON_SHA256:
        raise CaptureError("slot-A machine.json hash mismatch")
    try:
        machine = json.loads(machine_data.decode("utf-8"))
        frozen_port = machine["A00"]["frozenPort"]
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise CaptureError("machine.json Frozen mapping is unreadable") from exc
    if frozen_port != FROZEN_DEVICE:
        raise CaptureError("machine.json Frozen port mismatch")

    device_lstat = os.lstat(FROZEN_DEVICE)
    if not stat.S_ISCHR(device_lstat.st_mode):
        raise CaptureError("Frozen path is not a direct character device")
    if stat.S_ISLNK(device_lstat.st_mode):
        raise CaptureError("Frozen path must not be a symlink")
    if (
        os.major(device_lstat.st_rdev) != FROZEN_MAJOR
        or os.minor(device_lstat.st_rdev) != FROZEN_MINOR
    ):
        raise CaptureError("Frozen character-device identity mismatch")

    sysfs_device = os.path.realpath("/sys/class/tty/ttymxc2/device")
    if sysfs_device != FROZEN_SYSFS_DEVICE:
        raise CaptureError("Frozen sysfs device mismatch")
    driver = os.path.basename(
        os.path.realpath("/sys/class/tty/ttymxc2/device/driver")
    )
    if driver != FROZEN_DRIVER:
        raise CaptureError("Frozen UART driver mismatch")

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
        raise CaptureError(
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
        raise CaptureError(
            "current process has an unexpected Frozen UART descriptor "
            "(count={})".format(len(unexpected_self))
        )

    owners = _find_other_owners(target_rdev, os.getpid())
    if owners:
        raise CaptureError(
            "Frozen UART is owned by another process (count={})".format(
                len(owners)
            )
        )


def _capture_from_read_only_fd(
    descriptor: int,
    duration_seconds: float,
    max_bytes: int,
    owner_check: Optional[Callable[[], None]] = None,
) -> CaptureResult:
    if duration_seconds <= 0:
        raise CaptureError("capture duration must be positive")
    if max_bytes <= 0:
        raise CaptureError("capture byte limit must be positive")

    access_mode = fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
    if access_mode != os.O_RDONLY:
        raise CaptureError("UART descriptor is not read-only")

    original = termios.tcgetattr(descriptor)
    before_digest = _termios_digest(original)
    configured = _configured_read_attributes(original)
    captured = bytearray()
    started: Optional[float] = None
    stop_reason = "timeout"
    primary_error: Optional[BaseException] = None

    try:
        termios.tcsetattr(descriptor, termios.TCSANOW, configured)
        termios.tcflush(descriptor, termios.TCIFLUSH)
        started = time.monotonic()
        while True:
            if owner_check is not None:
                owner_check()
            elapsed = time.monotonic() - started
            if elapsed >= duration_seconds:
                break
            remaining_bytes = max_bytes - len(captured)
            if remaining_bytes <= 0:
                stop_reason = "byte_limit"
                break
            wait_seconds = min(POLL_SECONDS, duration_seconds - elapsed)
            readable, _, _ = select.select([descriptor], [], [], wait_seconds)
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
                raise CaptureError("termios did not restore byte-for-byte")
        except BaseException as exc:
            restore_error = exc
            restored = []

        if restore_error is not None:
            if primary_error is not None:
                raise CaptureError(
                    "capture failed and termios restoration also failed"
                ) from restore_error
            raise CaptureError("termios restoration failed") from restore_error
        if primary_error is not None:
            raise primary_error

    if started is None:
        raise CaptureError("capture clock did not start")
    elapsed_ms = int(round((time.monotonic() - started) * 1000))
    after_digest = _termios_digest(restored)
    if before_digest != after_digest:
        raise CaptureError("termios digest mismatch after restoration")

    return CaptureResult(
        data=bytes(captured),
        elapsed_ms=elapsed_ms,
        stop_reason=stop_reason,
        termios_before_sha256=before_digest,
        termios_after_sha256=after_digest,
    )


def _open_and_capture_fixed_frozen() -> Tuple[CaptureResult, Dict[str, str]]:
    device_stat = _validate_fixed_platform()
    _require_exclusive_owner(device_stat.st_rdev)

    open_flags = (
        os.O_RDONLY
        | os.O_NOCTTY
        | os.O_NONBLOCK
        | os.O_CLOEXEC
    )
    descriptor = os.open(FROZEN_DEVICE, open_flags)
    result: Optional[CaptureResult] = None
    primary_error: Optional[BaseException] = None
    close_error: Optional[BaseException] = None
    during_owner_checks = 0

    def require_only_capture_descriptor() -> None:
        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )

    def counted_during_owner_check() -> None:
        nonlocal during_owner_checks
        require_only_capture_descriptor()
        during_owner_checks += 1

    try:
        opened_stat = os.fstat(descriptor)
        if (
            not stat.S_ISCHR(opened_stat.st_mode)
            or opened_stat.st_rdev != device_stat.st_rdev
        ):
            raise CaptureError("opened Frozen descriptor identity mismatch")
        if (
            fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
        ) != os.O_RDONLY:
            raise CaptureError("opened Frozen descriptor is not read-only")
        if not (
            fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC
        ):
            raise CaptureError("opened Frozen descriptor lacks FD_CLOEXEC")
        # Deliberate ownership trade: the pre-open scan has already passed,
        # and descriptor identity/access/CLOEXEC are verified above.  The
        # capture core must apply raw mode and TCIFLUSH before its first
        # post-open /proc owner scan so that the expensive scan does not leave
        # the tty in an inherited echoing line discipline.  A process that
        # races the pre-open gate is detected by that first callback before
        # any read.  The finally path restores the exact termios preimage,
        # but it cannot recover unread input TCIFLUSH discarded from a racing
        # owner's shared tty queue.  That race already violates sole
        # ownership; accepting its data loss avoids the much longer
        # kernel-echo exposure during the owner scan.
        result = _capture_from_read_only_fd(
            descriptor,
            CAPTURE_SECONDS,
            CAPTURE_MAX_BYTES,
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
        raise CaptureError(
            "capture failed and Frozen descriptor close also failed"
        ) from close_error
    if close_error is not None:
        raise CaptureError("Frozen descriptor close failed") from close_error
    if primary_error is not None:
        raise primary_error

    _require_exclusive_owner(device_stat.st_rdev)
    if result is None:
        raise CaptureError("capture produced no result object")

    metadata = {
        "A0_STATUS": "success",
        "A0_DEVICE": FROZEN_DEVICE,
        "A0_BAUD": "38400",
        "A0_DURATION_REQUESTED_SECONDS": str(int(CAPTURE_SECONDS)),
        "A0_MAX_BYTES": str(CAPTURE_MAX_BYTES),
        "A0_ELAPSED_MS": str(result.elapsed_ms),
        "A0_STOP_REASON": result.stop_reason,
        "A0_BYTES": str(len(result.data)),
        "A0_SHA256": _sha256_bytes(result.data),
        "A0_TERMIOS_BEFORE_SHA256": result.termios_before_sha256,
        "A0_TERMIOS_AFTER_SHA256": result.termios_after_sha256,
        "A0_TERMIOS_RESTORED": "yes",
        "A0_INPUT_FLUSH": "post-raw-TCIFLUSH-before-capture",
        "A0_OWNER_GATES": (
            "pre-open,during-each-poll-first-post-raw-pre-read,post-close"
        ),
        "A0_VENDOR_HARDWARE_PROCESS_GATES": (
            "pre-open,during-each-poll-first-post-raw-pre-read,post-close"
        ),
        "A0_DURING_OWNER_CHECKS": str(during_owner_checks),
        "A0_OWNER_SCAN_MAX_INTERVAL_MS": str(int(POLL_SECONDS * 1000)),
        "A0_UNEXPECTED_OWNER_OBSERVED": "no",
        "A0_UART_OPEN_MODE": "O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC",
        "A0_UART_TRANSMIT_PATH": "no-userspace-write-primitive",
    }
    return result, metadata


def _install_signal_handlers():
    previous = {}

    def interrupt(signum, _frame):
        raise CaptureInterrupted(signum)

    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        previous[signum] = signal.getsignal(signum)
        signal.signal(signum, interrupt)
    return previous


def _restore_signal_handlers(previous) -> None:
    for signum, handler in previous.items():
        signal.signal(signum, handler)


def main() -> int:
    if len(sys.argv) != 1:
        print(
            "A0_STATUS=failed",
            "A0_ERROR=production helper accepts no arguments",
            sep="\n",
            file=sys.stderr,
        )
        return 64

    previous_handlers = _install_signal_handlers()
    try:
        result, metadata = _open_and_capture_fixed_frozen()
    except CaptureInterrupted as exc:
        print(
            "A0_STATUS=failed",
            "A0_ERROR=handled signal {}".format(exc.signum),
            sep="\n",
            file=sys.stderr,
        )
        return 128 + exc.signum
    except BaseException as exc:
        print(
            "A0_STATUS=failed",
            "A0_ERROR={}".format(str(exc).replace("\n", " ")),
            sep="\n",
            file=sys.stderr,
        )
        return 1
    finally:
        _restore_signal_handlers(previous_handlers)

    for key in sorted(metadata):
        print("{}={}".format(key, metadata[key]), file=sys.stderr)

    # The UART descriptor is restored and closed before this output operation.
    sys.stdout.buffer.write(result.data)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
