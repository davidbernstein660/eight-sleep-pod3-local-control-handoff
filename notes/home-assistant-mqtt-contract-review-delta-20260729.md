# Pod 3 Telemetry-Only MQTT Contract — Review Delta

## Scope And Authority

This is a documentation/architecture re-review packet for draft PR #1:

```text
PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
review base commit: 4264bcf300fc463bdf7b928eac05b338a6683307
review base contract SHA-256:
  8f6473f8ac86cafda9fbe75871e9ed9637414b76c6138759ca56da36aaeb74ef
revised contract SHA-256:
  80a592888b582855873042f601fff1be0517ca1abffc5804b2f2b529d6a98d15
document_contract_version: 0.1.0-draft.2
wire_schema: pod3.telemetry.v1
```

The revised commit is not yet named at packet-writing time. Review the
contract by the revised SHA-256 above and later require the pushed PR head
to contain that exact file.

No executable source, test source, Pod state, broker state, Home Assistant
state, credential, network rule, or retained MQTT message is changed by this
packet. It authorizes no merge, implementation, provisioning, UART open,
broker connection, or Pod contact.

## Inputs Being Reconciled

Claude's first review was `PASS WITH ONE ARCHITECTURAL GAP`:

1. a persistent bridge would exclude every reviewed UART helper, so a
   stop/diagnose/restart procedure must exist before installation;
2. HA unavailability while the bridge is intentionally stopped must be
   documented as expected; and
3. retained discovery must explicitly be republished on every connection,
   including reconnects.

The read-only HA `2026.7.1` review required five corrections:

1. reconcile privileged UART-open/drop order with MQTT connection order;
2. specify the exact device-discovery document;
3. replace the incorrect assumption that a null/non-valid state template
   makes an MQTT sensor unavailable;
4. separate pre-1.0 document revision from runtime wire compatibility; and
5. specify bounded status publication cadence.

## Delta Summary

### 1. One Privileged Startup Order

The exact UART is validated, opened `O_RDONLY`, configured, and rechecked
during bounded privileged initialization. Supplementary groups are cleared,
UID/GID are permanently dropped, and non-regain is proven before any MQTT
client or network socket exists.

A broker reconnect reuses the same already-open read-only descriptor. If a
UART reopen is needed, the process exits and a new supervised process
performs bounded initialization; the old process never regains privilege.

The MQTT sequence now explicitly begins after that phase and publishes
fail-closed retained state before bridge `online`.

### 2. Exact Normative HA Discovery

The contract embeds the complete device-discovery object with eight exact
components, exact topics, unique/default entity IDs, templates, QoS,
expiration, availability inputs, event types, and diagnostic categories.

Only four typed string substitutions are allowed before JSON serialization:
validated `node_id`, validated `display_name`, derived base topic, and
reviewed bridge version. Text replacement into serialized JSON is forbidden.

The embedded JSON parses, all twelve embedded Jinja templates parse, all
eight unique/default IDs are unique, and a sanitized rendered fixture has no
unresolved substitution token.

### 3. Real Temperature Unavailability

The HA review correctly identified that HA `2026.7.1` resets
`expire_after` before evaluating the state template and that `None` is not
an availability mechanism:

- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/sensor.py#L285-L317
- https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/entity.py#L625-L726

The revised contract does not use the review's same-nonretained-topic example
unchanged. HA preserves per-topic availability values in memory when
subscriptions are prepared, so an old logical `online` could survive a
broker reconnect. Instead, the contract adds one exact retained topic:

```text
<base>/availability/temperature
```

This produces nine total publish topics. The bridge derives temperature
availability from frame quality/freshness, forces it `offline` on every
connection and link-offline transition, and keeps it offline for non-valid
data or 35 seconds without a valid temperature.

For valid data, the new nonretained state is published and acknowledged
before retained temperature `online`. Temperature entities require bridge,
link, and temperature availability with `availability_mode: all`.

This is a deliberate architectural deviation for re-review, not an
unnoticed topic expansion.

### 4. Stale Application Status Is Also Reset

Application version/build contains no hardware identity and is now a
retained status topic with explicit `observed` / `unavailable` quality.
Every MQTT connection publishes and acknowledges an unavailable reset
before bridge `online`. A current-process observation may return only after
a fresh post-boundary UART frame. A prior process/disk/bundle value is never
used.

This prevents an old HA application-version state from becoming available
during the same reconnect window closed for temperature state.

