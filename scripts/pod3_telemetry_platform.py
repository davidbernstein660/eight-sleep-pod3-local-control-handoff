#!/usr/bin/env python3
"""Fail-closed local platform boundary for Pod 3 telemetry.

This module owns strict deployment-file loading, exact Pod/UART identity
checks, a read-only Frozen descriptor, byte-for-byte termios restoration, and
permanent privilege drop.  It has no network, MQTT, subprocess, UART-write,
I2C, GPIO, or service-control capability.

The dedicated numeric service UID/GID remain an inventory gate.  Production
initialization refuses to drop privileges until reviewed constants replace
the ``None`` placeholders below.
"""

import copy
import errno
import fcntl
import glob
import hashlib
import json
import os
import re
import stat
import termios
from typing import Dict, Optional, Sequence, Tuple


CONFIG_DIRECTORY = "/etc/eight-local/mqtt"
CONFIG_PATH = CONFIG_DIRECTORY + "/config.json"
CREDENTIALS_PATH = CONFIG_DIRECTORY + "/credentials.json"

SERVICE_ACCOUNT_NAME = "pod3telemetry"
SERVICE_UID = None
SERVICE_GID = None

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

PRIVATE_DIRECTORY_MODE = 0o700
PRIVATE_FILE_MODE = 0o600
MAX_DEPLOYMENT_FILE_BYTES = 4096
PLAIN_MQTT_PORT = 1883
NODE_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


class PlatformError(RuntimeError):
    """A fail-closed platform, configuration, or cleanup error."""


class DeploymentConfig:
    """Sanitized deployment configuration plus secret-bearing credentials."""

    __slots__ = (
        "broker_host",
        "broker_port",
        "node_id",
        "password",
        "transport",
        "username",
    )

    def __init__(
        self,
        broker_host: str,
        broker_port: int,
        node_id: str,
        transport: str,
        username: str,
        password: bytes,
    ):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.node_id = node_id
        self.transport = transport
        self.username = username
        self.password = password

    def __repr__(self) -> str:
        return (
            "DeploymentConfig(node_id={!r}, transport={!r}, "
            "broker_endpoint=<redacted>, credentials=<redacted>)"
        ).format(self.node_id, self.transport)


class FrozenUart:
    """One configured read-only UART descriptor with its exact preimage."""

    __slots__ = ("descriptor", "device_rdev", "original_termios")

    def __init__(
        self,
        descriptor: int,
        device_rdev: int,
        original_termios: Sequence,
    ):
        self.descriptor = descriptor
        self.device_rdev = device_rdev
        self.original_termios = copy.deepcopy(list(original_termios))

    def read(self, maximum_bytes: int = 4096) -> bytes:
        if type(maximum_bytes) is not int or not 1 <= maximum_bytes <= 4096:
            raise ValueError("UART read size is outside the reviewed bound")
        if self.descriptor is None:
            raise PlatformError("Frozen UART is already closed")
        try:
            return os.read(self.descriptor, maximum_bytes)
        except BlockingIOError:
            return b""
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                return b""
            raise PlatformError("Frozen UART read failed") from exc

    def require_exclusive_owner(self) -> None:
        if self.descriptor is None:
            raise PlatformError("Frozen UART is already closed")
        _require_exclusive_owner(
            self.device_rdev,
            allowed_self_descriptors=(self.descriptor,),
        )

    def restore_and_close(self) -> None:
        descriptor = self.descriptor
        if descriptor is None:
            return
        self.descriptor = None
        primary_error = None
        try:
            termios.tcsetattr(
                descriptor,
                termios.TCSANOW,
                self.original_termios,
            )
            restored = termios.tcgetattr(descriptor)
            if restored != self.original_termios:
                raise PlatformError(
                    "Frozen UART termios did not restore byte-for-byte"
                )
        except BaseException as exc:
            primary_error = exc
        try:
            os.close(descriptor)
        except BaseException as exc:
            if primary_error is not None:
                raise PlatformError(
                    "termios restore and descriptor close both failed"
                ) from exc
            raise PlatformError("Frozen UART descriptor close failed") from exc
        if primary_error is not None:
            raise PlatformError("Frozen UART termios restoration failed") from (
                primary_error
            )
        _require_exclusive_owner(self.device_rdev)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate deployment key")
        result[key] = value
    return result


