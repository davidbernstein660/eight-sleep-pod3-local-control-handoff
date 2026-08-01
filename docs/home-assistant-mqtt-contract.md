# Pod 3 Telemetry-Only MQTT Contract

> **Parked historical contract.** It is not the first-release interface.
> The current design uses stock Frank, one minimal bridge, and Home
> Assistant native MQTT discovery; see `START_HERE.md` and
> `docs/frank-local-control-plan.md`. For release 1, its eight publish-only
> topics and custom integration are explicitly superseded by the reviewed
> native-discovery contract machine-checked in
> `docs/frank-mqtt-ha-acl-manifest-v1.json`.

## Status And Authority

```text
document_contract_version: 0.1.0-draft.11
wire_topic_generation: v1
wire_schema: pod3.telemetry.v1
mode: telemetry_only
status: accepted interface; implementation incomplete; deployment unauthorized
```

This is the accepted canonical interface contract between the
owner-controlled Pod 3 Linux bridge and the owner-controlled Home Assistant
integration. Draft 10 received independent Claude and HA-box-agent PASS
dispositions and was merged to `main` in commit `4745783`. Acceptance of the
interface does not authorize installation, Pod contact, MQTT provisioning,
UART access, Home Assistant configuration, or any live change.

Terminology crosswalk:

```text
Home Assistant plan: Phase 1
firmware commissioning plan: Stage 2
canonical mode name: telemetry_only
```

“Firmware side” means the owner-controlled Linux userspace bridge on the
Pod's i.MX8M system. It does not mean replacement STM32 firmware. Frozen
application `1.4.122` / `d5b41de*` remains the controller firmware.

Contract ownership:

- this file owns the cross-repository wire schema, exact Pod publish topics,
  QoS/retain behavior, freshness rules, stable non-secret identifiers,
  reconnect behavior, credential-file metadata, and the telemetry-only
  capability boundary;
- the Home Assistant repository owns the read-only consumer implementation,
  entity presentation, dashboards, recorder policy, backup/restore, and
  HA-side troubleshooting, while conforming to this contract;
- the Home Assistant plan owns the broker account, secret value, Mosquitto
  ACL implementation, and VLAN/firewall policy; and
- deployment-specific values remain outside both tracked repositories.

Current repository:

```text
GitHub: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
tracked contract: docs/home-assistant-mqtt-contract.md
canonical fixtures: fixtures/mqtt/pod3-telemetry-v1-golden.json
current local checkout: /home/ubuntu/eight-sleep-pod3-local-control-handoff
```

The repository URL and tracked relative paths are durable. The local checkout
path is informational only.

## Non-Negotiable Capability Boundary

The first bridge is telemetry-only:

- Frozen UART is opened `O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC`;
- the descriptor's actual access mode is rechecked with `F_GETFL`;
- no UART write primitive, frame builder, command opcode, I2C operation,
  GPIO operation, service control, or MCU-update capability exists;
- the Pod MQTT client sends no `SUBSCRIBE` packet;
- there are no command topics, command callbacks, control entities, or
  dormant command handlers;
- MQTT authorization is a dedicated publish-only identity restricted to the
  eight exact topics in this contract;
- Pod bridge telemetry and event buffers are never persisted or queued for
  later replay; and
- no Home Assistant climate, switch, button, number, select, service, or
  control callback capable of actuation exists in `telemetry_only`.

The load-bearing MQTT actuation boundary is the Pod's structural absence of
subscriptions. Nothing published by Home Assistant or another broker client
can reach Frozen through this bridge. Broker ACLs and the HA integration's
absence of publishing are independent defense in depth; neither may replace
the Pod-side no-subscription property.

Receiving MQTT protocol acknowledgements such as `CONNACK`, `PUBACK`, and
broker TCP responses is not an MQTT subscription. The bridge must never
request application-topic delivery.

The HA integration must contain no MQTT publish call, command entity,
registered service, or control callback. Its repository must enforce those
absences mechanically. Do not add unused actuation code “for later.” Control
will use a separate component, credential/ACL decision, capability boundary,
contract revision, and safety review.

## Hard Secret And Identity Rules

Never commit or publish:

- MQTT password, token, private key, Wi-Fi credential, or session secret;
- raw UART frames or unfiltered diagnostic text;
- MCU/Pod serial, MAC address, hardware-information payload, or vendor
  identity;
- private LAN/VLAN address, subnet, router rule, or certificate private key;
  or
- raw occupancy or biometrics data.

The MQTT `node_id`, client ID, Home Assistant device identifier, and
ephemeral session ID must not derive from hardware identity, IP address, MAC
address, vendor serial, or display name.

Raw startup diagnostics are allowlisted into non-identifying event codes.
Unknown diagnostic strings are dropped and counted; they are never forwarded
verbatim.

## Deployment Configuration Outside Git

The future Pod implementation must load non-secret deployment settings from:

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
6. prove privilege cannot be regained;
7. start the continuously serviced read-only UART parser; and
8. only then create an MQTT client, create a network socket, or connect to
   the broker.

A long-running network client must never retain UID/GID `0`. If the UART
must be reopened after privilege drop, the process exits and the reviewed
supervisor starts a new bounded initialization; it does not regain privilege
in process. A broker reconnect reuses the already-open read-only UART
descriptor and never drains, closes, reopens, or resynchronizes a healthy
UART merely because MQTT changed state.

Exact service-account IDs and privilege-drop calls remain implementation
review details. Do not weaken UART or secret permissions globally to avoid
this boundary.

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
MQTT client ID:           eight_sleep_<node_id>_telemetry
Home Assistant device ID: eight_sleep_<node_id>
```

Changing the HA display name must not change either identifier. Changing
`node_id` is an explicit identity migration, not a routine configuration
edit.

### Ephemeral Session And Sequence Values

At each bridge-process start, generate a fresh random 128-bit lowercase hex
`session_id` from the kernel CSPRNG. It must not be persisted or derived from
device data.

`frame_seq` is an unsigned 64-bit integer:

- starts at `0` before UART synchronization;
- increments once for every complete CRC-valid Frozen frame accepted after
  synchronization, including frames not exposed as HA entities;
- never decreases within one `session_id`; and
- may skip between successive publications because not every frame has an
  MQTT topic.

`mqtt_connection_seq` starts at `0` and increments on each successful broker
connection within one process session.

At each successful `CONNACK`, capture the current `frame_seq` as
`mqtt_cutoff_frame_seq`. Only UART observations with
`frame_seq > mqtt_cutoff_frame_seq` may be published during that MQTT
connection. The tuple `(session_id, mqtt_connection_seq, frame_seq)`
distinguishes current observations without using hardware identity.

## Exact Pod Publish Topics

```text
<node_id> configured stable ID
<base>    eight_sleep/<node_id>/v1
```

No wildcard publish is allowed. The dedicated Pod identity may publish only
these eight exact topics after substitution:

| Topic | Purpose | QoS | Retain |
| --- | --- | ---: | --- |
| `<base>/availability/bridge` | MQTT client/process negative gate and LWT | 1 | yes |
| `<base>/availability/link` | current UART-link negative gate | 1 | yes |
| `<base>/availability/temperature` | current temperature-quality negative gate | 1 | yes |
| `<base>/status/bridge` | bridge/session/broker state heartbeat | 1 | no |
| `<base>/status/link` | UART/parser/temperature-quality heartbeat | 1 | no |
| `<base>/status/application` | currently observed MCU application identity | 1 | no |
| `<base>/telemetry/temperatures` | decoded valid temperature observation | 1 | no |
| `<base>/event/diagnostic` | allowlisted non-identifying diagnostic event | 1 | no |

There is no MQTT Discovery publication. The Pod credential cannot create or
redefine Home Assistant entities. The HA repository owns entity definitions.

There are no other publish topics in document contract `0.1.0-draft.11`.
Pump, fan, solenoid, valve, cap-water, flow, occupancy, raw frames, and
command topics are absent until their semantics and privacy boundaries are
separately reviewed. Adding one requires a contract revision and matching
ACL change.

## Retained Availability Is Negative-Only Evidence

Each availability topic has exact text payloads:

```text
online
offline
```

Before CONNECT, the bridge registers a QoS-1 retained LWT of `offline` on
`<base>/availability/bridge`. On graceful shutdown it publishes retained
`offline` for temperature, link, and bridge before DISCONNECT.

The bridge publishes retained bridge `online` after successful connection,
link `online` after a new post-cutoff healthy UART observation, and
temperature `online` after a new post-cutoff valid temperature observation.
These values describe Pod state for independent observers.

Home Assistant treats the topics asymmetrically:

- any exact `offline` payload, retained or live, immediately invalidates the
  corresponding gate;
- a malformed availability payload also invalidates that gate;
- a retained `online` payload is historical and never establishes current
  availability; and
- even a live `online` availability payload is not sufficient positive
  evidence. Positive recovery requires the corresponding complete,
  non-retained status or telemetry payload in the current HA MQTT connection
  generation.

Neither retained nor live `online` may clear an existing negative latch,
terminal tuple, session-change arm, retired identity, sequence tracker, or
high-water state. In particular, `bridge offline -> online -> late status`
remains terminal and armed exactly as it was immediately after `offline`.

This is a governing invariant for every current or future topic: retained
messages may provide only safe-direction negative evidence. Positive
availability, identity, or telemetry always requires complete, schema-valid,
non-retained evidence received in the current HA MQTT connection generation.
Adding a topic must preserve this asymmetry explicitly.

Temperature availability remains an independent retained negative gate by
deliberate choice. Its stale retained `online` value is harmless because HA
ignores it for positive recovery. Its retained `offline` value can invalidate
temperature promptly for HA or another strict consumer that was absent when
the fault occurred.

## Strict Wire-Byte And JSON Envelope

Every one of the eight HA subscriptions must call `mqtt.async_subscribe` with
`encoding=None`. The coordinator therefore receives bytes and owns the
complete decoding boundary. It must process every payload in this exact
order:

1. require a bytes payload;
2. reject zero bytes or more than `2048` bytes before decoding;
3. reject the UTF-8 BOM byte prefix `ef bb bf`;
4. decode once as strict UTF-8, with no replacement characters or fallback;
5. for availability topics, require the decoded value to be exactly
   `online` or `offline`; or
6. for JSON topics, parse exactly one complete object with the rules below.

An undecodable payload must reach the coordinator, invalidate the affected
current state, and increment the bounded HA malformed counter. Relying on
HA Core's default UTF-8 subscription decoding is forbidden because Core may
drop invalid bytes before the integration callback.

Every JSON payload:

- is strict UTF-8 without a BOM and is `1..2048` encoded bytes;
- is one top-level object with at most `32` keys;
- contains only JSON scalar values; arrays and nested objects are rejected;
- has no duplicate keys, NaN, Infinity, comments, or trailing data;
- uses the exact field names and types below;
- carries the exact `schema` value `pod3.telemetry.v1`;
- treats a JSON Boolean as a Boolean, never as an integer;
- contains no wall-clock timestamp or raw bytes; and
- is serialized compactly with stable key ordering for fixtures, while
  consumers must not depend on key order.

JSON number tokens must be parsed without first rounding through a binary
float, for example with `decimal.Decimal`. Literal `NaN`, `Infinity`, and
`-Infinity` are rejected, and every parsed non-integer number must be finite
with absolute magnitude no greater than `1e308`. This explicitly rejects
overflow tokens such as `1e309`, which Python's default JSON float conversion
otherwise turns into infinity.

Unknown additive scalar fields within `pod3.telemetry.v1` are ignored after
the envelope limits pass. An unknown structured field requires a new schema.
A missing required field, different schema, unknown enum, malformed
identifier, out-of-range value, or wrong known-field type invalidates the
affected current state. It must not be guessed.

Field-wide limits:

| Field family | Exact rule |
| --- | --- |
| `session_id` | lowercase ASCII matching `^[0-9a-f]{32}$` |
| `mqtt_connection_seq`, `status_seq`, `frame_seq`, counters, `uptime_s` | JSON integer `0..18446744073709551615`; Boolean rejected |
| age fields | JSON integer `0..3600000` milliseconds or `null` where specified |
| version/build strings | printable ASCII, length `1..64`, no control characters |
| Celsius values | finite JSON number, not Boolean; exact integer centidegrees after multiplying by `100`; final plausibility range remains a deployment gate |

Pod wall-clock time is not a freshness source. Freshness uses monotonic time,
current connection generation, message receipt, session identity, and
sequence values. Home Assistant records a local UTC
`last_fresh_message_received_at` entity attribute for human and diagnostic
inspection, but never uses it instead of monotonic deadlines and never
restores it. An HA event-loop stall can delay both message processing and
timer callbacks; the receipt attribute makes the last accepted evidence
observable after the loop recovers but cannot make an automation run during
the stall.

## Bridge Status Schema

Topic: `<base>/status/bridge`

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "status_seq": 2,
  "state": "running",
  "bridge_version": "reviewed-source-version",
  "uptime_s": 42,
  "mqtt_cutoff_frame_seq": 120,
  "broker_fault_total": 0,
  "last_broker_fault": "none",
  "diagnostic_event_drop_total": 0
}
```

