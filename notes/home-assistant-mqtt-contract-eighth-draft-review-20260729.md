# Home Assistant MQTT Contract Eighth-Draft Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, exact-wire fixture, lifecycle fixture, and host-only
reference-consumer review. It does not authorize merge, implementation, Pod
contact, UART access, MQTT provisioning, Home Assistant configuration, broker
changes, network changes, priming, or actuation.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: 0c527ee30eca7dfa3a88baacd324f204944a596d
base document contract: 0.1.0-draft.7
review document contract: 0.1.0-draft.8
base fixture format: pod3.telemetry.golden.v5
review fixture format: pod3.telemetry.golden.v6
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, HA runtime,
broker configuration, or live configuration is changed by this revision.

## Exact Review Artifacts

```text
454688fd89cee0af73600a19dc00a035de4a7b09c186a7736b947771c74a8da6  docs/home-assistant-mqtt-contract.md
41e58eda51de9b48067e6c28d7fc50671fcc40945a7df997e3609c4d672088e1  fixtures/mqtt/pod3-telemetry-v1-golden.json
88d20ca812132a96c7215ca66c69612665252dd7ebd172c49926596b91551239  tests/test_home_assistant_mqtt_contract.py
```

The immutable review commit is supplied after validation and push. Reviewers
must rehash that exact commit and must not review a floating branch.

## Why Draft 8 Exists

The HA `2026.7.1` review of exact Draft 7 found four contained
fixture/reference-consumer blockers:

1. conflicting and regressed bridge/link/application status sequences
   invalidated state but did not increment the contract-required HA
   diagnostic counter, and no temperature conflict/regression sequence
   existed;
2. schema-valid bridge `starting`/`fault` and link
   `synchronizing`/`stale`/`fault` states were incomplete in the executable
   model, allowing first-session outcome overwrite and incorrect link-refresh
   classification;
3. malformed-retained validation order, live `online` availability,
   retained link `online`, and retained diagnostic-event behavior were not
   all executable; and
4. the contract's 64-entry retired-session limit was prose-only while the
   reference consumer used an unbounded set.

Draft 8 corrects those four proof/model gaps without changing the
architecture, topic set, wire schema, or capability boundary.

## Finding 1 — Sequence Errors Are Counted

The reference consumer now uses one saturating invalid-message increment
primitive for both schema rejection and semantic sequence/state regression.

Executable scenarios require:

```text
bridge status conflict:       counter 0 -> 1
bridge status regression:     counter 1 -> 2
link status conflict:         counter 0 -> 1
link status regression:       counter 1 -> 2
application status conflict:  counter 0 -> 1
application regression:       counter 1 -> 2
temperature frame conflict:   counter 0 -> 1
temperature frame regression: counter 1 -> 2
```

Byte-identical QoS-1 duplicates remain ignored without refresh or diagnostic
increment. Trackers and high-water values do not roll back on rejection.
Bridge connection/high-water, link frame/counter, and application
frame/identity regressions also increment the same bounded counter.

The new temperature scenario executes:

```text
valid frame 123
byte-identical frame 123 duplicate
different bytes at frame 123
older frame 122
```

Only the last two increment and invalidate current temperature.

## Finding 2 — Valid Non-Running States Stay Valid But Unavailable

All protocol enums are represented by schema-valid exact cases:

```text
bridge: starting, running, fault, stopping
link:   synchronizing, healthy, stale, fault
```

For bridge state:

- `starting` may establish the active identity and high-water state but keeps
  every readiness gate false;
- `running` alone establishes bridge readiness;
- `fault` advances valid status/high-water state while invalidating bridge
  and dependent readiness without arming a session change; and
- `stopping` retains its existing whole-session retirement semantics.

Both first-session adoption and same-session connection advance now preserve
the inner non-running result instead of overwriting it with a ready outcome.
The fixture executes the contract's actual reconnect order:

```text
active A/1 -> A/2 bridge starting -> A/2 link synchronizing
           -> A/2 bridge running
```

The A/2 tuple is adopted at `starting`, every readiness gate remains false,
session high-waters survive the connection advance, `synchronizing` advances
its new connection-scoped trackers while the bridge is still unavailable,
and only the subsequent `running` bridge status re-establishes bridge
readiness.

For link state:

- `synchronizing`, `stale`, and `fault` advance valid
  status/frame/counter high-water state while keeping link/temperature
  unavailable;
- `healthy` alone establishes link readiness; and
- `temperature_quality:"valid"` remains a separate temperature gate.

