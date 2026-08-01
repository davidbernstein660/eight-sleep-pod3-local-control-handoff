#!/usr/bin/env python3
"""Fixed unprivileged platform boundary for the Frank MQTT adapter."""

from __future__ import annotations

import json
import os
import pathlib
import pwd
import socket
import stat
import struct
from typing import Final

from pod3_frank_control_ipc import (
    DEFAULT_CONTROL_SOCKET_PATH,
    MAX_RESPONSE_BYTES,
    ControlRequest,
    encode_request,
    parse_response,
)
from pod3_frank_mqtt_contract import validate_node_id
from pod3_mqtt5_transport import validate_numeric_ipv4


SERVICE_ACCOUNT_NAME: Final = "eight-local-mqtt"
FIXED_NODE_ID: Final = "pod3_local"
CONFIG_DIRECTORY: Final = pathlib.Path("/etc/eight-local/mqtt-control")
CONFIG_PATH: Final = CONFIG_DIRECTORY / "config.json"
CREDENTIALS_PATH: Final = CONFIG_DIRECTORY / "credentials.json"
CONFIG_DIRECTORY_MODE: Final = 0o750
CONFIG_FILE_MODE: Final = 0o640
CONTROL_SOCKET_MODE: Final = 0o660
MAX_CONFIG_BYTES: Final = 4096
CONTROL_TIMEOUT_SECONDS: Final = 2.0


class FrankMqttPlatformError(RuntimeError):
    """A fixed identity, deployment file, or local IPC check failed."""


class MqttDeploymentConfig:
    __slots__ = (
        "broker_host",
        "broker_port",
        "node_id",
        "password",
        "username",
    )

    def __init__(
        self,
        broker_host: str,
        broker_port: int,
        node_id: str,
        username: str,
        password: bytes,
    ) -> None:
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.node_id = node_id
        self.username = username
        self.password = password

    def __repr__(self) -> str:
        return (
            "MqttDeploymentConfig(node_id={!r}, "
            "broker=<redacted>, credentials=<redacted>)"
        ).format(self.node_id)


def resolve_service_identity(
    account_name: str = SERVICE_ACCOUNT_NAME,
) -> tuple[int, int]:
    if type(account_name) is not str or account_name != SERVICE_ACCOUNT_NAME:
        raise FrankMqttPlatformError("service account name is not exact")
    try:
        entry = pwd.getpwnam(account_name)
    except KeyError as error:
        raise FrankMqttPlatformError(
            "dedicated MQTT service account is unavailable"
        ) from error
    if (
        entry.pw_name != account_name
        or entry.pw_uid <= 0
        or entry.pw_gid <= 0
    ):
        raise FrankMqttPlatformError(
            "dedicated MQTT service identity is invalid"
        )
    return entry.pw_uid, entry.pw_gid


def require_running_service_identity(
    account_name: str = SERVICE_ACCOUNT_NAME,
) -> tuple[int, int]:
    uid, gid = resolve_service_identity(account_name)
    if (
        os.getuid() != uid
        or os.geteuid() != uid
        or os.getgid() != gid
        or os.getegid() != gid
        or not set(os.getgroups()).issubset({gid})
    ):
        raise FrankMqttPlatformError(
            "MQTT adapter identity is not exact and unprivileged"
        )
    return uid, gid


def _same_file(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev == right.st_dev
        and left.st_ino == right.st_ino
        and left.st_size == right.st_size
        and left.st_mtime_ns == right.st_mtime_ns
        and stat.S_IFMT(left.st_mode) == stat.S_IFMT(right.st_mode)
    )


def _read_private_file(
    path: pathlib.Path,
    *,
    expected_uid: int,
    expected_gid: int,
    expected_directory: pathlib.Path,
    require_fixed_parent_chain: bool,
) -> bytes:
    if path.parent != expected_directory:
        raise FrankMqttPlatformError("deployment file path is not exact")
    if require_fixed_parent_chain:
        if expected_directory != CONFIG_DIRECTORY or expected_uid != 0:
            raise FrankMqttPlatformError(
                "fixed deployment parent chain is not exact"
            )
        for parent in (pathlib.Path("/etc"), pathlib.Path("/etc/eight-local")):
            info = os.lstat(parent)
            if (
                not stat.S_ISDIR(info.st_mode)
                or stat.S_ISLNK(info.st_mode)
                or info.st_uid != 0
                or info.st_gid != 0
                or stat.S_IMODE(info.st_mode) & 0o022
            ):
                raise FrankMqttPlatformError(
                    "deployment parent chain is unsafe"
                )
    directory = os.lstat(expected_directory)
    if (
        not stat.S_ISDIR(directory.st_mode)
        or stat.S_ISLNK(directory.st_mode)
        or directory.st_uid != expected_uid
        or directory.st_gid != expected_gid
        or stat.S_IMODE(directory.st_mode) != CONFIG_DIRECTORY_MODE
    ):
        raise FrankMqttPlatformError(
            "deployment directory metadata is not exact"
        )
    before = os.lstat(path)
    if (
        not stat.S_ISREG(before.st_mode)
        or stat.S_ISLNK(before.st_mode)
        or before.st_uid != expected_uid
        or before.st_gid != expected_gid
        or stat.S_IMODE(before.st_mode) != CONFIG_FILE_MODE
        or not 1 <= before.st_size <= MAX_CONFIG_BYTES
    ):
        raise FrankMqttPlatformError(
            "deployment file metadata is not exact"
        )
    descriptor = None
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        opened = os.fstat(descriptor)
        if not _same_file(before, opened):
            raise FrankMqttPlatformError(
                "deployment file changed across open"
            )
        data = bytearray()
        while len(data) < opened.st_size:
            chunk = os.read(descriptor, opened.st_size - len(data))
            if not chunk:
                break
            data.extend(chunk)
        if len(data) != opened.st_size or os.read(descriptor, 1):
            raise FrankMqttPlatformError(
                "deployment file size changed while reading"
            )
        after = os.fstat(descriptor)
        if not _same_file(opened, after):
            raise FrankMqttPlatformError(
                "deployment file identity changed while reading"
            )
        return bytes(data)
    except OSError as error:
        raise FrankMqttPlatformError(
            "deployment file could not be read safely"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _strict_object(raw: bytes, expected_keys: frozenset[str]) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate deployment key")
            result[key] = value
        return result

    try:
        value = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=unique,
        )
    except (UnicodeError, ValueError) as error:
        raise FrankMqttPlatformError(
            "deployment JSON is malformed"
        ) from error
    if type(value) is not dict or set(value) != expected_keys:
        raise FrankMqttPlatformError(
            "deployment JSON keys are not exact"
        )
    if any(type(item) in {dict, list} for item in value.values()):
        raise FrankMqttPlatformError(
            "structured deployment values are forbidden"
        )
    return value


