# Pod 3 Telemetry-Only MQTT Contract

## Status And Authority

```text
document_contract_version: 0.1.0-draft.2
wire_topic_generation: v1
wire_schema: pod3.telemetry.v1
mode: telemetry_only
status: proposed; unimplemented; independent review required
```

This is the proposed canonical interface contract between the owner-controlled
Pod 3 Linux bridge and Home Assistant. It becomes authoritative only after
review and merge. It does not authorize installation, Pod contact, MQTT
provisioning, UART access, or any live change.

Terminology crosswalk:

```text
Home Assistant plan: Phase 1
firmware commissioning plan: Stage 2
canonical mode name: telemetry_only
```

“Firmware side” in this exchange means the owner-controlled Linux userspace
bridge running on the Pod's i.MX8M system. It does not mean replacement
STM32 firmware. Frozen application `1.4.122` / `d5b41de` remains the
controller firmware.

Contract ownership:

- this file owns MQTT topics, payload schemas, QoS/retain behavior,
  availability, discovery, stable non-secret identifiers, reconnect
  behavior, credential-file metadata, and the telemetry-only capability
  boundary;
- the Home Assistant plan owns the broker account, secret value, Mosquitto
  ACL implementation, VLAN/firewall policy, entity presentation, dashboards,
  recorder policy, backup/restore, and HA-side troubleshooting; and
- deployment-specific values remain outside both tracked repositories.

Current repository:

```text
GitHub: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
tracked contract: docs/home-assistant-mqtt-contract.md
current local checkout: /home/ubuntu/eight-sleep-pod3-local-control-handoff
```

The repository URL and tracked relative path are durable. The local checkout
path is informational only.

## Non-Negotiable Capability Boundary

The first bridge is telemetry-only:

- Frozen UART is opened `O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC`;
- the descriptor's actual access mode is rechecked with `F_GETFL`;
- no UART write primitive, frame builder, command opcode, I2C operation,
  GPIO operation, service control, or MCU-update capability exists;
- MQTT sends no `SUBSCRIBE` packet;
- there are no command topics, command callbacks, control entities, or
  dormant command handlers;
- MQTT authorization is a dedicated publish-only identity restricted to the
  exact topics in this contract;
- no telemetry is retained or buffered for later replay; and
- no Home Assistant climate, switch, button, number, select, or service
  capable of actuation exists in `telemetry_only`.

Receiving MQTT protocol acknowledgements such as `CONNACK`, `PUBACK`, and
broker TCP responses is not an MQTT subscription. The bridge must never
request application-topic delivery.

Do not add unused actuation code “for later.” Control will use a separate
component, credential/ACL decision, capability boundary, contract revision,
and safety review.

## Hard Secret And Identity Rules

Never commit or publish:

- MQTT password, token, private key, Wi-Fi credential, or session secret;
- raw UART frames or unfiltered diagnostic text;
- MCU/Pod serial, MAC address, hardware-information payload, or vendor
  identity;
- private LAN/VLAN address, subnet, router rule, or certificate private key;
  or
- raw occupancy or biometrics data.

The MQTT `node_id`, client ID, Home Assistant device identifier, session ID,
and discovery identifiers must not derive from hardware identity, IP
address, MAC address, vendor serial, or display name.

Raw startup diagnostics are whitelisted into non-identifying event codes.
Unknown diagnostic strings are dropped and counted locally; they are never
forwarded verbatim.

## Deployment Configuration Outside Git

The future implementation must load non-secret deployment settings from:

```text
/etc/eight-local/mqtt/config.json
owner/group: root:root
mode: 0600
parent directory: /etc/eight-local/mqtt, root:root, 0700
```

Required keys:

```json
{
  "broker_host": "<configured outside Git>",
  "broker_port": 1883,
  "node_id": "<stable operator-chosen ID>",
  "display_name": "<operator-chosen HA label>",
  "discovery_prefix": "homeassistant",
  "transport": "plain"
}
```

The secret is stored separately:

```text
/etc/eight-local/mqtt/credentials.json
owner/group: root:root
mode: 0600
parent directory: /etc/eight-local/mqtt, root:root, 0700
```

Strict format:

```json
{
  "username": "<secret-bearing deployment value>",
  "password": "<secret-bearing deployment value>"
}
```

The bridge must reject:

- symlinks in either file or any parent component;
- unexpected owner/group or mode;
- unknown or duplicate JSON keys;
- empty credentials;
- malformed UTF-8/JSON;
- command-line or environment overrides; and
- a credential value printed to stdout, stderr, journal, evidence, process
  arguments, or MQTT.

Neither file exists yet. Exact creation, A/B persistence, rollback, and
provisioning remain separately reviewed implementation work.

For TLS, an optional CA path belongs in `config.json`; the CA may be public,
but its deployment path and broker hostname remain deployment configuration.

The runtime must use bounded privileged startup:

1. start with only the privilege required to validate the root-protected
   files and exact UART device;
2. read the two strict JSON files without logging their values;
3. validate the UART identity, machine mapping, and exclusive-ownership
   gates;
4. open only the exact UART descriptor as `O_RDONLY`, establish the reviewed
   termios state, and verify the actual descriptor flags and identity;
5. clear supplementary groups and permanently set GID/UID to a dedicated
   non-login service account;
6. prove the privilege cannot be regained; and
7. only then create an MQTT client, create a network socket, or connect to
   the broker.

A long-running network client must never retain UID/GID `0`. If the UART
must be reopened after privilege drop, the process exits and the reviewed
supervisor starts a new bounded initialization; it does not regain privilege
in process. A broker reconnect reuses the already-open read-only UART
descriptor and never re-enters privileged initialization. Exact
service-account IDs and privilege-drop calls remain implementation-review
details. Do not weaken UART or secret permissions globally to avoid this
boundary.

