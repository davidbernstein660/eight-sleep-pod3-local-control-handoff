#!/usr/bin/env python3
"""Prepare Frank's fixed volatile compatibility tree without exposing identity.

Production execution accepts no arguments. It reads exactly two root-owned
identity files from:

    /etc/eight-local/private/deviceinfo/

and writes only this volatile tree:

    /run/eight-local/persistent/deviceinfo/

The two identity values are copied byte-for-byte but are never decoded,
hashed into output, or printed. The third file is the exact normal
``capybara.run_info`` replacement derived from the retained serializer:

    UTF-8 BOM + {"mode":"capybara","metaData":{}}

Every destination is a direct regular file below a direct root-owned
directory. Writes use a same-directory temporary file and atomic rename.
This helper does not mount anything, contact hardware, start Frank, create a
socket, or accept a caller-controlled path.
"""

from __future__ import annotations

import hashlib
import grp
import os
import pathlib
import stat
import sys
from typing import Dict, Final, Tuple


PRIVATE_ROOT: Final = pathlib.Path("/etc/eight-local")
SOURCE_DEVICEINFO_DIR: Final = PRIVATE_ROOT / "private" / "deviceinfo"
RUNTIME_ROOT: Final = pathlib.Path("/run/eight-local")
SHARED_CONTROL_ROOT: Final = pathlib.Path(
    "/run/eight-local-frank-control"
)
MQTT_GROUP: Final = "eight-local-mqtt"
RUNTIME_PERSISTENT_DIR: Final = RUNTIME_ROOT / "persistent"
RUNTIME_DEVICEINFO_DIR: Final = RUNTIME_PERSISTENT_DIR / "deviceinfo"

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

SOURCE_FILE_MODE: Final = 0o600
RUNTIME_DIRECTORY_MODE: Final = 0o700
SHARED_CONTROL_DIRECTORY_MODE: Final = 0o710
RUNTIME_FILE_MODE: Final = 0o400
MAX_IDENTITY_BYTES: Final = 256
READ_FLAGS: Final = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW


class FrankRuntimePreparationError(RuntimeError):
    """The fixed private source or volatile destination failed closed."""


def _same_inode(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev == right.st_dev
        and left.st_ino == right.st_ino
        and stat.S_IFMT(left.st_mode) == stat.S_IFMT(right.st_mode)
    )


def _require_directory(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
    exact_mode: int | None,
) -> os.stat_result:
    try:
        result = os.lstat(path)
    except OSError as error:
        raise FrankRuntimePreparationError(
            "required directory is unavailable"
        ) from error
    if not stat.S_ISDIR(result.st_mode):
        raise FrankRuntimePreparationError(
            "required path is not a direct directory"
        )
    if result.st_uid != expected_uid or result.st_gid != expected_gid:
        raise FrankRuntimePreparationError(
            "required directory owner is not exact"
        )
    mode = stat.S_IMODE(result.st_mode)
    if exact_mode is not None:
        if mode != exact_mode:
            raise FrankRuntimePreparationError(
                "required directory mode is not exact"
            )
    elif mode & 0o022:
        raise FrankRuntimePreparationError(
            "private directory chain is group/world writable"
        )
    return result