def _canonical_ipv4(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("broker_host must be text")
    parts = value.split(".")
    if len(parts) != 4:
        raise ValueError("broker_host must be canonical numeric IPv4")
    normalized = []
    for part in parts:
        if (
            not part
            or not part.isascii()
            or not part.isdecimal()
            or (len(part) > 1 and part.startswith("0"))
        ):
            raise ValueError("broker_host must be canonical numeric IPv4")
        number = int(part, 10)
        if not 0 <= number <= 255:
            raise ValueError("broker_host must be canonical numeric IPv4")
        normalized.append(str(number))
    candidate = ".".join(normalized)
    if candidate != value:
        raise ValueError("broker_host must be canonical numeric IPv4")
    octets = tuple(int(part, 10) for part in normalized)
    is_private = (
        octets[0] == 10
        or (octets[0] == 172 and 16 <= octets[1] <= 31)
        or (octets[0] == 192 and octets[1] == 168)
    )
    if not is_private:
        raise ValueError("broker_host must be RFC1918 private IPv4")
    return candidate


def _strict_credential_text(value, label: str) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 512
        or "\x00" in value
    ):
        raise ValueError("{} is empty or invalid".format(label))
    encoded = value.encode("utf-8", errors="strict")
    if not 1 <= len(encoded) <= 1024:
        raise ValueError("{} encoded length is invalid".format(label))
    return value


def _validate_no_symlink_chain(path: str) -> None:
    if not isinstance(path, str) or not path.startswith("/"):
        raise PlatformError("deployment path must be absolute")
    components = [part for part in path.split("/") if part]
    current = "/"
    for component in components:
        current = os.path.join(current, component)
        try:
            info = os.lstat(current)
        except OSError as exc:
            raise PlatformError(
                "required deployment path is unavailable"
            ) from exc
        if stat.S_ISLNK(info.st_mode):
            raise PlatformError("deployment path contains a symlink")


