# Home Assistant MQTT Contract Seventh-Draft Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, exact-wire fixture, lifecycle fixture, and host-only
reference-consumer review. It does not authorize merge, implementation, Pod
contact, UART access, MQTT provisioning, Home Assistant configuration, broker
changes, network changes, priming, or actuation.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: b9973d3a30451f0c2cf6c4b8a0b9ce2c0ea9bf37
base document contract: 0.1.0-draft.6
review document contract: 0.1.0-draft.7
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, or live
configuration is changed by this revision.

## Exact Review Artifacts

```text
a4655c053947c385a9869c8a0e152c440846fcc195eff1c3e7d95a4579411151  docs/home-assistant-mqtt-contract.md
c8c2d08df4d8207e100a18900b19c5668961f8129a1d3c498ceb2c1553aca8fa  fixtures/mqtt/pod3-telemetry-v1-golden.json
ced27cff7f794478a148b4afb3469b0d2a218cdc1ede4d5954827b764477f0ef  tests/test_home_assistant_mqtt_contract.py
```

The immutable review commit is supplied after validation and push. Reviewers
must rehash that exact commit and must not review a floating branch.

## Why Draft 7 Exists

The HA `2026.7.1` review of exact Draft 6 found four fixture/oracle blockers:

1. the reference coordinator did not inspect the fixture's real `retain`
   value, so retained bridge, link, and temperature messages could incorrectly
   establish current state;
2. `ha_effect` was descriptive metadata rather than an executable assertion,
   and rejected payloads stopped in validation before their required
   invalidation/drop behavior reached the coordinator;
3. link `temperature_quality` was not a load-bearing gate in the oracle, so a
   healthy-but-settling link could be followed by an accepted temperature; and
4. the detach-failure continuation treated a global connection-status
   dispatcher listener as if it were a topic subscription copied through
   MQTT's `subscriptions_to_restore` set.

Draft 7 addresses the behavior and the mechanical proof. It does not weaken
the target guarantee or accept a stale-state window.

## Independent HA Source Verification

The resource distinction was checked directly against immutable HA
`2026.7.1` source:

- `mqtt.async_subscribe(..., encoding=None)` returns an unsubscribe tied to
  one tracked client subscription:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L252-L275>
- client subscriptions are copied into a replacement client by
  `async_restore_tracked_subscriptions`, and old unsubscribe callbacks remain
  bound to their old client:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L886-L932>
  and
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L983-L1043>
- MQTT unload snapshots only remaining tracked topic subscriptions:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/__init__.py#L701-L730>
- `async_subscribe_connection_status` instead registers a global dispatcher
  callback; it is not a topic subscription and is not in that snapshot:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/__init__.py#L672-L682>
- `ReceiveMessage` includes the broker-supplied `retain` flag, while HA
  dispatches retained messages to the integration rather than filtering them:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L1348-L1383>.

The HA review's resource and retained-message premises are correct.

## Finding 1 — Retained Positive Is Executably Powerless

The reference consumer now accepts exact fixture bytes plus the actual
`retain` Boolean. It validates the wire envelope and topic schema, then applies
the retained asymmetry:

- exact `offline`, retained or live, invalidates;
- valid retained `online` is ignored as positive evidence; and
- valid retained JSON status, identity, telemetry, and event payloads are
  ignored as positive evidence.

The exact ordered scenario
`retained_positive_chain_never_arms` delivers:

```text
retained bridge availability online
retained bridge running
retained link healthy
retained temperature availability online
retained valid temperature
retained application identity
```

It begins with a clean coordinator and ends with no active tuple and all four
readiness fields false. A separate test runs all six retained-positive cases
individually from clean state and requires the same result.

## Finding 2 — Validation Failure Reaches The Consumer Effect

The ordered-scenario runner no longer calls the contract validator and stops
before the coordinator. It sends exact bytes through one reference consumer
boundary. Validation errors:

- increment a saturating HA-local invalid-message counter;
- invalidate bridge, link, temperature, or application state as appropriate;
  or
- drop and count a malformed diagnostic event without invalidating
  temperatures.

Every executed case produces an effect derived from the actual state
transition. The runner compares it with the fixture's declared `ha_effect`.
It does not assign the fixture value to oracle state.

Some exact bytes have different correct effects under different scenario
preconditions. A scenario step may therefore declare a contextual
`ha_effect` override; the verifier still derives and compares the actual
effect independently.

All `21` `contract_result:"reject"` cases are also applied to a coordinator
whose bridge, link, application, and temperature states are current. Each
must apply its declared fail-closed effect and increment the counter. This
includes strict bridge, link, application, temperature, availability, and
diagnostic-event rejection paths.

The ordered scenario
`malformed_and_negative_inputs_invalidate_current_state` additionally proves:

```text
valid temperature -> null-valued temperature -> unavailable
new valid temperature -> exact temperature offline -> unavailable
new valid temperature -> exact link offline -> link and temperature unavailable
invalid UTF-8 bridge status -> bridge and every dependent state unavailable
retained bridge offline -> current tuple terminalized and new-session arm set
```