Required fields:

| Field | Type and constraint |
| --- | --- |
| `schema` | exact string `pod3.telemetry.v1` |
| `session_id` | session identifier rule above |
| `mqtt_connection_seq` | integer `1..2^64-1` |
| `status_seq` | integer `1..2^64-1`, increasing independently for this status topic within the connection tuple |
| `state` | exact enum below |
| `bridge_version` | printable ASCII string, length `1..64` |
| `uptime_s` | integer `0..2^64-1` |
| `mqtt_cutoff_frame_seq` | integer `0..2^64-1` |
| `broker_fault_total` | saturating integer `0..2^64-1` |
| `last_broker_fault` | exact enum below |
| `diagnostic_event_drop_total` | saturating integer `0..2^64-1` |

`state` is one of:

```text
starting
running
fault
stopping
```

`last_broker_fault` is one of:

```text
none
connect_timeout
puback_timeout
transport_lost
protocol_error
```

`starting` and `fault` are complete schema-valid status observations. They
may establish or refresh the active identity and its high-water state, but
they keep bridge and all dependent readiness unavailable and do not arm a
session change. Only `running` establishes bridge readiness. `stopping`
uses the retirement rule below. A valid non-running state is not malformed
and does not increment the HA invalid-message counter.

Publish immediately after connection setup, immediately on a state or
diagnostic-counter change, and as a heartbeat no later than 30 seconds after
the preceding bridge-status publication while connected. Coalesce ordinary
changes so this topic is not published more than once per second.

For every status cadence in this contract, `publication` means completion of
the socket `send`/`sendall` handoff for the MQTT `PUBLISH` packet. It does not
mean the later `PUBACK`; that acknowledgement has its own independent
3.5-second deadline. A producer must not start the cadence clock before the
packet has been handed to the socket.

The plain transport bounds each MQTT `PUBLISH` socket handoff to 0.5 seconds
and aborts the connection if that bound expires. One authoritative monotonic
timestamp captured immediately after `sendall()` both starts cadence and
anchors the independent 3.5-second `PUBACK` deadline. The transport passes
that same timestamp to the coordinator; it must not resample either clock
after a scheduling pause.

For the ten-second link-status cadence, single-in-flight admission must
reserve both a lower-priority publication and the following link handoff.
After 4.5 seconds from the preceding link handoff, no new lower-priority
publication may be selected: pending lower-priority work causes link status
to publish first. With no such work, the link heartbeat is released at 8.5
seconds if no newer link status is already pending. These values derive from
one 3.5-second `PUBACK`, two 0.5-second handoffs, and a full one-second
scheduler margin. The publisher's condition wait is bounded by the earliest
status-release or event-expiry deadline rather than relying on a fixed poll
to notice the boundary. Availability-negative state retains its existing
fail-closed priority. The same protected tail suppresses keepalive `PINGREQ`;
an auxiliary network operation may not consume the reserved link budget.

Bridge, link, and application status use earliest-deadline-first service once
their bounded latest-state slots exist. Replacing an unsent status payload
must not move its service deadline. Bridge and application heartbeat slots
are released 12 seconds after their preceding handoff. At maximum accepted
transport timing, a link/lower-priority/link service cycle consumes eight
seconds plus one second of scheduler margin; two such cycles therefore
service simultaneous bridge and application heartbeats within their
30-second limits. Status work has priority over diagnostic events after
availability dependencies, while expired events remain drop-and-count.

`status_seq` starts at `0` when a new MQTT connection tuple is created and
increments before every bridge-status publication. The bridge must reconnect
before it would wrap.

`bridge_version` identifies reviewed bridge source, not MCU firmware.
`diagnostic_event_drop_total` is a saturating per-process counter and makes
event loss under broker pressure visible. `broker_fault_total` is also
per-process and appears on the first successful status after recovery.

## Link Status And Temperature-Quality Schema

Topic: `<base>/status/link`

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "status_seq": 2,
  "state": "healthy",
  "frame_seq": 123,
  "mqtt_cutoff_frame_seq": 120,
  "last_valid_frame_age_ms": 812,
  "last_temperature_frame_age_ms": 812,
  "temperature_quality": "valid",
  "temperature_frame_seq": 123,
  "crc_error_total": 0,
  "shape_error_total": 0
}
```

Required fields:

| Field | Type and constraint |
| --- | --- |
| `schema` | exact string `pod3.telemetry.v1` |
| `session_id` | session identifier rule above |
| `mqtt_connection_seq` | integer `1..2^64-1` |
| `status_seq` | integer `1..2^64-1`, increasing independently for this status topic within the connection tuple |
| `state` | exact enum below |
| `frame_seq` | integer `0..2^64-1` |
| `mqtt_cutoff_frame_seq` | integer `0..2^64-1`; must equal active bridge status |
| `last_valid_frame_age_ms` | age integer or `null` as specified below |
| `last_temperature_frame_age_ms` | age integer or `null` as specified below |
| `temperature_quality` | exact enum below |
| `temperature_frame_seq` | integer `0..2^64-1` or `null` as specified below |
| `crc_error_total` | saturating integer `0..2^64-1` |
| `shape_error_total` | saturating integer `0..2^64-1` |

`state` is one of:

```text
synchronizing
healthy
stale
fault
```

`temperature_quality` is one of:

```text
not_observed
settling
valid
unavailable
```

Before the first accepted frame, `frame_seq` is `0` and
`last_valid_frame_age_ms` is `null`. Before the first accepted temperature
frame, `last_temperature_frame_age_ms` and `temperature_frame_seq` are
`null`, and `temperature_quality` is `not_observed`.

Cross-field invariants:

- `frame_seq >= mqtt_cutoff_frame_seq`;
- `healthy` requires `frame_seq > mqtt_cutoff_frame_seq`, non-null
  `last_valid_frame_age_ms`, and age below `30000`;
- `stale` requires a non-null `last_valid_frame_age_ms` of at least `30000`;
- `not_observed` requires both temperature fields to be `null`;
- every other temperature quality requires both temperature fields to be
  non-null and `temperature_frame_seq <= frame_seq`; and
- `valid` requires `last_temperature_frame_age_ms < 35000`.

`synchronizing`, `stale`, and `fault` are complete schema-valid link
observations. They advance accepted status/frame/counter high-water state but
keep link and temperature readiness unavailable. Only `healthy` can
establish link readiness, and temperature still separately requires
`temperature_quality:"valid"`. A valid non-healthy state is not malformed
and does not increment the HA invalid-message counter. In particular, the
active tuple's `synchronizing` status is accepted while its bridge status is
still `starting`; it advances high-water state but cannot establish link
readiness before a fresh `running` bridge status.

This is the sole temperature-quality carrier. On a settling, unavailable, or
otherwise non-valid observation, the bridge must atomically:

1. clear any pending unsent valid-temperature slot;
2. record the new `temperature_quality` and `temperature_frame_seq`;
3. prioritize retained temperature `offline`; and
4. publish an updated link status.

A network worker must not later publish the superseded temperature slot.
Non-valid temperature payloads with null numeric fields are not published to
`telemetry/temperatures`.

Publish link status immediately on link or temperature-quality transition
and as a heartbeat no later than 10 seconds after the preceding link-status
publication. Coalesce ordinary changes so this topic is not published more
than once per second.

`status_seq` starts at `0` for this topic in each MQTT connection tuple and
increments before every link-status publication. The bridge must reconnect
before it would wrap.

Initial thresholds, based on the observed nominal ten-second telemetry set:

```text
Pod link stale: no new CRC-valid frame for 30 seconds
HA link-status deadline: 25 seconds
HA temperature deadline: 35 seconds
```

These are telemetry-health thresholds, not actuator deadman values. They
must be rechecked in an attended network/UART soak.

Any CRC or shape error after synchronization:

1. marks link `fault` and retained link/temperature availability `offline`;
2. invalidates current telemetry;
3. closes and restores the UART;
4. exits nonzero so a reviewed supervisor may start a new process and
   `session_id`; and
5. is never hidden by automatic resynchronization.

## Temperature Schema

Topic: `<base>/telemetry/temperatures`

Only a fully valid temperature observation is published:

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "frame_seq": 123,
  "quality": "valid",
  "left_c": 24.75,
  "right_c": 24.62,
  "heatsink_c": 24.93
}
```

