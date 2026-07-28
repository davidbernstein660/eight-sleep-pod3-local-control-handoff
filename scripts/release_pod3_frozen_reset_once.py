#!/usr/bin/env python3
"""Release and fail-safe park the Pod 3 Frozen MCU reset line once.

Production execution accepts no arguments. It is fixed to /dev/i2c-1,
PCAL6416A address 0x20, and the exact R-0 held-reset preimage:

    Output 0/1:        fc 7f
    Configuration 0/1: fc 77

The only register-data writes expressible by this helper are two dedicated
two-byte transactions:

    06 fd  (Configuration Port 0: release reset to high impedance)
    02 fd  (Output Port 0: park reset latch high)

Configuration is written first so P0_0 becomes an input and releases reset.
The output latch is then parked high, making a future accidental direction
change release reset rather than assert it. P0_1 remains output-low, so the
communications gate remains enabled. No write can carry a Port-1 data byte.

The helper verifies the exact held-reset preimage, the released intermediate,
and the fail-safe parked final state. It has no retry or implicit reset
assertion. Any ambiguous outcome stops and requires review. Evidence stays in
memory until the I2C descriptor is closed, then exactly twelve snapshot bytes
are emitted on stdout. Metadata and failures are emitted on stderr.

O_RDWR is inherently write-capable. The safety boundary is reviewed code:
two fixed payload constructors, literal length two, no caller-controlled bus,
address, selector, value, length, or retry, plus exact preimage and readback
gates. This source does not authorize a live I2C write.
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
I2C_KERNEL_DEVICE = "/sys/bus/i2c/devices/1-0020"
I2C_MAJOR = 89
I2C_MINOR = 1
I2C_ADDRESS = 0x20
I2C_RDWR = 0x0707
I2C_M_RD = 0x0001
READ_MESSAGE_COUNT = 2
WRITE_MESSAGE_COUNT = 1
PAIR_BYTES = 2
OUTPUT_PAIR_REGISTER = 0x02
CONFIG_PAIR_REGISTER = 0x06
ALLOWED_READ_SELECTORS = (
    OUTPUT_PAIR_REGISTER,
    CONFIG_PAIR_REGISTER,
)
EXPECTED_PRE_STATE = bytes((0xFC, 0x7F, 0xFC, 0x77))
EXPECTED_RELEASE_STATE = bytes((0xFC, 0x7F, 0xFD, 0x77))
EXPECTED_FINAL_STATE = bytes((0xFD, 0x7F, 0xFD, 0x77))
EXPECTED_ROOT = "/dev/mmcblk2p1"
CAPYBARA_MASK = "/etc/systemd/system/capybara.service"
FRANK_MASK = "/etc/systemd/system/frank.service"
FORBIDDEN_EXECUTABLES = (
    "Eight.Capybara",
    "frankenfirmware",
)
FORBIDDEN_GPIO_LABEL_PARTS = (
    "pca953",
    "pcal6416",
)
OPEN_FLAGS = os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW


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


class ResetReleaseError(RuntimeError):
    """A fail-closed platform, state, transaction, or cleanup error."""


class ResetReleaseRunError(ResetReleaseError):
    """A run error with conservative transaction attribution."""

    def __init__(
        self,
        message: str,
        stage: str,
        reads_attempted: int,
        reads_completed: int,
        writes_attempted: int,
        writes_completed: int,
        write_outcome: str,
    ):
        super().__init__(message)
        self.stage = stage
        self.reads_attempted = reads_attempted
        self.reads_completed = reads_completed
        self.writes_attempted = writes_attempted
        self.writes_completed = writes_completed
        self.write_outcome = write_outcome


class ResetReleaseResult:
    """Three exact four-byte snapshots and mechanical accounting."""

    __slots__ = (
        "raw",
        "owner_checks",
        "binding_checks",
        "reads_completed",
        "writes_completed",
    )

    def __init__(
        self,
        raw: bytes,
        owner_checks: int,
        binding_checks: int,
        reads_completed: int,
        writes_completed: int,
    ):
        self.raw = raw
        self.owner_checks = owner_checks
        self.binding_checks = binding_checks
        self.reads_completed = reads_completed
        self.writes_completed = writes_completed


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _read_text(path: str) -> str:
    return _read_bytes(path).decode("utf-8")


def _require_exact_mask(path: str, unit_name: str) -> None:
    if not os.path.islink(path) or os.readlink(path) != "/dev/null":
        raise ResetReleaseError("{} is not exactly masked".format(unit_name))


def _validate_uapi_layout() -> None:
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        raise ResetReleaseError("helper requires the reviewed 64-bit ABI")
    if ctypes.sizeof(I2cMessage) != 16:
        raise ResetReleaseError("i2c_msg ABI size mismatch")
    if I2cMessage.buffer.offset != 8:
        raise ResetReleaseError("i2c_msg buffer offset mismatch")
    if ctypes.sizeof(I2cRdwrData) != 16:
        raise ResetReleaseError("i2c_rdwr_ioctl_data ABI size mismatch")
    if I2cRdwrData.message_count.offset != 8:
        raise ResetReleaseError("i2c_rdwr_ioctl_data count offset mismatch")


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


def _require_no_kernel_binding() -> None:
    if os.path.lexists(I2C_KERNEL_DEVICE):
        raise ResetReleaseError(
            "I2C address 1-0020 is instantiated in the kernel"
        )
    for gpiochip in glob.glob("/sys/class/gpio/gpiochip*"):
        label_path = os.path.join(gpiochip, "label")
        try:
            label = _read_text(label_path).strip().lower()
        except (FileNotFoundError, PermissionError):
            raise ResetReleaseError("gpiochip label identity became unreadable")
        if any(part in label for part in FORBIDDEN_GPIO_LABEL_PARTS):
            raise ResetReleaseError(
                "a pca953x-family gpiochip is registered"
            )


def _validate_fixed_platform() -> os.stat_result:
    if len(sys.argv) != 1:
        raise ResetReleaseError("production helper accepts no arguments")
    if os.geteuid() != 0:
        raise ResetReleaseError("live helper must run as root")

    _validate_uapi_layout()

    command_line = _read_text("/proc/cmdline").split()
    if "root={}".format(EXPECTED_ROOT) not in command_line:
        raise ResetReleaseError("live root is not exact reviewed slot A")

    _require_exact_mask(CAPYBARA_MASK, "capybara.service")
    _require_exact_mask(FRANK_MASK, "frank.service")

    forbidden_processes = _find_forbidden_executables()
    if forbidden_processes:
        raise ResetReleaseError(
            "a forbidden vendor hardware process is running (count={})".format(
                len(forbidden_processes)
            )
        )

    device_lstat = os.lstat(I2C_DEVICE)
    if not stat.S_ISCHR(device_lstat.st_mode):
        raise ResetReleaseError("I2C path is not a direct character device")
    if stat.S_ISLNK(device_lstat.st_mode):
        raise ResetReleaseError("I2C path must not be a symlink")
    if (
        os.major(device_lstat.st_rdev) != I2C_MAJOR
        or os.minor(device_lstat.st_rdev) != I2C_MINOR
    ):
        raise ResetReleaseError("I2C character-device identity mismatch")

    sysfs_device = os.path.realpath("/sys/class/i2c-dev/i2c-1/device")
    if sysfs_device != I2C_SYSFS_DEVICE:
        raise ResetReleaseError("I2C sysfs device mismatch")
    if _read_text(I2C_ADAPTER_NAME_PATH).strip() != I2C_ADAPTER_NAME:
        raise ResetReleaseError("I2C adapter name mismatch")

    _require_no_kernel_binding()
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
        raise ResetReleaseError(
            "current process has an unexpected I2C descriptor (count={})".format(
                len(unexpected_self)
            )
        )
    owners = _find_other_owners(target_rdev, os.getpid())
    if owners:
        raise ResetReleaseError(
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
    if selector not in ALLOWED_READ_SELECTORS:
        raise ResetReleaseError("unreviewed read selector rejected")

    selector_buffer = (ctypes.c_uint8 * 1)(selector)
    result_buffer = (ctypes.c_uint8 * PAIR_BYTES)()
    messages = (I2cMessage * READ_MESSAGE_COUNT)()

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
        READ_MESSAGE_COUNT,
    )
    transferred = _invoke_i2c_rdwr(descriptor, request)
    if transferred != READ_MESSAGE_COUNT:
        raise ResetReleaseError(
            "combined I2C read returned an incomplete message count"
        )
    return bytes(result_buffer)


def _write_fixed_output_port0_fd(descriptor: int) -> None:
    """Write literal [Output Port 0 selector, 0xfd], and nothing else."""

    payload = (ctypes.c_uint8 * 2)(0x02, 0xFD)
    if ctypes.sizeof(payload) != 2:
        raise ResetReleaseError("Output Port 0 payload length invariant failed")
    messages = (I2cMessage * WRITE_MESSAGE_COUNT)()
    messages[0].addr = I2C_ADDRESS
    messages[0].flags = 0
    messages[0].length = 2
    messages[0].buffer = ctypes.cast(payload, ctypes.c_void_p).value
    request = I2cRdwrData(
        ctypes.cast(messages, ctypes.POINTER(I2cMessage)),
        WRITE_MESSAGE_COUNT,
    )
    transferred = _invoke_i2c_rdwr(descriptor, request)
    if transferred != WRITE_MESSAGE_COUNT:
        raise ResetReleaseError(
            "Output Port 0 write returned an incomplete message count"
        )


def _write_fixed_config_port0_fd(descriptor: int) -> None:
    """Write literal [Configuration Port 0 selector, 0xfd], and nothing else."""

    payload = (ctypes.c_uint8 * 2)(0x06, 0xFD)
    if ctypes.sizeof(payload) != 2:
        raise ResetReleaseError(
            "Configuration Port 0 payload length invariant failed"
        )
    messages = (I2cMessage * WRITE_MESSAGE_COUNT)()
    messages[0].addr = I2C_ADDRESS
    messages[0].flags = 0
    messages[0].length = 2
    messages[0].buffer = ctypes.cast(payload, ctypes.c_void_p).value
    request = I2cRdwrData(
        ctypes.cast(messages, ctypes.POINTER(I2cMessage)),
        WRITE_MESSAGE_COUNT,
    )
    transferred = _invoke_i2c_rdwr(descriptor, request)
    if transferred != WRITE_MESSAGE_COUNT:
        raise ResetReleaseError(
            "Configuration Port 0 write returned an incomplete message count"
        )


def _require_snapshot(name: str, observed: bytes, expected: bytes) -> None:
    if observed != expected:
        raise ResetReleaseError(
            "{} state mismatch (observed_sha256={})".format(
                name,
                _sha256_bytes(observed),
            )
        )


def _fixed_write_outcome(
    writes_attempted: int,
    writes_completed: int,
) -> str:
    if writes_attempted == 0 and writes_completed == 0:
        return "no-register-data-write-attempted"
    if writes_attempted == writes_completed:
        return "{}-complete-fixed-data-writes-no-inflight-write".format(
            writes_completed
        )
    if writes_attempted == writes_completed + 1:
        return "last-fixed-data-write-outcome-unknown"
    return "write-accounting-invalid"


def _release_fixed_frozen_reset() -> Tuple[ResetReleaseResult, Dict[str, str]]:
    device_stat = _validate_fixed_platform()
    owner_checks = 0
    binding_checks = 0
    reads_attempted = 0
    reads_completed = 0
    writes_attempted = 0
    writes_completed = 0
    descriptor = None
    body_error = None
    stage = "before-device-open"
    evidence_raw = None

    def gate(allowed_descriptor: Sequence[int] = ()) -> None:
        nonlocal owner_checks, binding_checks
        _require_no_kernel_binding()
        binding_checks += 1
        _require_exclusive_owner(
            device_stat.st_rdev,
            allowed_self_descriptors=allowed_descriptor,
        )
        owner_checks += 1

    gate()

    try:
        descriptor = os.open(I2C_DEVICE, OPEN_FLAGS)
        if os.fstat(descriptor).st_rdev != device_stat.st_rdev:
            raise ResetReleaseError("I2C identity changed across open")
        access_mode = fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE
        if access_mode != os.O_RDWR:
            raise ResetReleaseError("I2C descriptor is not read-write")

        gate((descriptor,))

        stage = "preimage-output-read"
        reads_attempted += 1
        pre_output = _read_fixed_register_pair(
            descriptor,
            OUTPUT_PAIR_REGISTER,
        )
        reads_completed += 1
        gate((descriptor,))

        stage = "preimage-config-read"
        reads_attempted += 1
        pre_config = _read_fixed_register_pair(
            descriptor,
            CONFIG_PAIR_REGISTER,
        )
        reads_completed += 1
        gate((descriptor,))
        pre_state = pre_output + pre_config
        _require_snapshot("preimage", pre_state, EXPECTED_PRE_STATE)

        stage = "configuration-port0-release-write"
        writes_attempted += 1
        _write_fixed_config_port0_fd(descriptor)
        writes_completed += 1
        gate((descriptor,))

        stage = "release-readback-output"
        reads_attempted += 1
        latch_output = _read_fixed_register_pair(
            descriptor,
            OUTPUT_PAIR_REGISTER,
        )
        reads_completed += 1
        gate((descriptor,))

        stage = "release-readback-config"
        reads_attempted += 1
        latch_config = _read_fixed_register_pair(
            descriptor,
            CONFIG_PAIR_REGISTER,
        )
        reads_completed += 1
        gate((descriptor,))
        release_state = latch_output + latch_config
        _require_snapshot(
            "released intermediate",
            release_state,
            EXPECTED_RELEASE_STATE,
        )

        stage = "output-port0-fail-safe-park-write"
        writes_attempted += 1
        _write_fixed_output_port0_fd(descriptor)
        writes_completed += 1
        gate((descriptor,))

        stage = "final-readback-output"
        reads_attempted += 1
        final_output = _read_fixed_register_pair(
            descriptor,
            OUTPUT_PAIR_REGISTER,
        )
        reads_completed += 1
        gate((descriptor,))

        stage = "final-readback-config"
        reads_attempted += 1
        final_config = _read_fixed_register_pair(
            descriptor,
            CONFIG_PAIR_REGISTER,
        )
        reads_completed += 1
        gate((descriptor,))
        final_state = final_output + final_config
        _require_snapshot("final", final_state, EXPECTED_FINAL_STATE)
        evidence_raw = pre_state + release_state + final_state
        stage = "complete-before-close"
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
        gate()
    except BaseException as exc:
        if body_error is None:
            body_error = exc

    if close_error is not None:
        if body_error is None:
            body_error = ResetReleaseError(
                "I2C descriptor close failed: {}".format(close_error)
            )
        else:
            body_error = ResetReleaseError(
                "{}; descriptor close also failed: {}".format(
                    body_error,
                    close_error,
                )
            )

    if body_error is not None:
        raise ResetReleaseRunError(
            str(body_error),
            stage,
            reads_attempted,
            reads_completed,
            writes_attempted,
            writes_completed,
            _fixed_write_outcome(writes_attempted, writes_completed),
        ) from body_error

    if evidence_raw is None or len(evidence_raw) != 12:
        raise ResetReleaseRunError(
            "fixed evidence length invariant failed",
            stage,
            reads_attempted,
            reads_completed,
            writes_attempted,
            writes_completed,
            _fixed_write_outcome(writes_attempted, writes_completed),
        )

    result = ResetReleaseResult(
        raw=evidence_raw,
        owner_checks=owner_checks,
        binding_checks=binding_checks,
        reads_completed=reads_completed,
        writes_completed=writes_completed,
    )
    metadata = {
        "R1_STATUS": "success",
        "R1_DEVICE": I2C_DEVICE,
        "R1_ADDRESS": "0x20",
        "R1_DESCRIPTOR_ACCESS": "O_RDWR",
        "R1_READ_SELECTORS": "0x02,0x06",
        "R1_FIXED_WRITE_PAYLOADS": "06fd,02fd",
        "R1_READ_TRANSACTIONS": str(reads_completed),
        "R1_READ_SELECTOR_WRITE_MESSAGES": "6",
        "R1_READ_SELECTOR_WRITE_BYTES": "6",
        "R1_READ_MESSAGES": "6",
        "R1_READ_BYTES": "12",
        "R1_DATA_WRITE_TRANSACTIONS": str(writes_completed),
        "R1_DATA_WRITE_MESSAGES": "2",
        "R1_DATA_WRITE_TOTAL_BYTES": "4",
        "R1_REGISTER_DATA_WRITE_BYTES": "2",
        "R1_PORT1_REGISTER_DATA_WRITE_BYTES": "0",
        "R1_TOTAL_I2C_TRANSACTIONS": str(
            reads_completed + writes_completed
        ),
        "R1_INPUT_REGISTERS_READ": "no",
        "R1_OWNER_CHECKS": str(owner_checks),
        "R1_BINDING_CHECKS": str(binding_checks),
        "R1_UNEXPECTED_OWNER_OBSERVED": "no",
        "R1_KERNEL_DRIVER_BOUND": "no",
        "R1_RESET_DIRECTION_CHANGED": "yes-output-to-input",
        "R1_RESET_LATCH_FINAL": "high",
        "R1_RESET_FINAL": "input-high-z-released",
        "R1_COMM_FINAL": "output-low-enabled",
        "R1_PRE_STATE": EXPECTED_PRE_STATE.hex(),
        "R1_RELEASE_STATE": EXPECTED_RELEASE_STATE.hex(),
        "R1_FINAL_STATE": EXPECTED_FINAL_STATE.hex(),
        "R1_RAW_SHA256": _sha256_bytes(evidence_raw),
        "R1_PRE_STATE_SHA256": _sha256_bytes(evidence_raw[0:4]),
        "R1_RELEASE_STATE_SHA256": _sha256_bytes(evidence_raw[4:8]),
        "R1_FINAL_STATE_SHA256": _sha256_bytes(evidence_raw[8:12]),
    }
    return result, metadata


def _emit_metadata(metadata: Dict[str, str]) -> None:
    for key in sorted(metadata):
        print("{}={}".format(key, metadata[key]), file=sys.stderr)


def main() -> int:
    if len(sys.argv) != 1:
        print("R1_STATUS=failed", file=sys.stderr)
        print(
            "R1_ERROR=production helper accepts no arguments",
            file=sys.stderr,
        )
        return 64

    try:
        result, metadata = _release_fixed_frozen_reset()
    except ResetReleaseRunError as exc:
        print("R1_STATUS=failed", file=sys.stderr)
        print("R1_ERROR={}".format(exc), file=sys.stderr)
        print("R1_STAGE={}".format(exc.stage), file=sys.stderr)
        print(
            "R1_READS_ATTEMPTED={}".format(exc.reads_attempted),
            file=sys.stderr,
        )
        print(
            "R1_READS_COMPLETED={}".format(exc.reads_completed),
            file=sys.stderr,
        )
        print(
            "R1_DATA_WRITES_ATTEMPTED={}".format(exc.writes_attempted),
            file=sys.stderr,
        )
        print(
            "R1_DATA_WRITES_COMPLETED={}".format(exc.writes_completed),
            file=sys.stderr,
        )
        print(
            "R1_WRITE_OUTCOME={}".format(exc.write_outcome),
            file=sys.stderr,
        )
        return 1
    except ResetReleaseError as exc:
        print("R1_STATUS=failed", file=sys.stderr)
        print("R1_ERROR={}".format(exc), file=sys.stderr)
        print("R1_DATA_WRITES_ATTEMPTED=0", file=sys.stderr)
        print("R1_DATA_WRITES_COMPLETED=0", file=sys.stderr)
        print(
            "R1_WRITE_OUTCOME=no-register-data-write-attempted",
            file=sys.stderr,
        )
        return 1
    except BaseException as exc:
        print("R1_STATUS=failed", file=sys.stderr)
        print(
            "R1_ERROR=unexpected {}: {}".format(type(exc).__name__, exc),
            file=sys.stderr,
        )
        print("R1_DATA_WRITES_ATTEMPTED=0", file=sys.stderr)
        print("R1_DATA_WRITES_COMPLETED=0", file=sys.stderr)
        print("R1_WRITE_OUTCOME=unknown", file=sys.stderr)
        return 1

    _emit_metadata(metadata)
    sys.stdout.buffer.write(result.raw)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
