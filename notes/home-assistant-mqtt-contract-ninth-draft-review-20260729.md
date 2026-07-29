# Home Assistant MQTT Contract Ninth-Draft Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, exact-wire fixture, lifecycle fixture, and host-only
reference-consumer review. It does not authorize merge, implementation, Pod
contact, UART access, MQTT provisioning, Home Assistant configuration, broker
changes, network changes, priming, or actuation.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: 7bba324422ddfeaed146c0d7c8d8ca1615468966
base document contract: 0.1.0-draft.8
review document contract: 0.1.0-draft.9
base fixture format: pod3.telemetry.golden.v6
review fixture format: pod3.telemetry.golden.v7
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, HA runtime,
broker configuration, or live configuration is changed by this revision.

## Exact Review Artifacts

```text
8cae607fcaf87b1add248fdb96c0bf60b95d2514ea9749551d9560397e6ed4c1  docs/home-assistant-mqtt-contract.md
62634e59458c3eed8d54694273118b0e0b69a3711781fa228fe510ea872c75bb  fixtures/mqtt/pod3-telemetry-v1-golden.json
3a2c8e0e148d6819b359e9c771af4f5fbf9222918d2335240c18a75a5e8eb712  tests/test_home_assistant_mqtt_contract.py
```

The immutable review commit is supplied after validation and push. Reviewers
must rehash that exact commit and must not review a floating branch.

## Why Draft 9 Exists

The HA `2026.7.1` review confirmed that Draft 8 closed every Draft 7 finding,
then found three contained composition/proof gaps:

1. live and retained bridge `online` were proven powerless only from a clean
   coordinator, not while an offline terminal latch and session-change arm
   were already set;
2. the exact startup sequence existed for a same-process connection advance,
   but not for a new process/session under offline or deadline permission,
   and bridge `fault` was not reached with dependent readiness primed; and
3. diagnostic-event duplicate, equal-ID conflict, identity rejection, and
   pre-cutoff rejection semantics were prose-only or inconsistent with the
   modeled counter.

Draft 9 closes those gaps without changing the architecture, topic set, wire
schema, or capability boundary.

## Finding 1 — Positive Availability Cannot Clear A Negative Latch

The executable sequence is exact:

```text
A/1 running
bridge offline
bridge online, retain=false
bridge online, retain=true
late A/1 status with greater status_seq
```

After each `online` delivery, the fixture requires:

```text
active_tuple=A/1
bridge_ready=false
session_change_arm=offline
current_tuple_terminal=true
```

The late status remains `reject_terminal_tuple`; it cannot advance the
accepted status sequence, clear the arm, or resurrect readiness.

This binds both broker delivery forms. A retained publication delivered to an
already-established subscription may carry `retain:false`, while retained
replay carries `retain:true`; neither form is positive evidence and neither
mutates negative state.

## Finding 2 — Normal New-Process Startup Is Executable

Two independent scenarios execute the same new-session sequence:

```text
A/1 -> offline arm  -> B/1 starting -> B/1 synchronizing -> B/1 running
A/1 -> deadline arm -> B/1 starting -> B/1 synchronizing -> B/1 running
```

At B `starting`:

- B/1 becomes the active tuple;
- A is added to the retired-session set;
- all readiness gates remain false;
- old-session state is cleared;
- B's session/cutoff/uptime high-waters initialize; and
- the arm is consumed.

B link `synchronizing` advances the new connection's link/frame high-waters
while bridge and link readiness remain false. Only B `running` establishes
bridge readiness.

The reference consumer now reports
`adopt_new_session_nonrunning` and derives the explicit effect
`retire_session_a_and_adopt_session_b_unavailable`. It no longer describes
that state-changing adoption merely as `invalidate_bridge`.

The bridge-fault scenario now primes bridge, link, application, and
temperature readiness before the valid `fault` status. The fault advances
bridge high-water state, clears all four readiness gates, does not increment
the invalid-message counter, and does not arm an unauthorized session change.