### 5. Document Version Versus Wire Schema

`document_contract_version: 0.1.0-draft.2` is never emitted. Every runtime
JSON payload carries the exact string:

```json
{"schema":"pod3.telemetry.v1"}
```

This draft accepts that exact schema, not a parsed “major” from a `0.x`
document version. Unknown additive fields are ignorable within v1; changed
meaning/type/unit/identifier/availability requires a new wire schema and
topic generation.

### 6. Normative Cadence And Restart Fixtures

- bridge status: immediate on connection/state change and no later than
  every 30 seconds;
- link status: immediate on state change and no later than every 10 seconds;
- application status, including unavailable: immediate on change and no
  later than every 30 seconds;
- no status topic publishes more than once per second;
- temperature remains frame-driven at the observed approximately ten-second
  cadence; and
- the contract now lists exact HA fixtures for valid/non-valid transitions,
  identical fresh values, HA restart, broker restart, timeout, wrong schema,
  and Pod/UART disconnect.

### 7. UART Toolchain Coexistence

A new operational section requires a reviewed and tested procedure before
persistent installation:

```text
stop bridge and suppress restart
verify process/descriptor gone and no UART owner
expect HA unavailable
run one separately reviewed helper
review/custody result
start a new bridge process through full bounded initialization
keep link offline until fresh synchronization
```

Bridge stop is explicitly not an actuator stop. The bridge and a diagnostic
helper may never run concurrently.

### 8. Discovery Restoration

The full retained discovery document is published and acknowledged on every
successful connection/reconnect. A broker restart therefore restores it
without an HA birth subscription.

## Review Questions For Claude

1. Is the startup/drop/connect sequence now singular and internally
   consistent?
2. Can any broker reconnect imply UART reopen or privilege regain?
3. Does the UART ownership section correctly preserve the existing
   exclusive-helper safety boundary?
4. Is HA unavailability during intentional bridge stop framed correctly?
5. Does publishing link/temperature offline and application unavailable
   before bridge online close stale-state reconnect windows?
6. Is the ninth retained temperature-availability topic a justified
   improvement over same-topic logical availability?
7. Does state-before-temperature-online acknowledgement ordering fail
   closed?
8. Does retained application reset avoid stale identity without introducing
   a privacy or replay problem?
9. Are discovery republish and application-status exceptions clearly
   separated from forbidden telemetry replay?
10. Does any new wording weaken the zero-UART-transmit, zero-MQTT-SUBSCRIBE,
    secret, or hardware-identity boundary?
11. Is any important operational side effect still missing?

Requested disposition:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — cite exact section and failure mode
```

## Review Questions For The HA-Box Agent

Remain read-only toward both repositories and HA configuration.

1. Does the exact rendered device-discovery object validate on HA
   `2026.7.1`?
2. Are all eight component fields, templates, entity categories, event
   types, unique IDs, and default entity IDs valid and stable?
3. Do the three retained availability inputs make each temperature
   immediately unavailable for settling/unavailable and across reconnect?
4. Does state-PUBACK-before-temperature-online avoid exposure of an old
   numeric state?
5. Are the bridge/link/application heartbeat intervals sufficient to
   recover nonretained diagnostic status after HA restart?
6. Does the retained application reset behave correctly through HA restart,
   broker restart, bridge restart, and a bridge that missed the startup
   banner?
7. Does exact wire-schema checking fail closed in every template?
8. Do the required state-transition fixtures cover the original blocking
   concern, or is another installed-version case required?
9. Does the ninth exact topic change any broker ACL recommendation?
10. Re-state HA-01 through HA-08, changing only dispositions supported by
    read-only evidence.

## Mechanical Checks Requested

Please independently verify:

- revised contract SHA-256;
- no diff under `scripts/`, `tests/`, payload, or recovery artifacts;
- exactly nine publish-topic rows and no wildcard/command topic;
- exact eight discovery components;
- embedded discovery JSON and Jinja syntax;
- no command/control entity;
- no MQTT subscription or UART-transmit capability introduced;
- no credential, key, token, concrete private address, MAC, serial, or raw
  hardware identity;
- balanced Markdown fences and clean whitespace;
- full Python suite; and
- every `MANIFEST.sha256` entry.

## Stop Boundary

Do not merge PR #1 after only one reviewer passes. Both Claude and the
read-only HA-box agent must review this exact delta, the owner must accept
the final contract, and all remaining deployment gates stay pending.