Required fields:

| Field | Type and constraint |
| --- | --- |
| `schema` | exact string `pod3.telemetry.v1` |
| `session_id` | session identifier rule above |
| `mqtt_connection_seq` | integer `1..2^64-1`, matching active bridge status |
| `frame_seq` | integer `1..2^64-1`, strictly newer than active cutoff and last accepted temperature |
| `quality` | exact string `valid` |
| `left_c` | finite JSON number, not Boolean |
| `right_c` | finite JSON number, not Boolean |
| `heatsink_c` | finite JSON number, not Boolean |

Rules:

- units are degrees Celsius;
- numeric precision is at most `0.01 °C`, matching the observed centidegree
  representation;
- `quality` has the only permitted value `valid` on this topic;
- the known all-zero first startup frame is `settling` in link status and
  produces no temperature payload;
- a malformed/CRC-invalid frame produces no temperature payload;
- identical numeric samples are fresh only when carried by a strictly newer
  accepted `frame_seq`;
- gaps in `frame_seq` are allowed;
- a repeated temperature `frame_seq` is a QoS duplicate and does not refresh
  freshness;
- a regression is invalid and immediately invalidates current temperature;
- sensor-value variance is not a freshness test; and
- the exact numeric plausibility envelope is pending implementation review.

Until that envelope is approved, no live implementation may label a numeric
sample `valid`. This intentionally leaves FW-06 partially open.

Normal publication is once per accepted opcode-`0x41` temperature frame,
approximately every ten seconds in current evidence. There is no change-only
suppression.

## Application Status Schema

