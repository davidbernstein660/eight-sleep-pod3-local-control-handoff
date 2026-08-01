#!/usr/bin/env python3
"""Prove the deployed MQTT identity can authenticate and exchange keepalive.

The probe runs as the exact unprivileged ``eight-local-mqtt`` account, loads
the same protected deployment files as the service, connects through the
production MQTT 5 transport, requires one PINGRESP, and disconnects
gracefully.  It publishes no application message and emits no endpoint,
credential, broker text, or device identity.
"""

from __future__ import annotations

import sys

from pod3_frank_mqtt_platform import (
    FrankMqttPlatformError,
    load_deployment_config,
    require_running_service_identity,
)
from pod3_mqtt5_control import MqttControlCodecError, parse_pingresp
from pod3_mqtt5_control_transport import (
    ControlMqttClient,
    MqttControlTransportError,
)


def _run_probe(
    client: ControlMqttClient,
    *,
    broker_host: str,
    broker_port: int,
    username: str,
    password: bytes,
    node_id: str,
) -> None:
    client.connect(
        broker_host,
        broker_port,
        "eight_local_{}_commission_probe".format(node_id),
        username,
        password,
        "eight_sleep/{}/v1/control/availability".format(node_id),
    )
    client.send_ping()
    response = client.receive(3.5)
    if response is None:
        raise MqttControlTransportError("broker PINGRESP timed out")
    parse_pingresp(response)
    client.graceful_disconnect()


def main() -> int:
    if len(sys.argv) != 1:
        print("FRANK_MQTT_PROBE_STATUS=failed")
        print("FRANK_MQTT_PROBE_REASON=arguments")
        return 64
    client = ControlMqttClient()
    try:
        _uid, gid = require_running_service_identity()
        config = load_deployment_config(expected_gid=gid)
        _run_probe(
            client,
            broker_host=config.broker_host,
            broker_port=config.broker_port,
            username=config.username,
            password=config.password,
            node_id=config.node_id,
        )
    except FrankMqttPlatformError:
        client.abort()
        print("FRANK_MQTT_PROBE_STATUS=failed")
        print("FRANK_MQTT_PROBE_REASON=platform")
        return 1
    except (MqttControlTransportError, MqttControlCodecError):
        client.abort()
        print("FRANK_MQTT_PROBE_STATUS=failed")
        print("FRANK_MQTT_PROBE_REASON=broker")
        return 1
    except BaseException:
        client.abort()
        print("FRANK_MQTT_PROBE_STATUS=failed")
        print("FRANK_MQTT_PROBE_REASON=boundary")
        return 1

    print("FRANK_MQTT_PROBE_AUTH=pass")
    print("FRANK_MQTT_PROBE_KEEPALIVE=pass")
    print("FRANK_MQTT_PROBE_PUBLISH=none")
    print("FRANK_MQTT_PROBE_STATUS=pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
