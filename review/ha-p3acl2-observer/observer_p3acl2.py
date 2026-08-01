#!/usr/bin/env python3
"""Independent, one-use observer for the reviewed P3ACL2 MQTT ACL probe.

This file contains no deployment credential, address, topic, or hardware
identity. It reads the already-reviewed root-only rollback snapshot and ACL
locally, keeps every publication non-retained, and atomically retains and
emits exactly the ten reviewed sanitized disposition fields.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import resource
import secrets
import socket
import stat
import sys
import time


BROKER_HOST = "core-mosquitto"
BROKER_PORT = 1883
TARGET_USERNAME = "eight-local-pod3"
ACL_PATH = pathlib.Path("/share/mosquitto/accesscontrollist")
ROLLBACK_PATH = pathlib.Path(
    "/share/mosquitto/"
    ".rollback-core_mosquitto-options-20260801T121432-0700.json"
)
ACL_SHA256 = "e4c2e269459172a10dcbeb20b1324824c417935811ed7619d549f6d61dcdbe29"
ROLLBACK_SCHEMA = "eight_sleep.mosquitto.rollback.v1"
EXPECTED_READS = 4
EXPECTED_WRITES = 23
EXPECTED_EMPTY_WRITES = 8
EXPECTED_ORDINARY_WRITES = 22
BARRIER_WRITE_INDEX = 0
DISCOVERY_WRITE_INDICES = frozenset(range(15, 23))
PROTOCOL = b"P3ACL2"
WRITE_RE = re.compile(rb"^P3ACL2:([0-9a-f]{16}):W:([0-9]{2})$")
BARRIER_RE = re.compile(rb"^P3ACL2:([0-9a-f]{16}):B:W23-A04$")
DISPOSITION_PATH = pathlib.Path(
    "/share/mosquitto/.eight-local-pod3-observer-disposition"
)
MAX_PACKET_BYTES = 8192
MAX_INPUT_BYTES = 1048576
HANDOFF_SECONDS = 0.5
ARMING_TIMEOUT_SECONDS = 900.0
ACTIVE_RUN_TIMEOUT_SECONDS = 20.0
DENIED_QUIET_SECONDS = 1.5
POST_RESPONSE_QUIET_SECONDS = 2.0
RETAINED_AUDIT_SECONDS = 2.0
KEEPALIVE_SECONDS = 60
EXECUTE_TOKEN = "--execute-reviewed-observer"
SELF_TEST_TOKEN = "--self-test"


class ObserverFailure(RuntimeError):
    """A fixed, secret-free observer failure."""

    ALLOWED = frozenset(
        {
            "boundary",
            "broker",
            "missing",
            "unexpected",
            "retained",
            "malformed",
            "duplicate",
            "ordering",
            "timeout",
        }
    )

    def __init__(self, reason: str) -> None:
        if reason not in self.ALLOWED:
            reason = "boundary"
        super().__init__("HA MQTT ACL observer failed")
        self.reason = reason


class ObserverDisposition:
    """Bounded report state; it intentionally never stores the nonce."""

    __slots__ = (
        "nonce_learned",
        "write_barrier_delivered",
        "allowed_write_delivered",
        "denied_write_delivered",
        "retained_delivered",
        "empty_discovery_delivered",
        "reversed_published",
        "allowed_read_published",
        "status",
        "reason",
        "_failure_latched",
    )

    FIELD_NAMES = (
        "HA_MQTT_ACL_OBSERVER_NONCE_LEARNED",
        "HA_MQTT_ACL_OBSERVER_WRITE_BARRIER_DELIVERED",
        "HA_MQTT_ACL_OBSERVER_ALLOWED_WRITE_DELIVERED",
        "HA_MQTT_ACL_OBSERVER_DENIED_WRITE_DELIVERED",
        "HA_MQTT_ACL_OBSERVER_RETAINED_DELIVERED",
        "HA_MQTT_ACL_OBSERVER_EMPTY_DISCOVERY_DELIVERED",
        "HA_MQTT_ACL_OBSERVER_REVERSED_PUBLISHED",
        "HA_MQTT_ACL_OBSERVER_ALLOWED_READ_PUBLISHED",
        "HA_MQTT_ACL_OBSERVER_STATUS",
        "HA_MQTT_ACL_OBSERVER_REASON",
    )

    def __init__(self) -> None:
        self.nonce_learned = False
        self.write_barrier_delivered = False
        self.allowed_write_delivered = 0
        self.denied_write_delivered = 0
        self.retained_delivered = 0
        self.empty_discovery_delivered = 0
        self.reversed_published = 0
        self.allowed_read_published = 0
        self.status = "failed"
        self.reason = "boundary"
        self._failure_latched = False

    def fail(self, reason: str) -> None:
        if reason not in ObserverFailure.ALLOWED:
            reason = "boundary"
        if not self._failure_latched:
            self.status = "failed"
            self.reason = reason
            self._failure_latched = True

    def force_boundary(self) -> None:
        self.status = "failed"
        self.reason = "boundary"
        self._failure_latched = True

    def succeed(self) -> None:
        if self._failure_latched:
            return
        if (
            not self.nonce_learned
            or not self.write_barrier_delivered
            or self.allowed_write_delivered != EXPECTED_WRITES
            or self.denied_write_delivered != 0
            or self.retained_delivered != 0
            or self.empty_discovery_delivered != EXPECTED_EMPTY_WRITES
            or self.reversed_published != EXPECTED_WRITES
            or self.allowed_read_published != EXPECTED_READS
        ):
            self.fail("missing")
            return
        self.status = "pass"
        self.reason = "none"

    @property
    def failed(self) -> bool:
        return self._failure_latched

    def lines(self) -> tuple[str, ...]:
        values = (
            "yes" if self.nonce_learned else "no",
            "yes" if self.write_barrier_delivered else "no",
            str(self.allowed_write_delivered),
            str(self.denied_write_delivered),
            str(self.retained_delivered),
            str(self.empty_discovery_delivered),
            str(self.reversed_published),
            str(self.allowed_read_published),
            self.status,
            self.reason,
        )
        valid_reasons = set(ObserverFailure.ALLOWED)
        valid_reasons.add("none")
        if (
            len(values) != len(self.FIELD_NAMES)
            or not 0 <= self.allowed_write_delivered <= EXPECTED_WRITES
            or not 0 <= self.denied_write_delivered <= EXPECTED_READS
            or not 0 <= self.retained_delivered <= 27
            or not 0 <= self.empty_discovery_delivered <= EXPECTED_EMPTY_WRITES
            or not 0 <= self.reversed_published <= EXPECTED_WRITES
            or not 0 <= self.allowed_read_published <= EXPECTED_READS
            or self.status not in {"pass", "failed"}
            or self.reason not in valid_reasons
            or (self.status == "pass") != (self.reason == "none")
        ):
            raise ObserverFailure("boundary")
        return tuple(
            name + "=" + value
            for name, value in zip(self.FIELD_NAMES, values)
        )


def _atomic_retain_disposition(
    disposition: ObserverDisposition,
    path: pathlib.Path = DISPOSITION_PATH,
) -> None:
    """Replace one owner-only disposition file in the same directory."""

    data = ("\n".join(disposition.lines()) + "\n").encode("ascii")
    parent = path.parent
    temporary = parent / (
        "." + path.name + ".tmp." + secrets.token_hex(8)
    )
    descriptor = None
    directory_descriptor = None
    try:
        parent_info = parent.stat()
        if (
            not stat.S_ISDIR(parent_info.st_mode)
            or parent_info.st_uid != os.geteuid()
            or stat.S_IMODE(parent_info.st_mode) & 0o022
        ):
            raise ObserverFailure("boundary")
        try:
            existing = path.lstat()
        except FileNotFoundError:
            existing = None
        if existing is not None and (
            not stat.S_ISREG(existing.st_mode)
            or existing.st_uid != os.geteuid()
            or stat.S_IMODE(existing.st_mode) != 0o600
        ):
            raise ObserverFailure("boundary")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        flags |= getattr(os, "O_CLOEXEC", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(temporary, flags, 0o600)
        view = memoryview(data)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise ObserverFailure("boundary")
            view = view[written:]
        os.fchmod(descriptor, 0o600)
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        os.replace(temporary, path)
        directory_descriptor = os.open(
            parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0),
        )
        os.fsync(directory_descriptor)
        final = path.stat()
        if (
            not stat.S_ISREG(final.st_mode)
            or final.st_uid != os.geteuid()
            or stat.S_IMODE(final.st_mode) != 0o600
            or path.read_bytes() != data
        ):
            raise ObserverFailure("boundary")
    except (OSError, ObserverFailure) as error:
        if isinstance(error, ObserverFailure):
            raise
        raise ObserverFailure("boundary") from error
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        if directory_descriptor is not None:
            try:
                os.close(directory_descriptor)
            except OSError:
                pass
        try:
            temporary.unlink()
        except OSError:
            pass


def _require_root_only_regular(path: pathlib.Path) -> bytes:
    descriptor = None
    try:
        no_follow = getattr(os, "O_NOFOLLOW", 0)
        if not no_follow:
            raise ObserverFailure("boundary")
        flags = os.O_RDONLY | no_follow | getattr(os, "O_CLOEXEC", 0)
        descriptor = os.open(os.fspath(path), flags)
        info = os.fstat(descriptor)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != 0
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_size > MAX_INPUT_BYTES
        ):
            raise ObserverFailure("boundary")
        result = bytearray()
        while True:
            block = os.read(
                descriptor,
                min(65536, MAX_INPUT_BYTES + 1 - len(result)),
            )
            if not block:
                return bytes(result)
            result.extend(block)
            if len(result) > MAX_INPUT_BYTES:
                raise ObserverFailure("boundary")
    except (OSError, ObserverFailure) as error:
        if isinstance(error, ObserverFailure):
            raise
        raise ObserverFailure("boundary") from error
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass


def _load_inventory() -> tuple[tuple[str, ...], tuple[str, ...]]:
    raw = _require_root_only_regular(ACL_PATH)
    if hashlib.sha256(raw).hexdigest() != ACL_SHA256:
        raise ObserverFailure("boundary")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeError as error:
        raise ObserverFailure("boundary") from error

    active_user = None
    target_blocks = 0
    reads: list[str] = []
    writes: list[str] = []
    for original in text.splitlines():
        line = original.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(maxsplit=2)
        if len(parts) == 2 and parts[0] == "user":
            active_user = parts[1]
            if active_user == TARGET_USERNAME:
                target_blocks += 1
            continue
        if len(parts) == 3 and parts[0] == "topic":
            if active_user != TARGET_USERNAME:
                continue
            access, topic = parts[1], parts[2]
            if not topic or "+" in topic or "#" in topic:
                raise ObserverFailure("boundary")
            if access == "read":
                reads.append(topic)
            elif access == "write":
                writes.append(topic)
            else:
                raise ObserverFailure("boundary")
            continue
        if active_user == TARGET_USERNAME:
            raise ObserverFailure("boundary")

    if (
        target_blocks != 1
        or len(reads) != EXPECTED_READS
        or len(writes) != EXPECTED_WRITES
        or len(set(reads)) != EXPECTED_READS
        or len(set(writes)) != EXPECTED_WRITES
        or set(reads) & set(writes)
    ):
        raise ObserverFailure("boundary")
    return tuple(reads), tuple(writes)


def _load_observer_credential() -> tuple[str, bytes]:
    raw = _require_root_only_regular(ROLLBACK_PATH)
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"))
        if value.get("schema") != ROLLBACK_SCHEMA:
            raise ObserverFailure("boundary")
        logins = value["options"]["logins"]
        if type(logins) is not list or len(logins) != 1:
            raise ObserverFailure("boundary")
        entry = logins[0]
        username = entry["username"]
        password = entry["password"]
        if (
            type(username) is not str
            or not username
            or username == TARGET_USERNAME
            or type(password) is not str
            or not password
            or entry.get("password_pre_hashed", False) is not False
        ):
            raise ObserverFailure("boundary")
        encoded = password.encode("utf-8", errors="strict")
        if b"\x00" in encoded or b"\r" in encoded or b"\n" in encoded:
            raise ObserverFailure("boundary")
        return username, encoded
    except (KeyError, TypeError, ValueError, UnicodeError) as error:
        raise ObserverFailure("boundary") from error


def _encode_vbi(value: int) -> bytes:
    if type(value) is not int or not 0 <= value <= 268435455:
        raise ObserverFailure("boundary")
    result = bytearray()
    while True:
        byte = value % 128
        value //= 128
        if value:
            byte |= 0x80
        result.append(byte)
        if not value:
            return bytes(result)


def _decode_vbi(raw: bytes, offset: int = 0) -> tuple[int, int]:
    multiplier = 1
    value = 0
    for index in range(4):
        position = offset + index
        if position >= len(raw):
            raise ObserverFailure("broker")
        byte = raw[position]
        value += (byte & 0x7F) * multiplier
        if not byte & 0x80:
            return value, position + 1
        multiplier *= 128
    raise ObserverFailure("broker")


def _utf8(value: str) -> bytes:
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise ObserverFailure("boundary") from error
    if not encoded or len(encoded) > 65535:
        raise ObserverFailure("boundary")
    return len(encoded).to_bytes(2, "big") + encoded


def _binary(value: bytes) -> bytes:
    if not value or len(value) > 65535:
        raise ObserverFailure("boundary")
    return len(value).to_bytes(2, "big") + value


def _packet(first: int, body: bytes) -> bytes:
    result = bytes([first]) + _encode_vbi(len(body)) + body
    if len(result) > MAX_PACKET_BYTES:
        raise ObserverFailure("boundary")
    return result


def _build_connect(client_id: str, username: str, password: bytes) -> bytes:
    flags = 0x80 | 0x40 | 0x02
    properties = b"\x11\x00\x00\x00\x00"
    variable = (
        _utf8("MQTT")
        + b"\x05"
        + bytes([flags])
        + KEEPALIVE_SECONDS.to_bytes(2, "big")
        + _encode_vbi(len(properties))
        + properties
    )
    payload = _utf8(client_id) + _utf8(username) + _binary(password)
    return _packet(0x10, variable + payload)


def _build_subscribe(packet_id: int, topics: tuple[str, ...]) -> bytes:
    if not 1 <= packet_id <= 65535:
        raise ObserverFailure("boundary")
    # QoS 1, No Local, and Retain As Published. No Local prevents
    # self-delivery; Retain As Published preserves retained evidence.
    payload = b"".join(_utf8(topic) + b"\x0d" for topic in topics)
    return _packet(0x82, packet_id.to_bytes(2, "big") + b"\x00" + payload)


def _build_publish(topic: str, payload: bytes) -> bytes:
    # QoS 0, RETAIN false, MQTT 5 property length zero.
    return _packet(0x30, _utf8(topic) + b"\x00" + payload)


def _read_exact(
    connection: socket.socket,
    count: int,
    deadline: float,
    *,
    initial: bool = False,
) -> bytes | None:
    result = bytearray()
    while len(result) < count:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            if initial and not result:
                return None
            raise ObserverFailure("broker")
        try:
            connection.settimeout(remaining)
            block = connection.recv(count - len(result))
        except socket.timeout as error:
            if initial and not result:
                return None
            raise ObserverFailure("broker") from error
        except OSError as error:
            raise ObserverFailure("broker") from error
        if not block:
            raise ObserverFailure("broker")
        result.extend(block)
    return bytes(result)


def _read_packet(
    connection: socket.socket, timeout_seconds: float
) -> tuple[int, bytes] | None:
    deadline = time.monotonic() + timeout_seconds
    first_raw = _read_exact(connection, 1, deadline, initial=True)
    if first_raw is None:
        return None
    remaining = 0
    multiplier = 1
    for _index in range(4):
        encoded = _read_exact(connection, 1, deadline)
        assert encoded is not None
        byte = encoded[0]
        remaining += (byte & 0x7F) * multiplier
        if not byte & 0x80:
            break
        multiplier *= 128
    else:
        raise ObserverFailure("broker")
    if remaining > MAX_PACKET_BYTES:
        raise ObserverFailure("broker")
    body = _read_exact(connection, remaining, deadline)
    assert body is not None
    return first_raw[0], body


def _parse_publish(first: int, body: bytes) -> tuple[str, bytes, bool, int | None]:
    qos = (first >> 1) & 0x03
    if qos == 0x03 or len(body) < 3:
        raise ObserverFailure("broker")
    topic_length = int.from_bytes(body[:2], "big")
    offset = 2
    if topic_length == 0 or offset + topic_length > len(body):
        raise ObserverFailure("broker")
    try:
        topic = body[offset : offset + topic_length].decode(
            "utf-8", errors="strict"
        )
    except UnicodeError as error:
        raise ObserverFailure("broker") from error
    offset += topic_length
    packet_id = None
    if qos:
        if offset + 2 > len(body):
            raise ObserverFailure("broker")
        packet_id = int.from_bytes(body[offset : offset + 2], "big")
        if packet_id == 0:
            raise ObserverFailure("broker")
        offset += 2
    property_length, offset = _decode_vbi(body, offset)
    if offset + property_length > len(body):
        raise ObserverFailure("broker")
    payload = body[offset + property_length :]
    return topic, payload, bool(first & 0x01), packet_id


class MqttClient:
    def __init__(self, username: str, password: bytes) -> None:
        self._username = username
        self._password = password
        self._connection: socket.socket | None = None
        self._last_ping = time.monotonic()

    def connect(self) -> None:
        try:
            connection = socket.create_connection(
                (BROKER_HOST, BROKER_PORT), timeout=10.0
            )
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            self._connection = connection
            self._send(
                _build_connect(
                    "ha-acl-observer-" + secrets.token_hex(8),
                    self._username,
                    self._password,
                )
            )
            packet = _read_packet(connection, 10.0)
            if packet is None:
                raise ObserverFailure("broker")
            first, body = packet
            if first >> 4 != 2 or len(body) < 3 or body[1] != 0:
                raise ObserverFailure("broker")
            property_length, offset = _decode_vbi(body, 2)
            if offset + property_length != len(body):
                raise ObserverFailure("broker")
        except ObserverFailure:
            self.abort()
            raise
        except OSError as error:
            self.abort()
            raise ObserverFailure("broker") from error

    def subscribe(self, topics: tuple[str, ...]) -> None:
        if self._connection is None:
            raise ObserverFailure("boundary")
        self._send(_build_subscribe(1, topics))
        packet = _read_packet(self._connection, 10.0)
        if packet is None:
            raise ObserverFailure("broker")
        first, body = packet
        if first >> 4 != 9 or len(body) < 4:
            raise ObserverFailure("broker")
        if int.from_bytes(body[:2], "big") != 1:
            raise ObserverFailure("broker")
        property_length, offset = _decode_vbi(body, 2)
        offset += property_length
        if offset > len(body):
            raise ObserverFailure("broker")
        reasons = body[offset:]
        if len(reasons) != len(topics) or any(reason >= 0x80 for reason in reasons):
            raise ObserverFailure("broker")

    def publish(self, topic: str, payload: bytes) -> None:
        self._send(_build_publish(topic, payload))

    def receive(self, timeout_seconds: float) -> tuple[str, bytes, bool] | None:
        if self._connection is None:
            raise ObserverFailure("boundary")
        deadline = time.monotonic() + timeout_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            packet = _read_packet(self._connection, remaining)
            if packet is None:
                return None
            first, body = packet
            packet_type = first >> 4
            if packet_type == 3:
                topic, payload, retain, packet_id = _parse_publish(first, body)
                if packet_id is not None:
                    self._send(_packet(0x40, packet_id.to_bytes(2, "big")))
                return topic, payload, retain
            if packet_type == 13:
                continue
            if packet_type == 14:
                raise ObserverFailure("broker")
            raise ObserverFailure("broker")

    def keepalive(self) -> None:
        now = time.monotonic()
        if now - self._last_ping >= 25.0:
            self._send(b"\xc0\x00")
            self._last_ping = now

    def disconnect(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is None:
            return
        try:
            connection.settimeout(HANDOFF_SECONDS)
            connection.sendall(b"\xe0\x00")
        except (OSError, socket.timeout):
            pass
        finally:
            try:
                connection.close()
            except OSError:
                pass

    def abort(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass

    def _send(self, packet: bytes) -> None:
        if self._connection is None:
            raise ObserverFailure("boundary")
        try:
            self._connection.settimeout(HANDOFF_SECONDS)
            self._connection.sendall(packet)
        except (OSError, socket.timeout) as error:
            self.abort()
            raise ObserverFailure("broker") from error


class P3Acl2Protocol:
    """Pure protocol state machine with bounded, identity-free evidence."""

    __slots__ = (
        "disposition",
        "read_topics",
        "write_topics",
        "_read_index",
        "_write_index",
        "_seen_reads",
        "_seen_writes",
        "_nonce",
        "_inbound_finished",
        "_run_started",
    )

    def __init__(
        self,
        disposition: ObserverDisposition,
        read_topics: tuple[str, ...],
        write_topics: tuple[str, ...],
    ) -> None:
        if (
            len(read_topics) != EXPECTED_READS
            or len(write_topics) != EXPECTED_WRITES
            or len(set(read_topics)) != EXPECTED_READS
            or len(set(write_topics)) != EXPECTED_WRITES
            or set(read_topics) & set(write_topics)
            or max(DISCOVERY_WRITE_INDICES) >= len(write_topics)
            or BARRIER_WRITE_INDEX in DISCOVERY_WRITE_INDICES
        ):
            raise ObserverFailure("boundary")
        self.disposition = disposition
        self.read_topics = read_topics
        self.write_topics = write_topics
        self._read_index = {
            topic: index for index, topic in enumerate(read_topics)
        }
        self._write_index = {
            topic: index for index, topic in enumerate(write_topics)
        }
        self._seen_reads: set[str] = set()
        self._seen_writes: set[str] = set()
        self._nonce: str | None = None
        self._inbound_finished = False
        self._run_started = False

    def _learn_nonce(self, raw_nonce: bytes) -> bool:
        try:
            candidate = raw_nonce.decode("ascii", errors="strict")
        except UnicodeError:
            self.disposition.fail("malformed")
            return False
        if self._nonce is None:
            self._nonce = candidate
            self.disposition.nonce_learned = True
            return True
        if self._nonce != candidate:
            self.disposition.fail("malformed")
            return False
        return True

    def observe(self, publication: tuple[str, bytes, bool]) -> bool:
        """Record one delivery; return true for a first barrier-topic arrival."""

        topic, payload, retain = publication
        if topic in self._read_index or topic in self._write_index:
            self._run_started = True

        if retain:
            self.disposition.retained_delivered = min(
                27, self.disposition.retained_delivered + 1
            )
            self.disposition.fail("retained")

        if topic in self._read_index:
            if topic in self._seen_reads:
                self.disposition.fail("duplicate")
            else:
                self._seen_reads.add(topic)
                self.disposition.denied_write_delivered = len(
                    self._seen_reads
                )
                self.disposition.fail("unexpected")
            return False

        if topic not in self._write_index:
            self.disposition.fail("unexpected")
            return False

        index = self._write_index[topic]
        barrier_arrival = index == BARRIER_WRITE_INDEX
        if topic in self._seen_writes:
            self.disposition.fail("duplicate")
            return barrier_arrival

        self._seen_writes.add(topic)
        self.disposition.allowed_write_delivered = len(self._seen_writes)

        if barrier_arrival:
            match = BARRIER_RE.fullmatch(payload)
            if match is None:
                self.disposition.fail("malformed")
                return True
            nonce_ok = self._learn_nonce(match.group(1))
            if nonce_ok:
                self.disposition.write_barrier_delivered = True
            return True

        if self.disposition.write_barrier_delivered:
            self.disposition.fail("ordering")

        if index in DISCOVERY_WRITE_INDICES:
            if payload == b"":
                self.disposition.empty_discovery_delivered += 1
            else:
                self.disposition.fail("malformed")
            return False

        match = WRITE_RE.fullmatch(payload)
        if match is None or int(match.group(2)) != index:
            self.disposition.fail("malformed")
            return False
        self._learn_nonce(match.group(1))
        return False

    @property
    def run_started(self) -> bool:
        return self._run_started

    def finish_inbound(
        self,
        *,
        timed_out: bool,
        active_run: bool = False,
    ) -> None:
        self._inbound_finished = True
        if timed_out:
            if not self.disposition.failed:
                if active_run and not self.disposition.write_barrier_delivered:
                    self.disposition.fail("missing")
                else:
                    self.disposition.fail("timeout")
            return
        if not self.disposition.write_barrier_delivered:
            if not self.disposition.failed:
                self.disposition.fail("missing")
            return
        if (
            self.disposition.allowed_write_delivered != EXPECTED_WRITES
            or self.disposition.empty_discovery_delivered
            != EXPECTED_EMPTY_WRITES
            or not self.disposition.nonce_learned
        ) and not self.disposition.failed:
            self.disposition.fail("missing")

    @property
    def can_publish_responses(self) -> bool:
        return (
            self._inbound_finished
            and not self.disposition.failed
            and self.disposition.nonce_learned
            and self.disposition.write_barrier_delivered
            and self.disposition.allowed_write_delivered == EXPECTED_WRITES
            and self.disposition.denied_write_delivered == 0
            and self.disposition.retained_delivered == 0
            and self.disposition.empty_discovery_delivered
            == EXPECTED_EMPTY_WRITES
        )

    def reversed_payload(self, index: int) -> bytes:
        if not self.can_publish_responses or self._nonce is None:
            raise ObserverFailure("boundary")
        if not 0 <= index < EXPECTED_WRITES:
            raise ObserverFailure("boundary")
        if index in DISCOVERY_WRITE_INDICES:
            return b""
        return (
            PROTOCOL
            + b":"
            + self._nonce.encode("ascii")
            + b":W:"
            + f"{index:02d}".encode("ascii")
        )

    def allowed_read_payload(self, index: int) -> bytes:
        if not self.can_publish_responses or self._nonce is None:
            raise ObserverFailure("boundary")
        if not 0 <= index < EXPECTED_READS:
            raise ObserverFailure("boundary")
        payload = (
            PROTOCOL
            + b":"
            + self._nonce.encode("ascii")
            + b":R:"
            + f"{index:02d}".encode("ascii")
        )
        if index == 3:
            payload += b":W23-X04-R0"
        return payload

    def record_reversed_publish(self, index: int) -> None:
        if index != self.disposition.reversed_published:
            raise ObserverFailure("ordering")
        self.disposition.reversed_published += 1

    def record_allowed_read_publish(self, index: int) -> None:
        if (
            self.disposition.reversed_published != EXPECTED_WRITES
            or index != self.disposition.allowed_read_published
        ):
            raise ObserverFailure("ordering")
        self.disposition.allowed_read_published += 1

    def finish_success(self) -> None:
        self.disposition.succeed()


def _collect_inbound(
    client: MqttClient,
    protocol: P3Acl2Protocol,
    *,
    monotonic=time.monotonic,
    arming_timeout: float = ARMING_TIMEOUT_SECONDS,
    active_timeout: float = ACTIVE_RUN_TIMEOUT_SECONDS,
    quiet_seconds: float = DENIED_QUIET_SECONDS,
) -> None:
    if (
        not 0 < active_timeout < 30.0
        or arming_timeout <= active_timeout
        or quiet_seconds <= 0
    ):
        raise ObserverFailure("boundary")
    arming_deadline = monotonic() + arming_timeout
    active_deadline = None
    quiet_deadline = None
    while True:
        now = monotonic()
        run_deadline = (
            active_deadline
            if active_deadline is not None
            else arming_deadline
        )
        deadline = run_deadline
        quiet_wins = False
        if quiet_deadline is not None and quiet_deadline <= deadline:
            deadline = quiet_deadline
            quiet_wins = True
        remaining = deadline - now
        if remaining <= 0:
            protocol.finish_inbound(
                timed_out=not quiet_wins,
                active_run=active_deadline is not None,
            )
            return

        publication = client.receive(min(5.0, remaining))
        if publication is None:
            client.keepalive()
            continue
        barrier_arrival = protocol.observe(publication)
        if protocol.run_started and active_deadline is None:
            active_deadline = monotonic() + active_timeout
        if barrier_arrival and quiet_deadline is None:
            quiet_deadline = monotonic() + quiet_seconds


def _collect_post_response(
    client: MqttClient,
    protocol: P3Acl2Protocol,
    seconds: float,
    *,
    monotonic=time.monotonic,
) -> None:
    deadline = monotonic() + seconds
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            return
        publication = client.receive(remaining)
        if publication is None:
            return
        protocol.observe(publication)


def _send_responses(
    client: MqttClient,
    protocol: P3Acl2Protocol,
) -> None:
    if not protocol.can_publish_responses:
        raise ObserverFailure("boundary")
    for index, topic in enumerate(protocol.write_topics):
        client.publish(topic, protocol.reversed_payload(index))
        protocol.record_reversed_publish(index)
    for index, topic in enumerate(protocol.read_topics):
        client.publish(topic, protocol.allowed_read_payload(index))
        protocol.record_allowed_read_publish(index)


def _fresh_retained_audit(
    username: str,
    password: bytes,
    topics: tuple[str, ...],
    protocol: P3Acl2Protocol,
) -> None:
    audit = MqttClient(username, password)
    try:
        audit.connect()
        audit.subscribe(topics)
        deadline = time.monotonic() + RETAINED_AUDIT_SECONDS
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            publication = audit.receive(remaining)
            if publication is None:
                return
            protocol.observe(publication)
    finally:
        audit.disconnect()


def _run_observer_session(disposition: ObserverDisposition) -> None:
    client = None
    try:
        read_topics, write_topics = _load_inventory()
        username, password = _load_observer_credential()
        topics = read_topics + write_topics
        protocol = P3Acl2Protocol(
            disposition,
            read_topics,
            write_topics,
        )
        client = MqttClient(username, password)
        client.connect()
        client.subscribe(topics)
        _collect_inbound(client, protocol)
        if protocol.can_publish_responses:
            _send_responses(client, protocol)
            _collect_post_response(
                client,
                protocol,
                POST_RESPONSE_QUIET_SECONDS,
            )
        client.disconnect()
        client = None
        if not disposition.failed:
            _fresh_retained_audit(
                username,
                password,
                topics,
                protocol,
            )
        protocol.finish_success()
    finally:
        if client is not None:
            client.abort()


def _self_test() -> None:
    for value in (0, 1, 127, 128, 16383, 16384, 268435455):
        encoded = _encode_vbi(value)
        decoded, offset = _decode_vbi(encoded)
        if decoded != value or offset != len(encoded):
            raise ObserverFailure("boundary")
    sample = _build_publish("self/test", b"payload")
    remaining, body_offset = _decode_vbi(sample, 1)
    first = sample[0]
    body = sample[body_offset:]
    if remaining != len(body):
        raise ObserverFailure("boundary")
    topic, payload, retain, packet_id = _parse_publish(first, body)
    if (
        topic != "self/test"
        or payload != b"payload"
        or retain
        or packet_id is not None
    ):
        raise ObserverFailure("boundary")
    reads, writes = _load_inventory()
    state = ObserverDisposition()
    protocol = P3Acl2Protocol(state, reads, writes)
    if (
        len(reads) != EXPECTED_READS
        or len(writes) != EXPECTED_WRITES
        or protocol.write_topics[BARRIER_WRITE_INDEX] != writes[0]
        or DISCOVERY_WRITE_INDICES != frozenset(range(15, 23))
    ):
        raise ObserverFailure("boundary")


def _emit_disposition(disposition: ObserverDisposition) -> None:
    for line in disposition.lines():
        print(line)


def main(
    argv: list[str],
    *,
    disposition_path: pathlib.Path | None = None,
) -> int:
    if argv == [sys.argv[0], SELF_TEST_TOKEN]:
        os.umask(0o077)
        try:
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            _self_test()
            print("HA_MQTT_ACL_OBSERVER_SELF_TEST=pass")
            return 0
        except (OSError, ValueError, ObserverFailure):
            print("HA_MQTT_ACL_OBSERVER_SELF_TEST=failed")
            return 1

    # Reject an invalid live token before persistence, input loading, or
    # construction of any MQTT object.
    if argv != [sys.argv[0], EXECUTE_TOKEN]:
        return 64

    os.umask(0o077)
    disposition = ObserverDisposition()
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if resource.getrlimit(resource.RLIMIT_CORE) != (0, 0):
            raise ObserverFailure("boundary")
        if os.geteuid() != 0:
            raise ObserverFailure("boundary")
    except (OSError, ValueError, ObserverFailure):
        disposition.force_boundary()
        _emit_disposition(disposition)
        return 1

    path = DISPOSITION_PATH if disposition_path is None else disposition_path
    try:
        # Replace stale evidence before any ACL, credential, or network read.
        _atomic_retain_disposition(disposition, path)
    except ObserverFailure:
        disposition.force_boundary()
        _emit_disposition(disposition)
        return 1

    try:
        _run_observer_session(disposition)
    except ObserverFailure as error:
        disposition.fail(error.reason)
    except BaseException:
        disposition.fail("boundary")

    try:
        _atomic_retain_disposition(disposition, path)
    except ObserverFailure:
        # The already-persisted pre-arm boundary remains fail-closed.
        disposition.force_boundary()
    _emit_disposition(disposition)
    return 0 if disposition.status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
