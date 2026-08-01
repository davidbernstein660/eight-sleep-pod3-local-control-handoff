#!/usr/bin/env python3
"""Run the production MQTT control transport against an ephemeral Mosquitto.

This is an explicit integration runner rather than a test-discovery module
because the repository does not require a broker package on every host.
It uses only synthetic credentials and a temporary broker configuration.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pod3_frank_mqtt_contract as contract  # noqa: E402
import pod3_mqtt5_control as mqtt  # noqa: E402
import pod3_mqtt5_control_transport as transport  # noqa: E402


NODE_ID = "pod3_local"
USERNAME = "pod3-integration"
PASSWORD = b"synthetic-mosquitto-password-20260801"


def _private_ipv4(value: str) -> str:
    address = ipaddress.ip_address(value)
    rfc1918 = (
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
    )
    if address.version != 4 or not any(address in item for item in rfc1918):
        raise argparse.ArgumentTypeError(
            "broker IPv4 must be non-loopback RFC1918"
        )
    return str(address)


def _write_runtime_files(
    directory: pathlib.Path,
    broker_ipv4: str,
    passwd_tool: pathlib.Path,
) -> pathlib.Path:
    password_file = directory / "passwd"
    subprocess.run(
        [
            str(passwd_tool),
            "-c",
            "-b",
            str(password_file),
            USERNAME,
            PASSWORD.decode("ascii"),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    acl_file = directory / "acl"
    acl_file.write_text(
        "\n".join(
            (
                "user {}".format(USERNAME),
                "topic readwrite eight_sleep/pod3_local/#",
                "topic readwrite homeassistant/#",
                "",
            )
        ),
        encoding="ascii",
    )
    config = directory / "mosquitto.conf"
    config.write_text(
        "\n".join(
            (
                "per_listener_settings true",
                "listener 1883 {}".format(broker_ipv4),
                "allow_anonymous false",
                "password_file {}".format(password_file),
                "acl_file {}".format(acl_file),
                "persistence false",
                "log_dest none",
                "",
            )
        ),
        encoding="ascii",
    )
    return config


def _wait_for_broker(broker_ipv4: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("ephemeral Mosquitto exited during startup")
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(0.1)
        try:
            connection.connect((broker_ipv4, 1883))
            return
        except OSError:
            time.sleep(0.025)
        finally:
            connection.close()
    raise RuntimeError("ephemeral Mosquitto did not become ready")


def _connect(
    broker_ipv4: str,
    client_id: str,
    *,
    password: bytes = PASSWORD,
    will_topic: str = "eight_sleep/pod3_local/v1/control/availability",
) -> transport.ControlMqttClient:
    client = transport.ControlMqttClient()
    client.connect(
        broker_ipv4,
        1883,
        client_id,
        USERNAME,
        password,
        will_topic,
    )
    return client


def _receive(client: transport.ControlMqttClient) -> bytes:
    packet = client.receive(2.0)
    if packet is None:
        raise AssertionError("broker did not deliver the expected packet")
    return packet


def _parse_unbounded_publish(
    raw: bytes,
) -> tuple[str, bytes, bool, int, int | None]:
    packet_type, flags, body = mqtt.base.split_complete_packet(raw)
    if packet_type != mqtt.PACKET_TYPE_PUBLISH:
        raise AssertionError("expected broker PUBLISH")
    qos = (flags >> 1) & 0x03
    topic_length = int.from_bytes(body[:2], "big")
    topic_end = 2 + topic_length
    topic = body[2:topic_end].decode("utf-8", errors="strict")
    offset = topic_end
    packet_identifier = None
    if qos == 1:
        packet_identifier = int.from_bytes(body[offset:offset + 2], "big")
        offset += 2
    property_length, property_offset = mqtt.base.decode_variable_byte_integer(
        body,
        offset,
    )
    payload_offset = property_offset + property_length
    if payload_offset > len(body):
        raise AssertionError("broker PUBLISH properties are truncated")
    return (
        topic,
        body[payload_offset:],
        bool(flags & 0x01),
        qos,
        packet_identifier,
    )


def _ack_if_needed(
    client: transport.ControlMqttClient,
    qos: int,
    packet_identifier: int | None,
) -> None:
    if qos == 1:
        if packet_identifier is None:
            raise AssertionError("QoS-1 broker PUBLISH has no identifier")
        client.acknowledge(packet_identifier)


def _run_interop(broker_ipv4: str) -> None:
    topics = contract.topic_map(NODE_ID)
    discovery = contract.discovery_messages(NODE_ID)

    try:
        rejected = _connect(
            broker_ipv4,
            "pod3-integration-wrong-password",
            password=b"wrong-synthetic-password",
        )
    except transport.MqttControlProtocolError:
        pass
    else:
        rejected.abort()
        raise AssertionError("Mosquitto accepted the wrong password")

    adapter = _connect(broker_ipv4, "pod3-integration-adapter")
    publisher = _connect(
        broker_ipv4,
        "pod3-integration-publisher",
        will_topic="eight_sleep/pod3_local/v1/integration/publisher-will",
    )
    observer = _connect(
        broker_ipv4,
        "pod3-integration-observer",
        will_topic="eight_sleep/pod3_local/v1/integration/observer-will",
    )
    try:
        for discovery_topic, discovery_payload in discovery:
            adapter.publish_retained(discovery_topic, discovery_payload)
        adapter.subscribe(tuple(sorted(contract.command_topics(NODE_ID))))

        # A retained command must remain visibly retained even on its first
        # live delivery, otherwise the application cannot reject it.
        publisher.publish_retained(
            topics["left_command_temperature"],
            b"80",
        )
        retained_command = mqtt.parse_inbound_publish(_receive(adapter))
        if not retained_command.retain:
            raise AssertionError(
                "broker cleared RETAIN on live retained-command delivery"
            )
        _ack_if_needed(
            adapter,
            retained_command.qos,
            retained_command.packet_identifier,
        )

        replay_adapter = _connect(
            broker_ipv4,
            "pod3-integration-replay-adapter",
        )
        try:
            replay_adapter.subscribe(
                tuple(sorted(contract.command_topics(NODE_ID)))
            )
            retained_replay = mqtt.parse_inbound_publish(
                _receive(replay_adapter)
            )
            if (
                not retained_replay.retain
                or retained_replay.topic
                != topics["left_command_temperature"]
                or retained_replay.payload != b"80"
            ):
                raise AssertionError(
                    "retained command replay did not stay rejectable"
                )
            _ack_if_needed(
                replay_adapter,
                retained_replay.qos,
                retained_replay.packet_identifier,
            )
        finally:
            replay_adapter.graceful_disconnect()

        publisher.publish_state(
            topics["right_command_temperature"],
            b"79",
        )
        command = mqtt.parse_inbound_publish(_receive(adapter))
        if command.retain or command.payload != b"79":
            raise AssertionError("fresh non-retained command changed in transit")
        _ack_if_needed(adapter, command.qos, command.packet_identifier)

        adapter.send_ping()
        mqtt.parse_pingresp(_receive(adapter))

        observer.subscribe(tuple(topic for topic, _payload in discovery))
        replayed_discovery = {}
        for _topic, _payload in discovery:
            replay = _parse_unbounded_publish(_receive(observer))
            if not replay[2]:
                raise AssertionError("discovery replay lost RETAIN")
            if replay[0] in replayed_discovery:
                raise AssertionError("discovery replay duplicated a topic")
            replayed_discovery[replay[0]] = replay[1]
            _ack_if_needed(observer, replay[3], replay[4])
        if replayed_discovery != dict(discovery):
            raise AssertionError(
                "eight retained discovery documents did not reconcile"
            )

        observer.subscribe((topics["availability"],))
        will_client = _connect(
            broker_ipv4,
            "pod3-integration-will",
            will_topic=topics["availability"],
        )
        will_client.abort()
        will = _parse_unbounded_publish(_receive(observer))
        if will[:3] != (topics["availability"], b"offline", True):
            raise AssertionError("retained availability Will did not reconcile")
        _ack_if_needed(observer, will[3], will[4])
    finally:
        observer.graceful_disconnect()
        publisher.graceful_disconnect()
        adapter.graceful_disconnect()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--broker", required=True, type=pathlib.Path)
    parser.add_argument("--passwd-tool", required=True, type=pathlib.Path)
    parser.add_argument("--broker-ipv4", required=True, type=_private_ipv4)
    arguments = parser.parse_args()
    for path in (arguments.broker, arguments.passwd_tool):
        if not path.is_file() or not os.access(path, os.X_OK):
            parser.error("{} is not an executable file".format(path))

    with tempfile.TemporaryDirectory(
        prefix="pod3-mosquitto-integration-"
    ) as runtime:
        runtime_path = pathlib.Path(runtime)
        config = _write_runtime_files(
            runtime_path,
            arguments.broker_ipv4,
            arguments.passwd_tool,
        )
        broker = subprocess.Popen(
            [str(arguments.broker), "-c", str(config)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            _wait_for_broker(arguments.broker_ipv4, broker)
            _run_interop(arguments.broker_ipv4)
        finally:
            broker.terminate()
            try:
                broker.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                broker.kill()
                broker.wait(timeout=3.0)

    print("MOSQUITTO_AUTH=pass")
    print("MOSQUITTO_RETAINED_COMMAND=pass")
    print("MOSQUITTO_DISCOVERY_REPLAY=pass")
    print("MOSQUITTO_KEEPALIVE=pass")
    print("MOSQUITTO_RETAINED_WILL=pass")
    print("MOSQUITTO_INTEROP_STATUS=pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