## Finding 3 — Diagnostic Events Have Executable Dedup And Rejection Rules

Fixture v7 adds four exact event cases:

```text
byte-identical event duplicate
same event_id with different exact wire bytes
foreign-session event
current-session event at the active cutoff
```

The duplicate is ignored without changing diagnostic observation count,
accepted event IDs, frame high-water, freshness, or invalid-message count.

The same-ID/different-bytes event is dropped and increments the saturating
HA-local invalid-message counter exactly once. It does not replace the
accepted bytes or refresh the diagnostic observation.

Foreign-identity and at/before-cutoff events are also dropped and counted
exactly once each. Their sequence requires:

```text
invalid_message_count: 0 -> 1 -> 2
diagnostic_event_count: 0 -> 0 -> 0
diagnostic_event_ids:   [] -> [] -> []
event frame high-water: null -> null -> null
```

This makes `drop_event_and_count` agree with the modeled state transition.

## Shared Fixture And Boundary

Fixture v7 contains:

```text
97 unique exact-wire cases
36 executable ordered scenarios
8 exact topic suffixes
```

The following remain unchanged:

- exactly eight Pod publish topics;
- no MQTT Discovery from the Pod;
- no Pod MQTT subscription;
- no command topic/handler or UART transmit path;
- no HA MQTT publish, service, command entity, or control callback;
- no offline telemetry/event replay;
- retained messages remain negative-only evidence;
- MQTT faults do not close or resynchronize a healthy UART;
- UART helper/bridge exclusive ownership remains mandatory;
- wire schema remains `pod3.telemetry.v1`; and
- no implementation or deployment begins in this PR.

## Reviewer Questions — Claude

Please review the complete exact Draft 9, fixture v7, and reference verifier:

1. Do both live and retained bridge `online` preserve an existing offline arm
   and terminal tuple, and does the later A heartbeat remain rejected?
2. Are B `starting`, `synchronizing`, and `running` correct under both offline
   and deadline arms, including A retirement and unavailable adoption?
3. Does the primed fault scenario prove dependent-state clearing without
   treating a valid fault as malformed?
4. Are event duplicate, conflict, identity-mismatch, and pre-cutoff outcomes
   counted/refreshed exactly as specified?
5. Does any change alter the eight-topic/no-control capability boundary?

## Reviewer Questions — Home Assistant Agent

Please freshly review the exact artifacts against HA `2026.7.1`:

1. Can any retained/live availability callback clear terminal, arm, retired,
   identity, sequence, or high-water state in the real coordinator?
2. Can the real implementation execute both new-process startup scenarios
   exactly, with B adopted at `starting` but unavailable until `running`?
3. Does bridge `fault` synchronously clear every primed dependent entity?
4. Do byte-identical event duplicates avoid refresh, and do conflict,
   identity-mismatch, and pre-cutoff rejections each increment exactly once
   without mutating accepted event state?
5. Is any load-bearing behavior still prose-only or incorrectly inferred by
   the reference consumer?

## Local Mechanical Validation

```text
Python unittest discovery from tests/: 248 tests passed
MQTT contract module:                 36 tests passed
golden fixture cases:                 97 unique cases
executable ordered scenarios:         36
exact topic suffixes:                 8
host-runnable shell safety suites:     10 passed
MANIFEST.sha256 entries:               239 passed
JSON syntax check:                     passed
Python compile check:                  passed
git diff --check:                      passed
```

Seven runtime-only mutations were injected independently and each was
detected:

```text
live online clears an offline terminal/arm: detected
retained online clears an offline terminal/arm: detected
new-session starting is not adopted: detected
bridge fault leaves primed dependents ready: detected
byte-identical event duplicate refreshes observation: detected
equal-ID event conflict is not counted: detected
event identity/pre-cutoff rejections are not counted: detected
```

No mutation changed the working tree. Manifest results are finalized with
the immutable commit.

Nothing in this packet authorizes merge, implementation, configuration, or
live action.
