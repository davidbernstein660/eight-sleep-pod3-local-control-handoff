#!/usr/bin/env python3
"""Validate Frank's exact private namespace without starting Frank.

This helper is intended to run once inside the reviewed transient
``eight-local-frank-namespace-probe.service``. It accepts no arguments and
performs read-only checks of:

* the volatile ``/persistent`` and read-only ``/deviceinfo`` bind views;
* the fixed run-info file and metadata-only identity placeholders;
* machine configuration visibility and MCU-update payload invisibility;
* effective/bounding capabilities and ``NoNewPrivileges``;
* the devices-cgroup allow rules for both UARTs and denial for I2C; and
* the target's systemd-247 ``-SECCOMP`` build fact.

The only socket operation creates and immediately closes an unconnected
AF_INET socket. It does not bind, connect, listen, send, or receive. This
demonstrates that ``RestrictAddressFamilies=`` is inert on the captured
``-SECCOMP`` target and is never credited as network isolation.

The helper never opens UART, I2C, GPIO, or a block device; writes a file;
mounts anything; controls a service; or starts Frank. Device access is
validated from character-device metadata and the current cgroup's
``devices.list`` only. Identity contents are never opened.

This source does not authorize a live namespace probe.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import socket
import stat
import subprocess
import sys
from typing import Final, Iterable, List, Sequence, Tuple


RUNTIME_ROOT: Final = pathlib.Path("/run/eight-local")
PERSISTENT_SOURCE: Final = RUNTIME_ROOT / "persistent"
DEVICEINFO_SOURCE: Final = PERSISTENT_SOURCE / "deviceinfo"
PERSISTENT_VIEW: Final = pathlib.Path("/persistent")
DEVICEINFO_VIEW: Final = pathlib.Path("/deviceinfo")
DAC_SOCKET: Final = RUNTIME_ROOT / "dac.sock"

DEVICE_ID_NAME: Final = "device-id"
DEVICE_LABEL_NAME: Final = "device-label"
RUN_INFO_NAME: Final = "capybara.run_info"
IDENTITY_SIZES: Final = {
    DEVICE_ID_NAME: 40,
    DEVICE_LABEL_NAME: 23,
}
RUN_INFO_BYTES: Final = (
    b"\xef\xbb\xbf" + b'{"mode":"capybara","metaData":{}}'
)
RUN_INFO_SHA256: Final = (
    "5bf79c816d536c6ca6abddab38c3341ccbb72ea8b6bf46a1ac5b8aec21db34f8"
)

MACHINE_CONFIG: Final = pathlib.Path("/opt/eight/config/machine.json")
MACHINE_CONFIG_SHA256: Final = (
    "e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470"
)
UPDATE_DIRECTORY: Final = pathlib.Path(
    "/opt/eight/lib/subsystem_updates"
)
UPDATE_BUNDLES: Final = (
    "firmware-frozen.bbin",
    "firmware-sensor-legacy.bbin",
    "firmware-sensor.bbin",
    "firmware-sensor-g0.bbin",
)

UART_DEVICES: Final = (
    pathlib.Path("/dev/ttymxc0"),
    pathlib.Path("/dev/ttymxc2"),
)
I2C_DEVICE: Final = pathlib.Path("/dev/i2c-1")
FORBIDDEN_OPEN_DEVICE_PATHS: Final = frozenset(
    str(path) for path in UART_DEVICES + (I2C_DEVICE,)
)

PROC_STATUS: Final = pathlib.Path("/proc/self/status")
PROC_CGROUP: Final = pathlib.Path("/proc/self/cgroup")
PROC_MOUNTINFO: Final = pathlib.Path("/proc/self/mountinfo")
PROC_FD: Final = pathlib.Path("/proc/self/fd")
CGROUP_DEVICES_ROOT: Final = pathlib.Path("/sys/fs/cgroup/devices")

EXPECTED_ROOT_SOURCE: Final = "/dev/mmcblk2p1"
FORBIDDEN_P3_SOURCE: Final = "/dev/mmcblk2p3"
EXPECTED_DAC_SOCKET: Final = "/run/eight-local/dac.sock"
EXPECTED_SYSTEMD_VERSION: Final = "247"
CAP_SYS_ADMIN_NUMBER: Final = 21
READ_FLAGS: Final = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
MAX_SMALL_FILE_BYTES: Final = 64 * 1024
MAX_MACHINE_CONFIG_BYTES: Final = 1024 * 1024


class FrankNamespaceProbeError(RuntimeError):
    """The namespace differs from the reviewed non-actuating contract."""


def _read_limited(path: pathlib.Path, maximum: int) -> bytes:
    descriptor = None
    try:
        descriptor = os.open(path, READ_FLAGS)
        chunks = []
        total = 0
        while total <= maximum:
            chunk = os.read(descriptor, min(65536, maximum + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        data = b"".join(chunks)
    except OSError as error:
        raise FrankNamespaceProbeError(
            "required read-only evidence is unavailable"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(data) > maximum:
        raise FrankNamespaceProbeError(
            "required read-only evidence exceeds its fixed bound"
        )
    return data


def _read_text_limited(path: pathlib.Path, maximum: int) -> str:
    try:
        return _read_limited(path, maximum).decode("ascii")
    except UnicodeDecodeError as error:
        raise FrankNamespaceProbeError(
            "required read-only evidence is not ASCII"
        ) from error


def _hash_limited(path: pathlib.Path, maximum: int) -> str:
    return hashlib.sha256(_read_limited(path, maximum)).hexdigest()


def _require_direct_regular_metadata(
    path: pathlib.Path,
    *,
    expected_size: int,
    expected_mode: int,
) -> None:
    try:
        result = os.lstat(path)
    except OSError as error:
        raise FrankNamespaceProbeError(
            "required metadata-only file is unavailable"
        ) from error
    if (
        not stat.S_ISREG(result.st_mode)
        or result.st_uid != 0
        or result.st_gid != 0
        or stat.S_IMODE(result.st_mode) != expected_mode
        or result.st_size != expected_size
    ):
        raise FrankNamespaceProbeError(
            "required metadata-only file is not exact"
        )


def _is_read_only(path: pathlib.Path) -> bool:
    return bool(os.statvfs(path).f_flag & os.ST_RDONLY)


def _require_bind_views() -> None:
    try:
        persistent_exact = os.path.samefile(
            PERSISTENT_SOURCE,
            PERSISTENT_VIEW,
        )
        deviceinfo_exact = os.path.samefile(
            DEVICEINFO_SOURCE,
            DEVICEINFO_VIEW,
        )
        persistent_deviceinfo_exact = os.path.samefile(
            DEVICEINFO_SOURCE,
            PERSISTENT_VIEW / "deviceinfo",
        )
    except OSError as error:
        raise FrankNamespaceProbeError(
            "required bind view is unavailable"
        ) from error
    if not (
        persistent_exact
        and deviceinfo_exact
        and persistent_deviceinfo_exact
    ):
        raise FrankNamespaceProbeError(
            "required bind view does not resolve to the volatile source"
        )
    if _is_read_only(PERSISTENT_VIEW):
        raise FrankNamespaceProbeError(
            "volatile persistent view is unexpectedly read-only"
        )
    if _is_read_only(PERSISTENT_VIEW / "deviceinfo"):
        raise FrankNamespaceProbeError(
            "nested persistent deviceinfo view is unexpectedly read-only"
        )
    if not _is_read_only(DEVICEINFO_VIEW):
        raise FrankNamespaceProbeError(
            "independent deviceinfo view is not read-only"
        )
    try:
        working_directory_exact = os.path.samefile(
            pathlib.Path.cwd(),
            PERSISTENT_VIEW,
        )
    except OSError as error:
        raise FrankNamespaceProbeError(
            "working directory cannot be validated"
        ) from error
    if not working_directory_exact:
        raise FrankNamespaceProbeError(
            "working directory is not the volatile persistent view"
        )


def _require_runtime_inputs() -> None:
    if os.environ.get("DAC_SOCKET") != EXPECTED_DAC_SOCKET:
        raise FrankNamespaceProbeError(
            "DAC socket environment is not exact"
        )
    try:
        socket_result = os.lstat(DAC_SOCKET)
    except OSError as error:
        raise FrankNamespaceProbeError(
            "staged DAC socket is unavailable"
        ) from error
    if not stat.S_ISSOCK(socket_result.st_mode):
        raise FrankNamespaceProbeError(
            "staged DAC path is not a direct socket"
        )

    for name, expected_size in IDENTITY_SIZES.items():
        _require_direct_regular_metadata(
            DEVICEINFO_VIEW / name,
            expected_size=expected_size,
            expected_mode=0o400,
        )
    run_info_path = DEVICEINFO_VIEW / RUN_INFO_NAME
    _require_direct_regular_metadata(
        run_info_path,
        expected_size=len(RUN_INFO_BYTES),
        expected_mode=0o400,
    )
    run_info = _read_limited(run_info_path, len(RUN_INFO_BYTES))
    if (
        run_info != RUN_INFO_BYTES
        or hashlib.sha256(run_info).hexdigest() != RUN_INFO_SHA256
    ):
        raise FrankNamespaceProbeError(
            "run-info bytes are not exact"
        )


def _require_machine_config() -> None:
    if (
        _hash_limited(MACHINE_CONFIG, MAX_MACHINE_CONFIG_BYTES)
        != MACHINE_CONFIG_SHA256
    ):
        raise FrankNamespaceProbeError(
            "machine configuration hash is not exact"
        )


def _require_update_directory_hidden() -> str:
    for name in UPDATE_BUNDLES:
        if os.path.lexists(UPDATE_DIRECTORY / name):
            raise FrankNamespaceProbeError(
                "an MCU update payload remains visible"
            )
    try:
        entries = os.listdir(UPDATE_DIRECTORY)
    except PermissionError:
        return "denied"
    except OSError as error:
        raise FrankNamespaceProbeError(
            "update-directory barrier cannot be inspected"
        ) from error
    if entries:
        raise FrankNamespaceProbeError(
            "update directory is not empty inside the namespace"
        )
    return "empty"


def _parse_proc_status(text: str) -> Tuple[int, int, int]:
    fields = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key] = value.strip()
    try:
        effective = int(fields["CapEff"], 16)
        bounding = int(fields["CapBnd"], 16)
        no_new_privileges = int(fields["NoNewPrivs"], 10)
    except (KeyError, ValueError) as error:
        raise FrankNamespaceProbeError(
            "process security metadata is malformed"
        ) from error
    return effective, bounding, no_new_privileges


def _require_process_security() -> None:
    effective, bounding, no_new_privileges = _parse_proc_status(
        _read_text_limited(PROC_STATUS, MAX_SMALL_FILE_BYTES)
    )
    cap_sys_admin = 1 << CAP_SYS_ADMIN_NUMBER
    if effective & cap_sys_admin or bounding & cap_sys_admin:
        raise FrankNamespaceProbeError(
            "CAP_SYS_ADMIN remains available"
        )
    if no_new_privileges != 1:
        raise FrankNamespaceProbeError(
            "NoNewPrivileges is not active"
        )


def _require_p3_unmounted() -> None:
    mountinfo = _read_text_limited(PROC_MOUNTINFO, MAX_SMALL_FILE_BYTES)
    if FORBIDDEN_P3_SOURCE in mountinfo:
        raise FrankNamespaceProbeError("p3 is mounted")
    root_lines = []
    for line in mountinfo.splitlines():
        fields = line.split()
        if " - " in line and len(fields) > 4 and fields[4] == "/":
            root_lines.append(line)
    if len(root_lines) != 1 or EXPECTED_ROOT_SOURCE not in root_lines[0]:
        raise FrankNamespaceProbeError(
            "active root source is not exact"
        )


def _device_cgroup_file(cgroup_text: str) -> pathlib.Path:
    matches = []
    for line in cgroup_text.splitlines():
        parts = line.split(":", 2)
        if len(parts) != 3:
            continue
        controllers = set(filter(None, parts[1].split(",")))
        if "devices" in controllers:
            matches.append(parts[2])
    if len(matches) != 1:
        raise FrankNamespaceProbeError(
            "devices cgroup membership is not unique"
        )
    relative = pathlib.PurePosixPath(matches[0].lstrip("/"))
    if ".." in relative.parts:
        raise FrankNamespaceProbeError(
            "devices cgroup membership is unsafe"
        )
    return CGROUP_DEVICES_ROOT.joinpath(*relative.parts, "devices.list")


def _parse_device_rules(
    text: str,
) -> List[Tuple[str, str, str, frozenset[str]]]:
    rules = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 3 or ":" not in fields[1]:
            raise FrankNamespaceProbeError(
                "devices-cgroup rule is malformed"
            )
        kind = fields[0]
        major, minor = fields[1].split(":", 1)
        permissions = frozenset(fields[2])
        if kind not in {"a", "b", "c"}:
            raise FrankNamespaceProbeError(
                "devices-cgroup type is malformed"
            )
        if not permissions <= {"r", "w", "m"}:
            raise FrankNamespaceProbeError(
                "devices-cgroup permissions are malformed"
            )
        rules.append((kind, major, minor, permissions))
    return rules


def _rule_allows(
    rules: Iterable[Tuple[str, str, str, frozenset[str]]],
    *,
    kind: str,
    major: int,
    minor: int,
    permissions: frozenset[str],
) -> bool:
    for rule_kind, rule_major, rule_minor, rule_permissions in rules:
        if rule_kind not in {"a", kind}:
            continue
        if rule_major not in {"*", str(major)}:
            continue
        if rule_minor not in {"*", str(minor)}:
            continue
        if permissions <= rule_permissions:
            return True
    return False


def _require_character_device(path: pathlib.Path) -> os.stat_result:
    try:
        result = os.lstat(path)
    except OSError as error:
        raise FrankNamespaceProbeError(
            "required device-node metadata is unavailable"
        ) from error
    if not stat.S_ISCHR(result.st_mode):
        raise FrankNamespaceProbeError(
            "required device path is not a direct character device"
        )
    return result


def _require_device_policy() -> None:
    cgroup_file = _device_cgroup_file(
        _read_text_limited(PROC_CGROUP, MAX_SMALL_FILE_BYTES)
    )
    rules = _parse_device_rules(
        _read_text_limited(cgroup_file, MAX_SMALL_FILE_BYTES)
    )
    required = frozenset({"r", "w"})
    for path in UART_DEVICES:
        result = _require_character_device(path)
        if not _rule_allows(
            rules,
            kind="c",
            major=os.major(result.st_rdev),
            minor=os.minor(result.st_rdev),
            permissions=required,
        ):
            raise FrankNamespaceProbeError(
                "required UART is not allowed by the devices cgroup"
            )
    i2c_result = _require_character_device(I2C_DEVICE)
    if _rule_allows(
        rules,
        kind="c",
        major=os.major(i2c_result.st_rdev),
        minor=os.minor(i2c_result.st_rdev),
        permissions=frozenset({"r"}),
    ) or _rule_allows(
        rules,
        kind="c",
        major=os.major(i2c_result.st_rdev),
        minor=os.minor(i2c_result.st_rdev),
        permissions=frozenset({"w"}),
    ):
        raise FrankNamespaceProbeError(
            "I2C is allowed by the devices cgroup"
        )


def _require_no_hardware_descriptor() -> None:
    try:
        with os.scandir(PROC_FD) as iterator:
            entries = list(iterator)
    except OSError as error:
        raise FrankNamespaceProbeError(
            "open descriptors cannot be inspected"
        ) from error
    for entry in entries:
        try:
            target = os.readlink(entry.path)
        except FileNotFoundError:
            continue
        except OSError as error:
            raise FrankNamespaceProbeError(
                "an open descriptor cannot be resolved"
            ) from error
        if target in FORBIDDEN_OPEN_DEVICE_PATHS:
            raise FrankNamespaceProbeError(
                "the probe opened a forbidden hardware descriptor"
            )


def _systemd_version_and_features() -> Tuple[str, str]:
    candidates = (
        pathlib.Path("/bin/systemctl"),
        pathlib.Path("/usr/bin/systemctl"),
    )
    executable = next(
        (
            path
            for path in candidates
            if path.exists() and os.access(path, os.X_OK)
        ),
        None,
    )
    if executable is None:
        raise FrankNamespaceProbeError("systemctl is unavailable")
    try:
        result = subprocess.run(
            [str(executable), "--version"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"},
            timeout=5.0,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise FrankNamespaceProbeError(
            "systemd version cannot be captured"
        ) from error
    if result.returncode != 0 or len(result.stdout) > 4096:
        raise FrankNamespaceProbeError(
            "systemd version capture failed"
        )
    try:
        lines = result.stdout.decode("ascii").splitlines()
    except UnicodeDecodeError as error:
        raise FrankNamespaceProbeError(
            "systemd version output is not ASCII"
        ) from error
    if len(lines) < 2:
        raise FrankNamespaceProbeError(
            "systemd version output is incomplete"
        )
    version_fields = lines[0].split()
    if (
        len(version_fields) < 2
        or version_fields[0] != "systemd"
        or version_fields[1] != EXPECTED_SYSTEMD_VERSION
        or "-SECCOMP" not in lines[1].split()
    ):
        raise FrankNamespaceProbeError(
            "target systemd version or seccomp build fact changed"
        )
    return version_fields[1], "-SECCOMP"


def _require_unconnected_af_inet_creation() -> None:
    descriptor = None
    try:
        descriptor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    except OSError as error:
        raise FrankNamespaceProbeError(
            "AF_INET socket creation was unexpectedly restricted"
        ) from error
    finally:
        if descriptor is not None:
            descriptor.close()


def _run_probe() -> Sequence[Tuple[str, str]]:
    if os.geteuid() != 0:
        raise FrankNamespaceProbeError("probe requires root")
    if os.uname().machine != "aarch64":
        raise FrankNamespaceProbeError(
            "probe requires the reviewed target architecture"
        )

    _require_p3_unmounted()
    _require_bind_views()
    _require_runtime_inputs()
    _require_machine_config()
    update_visibility = _require_update_directory_hidden()
    _require_process_security()
    _require_device_policy()
    _require_no_hardware_descriptor()
    systemd_version, seccomp_build = _systemd_version_and_features()
    _require_unconnected_af_inet_creation()

    return (
        ("FNSP_SCHEMA", "1"),
        ("FNSP_STATUS", "pass"),
        ("FNSP_P3_UNMOUNTED", "yes"),
        ("FNSP_PERSISTENT_BIND_EXACT", "yes"),
        ("FNSP_DEVICEINFO_BIND_EXACT", "yes"),
        ("FNSP_DEVICEINFO_READ_ONLY", "yes"),
        ("FNSP_PERSISTENT_DEVICEINFO_READ_WRITE", "yes"),
        ("FNSP_RUNTIME_INPUTS_EXACT", "yes"),
        ("FNSP_MACHINE_CONFIG_EXACT", "yes"),
        ("FNSP_UPDATE_DIRECTORY", update_visibility),
        ("FNSP_CAP_SYS_ADMIN", "absent"),
        ("FNSP_NO_NEW_PRIVILEGES", "yes"),
        ("FNSP_UART_DEVICE_CGROUP", "read-write"),
        ("FNSP_I2C_DEVICE_CGROUP", "denied"),
        ("FNSP_HARDWARE_DESCRIPTORS_OPENED", "0"),
        ("FNSP_SYSTEMD_VERSION", systemd_version),
        ("FNSP_SYSTEMD_SECCOMP_BUILD", seccomp_build),
        ("FNSP_AF_INET_SOCKET_CREATE", "allowed-unconnected"),
        ("FNSP_NETWORK_ISOLATION_CREDIT", "external-firewalla-only"),
    )


def main(argv: Sequence[str]) -> int:
    if len(argv) != 1:
        print(
            "usage: check_pod3_frank_namespace_once.py",
            file=sys.stderr,
        )
        return 64
    try:
        result = _run_probe()
    except FrankNamespaceProbeError as error:
        print("FNSP_STATUS=failed", file=sys.stderr)
        print("FNSP_ERROR={}".format(error), file=sys.stderr)
        return 1
    for key, value in result:
        print("{}={}".format(key, value))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