def _require_private_source_chain(
    source_dir: pathlib.Path,
    private_root: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    try:
        relative = source_dir.relative_to(private_root)
    except ValueError as error:
        raise FrankRuntimePreparationError(
            "private source is outside its fixed root"
        ) from error
    if relative.parts != ("private", "deviceinfo"):
        raise FrankRuntimePreparationError(
            "private source path is not exact"
        )
    _require_directory(
        private_root,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        exact_mode=None,
    )
    for path in (private_root / "private", source_dir):
        _require_directory(
            path,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            exact_mode=RUNTIME_DIRECTORY_MODE,
        )


def _read_exact_private_file(
    path: pathlib.Path,
    expected_size: int,
    *,
    expected_uid: int,
    expected_gid: int,
) -> bytes:
    try:
        before = os.lstat(path)
    except OSError as error:
        raise FrankRuntimePreparationError(
            "private identity file is unavailable"
        ) from error
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_uid != expected_uid
        or before.st_gid != expected_gid
        or stat.S_IMODE(before.st_mode) != SOURCE_FILE_MODE
        or before.st_size != expected_size
    ):
        raise FrankRuntimePreparationError(
            "private identity metadata is not exact"
        )

    descriptor = None
    try:
        descriptor = os.open(path, READ_FLAGS)
        opened = os.fstat(descriptor)
        if not _same_inode(before, opened):
            raise FrankRuntimePreparationError(
                "private identity changed across open"
            )
        chunks = []
        total = 0
        while total <= MAX_IDENTITY_BYTES:
            chunk = os.read(descriptor, MAX_IDENTITY_BYTES + 1 - total)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        data = b"".join(chunks)
    except OSError as error:
        raise FrankRuntimePreparationError(
            "private identity could not be read safely"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(data) != expected_size:
        raise FrankRuntimePreparationError(
            "private identity size changed during read"
        )
    return data


def _ensure_runtime_directory(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    try:
        os.mkdir(path, RUNTIME_DIRECTORY_MODE)
    except FileExistsError:
        pass
    except OSError as error:
        raise FrankRuntimePreparationError(
            "volatile directory could not be created"
        ) from error
    _require_directory(
        path,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        exact_mode=RUNTIME_DIRECTORY_MODE,
    )


def _require_existing_destination(
    directory: pathlib.Path,
    name: str,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    path = directory / name
    try:
        result = os.lstat(path)
    except FileNotFoundError:
        return
    except OSError as error:
        raise FrankRuntimePreparationError(
            "volatile destination could not be inspected"
        ) from error
    if (
        not stat.S_ISREG(result.st_mode)
        or result.st_uid != expected_uid
        or result.st_gid != expected_gid
        or stat.S_IMODE(result.st_mode) != RUNTIME_FILE_MODE
    ):
        raise FrankRuntimePreparationError(
            "volatile destination metadata is not exact"
        )


def _write_atomic_file(
    directory: pathlib.Path,
    name: str,
    data: bytes,
    *,
    expected_uid: int,
    expected_gid: int,
) -> None:
    if type(data) is not bytes or not data:
        raise FrankRuntimePreparationError(
            "volatile file data is invalid"
        )
    _require_existing_destination(
        directory,
        name,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    temporary_name = ".{}.tmp".format(name)
    temporary_path = directory / temporary_name
    if os.path.lexists(temporary_path):
        raise FrankRuntimePreparationError(
            "volatile temporary path already exists"
        )

    directory_descriptor = None
    file_descriptor = None
    renamed = False
    try:
        directory_descriptor = os.open(
            directory,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        file_descriptor = os.open(
            temporary_name,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_CLOEXEC
            | os.O_NOFOLLOW,
            0o600,
            dir_fd=directory_descriptor,
        )
        offset = 0
        while offset < len(data):
            written = os.write(file_descriptor, data[offset:])
            if written <= 0:
                raise OSError("short volatile file write")
            offset += written
        os.fchmod(file_descriptor, RUNTIME_FILE_MODE)
        os.fsync(file_descriptor)
        temporary_stat = os.fstat(file_descriptor)
        if (
            not stat.S_ISREG(temporary_stat.st_mode)
            or temporary_stat.st_uid != expected_uid
            or temporary_stat.st_gid != expected_gid
            or stat.S_IMODE(temporary_stat.st_mode) != RUNTIME_FILE_MODE
            or temporary_stat.st_size != len(data)
        ):
            raise FrankRuntimePreparationError(
                "volatile temporary metadata is not exact"
            )
        os.close(file_descriptor)
        file_descriptor = None
        os.replace(
            temporary_name,
            name,
            src_dir_fd=directory_descriptor,
            dst_dir_fd=directory_descriptor,
        )
        renamed = True
        os.fsync(directory_descriptor)
    except (OSError, FrankRuntimePreparationError) as error:
        if isinstance(error, FrankRuntimePreparationError):
            raise
        raise FrankRuntimePreparationError(
            "volatile file could not be written atomically"
        ) from error
    finally:
        if file_descriptor is not None:
            os.close(file_descriptor)
        if directory_descriptor is not None:
            if not renamed:
                try:
                    os.unlink(temporary_name, dir_fd=directory_descriptor)
                except FileNotFoundError:
                    pass
            os.close(directory_descriptor)

    _require_existing_destination(
        directory,
        name,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )


def _read_runtime_file(path: pathlib.Path, expected_size: int) -> bytes:
    descriptor = None
    try:
        descriptor = os.open(path, READ_FLAGS)
        data = os.read(descriptor, expected_size + 1)
    except OSError as error:
        raise FrankRuntimePreparationError(
            "volatile file verification failed"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(data) != expected_size:
        raise FrankRuntimePreparationError(
            "volatile file verification size is not exact"
        )
    return data


def _prepare_runtime(
    source_dir: pathlib.Path,
    private_root: pathlib.Path,
    runtime_root: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
) -> Dict[str, str]:
    if hashlib.sha256(RUN_INFO_BYTES).hexdigest() != RUN_INFO_SHA256:
        raise FrankRuntimePreparationError(
            "fixed run-info invariant failed"
        )
    _require_private_source_chain(
        source_dir,
        private_root,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    identities: Dict[str, bytes] = {}
    for name, size in IDENTITY_SIZES.items():
        identities[name] = _read_exact_private_file(
            source_dir / name,
            size,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
        )

    _require_directory(
        runtime_root,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        exact_mode=RUNTIME_DIRECTORY_MODE,
    )
    persistent_dir = runtime_root / "persistent"
    deviceinfo_dir = persistent_dir / "deviceinfo"
    _ensure_runtime_directory(
        persistent_dir,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )
    _ensure_runtime_directory(
        deviceinfo_dir,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )

    allowed_names = set(IDENTITY_SIZES) | {RUN_INFO_NAME}
    if set(os.listdir(deviceinfo_dir)) - allowed_names:
        raise FrankRuntimePreparationError(
            "volatile deviceinfo contains an unexpected entry"
        )

    for name in (DEVICE_ID_NAME, DEVICE_LABEL_NAME):
        _write_atomic_file(
            deviceinfo_dir,
            name,
            identities[name],
            expected_uid=expected_uid,
            expected_gid=expected_gid,
        )
    _write_atomic_file(
        deviceinfo_dir,
        RUN_INFO_NAME,
        RUN_INFO_BYTES,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
    )

    for name, expected in (
        (DEVICE_ID_NAME, identities[DEVICE_ID_NAME]),
        (DEVICE_LABEL_NAME, identities[DEVICE_LABEL_NAME]),
        (RUN_INFO_NAME, RUN_INFO_BYTES),
    ):
        observed = _read_runtime_file(
            deviceinfo_dir / name,
            len(expected),
        )
        if observed != expected:
            raise FrankRuntimePreparationError(
                "volatile file content verification failed"
            )

    return {
        "status": "ready",
        "identity_files": "2",
        "run_info_sha256": RUN_INFO_SHA256,
    }


def _prepare_shared_control_directory(
    path: pathlib.Path,
    *,
    expected_uid: int,
    initial_gid: int,
    mqtt_gid: int,
) -> None:
    try:
        info = os.lstat(path)
    except OSError as error:
        raise FrankRuntimePreparationError(
            "shared control directory is unavailable"
        ) from error
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != expected_uid
        or info.st_gid not in {initial_gid, mqtt_gid}
        or stat.S_IMODE(info.st_mode)
        not in {RUNTIME_DIRECTORY_MODE, SHARED_CONTROL_DIRECTORY_MODE}
    ):
        raise FrankRuntimePreparationError(
            "shared control directory metadata is not exact"
        )
    try:
        if any(path.iterdir()):
            raise FrankRuntimePreparationError(
                "shared control directory is not empty"
            )
        os.chown(path, expected_uid, mqtt_gid)
        os.chmod(path, SHARED_CONTROL_DIRECTORY_MODE)
        final = os.lstat(path)
    except OSError as error:
        raise FrankRuntimePreparationError(
            "shared control directory could not be prepared"
        ) from error
    if (
        not stat.S_ISDIR(final.st_mode)
        or stat.S_ISLNK(final.st_mode)
        or final.st_uid != expected_uid
        or final.st_gid != mqtt_gid
        or stat.S_IMODE(final.st_mode) != SHARED_CONTROL_DIRECTORY_MODE
    ):
        raise FrankRuntimePreparationError(
            "shared control directory preparation was not exact"
        )


def main() -> int:
    if len(sys.argv) != 1:
        print(
            "FRANK_RUNTIME_ERROR=production helper accepts no arguments",
            file=sys.stderr,
        )
        return 64
    if os.geteuid() != 0 or os.getegid() != 0:
        print(
            "FRANK_RUNTIME_ERROR=production helper must run as root",
            file=sys.stderr,
        )
        return 1
    try:
        mqtt_group = grp.getgrnam(MQTT_GROUP)
        if (
            mqtt_group.gr_name != MQTT_GROUP
            or mqtt_group.gr_gid <= 0
            or mqtt_group.gr_mem
        ):
            raise FrankRuntimePreparationError(
                "MQTT group identity is not exact"
            )
        result = _prepare_runtime(
            SOURCE_DEVICEINFO_DIR,
            PRIVATE_ROOT,
            RUNTIME_ROOT,
            expected_uid=0,
            expected_gid=0,
        )
        _prepare_shared_control_directory(
            SHARED_CONTROL_ROOT,
            expected_uid=0,
            initial_gid=0,
            mqtt_gid=mqtt_group.gr_gid,
        )
    except (KeyError, FrankRuntimePreparationError) as error:
        print("FRANK_RUNTIME_ERROR={}".format(error), file=sys.stderr)
        return 1
    print("FRANK_RUNTIME_STATUS={}".format(result["status"]))
    print("FRANK_RUNTIME_IDENTITY_FILES={}".format(result["identity_files"]))
    print(
        "FRANK_RUNTIME_RUN_INFO_SHA256={}".format(
            result["run_info_sha256"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
