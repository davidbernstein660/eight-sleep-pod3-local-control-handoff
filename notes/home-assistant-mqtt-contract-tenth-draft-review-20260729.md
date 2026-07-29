# Home Assistant MQTT Contract Tenth-Draft Convergence Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, exact-wire fixture, lifecycle fixture, and host-only
reference-consumer review. It does not authorize merge, implementation, Pod
contact, UART access, MQTT provisioning, Home Assistant configuration, broker
changes, network changes, priming, or actuation.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: 1bc6df796048d9552ba39313939061fd9c7cec50
base document contract: 0.1.0-draft.9
review document contract: 0.1.0-draft.10
base fixture format: pod3.telemetry.golden.v7
review fixture format: pod3.telemetry.golden.v8
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, HA runtime,
broker configuration, or live configuration is changed by this revision.

## Exact Review Artifacts

```text
87fd219d7cee5f78b2913e0942fe1d8821802eac93c6c2771e0014fe3e1981b9  docs/home-assistant-mqtt-contract.md
1df9ee47abb4f01a9c6859a08e2333605ad85ff131717d1456a17ab61f9d9f00  fixtures/mqtt/pod3-telemetry-v1-golden.json
9f3cca4a3899c2bb33beac34a87228e25919be9155ffbeb691b77e9186667b03  tests/test_home_assistant_mqtt_contract.py
```

The immutable review commit is supplied after validation and push. Reviewers
must rehash that exact commit and must not review a floating branch.

## Review-Convergence Rule

This contract review has now consumed more than twelve attended hours across
ten drafts. That fact does not waive a real defect. It does require a bounded,
falsifiable standard for another blocking disposition.

After the three exact Draft 9 findings below are verified, a new blocker must
provide at least one of:

1. a concrete ordered delivery/action sequence against the exact Draft 10
   artifact that violates a stated current requirement;
2. a specific incompatibility with the public Home Assistant `2026.7.1` API
   or lifecycle behavior on which the design relies; or
3. a mechanical path that violates the telemetry-only capability, privacy,
   freshness, or fail-closed boundary.

A request to add another permutation without a distinct plausible failure
path is a non-blocking coverage suggestion. The fixture is a bounded
executable specification, not an exhaustive model checker over every possible
message interleaving. Previously accepted architecture should not be reopened
without new contradictory evidence.

If both reviewers find no concrete counterexample under this rule, the
requested disposition is `PASS`, the document/fixture pair is frozen for the
first implementation, and further proof moves to the real HA integration
tests. Merge and implementation still require separate owner authorization.

## Why Draft 10 Exists

The Home Assistant `2026.7.1` review confirmed that Draft 9 fixed the
represented Draft 8 paths, then identified three contained proof gaps:

1. online-after-offline preservation had not been composed with a nonempty
   retired-session set;
2. new-session adoption began from bridge-only A state, so complete clearing
   of A link/application/temperature/event state was not load-bearing; and
3. event identity rejection was confounded with a pre-cutoff frame, while
   rejection and conflict scenarios did not prove preservation of an already
   accepted canonical event.

Draft 10 closes exactly those gaps. It does not change the architecture,
topic set, wire schema, payload schema, or capability boundary.

## Finding 1 — Online Cannot Clear A Nonempty Retired Set

The new executable sequence is:

```text
A/1 running
A/1 bridge offline
B/1 running; A becomes retired
B/1 bridge offline
bridge online, retain=false
bridge online, retain=true
late A/2 running status
```

After B goes offline, both online deliveries must preserve:

```text
active_tuple=B/1
bridge_ready=false
session_change_arm=offline
current_tuple_terminal=true
retired_sessions=[A]
```

The late A delivery remains `reject_retired_session`. It cannot clear the
retired set, replace B's identity/high-waters, clear B's terminal/offline
state, or advance the accepted B status sequence.

## Finding 2 — New-Session Adoption Clears Fully Primed A State

Both new-process scenarios now prime A with:

```text
A bridge running
A link healthy
A application identity observed
A valid temperature accepted
A diagnostic event accepted
```

The scenarios then independently arm through bridge `offline` and bridge
deadline expiry before delivering B `starting -> synchronizing -> running`.

At B `starting`, the expected snapshot explicitly proves:

- A is retired and B/1 becomes active but unavailable;
- A link/application/temperature/event readiness is false;
- A session, cutoff, uptime, broker, event-drop, CRC, shape, link-frame,
  temperature-frame, application-frame, temperature-payload, and
  diagnostic-event frame trackers are cleared before B initializes its own
  session values;
- A link/application status-sequence trackers are cleared;
- A link/application/temperature/event refresh counters are zero;
- A accepted event IDs and canonical bytes are gone;
- A application version/build identity is gone; and
- the one offline/deadline arm is consumed.

B link `synchronizing` remains unavailable. Only B bridge `running`
establishes bridge readiness.

## Finding 3 — Event Rules Are Isolated And Preserve Accepted State

The foreign event now uses frame `124`, strictly above the active cutoff
`120`; its rejection therefore depends on identity mismatch rather than also
being explainable by the cutoff rule.

The rejection scenario first accepts A event frame `123`. It then delivers:

```text
foreign B event frame 124
A event frame 120 at the cutoff
```

Each rejection increments exactly once while the accepted A event ID,
canonical bytes, count, and frame high-water remain unchanged.

The duplicate/conflict scenario now ends by replaying the original exact
event bytes after the equal-ID/different-bytes conflict. The replay must
remain an uncounted duplicate. This proves the conflict did not replace the
stored canonical bytes.

## Shared Fixture And Capability Boundary

Fixture v8 contains:

```text
97 unique exact-wire cases
37 executable ordered scenarios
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

## Questions For Both Reviewers

Please review the complete exact Draft 10, fixture v8, and verifier:

1. Does the new A-retired/B-offline composition prove both online delivery
   forms preserve the nonempty retired set, B terminal/arm state, and B
   identity/high-waters before late A is rejected?
2. Do both fully primed new-process scenarios prove every A-dependent
   tracker, accepted event, refresh counter, and application identity clears
   at B `starting`, without delaying B adoption until `running`?
3. Is event identity rejection isolated above the cutoff; do both rejection
   branches preserve the accepted event; and does original-byte replay prove
   a conflict cannot replace canonical bytes?
4. Does any Draft 10 change alter the eight-topic/no-control capability
   boundary or conflict with Home Assistant `2026.7.1` behavior?
5. If blocking, what exact ordered sequence, HA API mismatch, or prohibited
   capability path satisfies the convergence rule above?

## Local Mechanical Validation

```text
Python unittest discovery from tests/: 248 tests passed
MQTT contract module:                 36 tests passed
golden fixture cases:                 97 unique cases
executable ordered scenarios:         37
exact topic suffixes:                 8
host-runnable shell safety suites:     10 passed
MANIFEST.sha256 entries:               240 passed
JSON syntax check:                     passed
Python compile check:                  passed
git diff --check:                      passed
```

Runtime mutations target the three findings directly and are reported with
the immutable review commit:

```text
online delivery clears a nonempty retired-session set: detected
new-session adoption preserves primed A application identity: detected
foreign-event identity check removed above cutoff: detected
event rejection clears an accepted event: detected
equal-ID conflict replaces canonical event bytes: detected
```

No mutation may change the working tree. Manifest results are finalized with
the immutable commit.

Nothing in this packet authorizes merge, implementation, configuration, or
live action.
