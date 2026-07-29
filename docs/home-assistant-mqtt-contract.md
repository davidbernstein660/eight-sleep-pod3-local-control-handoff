# Pod 3 Telemetry-Only MQTT Contract

## Status And Authority

```text
contract_version: 0.1.0-draft.1
wire_topic_generation: v1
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
3. open only the exact UART descriptor as `O_RDONLY`;
4. clear supplementary groups and permanently set GID/UID to a dedicated
   non-login service account;
5. prove the privilege cannot be regained; and
6. only then create a socket or connect to the broker.

A long-running network client must never retain UID/GID `0`. If the UART
must be reopened after privilege drop, the process exits and the reviewed
supervisor starts a new bounded initialization; it does not regain privilege
in process. Exact service-account IDs and privilege-drop calls remain
implementation-review details. Do not weaken UART or secret permissions
globally to avoid this boundary.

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
| `<base>/status/bridge` | bridge/session state | 1 | no |
| `<base>/status/link` | UART/parser/freshness detail | 1 | no |
| `<base>/status/application` | currently observed MCU application identity | 1 | no |
| `<base>/telemetry/temperatures` | decoded temperature observation | 1 | no |
| `<base>/event/diagnostic` | whitelisted, non-identifying diagnostic event | 1 | no |
| `<discovery_prefix>/device/eight_sleep_<node_id>/config` | one HA device-discovery document | 1 | yes |

There are no other publish topics in contract `0.1.0-draft.1`. Pump, fan,
solenoid, valve, cap-water, flow, occupancy, raw frames, and command topics
are absent until their semantics and privacy boundaries are separately
reviewed. Adding one requires a contract revision and matching ACL change.

## Availability Semantics

Bridge availability and telemetry health are deliberately separate.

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

On every MQTT connection, the bridge must publish retained `offline` before
opening or trusting the UART. It may publish retained `online` only after:

1. exact `/dev/ttymxc2` identity and machine mapping pass;
2. forbidden-owner scans pass;
3. the descriptor is proven `O_RDONLY`;
4. termios is set and restorable;
5. synchronization finds the required consecutive CRC-valid frames; and
6. a new CRC-valid application frame has been observed during the current
   MQTT connection.

Publish link `offline` on a parser fault, UART close, owner conflict, or
freshness timeout.

Temperature entities require both availability topics with Home Assistant
`availability_mode: all`. A connected bridge cannot make stale telemetry
appear available.

## JSON Encoding Rules

All JSON payloads:

- are UTF-8 objects with no duplicate keys;
- use the exact field names below;
- carry `contract_version`, `session_id`, and relevant sequence values;
- contain no NaN, Infinity, comments, wall-clock timestamp, or raw bytes;
- use JSON `null`, never magic numeric sentinels, for unknown values; and
- are serialized compactly with stable key ordering for fixtures, while
  consumers must not depend on key order.

Pod wall-clock time is not a freshness source. Freshness is based on local
monotonic time, frame receipt, `session_id`, and `frame_seq`. Home Assistant
may record its own receipt time.

Unknown fields from a later compatible minor version must be ignored.
Unknown enum values or a different major schema make the affected payload
unavailable and produce a local bounded diagnostic; they must not be guessed.

## Bridge Status Schema

Topic:

```text
<base>/status/bridge
```

Schema:

```json
{
  "contract_version": "0.1.0-draft.1",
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

Publish at connection, state change, and at most once every 30 seconds.
`bridge_version` identifies reviewed bridge source, not MCU firmware.

## Link Status Schema

Topic:

```text
<base>/status/link
```

Schema:

```json
{
  "contract_version": "0.1.0-draft.1",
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

The two age fields intentionally distinguish UART-link health from
temperature freshness. Diagnostic traffic can keep the link healthy while
temperature frames are absent. Home Assistant's per-temperature
`expire_after` remains the final temperature-freshness gate.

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
  "contract_version": "0.1.0-draft.1",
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
  "contract_version": "0.1.0-draft.1",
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
  "contract_version": "0.1.0-draft.1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "frame_seq": 17,
  "version": "1.4.122",
  "build": "d5b41de"
}
```

Publish only after the bridge observes the application identity in the
current UART session. Do not fill this from Git, an earlier capture, a
cached file, bundled update payload, or expected configuration. If the
bridge attaches after the startup banner, the topic remains unpublished and
the HA entity remains unknown.

After a current-session observation, republish this current state at most
once every 30 seconds so an HA restart can recover it without a bridge
subscription. Following a broker reconnect, wait for a new UART frame before
republishing it; never restore it from disk or a previous process.

Never publish the hardware-information diagnostic.

## Diagnostic Event Schema

Topic:

```text
<base>/event/diagnostic
```

Example:

```json
{
  "contract_version": "0.1.0-draft.1",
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
`components` maps and exactly these component IDs:

| Component ID | Platform | State/event topic | Default |
| --- | --- | --- | --- |
| `left_temperature` | sensor | `<base>/telemetry/temperatures` | enabled |
| `right_temperature` | sensor | `<base>/telemetry/temperatures` | enabled |
| `heatsink_temperature` | sensor | `<base>/telemetry/temperatures` | enabled |
| `bridge_state` | sensor, diagnostic | `<base>/status/bridge` | enabled |
| `link_state` | sensor, diagnostic | `<base>/status/link` | enabled |
| `telemetry_age` | sensor, diagnostic | `<base>/status/link` | enabled |
| `application_version` | sensor, diagnostic | `<base>/status/application` | enabled |
| `diagnostic_event` | event, diagnostic | `<base>/event/diagnostic` | enabled |

Discovery requirements:

- identifiers and unique IDs use only `eight_sleep_<node_id>` plus the fixed
  component suffix;
- device name uses configured `display_name`;
- manufacturer is `Eight Sleep`;
- model is `Pod 3 (owner-local telemetry)`;
- origin name is `pod3-local-telemetry-bridge`;
- origin software version is the reviewed bridge version;
- no `connections`, MAC, serial number, configuration URL, hardware identity,
  command topic, or control component appears;
- temperature sensors use `device_class: temperature`, unit `°C`,
  `state_class: measurement`, QoS 1, and `expire_after: 35`;
- temperature templates yield unavailable for JSON `null` or non-`valid`
  quality;
- temperature entities use both availability topics with
  `availability_mode: all`;
- diagnostic entities use bridge availability and their appropriate link
  gate;
- event types exactly match the whitelist above; and
- removing the bridge requires an explicit separately authorized retained
  empty payload to this one discovery topic.

The exact serialized discovery JSON becomes a golden fixture in the bridge
implementation and must be independently reviewed before broker
provisioning.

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

1. validate local config/credential metadata without logging values;
2. validate the UART identity/ownership gates;
3. register retained bridge `offline` LWT;
4. connect with the fixed client ID;
5. publish link `offline` and receive its QoS-1 acknowledgement;
6. publish bridge `online`;
7. publish retained discovery;
8. open and synchronize the UART receive-only path;
9. wait for a newly observed CRC-valid application frame;
10. publish link `online`; and
11. publish only telemetry/events observed after that connection.

Publishing link `offline` before bridge `online` prevents a reconnect window
where HA could combine a fresh bridge-online value with a stale retained
link-online value.

On network or broker loss:

- the bridge may continue reading and validating the UART as sole owner;
- no MQTT payload is queued for later delivery;
- any unacknowledged telemetry/event publish is discarded rather than
  retransmitted on the new connection;
- the selected client library must either prove that clean reconnect drops
  its local in-flight/queued state or recreate the client object;
- no prior sample is cached for reconnect publication;
- reconnect uses exponential backoff `1, 2, 4, 8, 16, 32, 60` seconds,
  capped at 60 seconds with bounded jitter; and
- after reconnect, link is forced `offline` until a new UART frame arrives.

No telemetry captured before the latest successful MQTT connection may be
published after it. This is stricter than merely setting MQTT retained
false. Freshly generated availability, bridge/link status, and the static
discovery document are not telemetry replay and may be published during
connection setup.

On clean shutdown:

- publish link `offline`;
- publish bridge `offline`;
- restore and close UART;
- disconnect MQTT; and
- send no subsystem command.

On crash, the broker LWT makes bridge availability `offline`. Because HA
temperature entities require both availability topics, a stale retained
link `online` cannot keep them available.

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

- allow write only to the eight exact topics listed above after variable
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
| UART frames continue but no temperature frame for 35 seconds | link may remain healthy; temperature entities expire to unavailable |
| UART owner conflict | fail before open; link offline |
| CRC/shape failure after lock | link fault/offline; no resync that hides the error |
| Broker disconnect | LWT bridge offline; no queued replay |
| Broker reconnect | bridge online, link forced offline until a new frame |
| Pod reboot | new session ID; no restored telemetry |
| All-zero startup temperatures | quality settling; numeric values null |
| FDC1004 error absent | unknown/not observed; never “healthy” |
| FDC1004 error observed | whitelisted event; never infer dry/safe |
| Unknown diagnostic text | local bounded count only; do not publish raw |
| Bridge stop/crash | no UART command; HA availability fails closed |

## Compatibility Policy

This contract uses semantic-version intent:

- **major:** topic removal/rename, meaning change, unit change, incompatible
  payload shape, identifier migration, or availability semantic change;
- **minor:** additive topic, optional field, enum value, or discovery
  component that old consumers can safely ignore; and
- **patch:** clarification or test/evidence improvement with no wire change.

Pre-`1.0.0` rules are stricter:

- every revision is reviewed as potentially incompatible;
- the HA plan records both the canonical GitHub URL and exact reviewed commit;
- neither side consumes a floating branch as authority;
- a payload with an unsupported major version is unavailable, not guessed;
- producers emit only one contract version per process session; and
- ACL and discovery updates land in a coordinated, rollback-capable change.

The topic generation `/v1` changes only for a deliberate major wire
migration. A future stable `1.0.0` may retain `/v1`.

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
6. a fake-broker/integration test proving no telemetry replay after
   reconnect;
7. broker evidence that the dedicated principal cannot SUBSCRIBE and cannot
   publish outside the exact topics;
8. target import/library inventory before choosing an MQTT dependency;
9. live kernel counter evidence that UART TX does not increment;
10. exact `O_RDONLY` descriptor evidence and termios restoration;
11. bounded logs with no credential, raw identity, raw frame, or unknown
    diagnostic text;
12. process crash/restart and broker-restart acceptance;
13. attended Wi-Fi/reachability soak;
14. exact A/B installation and rollback artifacts before persistence; and
15. independent source/result review before enabling the systemd unit.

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
| FW-05 | Answered for draft v0.1: eight exact publish topics listed above. |
| FW-06 | Partial: exact current schemas defined; numeric temperature plausibility envelope and future telemetry families deferred. |
| FW-07 | Answered: frame-driven ~10-second temperature cadence, bounded status heartbeat, no change suppression. |
| FW-08 | Answered: QoS/retain table above. |
| FW-09 | Answered: dual availability, LWT, bounded backoff, no offline buffer/replay. |
| FW-10 | Answered: bridge-owned single retained device-discovery document; no HA birth subscription. |
| FW-11 | Proposed: strict root-only config and credential JSON paths/modes above. |
| FW-12 | Answered as a mandatory evidence checklist; implementation evidence does not yet exist. |
| FW-13 | Answered: bridge version and currently observed application identity only; no hardware identity/raw diagnostics. |
| FW-14 | Answered by startup/reconnect/failure tables; persistent cold-start orchestration remains separate. |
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
| HA-03 | Confirm the single retained device-discovery payload is accepted on the installed HA version and that all component IDs remain stable across reload. |
| HA-04 | Confirm `expire_after: 35` plus dual `availability_mode: all` behaves as intended through HA restart, broker restart, and Pod disconnect. |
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