## Stable And Ephemeral Identifiers

### Stable Deployment ID

`node_id` is chosen once by the owner, stored outside Git, and validated
against:

```text
^[a-z][a-z0-9_]{0,31}$
```

Example only:

```text
pod3_local_01
```

Derived stable identifiers:

```text
MQTT client ID:              eight_sleep_<node_id>_telemetry
Home Assistant device ID:    eight_sleep_<node_id>
discovery object ID:         eight_sleep_<node_id>
```

Changing `display_name` must not change any identifier. Changing `node_id`
is an explicit identity migration, not a routine configuration edit.

`display_name` is a label only and must match:

```text
^[A-Za-z0-9][A-Za-z0-9 _-]{0,47}$
```

The implementation constructs a typed JSON object and lets the JSON
serializer escape all configured strings. It must not perform textual
replacement into serialized JSON.

### Ephemeral Session ID

At each bridge-process start, generate a fresh random 128-bit lowercase hex
`session_id` from the kernel CSPRNG. It must not be persisted or derived
from device data.

`frame_seq` is an unsigned 64-bit integer:

- starts at `0` before synchronization;
- increments once for every complete CRC-valid Frozen frame accepted after
  synchronization, including frames not exposed as HA entities;
- never decreases within one `session_id`; and
- may skip between successive publications because not every frame has an
  MQTT topic.

`mqtt_connection_seq` starts at `0` and increments on each successful broker
connection within one process session.

The tuple `(session_id, frame_seq)` distinguishes fresh wire observations
from reconnects and duplicate QoS delivery without using hardware identity.

## Topic Variables

```text
<node_id>          configured stable ID
<base>             eight_sleep/<node_id>/v1
<discovery_prefix> configured prefix; currently expected homeassistant
```

No wildcard publish is allowed. The dedicated broker identity may publish
only these exact topics after variable substitution:

| Topic | Purpose | QoS | Retain |
| --- | --- | ---: | --- |
| `<base>/availability/bridge` | MQTT client/process availability | 1 | yes |
| `<base>/availability/link` | current UART link-health gate | 1 | yes |
| `<base>/availability/temperature` | current valid-temperature gate | 1 | yes |
| `<base>/status/bridge` | bridge/session state | 1 | no |
| `<base>/status/link` | UART/parser/freshness detail | 1 | no |
| `<base>/status/application` | currently observed MCU application identity or explicit unavailable reset | 1 | yes |
| `<base>/telemetry/temperatures` | decoded temperature observation | 1 | no |
| `<base>/event/diagnostic` | whitelisted, non-identifying diagnostic event | 1 | no |
| `<discovery_prefix>/device/eight_sleep_<node_id>/config` | one HA device-discovery document | 1 | yes |

There are no other publish topics in document contract `0.1.0-draft.2`.
Pump, fan, solenoid, valve, cap-water, flow, occupancy, raw frames, and
command topics are absent until their semantics and privacy boundaries are
separately reviewed. Adding one requires a contract revision and matching
ACL change.

## Availability Semantics

Bridge-process availability, UART-link health, and temperature freshness are
deliberately separate.

### Bridge Availability

`<base>/availability/bridge` has exact text payloads:

```text
online
offline
```

Before CONNECT, register a QoS-1 retained LWT of `offline`. After a
successful connection, publish retained `online`. On graceful shutdown,
publish retained `offline` before DISCONNECT.

This topic means only that the MQTT bridge session is connected. It does not
mean the Pod UART is healthy or telemetry is fresh.

### Link Availability

`<base>/availability/link` has the same exact text payloads.

On every MQTT connection, the bridge must publish retained `offline` and
receive its QoS-1 `PUBACK` before trusting any UART bytes for that broker
connection. The descriptor was already opened during bounded privileged
initialization; it is not reopened here. Link availability may become
retained `online` only after:

1. exact `/dev/ttymxc2` identity and machine mapping pass;
2. forbidden-owner scans pass;
3. the descriptor is proven `O_RDONLY`;
4. termios is set and restorable;
5. pending UART input has been drained through `EAGAIN` after the link
   `offline` acknowledgement;
6. parser state and per-connection publication state have been reset;
7. synchronization finds the required consecutive CRC-valid frames after
   that drain boundary; and
8. a new CRC-valid application frame has been observed during the current
   MQTT connection.

Publish link `offline` on a parser fault, UART close, owner conflict, or
freshness timeout.

### Temperature Availability

`<base>/availability/temperature` uses the same exact `online` / `offline`
text payloads at QoS 1 with retain enabled. It is a bridge-generated gate
derived from newly observed temperature-frame quality, not a sensor value.

The bridge must publish retained temperature `offline` and receive `PUBACK`:

- on every broker connection, before bridge `online`;
- whenever link availability becomes `offline`;
- on `settling`, `unavailable`, null, nonnumeric, missing, or wrong-schema
  temperature data; and
- when no valid temperature frame has arrived for 35 seconds.

For a valid temperature frame, publish the nonretained temperature state
first and receive its QoS-1 `PUBACK`; only then publish retained temperature
`online` and receive its `PUBACK`. This ordering prevents an old numeric
state from becoming briefly available before its fresh replacement.

Temperature entities require bridge, link, and temperature availability with
Home Assistant `availability_mode: all`. A connected bridge cannot make stale
or explicitly non-valid telemetry appear available.

## JSON Encoding Rules

All JSON payloads:

- are UTF-8 objects with no duplicate keys;
- use the exact field names below;
- carry the exact `schema` value `pod3.telemetry.v1`, `session_id`, and
  relevant sequence values;