def _read_private_file(
    path: str,
    expected_uid: int,
    expected_gid: int,
    expected_parent: str,
) -> bytes:
    _validate_no_symlink_chain(path)
    if os.path.dirname(path) != expected_parent:
        raise PlatformError("deployment file has unexpected parent")
    parent_info = os.lstat(expected_parent)
    if (
        not stat.S_ISDIR(parent_info.st_mode)
        or stat.S_IMODE(parent_info.st_mode) != PRIVATE_DIRECTORY_MODE
        or parent_info.st_uid != expected_uid
        or parent_info.st_gid != expected_gid
    ):
        raise PlatformError("deployment directory metadata mismatch")
    file_info = os.lstat(path)
    if (
        not stat.S_ISREG(file_info.st_mode)
        or stat.S_IMODE(file_info.st_mode) != PRIVATE_FILE_MODE
        or file_info.st_uid != expected_uid
        or file_info.st_gid != expected_gid
    ):
        raise PlatformError("deployment file metadata mismatch")

    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags)
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_dev != file_info.st_dev
            or opened.st_ino != file_info.st_ino
            or stat.S_IMODE(opened.st_mode) != PRIVATE_FILE_MODE
            or opened.st_uid != expected_uid
            or opened.st_gid != expected_gid
        ):
            raise PlatformError("opened deployment file identity mismatch")
        chunks = []
        total = 0
        while True:
            chunk = os.read(descriptor, 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_DEPLOYMENT_FILE_BYTES:
                raise PlatformError("deployment file exceeds local bound")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _parse_strict_object(raw: bytes, expected_keys) -> Dict:
    if not raw or raw.startswith(b"\xef\xbb\xbf"):
        raise PlatformError("deployment JSON encoding is invalid")
    try:
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(text, object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, ValueError) as exc:
        raise PlatformError("deployment JSON is malformed") from exc
    if not isinstance(value, dict) or set(value) != set(expected_keys):
        raise PlatformError("deployment JSON key set mismatch")
    if any(isinstance(item, (dict, list)) for item in value.values()):
        raise PlatformError("structured deployment values are forbidden")
    return value


def load_deployment_config_from_paths(
    config_path: str,
    credentials_path: str,
    expected_uid: int,
    expected_gid: int,
) -> DeploymentConfig:
    parent = os.path.dirname(config_path)
    if parent != os.path.dirname(credentials_path):
        raise PlatformError("deployment files do not share one directory")
    config = _parse_strict_object(
        _read_private_file(
            config_path,
            expected_uid,
            expected_gid,
            parent,
        ),
        ("broker_host", "broker_port", "node_id", "transport"),
    )
    credentials = _parse_strict_object(
        _read_private_file(
            credentials_path,
            expected_uid,
            expected_gid,
            parent,
        ),
        ("username", "password"),
    )

    try:
        broker_host = _canonical_ipv4(config["broker_host"])
    except ValueError as exc:
        raise PlatformError("broker_host is invalid") from exc
    broker_port = config["broker_port"]
    if type(broker_port) is not int or broker_port != PLAIN_MQTT_PORT:
        raise PlatformError(
            "plain broker_port must be exact reviewed port 1883"
        )
    node_id = config["node_id"]
    if (
        not isinstance(node_id, str)
        or NODE_ID_PATTERN.fullmatch(node_id) is None
    ):
        raise PlatformError("node_id is invalid")
    if config["transport"] != "plain":
        raise PlatformError("only reviewed plain transport is implemented")
    try:
        username = _strict_credential_text(
            credentials["username"],
            "username",
        )
        password_text = _strict_credential_text(
            credentials["password"],
            "password",
        )
    except (UnicodeEncodeError, ValueError) as exc:
        raise PlatformError("credentials are invalid") from exc
    return DeploymentConfig(
        broker_host,
        broker_port,
        node_id,
        "plain",
        username,
        password_text.encode("utf-8"),
    )


def load_fixed_deployment_config() -> DeploymentConfig:
    if os.geteuid() != 0:
        raise PlatformError("deployment configuration requires root startup")
    return load_deployment_config_from_paths(
        CONFIG_PATH,
        CREDENTIALS_PATH,
        0,
        0,
    )


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _read_text(path: str) -> str:
    return _read_bytes(path).decode("utf-8")


def _configured_read_attributes(original: Sequence):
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
        raise PlatformError("Frozen UART initialization requires root")
    if "root={}".format(EXPECTED_ROOT) not in _read_text(
        "/proc/cmdline"
    ).split():
        raise PlatformError("live root is not exact reviewed slot A")
    for mask_path, unit_name in (
        (CAPYBARA_MASK, "capybara.service"),
        (FRANK_MASK, "frank.service"),
    ):
        if (
            not os.path.islink(mask_path)
            or os.readlink(mask_path) != "/dev/null"
        ):
            raise PlatformError("{} is not exactly masked".format(unit_name))

    machine_data = _read_bytes(FROZEN_MACHINE_JSON)
    if hashlib.sha256(machine_data).hexdigest() != (
        FROZEN_MACHINE_JSON_SHA256
    ):
        raise PlatformError("slot-A machine.json hash mismatch")
    try:
        machine = json.loads(machine_data.decode("utf-8"))
        frozen_port = machine["A00"]["frozenPort"]
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise PlatformError("machine Frozen mapping is unreadable") from exc
    if frozen_port != FROZEN_DEVICE:
        raise PlatformError("machine Frozen port mismatch")

    device_info = os.lstat(FROZEN_DEVICE)
    if (
        not stat.S_ISCHR(device_info.st_mode)
        or stat.S_ISLNK(device_info.st_mode)
        or os.major(device_info.st_rdev) != FROZEN_MAJOR
        or os.minor(device_info.st_rdev) != FROZEN_MINOR
    ):
        raise PlatformError("Frozen character-device identity mismatch")
    if (
        os.path.realpath("/sys/class/tty/ttymxc2/device")
        != FROZEN_SYSFS_DEVICE
    ):
        raise PlatformError("Frozen sysfs device mismatch")
    if os.path.basename(
        os.path.realpath("/sys/class/tty/ttymxc2/device/driver")
    ) != FROZEN_DRIVER:
        raise PlatformError("Frozen UART driver mismatch")
    return device_info


def _matching_descriptors(
    process_dir: str,
    target_rdev: int,
    excluded_descriptors: Sequence[int] = (),
):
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
            descriptor_info = os.stat(descriptor_path)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if (
            stat.S_ISCHR(descriptor_info.st_mode)
            and descriptor_info.st_rdev == target_rdev
        ):
            matches.append(descriptor)
    return sorted(matches)


def _require_vendor_hardware_processes_absent() -> None:
    count = 0
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            executable = os.path.basename(
                os.path.realpath(os.path.join(process_dir, "exe"))
            )
        except (FileNotFoundError, PermissionError):
            continue
        if executable in FORBIDDEN_HARDWARE_EXECUTABLES:
            count += 1
    if count:
        raise PlatformError(
            "a forbidden vendor hardware process is running"
        )


def _require_exclusive_owner(
    target_rdev: int,
    allowed_self_descriptors: Sequence[int] = (),
) -> None:
    _require_vendor_hardware_processes_absent()
    if _matching_descriptors(
        "/proc/self",
        target_rdev,
        excluded_descriptors=allowed_self_descriptors,
    ):
        raise PlatformError(
            "current process has an unexpected Frozen descriptor"
        )
    for process_dir in glob.glob("/proc/[0-9]*"):
        try:
            pid = int(os.path.basename(process_dir))
        except ValueError:
            continue
        if pid == os.getpid():
            continue
        if _matching_descriptors(process_dir, target_rdev):
            raise PlatformError("Frozen UART is owned by another process")


def open_fixed_read_only_uart() -> FrozenUart:
    device_info = _validate_fixed_platform()
    _require_exclusive_owner(device_info.st_rdev)
    flags = (
        os.O_RDONLY
        | os.O_NOCTTY
        | os.O_NONBLOCK
        | os.O_CLOEXEC
    )
    descriptor = os.open(FROZEN_DEVICE, flags)
    original = None
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISCHR(opened.st_mode)
            or opened.st_rdev != device_info.st_rdev
            or (fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE)
            != os.O_RDONLY
            or not (
                fcntl.fcntl(descriptor, fcntl.F_GETFD)
                & fcntl.FD_CLOEXEC
            )
        ):
            raise PlatformError("opened Frozen descriptor identity mismatch")
        _require_exclusive_owner(
            device_info.st_rdev,
            allowed_self_descriptors=(descriptor,),
        )
        original = termios.tcgetattr(descriptor)
        configured = _configured_read_attributes(original)
        termios.tcsetattr(descriptor, termios.TCSANOW, configured)
        if termios.tcgetattr(descriptor) != configured:
            raise PlatformError("Frozen UART termios configuration mismatch")
        return FrozenUart(descriptor, device_info.st_rdev, original)
    except BaseException:
        if original is not None:
            try:
                termios.tcsetattr(descriptor, termios.TCSANOW, original)
            except BaseException:
                pass
        os.close(descriptor)
        raise


