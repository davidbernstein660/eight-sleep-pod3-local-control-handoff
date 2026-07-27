#!/usr/bin/env python3
"""Apply, verify, or roll back the fixed Pod 3 owner-access slot policy.

The production caller must mount the selected eMMC rootfs at the fixed
slot-specific path and must separately validate block-device identity and
read-only boundaries. This mutator has no block-device, mount, firmware,
environment, or partition operation.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import shutil
import stat
import sys
from typing import Any


PAYLOAD_SCHEMA = "pod3-owner-payload-v1"
ROLLBACK_SCHEMA = "pod3-owner-rollback-v1"
STATE_SCHEMA = "pod3-owner-access-state-v1"
ENABLED_MANIFEST_SHA256 = (
    "52b2e2fc323b56bd48695617a517fa9597f91baec91159d2883eda7d5b00c9a9"
)

SLOT_INFO = {
    "A": {
        "mount": "/run/pod3-owner-access/slot-A",
        "uuid": "3ee3b02d-7858-4c4e-ba41-65e8446e130f",
        "rat_version": "056e311771ac0279f4f236aee156fbf32a8c63c8",
        "rat_sha256": "5bc54330a9b2868441ca1410a88ec4ba9361304c4da8dc84c0c2e8b22de617e1",
    },
    "B": {
        "mount": "/run/pod3-owner-access/slot-B",
        "uuid": "8c6db418-6b7b-40f5-ad9b-ced22abe83d2",
        "rat_version": "e0eabbaf6fe3046c7dbca5f4348d9add6a13e701",
        "rat_sha256": "9bdc8f5c2e7b910028eb61e7ddf77460e75a0ae7d97a33cca8cf539533ca78f4",
    },
}

COMMON_STOCK_HASHES = {
    "/etc/passwd": "8fc95b5af929fb615f96e43e7cfd5223d317e911fe31a81882980151cb2061ef",
    "/etc/group": "53d096b5a3954d952eda3c12a908fb4eb21ac8e95e1de887e9e67800db35fe7c",
    "/etc/ssh/sshd_config": "e2a200d3b2b4a39f9fbc3f5e15f8f8f2ef066af0b675cec63b5d9eb4e8cdbce3",
    "/etc/ssh/sshd_config_readonly": "d98e8549c5c43a39bbb774ae89aae988f2e44b3314c9d51ca25be0bb895af844",
    "/etc/NetworkManager/NetworkManager.conf": "0dfcd865cda1a4469121d66e392d9852ce26e1d212aa53254e5b2ad6782fc5b2",
    "/etc/wpa_supplicant.conf": "20aa3e3c07a134ad55c2117e9707095ad1a69fcd248c5b791b7bc647c90ffdc6",
    "/etc/systemd/timesyncd.conf": "336bc788b2224054dc88896efaee2ac275245f409e1f824f8c2400a69545d327",
    "/etc/sudoers": "6de95f7f32890d007e8eb30a2f6d9f3a24fd306067f2748028a480852e54de2d",
    "/etc/sudoers.d/50-rewt": "82299c0fdee1417459cc9b56917526cffb854598fa68e55c24cf8aa56228f6c4",
}

EXECUTABLE_HASHES = {
    "/usr/sbin/sshd": (
        "09ff64fd669417cf92c5a30e4b8ecdf0e4df104eb21773f788a31319e94f4bf6"
    ),
    "/usr/sbin/visudo": (
        "353e41d3a636efb14f65c5b0b073f7654e5666876a750a216a3afa1ebfae227e"
    ),
    "/usr/bin/ssh-keygen": (
        "16859fb2667442eefeca9eab165dd0578c78815f3d7956370a74d070d8c4c294"
    ),
    "/usr/bin/sudo": (
        "89bba43124a4e866602c5b42452643495a309537cb159bb3b5dfd5228cc52228"
    ),
    "/usr/sbin/NetworkManager": (
        "5480443bc09a3365c39d742eff91852a4b4c4a27102e36d2d0ea48280316c2df"
    ),
}

UNCHANGED_FIRST_BOOT_HASHES = {
    "/lib/systemd/system/iptables.service": (
        "7841565c573f7f891dc0fa8d5fce8facb9ebaa255ace103c52b26e45704cf2e3"
    ),
    "/lib/systemd/system/ip6tables.service": (
        "3fb1cf82cfa6889a630bedaa0a36ab3550247abc0ff5e3fd9af4b12237aa08f4"
    ),
    "/etc/iptables/iptables.rules": (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    ),
    "/etc/iptables/ip6tables.rules": (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    ),
    "/lib/systemd/system/eight-kernel.service": (
        "9a8376a5aeb9127ca5288c46160c56c9b8031b025311ef15ccf3dc042ea75a2c"
    ),
    "/opt/eight/bin/eight-kernel.sh": (
        "f8d801e08484fe1811ec53701275a5a49b19038ad10ac59c8d03c516daa4b34b"
    ),
    "/lib/systemd/system/NetworkManager-wait-online.service": (
        "766569bd7420fab7af4e601c545311e34f71eb068dde6f94efcab32d8868e183"
    ),
}

EXPECTED_PAYLOAD_TARGETS = {
    "/etc/ssh/sshd_config": ("file", "0644", 0, 0),
    "/etc/ssh/sshd_config_readonly": ("file", "0644", 0, 0),
    "/etc/sudoers.d/50-rewt": ("file", "0440", 0, 0),
    "/etc/NetworkManager/NetworkManager.conf": ("file", "0644", 0, 0),
    "/etc/NetworkManager/system-connections/owner-wifi.nmconnection": (
        "file",
        "0600",
        0,
        0,
    ),
    "/etc/wpa_supplicant.conf": ("file", "0600", 0, 0),
    "/etc/systemd/timesyncd.conf": ("file", "0644", 0, 0),
    "/home/rewt/.ssh/authorized_keys": ("file", "0600", 1001, 1001),
    "shadow:rewt": ("secret", "0600", 0, 0),
}

DIRECTORY_POLICY = {
    "/etc/NetworkManager/system-connections": (0o700, 0, 0),
    "/home/rewt/.ssh": (0o700, 1001, 1001),
    "/etc/eight-local": (0o755, 0, 0),
    "/etc/systemd/user": (0o755, 0, 0),
}

STATE_PATH = "/etc/eight-local/owner-access-state"
GLOBAL_KEY_PATHS = (
    "/etc/ssh/authorized_keys",
    "/root/.ssh/authorized_keys",
)
INITIAL_ALIAS_TARGETS = {
    "/etc/systemd/system/dbus-org.bluez.service": (
        "/lib/systemd/system/bluetooth.service"
    ),
    "/etc/systemd/system/dbus-org.freedesktop.network1.service": (
        "/lib/systemd/system/systemd-networkd.service"
    ),
    "/etc/systemd/system/dbus-org.freedesktop.resolve1.service": (
        "/lib/systemd/system/systemd-resolved.service"
    ),
}
UNMASKED_ALIAS_TARGETS = {
    "/etc/systemd/system/dbus-org.freedesktop.timesync1.service": (
        "/lib/systemd/system/systemd-timesyncd.service"
    ),
    "/etc/systemd/system/default.target": (
        "/lib/systemd/system/multi-user.target"
    ),
}
PROFILE_PATH = (
    "/etc/NetworkManager/system-connections/owner-wifi.nmconnection"
)


class PolicyError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb", buffering=0) as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fsync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def relative_target(target: str) -> Path:
    pure = PurePosixPath(target)
    if not pure.is_absolute() or ".." in pure.parts:
        raise PolicyError("managed target path is not an absolute safe path")
    return Path(*pure.parts[1:])


def rooted(root: Path, target: str) -> Path:
    return root / relative_target(target)


def require_safe_parents(root: Path, target: str) -> Path:
    relative = relative_target(target)
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        if current.exists() or current.is_symlink():
            st = current.lstat()
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
                raise PolicyError("managed target has an unsafe parent")
    return root / relative


def read_regular(path: Path, label: str) -> bytes:
    try:
        st = path.lstat()
    except FileNotFoundError as exc:
        raise PolicyError(f"{label} is missing") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise PolicyError(f"{label} is not a non-symlink regular file")
    return path.read_bytes()


def require_hash(root: Path, target: str, expected: str) -> None:
    path = require_safe_parents(root, target)
    data = read_regular(path, target)
    if sha256_bytes(data) != expected:
        raise PolicyError(f"unexpected stock hash for {target}")


def parse_mask_file(path: Path) -> list[tuple[str, str, str]]:
    data = read_regular(path, "mask unit list")
    entries: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw_line in data.decode("ascii").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if len(fields) != 2:
            raise PolicyError("mask unit list has an invalid record")
        namespace, unit = fields
        if namespace not in {"system", "user"}:
            raise PolicyError("mask unit namespace is invalid")
        if (
            "/" in unit
            or unit in {".", ".."}
            or not unit
            or any(ord(char) < 33 or ord(char) > 126 for char in unit)
        ):
            raise PolicyError("mask unit name is invalid")
        if (namespace, unit) in seen:
            raise PolicyError("mask unit list contains a duplicate")
        seen.add((namespace, unit))
        prefix = "/etc/systemd/system" if namespace == "system" else "/etc/systemd/user"
        entries.append((namespace, unit, f"{prefix}/{unit}"))
    if len(entries) < 30:
        raise PolicyError("mask unit list is unexpectedly short")
    return entries


def parse_payload(payload: Path) -> tuple[dict[str, dict[str, Any]], str]:
    manifest_path = payload / "payload.manifest"
    manifest = read_regular(manifest_path, "payload manifest")
    manifest_hash = sha256_bytes(manifest)
    hash_record = read_regular(
        payload / "payload.manifest.sha256",
        "payload manifest hash",
    ).decode("ascii").strip()
    if hash_record != manifest_hash:
        raise PolicyError("payload manifest hash record does not match")
    ready_text = read_regular(payload / "PAYLOAD_READY", "PAYLOAD_READY").decode(
        "ascii"
    )
    ready: dict[str, str] = {}
    for line in ready_text.splitlines():
        if "=" not in line:
            raise PolicyError("PAYLOAD_READY contains an invalid line")
        key, value = line.split("=", 1)
        if key in ready:
            raise PolicyError("PAYLOAD_READY contains a duplicate key")
        ready[key] = value
    if ready.get("schema") != PAYLOAD_SCHEMA:
        raise PolicyError("PAYLOAD_READY schema mismatch")
    if ready.get("manifest_sha256") != manifest_hash:
        raise PolicyError("PAYLOAD_READY manifest hash mismatch")

    lines = manifest.decode("utf-8").splitlines()
    if not lines or lines[0] != f"schema\t{PAYLOAD_SCHEMA}":
        raise PolicyError("payload manifest schema mismatch")
    entries: dict[str, dict[str, Any]] = {}
    for line in lines[1:]:
        fields = line.split("\t")
        if len(fields) != 7:
            raise PolicyError("payload manifest record has the wrong field count")
        kind, relative, expected_hash, mode, uid, gid, target = fields
        if target in entries:
            raise PolicyError("payload manifest contains a duplicate target")
        expected = EXPECTED_PAYLOAD_TARGETS.get(target)
        try:
            numeric_uid = int(uid)
            numeric_gid = int(gid)
        except ValueError as exc:
            raise PolicyError("payload manifest uid/gid is invalid") from exc
        if expected != (kind, mode, numeric_uid, numeric_gid):
            raise PolicyError("payload manifest target policy mismatch")
        pure_relative = PurePosixPath(relative)
        if pure_relative.is_absolute() or ".." in pure_relative.parts:
            raise PolicyError("payload manifest source path is unsafe")
        source = payload / Path(*pure_relative.parts)
        source_data = read_regular(source, "payload source")
        if sha256_bytes(source_data) != expected_hash:
            raise PolicyError("payload source checksum mismatch")
        source_mode = stat.S_IMODE(source.lstat().st_mode)
        if kind == "secret" or mode == "0600":
            if source_mode & 0o077:
                raise PolicyError("secret payload source is group/world accessible")
        entries[target] = {
            "kind": kind,
            "source": source,
            "hash": expected_hash,
            "mode": int(mode, 8),
            "uid": numeric_uid,
            "gid": numeric_gid,
        }
    if set(entries) != set(EXPECTED_PAYLOAD_TARGETS):
        raise PolicyError("payload manifest does not contain the exact target set")
    if ready.get("entry_count") != str(len(entries)):
        raise PolicyError("PAYLOAD_READY entry count mismatch")
    validate_payload_semantics(entries)
    return entries, manifest_hash


def validate_payload_semantics(entries: dict[str, dict[str, Any]]) -> None:
    key_data = read_regular(
        entries["/home/rewt/.ssh/authorized_keys"]["source"],
        "owner authorized key",
    )
    key_lines = [line for line in key_data.decode("utf-8").splitlines() if line]
    if len(key_lines) != 1 or len(key_lines[0].split()) < 2:
        raise PolicyError("owner authorized key payload is not exactly one key")
    if key_lines[0].split()[0] not in {
        "ssh-ed25519",
        "ssh-rsa",
        "ecdsa-sha2-nistp256",
        "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521",
        "sk-ssh-ed25519@openssh.com",
        "sk-ecdsa-sha2-nistp256@openssh.com",
    }:
        raise PolicyError("owner authorized key payload has an invalid type")
    try:
        base64.b64decode(key_lines[0].split()[1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise PolicyError("owner authorized key payload has invalid base64") from exc

    profile = read_regular(
        entries[PROFILE_PATH]["source"],
        "owner Wi-Fi profile",
    ).decode("utf-8")
    required_profile_lines = {
        "type=wifi",
        "interface-name=wlan0",
        "autoconnect=true",
        "cloned-mac-address=permanent",
        "mac-address-randomization=1",
        "key-mgmt=wpa-psk",
        "method=disabled",
        "ignore-auto-dns=true",
    }
    profile_lines = set(profile.splitlines())
    if not required_profile_lines.issubset(profile_lines):
        raise PolicyError("owner Wi-Fi profile policy is incomplete")
    if "key_mgmt=NONE" in profile or "key-mgmt=none" in profile:
        raise PolicyError("owner Wi-Fi profile contains an open-network policy")
    if profile.count("psk=") != 1 or profile.count("ssid=") != 1:
        raise PolicyError("owner Wi-Fi profile must contain one SSID and one PSK")

    timesync = read_regular(
        entries["/etc/systemd/timesyncd.conf"]["source"],
        "timesyncd payload",
    ).decode("ascii")
    ntp_lines = [line for line in timesync.splitlines() if line.startswith("NTP=")]
    if len(ntp_lines) != 1:
        raise PolicyError("timesyncd payload does not have exactly one NTP line")
    try:
        address = ipaddress.IPv4Address(ntp_lines[0].split("=", 1)[1])
    except ipaddress.AddressValueError as exc:
        raise PolicyError("timesyncd payload NTP value is invalid") from exc
    private = (
        address in ipaddress.IPv4Network("10.0.0.0/8")
        or address in ipaddress.IPv4Network("172.16.0.0/12")
        or address in ipaddress.IPv4Network("192.168.0.0/16")
    )
    if not private or "FallbackNTP=\n" not in timesync:
        raise PolicyError("timesyncd payload is not local-only")

    shadow = read_regular(
        entries["shadow:rewt"]["source"],
        "rewt shadow field",
    ).decode("ascii").strip()
    if (
        not shadow.startswith("$6$")
        or ":" in shadow
        or "\n" in shadow
        or shadow.startswith(("!", "*"))
    ):
        raise PolicyError("rewt shadow payload is invalid or locked")


def enabled_manifest(root: Path) -> tuple[bytes, str]:
    base = rooted(root, "/etc/systemd/system")
    records: list[str] = []
    for current, directories, files in os.walk(base, followlinks=False):
        current_path = Path(current)
        names = directories + files
        for name in names:
            path = current_path / name
            if not path.is_symlink():
                continue
            relative = path.relative_to(base)
            parent_parts = relative.parts[:-1]
            if not any(
                part.endswith(".wants") or part.endswith(".requires")
                for part in parent_parts
            ):
                continue
            records.append(f"{relative.as_posix()} -> {os.readlink(path)}\n")
    data = "".join(sorted(records)).encode("utf-8")
    return data, sha256_bytes(data)


def exact_directory_entries(path: Path) -> set[str]:
    try:
        st = path.lstat()
    except FileNotFoundError:
        return set()
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise PolicyError("expected directory path is not a real directory")
    return {entry.name for entry in os.scandir(path)}


def parse_accounts(root: Path) -> None:
    passwd = read_regular(rooted(root, "/etc/passwd"), "/etc/passwd").decode(
        "utf-8"
    )
    records = {}
    for line in passwd.splitlines():
        fields = line.split(":")
        if len(fields) != 7:
            raise PolicyError("/etc/passwd contains a malformed record")
        records[fields[0]] = fields
    if records.get("root", [None] * 7)[2:] != [
        "0",
        "0",
        "root",
        "/home/root",
        "/bin/sh",
    ]:
        raise PolicyError("root account structure mismatch")
    if records.get("rewt", [None] * 7)[2:] != [
        "1001",
        "1001",
        "",
        "/home/rewt",
        "/bin/sh",
    ]:
        raise PolicyError("rewt account structure mismatch")

    shadow_path = rooted(root, "/etc/shadow")
    shadow = read_regular(shadow_path, "/etc/shadow").decode("utf-8")
    shadow_records: dict[str, list[str]] = {}
    for line in shadow.splitlines():
        fields = line.split(":")
        if len(fields) != 9:
            raise PolicyError("/etc/shadow contains a malformed record")
        shadow_records[fields[0]] = fields
    root_field = shadow_records.get("root", [None, ""])[1]
    if not root_field or not root_field.startswith(("!", "*")):
        raise PolicyError("root password is not locked")
    if "rewt" not in shadow_records or not shadow_records["rewt"][1]:
        raise PolicyError("rewt shadow record is missing or empty")
    st = shadow_path.lstat()
    if st.st_uid != 0 or stat.S_IMODE(st.st_mode) & 0o007:
        raise PolicyError("/etc/shadow ownership/mode boundary mismatch")


def verify_base(root: Path, slot: str, mode: str, fixture: bool = False) -> None:
    info = SLOT_INFO[slot]
    rat = read_regular(rooted(root, "/etc/rat_version"), "/etc/rat_version")
    if rat.decode("ascii").strip() != info["rat_version"]:
        raise PolicyError("rat_version content mismatch")
    if not fixture:
        require_hash(root, "/etc/rat_version", info["rat_sha256"])
        for target in ("/etc/passwd", "/etc/group", "/etc/sudoers"):
            require_hash(root, target, COMMON_STOCK_HASHES[target])
    else:
        for target in ("/etc/passwd", "/etc/group", "/etc/sudoers"):
            read_regular(rooted(root, target), target)
    parse_accounts(root)
    for target, expected_hash in EXECUTABLE_HASHES.items():
        path = require_safe_parents(root, target)
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or not (st.st_mode & stat.S_IXUSR):
            raise PolicyError(f"required target executable is unavailable: {target}")
        if not fixture:
            require_hash(root, target, expected_hash)
    if not fixture:
        for target, expected_hash in UNCHANGED_FIRST_BOOT_HASHES.items():
            require_hash(root, target, expected_hash)
    manifest, manifest_hash = enabled_manifest(root)
    if manifest_hash != ENABLED_MANIFEST_SHA256 or manifest.count(b"\n") != 51:
        raise PolicyError("enabled systemd unit manifest does not match stock")
    for target, link_target in UNMASKED_ALIAS_TARGETS.items():
        path = rooted(root, target)
        if not path.is_symlink() or os.readlink(path) != link_target:
            raise PolicyError(f"required unmasked systemd alias mismatch: {target}")
    for key_path in GLOBAL_KEY_PATHS:
        path = rooted(root, key_path)
        if path.exists() or path.is_symlink():
            raise PolicyError(f"unexpected global/root authorized key: {key_path}")
    sudo_entries = exact_directory_entries(rooted(root, "/etc/sudoers.d"))
    if sudo_entries != {"50-rewt"}:
        raise PolicyError("sudoers.d contains an unexpected entry")
    profile_entries = exact_directory_entries(
        rooted(root, "/etc/NetworkManager/system-connections")
    )
    if mode == "initial":
        if not fixture:
            for target, expected_hash in COMMON_STOCK_HASHES.items():
                require_hash(root, target, expected_hash)
        else:
            for target in COMMON_STOCK_HASHES:
                read_regular(rooted(root, target), target)
        if profile_entries:
            raise PolicyError("stock rootfs system-connections is not empty")
        ssh_dir = rooted(root, "/home/rewt/.ssh")
        if ssh_dir.exists() or ssh_dir.is_symlink():
            raise PolicyError("stock rewt .ssh path unexpectedly exists")
        state = rooted(root, STATE_PATH)
        if state.exists() or state.is_symlink():
            raise PolicyError("stock owner-access state marker unexpectedly exists")
    else:
        if not profile_entries.issubset({"owner-wifi.nmconnection"}):
            raise PolicyError("repair found an unmanaged rootfs Wi-Fi profile")
        ssh_entries = exact_directory_entries(rooted(root, "/home/rewt/.ssh"))
        if not ssh_entries.issubset({"authorized_keys"}):
            raise PolicyError("repair found an unmanaged rewt SSH entry")


def expected_initial_mask_state(
    root: Path, masks: list[tuple[str, str, str]]
) -> None:
    for _namespace, _unit, target in masks:
        path = rooted(root, target)
        expected_link = INITIAL_ALIAS_TARGETS.get(target)
        if expected_link is not None:
            if not path.is_symlink() or os.readlink(path) != expected_link:
                raise PolicyError(f"stock systemd alias mismatch: {target}")
        elif path.exists() or path.is_symlink():
            raise PolicyError(f"stock mask target unexpectedly exists: {target}")


def ensure_policy_directories(root: Path) -> None:
    for target, (mode, uid, gid) in DIRECTORY_POLICY.items():
        path = rooted(root, target)
        if path.exists() or path.is_symlink():
            st = path.lstat()
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
                raise PolicyError(f"managed parent is not a directory: {target}")
        else:
            path.mkdir(mode=mode)
        os.chmod(path, mode)
        os.chown(path, uid, gid)
        fsync_directory(path.parent)


def managed_paths(
    entries: dict[str, dict[str, Any]],
    masks: list[tuple[str, str, str]],
) -> list[str]:
    paths = [
        target
        for target in entries
        if target.startswith("/")
    ]
    paths.extend(("/etc/shadow", STATE_PATH))
    paths.extend(target for _namespace, _unit, target in masks)
    if len(paths) != len(set(paths)):
        raise PolicyError("managed path set contains a duplicate")
    return sorted(paths)


def state_record(path: Path) -> dict[str, Any]:
    try:
        st = path.lstat()
    except FileNotFoundError:
        return {"kind": "missing"}
    common = {
        "mode": stat.S_IMODE(st.st_mode),
        "uid": st.st_uid,
        "gid": st.st_gid,
    }
    if stat.S_ISREG(st.st_mode):
        return {
            "kind": "file",
            **common,
            "size": st.st_size,
            "sha256": sha256_file(path),
        }
    if stat.S_ISLNK(st.st_mode):
        return {"kind": "symlink", **common, "target": os.readlink(path)}
    if stat.S_ISDIR(st.st_mode):
        return {"kind": "directory", **common}
    return {"kind": "other", **common}


def create_snapshot(
    root: Path,
    slot: str,
    paths: list[str],
    rollback_dir: Path,
) -> dict[str, Any]:
    if rollback_dir.exists() or rollback_dir.is_symlink():
        raise PolicyError("rollback directory already exists")
    rollback_dir.mkdir(mode=0o700)
    os.chmod(rollback_dir, 0o700)
    files_dir = rollback_dir / "files"
    files_dir.mkdir(mode=0o700)
    directory_states: dict[str, dict[str, Any]] = {}
    for target in DIRECTORY_POLICY:
        directory_states[target] = state_record(rooted(root, target))

    path_states: dict[str, dict[str, Any]] = {}
    for target in paths:
        path = require_safe_parents(root, target)
        record = state_record(path)
        if record["kind"] in {"directory", "other"}:
            raise PolicyError(f"managed file path has unsupported type: {target}")
        if record["kind"] == "file":
            stored = files_dir / relative_target(target)
            stored.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            data = read_regular(path, target)
            fd = os.open(
                stored,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
                0o600,
            )
            try:
                with os.fdopen(fd, "wb", closefd=False) as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
            finally:
                os.close(fd)
            os.chmod(stored, 0o600)
            record["stored"] = str(stored.relative_to(rollback_dir))
        path_states[target] = record

    manifest = {
        "schema": ROLLBACK_SCHEMA,
        "slot": slot,
        "rat_version": SLOT_INFO[slot]["rat_version"],
        "paths": path_states,
        "directories": directory_states,
    }
    manifest_data = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    atomic_write_raw(
        rollback_dir / "rollback.json",
        manifest_data,
        0o600,
        os.geteuid(),
        os.getegid(),
    )
    atomic_write_raw(
        rollback_dir / "ROLLBACK_READY",
        (
            f"schema={ROLLBACK_SCHEMA}\n"
            f"slot={slot}\n"
            f"managed_path_count={len(paths)}\n"
            f"manifest_sha256={sha256_bytes(manifest_data)}\n"
        ).encode("ascii"),
        0o600,
        os.geteuid(),
        os.getegid(),
    )
    fsync_directory(rollback_dir)
    return manifest


def atomic_write_raw(
    path: Path,
    data: bytes,
    mode: int,
    uid: int,
    gid: int,
) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = path.parent / f".pod3-owner-{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(temp, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.fchmod(fd, mode)
        os.fchown(fd, uid, gid)
    finally:
        os.close(fd)
    os.replace(temp, path)
    fsync_directory(path.parent)


def atomic_symlink(path: Path, target: str) -> None:
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    temp = path.parent / f".pod3-owner-{secrets.token_hex(8)}.link"
    os.symlink(target, temp)
    os.replace(temp, path)
    fsync_directory(path.parent)


def replace_shadow_field(root: Path, replacement: bytes) -> None:
    path = require_safe_parents(root, "/etc/shadow")
    original = read_regular(path, "/etc/shadow")
    replacement_text = replacement.decode("ascii").strip()
    lines = original.decode("utf-8").splitlines()
    replaced = 0
    output: list[str] = []
    for line in lines:
        fields = line.split(":")
        if len(fields) != 9:
            raise PolicyError("/etc/shadow contains a malformed record")
        if fields[0] == "rewt":
            fields[1] = replacement_text
            replaced += 1
        output.append(":".join(fields))
    if replaced != 1:
        raise PolicyError("/etc/shadow does not contain exactly one rewt record")
    st = path.lstat()
    atomic_write_raw(
        path,
        ("\n".join(output) + "\n").encode("utf-8"),
        stat.S_IMODE(st.st_mode),
        st.st_uid,
        st.st_gid,
    )


def write_state_marker(
    root: Path,
    slot: str,
    payload_hash: str,
    mask_hash: str,
) -> bytes:
    source_hash = sha256_file(Path(__file__).resolve())
    data = (
        f"schema={STATE_SCHEMA}\n"
        f"slot={slot}\n"
        f"payload_manifest_sha256={payload_hash}\n"
        f"mask_list_sha256={mask_hash}\n"
        f"policy_source_sha256={source_hash}\n"
    ).encode("ascii")
    state_path = require_safe_parents(root, STATE_PATH)
    atomic_write_raw(state_path, data, 0o600, 0, 0)
    return data


def apply_policy(
    root: Path,
    slot: str,
    entries: dict[str, dict[str, Any]],
    payload_hash: str,
    masks: list[tuple[str, str, str]],
    mask_hash: str,
) -> None:
    ensure_policy_directories(root)
    for target, entry in entries.items():
        if not target.startswith("/"):
            continue
        path = require_safe_parents(root, target)
        source_data = read_regular(entry["source"], "payload source")
        atomic_write_raw(
            path,
            source_data,
            entry["mode"],
            entry["uid"],
            entry["gid"],
        )
    replacement = read_regular(
        entries["shadow:rewt"]["source"],
        "rewt shadow field",
    )
    replace_shadow_field(root, replacement)
    for _namespace, _unit, target in masks:
        path = require_safe_parents(root, target)
        if path.exists() and path.is_dir() and not path.is_symlink():
            raise PolicyError(f"mask target is a directory: {target}")
        atomic_symlink(path, "/dev/null")
    write_state_marker(root, slot, payload_hash, mask_hash)


def parse_state_marker(root: Path) -> dict[str, str]:
    data = read_regular(rooted(root, STATE_PATH), STATE_PATH).decode("ascii")
    result: dict[str, str] = {}
    for line in data.splitlines():
        if "=" not in line:
            raise PolicyError("owner-access state marker contains invalid syntax")
        key, value = line.split("=", 1)
        if key in result:
            raise PolicyError("owner-access state marker contains a duplicate")
        result[key] = value
    return result


def verify_desired(
    root: Path,
    slot: str,
    entries: dict[str, dict[str, Any]],
    payload_hash: str,
    masks: list[tuple[str, str, str]],
    mask_hash: str,
    fixture: bool = False,
) -> dict[str, Any]:
    verify_base(root, slot, "repair", fixture)
    for target, entry in entries.items():
        if not target.startswith("/"):
            continue
        path = rooted(root, target)
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode):
            raise PolicyError(f"managed target is not a regular file: {target}")
        if sha256_file(path) != entry["hash"]:
            raise PolicyError(f"managed target checksum mismatch: {target}")
        if (
            stat.S_IMODE(st.st_mode) != entry["mode"]
            or st.st_uid != entry["uid"]
            or st.st_gid != entry["gid"]
        ):
            raise PolicyError(f"managed target metadata mismatch: {target}")
    replacement = read_regular(
        entries["shadow:rewt"]["source"],
        "rewt shadow field",
    ).decode("ascii").strip()
    shadow = read_regular(rooted(root, "/etc/shadow"), "/etc/shadow").decode(
        "utf-8"
    )
    rewt_fields = [
        line.split(":")
        for line in shadow.splitlines()
        if line.split(":", 1)[0] == "rewt"
    ]
    if len(rewt_fields) != 1 or rewt_fields[0][1] != replacement:
        raise PolicyError("rewt shadow field does not match the sealed payload")
    if exact_directory_entries(
        rooted(root, "/etc/NetworkManager/system-connections")
    ) != {"owner-wifi.nmconnection"}:
        raise PolicyError("rootfs does not contain exactly one Wi-Fi profile")
    if exact_directory_entries(rooted(root, "/home/rewt/.ssh")) != {
        "authorized_keys"
    }:
        raise PolicyError("rewt .ssh contains an unexpected entry")
    if exact_directory_entries(rooted(root, "/etc/sudoers.d")) != {"50-rewt"}:
        raise PolicyError("sudoers.d contains an unexpected entry")
    for target, (mode, uid, gid) in DIRECTORY_POLICY.items():
        path = rooted(root, target)
        st = path.lstat()
        if (
            not stat.S_ISDIR(st.st_mode)
            or stat.S_ISLNK(st.st_mode)
            or stat.S_IMODE(st.st_mode) != mode
            or st.st_uid != uid
            or st.st_gid != gid
        ):
            raise PolicyError(f"managed directory metadata mismatch: {target}")
    for _namespace, _unit, target in masks:
        path = rooted(root, target)
        if not path.is_symlink() or os.readlink(path) != "/dev/null":
            raise PolicyError(f"required mask is not active: {target}")
    state = parse_state_marker(root)
    expected_state = {
        "schema": STATE_SCHEMA,
        "slot": slot,
        "payload_manifest_sha256": payload_hash,
        "mask_list_sha256": mask_hash,
        "policy_source_sha256": sha256_file(Path(__file__).resolve()),
    }
    if state != expected_state:
        raise PolicyError("owner-access state marker mismatch")
    _manifest, enabled_hash = enabled_manifest(root)
    return {
        "schema": STATE_SCHEMA,
        "slot": slot,
        "payload_manifest_sha256": payload_hash,
        "mask_list_sha256": mask_hash,
        "enabled_manifest_sha256": enabled_hash,
        "managed_file_count": sum(
            1 for target in entries if target.startswith("/")
        ),
        "mask_count": len(masks),
    }


def remove_file_or_symlink(path: Path) -> None:
    try:
        st = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode):
        raise PolicyError("refusing to remove a directory at a managed file path")
    path.unlink()
    fsync_directory(path.parent)


def load_rollback(
    rollback_dir: Path,
    slot: str,
    expected_paths: list[str],
) -> dict[str, Any]:
    data = read_regular(rollback_dir / "rollback.json", "rollback manifest")
    ready = read_regular(
        rollback_dir / "ROLLBACK_READY",
        "ROLLBACK_READY",
    ).decode("ascii")
    ready_fields: dict[str, str] = {}
    for line in ready.splitlines():
        if "=" not in line:
            raise PolicyError("ROLLBACK_READY contains invalid syntax")
        key, value = line.split("=", 1)
        if key in ready_fields:
            raise PolicyError("ROLLBACK_READY contains a duplicate key")
        ready_fields[key] = value
    if ready_fields.get("manifest_sha256") != sha256_bytes(data):
        raise PolicyError("rollback manifest checksum mismatch")
    manifest = json.loads(data.decode("utf-8"))
    if (
        manifest.get("schema") != ROLLBACK_SCHEMA
        or manifest.get("slot") != slot
        or manifest.get("rat_version") != SLOT_INFO[slot]["rat_version"]
    ):
        raise PolicyError("rollback manifest identity mismatch")
    if not isinstance(manifest.get("paths"), dict) or not isinstance(
        manifest.get("directories"), dict
    ):
        raise PolicyError("rollback manifest structure is invalid")
    if set(manifest["paths"]) != set(expected_paths):
        raise PolicyError("rollback manifest managed path set mismatch")
    if set(manifest["directories"]) != set(DIRECTORY_POLICY):
        raise PolicyError("rollback manifest directory set mismatch")
    return manifest


def rollback_policy(
    root: Path,
    slot: str,
    rollback_dir: Path,
    expected_paths: list[str],
) -> None:
    manifest = load_rollback(rollback_dir, slot, expected_paths)
    for target in sorted(manifest["paths"]):
        path = require_safe_parents(root, target)
        record = manifest["paths"][target]
        remove_file_or_symlink(path)
        kind = record.get("kind")
        if kind == "missing":
            continue
        if kind == "file":
            stored_value = record.get("stored")
            if not isinstance(stored_value, str):
                raise PolicyError("rollback file record lacks stored path")
            stored_relative = PurePosixPath(stored_value)
            if stored_relative.is_absolute() or ".." in stored_relative.parts:
                raise PolicyError("rollback stored path is unsafe")
            stored = rollback_dir / Path(*stored_relative.parts)
            data = read_regular(stored, "stored rollback file")
            if sha256_bytes(data) != record.get("sha256"):
                raise PolicyError("stored rollback file checksum mismatch")
            atomic_write_raw(
                path,
                data,
                int(record["mode"]),
                int(record["uid"]),
                int(record["gid"]),
            )
        elif kind == "symlink":
            atomic_symlink(path, str(record["target"]))
            os.lchown(path, int(record["uid"]), int(record["gid"]))
        else:
            raise PolicyError("rollback path record has an unsupported kind")

    for target in sorted(manifest["directories"], reverse=True):
        path = rooted(root, target)
        record = manifest["directories"][target]
        if record.get("kind") == "missing":
            if path.exists() and path.is_dir() and not any(path.iterdir()):
                path.rmdir()
                fsync_directory(path.parent)
        elif record.get("kind") == "directory":
            if not path.is_dir() or path.is_symlink():
                raise PolicyError("rollback directory is unavailable")
            os.chmod(path, int(record["mode"]))
            os.chown(path, int(record["uid"]), int(record["gid"]))
        else:
            raise PolicyError("rollback directory record has an invalid kind")
    verify_snapshot(root, rollback_dir, manifest)
    atomic_write_raw(
        rollback_dir / "ROLLBACK_COMPLETE",
        f"schema={ROLLBACK_SCHEMA}\nslot={slot}\n".encode("ascii"),
        0o600,
        os.geteuid(),
        os.getegid(),
    )


def verify_snapshot(
    root: Path,
    rollback_dir: Path,
    manifest: dict[str, Any],
) -> None:
    for target, expected in manifest["paths"].items():
        actual = state_record(rooted(root, target))
        for key in ("kind", "mode", "uid", "gid", "size", "sha256", "target"):
            if key in expected and actual.get(key) != expected.get(key):
                raise PolicyError(f"rollback verification mismatch: {target}")
        if expected.get("kind") == "missing" and actual.get("kind") != "missing":
            raise PolicyError(f"rollback failed to remove created path: {target}")
    for target, expected in manifest["directories"].items():
        actual = state_record(rooted(root, target))
        for key in ("kind", "mode", "uid", "gid"):
            if key in expected and actual.get(key) != expected.get(key):
                raise PolicyError(f"rollback directory mismatch: {target}")


def write_redacted_manifest(path: Path, root: Path, paths: list[str]) -> None:
    records = {target: state_record(rooted(root, target)) for target in paths}
    data = (json.dumps(records, indent=2, sort_keys=True) + "\n").encode("utf-8")
    atomic_write_raw(path, data, 0o600, os.geteuid(), os.getegid())


def production_path_checks(
    args: argparse.Namespace,
    root: Path,
    payload: Path,
    mask_file: Path,
    rollback: Path,
) -> None:
    if args.fixture:
        fixture_prefix = f"/tmp/pod3-owner-policy-fixture-"
        if not str(root).startswith(fixture_prefix):
            raise PolicyError("fixture root is outside the fixed /tmp prefix")
        guard = root / ".POD3_OWNER_POLICY_TEST_FIXTURE"
        if read_regular(guard, "fixture guard") != b"fixture-only\n":
            raise PolicyError("fixture guard is missing or invalid")
        try:
            payload.relative_to(root.parent)
            rollback.relative_to(root.parent)
            mask_file.relative_to(root.parent)
        except ValueError as exc:
            raise PolicyError("fixture inputs are outside the fixture tree") from exc
        return
    if os.geteuid() != 0:
        raise PolicyError("production mode requires root")
    if str(root) != SLOT_INFO[args.slot]["mount"]:
        raise PolicyError("production slot mount path is not the fixed reviewed path")
    if str(payload) != "/opt/eight-local/owner-access/payload":
        raise PolicyError("production payload path is not the fixed reviewed path")
    if str(mask_file) != "/opt/eight-local/owner-access/mask-units.txt":
        raise PolicyError("production mask-list path is not the fixed reviewed path")
    allowed_prefix = Path("/mnt/pod3-stage/eight-pod3-owner-access")
    try:
        rollback.relative_to(allowed_prefix)
    except ValueError as exc:
        raise PolicyError("production rollback path is outside POD3STAGE") from exc


def run(args: argparse.Namespace) -> None:
    root = Path(args.root).resolve()
    payload = Path(args.payload).resolve()
    mask_file = Path(args.mask_file).resolve()
    rollback_dir = Path(args.rollback_dir).resolve()
    production_path_checks(args, root, payload, mask_file, rollback_dir)
    if not root.is_dir() or root.is_symlink():
        raise PolicyError("slot root is not a real directory")
    masks = parse_mask_file(mask_file)
    paths = sorted(
        [
            target
            for target in EXPECTED_PAYLOAD_TARGETS
            if target.startswith("/")
        ]
        + ["/etc/shadow", STATE_PATH]
        + [target for _namespace, _unit, target in masks]
    )

    if args.operation == "rollback":
        rollback_policy(root, args.slot, rollback_dir, paths)
        print(f"PASS: slot {args.slot} fixed-path rollback verified")
        return
    entries, payload_hash = parse_payload(payload)
    mask_hash = sha256_file(mask_file)
    if managed_paths(entries, masks) != paths:
        raise PolicyError("computed managed path set mismatch")
    if args.operation == "verify":
        result = verify_desired(
            root,
            args.slot,
            entries,
            payload_hash,
            masks,
            mask_hash,
            args.fixture,
        )
        output = rollback_dir / "desired-state.json"
        atomic_write_raw(
            output,
            (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            0o600,
            os.geteuid(),
            os.getegid(),
        )
        print(f"PASS: slot {args.slot} owner-access policy verified")
        return

    verify_base(root, args.slot, args.mode, args.fixture)
    if args.mode == "initial":
        expected_initial_mask_state(root, masks)
    if args.operation == "snapshot":
        create_snapshot(root, args.slot, paths, rollback_dir)
        write_redacted_manifest(rollback_dir / "before.json", root, paths)
        print(f"PASS: slot {args.slot} fixed-path rollback snapshot verified")
        return

    manifest = load_rollback(rollback_dir, args.slot, paths)
    verify_snapshot(root, rollback_dir, manifest)
    mutated = False
    try:
        apply_policy(root, args.slot, entries, payload_hash, masks, mask_hash)
        mutated = True
        result = verify_desired(
            root,
            args.slot,
            entries,
            payload_hash,
            masks,
            mask_hash,
            args.fixture,
        )
        write_redacted_manifest(rollback_dir / "after.json", root, paths)
        atomic_write_raw(
            rollback_dir / "desired-state.json",
            (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            0o600,
            os.geteuid(),
            os.getegid(),
        )
        atomic_write_raw(
            rollback_dir / "MUTATION_COMPLETE",
            (
                f"schema={STATE_SCHEMA}\n"
                f"slot={args.slot}\n"
                f"payload_manifest_sha256={payload_hash}\n"
            ).encode("ascii"),
            0o600,
            os.geteuid(),
            os.getegid(),
        )
    except Exception as exc:
        if mutated or (rollback_dir / "ROLLBACK_READY").exists():
            try:
                rollback_policy(root, args.slot, rollback_dir, paths)
            except Exception as rollback_exc:
                raise PolicyError(
                    "policy application failed and automatic rollback was not verified"
                ) from rollback_exc
        raise exc
    del manifest
    print(f"PASS: slot {args.slot} fixed owner-access mutation internally verified")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Apply/verify/rollback the fixed Pod 3 owner-access slot policy."
    )
    parser.add_argument(
        "--operation",
        choices=("snapshot", "apply", "verify", "rollback"),
        required=True,
    )
    parser.add_argument("--mode", choices=("initial", "repair"), required=True)
    parser.add_argument("--slot", choices=("A", "B"), required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--payload", required=True)
    parser.add_argument("--mask-file", required=True)
    parser.add_argument("--rollback-dir", required=True)
    parser.add_argument(
        "--fixture",
        action="store_true",
        help="Allow only a sentinel-guarded disposable root under the fixed /tmp prefix.",
    )
    return parser.parse_args()


def main() -> int:
    try:
        run(parse_args())
    except (PolicyError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