- contain no NaN, Infinity, comments, wall-clock timestamp, or raw bytes;
- use JSON `null`, never magic numeric sentinels, for unknown values; and
- are serialized compactly with stable key ordering for fixtures, while
  consumers must not depend on key order.

Pod wall-clock time is not a freshness source. Freshness is based on local
monotonic time, frame receipt, `session_id`, and `frame_seq`. Home Assistant
may record its own receipt time.

Unknown additive fields within `pod3.telemetry.v1` must be ignored. A
missing or different `schema`, an unknown enum value, or a known field with
the wrong type makes the affected payload unavailable and produces a local
bounded diagnostic; it must not be guessed.

## Bridge Status Schema

Topic:

```text
<base>/status/bridge
```

Schema:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "state": "running",
  "bridge_version": "<reviewed source version>",
  "uptime_s": 42
}
```

`state` is one of:

```text
starting
running
fault
stopping
```

Publish immediately after connection setup, immediately on a state change,
and as a heartbeat no later than 30 seconds after the preceding bridge-status
publication while connected. Coalesce changes so this topic is not published
more than once per second. `bridge_version` identifies reviewed bridge source,
not MCU firmware.

## Link Status Schema

Topic:

```text
<base>/status/link
```

Schema:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "state": "healthy",
  "frame_seq": 123,
  "last_valid_frame_age_ms": 812,
  "last_temperature_frame_age_ms": 812,
  "crc_error_total": 0,
  "shape_error_total": 0
}
```

`state` is one of:

```text
synchronizing
healthy
stale
fault
```

Before the first accepted frame, `frame_seq` is `0` and
`last_valid_frame_age_ms` is `null`. Before the first accepted temperature
frame, `last_temperature_frame_age_ms` is `null`.

Publish immediately when the broker connection enters `synchronizing`,
immediately on every link-state transition, and as a heartbeat no later than
10 seconds after the preceding link-status publication while connected.
Coalesce changes so this topic is not published more than once per second.
This bounded heartbeat lets an HA restart recover link state and keeps the
`telemetry_age` diagnostic moving without requiring retained status.

The two age fields intentionally distinguish UART-link health from
temperature freshness. Diagnostic traffic can keep the link healthy while
temperature frames are absent. Home Assistant's per-temperature
`expire_after` is a backup temperature-freshness timer. The normative
bridge-published temperature availability handles explicit non-valid samples
and the same 35-second missing-frame deadline; HA's timer is an independent
consumer-side backstop.

The current evidence shows a nominal ten-second telemetry set. Initial
contract thresholds are:

```text
link stale: no new CRC-valid frame for 30 seconds
HA temperature expire_after: 35 seconds
```

These are telemetry-health thresholds, not actuator deadman values. They
must be rechecked against an attended network/UART soak before persistent
deployment.

Any CRC/shape error after synchronization:

1. marks link `fault` and availability `offline`;
2. invalidates current telemetry;
3. closes and restores the UART;
4. exits nonzero so a reviewed supervisor may start a new process and new
   `session_id`; and
5. is never silently skipped within the accepted stream.

The exact supervisor restart policy remains an implementation-review item,
but it may not conceal a corrupt frame.

## Temperature Schema

Topic:

```text
<base>/telemetry/temperatures
```

Valid example:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "frame_seq": 123,
  "quality": "valid",
  "left_c": 24.75,
  "right_c": 24.62,
  "heatsink_c": 24.93
}
```

Settling/unavailable example:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "frame_seq": 1,
  "quality": "settling",
  "left_c": null,
  "right_c": null,
  "heatsink_c": null
}
```

Rules:

- units are degrees Celsius;
- numeric precision is at most `0.01 °C`, matching the observed centidegree
  representation;
- `quality` is `valid`, `settling`, or `unavailable`;
- the known all-zero first startup frame is `settling`, not `0 °C`;
- a malformed/CRC-invalid frame produces no temperature payload;
- identical numeric samples are still fresh when carried by a newly
  accepted `frame_seq`;
- sensor-value variance is not a freshness test; and
- the exact numeric plausibility envelope is pending implementation review.

Until that envelope is approved, no live implementation may label a numeric
sample `valid`. This intentionally leaves FW-06 partially open rather than
inventing a safety range.

Normal publication is once per accepted opcode-`0x41` temperature frame,
approximately every ten seconds in current evidence. There is no
change-only suppression; the cadence itself proves freshness and is low
enough not to flood the broker.

## Application Status Schema

Topic:

```text
<base>/status/application
```

Example:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "frame_seq": 17,
  "quality": "observed",
  "version": "1.4.122",
  "build": "d5b41de"
}
```

Connection/reset example:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "frame_seq": 0,
  "quality": "unavailable",
  "version": null,
  "build": null
}
```

Publish only after the bridge observes the application identity in the
current UART session. Do not fill this from Git, an earlier capture, a
cached file, bundled update payload, or expected configuration.

This status topic is retained, but it is not telemetry and may contain only
the non-identifying version/build fields above. On every MQTT connection,
publish and acknowledge the retained `quality:"unavailable"` reset before
bridge availability becomes `online`. If the bridge attaches after the
startup banner, the reset remains authoritative and the HA entity stays
unavailable.

Publish application status—whether `observed` or `unavailable`—immediately
on a state change and as a heartbeat no later than 30 seconds after the
preceding application-status publication while connected. Coalesce changes
so this topic is not published more than once per second. Following a broker
reconnect, first publish the unavailable reset; only after a new UART frame
may an identity already observed in the same process/UART session be
republished. Never restore it from disk or a previous process.

Never publish the hardware-information diagnostic.

## Diagnostic Event Schema

Topic:

```text
<base>/event/diagnostic
```

