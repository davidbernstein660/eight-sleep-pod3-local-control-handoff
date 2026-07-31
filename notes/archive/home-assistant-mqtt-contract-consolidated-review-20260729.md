# Pod 3 Telemetry-Only MQTT Contract — Consolidated Review Packet

## Requested Disposition

Review the complete third draft at one immutable commit and return:

```text
Disposition: PASS / PASS WITH NON-BLOCKING NOTES / BLOCK
```

This is an architecture, contract, fixture, and host-only-test review. It is
not an implementation or live-run authorization.

## Base And Scope

```text
review base: 3c0e5a585d1c8ccbc9e8bfd5b50386619f2ea4a2
document_contract_version: 0.1.0-draft.3
wire_schema: pod3.telemetry.v1
topic_generation: v1
mode: telemetry_only
```

Files intended to change from the review base:

```text
docs/home-assistant-mqtt-contract.md
docs/local-control-commissioning-plan.md
fixtures/mqtt/pod3-telemetry-v1-golden.json
notes/home-assistant-mqtt-contract-consolidated-review-20260729.md
README.md
tests/test_home_assistant_mqtt_contract.py
MANIFEST.sha256
```

No Pod executable, UART helper, recovery source, payload, service unit, or
live configuration is in scope.

Primary review pins:

```text
docs/home-assistant-mqtt-contract.md
  SHA-256 751b41a55648065eec566e9d5dd1efc8449036507b46d790d6ae2b152549406a
fixtures/mqtt/pod3-telemetry-v1-golden.json
  SHA-256 4b6439a8670bcb79e10bded9503a2bfbc9a52cf7f31bf9f550c572c392ad341f
tests/test_home_assistant_mqtt_contract.py
  SHA-256 ff27dfc759df1e88791917d85d1d438ed8f65ccf9cef7bcf31f4158da85bf32f
```

The revised commit is not yet named at packet-writing time. Review these
exact bytes and later require the pushed PR head to contain them.

The first two packets remain historical records of the earlier native MQTT
Discovery designs:

```text
notes/home-assistant-mqtt-contract-review-packet-20260728.md
notes/home-assistant-mqtt-contract-review-delta-20260729.md
```

They do not describe the current third draft.

## Why The Architecture Changed

Read-only HA-box review against Home Assistant `2026.7.1` found three
blocking properties in the second draft:

1. native MQTT sensors may restore a recent numeric value after HA restart;
2. HA-first broker reconnect can expose an in-memory stale-state window
   before retained replay completes; and
3. Jinja templates did not enforce every required payload field/type.

The review found no native MQTT configuration that strictly closes all three
without accepting a stale window. The third draft therefore removes
firmware-owned Discovery and assigns display freshness/schema validity to a
small HA-owned custom integration.

Relevant official source anchors supplied by the HA review:

- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/sensor.py#L203-L230
- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/entity.py#L652-L726
- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L1237-L1257

The required exported APIs were also confirmed:

```text
mqtt.async_subscribe
mqtt.async_subscribe_connection_status
mqtt.is_connected
mqtt.ReceiveMessage
```

## Safety Boundary Placement

Actuation remains structurally impossible because the Pod subscribes to
nothing. This is load-bearing.

The HA custom integration also publishes nothing, exposes no control entity,
registers no service, and has no control callback. Those are independent
defense in depth because HA Core's broker principal is broader than the
Pod's dedicated ACL.

Required source tests:

```text
Pod: no MQTT SUBSCRIBE and no UART transmit/control primitive
HA:  no MQTT publish, command entity, service, or control callback
```

No review should infer safety from broker ACLs alone.

## Exact Topic Decision

The Pod publishes eight exact topics:

```text
availability/bridge
availability/link
availability/temperature
status/bridge
status/link
status/application
telemetry/temperatures
event/diagnostic
```

There is no Discovery topic.

The retained temperature-availability topic was re-examined rather than
carried forward automatically. It remains only as a negative gate:

- exact `offline`, retained or live, invalidates immediately;
- malformed availability invalidates;
- retained `online` never supplies positive evidence; and
- fresh non-retained current-generation temperature is the only positive
  temperature evidence.