Topic: `<base>/status/application`

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "status_seq": 1,
  "frame_seq": 123,
  "quality": "observed",
  "version": "1.4.122",
  "build": "d5b41de*"
}
```

Required fields:

| Field | Type and constraint |
| --- | --- |
| `schema` | exact string `pod3.telemetry.v1` |
| `session_id` | session identifier rule above |
| `mqtt_connection_seq` | integer `1..2^64-1`, matching active bridge status |
| `status_seq` | integer `1..2^64-1`, increasing independently for this status topic within the connection tuple |
| `frame_seq` | integer `1..2^64-1`, newer than active cutoff |
| `quality` | exact string `observed` |
| `version` | printable ASCII string, length `1..64` |
| `build` | printable ASCII string, length `1..64` |

The build value is opaque observed identity. The retained Frozen firmware
evidence contains `d5b41de*`; the producer preserves the terminal `*` rather
than normalizing it away. This contract does not infer what the marker means.
Consumers compare the complete string for session stability. A build value
without the marker remains schema-valid.

The topic is non-retained. Publish only after the bridge observes application
identity in the current UART process session and a new frame newer than the
current MQTT cutoff. Do not fill it from Git, an earlier capture, a cached
file, bundled update payload, or expected configuration.

`frame_seq` is the latest accepted application-frame freshness witness used
for this publication; it need not be the original startup-banner frame.
Version/build may be retained only in process memory within the same UART
process session. A post-cutoff frame is required before using that
current-session identity after MQTT reconnect.

Publish immediately when identity becomes observed and as a heartbeat no
later than 30 seconds after the preceding application-status publication.
If the bridge attaches after the startup banner and has no current-process
observation, publish nothing and leave the HA entity unavailable. Never
publish hardware-information diagnostics.

`status_seq` starts at `0` for this topic in each MQTT connection tuple and
increments before every application-status publication. The bridge must
reconnect before it would wrap.

## Diagnostic Event Schema

Topic: `<base>/event/diagnostic`

```json
{
  "schema": "pod3.telemetry.v1",
  "session_id": "0123456789abcdef0123456789abcdef",
  "mqtt_connection_seq": 1,
  "frame_seq": 123,
  "event_id": "0123456789abcdef0123456789abcdef:123:fdc1004_config_write_failed",
  "event_type": "fdc1004_config_write_failed",
  "severity": "warning"
}
```

Required fields:

| Field | Type and constraint |
| --- | --- |
| `schema` | exact string `pod3.telemetry.v1` |
| `session_id` | session identifier rule above |
| `mqtt_connection_seq` | integer `1..2^64-1`, matching active bridge status |
| `frame_seq` | integer `1..2^64-1`, newer than active cutoff |
| `event_id` | exact `<session_id>:<frame_seq>:<event_type>` string |
| `event_type` | exact enum below |
| `severity` | exact string `warning` |

Allowed `event_type` values:

```text
fdc1004_config_write_failed
capwater_unavailable
flowrate_unavailable
tec_right_locked_pump
```

`severity` is exactly `warning` in this schema.

Required interpretation:

- events are observations, not persistent state;
- absence of an event means only “not observed in this bridge session”;
- `capwater_unavailable` does not mean dry or safe;
- `flowrate_unavailable` does not mean zero flow;
- `tec_right_locked_pump` proves only the observed right-side startup
  interlock and is not complete TEC safety coverage;
- raw diagnostic text is never published;
- each `(session_id, frame_seq, event_type)` is emitted at most once; and
- QoS 1 is at-least-once, so HA deduplicates by `event_id`.

A byte-identical repeated `event_id` is a QoS duplicate: ignore it without
refreshing the diagnostic sensor or freshness. An equal ID with different
wire bytes, a mismatched active identity, or a frame at/before the active
cutoff is rejected, dropped, and increments the saturating HA-local
invalid-message counter exactly once. None of those paths changes the
accepted event-ID set or diagnostic frame high-water.

The Pod bridge never retains an event, writes it to disk, or replays it. At
most one event may wait for publishing and at most one QoS-1 packet may be in
flight globally. An event must begin publishing within two seconds of its
UART observation. If the event slot is occupied, the broker is not ready,
the deadline expires, or its PUBACK fails, drop the event and increment
`diagnostic_event_drop_total`.

## Pod MQTT Concurrency, Deadlines, And Non-Replay

The UART reader and parser are independent of the MQTT publisher:

- the UART reader continuously drains the already-open descriptor and never
  awaits DNS, connect, publish, PUBACK, backoff, or any network operation;
- the publisher receives state through one bounded overwrite-only latest
  slot per state topic, never through a FIFO queue;
- replacing a slot discards the older unsent state;
- availability-negative changes have priority over ordinary state;
- events use only the bounded prompt-delivery slot above;
- no payload is written to disk for retry; and
- no pre-reconnect observation may be published after reconnect.

There is at most one QoS-1 packet in flight. The publisher is an asynchronous
state machine; waiting for a PUBACK must never block UART reading.

Exact initial network deadlines:

```text
TCP/MQTT connect through CONNACK: 10 seconds
each MQTT PUBLISH socket handoff:  0.5 seconds
every QoS-1 PUBACK:                3.5 seconds
event admission-to-publish:       2 seconds
```

On connect or PUBACK timeout, transport loss, or MQTT protocol error:

1. classify and increment the broker fault without classifying a UART fault;
2. forcibly close the MQTT transport so the LWT remains the crash backstop;
3. discard all application slots and in-flight/pending publish state;
4. destroy the MQTT client object;
5. continue servicing and validating UART;
6. reconnect with exponential backoff `1, 2, 4, 8, 16, 32, 60` seconds,
   capped at 60 seconds with bounded jitter; and
7. create a fresh MQTT client object before the next attempt.

Recreating the client object is mandatory; the implementation may not rely
on an unproven library claim that queued or in-flight QoS messages were
forgotten.

At every successful `CONNACK`:

1. increment `mqtt_connection_seq`;
2. capture `mqtt_cutoff_frame_seq`;
3. clear all state/event slots and any prior connection readiness;
4. publish retained link `offline` and receive bounded PUBACK;
5. publish retained temperature `offline` and receive bounded PUBACK;
6. publish immediate bridge `starting` status;
7. publish retained bridge `online` and receive bounded PUBACK;
8. publish immediate link `synchronizing` status and receive bounded PUBACK;
9. wait for a newly accepted frame with
   `frame_seq > mqtt_cutoff_frame_seq`;
10. publish fresh bridge `running` status;
11. publish fresh link status and retained link `online`;
12. publish application status only after the current-process identity and a
    post-cutoff frame are both established; and
13. publish temperature only from a post-cutoff valid observation, followed
    by retained temperature `online`.

The link `synchronizing` publication is intentionally the final preamble
item. Retained bridge `online` is negative-only evidence at the HA consumer
and cannot establish readiness, while retained link and temperature remain
`offline`. Publishing `synchronizing` last therefore weakens no freshness
gate and anchors the first post-cutoff
`bridge running -> link healthy` chain inside the ten-second link cadence
even when every preamble handoff and PUBACK consumes its complete bound.

The first `bridge running` publication may proceed directly only while no
more than the derived 4.5-second lower-priority admission interval has
elapsed since the most recent link-status handoff. Above that boundary, the
producer first publishes and acknowledges another non-running link
`synchronizing` cadence barrier. The barrier cannot establish link or
temperature readiness. It refreshes the unavailable link observation before
the ordering-critical
`bridge running -> link healthy` chain, whose maximum accepted handoff gap
from that barrier is eight seconds. This rule covers a first post-cutoff
frame observed after the fixed preamble as well as one observed during it;
the producer must not make first-frame timing choose between bridge-before-
link ordering and the ten-second link cadence.

Before constructing the barrier, the producer atomically discards any unsent
link-online, temperature-online, or numeric-temperature slots derived from
the first frame. It does not enqueue redundant offline publications: the
fixed preamble already received PUBACKs for retained link and temperature
`offline`, and no dependent positive can have been published before the
first bridge-running ACK. After the barrier, current observations may
repopulate overwrite-only slots, but ordinary dependency ordering still
withholds them until bridge `running` is acknowledged.

The UART is not drained, closed, reopened, or resynchronized on MQTT
reconnect. The cutoff separates current publication eligibility while the
reader remains synchronized and prevents a broker problem from masquerading
as a UART problem.

On clean shutdown:

- publish retained temperature `offline`;
- publish retained link `offline`;
- publish a final non-retained bridge `stopping` status if the connection is
  usable;
- publish retained bridge `offline`;
- receive bounded QoS-1 acknowledgements while possible;
- restore and close UART;
- disconnect MQTT; and
- send no subsystem command.

## HA-Owned Read-Only Integration

The Pod publishes no Discovery payload. A small tracked HA custom integration
owns entity definitions and consumes this contract using the exported
Home Assistant MQTT APIs:

```text
mqtt.async_subscribe
mqtt.async_subscribe_connection_status
mqtt.is_connected
mqtt.ReceiveMessage
```

The integration uses only ordinary `SensorEntity` and `BinarySensorEntity`
classes. It must not use or inherit `EventEntity`, `RestoreEntity`,
`RestoreSensor`, or another state-restoring class. `EventEntity` is
specifically forbidden because HA `2026.7.1` implements it as a
`RestoreEntity` and restores its last event.

The diagnostic topic is represented by a plain, non-restoring
`SensorEntity` named as a last diagnostic observation, not as a current fault.
Its state is the allowlisted `event_type`; its attributes are the sanitized
`event_id`, `severity`, `frame_seq`, and HA-local receipt time. It begins
unavailable, clears on every HA generation change, never adopts recorder or
restore state, and becomes available only after a fresh current-generation
event.

The Pod no-disk rule applies to the Pod bridge's queue and retry behavior.
HA Recorder may retain the already-sanitized diagnostic sensor's historical
rows only under the owner-controlled HA-08 recorder policy; the integration
itself uses no storage or restore API. Until HA-08 is explicitly decided,
the diagnostic-observation entity must be excluded from Recorder. Recorder
history never establishes current state.

The integration:

- subscribes once to each of the eight exact topics through one coordinator,
  not once per entity;
- requests `encoding=None` on all eight subscriptions and validates raw bytes
  itself;
- publishes nothing;
- registers no service or command/control entity;
- performs no UART, Pod SSH, or network action other than receiving through
  HA's existing MQTT client;
- initializes every entity unavailable before first addition to HA; and
- exposes no current numeric state restored from recorder or entity cache.

### Synchronous Connection-Generation Coordinator

One coordinator owns all MQTT callbacks, parsing, identity, sequence,
deadlines, and entity updates.

The integration manifest must contain the exact dependency:

```json
{
  "dependencies": ["mqtt"]
}
```

Setup is transactional. It has two nested ownership scopes:

- the Pod config-entry scope owns the coordinator, entities, timers,
  temporary `hass.data`, platform forwarding, and one listener attached to
  the exact MQTT `ConfigEntry`; and
- the current-MQTT-client scope owns the removal handle for one global MQTT
  connection-status dispatcher listener and the eight exact topic-subscription
  unsubscribe callbacks returned by that client. Grouping both in this cleanup
  scope does not make them the same HA resource type.

The Pod setup transaction:

1. requires exactly one MQTT config entry and records that entry's stable
   `entry_id`; zero or multiple MQTT entries fail closed before entities are
   added;
2. constructs the coordinator and entities in unavailable `setting_up`
   lifecycle state; callbacks may synchronously apply negative state, but
   positive evidence cannot be applied before setup commits;
3. registers a bounded synchronous listener through the MQTT config entry's
   public `async_on_state_change` API and immediately puts its removal
   callback on the Pod-scope cleanup stack;
4. synchronously inspects the same entry's state after listener registration,
   with no `await` between those operations;
5. if MQTT is `LOADED`, transactionally acquires current-client resources:
   register the MQTT connection-status handler, immediately seed it with
   `mqtt.is_connected(hass)` with no intervening `await`, then register each
   exact topic with `encoding=None`; put every returned cleanup callback on
   the current-client cleanup stack immediately after acquisition;
6. sets `subscriptions_registered` only after all eight registrations
   succeed;
7. registers every timer cancellation and temporary `hass.data` entry with
   the Pod cleanup stack immediately when created;
8. forwards/adds the ordinary entity platforms while every entity remains
   unavailable, registering platform unload/removal immediately after each
   successful boundary; and
9. only after every boundary succeeds, marks the coordinator `running` and
   transfers both cleanup stacks to the config-entry unload path.

If current-client acquisition, subscription 1 through 8, entity forwarding,
entity addition, timer creation, or any later setup step fails, setup must
synchronously mark the coordinator `stopped`, advance/clear its generation
and state, cancel all timers, invoke every acquired cleanup in reverse order,
unload every partially forwarded platform/entity, remove temporary
`hass.data`, and only then re-raise the original exception. Cleanup is
idempotent and callbacks require lifecycle state `setting_up` or `running`
and recheck generation before applying work. Positive callbacks additionally
require `running` and `subscriptions_registered`. A retry therefore cannot
coexist with an orphan callback or a duplicate coordinator.

Normal Pod-integration unload first removes the MQTT-entry state listener so
it cannot schedule reacquisition, then uses the same idempotent cleanup path.
Tests must inject a failure after every acquisition and forwarding boundary
and prove zero surviving subscriptions, listeners, timers, entities, or
coordinator data before a retry.

#### MQTT Config-Entry Reload Ownership

HA `2026.7.1` preserves MQTT subscriptions across an MQTT config-entry reload
by copying the old client's tracked subscriptions into the replacement
client. An unsubscribe callback returned by the old client remains bound to
that old client; it cannot later remove the copied subscription. The Pod
integration must therefore detach before HA takes that snapshot, not merely
react to a later MQTT connected/disconnected signal.

The MQTT-entry state listener is load-bearing and must behave as follows:

1. On `UNLOAD_IN_PROGRESS`, synchronously and before returning from the state
   callback:
   - increment and clear the HA connection generation;
   - make every Pod entity unavailable;
   - cancel all current-generation timers;
   - invoke and clear the current client's eight unsubscribe callbacks;
   - remove and clear the current MQTT connection-status listener; and
   - mark current-client resources detached while leaving the MQTT-entry
     state listener itself registered.
2. Because detachment completes before MQTT's own unload coroutine snapshots
   tracked subscriptions, the old subscription set contributed by this
   integration must be empty and cannot be restored into the replacement
   client.
3. `SETUP_ERROR`, `SETUP_RETRY`, `NOT_LOADED`, and every state other than
   `LOADED` remain fail closed: zero newly acquired current-client
   subscriptions, zero positive readiness, and unavailable entities. The
   integration does not attempt to repair or reuse a partly unloaded MQTT
   client.
4. `FAILED_UNLOAD` is a terminal in-process state in HA `2026.7.1`.
   `ConfigEntryState.FAILED_UNLOAD` is non-recoverable, and the public
   `async_reload()` path raises `OperationNotAllowed`. The Pod integration
   remains detached and unavailable for the rest of that HA process, rejects
   any attempted in-process reacquisition, and requires a controlled HA
   restart.
5. Only after a successful unload may a later `LOADED` state for the same
   recorded MQTT entry schedule exactly one lifecycle-token-tagged
   reacquisition transaction. It creates a fresh MQTT connection-status
   listener, synchronously seeds it, and registers all eight exact
   subscriptions against the replacement client. Positive evidence stays
   blocked until all eight registrations commit.
6. Any reacquisition failure reverses every resource acquired in that
   attempt and remains unavailable. A later explicit successful MQTT reload
   or Pod-integration reload may retry only from a recoverable HA config-entry
   state; no automatic loop accumulates callbacks.
7. Every scheduled reacquisition captures and rechecks the Pod lifecycle
   token, MQTT entry ID, and detach generation before and after any await.
   An obsolete task must leave no resource behind.

Every detach callback is invoked independently even if another callback
raises. A detach failure is recorded, positive callbacks remain generation
and lifecycle gated, no current-process reacquisition is permitted, and a
controlled HA restart is required. The design does not rely on an exception
escaping the config-entry state callback: HA logs and suppresses exceptions
from `async_on_state_change` listeners.

That terminal condition belongs to the HA process, not to one Pod config-entry
load. A later Pod-integration unload must remove every resource it still owns
but must not clear `restart_required`, the detach-error count, the orphan
record, or any still-live failed callback/subscription. Pod setup, MQTT
replacement-client load, and partial reacquisition all remain rejected until
a process restart destroys the orphan. Only that process-restart boundary may
clear the terminal latch and permit a clean setup.

The two detach-failure continuations are distinct and must not be conflated:

- a failed topic unsubscribe leaves one old-client topic subscription eligible
  for HA's `subscriptions_to_restore` snapshot; if copied into the replacement
  client, the orphan subscription remains inert until restart; but
- a failed connection-status-listener removal leaves one global dispatcher
  callback. It is not a topic subscription, is not part of
  `subscriptions_to_restore`, and cannot create a copied C2 topic
  subscription. After C2 loads there must still be zero Pod topic
  subscriptions, no reacquisition, and one lifecycle/generation-gated orphan
  dispatcher callback until restart.

This entry-state listener is distinct from the MQTT connection-status
listener. The former owns client replacement; the latter owns broker
connection generations only while attached to one current client.

Required lifecycle tests simulate both:

```text
MQTT C1 loaded with 8 subscriptions
  -> UNLOAD_IN_PROGRESS synchronously removes all 8 before snapshot
  -> MQTT C2 LOADED acquires exactly 8
  -> Pod integration unload removes C2's 8
  -> Pod integration retry acquires exactly 8, with one coordinator

