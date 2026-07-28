#!/usr/bin/env python3
"""Read two fixed PCAL6416A register pairs without changing GPIO state.

Production execution accepts no arguments. It opens exactly /dev/i2c-1 and
performs exactly two fixed I2C_RDWR combined transactions against address
0x20:

* write the one-byte pointer 0x02, then read Output Port 0/1;
* write the one-byte pointer 0x06, then read Configuration Port 0/1.

The selector bytes necessarily update the expander's internal pointer. No
register-data write is expressible through this helper. In particular, it
does not read Input Port 0/1, whose read semantics can clear interrupt state.

The four result bytes stay in memory until the descriptor is closed. They are
then emitted on stdout; fixed metadata is emitted on stderr. O_RDONLY is
defense in depth, not the state-write barrier: Linux I2C_RDWR can carry a
master-write message through an O_RDONLY descriptor. The barrier is the
helper's fixed two-message construction, one-byte selector restriction, and
absence of any caller-controlled bus, address, register, length, or data.

This source does not authorize a live I2C transaction.
"""

import ctypes
import errno
import fcntl
import glob
import hashlib
import os
import stat
import sys
from typing import Dict, List, Sequence, Tuple


I2C_DEVICE = "/dev/i2c-1"
I2C_SYSFS_DEVICE = (
    "/sys/devices/platform/soc@0/soc@0:bus@30800000/"
    "30a30000.i2c/i2c-1"
)
I2C_ADAPTER_NAME_PATH = "/sys/class/i2c-dev/i2c-1/name"
I2C_ADAPTER_NAME = "30a30000.i2c"
I2C_MAJOR = 89
I2C_MINOR = 1
I2C_ADDRESS = 0x20
I2C_RDWR = 0x0707
I2C_M_RD = 0x0001
I2C_MESSAGE_COUNT = 2
PAIR_BYTES = 2
OUTPUT_PAIR_REGISTER = 0x02
CONFIG_PAIR_REGISTER = 0x06
ALLOWED_REGISTER_SELECTORS = (
    OUTPUT_PAIR_REGISTER,
    CONFIG_PAIR_REGISTER,
)
EXPECTED_ROOT = "/dev/mmcblk2p1"
CAPYBARA_MASK = "/etc/systemd/system/capybara.service"
FRANK_MASK = "/etc/systemd/system/frank.service"
FORBIDDEN_EXECUTABLES = (
    "Eight.Capybara",
    "frankenfirmware",
)
OPEN_FLAGS = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW


class I2cMessage(ctypes.Structure):
    """Linux UAPI struct i2c_msg for this 64-bit target."""

    _fields_ = (
        ("addr", ctypes.c_uint16),
        ("flags", ctypes.c_uint16),
        ("length", ctypes.c_uint16),
        ("buffer", ctypes.c_void_p),
    )


class I2cRdwrData(ctypes.Structure):
    """Linux UAPI struct i2c_rdwr_ioctl_data for this 64-bit target."""

    _fields_ = (
        ("messages", ctypes.POINTER(I2cMessage)),
        ("message_count", ctypes.c_uint32),
    )


_LIBC = ctypes.CDLL(None, use_errno=True)
_LIBC.ioctl.restype = ctypes.c_int


class StateReadError(RuntimeError):
    """A fail-closed platform, transaction, or cleanup error."""


class StateReadRunError(StateReadError):
    """A run error with conservative transaction attribution."""

    def __init__(
        self,
        message: str,
        attempted_transactions: int,
        completed_transactions: int,
        transaction_outcome: str,
    ):
        super().__init__(message)
        self.attempted_transactions = attempted_transactions
        self.completed_transactions = completed_transactions
        self.transaction_outcome = transaction_outcome