Valid non-running states do not increment the malformed/invalid counter.

## Finding 3 — Retained And Live Edge Guarantees Are Executable

Fixture v6 adds exact cases and scenarios for:

- all three availability `online` deliveries with `retain:false`;
- retained link availability `online`;
- a retained valid diagnostic event; and
- a retained wrong-schema bridge status.

Every live `online` availability value remains powerless as positive
evidence. This covers the MQTT behavior where a retained publication sent to
an already-established subscription can be delivered with `retain:false`.

The retained link value and retained event are included in the exhaustive
retained-positive enumeration and cannot establish identity, readiness, or
an event observation.

The wrong-schema retained bridge payload is validated before retained
suppression. Against a current bridge it invalidates bridge/dependent state
and increments the diagnostic counter. It cannot be silently discarded as a
retained positive.

## Finding 4 — The 64-Entry Retirement Cap Fails Closed

The reference consumer now has one bounded retirement primitive and a sticky
`retired_session_overflow` state:

- aliases already retired do not consume capacity;
- the first 64 distinct retired sessions are preserved;
- the 65th distinct retirement sets overflow, evicts nothing, and makes all
  Pod entities unavailable;
- active identity, retired identity, and high-water state remain unchanged;
- no later bridge status can re-arm while overflow remains set; and
- only destruction of the coordinator at HA MQTT generation reset clears
  overflow.

The fixture represents this with deterministic exact wire materialization
rather than 65 hand-copied JSON payloads. Starting from the reviewed
foreign-session bridge case, both repositories replace its one fixed
32-byte synthetic session ID with zero-padded lowercase 32-hex counters
`1..65`, mapped to aliases `R01..R65`.

The executable scenario checks every delivery:

```text
R01..R64: each rejected and retained in the bounded set
R65:      rejected; overflow set; R01..R64 preserved; R65 not inserted
A/1:      subsequent current-tuple heartbeat still cannot re-arm
```

Its final expected coordinator snapshot is complete, not a subset.

## Properties Intentionally Unchanged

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

Please review the complete exact Draft 8, fixture v6, and reference verifier:

1. Do conflicting/regressed status and temperature sequences now increment
   exactly once, while byte-identical duplicates remain uncounted?
2. Are valid non-running bridge/link states accepted and high-water-bearing
   while remaining unavailable, including the exact same-session
   `starting -> synchronizing -> running` reconnect order, without being
   mislabeled malformed?
3. Does validation precede retained suppression, and do the new retained and
   live-availability cases close the missing paths?
4. Is the deterministic 65-session vector a sound exact-wire proof of the
   bounded set, sticky overflow, no eviction, and no post-overflow re-arm?
5. Does any change alter the eight-topic/no-control capability boundary?

## Reviewer Questions — Home Assistant Agent

Please freshly review the exact artifacts against HA `2026.7.1`:

1. Can the real coordinator implement the same diagnostic increments for
   status and temperature sequence failures without counting valid
   non-running states?
2. Are `starting`, `fault`, `synchronizing`, and `stale` modeled with the
   correct readiness and high-water behavior, including synchronization
   before the fresh running status on a new connection sequence?
3. Do `ReceiveMessage.retain`, malformed-retained validation ordering, live
   `online` availability, retained link `online`, and retained diagnostic
   events now have complete executable coverage?
4. Can the HA repository independently materialize and execute the declared
   65 exact synthetic session payloads and assert the complete overflow
   boundary?
5. Is any load-bearing behavior still prose-only or incorrectly inferred by
   the reference consumer?

## Local Mechanical Validation

```text
Python unittest discovery from tests/: 244 tests passed
MQTT contract module:                 32 tests passed
golden fixture cases:                 91 unique cases
executable ordered scenarios:         31
exact topic suffixes:                 8
host-runnable shell safety suites:     10 passed
JSON syntax check:                     passed
Python compile check:                  passed
git diff --check:                      passed
```

Six runtime-only mutations were injected independently and each was
detected:

```text
disable diagnostic increments for semantic errors: detected
overwrite first non-running bridge result as adoption: detected
classify non-healthy link state as healthy refresh: detected
suppress retained malformed input before validation: detected
allow retired-session set to grow beyond 64: detected
require a running bridge before accepting startup synchronization: detected
```

No mutation changed the working tree. Manifest results are finalized with
the immutable commit.

Nothing in this packet authorizes merge, implementation, configuration, or
live action.