## Finding 3 — Temperature Quality Is Independently Load-Bearing

The reference coordinator now maintains link health and temperature-quality
validity as separate internal gates:

- `state:"healthy"` may make the UART link ready;
- only `temperature_quality:"valid"` permits a temperature payload to become
  current; and
- settling, unavailable, not-observed, link invalidation, bridge invalidation,
  or connection reset clears the quality gate.

The exact scenario `temperature_quality_is_load_bearing` applies:

```text
fresh running bridge
fresh healthy link with temperature_quality:"settling"
otherwise valid fresh temperature
```

Link readiness remains true, temperature readiness remains false, no
temperature payload high-water advances, and no temperature refresh is
recorded.

## Finding 4 — Global Listener And Topic Orphans Are Distinct

The lifecycle oracle now preserves the actual HA resource distinction.

A failed topic unsubscribe may be copied into C2's topic-subscription set.
A failed connection-status-listener cleanup cannot be copied as a topic
subscription because it is a global dispatcher callback.

The new exact lifecycle scenario
`connection_listener_detach_failure_requires_restart` proves:

```text
C1: 1 connection listener, 8 topic subscriptions
  -> connection-listener cleanup alone fails
  -> C1/C2 snapshot boundary: 1 inert global listener, 0 topic subscriptions
  -> C2 loaded: still 1 inert global listener, 0 Pod topic subscriptions
  -> no in-process reacquisition; restart_required
  -> HA process restart: 0 old resources
  -> clean C3 setup: 1 connection listener, exactly 8 topic subscriptions
```

The earlier topic-subscription orphan scenario remains separate and unchanged.

## Mutation Evidence

Four runtime-only mutations were injected independently. Every mutation was
detected by the focused suite:

```text
ignore the retain flag:                              detected
bypass temperature_quality before temperature:      detected
drop malformed input without invalidating/counting: detected
copy global listener as a C2 topic subscription:    detected
```

No scratch mutation changed the working tree.

## Properties Intentionally Unchanged

- exactly eight Pod publish topics;
- no MQTT Discovery from the Pod;
- no Pod MQTT subscription;
- no command topic/handler or UART transmit path;
- no HA MQTT publish, service, command entity, or control callback;
- no offline telemetry/event replay;
- MQTT faults do not close or resynchronize a healthy UART;
- UART helper/bridge exclusive ownership remains mandatory;
- document version and fixture format advance, but wire schema remains
  `pod3.telemetry.v1`; and
- no implementation or deployment begins in this PR.

## Reviewer Questions — Claude

Please review the entire exact seventh draft, fixture v5, and host verifier:

1. Does the reference consumer make retained positive evidence structurally
   unable to adopt identity or readiness while preserving retained/live
   negative invalidation?
2. Does exact-wire validation now reach and mechanically verify every
   rejected case's declared HA effect without making the effect comparison
   circular?
3. Is `temperature_quality:"valid"` independently load-bearing when link
   state is otherwise healthy?
4. Does the distinct connection-listener failure path correctly preserve
   zero C2 topic subscriptions and require restart?
5. Do the four mutation checks demonstrate that the new paths are actually
   enforced, and did any change alter the eight-topic/no-control boundary?

## Reviewer Questions — Home Assistant Agent

Please freshly review exact HA `2026.7.1` behavior and the full artifacts:

1. Is inspecting `ReceiveMessage.retain` in the custom integration sufficient
   and correctly ordered with strict byte/schema validation?
2. Can the HA repository apply all retained-positive and all
   `contract_result:"reject"` cases with the same declared-effect rules?
3. Does the quality-gate scenario close the healthy-plus-settling acceptance
   path without conflating UART link health with temperature validity?
4. Is a connection-status listener correctly modeled as a global dispatcher
   callback that cannot enter `subscriptions_to_restore`, with an inert
   restart-only continuation distinct from a topic orphan?
5. Is any safety-critical retained, invalidation, quality, or detach-failure
   transition still prose-only or missing from executable fixture coverage?

## Local Mechanical Validation

```text
Python unittest discovery from tests/: 240 tests passed
MQTT contract module:                 28 tests passed
golden fixture cases:                 75 unique cases
executable ordered scenarios:         24
exact topic suffixes:                 8
host-runnable shell safety suites:     10 passed
MANIFEST.sha256:                       237 entries, 0 mismatches
JSON syntax check:                     passed
Python compile check:                  passed
git diff --check:                      passed
```

`tests/test_owner_policy_stock_root.sh` requires root plus a mounted stock
rootfs, and `tests/test_prepare_pod3_owner_access_dry_run.sh` requires the
exact read-only clone/mount arguments. Neither is relevant to this
documentation/fixture-only delta, neither was given a substitute target, and
neither is represented as a pass.

The immutable head and final manifest result are supplied after commit and
push.

Nothing in this packet authorizes merge, implementation, configuration, or
live action.