Example:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "frame_seq": 7,
  "event_id": "0123456789abcdef0123456789abcdef:7:fdc1004_config_write_failed",
  "event_type": "fdc1004_config_write_failed",
  "severity": "warning"
}
```

Allowed `event_type` values:

```text
fdc1004_config_write_failed
capwater_unavailable
flowrate_unavailable
tec_right_locked_pump
```

Required interpretation:

- events are observations, not persistent state;
- absence of an event means only “not observed in this bridge session”;
- `capwater_unavailable` does not mean dry or safe;
- `flowrate_unavailable` does not mean zero flow;
- `tec_right_locked_pump` proves only the observed right-side startup
  interlock and is not complete TEC safety coverage;
- raw diagnostic text is never published;
- each `(session_id, frame_seq, event_type)` is emitted at most once; and
- QoS 1 is at-least-once, so HA-side alerting may deduplicate by `event_id`.

Events are not retained and are never replayed after reconnect.

## Home Assistant MQTT Discovery

The bridge owns one device-discovery publication:

```text
<discovery_prefix>/device/eight_sleep_<node_id>/config
QoS: 1
retain: true
```

Retained device discovery is selected because the bridge is forbidden to
subscribe to Home Assistant's birth topic. The official HA documentation
supports retained discovery as the no-subscription alternative and
recommends device discovery for a device with multiple components:

- https://www.home-assistant.io/integrations/mqtt/
- https://www.home-assistant.io/integrations/sensor.mqtt/
- https://www.home-assistant.io/integrations/event.mqtt/

The discovery document must include mandatory `device`, `origin`, and
`components` maps and exactly the payload below. This is the normative
discovery template, not an illustrative sketch. Before serialization, the
implementation constructs this exact object with only these typed string
substitutions:

| Token | Replacement |
| --- | --- |
| `<node_id>` | validated configured `node_id` |
| `<display_name>` | configured display label after the regex validation above |
| `<base>` | `eight_sleep/<node_id>/v1` |
| `<bridge_version>` | reviewed bridge source version |

No other key, component, topic, template, availability input, or event type
may be generated. The result is compact JSON with stable key ordering and is
the implementation's golden discovery fixture.

```json
{
  "device": {
    "identifiers": [
      "eight_sleep_<node_id>"
    ],
    "name": "<display_name>",
    "manufacturer": "Eight Sleep",
    "model": "Pod 3 (owner-local telemetry)"
  },
  "origin": {
    "name": "pod3-local-telemetry-bridge",
    "sw_version": "<bridge_version>"
  },
  "components": {
    "left_temperature": {
      "platform": "sensor",
      "name": "Left temperature",
      "default_entity_id": "sensor.<node_id>_left_temperature",
      "unique_id": "eight_sleep_<node_id>_left_temperature",
      "state_topic": "<base>/telemetry/temperatures",
      "value_template": "{{ value_json.left_c if value_json.schema == 'pod3.telemetry.v1' and value_json.quality == 'valid' and value_json.left_c is number else none }}",
      "device_class": "temperature",
      "unit_of_measurement": "°C",
      "state_class": "measurement",
      "suggested_display_precision": 2,
      "qos": 1,
      "expire_after": 35,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/link",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/temperature",
          "payload_available": "online",
          "payload_not_available": "offline"
        }
      ]
    },
    "right_temperature": {
      "platform": "sensor",
      "name": "Right temperature",
      "default_entity_id": "sensor.<node_id>_right_temperature",
      "unique_id": "eight_sleep_<node_id>_right_temperature",
      "state_topic": "<base>/telemetry/temperatures",
      "value_template": "{{ value_json.right_c if value_json.schema == 'pod3.telemetry.v1' and value_json.quality == 'valid' and value_json.right_c is number else none }}",
      "device_class": "temperature",
      "unit_of_measurement": "°C",
      "state_class": "measurement",
      "suggested_display_precision": 2,
      "qos": 1,
      "expire_after": 35,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/link",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/temperature",
          "payload_available": "online",
          "payload_not_available": "offline"
        }
      ]
    },
    "heatsink_temperature": {
      "platform": "sensor",
      "name": "Heatsink temperature",
      "default_entity_id": "sensor.<node_id>_heatsink_temperature",
      "unique_id": "eight_sleep_<node_id>_heatsink_temperature",
      "state_topic": "<base>/telemetry/temperatures",
      "value_template": "{{ value_json.heatsink_c if value_json.schema == 'pod3.telemetry.v1' and value_json.quality == 'valid' and value_json.heatsink_c is number else none }}",
      "device_class": "temperature",
      "unit_of_measurement": "°C",
      "state_class": "measurement",
      "suggested_display_precision": 2,
      "qos": 1,
      "expire_after": 35,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/link",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/temperature",
          "payload_available": "online",
          "payload_not_available": "offline"
        }
      ]
    },
    "bridge_state": {
      "platform": "sensor",
      "name": "Bridge state",
      "default_entity_id": "sensor.<node_id>_bridge_state",
      "unique_id": "eight_sleep_<node_id>_bridge_state",
      "device_class": "enum",
      "options": [
        "starting",
        "running",
        "fault",
        "stopping"
      ],
      "entity_category": "diagnostic",
      "state_topic": "<base>/status/bridge",
      "value_template": "{{ value_json.state if value_json.schema == 'pod3.telemetry.v1' and value_json.state in ['starting', 'running', 'fault', 'stopping'] else none }}",
      "qos": 1,
      "expire_after": 65,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/status/bridge",
          "payload_available": "online",
          "payload_not_available": "offline",
          "value_template": "{{ 'online' if value_json.schema == 'pod3.telemetry.v1' and value_json.state in ['starting', 'running', 'fault', 'stopping'] else 'offline' }}"
        }
      ]
    },
    "link_state": {
      "platform": "sensor",
      "name": "Link state",
      "default_entity_id": "sensor.<node_id>_link_state",
      "unique_id": "eight_sleep_<node_id>_link_state",
      "device_class": "enum",
      "options": [
        "synchronizing",
        "healthy",
        "stale",
        "fault"
      ],
      "entity_category": "diagnostic",
      "state_topic": "<base>/status/link",
      "value_template": "{{ value_json.state if value_json.schema == 'pod3.telemetry.v1' and value_json.state in ['synchronizing', 'healthy', 'stale', 'fault'] else none }}",
      "qos": 1,
      "expire_after": 25,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/status/link",
          "payload_available": "online",
          "payload_not_available": "offline",
          "value_template": "{{ 'online' if value_json.schema == 'pod3.telemetry.v1' and value_json.state in ['synchronizing', 'healthy', 'stale', 'fault'] else 'offline' }}"
        }
      ]
    },
    "telemetry_age": {
      "platform": "sensor",
      "name": "Temperature telemetry age",
      "default_entity_id": "sensor.<node_id>_temperature_telemetry_age",
      "unique_id": "eight_sleep_<node_id>_temperature_telemetry_age",
      "device_class": "duration",
      "unit_of_measurement": "s",
      "state_class": "measurement",
      "suggested_display_precision": 3,
      "entity_category": "diagnostic",
      "state_topic": "<base>/status/link",
      "value_template": "{{ ((value_json.last_temperature_frame_age_ms / 1000) | round(3)) if value_json.schema == 'pod3.telemetry.v1' and value_json.last_temperature_frame_age_ms is number else none }}",
      "qos": 1,
      "expire_after": 25,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/status/link",
          "payload_available": "online",
          "payload_not_available": "offline",
          "value_template": "{{ 'online' if value_json.schema == 'pod3.telemetry.v1' and value_json.last_temperature_frame_age_ms is number else 'offline' }}"
        }
      ]
    },
    "application_version": {
      "platform": "sensor",
      "name": "Application version",
      "default_entity_id": "sensor.<node_id>_application_version",
      "unique_id": "eight_sleep_<node_id>_application_version",
      "entity_category": "diagnostic",
      "state_topic": "<base>/status/application",
      "value_template": "{{ (value_json.version ~ ' / ' ~ value_json.build) if value_json.schema == 'pod3.telemetry.v1' and value_json.quality == 'observed' and value_json.version is string and (value_json.version | length) > 0 and value_json.build is string and (value_json.build | length) > 0 else none }}",
      "qos": 1,
      "expire_after": 65,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/link",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/status/application",
          "payload_available": "online",
          "payload_not_available": "offline",
          "value_template": "{{ 'online' if value_json.schema == 'pod3.telemetry.v1' and value_json.quality == 'observed' and value_json.version is string and (value_json.version | length) > 0 and value_json.build is string and (value_json.build | length) > 0 else 'offline' }}"
        }
      ]
    },
    "diagnostic_event": {
      "platform": "event",
      "name": "Diagnostic event",
      "default_entity_id": "event.<node_id>_diagnostic_event",
      "unique_id": "eight_sleep_<node_id>_diagnostic_event",
      "entity_category": "diagnostic",
      "state_topic": "<base>/event/diagnostic",
      "value_template": "{{ value if value_json.schema == 'pod3.telemetry.v1' else none }}",
      "event_types": [
        "fdc1004_config_write_failed",
        "capwater_unavailable",
        "flowrate_unavailable",
        "tec_right_locked_pump"
      ],
      "qos": 1,
      "availability_mode": "all",
      "availability": [
        {
          "topic": "<base>/availability/bridge",
          "payload_available": "online",
          "payload_not_available": "offline"
        },
        {
          "topic": "<base>/availability/link",
          "payload_available": "online",
          "payload_not_available": "offline"
        }
      ]
    }
  }
}
```

Discovery requirements:

- identifiers and unique IDs use only `eight_sleep_<node_id>` plus fixed
  component suffixes;
- no `connections`, MAC, serial number, configuration URL, hardware identity,
  command topic, or control component appears;
- `force_update` is deliberately omitted/default-false; identical valid
  temperature messages reset `expire_after` without forcing recorder churn;
- `link_state` and `telemetry_age` deliberately remain gated by bridge and
  schema health rather than link availability, so they can display
  `stale`/`fault` while the bridge is still running;
- temperature entities have three retained availability inputs: bridge,
  link, and bridge-generated temperature validity/freshness;
- a `settling`, `unavailable`, null, nonnumeric, missing, wrong-schema, or
  35-second-missing temperature produces retained temperature `offline`;
- event types exactly match the whitelist above; and
- removing the bridge requires an explicit separately authorized retained
  empty payload to this one discovery topic.

The separate temperature-availability input is required because HA `2026.7.1`
resets an MQTT sensor's `expire_after` timer before evaluating its state
template, and a template result of `None` sets `unknown`, not necessarily
`unavailable`. Therefore `null` handling alone is not a safety or freshness
boundary. A dedicated retained topic also avoids carrying an old in-memory
quality result across a broker reconnect. This behavior is verified in the
official source:

- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/sensor.py#L285-L317
- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/entity.py#L625-L726

The rendered discovery document must validate on the installed HA version
and become a byte-exact implementation fixture before broker provisioning.

### Required HA State-Transition Fixtures

The HA-side review must exercise these sequences against the rendered
discovery document:

| Sequence | Required result |
| --- | --- |
| discovery plus retained bridge/link/temperature availability, no telemetry yet | all temperatures unavailable |
| valid temperature | corresponding numeric states available |
| valid → identical valid before 35 s | states remain available; expiration is refreshed without `force_update` |
| valid → `settling` | all temperature entities immediately unavailable |
| valid → `unavailable` | all temperature entities immediately unavailable |
| valid → no temperature message for 35 s | temperature entities expire unavailable |
| HA restart | retained discovery/availability restore configuration; temperatures stay unavailable until a new nonretained valid message |
| broker restart | reconnect republishes link and temperature offline, bridge online, and discovery; no cached telemetry; temperatures wait for a new valid message |
| Pod/UART disconnect | retained link offline makes temperatures and application unavailable |
| missing/wrong wire schema | affected entity unavailable or event suppressed; never guessed |

## Connect, Reconnect, And Buffering

The client uses a clean MQTT session:

```text
MQTT 3.1.1: clean_session=true
MQTT 5: clean_start=true, session_expiry_interval=0
keepalive: 15 seconds
```

Protocol selection depends on the eventual client library; the contract does
not require MQTT 5.

Connection order:

1. complete the bounded privileged initialization above: validate local
   config/credential metadata, validate UART identity/ownership, open and
   configure the exact UART read-only descriptor, permanently drop
   privilege, and prove privilege cannot be regained;
2. create a fresh MQTT client object with the fixed client ID and register
   the retained bridge `offline` LWT;
3. connect and receive `CONNACK`;
4. publish retained link `offline` and receive its QoS-1 `PUBACK`;
5. publish retained temperature `offline` and receive its QoS-1 `PUBACK`;
6. publish retained application `quality:"unavailable"` and receive its
   QoS-1 `PUBACK`;
7. publish the retained discovery document and receive its QoS-1 `PUBACK`;
8. publish immediate bridge `starting` and link `synchronizing` status;
9. publish retained bridge `online` and receive its QoS-1 `PUBACK`;
10. drain pending UART input through nonblocking `EAGAIN`, without publishing
   it, and reset parser/per-connection publication state at that boundary;
11. synchronize on two consecutive CRC-valid application frames received
    after the drain boundary;
12. wait for a newly observed applicable frame;
13. if application identity was observed during this same process/UART
    session, republish that retained observed status and receive `PUBACK`;
14. publish immediate bridge `running` and link `healthy` status;
15. publish retained link `online` and receive its QoS-1 `PUBACK`; and
16. publish only telemetry/events observed after the current connection's
    drain boundary.

Publishing link and temperature `offline` plus application `unavailable`
before bridge `online` prevents a reconnect window where HA could combine a
fresh bridge-online value with stale retained health, freshness, or
application identity.

On network or broker loss:

- the bridge may continue reading and validating the UART as sole owner;
- no MQTT payload is queued for later delivery;
- any unacknowledged telemetry/event publish is discarded rather than
  retransmitted on the new connection;
- the selected client library must either prove that clean reconnect drops
  its local in-flight/queued state or recreate the client object;
- no prior telemetry sample or event is cached for reconnect publication;
  the only bounded status exception is current-process application identity,
  which remains unavailable until a new post-boundary UART frame;
- reconnect uses exponential backoff `1, 2, 4, 8, 16, 32, 60` seconds,
  capped at 60 seconds with bounded jitter;
- after reconnect, the existing UART descriptor is not reopened and no
  privilege is regained; and
- the connection sequence above repeats from `CONNACK`, including retained
  link and temperature `offline`, retained application reset, retained
  discovery publication, UART drain/parser reset, and a new post-boundary
  frame before link `online`.

No telemetry captured before the latest successful MQTT connection may be
published after it. This is stricter than merely setting MQTT retained
false. Freshly generated availability, bridge/link status, and the static
discovery document are not telemetry replay and may be published during
connection setup. The explicit retained application-unavailable reset is
also connection state, not a restored observation.

The complete retained discovery document is republished on every successful
connection, including every reconnect, and its `PUBACK` is required before
UART synchronization. Therefore a broker restart that loses retained state
is repaired by the reconnect path without an HA birth-topic subscription.

On clean shutdown:

- publish temperature `offline`;
- publish link `offline`;
- publish retained application `quality:"unavailable"`;
- publish bridge `offline`;
- receive the required QoS-1 acknowledgements while the connection remains
  usable;
- restore and close UART;
- disconnect MQTT; and
- send no subsystem command.

On crash, the broker LWT makes bridge availability `offline`. Because HA
temperature entities require bridge, link, and temperature availability, a
stale retained link or temperature `online` cannot keep them available.

## UART Ownership And Diagnostic Operations

The telemetry bridge is the first persistent process in this project to hold
`/dev/ttymxc2`. The reviewed UART helpers intentionally require exclusive
ownership and fail closed while the bridge owns the descriptor. The bridge
and a diagnostic helper must never run concurrently or share the descriptor.

Before persistent installation, a separately reviewed operator procedure
must prove this exact lifecycle:

1. stop the bridge service and prevent automatic restart for the diagnostic
   window;
2. confirm the bridge process exited, its UART descriptor closed, and the
   existing forbidden-owner scan reports no owner;
3. confirm Home Assistant bridge/link availability becomes `offline`; this
   is expected fail-closed behavior, not evidence that the Pod rebooted or
   that the MCU failed;
4. run exactly one separately reviewed diagnostic helper under that helper's
   existing physical-report and authorization rules;
5. review and custody the helper result before any next action;
6. start the bridge as a new process, using the complete bounded privileged
   startup and connection order in this contract; and
7. require link `offline` until fresh post-restart synchronization succeeds.

Stopping this telemetry-only bridge sends no MCU command and is not an
actuator emergency stop. It only removes HA telemetry and releases the UART.
The exact systemd unit name and exact stop/start commands remain installer
artifacts, but they must be documented, hash-pinned where applicable, and
tested before the unit is enabled. No incident may be the first rehearsal of
this procedure.

## Transport And Network Security

Verified HA-side facts:

```text
broker: Home Assistant official Mosquitto add-on
advertised ports: 1883 plain, 8883 TLS
MQTT v5: supported by broker
MQTT Discovery: enabled
current discovery prefix: homeassistant
dedicated login: supported, not created
custom topic ACL: supported, not active
broker fixed-address reservation: not yet confirmed
```

The bridge MQTT library and target TLS support have not been selected or
proven. Do not claim TLS until the target demonstrates:

- CA-chain validation;
- server-name or IP-SAN validation matching `broker_host`;
- correct failure on an untrusted/expired/wrong-name certificate;
- a synchronized Linux system clock before certificate validation; and
- no insecure/skip-verification mode.

Initial attended telemetry commissioning may use port 1883 only after the
owner explicitly accepts that credentials and telemetry are unencrypted on
the local segment and all of these are proven:

- stable router reservation for the broker;
- dedicated Pod credential;
- exact publish-only ACL and denied SUBSCRIBE test;
- Firewalla permits Pod-to-broker only on the selected port;
- Pod WAN block remains active;
- existing HA/Frigate/other MQTT clients remain functional; and
- no broker listener is exposed outside the intended local networks.

Port 8883 is preferred for final unattended operation if target capability
and local certificate naming/time prerequisites pass. The 1883-versus-8883
choice remains an explicit deployment decision, not a silent fallback.

The separately planned Pod-local outbound firewall must eventually allow
only the selected broker endpoint/port, local NTP, and required local
administration responses. It remains a later reviewed persistence step.

## Broker Authorization Contract

The Home Assistant side creates a dedicated principal. Its effective policy
must:

- allow write only to the nine exact topics listed above after variable
  substitution;
- deny every subscription/topic filter;
- deny publish to all other topics;
- preserve unrelated existing clients during ACL activation; and
- prove denial with a client using the Pod credential before the bridge is
  installed.

The ACL implementation belongs to the HA plan. This file owns only the
resulting permitted topic set.

Mosquitto's official ACL documentation distinguishes topic write/read and
subscription authorization:

- https://mosquitto.org/documentation/plugins/acl-file/
- https://mosquitto.org/documentation/dynamic-security/

Do not place the actual username or password in the ACL evidence committed
to either repository.

## Failure And Freshness Behavior

| Condition | Required result |
| --- | --- |
| MQTT connected, UART not yet synchronized | bridge online; link offline; no telemetry |
| New valid frame received | link online; publish only newly observed applicable payload |
| No valid frame for 30 seconds | link stale/offline; HA telemetry unavailable |
| UART frames continue but no valid temperature frame for 35 seconds | link may remain healthy; bridge publishes retained temperature offline and HA expiration is a backstop |
| `settling`, `unavailable`, null, nonnumeric, or wrong-schema temperature | retained temperature availability immediately offline; old numeric state is not presented as available |
| UART owner conflict | fail before open; link offline |
| CRC/shape failure after lock | link fault/offline; no resync that hides the error |
| Broker disconnect | LWT bridge offline; no queued replay |
| Broker reconnect | link/temperature offline and application unavailable first; republish discovery; bridge online; link waits for a new post-drain-boundary frame |
| Pod reboot | new session ID; no restored telemetry |
| All-zero startup temperatures | quality settling; numeric values null |
| FDC1004 error absent | unknown/not observed; never “healthy” |
| FDC1004 error observed | whitelisted event; never infer dry/safe |
| Unknown diagnostic text | local bounded count only; do not publish raw |
| Bridge stop/crash | no UART command; HA availability fails closed |
| Bridge intentionally stopped for a diagnostic helper | HA unavailable as expected; verify sole ownership before helper and perform full fresh startup afterward |

## Compatibility Policy

The document revision and wire compatibility marker are deliberately
separate:

```text
document_contract_version: 0.1.0-draft.2
accepted runtime schema: pod3.telemetry.v1
topic generation: v1
```

`document_contract_version` identifies this reviewed prose and is never
emitted in MQTT payloads. A documentation-only correction can change it
without making working payloads ambiguous. Every JSON state/event payload
must carry the exact string `"schema":"pod3.telemetry.v1"`.

This document uses semantic-version intent:

- **major:** topic removal/rename, meaning change, unit change, incompatible
  payload shape, identifier migration, or availability semantic change;
- **minor:** additive topic, optional field, enum value, or discovery
  component that old consumers can safely ignore; and
- **patch:** clarification or test/evidence improvement with no wire change.

Pre-`1.0.0` rules are stricter:

- every revision is reviewed as potentially incompatible;
- the HA plan records both the canonical GitHub URL and exact reviewed commit;
- neither side consumes a floating branch as authority;
- this draft accepts only the exact runtime schema
  `pod3.telemetry.v1`; it does not parse a “major” out of a `0.x` document
  version;
- a missing or different runtime schema is unavailable/suppressed, not
  guessed;
- producers emit only one runtime schema per process session; and
- ACL and discovery updates land in a coordinated, rollback-capable change.

Within `pod3.telemetry.v1`, consumers ignore newly added unknown fields, but
required field names/types, existing enum meanings, units, topic meanings,
availability semantics, and discovery identifiers cannot change. A
compatible field addition still requires a reviewed document revision. Any
breaking wire change requires a new exact schema string and a new topic
generation such as `/v2`, with a separately reviewed migration. A future
stable document `1.0.0` may retain `/v1` and `pod3.telemetry.v1` if the wire
contract is unchanged.

## Build And Acceptance Evidence Required

Before any live bridge run, the implementation must provide:

1. source and AST/static evidence of zero UART write, generic ioctl,
   tcsendbreak, I2C, GPIO, service-control, subprocess, command opcode,
   MQTT subscribe, and command-topic paths;
2. a literal or generated exact publish-topic allowlist matching this file;
3. tests that reject every topic outside the allowlist;
4. golden fixtures for every JSON payload and the retained device-discovery
   document;
5. a PTY/fake-stream test for synchronization, CRC failure, all-zero startup,
   stale timeout, and identical-but-fresh readings;
6. HA-version fixtures for every state transition in the discovery section,
   including valid-to-nonvalid quality and all restart/disconnect cases;
7. a fake-broker/integration test proving no telemetry replay after
   reconnect and discovery republication on every connection;
8. broker evidence that the dedicated principal cannot SUBSCRIBE and cannot
   publish outside the exact topics;
9. target import/library inventory before choosing an MQTT dependency;
10. live kernel counter evidence that UART TX does not increment;
11. exact `O_RDONLY` descriptor evidence and termios restoration;
12. bounded logs with no credential, raw identity, raw frame, or unknown
    diagnostic text;
13. process crash/restart and broker-restart acceptance;
14. attended proof of the bridge-stop/diagnostic-helper/bridge-restart
    ownership procedure;
15. attended Wi-Fi/reachability soak;
16. exact A/B installation and rollback artifacts before persistence; and
17. independent source/result review before enabling the systemd unit.

No Home Assistant actuation entity or command ACL may be present during
these tests.

## Rollback Boundary

No bridge is installed yet, so a tested rollback does not yet exist.
Persistent deployment is blocked until a reviewed installer:

- writes symmetric owner-controlled files to both A/B slots;
- preserves preimages and exact hashes;
- installs the bridge disabled before separate enable authorization;
- can disable/remove the bridge without unmasking vendor cloud/thermal
  services;
- restores prior NetworkManager and systemd state;
- removes the retained discovery document only under a separate explicit
  cleanup authorization; and
- leaves the Pod safe if either slot boots.

For a telemetry-only runtime failure, stopping the bridge changes no actuator
state because the bridge has no transmit capability.

## Question Disposition

| ID | Disposition |
| --- | --- |
| FW-01 | Answered: repository/path and this tracked owner are named above. |
| FW-02 | Partial: Linux i.MX8M bridge and Frozen `/dev/ttymxc2`; MQTT library/version deferred pending target inventory. |
| FW-03 | Deferred: TLS/CA/name/time validation must be proven; no insecure fallback. |
| FW-04 | Proposed: operator-chosen `node_id`, derived fixed client/device IDs, random session ID. |
| FW-05 | Answered for draft v0.1: nine exact publish topics listed above. |
| FW-06 | Partial: exact current schemas defined; numeric temperature plausibility envelope and future telemetry families deferred. |
| FW-07 | Answered: frame-driven ~10-second temperature cadence; bridge/application status no later than 30 seconds; link status no later than 10 seconds; immediate state changes; no temperature change suppression. |
| FW-08 | Answered: QoS/retain table above. |
| FW-09 | Answered: retained bridge/link/temperature availability, LWT, bounded backoff, no offline buffer/replay. |
| FW-10 | Answered: exact bridge-owned retained device-discovery document above, republished on every connection; no HA birth subscription. |
| FW-11 | Proposed: strict root-only config and credential JSON paths/modes above. |
| FW-12 | Answered as a mandatory evidence checklist; implementation evidence does not yet exist. |
| FW-13 | Answered: bridge version and currently observed application identity only; no hardware identity/raw diagnostics. |
| FW-14 | Answered by startup/reconnect/failure tables and UART diagnostic-ownership procedure; persistent cold-start orchestration remains separate. |
| FW-15 | Deferred and deployment-blocking: exact A/B installer/rollback must be implemented and tested. |
| NET-01 | Answered outside the wire contract: Firewalla manages the current network policy. |
| NET-02 | Deployment-only and intentionally absent from Git; owner/network side must confirm it. |
| NET-03 | Pending: router-side broker reservation must be confirmed. |
| NET-04 | Pending owner decision after target TLS probe; 1883 is attended commissioning only, 8883 preferred if fully validated. |

## Questions Returned To Home Assistant / Network Owner

| ID | Question |
| --- | --- |
| HA-01 | Confirm the broker address has a router-side reservation and remains stable. |
| HA-02 | Confirm whether the installed Mosquitto customization path can enforce exact write-only topics plus denied SUBSCRIBE without disrupting existing clients. |
| HA-03 | Validate the normative retained device-discovery payload above on installed HA `2026.7.1` and confirm all component/unique IDs remain stable across reload. |
| HA-04 | Run every required HA state-transition fixture, including the three retained temperature-entity availability inputs, `expire_after: 35`, identical fresh values, HA/broker restart, and Pod disconnect. |
| HA-05 | Choose final non-secret `node_id` and `display_name`; do not send credentials. |
| HA-06 | Choose the 1883 commissioning or validated-8883 path after the firmware-side capability probe. |
| HA-07 | Confirm Firewalla permits the Pod to the exact broker endpoint/port while preserving the Pod WAN block. |
| HA-08 | Define recorder retention and dashboard presentation for temperature and diagnostic entities. |

## Current Next Step

This draft requires:

1. independent first-principles review, including Claude;
2. read-only HA-agent review against the installed broker/HA behavior;
3. reconciliation of review findings in the draft PR; and
4. merge only after the owner accepts the final contract.

Only after merge should the HA repository remove its ignored handoff and pin
the canonical URL plus reviewed commit. Bridge implementation begins
afterward and remains offline until its own source review and live
authorization.