def require_service_identity_selected() -> Tuple[int, int]:
    if (
        type(SERVICE_UID) is not int
        or type(SERVICE_GID) is not int
        or SERVICE_UID <= 0
        or SERVICE_GID <= 0
    ):
        raise PlatformError(
            "dedicated numeric service identity is not reviewed"
        )
    return SERVICE_UID, SERVICE_GID


def drop_privileges_permanently(uid: int, gid: int) -> None:
    if os.geteuid() != 0:
        raise PlatformError("privilege drop requires root startup")
    if type(uid) is not int or type(gid) is not int or uid <= 0 or gid <= 0:
        raise PlatformError("service UID/GID is invalid")
    os.setgroups([])
    os.setresgid(gid, gid, gid)
    os.setresuid(uid, uid, uid)
    if (
        os.getuid() != uid
        or os.geteuid() != uid
        or os.getgid() != gid
        or os.getegid() != gid
        or os.getgroups()
    ):
        raise PlatformError("privilege-drop identity proof failed")

    regain_succeeded = False
    try:
        os.setresuid(0, 0, 0)
        regain_succeeded = True
    except PermissionError:
        pass
    if regain_succeeded:
        raise PlatformError("root UID was regained after privilege drop")
    try:
        os.setresgid(0, 0, 0)
        regain_succeeded = True
    except PermissionError:
        pass
    if regain_succeeded:
        raise PlatformError("root GID was regained after privilege drop")