class StateReadResult:
    """The fixed four-byte result and its mechanical accounting."""

    __slots__ = (
        "raw",
        "completed_transactions",
        "owner_checks",
    )

    def __init__(
        self,
        raw: bytes,
        completed_transactions: int,
        owner_checks: int,
    ):
        self.raw = raw
        self.completed_transactions = completed_transactions
        self.owner_checks = owner_checks


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _read_text(path: str) -> str:
    return _read_bytes(path).decode("utf-8")


def _require_exact_mask(path: str, unit_name: str) -> None:
    if not os.path.islink(path) or os.readlink(path) != "/dev/null":
        raise StateReadError("{} is not exactly masked".format(unit_name))


def _validate_uapi_layout() -> None:
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        raise StateReadError("helper requires the reviewed 64-bit ABI")
    if ctypes.sizeof(I2cMessage) != 16:
        raise StateReadError("i2c_msg ABI size mismatch")
    if I2cMessage.buffer.offset != 8:
        raise StateReadError("i2c_msg buffer offset mismatch")
    if ctypes.sizeof(I2cRdwrData) != 16:
        raise StateReadError("i2c_rdwr_ioctl_data ABI size mismatch")
    if I2cRdwrData.message_count.offset != 8:
        raise StateReadError("i2c_rdwr_ioctl_data count offset mismatch")


def _find_forbidden_executables() -> List[int]:
    matches = []
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            pid = int(os.path.basename(process_dir))
            executable = os.path.basename(
                os.path.realpath(os.path.join(process_dir, "exe"))
            )
        except (ValueError, FileNotFoundError, PermissionError):
            continue
        if executable in FORBIDDEN_EXECUTABLES:
            matches.append(pid)
    return sorted(matches)


def _validate_fixed_platform() -> os.stat_result:
    if len(sys.argv) != 1:
        raise StateReadError("production helper accepts no arguments")
    if os.geteuid() != 0:
        raise StateReadError("live helper must run as root")

    _validate_uapi_layout()

    command_line = _read_text("/proc/cmdline").split()
    if "root={}".format(EXPECTED_ROOT) not in command_line:
        raise StateReadError("live root is not exact reviewed slot A")

    _require_exact_mask(CAPYBARA_MASK, "capybara.service")
    _require_exact_mask(FRANK_MASK, "frank.service")

    forbidden_processes = _find_forbidden_executables()
    if forbidden_processes:
        raise StateReadError(
            "a forbidden vendor hardware process is running (count={})".format(
                len(forbidden_processes)
            )
        )

    device_lstat = os.lstat(I2C_DEVICE)
    if not stat.S_ISCHR(device_lstat.st_mode):
        raise StateReadError("I2C path is not a direct character device")
    if stat.S_ISLNK(device_lstat.st_mode):
        raise StateReadError("I2C path must not be a symlink")
    if (
        os.major(device_lstat.st_rdev) != I2C_MAJOR
        or os.minor(device_lstat.st_rdev) != I2C_MINOR
    ):
        raise StateReadError("I2C character-device identity mismatch")

    sysfs_device = os.path.realpath("/sys/class/i2c-dev/i2c-1/device")
    if sysfs_device != I2C_SYSFS_DEVICE:
        raise StateReadError("I2C sysfs device mismatch")
    if _read_text(I2C_ADAPTER_NAME_PATH).strip() != I2C_ADAPTER_NAME:
        raise StateReadError("I2C adapter name mismatch")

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


def _require_exclusive_owner(
    target_rdev: int,
    allowed_self_descriptors: Sequence[int] = (),
) -> None:
    unexpected_self = _matching_descriptors(
        "/proc/self",
        target_rdev,
        excluded_descriptors=allowed_self_descriptors,
    )
    if unexpected_self:
        raise StateReadError(
            "current process has an unexpected I2C descriptor (count={})".format(
                len(unexpected_self)
            )
        )
    owners = _find_other_owners(target_rdev, os.getpid())
    if owners:
        raise StateReadError(
            "I2C bus is owned by another process (count={})".format(
                len(owners)
            )
        )


