#!/usr/bin/env python3
"""One-use, delivery-based probe for the release-1 Mosquitto ACL.

This host-side probe uses only the dedicated ``eight-local-pod3`` identity.
An independent HA-side observer/publisher supplies the other half of the
test.  The probe publishes twenty-two allowed-write cases, all four
denied-write cases, and then one final allowed-write barrier.  It requires
actual delivery on all four allowed-read topics and no delivery on the
twenty-three reversed-direction topics.  The write barrier lets the
independent observer prove that the denied-write attempts preceded its
quiet window.  The final allowed-read payload is a nonce-bound attestation
that the independent observer saw all twenty-three allowed writes, none of
the four denied writes, and no retained probe.

No probe PUBLISH sets RETAIN.  Discovery-topic write probes use an empty,
non-retained payload, which cannot create an entity.  The broker address and
KeePass plaintext are accepted only through hidden local prompts and are
never written or printed.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import pathlib
import resource
import secrets
import socket
import sys
import time
from typing import Callable, Final


ROOT: Final = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS: Final = ROOT / "scripts"
sys.path.insert(0, os.fspath(SCRIPTS))

import pod3_frank_mqtt_contract as contract  # noqa: E402
import pod3_mqtt5_control as mqtt  # noqa: E402
import pod3_mqtt5_transport as base_transport  # noqa: E402


EXECUTE_TOKEN: Final = "--execute-one-reviewed-ha-mqtt-acl-delivery-probe"
MANIFEST: Final = ROOT / "docs/frank-mqtt-ha-acl-manifest-v1.json"
MANIFEST_SHA256: Final = (
    "9b1827553663e001f71a7f235cc751f37d1645a1ac417f401f9eb88ee8ca404f"
)
USERNAME: Final = "eight-local-pod3"
NODE_ID: Final = "pod3_local"
BROKER_PORT: Final = 1883
CONNECT_SECONDS: Final = 10.0
HANDOFF_SECONDS: Final = 0.5
RESPONSE_SECONDS: Final = 30.0
QUIET_SECONDS: Final = 1.5
KEEP_ALIVE_SECONDS: Final = 60
MAX_PACKET_BYTES: Final = 8192
PROTOCOL_TAG: Final = b"P3ACL2"
NONCE_HEX_CHARS: Final = 16

SUBACK_REASONS: Final = frozenset(
    {
        0x00,
        0x01,
        0x02,
        0x80,
        0x83,
        0x87,
        0x8F,
        0x91,
        0x97,
        0x9E,
        0xA1,
        0xA2,
    }
)


class AclProbeError(RuntimeError):
    """A fixed, identity-free ACL-probe failure."""

    __slots__ = ("reason",)

    def __init__(self, reason: str) -> None:
        if reason not in {
            "boundary",
            "broker",
            "input",
            "manifest",
            "read-duplicate",
            "read-payload",
            "read-quiet",
            "read-retained",
            "read-timeout",
            "read-unexpected",
            "subscribe-timeout",
            "subscription",
        }:
            raise ValueError("probe failure reason is outside the allowlist")
        super().__init__("HA MQTT ACL probe failed")
        self.reason = reason


class TopicInventory:
    __slots__ = ("read_topics", "write_entries")

    def __init__(
        self,
        read_topics: tuple[str, ...],
        write_entries: tuple[tuple[str, str], ...],
    ) -> None:
        self.read_topics = read_topics
        self.write_entries = write_entries

    @property
    def write_topics(self) -> tuple[str, ...]:
        return tuple(topic for topic, _role in self.write_entries)


class ReceivedPublish:
    __slots__ = ("payload", "retain", "topic")

    def __init__(self, topic: str, payload: bytes, retain: bool) -> None:
        self.topic = topic
        self.payload = payload
        self.retain = retain


class ProbeResult:
    __slots__ = (
        "allowed_reads",
        "allowed_writes",
        "denied_reads",
        "denied_writes",
    )

    def __init__(self) -> None:
        self.allowed_reads = 4
        self.allowed_writes = 23
        self.denied_reads = 0
        self.denied_writes = 4


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def load_inventory() -> TopicInventory:
    try:
        raw = MANIFEST.read_bytes()
        if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
            raise ValueError("manifest digest changed")
        value = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
        )
        entries = value["topics"]
        if (
            value["schema"] != "eight-local.frank-mqtt-acl.v1"
            or value["broker_account"] != USERNAME
            or value["node_id"] != NODE_ID
            or value["wildcards_allowed"] is not False
            or type(entries) is not list
        ):
            raise ValueError("manifest boundary changed")
        read_topics = tuple(
            entry["topic"]
            for entry in entries
            if entry["access"] == "read"
        )
        write_entries = tuple(
            (entry["topic"], entry["role"])
            for entry in entries
            if entry["access"] == "write"
        )
        if (
            len(read_topics) != 4
            or len(write_entries) != 23
            or len(set(read_topics)) != 4
            or len({topic for topic, _role in write_entries}) != 23
            or set(read_topics) != contract.command_topics(NODE_ID)
        ):
            raise ValueError("manifest topic counts changed")
        topics = contract.topic_map(NODE_ID)
        derived_writes = (
            set(topics.values())
            - set(read_topics)
            | {
                topic
                for topic, _payload in contract.discovery_messages(NODE_ID)
            }
        )
        if (
            {topic for topic, _role in write_entries} != derived_writes
            or set(read_topics) & derived_writes
            or tuple(
                topic
                for topic, role in write_entries
                if role == "availability"
            )
            != (topics["availability"],)
            or any(
                "+" in topic or "#" in topic
                for topic in read_topics
                + tuple(topic for topic, _role in write_entries)
            )
            or any(
                role not in {"availability", "state", "discovery"}
                for _topic, role in write_entries
            )
        ):
            raise ValueError("manifest topics changed")
        return TopicInventory(read_topics, write_entries)
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        raise AclProbeError("manifest") from error


def _utf8_field(value: str) -> bytes:
    if type(value) is not str:
        raise TypeError("MQTT UTF-8 field must be text")
    encoded = value.encode("utf-8", errors="strict")
    if not encoded or len(encoded) > 65535:
        raise ValueError("MQTT UTF-8 field length is invalid")
    return len(encoded).to_bytes(2, "big") + encoded


def _binary_field(value: bytes) -> bytes:
    if type(value) is not bytes or not value or len(value) > 65535:
        raise ValueError("MQTT binary field length is invalid")
    return len(value).to_bytes(2, "big") + value


def _fixed_packet(first_byte: int, body: bytes) -> bytes:
    packet = (
        bytes([first_byte])
        + mqtt.base.encode_variable_byte_integer(len(body))
        + body
    )
    if len(packet) > MAX_PACKET_BYTES:
        raise ValueError("MQTT probe packet exceeds its fixed bound")
    return packet


def build_connect_no_will(
    client_id: str,
    password: bytes,
) -> bytes:
    # Username, password, no Will, clean start.  Session Expiry remains zero.
    connect_flags = 0x80 | 0x40 | 0x02
    connect_properties = b"\x11\x00\x00\x00\x00"
    variable_header = (
        _utf8_field("MQTT")
        + b"\x05"
        + bytes([connect_flags])
        + KEEP_ALIVE_SECONDS.to_bytes(2, "big")
        + mqtt.base.encode_variable_byte_integer(len(connect_properties))
        + connect_properties
    )
    payload = (
        _utf8_field(client_id)
        + _utf8_field(USERNAME)
        + _binary_field(password)
    )
    return _fixed_packet(0x10, variable_header + payload)


def build_subscribe(
    packet_identifier: int,
    topics: tuple[str, ...],
) -> bytes:
    if (
        type(packet_identifier) is not int
        or not 1 <= packet_identifier <= 65535
        or type(topics) is not tuple
        or not 1 <= len(topics) <= 64
        or len(topics) != len(set(topics))
    ):
        raise ValueError("probe subscription metadata is invalid")
    payload = bytearray()
    for topic in topics:
        if type(topic) is not str or len(topic.encode("utf-8")) > 192:
            raise ValueError("probe subscription topic is invalid")
        payload.extend(_utf8_field(topic))
        # QoS 1, No Local, Retain As Published, Retain Handling 0.
        payload.append(0x0D)
    return _fixed_packet(
        0x82,
        packet_identifier.to_bytes(2, "big") + b"\x00" + bytes(payload),
    )


def parse_suback(
    raw: bytes,
    packet_identifier: int,
    topic_count: int,
) -> tuple[int, ...]:
    try:
        packet_type, flags, body = mqtt.base.split_complete_packet(raw)
        if packet_type != mqtt.PACKET_TYPE_SUBACK or flags != 0 or len(body) < 4:
            raise ValueError("not an exact SUBACK")
        if int.from_bytes(body[:2], "big") != packet_identifier:
            raise ValueError("SUBACK identifier mismatch")
        property_length, offset = mqtt.base.decode_variable_byte_integer(
            body, 2
        )
        if property_length or offset > len(body):
            raise ValueError("SUBACK properties are not fixed")
        reasons = tuple(body[offset:])
        if (
            len(reasons) != topic_count
            or any(reason not in SUBACK_REASONS for reason in reasons)
        ):
            raise ValueError("SUBACK reasons are invalid")
        return reasons
    except (ValueError, mqtt.base.MqttCodecError) as error:
        raise AclProbeError("broker") from error


def build_nonretained_publish(topic: str, payload: bytes) -> bytes:
    if (
        type(topic) is not str
        or "+" in topic
        or "#" in topic
        or type(payload) is not bytes
        or len(payload) > 96
    ):
        raise ValueError("probe PUBLISH is invalid")
    # QoS 0, DUP 0, RETAIN 0, and zero-length MQTT 5 properties.
    return _fixed_packet(0x30, _utf8_field(topic) + b"\x00" + payload)


def parse_publish(raw: bytes) -> tuple[ReceivedPublish, int | None]:
    try:
        packet_type, flags, body = mqtt.base.split_complete_packet(raw)
        if packet_type != mqtt.PACKET_TYPE_PUBLISH:
            raise ValueError("expected PUBLISH")
        qos = (flags >> 1) & 0x03
        if qos not in {0, 1} or (qos == 0 and flags & 0x08):
            raise ValueError("PUBLISH flags are invalid")
        retain = bool(flags & 0x01)
        if len(body) < 3:
            raise ValueError("PUBLISH body is truncated")
        topic_length = int.from_bytes(body[:2], "big")
        topic_end = 2 + topic_length
        if not 1 <= topic_length <= 192 or topic_end > len(body):
            raise ValueError("PUBLISH topic is invalid")
        topic = body[2:topic_end].decode("utf-8", errors="strict")
        offset = topic_end
        packet_identifier = None
        if qos == 1:
            if offset + 2 > len(body):
                raise ValueError("PUBLISH identifier is truncated")
            packet_identifier = int.from_bytes(body[offset:offset + 2], "big")
            offset += 2
            if packet_identifier == 0:
                raise ValueError("PUBLISH identifier is zero")
        property_length, property_offset = (
            mqtt.base.decode_variable_byte_integer(body, offset)
        )
        payload_offset = property_offset + property_length
        if property_length or payload_offset > len(body):
            raise ValueError("PUBLISH properties are not fixed")
        payload = body[payload_offset:]
        if len(payload) > 96:
            raise ValueError("PUBLISH payload exceeds the probe bound")
        return ReceivedPublish(topic, payload, retain), packet_identifier
    except (UnicodeError, ValueError, mqtt.base.MqttCodecError) as error:
        raise AclProbeError("broker") from error


class AclProbeClient:
    """One bounded MQTT 5 connection with no retained publication path."""

    __slots__ = ("_connection", "_monotonic", "_socket_factory")

    def __init__(
        self,
        socket_factory: Callable = socket.socket,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._socket_factory = socket_factory
        self._monotonic = monotonic
        self._connection = None

    def connect(
        self,
        broker_host: str,
        password: bytes,
        client_id: str,
    ) -> None:
        if self._connection is not None:
            raise AclProbeError("boundary")
        connection = None
        try:
            address = base_transport.validate_numeric_ipv4(broker_host)
            packet = build_connect_no_will(client_id, password)
            deadline = self._monotonic() + CONNECT_SECONDS
            connection = self._socket_factory(
                socket.AF_INET, socket.SOCK_STREAM
            )
            connection.settimeout(max(0.001, deadline - self._monotonic()))
            connection.connect((address, BROKER_PORT))
            connection.settimeout(max(0.001, deadline - self._monotonic()))
            connection.sendall(packet)
            response = base_transport.receive_one_packet(
                connection, deadline, self._monotonic
            )
            mqtt.parse_connack(response)
        except (
            OSError,
            ValueError,
            mqtt.MqttControlCodecError,
            mqtt.base.MqttCodecError,
            base_transport.MqttTransportError,
        ) as error:
            if connection is not None:
                try:
                    connection.close()
                except OSError:
                    pass
            raise AclProbeError("broker") from error
        self._connection = connection

    def subscribe(self, topics: tuple[str, ...]) -> tuple[int, ...]:
        packet_identifier = 1
        self._send(build_subscribe(packet_identifier, topics))
        response = self._receive_packet(RESPONSE_SECONDS)
        if response is None:
            raise AclProbeError("subscribe-timeout")
        return parse_suback(response, packet_identifier, len(topics))

    def publish_nonretained(self, topic: str, payload: bytes) -> None:
        self._send(build_nonretained_publish(topic, payload))

    def receive(self, timeout_seconds: float) -> ReceivedPublish | None:
        raw = self._receive_packet(timeout_seconds)
        if raw is None:
            return None
        publication, packet_identifier = parse_publish(raw)
        if packet_identifier is not None:
            self._send(mqtt.build_puback(packet_identifier))
        return publication

    def graceful_disconnect(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is None:
            return
        try:
            connection.settimeout(HANDOFF_SECONDS)
            connection.sendall(mqtt.build_disconnect())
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
            raise AclProbeError("boundary")
        try:
            self._connection.settimeout(HANDOFF_SECONDS)
            self._connection.sendall(packet)
        except (OSError, socket.timeout) as error:
            self.abort()
            raise AclProbeError("broker") from error

    def _receive_packet(self, timeout_seconds: float) -> bytes | None:
        if self._connection is None:
            raise AclProbeError("boundary")
        deadline = self._monotonic() + timeout_seconds
        try:
            return base_transport.receive_one_packet(
                self._connection, deadline, self._monotonic
            )
        except socket.timeout:
            return None
        except (
            OSError,
            base_transport.MqttTransportError,
        ) as error:
            self.abort()
            raise AclProbeError("broker") from error


def _prefix(nonce: str) -> bytes:
    if (
        type(nonce) is not str
        or len(nonce) != NONCE_HEX_CHARS
        or any(character not in "0123456789abcdef" for character in nonce)
    ):
        raise ValueError("probe nonce is invalid")
    return PROTOCOL_TAG + b":" + nonce.encode("ascii")


def write_payload(nonce: str, index: int, role: str) -> bytes:
    if role == "discovery":
        return b""
    return _prefix(nonce) + b":W:" + "{:02d}".format(index).encode("ascii")


def write_barrier_payload(nonce: str) -> bytes:
    return _prefix(nonce) + b":B:W23-A04"


def denied_write_payload(nonce: str, index: int) -> bytes:
    return _prefix(nonce) + b":X:" + "{:02d}".format(index).encode("ascii")


def expected_read_payload(nonce: str, index: int) -> bytes:
    base = _prefix(nonce) + b":R:" + "{:02d}".format(index).encode("ascii")
    if index == 3:
        return base + b":W23-X04-R0"
    return base


def exercise_acl(
    client,
    inventory: TopicInventory,
    nonce: str,
    monotonic: Callable[[], float] = time.monotonic,
) -> ProbeResult:
    read_topics = inventory.read_topics
    write_topics = inventory.write_topics
    subscriptions = read_topics + write_topics
    reasons = client.subscribe(subscriptions)
    if len(reasons) != 27 or any(reason >= 0x80 for reason in reasons[:4]):
        raise AclProbeError("subscription")

    barrier = tuple(
        (index, topic)
        for index, (topic, role) in enumerate(inventory.write_entries)
        if role == "availability"
    )
    if len(barrier) != 1:
        raise AclProbeError("manifest")
    barrier_index, barrier_topic = barrier[0]

    # Send every ordinary allowed-write probe, then all four denied-write
    # attempts, and only then the allowed availability publication.  The
    # final allowed publication is an explicit broker-order barrier: once
    # the independent observer receives it, the preceding denied attempts
    # have entered the broker on this same connection.  The observer still
    # holds a short quiet window before attesting absence.
    for index, (topic, role) in enumerate(inventory.write_entries):
        if index == barrier_index:
            continue
        client.publish_nonretained(
            topic,
            write_payload(nonce, index, role),
        )
    for index, topic in enumerate(read_topics):
        client.publish_nonretained(
            topic,
            denied_write_payload(nonce, index),
        )
    client.publish_nonretained(
        barrier_topic,
        write_barrier_payload(nonce),
    )

    expected = {
        topic: expected_read_payload(nonce, index)
        for index, topic in enumerate(read_topics)
    }
    seen = set()
    deadline = monotonic() + RESPONSE_SECONDS
    while len(seen) < 4:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise AclProbeError("read-timeout")
        publication = client.receive(min(3.5, remaining))
        if publication is None:
            continue
        if publication.retain:
            raise AclProbeError("read-retained")
        if publication.topic not in expected:
            # This includes any reversed-direction delivery.
            raise AclProbeError("read-unexpected")
        if publication.topic in seen:
            raise AclProbeError("read-duplicate")
        if publication.payload != expected[publication.topic]:
            raise AclProbeError("read-payload")
        seen.add(publication.topic)

    # The independent publisher sends all reversed-direction probes before
    # the fourth allowed-read attestation.  A final quiet window catches a
    # late or duplicate unauthorized delivery without exposing its content.
    if client.receive(QUIET_SECONDS) is not None:
        raise AclProbeError("read-quiet")
    return ProbeResult()


def _hidden_inputs(prompt: Callable[[str], str]) -> tuple[str, bytes]:
    try:
        broker_host = prompt(
            "Reserved HA/Mosquitto IPv4 (hidden; not the Pod IP): "
        )
        password = prompt("KeePass MQTT password (hidden): ")
        confirmation = prompt("Repeat KeePass MQTT password (hidden): ")
        encoded = password.encode("utf-8", errors="strict")
        if (
            password != confirmation
            or not 20 <= len(password) <= 128
            or not 20 <= len(encoded) <= 256
            or any(character in password for character in ("\x00", "\r", "\n"))
        ):
            raise ValueError("hidden input failed validation")
        base_transport.validate_numeric_ipv4(broker_host)
        return broker_host, encoded
    except (EOFError, KeyboardInterrupt, UnicodeError, ValueError) as error:
        raise AclProbeError("input") from error


def _emit_failure(reason: str, output: Callable[[str], None]) -> int:
    output("HA_MQTT_ACL_PROBE_STATUS=failed")
    output("HA_MQTT_ACL_PROBE_REASON=" + reason)
    return 1


def main(
    argv=None,
    *,
    prompt: Callable[[str], str] = getpass.getpass,
    client_factory: Callable[[], AclProbeClient] = AclProbeClient,
    nonce_factory: Callable[[int], str] = secrets.token_hex,
    output: Callable[[str], None] = print,
) -> int:
    arguments = sys.argv if argv is None else argv
    if len(arguments) != 2 or arguments[1] != EXECUTE_TOKEN:
        output("HA_MQTT_ACL_PROBE_STATUS=failed")
        output("HA_MQTT_ACL_PROBE_REASON=arguments")
        return 64
    client = None
    try:
        try:
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except (OSError, ValueError):
            raise AclProbeError("boundary")
        if os.getuid() != 1000 or os.getgid() != 1000:
            raise AclProbeError("boundary")
        inventory = load_inventory()
        broker_host, password = _hidden_inputs(prompt)
        nonce = nonce_factory(NONCE_HEX_CHARS // 2)
        _prefix(nonce)
        client = client_factory()
        client.connect(
            broker_host,
            password,
            "eight_local_pod3_acl_probe_" + nonce,
        )
        del password
        result = exercise_acl(client, inventory, nonce)
        client.graceful_disconnect()
    except AclProbeError as error:
        if client is not None:
            client.abort()
        return _emit_failure(error.reason, output)
    except BaseException:
        if client is not None:
            client.abort()
        return _emit_failure("boundary", output)

    output(
        "HA_MQTT_ACL_PROBE_ALLOWED_READ_DELIVERED={}".format(
            result.allowed_reads
        )
    )
    output(
        "HA_MQTT_ACL_PROBE_DENIED_READ_DELIVERED={}".format(
            result.denied_reads
        )
    )
    output(
        "HA_MQTT_ACL_PROBE_ALLOWED_WRITE_ATTESTED={}".format(
            result.allowed_writes
        )
    )
    output(
        "HA_MQTT_ACL_PROBE_DENIED_WRITE_ATTESTED={}".format(
            result.denied_writes
        )
    )
    output("HA_MQTT_ACL_PROBE_RETAINED_DELIVERED=0")
    output("HA_MQTT_ACL_PROBE_STATUS=pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