MQTT C1 loaded with 8 subscriptions
  -> UNLOAD_IN_PROGRESS removes all 8
  -> FAILED_UNLOAD leaves zero subscriptions and unavailable entities
  -> public in-process reload is rejected
  -> controlled HA restart destroys the old listener/coordinator
  -> clean C2 setup acquires exactly 8

MQTT C1 loaded with 8 subscriptions
  -> connection-status-listener removal alone fails
  -> all 8 topic subscriptions are removed before snapshot
  -> C2 loads with 0 Pod topic subscriptions and 1 inert global listener
  -> no in-process reacquisition occurs
  -> controlled HA restart destroys the orphan
  -> clean C3 setup acquires 1 listener and exactly 8 subscriptions
```

On the successful path, no old-client callback may fire after replacement,
and no Pod subscription may remain eligible for HA's
`subscriptions_to_restore` set. A callback whose unsubscribe operation
itself fails is the explicitly exceptional path above: it remains
lifecycle-gated and forces process restart rather than being treated as a
successful reload.
Failure-injection tests must also cover each detach callback, Pod unload while
a reacquisition task is scheduled, MQTT unloading again during partial
reacquisition, and failure after the connection listener and after each of
subscriptions `1..8`. Every obsolete or partial path remains unavailable and
must either roll back to zero resources or require the controlled restart
boundary above. The connection-listener failure must have its own
post-replacement/restart scenario; it cannot reuse a topic-subscription orphan
count.

Every broker disconnect, reconnect, custom-integration reload, MQTT-client
detach/reacquire, or initial connected seed increments an HA-local connection
generation and synchronously clears:

- current values and attributes;
- active Pod session/connection identity;
- bridge, link, temperature, and application readiness;
- per-topic sequence trackers, connection high-water value, retired-session
  set, and deduplication state;
- every `last_fresh_message_received_at` value; and
- all generation-tagged timers.

The connection callback remains bounded and synchronous so the clear occurs
before Core resubscribes and retained messages arrive. Subscription callbacks
are also bounded and synchronous. If work is ever offloaded, it captures the
generation and rechecks it before applying a result.

Expose separate diagnostic states for:

```text
HA MQTT client connected
all eight subscriptions registered
current-generation delivery ready
Pod bridge heartbeat/transport health
UART/parser health
temperature quality/freshness
application identity freshness
broker fault and dropped-event counters
HA malformed/sequence diagnostic count
last fresh HA-local receipt time per current entity/gate
```

A plain broker connection never makes Pod telemetry available.

### Retained Replay And Positive Recovery

`ReceiveMessage.retain` is authoritative:

- exact availability `offline`, whether retained or live, invalidates the
  corresponding gate immediately;
- retained `online` is ignored as positive evidence;
- any retained JSON status, application identity, telemetry, or event is
  ignored as positive evidence;
- a valid non-retained bridge status adopts the active
  `(session_id, mqtt_connection_seq)` and proves current-generation delivery;
- a valid non-retained link status must match that active identity;
- temperature and application status must be non-retained, match the active
  identity, and arrive only after their prerequisite gates; and
- a later negative indication always invalidates immediately.

The coordinator must inspect the real `ReceiveMessage.retain` flag on every
delivery; HA Core does not filter retained messages for the integration.
Wire-byte, UTF-8, JSON, and topic-schema validation occurs before a message can
be accepted or used as positive evidence. A malformed retained payload is
therefore still fail-closed for its affected state rather than being silently
treated as a harmless valid retained positive. After successful validation,
the exact retained sequence
`bridge running -> link healthy -> temperature valid` must leave a clean
coordinator with no active tuple and every readiness gate false.

The shared fixture must execute all three live `online` availability
deliveries with `retain:false`, because a retained broker value delivered to
an already-established subscription can carry `retain:false`. Those live
values remain negative-gate metadata and cannot establish readiness. It must
also execute retained link `online`, a retained diagnostic event, and a
malformed retained status payload; the malformed payload must invalidate and
increment diagnostics before retained-positive suppression is considered.

An accepted non-retained `running` bridge status clears the bridge-negative
latch for that active tuple. An accepted non-retained `healthy` link status
clears the link-negative latch. An accepted strictly newer valid temperature
clears the temperature-negative latch. No other message clears those latches,
and each clear is scoped to the current HA generation and active tuple.

The bridge, link, and temperature retained topics are negative gates, not
positive availability sources. Their stale retained `online` values cannot
re-arm an entity after HA start or broker reconnect.

### Cross-Topic Identity And Sequence State Machine

Only a complete, non-retained bridge-status message may adopt an active
`(session_id, mqtt_connection_seq)`.

The coordinator tracks one active tuple, terminal state for that tuple,
session-change arming and its reason, retired session IDs, and process-session
high-water state within each HA connection generation.

Session-scoped high-water state survives every accepted increase of
`mqtt_connection_seq` for the same `session_id`. It includes:

- greatest accepted `mqtt_connection_seq`;
- greatest accepted `mqtt_cutoff_frame_seq`;
- greatest accepted UART `frame_seq` observed on link, temperature,
  application, or diagnostic-event messages;
- greatest accepted `uptime_s`, `broker_fault_total`,
  `diagnostic_event_drop_total`, `crc_error_total`, `shape_error_total`, and
  non-null `temperature_frame_seq`;
- stable `bridge_version`; and
- once observed, stable application `version` and `build`.

Only per-topic `status_seq`, raw-payload deduplication, readiness, and
connection-specific deadlines reset on a valid same-session connection
advance. Process-session high-water state does not reset. It resets only on
HA MQTT generation reset or adoption of a genuinely different process
session.

Lower connection sequences in the active session are implicitly retired by
the connection high-water and require no growing tuple set. The
retired-session set is capped at `64` entries. If the cap would be exceeded,
the coordinator fails closed with all Pod entities unavailable until the
next HA MQTT generation; it never evicts an old session and thereby permits
rollback. A sticky `retired_session_overflow` condition records this state.
While set, no bridge status—including a newer heartbeat from the previously
active tuple—may establish readiness or change active/retired identity or
high-water state. Exact negative evidence and malformed-message accounting
remain safe to process. Only destruction of the coordinator at generation
reset clears the condition.

Tuple adoption and recovery are exact:

1. With no active tuple at the start of an HA generation and no retired-set
   overflow, the first complete valid non-retained bridge status may
   establish one.
2. Within the active `session_id`, an equal connection sequence refers to
   the active tuple and is processed by the bridge `status_seq` rule below
   only if that tuple is not terminal.
3. A strictly greater same-session `mqtt_connection_seq` is a candidate
   connection advance. Before adoption, its bridge payload must preserve
   every session-scoped bridge high-water and its
   `mqtt_cutoff_frame_seq` must be both non-decreasing and at least the
   greatest UART `frame_seq` already accepted in that process session.
   Failure invalidates bridge and dependent readiness but leaves the active
   tuple and all high-water state unchanged. Success terminalizes the older
   connection, clears connection-specific state, establishes the newer
   tuple, and preserves all process-session high-water state.
4. A connection sequence below the active high-water value, a message from a
   retired session, or an equal-sequence message for a terminal tuple can
   never be adopted in that HA generation. It invalidates bridge and
   dependent readiness but leaves active/retired identity and high-water
   state unchanged.
5. Exact bridge availability `offline` immediately invalidates bridge and
   dependent readiness, terminalizes the active connection tuple, and arms
   a session change with reason `offline`. A later status from that exact
   tuple cannot clear the negative latch even with a greater `status_seq`.
   Neither retained nor live bridge `online` clears the terminal flag or
   arm.
   Recovery of the same process session requires a strictly greater
   `mqtt_connection_seq` satisfying rule 3. A different session may also be
   adopted while this arm remains active.
6. An accepted current-tuple bridge `stopping` status terminalizes the
   connection, retires the entire current `session_id`, clears the active
   tuple, and arms a session change with reason `stopping`. No later
   connection sequence from that session can be adopted in the HA
   generation; only a non-retired different session may establish a new
   tuple.
7. Bridge-heartbeat expiry invalidates bridge and dependent readiness and
   arms a session change with reason `deadline`, but does not terminalize the
   current tuple or retire its session. A strictly newer valid `running`
   heartbeat from that same tuple recovers it and synchronously disarms the
   deadline arm. After disarm, a delayed different-session status cannot be
   adopted; it invalidates readiness, adds that rejected foreign session to
   the bounded retired set, and leaves the recovered active identity and
   high-water state unchanged. Retiring the rejected ID prevents a later
   deadline arm from making the same delayed process eligible.
8. A different `session_id` may become authoritative only when no tuple has
   yet been adopted in the generation or while an explicit `offline`,
   `stopping`, or still-active `deadline` arm permits it. Adoption retires
   the prior session if it was not already retired, clears all dependent and
   old-session state, then initializes new process-session high-water state
   from the candidate. A complete valid foreign-session candidate received
   without such permission is retired and rejected; bounded-set overflow
   fails closed.
   A permitted new session's complete valid `starting` status adopts that
   identity immediately, retires the old session, clears dependent state,
   and initializes its high-waters while every readiness gate remains false.
   Its matching `synchronizing` link status may advance link high-waters
   before bridge readiness; only its later `running` bridge status can
   establish bridge readiness. This applies identically to `offline` and
   still-active `deadline` arms.
9. A malformed, conflicting, regressed, or fault-state bridge payload
   invalidates bridge and dependent readiness but does not arm a session
   change. A missing LWT can therefore delay legitimate new-session adoption
   until the old bridge deadline expires, which is a deliberate fail-closed
   outcome.

The producer maintains an independent `status_seq` for bridge, link, and
application status within each MQTT connection tuple. For each topic, HA
records the last accepted sequence and raw payload:

- the first valid value may be any integer `1..2^64-1`, because HA may attach
  after earlier publications;
- a greater value is accepted and refreshes that topic's deadline; gaps are
  allowed;
- an equal value with byte-identical payload is a QoS-1 duplicate and is
  ignored without refreshing freshness;
- an equal value with different bytes is a conflicting duplicate and
  invalidates the affected state;
- a lower value is a regression and invalidates the affected state; and
- malformed, conflicting, or regressed status increments the bounded
  HA-local diagnostic counter.

Across accepted greater status sequences in the same tuple:

- bridge `mqtt_cutoff_frame_seq` is immutable, while `uptime_s`,
  `broker_fault_total`, and `diagnostic_event_drop_total` never decrease;
- link `mqtt_cutoff_frame_seq` is immutable, while `frame_seq`,
  `crc_error_total`, `shape_error_total`, and any non-null
  `temperature_frame_seq` never decrease; and
- application `frame_seq` never decreases, while `version` and `build` remain
  identical within one process session.

A violation is a schema/state regression and invalidates the affected gate
without rolling back any tracker. It increments the same bounded HA-local
diagnostic counter. This includes bridge connection/high-water regression,
link frame/counter regression, and application frame or immutable-identity
regression. Schema-valid `starting`, `fault`, `synchronizing`, or `stale`
states are not regressions merely because they keep readiness unavailable.

Across a valid same-session connection advance, the new connection begins
fresh per-topic `status_seq` trackers, but every session-scoped high-water
above remains load-bearing. In particular:

- a reconnect cannot lower the cutoff below a frame HA already accepted;
- bridge uptime/fault/drop counters cannot restart at zero;
- link error and temperature-frame counters cannot regress;
- an earlier frame cannot become fresh merely because the connection number
  increased; and
- application version/build cannot change without a new process
  `session_id`.

A candidate connection or dependent payload that violates these rules is
consumed only as invalid evidence: it cannot advance identity, clear a
negative latch, reset a high-water, or make an older frame eligible.

Bridge invalidation also invalidates every dependent gate. Link invalidation
also invalidates temperature. Application invalidation clears only current
application readiness and displayed state; it does not clear the
session-scoped version/build high-water. None of these errors resets a
sequence tracker or makes an older tuple eligible.

For the active tuple:

- link status must match both identity values and its status-sequence rule;
- application status must match both identity values and its
  status-sequence rule;
- temperature must match both values and arrive after fresh `running` bridge
  status and fresh `healthy` link status;
- a temperature `frame_seq` must be strictly greater than the last accepted
  temperature sequence;
- an equal temperature sequence with byte-identical payload is a QoS-1
  duplicate and is ignored without refreshing freshness;
- an equal temperature sequence with different bytes, or a lower sequence,
  invalidates current temperature and increments the HA diagnostic counter;
- gaps are allowed;
- event IDs are deduplicated within the active tuple; an equal ID with
  byte-identical payload is ignored without refreshing the diagnostic
  observation, while an equal ID with different bytes is dropped and
  increments the saturating HA-local invalid-message counter;
- a diagnostic event with mismatched active identity or a frame at/before
  the active cutoff is dropped and increments that same counter without
  changing the accepted event ID set or frame high-water; and
- a mismatched dependent identity invalidates the affected dependent gate
  rather than being queued for later.

Required executable rollback fixtures include:

- `A -> B -> late A`: after B is accepted, late A invalidates readiness
  without re-adopting A or clearing B from active/retired tracking;
- `A/connection 1 with frame high-water -> regressed A/connection 2`:
  connection 2 is not adopted and cannot reset process-session state;
- `A -> offline -> late same-tuple A`: the late status cannot clear the
  negative latch; only a valid higher connection or permitted new session
  can recover;
- `A -> offline -> live online -> retained online -> late same-tuple A`:
  neither positive availability delivery changes the terminal tuple or
  offline arm, and late A remains rejected;
- `A -> offline/deadline -> B starting -> B synchronizing -> B running`:
  B is adopted unavailable at `starting`, A is retired, synchronization
  advances without readiness, and only `running` establishes bridge
  readiness;
- `A -> deadline -> newer A recovery -> delayed B`: A recovery disarms the
  deadline arm, so B is not adopted; and
- `A -> stopping -> higher-connection A`: all A connections remain retired,
  while a valid different session may be adopted.

Every fixture step records machine-readable expected post-step values for
the identity, arming/terminal state, readiness, high-water,
status-sequence, refresh-count, or lifecycle fields that the step can affect.
A prose-only `required_result` or case-ID inventory is not sufficient.

Messages received before all subscription registrations complete may
invalidate through exact negative availability, but cannot supply positive
evidence. They are not buffered; bounded heartbeats provide recovery.

### HA-Owned Freshness Timers

All deadlines use HA monotonic time and capture both HA generation and active
Pod identity. An old timer callback must recheck both before changing state.

Initial deadlines:

```text
bridge status:      65 seconds after a valid live bridge heartbeat
link status:        25 seconds after a valid live link heartbeat
temperature:        35 seconds after a strictly newer valid temperature
application status: 65 seconds after a valid live application heartbeat
```

Temperature is available only while all are true:

1. HA MQTT is connected;
2. all exact subscriptions are registered;
3. a fresh non-retained bridge status established the active tuple and its
   state is `running`;
4. a fresh non-retained link status matches the tuple, reports `healthy`,
   reports `temperature_quality:"valid"`, and remains inside its deadline;
5. a fresh non-retained valid temperature matches the tuple and has a
   strictly newer `frame_seq`; and
6. no later retained/live negative gate or malformed affected payload has
   invalidated it.

`link state == "healthy"` and `temperature_quality == "valid"` are separate
load-bearing facts. A healthy link carrying `settling`, `not_observed`, or
`unavailable` may establish UART-link health, but it must synchronously clear
temperature readiness. A later otherwise-valid temperature payload cannot
establish temperature readiness until a newer accepted current-tuple link
status reports `temperature_quality:"valid"`. Temperature telemetry never
overrides the quality gate by itself.

Malformed bridge, link, or temperature payloads immediately invalidate the
affected current state and increment a saturating HA-local diagnostic
counter capped at `2^64-1`. Malformed application status invalidates
application identity.
Malformed events are dropped and counted without invalidating temperatures.

Each accepted positive bridge, link, temperature, application, or diagnostic
observation sets that entity/gate's HA-local UTC
`last_fresh_message_received_at` attribute at callback receipt. A duplicate,
retained positive, malformed payload, or regressed sequence does not update
it. The attribute is cleared on generation reset and setup/unload failure and
is diagnostic only; all enforcement continues to use monotonic time.

### HA Load, Unload, And Upgrade Failure

If the custom integration fails to import, set up, reload, or remain
compatible after an HA upgrade, its entities must be absent or unavailable.
They must never remain as live-looking restored values. Unload clears state
and timers before unsubscribing.

The focused integration suite must run against every proposed HA version
before upgrade. Historical recorder rows may remain visible as history, but
current entity state starts unavailable.

## Shared Golden Fixtures And Compatibility

The canonical cross-repository fixture set is:

```text
fixtures/mqtt/pod3-telemetry-v1-golden.json
fixture format: pod3.telemetry.golden.v9
wire schema: pod3.telemetry.v1
```

It contains valid and deliberately invalid exact wire bytes. Each case uses
exactly one of:

- `payload_utf8` for literal UTF-8 text;
- `payload_hex` for arbitrary bytes, including undecodable UTF-8 and BOM
  cases; or
- `payload_utf8_fill` for a deterministic prefix/repeated-ASCII-byte/suffix
  construction used at exact byte boundaries.

The fixture currently contains `100` exact cases, `44` ordered scenarios, and
the same `8` exact topic suffixes. It covers duplicate keys, malformed JSON,
invalid UTF-8, BOM,
`2048/2049` byte payloads, `32/33` object keys, non-finite constants,
exponent overflow, Boolean-as-integer values, unsigned-integer boundaries,
centidegree precision (including a Decimal-sensitive accepted value),
identity rollback, process-session high-water preservation from link,
temperature, application, and diagnostic-event frames, terminal and armed
recovery paths, per-status deduplication/conflict/frame-regression, MQTT
config-entry subscription ownership, `FAILED_UNLOAD` restart recovery, and
retained/live treatment. It also composes positive availability after a
negative latch with both an empty and a nonempty retired-session set,
fully primed new-process startup under both offline and deadline arms,
primed dependent-state clearing on bridge fault, and diagnostic-event
duplicate/conflict/rejection accounting that preserves the accepted
canonical event bytes and state. It also proves that terminal tuples cannot
advance delayed link trackers, a healthy link received while bridge is
non-running remains classified non-ready, active-cutoff violations on link,
application, and temperature increment diagnostics exactly once with their
specific cause, and Pod unload cannot erase either kind of detach-failure
restart latch. Reject cases may intentionally
exceed envelope limits; fixture validation must not discard the very bytes
the consumer is required to reject.

The retired-session-cap scenario is a deterministic exact-wire vector rather
than 65 hand-copied payloads. It takes the reviewed foreign-session bridge
case, replaces its one fixed 32-byte synthetic session ID with lowercase
zero-padded 32-hex counters `1..65`, and maps them to aliases `R01..R65`.
Both repositories must execute each materialized payload in order. The first
64 must grow the set without overflow; counter 65 must leave the 64 prior
entries intact, set `retired_session_overflow`, and fail closed; and a
subsequent current-tuple bridge heartbeat must remain unable to re-arm.

Ordered fixture scenarios are independently executable specifications, not
case-ID inventories. Each ordinary scenario declares its model and a complete
initial snapshot, and each step names one exact wire case or lifecycle
action. The retirement-cap scenario instead declares the exact deterministic
materialization above plus a complete final snapshot and mandatory boundary
checks after every generated delivery.
`scenario_expectation_requirements` declares the load-bearing fields required
for that topic/action, and `coordinator_outcome_invariants` independently
declares readiness effects. Every changed field must be listed; every
unlisted snapshot field is asserted unchanged from the preceding step. The
firmware-repository verifier rejects missing required fields, executes a pure
reference oracle, and applies those exact-change rules at every step. The HA
repository must execute its real coordinator/lifecycle implementation
against the same steps and expected state rather than merely checking that
referenced case IDs exist.

The firmware-side verifier sends exact fixture bytes through the reference
consumer boundary rather than pre-validating only accepted cases. Validation
failure therefore reaches the fail-closed state transition, increments the
HA-local invalid-message model counter, and is compared with the case's
declared `ha_effect`. Retained-positive cases likewise reach the oracle with
their real `retain` value. For an ordered scenario whose precondition changes
the correct effect of otherwise-identical bytes, the step declares an explicit
contextual `ha_effect` override. The verifier derives the actual effect from
state transitions and compares it with that declaration; it does not copy the
fixture value into oracle state.

Both repositories must additionally run every `contract_result:"reject"`
case against a coordinator whose bridge, link, application, and temperature
states are already current. The declared `ha_effect` must occur, the affected
state must become unavailable immediately, and the saturating invalid-message
counter must advance; a rejected diagnostic event is instead dropped and
counted without invalidating temperatures. Every retained-positive case must
also run from a clean coordinator and prove it cannot adopt an identity or
readiness gate.

The HA repository must carry an exact reviewed copy, record:

- this repository's immutable source commit;
- the fixture SHA-256; and
- the exact `pod3.telemetry.v1` compatibility decision.

The HA repository must also contain a test that hashes its vendored fixture
file and compares the result to the recorded SHA-256. Merely recording the
hash in prose is insufficient. The expected digest and immutable source
commit live outside the vendored fixture so the check is not self-asserting.

Both repositories test their producer/consumer behavior against the same
bytes. No Git submodule, floating URL, runtime GitHub fetch, or network
dependency is allowed. A fixture change is a reviewed cross-repository
contract change, not an incidental test update.

Unknown additive scalar fields may be accepted under `pod3.telemetry.v1`.
Required fields/types, enum meanings, units, topic meanings, retain behavior,
identity/sequence rules, and availability semantics cannot change.

Document revision and wire compatibility remain separate:

```text
document_contract_version: 0.1.0-draft.11
accepted runtime schema: pod3.telemetry.v1
topic generation: v1
```

`document_contract_version` is never emitted on MQTT. A breaking wire change
requires a new exact schema string and topic generation such as `/v2`, plus a
reviewed migration. Neither repository consumes a floating branch as
authority.

## Required HA State-Machine Tests

The HA integration must test at least:

| Sequence | Required result |
| --- | --- |
| HA startup with populated restore cache | entities initialize unavailable; cache is not adopted |
| retained positive replay | retained online/status/identity never re-arms |
| retained offline replay | affected gate invalidates immediately |
| live `online` availability with `retain:false` | cannot establish readiness without fresh status/telemetry |
| bridge `offline` → live and retained `online` → late same-tuple heartbeat | terminal tuple and offline arm survive both online forms; late heartbeat remains rejected |
| A running → offline → B running (A retired) → B offline → live and retained `online` → late A | nonempty retired set, B identity/high-waters, B terminal state, and offline arm survive; A remains rejected |
| malformed retained status | validation invalidates and increments before retained-positive suppression |
| retained link `online` and retained diagnostic event | neither establishes current link/event state |
| retained running bridge → healthy link → valid temperature from a clean generation | no tuple adopted; all readiness remains false |
| bridge `starting` → `running` → ready link/application/temperature → `fault` | identity/high-water advances; fault clears every primed dependent gate without being mislabeled malformed |
| link `synchronizing` → `healthy` → `stale`/`fault` | only `healthy` is link-ready; valid non-healthy states clear dependent temperature without a diagnostic increment |
| active connection 1 → connection 2 `starting` → link `synchronizing` → bridge `running` | connection 2 is adopted immediately but remains unavailable through synchronization; session high-waters survive |
| fully primed session A → offline arm → B `starting` → B `synchronizing` → B `running` | A retired; every A link/application/temperature/event tracker and identity clears at B adoption; only B running establishes bridge readiness |
| fully primed session A → deadline arm → B `starting` → B `synchronizing` → B `running` | same complete old-session clearing and new-process semantics without relying on an LWT |
| new valid bridge → link → temperature | numeric temperatures become available |
| valid → identical values with newer sequence | freshness advances without requiring value variance |
| valid → settling/unavailable link quality | pending temperature slot is superseded; entities unavailable |
| healthy link with settling quality → valid temperature payload | link may remain healthy; temperature remains unavailable because quality is independently load-bearing |
| valid → no temperature for 35 seconds | temperature unavailable |
| duplicate temperature sequence | ignored; deadline not refreshed |
| gap in temperature sequence | accepted |
| regressed temperature sequence | temperature invalidated and diagnostic incremented |
| duplicate bridge/link/application `status_seq` | byte-identical duplicate ignored; deadline not refreshed |
| conflicting equal or regressed status sequence | affected gate invalidated; diagnostic incremented |
| diagnostic event → byte-identical QoS duplicate → equal-ID/different-bytes conflict → original bytes again | duplicate ignored without refresh/count; conflict dropped and counted once; conflict cannot replace canonical bytes |
| accepted diagnostic event → foreign identity above cutoff → current identity at/before cutoff | each rule is isolated; both rejections are counted while accepted-event IDs, bytes, count, and frame high-water remain unchanged |
| 64 retired sessions → 65th distinct retirement → current-tuple heartbeat | sticky generation-wide fail-closed overflow; no eviction or re-arm |
| higher connection sequence in same session | old tuple retired; dependent state clears; process-session high-waters survive |
| higher connection with regressed cutoff/frame/uptime/counter/identity | candidate not adopted; current high-waters remain |
| bridge offline → late same-tuple heartbeat | tuple remains terminal and unavailable |
| bridge offline → valid higher same-session connection | higher connection may recover only after all session high-water checks |
| bridge stopping → higher same-session connection | whole session remains retired; candidate rejected |
| bridge deadline → current-tuple recovery → delayed other session | recovery disarms session change; delayed session is not adopted |
| new Pod session after negative/deadline arm | old session retired; dependent state clears before adoption |
| A → B → late A tuple | A never re-adopted; readiness invalid until a newer B heartbeat |
| HA-first broker restart, retained state preserved | unavailable until fresh non-retained current-generation evidence |
| bridge-first broker restart, retained state preserved | same result |
| HA-first and bridge-first restart, retained state lost | same result |
| MQTT integration reload C1 → C2 | C1 subscriptions removed before snapshot; exactly eight C2 subscriptions; unavailable until fresh |
| MQTT unload failure | zero positive readiness; in-process reload rejected; controlled HA restart destroys the old coordinator before clean setup |
| MQTT reload → Pod unload → Pod retry | no restored/orphan callbacks; exactly one coordinator and eight current-client subscriptions |
| link/application heartbeat with greater `status_seq` but lower `frame_seq` | affected gate invalidated; frame high-water unchanged |
| accepted temperature/event frame 200 → same-session connection cutoff 130 | connection candidate rejected; session frame high-water remains 200 |
| topic-subscription detach callback failure | remaining callbacks run; copied orphan topic callback inert; no reacquisition before controlled HA restart |
| connection-status-listener detach failure | all eight topics removed; C2 has zero copied Pod topics and one inert global listener; restart required |
| Pod unload while reacquisition is scheduled | lifecycle token invalidates task; no acquired resource survives |
| MQTT unload during partial reacquisition | partial resources roll back; no positive callback or copied Pod subscription survives |
| custom-integration reload | generation reset; unavailable until fresh |
| Pod bridge restart | new tuple clears old state |
| invalid UTF-8 and UTF-8 BOM | callback receives bytes; affected state invalidated; diagnostic incremented |
| 2048/2049-byte and 32/33-key boundaries | exact limit accepted; one over rejected |
| NaN/Infinity/`1e309`, integer bounds, and centidegree precision | Decimal-sensitive exact value accepted; invalid value rejected |
| malformed JSON/type/enum/identity matrices | affected state invalidated; never guessed |
| old timer fires after new generation | no effect |
| integration import/setup/reacquisition failure after every acquisition/forwarding boundary | rollback leaves no callback, subscription, timer, entity, or coordinator residue |
| Pod/UART disconnect | negative gate or timer makes entities unavailable |
| HA event-loop delay | monotonic invalidation occurs after recovery; last accepted local receipt time remains inspectable |
| diagnostic observation across reload/restart | plain sensor starts unavailable and does not restore an old event |

Static tests must prove no MQTT publish call, command entity, service
registration, control callback, `EventEntity`, `RestoreEntity`, or
`RestoreSensor` exists in the HA component. They must also prove all eight
subscriptions pass `encoding=None`, the manifest has exact
`"dependencies": ["mqtt"]`, MQTT config-entry state changes are handled
without leaving old-client unsubscribe ownership, and the vendored fixture
SHA-256 matches its pinned digest.

## Independent Wire-Truth Verification

Before persistent deployment, a separately reviewed read-only diagnostic
procedure must use a third MQTT identity authorized only to read the eight
exact topics. It may use `mosquitto_sub` or an equivalently bounded client.

The procedure must:

- use deployment secrets outside Git and avoid printing them;
- capture only the sanitized MQTT payloads defined here;
- compare payload bytes, topic, retain flag, identity, sequence, and timing
  against the canonical fixtures and HA entity state;
- prove the HA integration's displayed values and units match wire truth;
- leave no persistent subscription, credential, or unprotected capture; and
- never use the Pod credential, which is publish-only.

This distinguishes a Pod producer defect from an HA parser/display defect.

## UART Ownership And Diagnostic Operations

The telemetry bridge is the first persistent process in this project to hold
`/dev/ttymxc2`. The reviewed UART helpers require exclusive ownership and
fail closed while the bridge owns the descriptor. The bridge and a
diagnostic helper must never run concurrently or share the descriptor.

Before persistent installation, a separately reviewed operator procedure
must prove:

1. stop the bridge service and suppress automatic restart;
2. confirm the process exited, UART closed, and owner scan is clear;
3. confirm HA entities become unavailable as expected;
4. run exactly one separately reviewed diagnostic helper;
5. review and custody that result;
6. start the bridge as a new process using complete bounded initialization;
   and
7. require fresh current-generation status/telemetry before HA availability.

Stopping this telemetry-only bridge sends no MCU command and is not an
actuator emergency stop. It removes HA telemetry and releases the UART. No
incident may be the first rehearsal of this procedure.

## Transport And Network Security

Verified HA-side facts:

```text
broker: Home Assistant official Mosquitto add-on
advertised ports: 1883 plain, 8883 TLS
MQTT v5: supported by broker
MQTT Discovery: enabled globally but unused by this integration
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
owner explicitly accepts local-segment plaintext and all of these are
proven:

- stable router reservation for the broker;
- dedicated Pod credential;
- exact publish-only ACL and denied SUBSCRIBE test;
- Firewalla permits Pod-to-broker only on the selected port;
- Pod WAN block remains active;
- existing HA, Frigate, and other MQTT clients remain functional; and
- no broker listener is exposed outside intended local networks.

Port 8883 is preferred for final unattended operation if target capability
and local certificate naming/time prerequisites pass. There is no silent
fallback.

The planned Pod-local outbound firewall must eventually allow only the
selected broker endpoint/port, local NTP, and required local administration
responses. It remains a later reviewed persistence step after HA operation.

## Broker Authorization Contract

The Home Assistant side creates a dedicated Pod principal whose effective
policy must:

- allow write only to the eight exact topics above;
- deny every subscription/topic filter;
- deny publish to all other topics;
- preserve unrelated clients during ACL activation; and
- prove denial with the Pod credential before bridge installation.

The HA custom integration uses HA Core's existing MQTT client permissions,
which are broader. Its no-publish property is therefore enforced in source
and tests, not assumed from broker ACLs.

## Failure And Freshness Behavior

| Condition | Required result |
| --- | --- |
| MQTT connected, no fresh bridge status | all Pod entities unavailable |
| Retained positive replay | ignored as positive evidence |
| Retained/live offline availability | corresponding gate invalid immediately |
| Fresh bridge running, link not fresh | bridge diagnostic may be available; temperatures unavailable |
| Fresh healthy link, no current-generation temperature | temperatures unavailable |
| Strictly newer valid temperature | numeric temperature available |
| No valid frame for 30 seconds | Pod link stale/offline; HA link/temperature unavailable |
| UART frames continue but no valid temperature for 35 seconds | link may remain healthy; temperature unavailable |
| Settling/unavailable temperature observation | pending valid slot cleared; retained temperature offline; no null telemetry publish |
| Malformed affected MQTT payload | affected HA state invalidated; bounded counter increments |
| CRC/shape failure after UART lock | link fault/offline; no hidden resync |
| Slow/missing PUBACK | broker fault; UART reader continues; client recreated; no replay |
| Broker reconnect | new cutoff and HA generation; retained positives ignored; wait for fresh live evidence |
| Pod reboot | new session ID; no restored telemetry |
| All-zero startup temperatures | link quality settling; no numeric publish |
| FDC1004 error absent | unknown/not observed; never “healthy” |
| FDC1004 error observed | allowlisted event; never infer dry/safe |
| Unknown diagnostic text | dropped and counted; never publish raw |
| Event cannot publish promptly | drop and expose counter; never queue/replay |
| HA integration fails to load | entities absent or unavailable |
| Bridge stop/crash | no UART command; HA fails closed |