def _invoke_i2c_rdwr(descriptor: int, request: I2cRdwrData) -> int:
    """The helper's only ioctl call site."""

    ctypes.set_errno(0)
    result = _LIBC.ioctl(
        ctypes.c_int(descriptor),
        ctypes.c_ulong(I2C_RDWR),
        ctypes.byref(request),
    )
    if result < 0:
        error_number = ctypes.get_errno() or errno.EIO
        raise OSError(error_number, os.strerror(error_number))
    return int(result)


def _read_fixed_register_pair(descriptor: int, selector: int) -> bytes:
    if selector not in ALLOWED_REGISTER_SELECTORS:
        raise StateReadError("unreviewed register selector rejected")

    selector_buffer = (ctypes.c_uint8 * 1)(selector)
    result_buffer = (ctypes.c_uint8 * PAIR_BYTES)()
    messages = (I2cMessage * I2C_MESSAGE_COUNT)()

    messages[0].addr = I2C_ADDRESS
    messages[0].flags = 0
    messages[0].length = 1
    messages[0].buffer = ctypes.cast(
        selector_buffer,
        ctypes.c_void_p,
    ).value

    messages[1].addr = I2C_ADDRESS
    messages[1].flags = I2C_M_RD
    messages[1].length = PAIR_BYTES
    messages[1].buffer = ctypes.cast(
        result_buffer,
        ctypes.c_void_p,
    ).value

    request = I2cRdwrData(
        ctypes.cast(messages, ctypes.POINTER(I2cMessage)),
        I2C_MESSAGE_COUNT,
    )
    transferred = _invoke_i2c_rdwr(descriptor, request)
    if transferred != I2C_MESSAGE_COUNT:
        raise StateReadError(
            "combined I2C transaction returned an incomplete message count"
        )
    return bytes(result_buffer)


def _read_fixed_state() -> Tuple[StateReadResult, Dict[str, str]]:
    device_stat = _validate_fixed_platform()
    owner_checks = 0
    attempted_transactions = 0
    completed_transactions = 0
    descriptor = None
    body_error = None
    result_raw = None

    _require_exclusive_owner(device_stat.st_rdev)
    owner_checks += 1

    try:
        descriptor = os.open(I2C_DEVICE, OPEN_FLAGS)
        if os.fstat(descriptor).st_rdev != device_stat.st_rdev:
            raise StateReadError("I2C identity changed across open")
        access_mode = fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
        if access_mode != os.O_RDONLY:
            raise StateReadError("I2C descriptor is not read-only")

        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )
        owner_checks += 1

        attempted_transactions = 1
        output_pair = _read_fixed_register_pair(
            descriptor,
            OUTPUT_PAIR_REGISTER,
        )
        completed_transactions = 1

        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )
        owner_checks += 1

        attempted_transactions = 2
        config_pair = _read_fixed_register_pair(
            descriptor,
            CONFIG_PAIR_REGISTER,
        )
        completed_transactions = 2

        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )
        owner_checks += 1
        result_raw = output_pair + config_pair
    except BaseException as exc:  # cleanup and attribution must run on signals
        body_error = exc
    finally:
        close_error = None
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError as exc:
                close_error = exc

    try:
        _require_exclusive_owner(device_stat.st_rdev)
        owner_checks += 1
    except BaseException as exc:
        if body_error is None:
            body_error = exc

    if close_error is not None:
        if body_error is None:
            body_error = StateReadError(
                "I2C descriptor close failed: {}".format(close_error)
            )
        else:
            body_error = StateReadError(
                "{}; descriptor close also failed: {}".format(
                    body_error,
                    close_error,
                )
            )

    if body_error is not None:
        if attempted_transactions == completed_transactions:
            transaction_outcome = (
                "{}-complete-fixed-reads-no-inflight-transaction".format(
                    completed_transactions
                )
            )
        elif attempted_transactions == completed_transactions + 1:
            transaction_outcome = "last-transaction-outcome-unknown"
        else:
            transaction_outcome = "transaction-accounting-invalid"
        raise StateReadRunError(
            str(body_error),
            attempted_transactions,
            completed_transactions,
            transaction_outcome,
        ) from body_error

    if result_raw is None or len(result_raw) != 4:
        raise StateReadRunError(
            "fixed result length invariant failed",
            attempted_transactions,
            completed_transactions,
            "two-complete-fixed-reads",
        )

    result = StateReadResult(
        raw=result_raw,
        completed_transactions=completed_transactions,
        owner_checks=owner_checks,
    )
    metadata = {
        "C0_STATUS": "success",
        "C0_DEVICE": I2C_DEVICE,
        "C0_ADDRESS": "0x20",
        "C0_REGISTER_SELECTORS": "0x02,0x06",
        "C0_DESCRIPTOR_ACCESS": "O_RDONLY",
        "C0_ATTEMPTED_TRANSACTIONS": str(attempted_transactions),
        "C0_COMPLETED_TRANSACTIONS": str(completed_transactions),
        "C0_MASTER_WRITE_MESSAGES": "2",
        "C0_MASTER_WRITE_BYTES": "2",
        "C0_REGISTER_DATA_WRITE_BYTES": "0",
        "C0_READ_MESSAGES": "2",
        "C0_READ_BYTES": str(len(result_raw)),
        "C0_INPUT_REGISTERS_READ": "no",
        "C0_OWNER_CHECKS": str(owner_checks),
        "C0_UNEXPECTED_OWNER_OBSERVED": "no",
        "C0_RAW_SHA256": _sha256_bytes(result_raw),
        "C0_OUTPUT_PAIR_SHA256": _sha256_bytes(result_raw[:2]),
        "C0_CONFIG_PAIR_SHA256": _sha256_bytes(result_raw[2:]),
    }
    return result, metadata