This preserves a retained negative signal without creating a retained
positive stale-state surface.

Application status is now entirely non-retained. A fresh live heartbeat is
required after HA start or reconnect.

## Pod Concurrency And Broker-Fault Model

The UART reader continuously services the already-open read-only descriptor
and never waits on a network operation.

Outbound state uses one overwrite-only latest slot per state topic, not a
FIFO. There is at most one QoS-1 packet in flight. Events have one bounded
prompt-delivery slot and are dropped/counted rather than queued.

Initial exact deadlines:

```text
connect through CONNACK: 10 seconds
PUBACK:                 5 seconds
event publish start:    2 seconds from UART observation
```

On a network/MQTT fault:

- classify broker fault separately from UART fault;
- forcibly close transport;
- clear state/event slots and all in-flight state;
- destroy the client;
- keep servicing UART;
- reconnect with bounded backoff using a fresh client object.

At `CONNACK`, the bridge records `mqtt_cutoff_frame_seq`. Only observations
with a later `frame_seq` may be published. The UART remains synchronized; it
is not drained/reopened because the broker changed state.

`diagnostic_event_drop_total`, `broker_fault_total`, and
`last_broker_fault` make network-caused gaps visible after recovery.

## Exact Temperature Invalid-State Handling

`status/link` is the sole temperature-quality carrier:

```text
not_observed
settling
valid
unavailable
```

On a non-valid observation, the Pod atomically clears a pending unsent valid
temperature slot before prioritizing retained temperature `offline` and
updated link status.

The Pod publishes no null/non-valid temperature state. The temperature topic
contains only complete `quality:"valid"` numeric samples.

## HA Generation Coordinator

One coordinator subscribes once to each exact topic and owns all parsing,
identity, sequence, timers, and entity updates.

Required setup:

1. initialize all entities unavailable;
2. register synchronous connection-status callback;
3. synchronously seed it with `mqtt.is_connected`, without an intervening
   await;
4. register the eight topic callbacks once;
5. mark subscriptions registered only after all succeed; and
6. add still-unavailable entities.

Every connection transition/reload clears values, attributes, identities,
sequences, readiness, and generation-tagged timers synchronously before
retained delivery.

Positive evidence must be non-retained and current-generation:

1. bridge status adopts `(session_id, mqtt_connection_seq)`;
2. link status must match that tuple;
3. temperature must match and follow fresh running/healthy gates; and
4. application status must match and remain inside its own deadline.

Retained positive JSON or availability is ignored. Retained/live exact
offline remains an immediate negative gate.

All callbacks are bounded and synchronous. Any future offloaded work must
capture and recheck the generation before applying results.

## Identity, Sequence, And Parser Hardening

All payloads are bounded to 2048 UTF-8 bytes, one flat object, 32 keys, and
scalar values. Consumers reject:

- duplicate keys;
- NaN/Infinity;
- arrays/nested objects;
- malformed identifiers;
- Booleans used as integers;
- missing/wrong known fields;
- unknown enums;
- out-of-range values; and
- trailing data.

Unknown additive scalar fields may be ignored.

Only fresh bridge status adopts active identity. A new Pod session or MQTT
connection tuple clears dependent state before adoption.

For temperature:

- strictly newer `frame_seq` advances freshness;
- duplicates are ignored without refreshing;
- gaps are accepted; and
- regressions invalidate.

## HA-Owned Freshness And Failure Behavior

Generation-tagged monotonic deadlines:

```text
bridge status:      65 seconds
link status:        25 seconds
temperature:        35 seconds
application status: 65 seconds
```

Malformed bridge/link/temperature payloads invalidate affected current state
rather than being ignored while an old value remains available. Malformed
events are dropped and counted.

The integration uses ordinary HA entity classes, not `RestoreEntity` or
`RestoreSensor`. If import/setup/reload fails after an HA upgrade, entities
must be absent or unavailable, never live-looking restored values.

Required separate diagnostics:

```text
HA MQTT connected
subscriptions registered
current-generation delivery ready
bridge heartbeat/transport
UART/parser
temperature quality/freshness
application freshness
broker faults and Pod event drops
HA malformed/sequence count
```

## Cross-Repository Golden Fixtures

Canonical file:

```text
fixtures/mqtt/pod3-telemetry-v1-golden.json
```

It stores raw payload strings so duplicate-key and malformed/non-finite
inputs remain representable. It includes live/retained positive and negative
cases, valid payloads, invalid schema/types, identity mismatch, and
non-valid temperature cases.

The HA repository must vendor an exact reviewed copy and record this repo's
immutable commit plus the fixture SHA-256. No submodule, floating URL,
runtime GitHub fetch, or network test dependency is permitted.

This is the main protection against the producer and consumer drifting in
different repositories.

## Independent Wire-Truth Path

A later reviewed third MQTT identity, read-only on the eight topics, will
compare broker payloads against HA state. This separates Pod producer errors
from custom-integration parsing/display errors without granting the Pod
credential any read permission.

No diagnostic credential or capture is created by this contract change.

## Review Questions For Claude

Please review the entire current contract, not only this summary.

1. Is zero Pod subscription still an adequate load-bearing actuation
   boundary after moving entity logic into HA?
2. Is retained availability correctly constrained to negative evidence?
3. Can any stale retained/live ordering re-arm HA without fresh status and
   telemetry?
4. Does the continuous UART reader plus cutoff/overwrite-slot model prevent
   broker delay from becoming UART loss or replay?
5. Are the connect/PUBACK/event deadlines and one-in-flight rule coherent?
6. Can any non-valid temperature race publish a superseded valid slot?
7. Are broker faults and event drops sufficiently visible?
8. Are identity, sequence, timer-generation, and malformed-input rules
   fail-closed without making recovery impossible?
9. Do shared fixtures adequately address the new two-repository risk?
10. Are load failure, independent wire truth, privilege, UART ownership,
    privacy, and rollback boundaries complete?
11. Identify any second-order consequence introduced by the architecture
    pivot, even if non-blocking.

## Review Questions For The HA-Box Agent

Please review the entire current contract and fixtures read-only against
installed HA `2026.7.1`.

1. Does the connection-callback registration/seed ordering use the exported
   APIs correctly?
2. Will synchronous connection reset precede retained replay on reconnect?
3. Can eight one-time coordinator subscriptions survive Core reconnect
   without per-entity subscriptions?
4. Are `ReceiveMessage.retain`, ordinary non-restoring entities, and
   current-generation rules sufficient to eliminate both prior stale-state
   blockers?
5. Are initial unavailable, unload, reload, setup/import failure, and HA
   upgrade semantics testable as written?
6. Are the identity/sequence/malformed-payload rules implementable without
   relying on templates?
7. Is the diagnostic entity set sufficient to distinguish MQTT,
   subscription, bridge, UART, temperature, and parser failures?
8. Does retaining temperature availability as negative-only evidence add
   safety without creating a positive stale surface?
9. Can the canonical fixture format be vendored and executed unchanged in
   the HA repository?
10. Is there any simpler strict native-MQTT design now that still satisfies
    every restart/reconnect fixture?
11. Re-state HA-01 through HA-08 based only on current evidence.

## Mechanical Checks Requested

- exact contract and fixture hashes;
- exactly eight topic suffixes;
- zero Discovery publication;
- no command/control topic or entity;
- every fixture ID unique;
- strict JSON parser rejects duplicate keys and non-finite constants;
- accepted fixtures remain flat, scalar, bounded, and exact-schema;
- retained positive fixtures are ignored by HA and rejected as Pod
  publications on non-retained topics;
- repository-wide tests;
- complete `MANIFEST.sha256` verification;
- secret, private-address, hardware-identity, and raw-diagnostic scan; and
- no unplanned delta under existing Pod executable/recovery/payload source.

## Stop Boundary

This packet authorizes no merge, implementation, broker/ACL change, HA
custom-component installation, Pod contact, UART open, MQTT connection, or
live action.