## Build And Acceptance Evidence Required

Before any live bridge or HA integration run:

1. Pod source and AST/static evidence must show zero UART write, generic
   ioctl, tcsendbreak, I2C, GPIO, service control, subprocess, command opcode,
   MQTT subscribe, and command-topic paths.
2. HA source/static evidence must show zero MQTT publish, command entity,
   service registration, and control callback.
3. Both implementations must enforce the same exact eight topics and reject
   every topic outside their role.
4. Both repositories must pass the exact shared golden fixtures.
5. The Pod must pass PTY/fake-stream tests for synchronization, CRC failure,
   startup settling, stale timeout, identical values, slot supersession,
   cutoff enforcement, and continuous UART reading during broker stalls.
6. The HA integration must pass every state-machine test above on the target
   HA version.
7. Fake-broker tests must prove bounded connect/PUBACK waits, fresh client
   construction, no in-flight replay, bounded event loss, and visible drop
   counters.
8. Broker evidence must prove the Pod principal cannot SUBSCRIBE or publish
   outside the eight topics.
9. Target import/library inventory must precede MQTT dependency selection.
10. Live kernel counters must prove UART TX does not increment.
11. Exact `O_RDONLY` descriptor and termios restoration evidence is required.
12. Logs must be bounded and contain no credential, raw identity/frame, or
    unknown diagnostic text.
