# Home Assistant MQTT Contract Fourth-Draft Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, wire-fixture, and host-only verifier review. It does
not authorize merge, implementation, Pod contact, UART access, MQTT
provisioning, Home Assistant configuration, broker changes, or network
changes.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: e8df17f9f47d2ff1592728096a85ca8dc1f7ded5
base document contract: 0.1.0-draft.3
review document contract: 0.1.0-draft.4
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, or live
configuration is changed by this revision.

## Exact Review Artifacts

```text
60c5fe6035b0364b51f16e11d70cd5eeac0f7e6b4ea01377458420eb360bfb06  docs/home-assistant-mqtt-contract.md
56cbc0f135debab1201a995fd2602966f66d9aa163925394f73a5d99d52f89b6  fixtures/mqtt/pod3-telemetry-v1-golden.json
7e75ac6e29b3c892f365e31e91df908a1767eba358ab1cf50240d88eb8db6ea1  tests/test_home_assistant_mqtt_contract.py
```

The exact immutable review commit will be supplied after validation and push.
These hashes must be rechecked against that commit; do not review a floating
branch.

## Why Draft 4 Exists

The HA `2026.7.1` review found four contract-level defects:

1. `EventEntity` directly inherits `RestoreEntity`, contradicting the
   no-restore rule.
2. default MQTT UTF-8 decoding can drop invalid bytes before the integration
   callback, while the fixtures could not represent or test raw invalid
   bytes and boundary rejects.
3. any different bridge tuple could be adopted, permitting
   `A -> B -> late A` rollback; status heartbeats also lacked explicit
   duplicate/regression sequences.
4. setup did not specify transactional rollback after a partial subscription,
   platform-forward, timer, or entity-add failure.

Claude also requested:

- a general retained-negative-only invariant;
- an observable HA-local receipt time for the residual event-loop liveness
  dependency; and
- a mechanical HA-repository hash check for the vendored cross-repository
  fixtures.

All are addressed together so neither implementation has to infer a missing
state transition.

## Finding 1 — Non-Restoring Diagnostic Representation

The HA integration now uses only ordinary `SensorEntity` and
`BinarySensorEntity`. `EventEntity`, `RestoreEntity`, `RestoreSensor`, and
other restoring classes are forbidden and must be caught by static tests.

The diagnostic topic becomes a plain non-restoring “last diagnostic
observation” sensor:

- state: allowlisted `event_type`;
- attributes: sanitized `event_id`, `severity`, `frame_seq`, and HA-local
  receipt time;
- unavailable before fresh current-generation evidence;
- cleared on HA generation reset, unload, or failed setup; and
- never restored from Recorder or entity cache.

The Pod no-disk rule is now scoped precisely to Pod queue/retry behavior. HA
Recorder history is an HA-08 owner decision. Until that decision, the
diagnostic sensor is excluded from Recorder. Historical rows can never
establish current state.

## Finding 2 — Raw-Byte Boundary And Fixture V2

All eight subscriptions require `encoding=None`. The coordinator receives
bytes and performs, in order:

1. bytes type;
2. `1..2048` byte limit before decode;
3. UTF-8 BOM rejection;
4. strict UTF-8 decode;
5. exact availability text or strict JSON parsing; and
6. topic schema/state validation.

JSON floats are parsed through exact decimal values. Non-finite constants and
absolute magnitude above `1e308`, including `1e309`, are rejected before any
entity update. Celsius values must be exact centidegrees; the narrower live
plausibility envelope remains an honest deployment blocker.

Fixture format `pod3.telemetry.golden.v2` carries exact wire bytes through
one of:

```text
payload_utf8
payload_hex
payload_utf8_fill
```

Reject fixtures may deliberately exceed normal limits. The host verifier now
materializes and validates the exact bytes and includes:

- empty payload;
- invalid UTF-8;
- UTF-8 BOM;
- exactly `2048` and `2049` bytes;
- exactly `32` and `33` object keys;
- duplicate keys and trailing data;
- `NaN`, `Infinity`, and `1e309`;
- Boolean-as-integer;
- `2^64-1` and `2^64`;
- exact and sub-centidegree precision; and
- schema and enum failures.

The HA repository must vendor the exact fixture and run a test that hashes
its copy against a separately pinned digest and source commit.

## Finding 3 — Tuple And Status Anti-Rollback

Each bridge, link, and application status payload now carries an independent
per-topic `status_seq`.

For the active tuple:

- greater status sequences advance and refresh;
- equal byte-identical payloads are QoS-1 duplicates and do not refresh;
- equal-but-different payloads conflict and invalidate;
- lower sequences regress and invalidate; and
- status counters/frames also have topic-specific non-regression rules.

Within one Pod process session, the greatest accepted
`mqtt_connection_seq` is a high-water mark; lower values can never be
re-adopted. New random process sessions require no active tuple or an
explicitly armed safe transition after bridge offline, stopping, or bridge
deadline expiry. Retired session IDs cannot be re-adopted within the HA
generation.

The fixture includes exact ordered scenarios for:

- same-session connection increase;
- `A -> offline arm -> B -> late A`;
- bridge status duplicate then regression;
- link status duplicate then regression; and
- application status duplicate then regression.

The required late-A outcome is fail closed: B remains the tracked active
session, while bridge/dependent readiness invalidates until a newer B
heartbeat. A is never re-adopted.

## Finding 4 — Transactional Setup

The future HA manifest must declare exact dependency
`"dependencies": ["mqtt"]`.

Setup owns every acquired resource in a local cleanup stack:

- connection listener;
- each of eight subscriptions immediately after it succeeds;
- timers;
- temporary `hass.data`;
- platform forwarding; and
- partially added entities.

Positive callbacks remain blocked until setup is fully committed. Any
failure advances/clears generation state, marks the coordinator stopped,
cancels timers, invokes cleanups in reverse, unloads partial platforms,
removes temporary data, and re-raises. Normal unload uses the same idempotent
path.

Tests must inject failure after every acquisition and forwarding boundary and
prove no callback, subscription, listener, timer, entity, or coordinator
survives before retry.

## Claude Refinements

The contract now promotes this governing rule:

> Retained messages can provide only safe-direction negative evidence.
> Positive evidence must be complete, schema-valid, non-retained, and
> received in the current HA MQTT generation.

Every accepted positive entity/gate records HA-local UTC
`last_fresh_message_received_at`. It is diagnostic only, is never restored,
and never substitutes for monotonic enforcement. This exposes the latest
accepted evidence after an event-loop stall without claiming HA can enforce
timers while its loop is stalled.

## Properties Intentionally Unchanged

- exactly eight Pod publish topics;
- no MQTT Discovery from the Pod;
- no Pod MQTT subscription;
- no MQTT command topic or handler;
- no UART transmit path in telemetry-only;
- no HA MQTT publish, service, command entity, or control callback;
- retained availability remains negative-only;
- no offline telemetry/event replay;
- bridge MQTT faults do not close or resynchronize a healthy UART;
- UART helper/bridge exclusive ownership remains required; and
- the wire schema remains `pod3.telemetry.v1` because it is still
  unimplemented draft work.

## Local Mechanical Validation

Before the immutable review commit:

```text
Python unittest discovery: 230 tests passed
MQTT contract module:       18 tests passed
golden fixture cases:       50 unique cases
ordered scenarios:          5
JSON syntax check:          passed
git diff --check:           passed
```

The host-runnable shell safety suites passed. Two hardware/mounted-root
integration fixtures correctly refused to run without their exact required
clone/rootfs arguments; they are unrelated to this documentation-only delta
and were not represented as passes. The final manifest verification must be
re-run after this note and its hashes are added.

## Reviewer Questions — Claude

Please review the entire exact draft, fixture, and host verifier rather than
only this summary:

1. Does the retained-negative-only invariant remain sound for all eight
   topics?
2. Does replacing `EventEntity` with a plain non-restoring sensor fully close
   the restore ambiguity without making an observation look like a current
   fault?
3. Does the raw-byte order guarantee malformed UTF-8 reaches the coordinator
   and fails closed?
4. Are decimal/magnitude/centidegree rules strict without pretending the live
   plausibility range is known?
5. Does the high-water plus retired-session rule prevent
   `A -> B -> late A` rollback while allowing a legitimate new process after
   a negative/deadline arm?
6. Are `status_seq` duplicate/regression semantics complete across bridge,
   link, and application?
7. Is setup rollback genuinely transactional and retry-safe?
8. Do the new fixtures mechanically preserve the intended failure bytes and
   state-machine scenarios?
9. Did this revision accidentally weaken the Pod no-subscription or HA
   no-publish capability boundary?

## Reviewer Questions — Home Assistant Agent

Please review against the exact HA `2026.7.1` implementation:

1. Does `encoding=None` deliver raw bytes for all required malformed-input
   handling?
2. Is an ordinary `SensorEntity` genuinely non-restoring in the proposed use,
   including HA restart, MQTT reload, and custom-integration reload?
3. Can the synchronous generation callback, subscription coordinator, and
   `setting_up -> running -> stopped` lifecycle be implemented without an
   await race?
4. Is the cleanup-stack procedure sufficient for failures after every
   subscription, platform forward, timer, and entity-add boundary?
5. Are the new-session arm and retired-session/high-water rules deterministic
   for HA-first and bridge-first reconnects?
6. Do `status_seq`, raw-payload duplicate checks, and monotonic field rules
   close stale rollback without refreshing on QoS duplicates?
7. Can the exact v2 fixture representation be vendored and executed without
   translation?
8. Are the receipt-time attributes useful while remaining non-authoritative
   for freshness?
9. Does any current HA API behavior still permit restored, retained, malformed,
   or retired evidence to look current?

## Required Review Disposition

Please report:

- exact immutable commit;
- exact three artifact hashes;
- tests/checks independently run;
- `PASS` or `BLOCK`;
- each blocking correction with a concrete failure sequence; and
- any scope limitation.

Review authorizes no merge or live action.
