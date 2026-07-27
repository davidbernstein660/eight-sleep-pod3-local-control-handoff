#!/usr/bin/env python3
"""Build a sealed, secret Pod 3 owner-access payload.

This host-side builder reads one public key, one existing/owner-created
NetworkManager WPA-PSK keyfile, and one RFC1918 NTP IPv4 address. It emits a
fixed-path payload without printing any credential or network identity.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import configparser
import hashlib
import ipaddress
import os
from pathlib import Path
import secrets
import shutil
import stat
import struct
import sys
import uuid
import warnings

warnings.filterwarnings(
    "ignore",
    message="'crypt' is deprecated.*",
    category=DeprecationWarning,
)
import crypt


SCHEMA = "pod3-owner-payload-v1"
ALLOWED_KEY_TYPES = {
    "ssh-ed25519",
    "ssh-rsa",
    "ecdsa-sha2-nistp256",
    "ecdsa-sha2-nistp384",
    "ecdsa-sha2-nistp521",
    "sk-ssh-ed25519@openssh.com",
    "sk-ecdsa-sha2-nistp256@openssh.com",
}
RFC1918_NETWORKS = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
)


class PayloadError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require_regular_input(path: Path, label: str) -> bytes:
    try:
        st = path.lstat()
    except FileNotFoundError as exc:
        raise PayloadError(f"{label} is missing") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise PayloadError(f"{label} must be a non-symlink regular file")
    if st.st_size == 0:
        raise PayloadError(f"{label} is empty")
    return path.read_bytes()


def parse_public_key(data: bytes) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PayloadError("owner public key is not UTF-8 text") from exc
    records = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if len(records) != 1:
        raise PayloadError("owner public key file must contain exactly one key")
    if any(ord(char) < 32 and char != "\t" for char in records[0]):
        raise PayloadError("owner public key contains a control character")
    fields = records[0].split()
    if len(fields) < 2:
        raise PayloadError("owner public key record is incomplete")
    key_type = fields[0]
    if key_type not in ALLOWED_KEY_TYPES:
        raise PayloadError("owner public key type is not allowed")
    try:
        blob = base64.b64decode(fields[1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise PayloadError("owner public key base64 is invalid") from exc
    if len(blob) < 4:
        raise PayloadError("owner public key blob is truncated")
    key_type_length = struct.unpack(">I", blob[:4])[0]
    if key_type_length <= 0 or 4 + key_type_length > len(blob):
        raise PayloadError("owner public key blob has an invalid type field")
    try:
        embedded_type = blob[4 : 4 + key_type_length].decode("ascii")
    except UnicodeDecodeError as exc:
        raise PayloadError("owner public key blob type is not ASCII") from exc
    if embedded_type != key_type:
        raise PayloadError("owner public key text/blob types do not match")
    return (records[0] + "\n").encode("utf-8")


def normalized_sections(parser: configparser.RawConfigParser) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for section in parser.sections():
        section_key = section.strip().lower()
        if section_key in result:
            raise PayloadError("Wi-Fi profile has duplicate normalized sections")
        options: dict[str, str] = {}
        for name, value in parser.items(section, raw=True):
            option_key = name.strip().lower()
            if option_key in options:
                raise PayloadError("Wi-Fi profile has duplicate normalized keys")
            if "\n" in value or "\r" in value:
                raise PayloadError("Wi-Fi profile contains a multiline value")
            options[option_key] = value.strip()
        result[section_key] = options
    return result


def required_profile_value(
    sections: dict[str, dict[str, str]],
    section_names: tuple[str, ...],
    key: str,
    label: str,
) -> str:
    found: list[str] = []
    for section_name in section_names:
        value = sections.get(section_name, {}).get(key)
        if value is not None:
            found.append(value)
    if len(found) != 1 or not found[0]:
        raise PayloadError(f"Wi-Fi profile must contain exactly one {label}")
    return found[0]


def render_wifi_profile(data: bytes) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PayloadError("Wi-Fi profile is not UTF-8 text") from exc
    parser = configparser.RawConfigParser(
        interpolation=None,
        strict=True,
        empty_lines_in_values=False,
        delimiters=("=",),
        comment_prefixes=("#", ";"),
        inline_comment_prefixes=None,
    )
    parser.optionxform = str
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise PayloadError("Wi-Fi profile syntax is invalid") from exc
    sections = normalized_sections(parser)
    connection = sections.get("connection", {})
    if connection.get("type", "").lower() != "wifi":
        raise PayloadError("Wi-Fi profile connection type is not wifi")
    interface_name = connection.get("interface-name", "wlan0")
    if interface_name != "wlan0":
        raise PayloadError("Wi-Fi profile is not bound to wlan0")
    connection_id = connection.get("id", "")
    if not connection_id or any(char in connection_id for char in "\r\n"):
        raise PayloadError("Wi-Fi profile connection id is invalid")
    raw_uuid = connection.get("uuid", "")
    try:
        connection_uuid = str(uuid.UUID(raw_uuid))
    except (ValueError, AttributeError) as exc:
        raise PayloadError("Wi-Fi profile UUID is invalid") from exc

    ssid = required_profile_value(
        sections,
        ("wifi", "802-11-wireless"),
        "ssid",
        "SSID",
    )
    security_sections = ("wifi-security", "802-11-wireless-security")
    key_mgmt = required_profile_value(
        sections,
        security_sections,
        "key-mgmt",
        "key-mgmt",
    ).lower()
    if key_mgmt != "wpa-psk":
        raise PayloadError("Wi-Fi profile key management is not WPA-PSK")
    psk = required_profile_value(sections, security_sections, "psk", "PSK")
    if len(psk) < 8 or len(psk) > 64:
        raise PayloadError("Wi-Fi profile PSK length is outside WPA-PSK bounds")
    if len(psk) == 64:
        try:
            int(psk, 16)
        except ValueError as exc:
            raise PayloadError("64-character Wi-Fi PSK is not hexadecimal") from exc

    lines = [
        "[connection]",
        f"id={connection_id}",
        f"uuid={connection_uuid}",
        "type=wifi",
        "interface-name=wlan0",
        "autoconnect=true",
        "autoconnect-retries=0",
        "",
        "[wifi]",
        "mode=infrastructure",
        f"ssid={ssid}",
        "cloned-mac-address=permanent",
        "mac-address-randomization=1",
        "",
        "[wifi-security]",
        "key-mgmt=wpa-psk",
        f"psk={psk}",
        "",
        "[ipv4]",
        "method=auto",
        "ignore-auto-dns=true",
        "never-default=false",
        "may-fail=false",
        "",
        "[ipv6]",
        "method=disabled",
        "may-fail=true",
        "",
        "[proxy]",
        "method=none",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def parse_ntp_ipv4(data: bytes) -> str:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PayloadError("local NTP address file is not ASCII") from exc
    records = [line.strip() for line in text.splitlines() if line.strip()]
    if len(records) != 1:
        raise PayloadError("local NTP address file must contain exactly one address")
    try:
        address = ipaddress.IPv4Address(records[0])
    except ipaddress.AddressValueError as exc:
        raise PayloadError("local NTP address is not valid IPv4") from exc
    if not any(address in network for network in RFC1918_NETWORKS):
        raise PayloadError("local NTP address is not RFC1918")
    return str(address)


def render_timesyncd(address: str) -> bytes:
    return (
        "[Time]\n"
        f"NTP={address}\n"
        "FallbackNTP=\n"
        "RootDistanceMaxSec=5\n"
        "PollIntervalMinSec=32\n"
        "PollIntervalMaxSec=2048\n"
    ).encode("ascii")


def generate_unknown_shadow_field() -> bytes:
    plaintext = secrets.token_urlsafe(48)
    salt = crypt.mksalt(crypt.METHOD_SHA512)
    password_hash = crypt.crypt(plaintext, salt)
    plaintext = ""
    if (
        not password_hash
        or not password_hash.startswith("$6$")
        or any(char in password_hash for char in ":\r\n")
    ):
        raise PayloadError("failed to generate a valid SHA-512 crypt field")
    return (password_hash + "\n").encode("ascii")


def write_private_file(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    fd = os.open(path, flags, mode)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    os.chmod(path, mode)


def static_source(repo_root: Path, name: str) -> bytes:
    return require_regular_input(
        repo_root / "payload" / "owner-access" / name,
        f"static payload source {name}",
    )


def build_payload(args: argparse.Namespace) -> None:
    repo_root = Path(__file__).resolve().parent.parent
    output = Path(args.output_dir).resolve()
    if output.exists() or output.is_symlink():
        raise PayloadError("output directory already exists")
    if not output.parent.is_dir():
        raise PayloadError("output parent directory does not exist")

    owner_key = parse_public_key(
        require_regular_input(Path(args.owner_public_key), "owner public key")
    )
    wifi_profile = render_wifi_profile(
        require_regular_input(Path(args.wifi_profile), "Wi-Fi profile")
    )
    ntp_address = parse_ntp_ipv4(
        require_regular_input(Path(args.local_ntp_ipv4_file), "local NTP address file")
    )
    shadow_field = generate_unknown_shadow_field()

    entries = [
        (
            "file",
            "files/etc/ssh/sshd_config",
            static_source(repo_root, "sshd_config"),
            0o644,
            0,
            0,
            "/etc/ssh/sshd_config",
        ),
        (
            "file",
            "files/etc/ssh/sshd_config_readonly",
            static_source(repo_root, "sshd_config_readonly"),
            0o644,
            0,
            0,
            "/etc/ssh/sshd_config_readonly",
        ),
        (
            "file",
            "files/etc/sudoers.d/50-rewt",
            static_source(repo_root, "sudoers-50-rewt"),
            0o440,
            0,
            0,
            "/etc/sudoers.d/50-rewt",
        ),
        (
            "file",
            "files/etc/NetworkManager/NetworkManager.conf",
            static_source(repo_root, "NetworkManager.conf"),
            0o644,
            0,
            0,
            "/etc/NetworkManager/NetworkManager.conf",
        ),
        (
            "file",
            "files/etc/NetworkManager/system-connections/owner-wifi.nmconnection",
            wifi_profile,
            0o600,
            0,
            0,
            "/etc/NetworkManager/system-connections/owner-wifi.nmconnection",
        ),
        (
            "file",
            "files/etc/wpa_supplicant.conf",
            static_source(repo_root, "wpa_supplicant.conf"),
            0o600,
            0,
            0,
            "/etc/wpa_supplicant.conf",
        ),
        (
            "file",
            "files/etc/systemd/timesyncd.conf",
            render_timesyncd(ntp_address),
            0o644,
            0,
            0,
            "/etc/systemd/timesyncd.conf",
        ),
        (
            "file",
            "files/home/rewt/.ssh/authorized_keys",
            owner_key,
            0o600,
            1001,
            1001,
            "/home/rewt/.ssh/authorized_keys",
        ),
        (
            "secret",
            "secrets/rewt-shadow-field",
            shadow_field,
            0o600,
            0,
            0,
            "shadow:rewt",
        ),
    ]

    os.mkdir(output, mode=0o700)
    try:
        manifest_lines = [f"schema\t{SCHEMA}\n"]
        for kind, relative, data, mode, uid, gid, target in entries:
            write_private_file(output / relative, data, mode)
            manifest_lines.append(
                "\t".join(
                    (
                        kind,
                        relative,
                        sha256_bytes(data),
                        f"{mode:04o}",
                        str(uid),
                        str(gid),
                        target,
                    )
                )
                + "\n"
            )
        manifest = "".join(manifest_lines).encode("utf-8")
        write_private_file(output / "payload.manifest", manifest, 0o600)
        manifest_hash = sha256_bytes(manifest).encode("ascii") + b"\n"
        write_private_file(
            output / "payload.manifest.sha256",
            manifest_hash,
            0o600,
        )
        ready = (
            f"schema={SCHEMA}\n"
            f"manifest_sha256={manifest_hash.decode('ascii').strip()}\n"
            f"entry_count={len(entries)}\n"
        ).encode("ascii")
        write_private_file(output / "PAYLOAD_READY", ready, 0o600)
        dir_fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a sealed Pod 3 owner-access payload without printing secrets."
    )
    parser.add_argument("--owner-public-key", required=True)
    parser.add_argument("--wifi-profile", required=True)
    parser.add_argument("--local-ntp-ipv4-file", required=True)
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args()


def main() -> int:
    try:
        build_payload(parse_args())
    except (PayloadError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print("PASS: sealed owner-access payload created; secret values were not printed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