13. Process, HA, MQTT integration, custom integration, and broker restart
    cases must pass.
14. The bridge-stop/helper/bridge-start ownership procedure must pass
    attended.
15. The independent read-only wire-truth comparison must match HA.
16. A Wi-Fi/reachability soak must pass.
17. Exact A/B installation and rollback artifacts must exist before
    persistence.
18. Independent source/result review is required before enabling either
    persistent component.

No Home Assistant actuation entity or command ACL may be present.

## Rollback Boundary

No bridge or HA custom integration is installed yet, so a tested rollback
does not yet exist.

Persistent Pod deployment is blocked until a reviewed installer:

- writes symmetric owner-controlled files to both A/B slots;
- preserves preimages and exact hashes;
- installs the bridge disabled before separate enable authorization;
- can disable/remove it without unmasking vendor cloud/thermal services;
- restores prior NetworkManager and systemd state; and
- leaves the Pod safe if either slot boots.

Persistent HA deployment is blocked until a reviewed installation:

- preserves the HA repository/config preimage;
- installs the integration disabled or unloaded first;
- can unload/remove it without altering broker credentials or unrelated
  integrations;
- proves old entities become absent/unavailable; and
- documents the exact supported HA version and focused upgrade test.

Stopping either telemetry-only component changes no actuator state because
the Pod bridge has no transmit capability.

## Question Disposition

| ID | Disposition |
| --- | --- |
| FW-01 | Answered: repository, contract, and fixture paths are named above. |
| FW-02 | Partial: Linux i.MX8M bridge and Frozen `/dev/ttymxc2`; MQTT library/version deferred pending target inventory. |
| FW-03 | Deferred: TLS/CA/name/time validation must be proven; no insecure fallback. |
| FW-04 | Proposed: operator-chosen `node_id`, derived fixed client/device IDs, random session ID. |
| FW-05 | Answered for draft v0.1: eight exact Pod publish topics. |
| FW-06 | Partial: exact schemas defined; numeric temperature plausibility envelope and future telemetry families deferred. |
| FW-07 | Answered: frame-driven temperature cadence, bounded status heartbeats, bounded events, and no replay queue. |
| FW-08 | Answered: exact QoS/retain table above. |
| FW-09 | Answered: retained negative gates, LWT, bounded deadlines/backoff, fresh clients, and no offline replay. |
| FW-10 | Answered: HA owns a tracked custom integration; Pod publishes no Discovery and subscribes to no HA birth topic. |
| FW-11 | Proposed: strict root-only config and credential JSON paths/modes above. |
| FW-12 | Answered as mandatory cross-repository evidence; implementation evidence does not yet exist. |
| FW-13 | Answered: reviewed bridge version and currently observed application identity only. |
| FW-14 | Answered by startup/reconnect/failure and diagnostic-ownership rules; persistent cold-start orchestration remains separate. |
| FW-15 | Deferred and deployment-blocking: exact Pod and HA installation/rollback must be implemented and tested. |
| NET-01 | Answered outside the wire contract: Firewalla manages current network policy. |
| NET-02 | Deployment-only and intentionally absent from Git. |
| NET-03 | Pending: router-side broker reservation must be confirmed. |
| NET-04 | Pending owner decision after target TLS probe; 1883 is attended commissioning only, 8883 preferred if validated. |

## Questions Returned To Home Assistant / Network Owner

| ID | Question |
| --- | --- |
| HA-01 | Confirm the broker address has a router-side reservation and remains stable. |
| HA-02 | Confirm and test exact write-only Pod ACLs plus denied SUBSCRIBE without disrupting existing clients. |
| HA-03 | Implement and review the HA-owned read-only custom integration against the exact contract and shared fixtures. |
| HA-04 | Run the full HA generation, retained-replay, malformed-input, timer, reload, and restart matrix above. |
| HA-05 | Choose final non-secret `node_id`, display name, area, and entity presentation. |
| HA-06 | Choose attended 1883 or validated 8883 after the firmware-side capability probe. |
| HA-07 | Confirm Firewalla permits only the required Pod-to-broker path while preserving the Pod WAN block. |
| HA-08 | Define recorder retention, dashboard presentation, and diagnostic visibility. |

## Current Next Step

The contract/fixture review cycle and owner-authorized merge are complete.
The next work is separate, reviewable implementation in both repositories:

1. implement the Pod producer behind its deliberate temperature-envelope,
   target-import, numeric-service-identity, and rollback gates;
2. implement the HA-owned read-only integration against the canonical fixture;
3. run independent source and offline conformance reviews on both sides;
4. close the exact broker reservation, credential/ACL, transport, and
   Firewalla deployment gates; and
5. build and test disabled-first A/B Pod and reversible HA installers before
   any live enable authorization.

The HA repository should pin the canonical URL, merge commit, fixture hash,
and wire schema. No implementation branch by itself authorizes deployment.