def _credential(value, label: str):
    if (
        type(value) is not str
        or not 1 <= len(value) <= 256
        or "\x00" in value
    ):
        raise FrankMqttPlatformError("{} is invalid".format(label))
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise FrankMqttPlatformError("{} is invalid".format(label)) from error
    if not 1 <= len(encoded) <= 512:
        raise FrankMqttPlatformError("{} is invalid".format(label))
    return encoded


def load_deployment_config_from_paths(
    *,
    expected_uid: int,
    expected_gid: int,
    config_path: pathlib.Path,
    credentials_path: pathlib.Path,
    expected_directory: pathlib.Path,
    require_fixed_parent_chain: bool,
) -> MqttDeploymentConfig:
    config = _strict_object(
        _read_private_file(
            config_path,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            expected_directory=expected_directory,
            require_fixed_parent_chain=require_fixed_parent_chain,
        ),
        frozenset({"broker_host", "broker_port"}),
    )
    credentials = _strict_object(
        _read_private_file(
            credentials_path,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            expected_directory=expected_directory,
            require_fixed_parent_chain=require_fixed_parent_chain,
        ),
        frozenset({"password", "username"}),
    )
    try:
        broker_host = validate_numeric_ipv4(config["broker_host"])
        node_id = validate_node_id(FIXED_NODE_ID)
    except (TypeError, ValueError) as error:
        raise FrankMqttPlatformError(
            "deployment endpoint or node ID is invalid"
        ) from error
    if type(config["broker_port"]) is not int or config["broker_port"] != 1883:
        raise FrankMqttPlatformError("deployment broker port is not exact")
    username_bytes = _credential(credentials["username"], "username")
    password = _credential(credentials["password"], "password")
    return MqttDeploymentConfig(
        broker_host,
        1883,
        node_id,
        username_bytes.decode("utf-8"),
        password,
    )


def load_deployment_config(
    *,
    expected_gid: int,
) -> MqttDeploymentConfig:
    return load_deployment_config_from_paths(
        expected_uid=0,
        expected_gid=expected_gid,
        config_path=CONFIG_PATH,
        credentials_path=CREDENTIALS_PATH,
        expected_directory=CONFIG_DIRECTORY,
        require_fixed_parent_chain=True,
    )


def control_request(
    request: ControlRequest,
    *,
    expected_client_gid: int,
    socket_path: pathlib.Path = DEFAULT_CONTROL_SOCKET_PATH,
    socket_factory=socket.socket,
) -> dict[str, object]:
    if not isinstance(request, ControlRequest):
        raise TypeError("request must be a ControlRequest")
    if (
        not isinstance(socket_path, pathlib.Path)
        or not socket_path.is_absolute()
    ):
        raise TypeError("control socket path must be absolute")
    try:
        before = os.lstat(socket_path)
    except OSError as error:
        raise FrankMqttPlatformError(
            "control socket is unavailable"
        ) from error
    if (
        not stat.S_ISSOCK(before.st_mode)
        or stat.S_ISLNK(before.st_mode)
        or before.st_uid != 0
        or before.st_gid != expected_client_gid
        or stat.S_IMODE(before.st_mode) != CONTROL_SOCKET_MODE
    ):
        raise FrankMqttPlatformError(
            "control socket metadata is not exact"
        )
    connection = socket_factory(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        connection.settimeout(CONTROL_TIMEOUT_SECONDS)
        connection.connect(os.fspath(socket_path))
        peer = connection.getsockopt(
            socket.SOL_SOCKET,
            socket.SO_PEERCRED,
            struct.calcsize("3i"),
        )
        peer_pid, peer_uid, peer_gid = struct.unpack("3i", peer)
        if peer_pid < 1 or peer_uid != 0 or peer_gid != 0:
            raise FrankMqttPlatformError(
                "control server credentials are not exact"
            )
        connection.sendall(encode_request(request))
        connection.shutdown(socket.SHUT_WR)
        document = bytearray()
        while b"\n" not in document and len(document) <= MAX_RESPONSE_BYTES:
            chunk = connection.recv(
                min(128, MAX_RESPONSE_BYTES + 1 - len(document))
            )
            if not chunk:
                break
            document.extend(chunk)
        return parse_response(bytes(document))
    except (OSError, ValueError) as error:
        if isinstance(error, FrankMqttPlatformError):
            raise
        raise FrankMqttPlatformError(
            "control IPC exchange failed"
        ) from error
    finally:
        connection.close()