def _emit_metadata(metadata: Dict[str, str]) -> None:
    for key in sorted(metadata):
        print("{}={}".format(key, metadata[key]), file=sys.stderr)


def main() -> int:
    if len(sys.argv) != 1:
        print("C0_STATUS=failed", file=sys.stderr)
        print(
            "C0_ERROR=production helper accepts no arguments",
            file=sys.stderr,
        )
        return 64

    try:
        result, metadata = _read_fixed_state()
    except StateReadRunError as exc:
        print("C0_STATUS=failed", file=sys.stderr)
        print("C0_ERROR={}".format(exc), file=sys.stderr)
        print(
            "C0_ATTEMPTED_TRANSACTIONS={}".format(
                exc.attempted_transactions
            ),
            file=sys.stderr,
        )
        print(
            "C0_COMPLETED_TRANSACTIONS={}".format(
                exc.completed_transactions
            ),
            file=sys.stderr,
        )
        print(
            "C0_TRANSACTION_OUTCOME={}".format(exc.transaction_outcome),
            file=sys.stderr,
        )
        return 1
    except StateReadError as exc:
        print("C0_STATUS=failed", file=sys.stderr)
        print("C0_ERROR={}".format(exc), file=sys.stderr)
        print("C0_ATTEMPTED_TRANSACTIONS=0", file=sys.stderr)
        print("C0_COMPLETED_TRANSACTIONS=0", file=sys.stderr)
        print("C0_TRANSACTION_OUTCOME=no-device-open", file=sys.stderr)
        return 1
    except BaseException as exc:
        print("C0_STATUS=failed", file=sys.stderr)
        print(
            "C0_ERROR=unexpected {}: {}".format(type(exc).__name__, exc),
            file=sys.stderr,
        )
        print("C0_ATTEMPTED_TRANSACTIONS=0", file=sys.stderr)
        print("C0_COMPLETED_TRANSACTIONS=0", file=sys.stderr)
        print("C0_TRANSACTION_OUTCOME=unknown", file=sys.stderr)
        return 1

    _emit_metadata(metadata)
    sys.stdout.buffer.write(result.raw)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
