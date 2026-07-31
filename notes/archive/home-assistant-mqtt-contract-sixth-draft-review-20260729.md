# Home Assistant MQTT Contract Sixth-Draft Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, exact-wire fixture, lifecycle fixture, and host-only
reference-oracle review. It does not authorize merge, implementation, Pod
contact, UART access, MQTT provisioning, Home Assistant configuration,
broker changes, network changes, priming, or actuation.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: 4f6fc7b7d5d08aa80362ed00dbd6f745f182b3dd
base document contract: 0.1.0-draft.5
review document contract: 0.1.0-draft.6
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, or live
configuration is changed by this revision.

## Exact Review Artifacts

```text
60cf243cd85d542161fed6eb471e8516f76996d6a86b8082d522c3d7769ab7e4  docs/home-assistant-mqtt-contract.md
a723cd8926e24865ba69535bc424261fb6cb295cc55cd5cd15b5035687db486e  fixtures/mqtt/pod3-telemetry-v1-golden.json
3d611d35993937ef6d32086b9d9b0e7da26b020561772d82eaba776aa85656d5  tests/test_home_assistant_mqtt_contract.py
```

The immutable review commit is supplied after validation and push.
Reviewers must rehash that exact commit and must not review a floating
branch.

## Why Draft 6 Exists

The HA `2026.7.1` review of exact Draft 5 found three blockers:

1. Draft 5 modeled `FAILED_UNLOAD -> LOADED` recovery inside one HA process,
   but `FAILED_UNLOAD` is non-recoverable in the target HA release.
2. The written process-session rules included link, temperature,
   application, and diagnostic-event frames, but the reference coordinator
   did not enforce link/application frame regression and could not apply
   temperature or diagnostic-event scenario cases.
3. Scenario comparison accepted partial `expect` objects, so a fixture could
   omit a changed dependent readiness or high-water field and still pass.

The HA review also asked for failure injection at every detach and
reacquisition boundary. Draft 6 addresses those boundaries rather than
leaving them as implementation-time prose.

## Independent HA Source Verification

The failed-unload claim was checked directly against immutable HA `2026.7.1`
source:

- `ConfigEntryState.FAILED_UNLOAD` has `recoverable=False`, while the enum
  documents that unload/reload is allowed only for recoverable states:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/config_entries.py#L147-L183>
- an unload failure or exception sets `FAILED_UNLOAD`:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/config_entries.py#L1024-L1062>
- `async_reload()` calls the unload path, whose public recoverability guard
  raises `OperationNotAllowed` for a non-recoverable state:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/config_entries.py#L2423-L2485>.
- state-listener exceptions are logged and suppressed rather than escaping:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/config_entries.py#L1261-L1287>.

The review correction is valid. Draft 6 does not claim an impossible
same-process recovery.

## Finding 1 — Failed Unload Requires A Process Boundary

Normal MQTT C1-to-C2 reload remains unchanged:

```text
C1 with 8 Pod subscriptions
  -> UNLOAD_IN_PROGRESS synchronously detaches all Pod client resources
  -> successful replacement C2 transactionally acquires exactly 8
```

Failure now has a distinct path:

```text
C1 with 8 Pod subscriptions
  -> UNLOAD_IN_PROGRESS detaches
  -> FAILED_UNLOAD
  -> public in-process reload is rejected
  -> Pod integration stays unavailable and does not reacquire
  -> controlled HA restart destroys the old coordinator/listeners
  -> clean C2 setup acquires exactly 8
```

The lifecycle oracle rejects direct `mqtt_loaded` after `FAILED_UNLOAD`.
Fixture state records `restart_required`, HA process generation, listener
counts, subscription counts, orphan count, and entity availability.

If an unsubscribe or connection-listener cleanup itself raises, every other
cleanup is still attempted. Because HA suppresses state-listener exceptions,
the design does not rely on raising to abort MQTT unload. Any surviving
callback is lifecycle/generation gated, the process enters
`restart_required`, no reacquisition occurs, and a controlled HA restart
destroys the orphan.

The exact failure-injection boundary lists contain the MQTT connection
listener and subscriptions `1..8` for both detach and reacquisition.
Additional scenarios cover:

- a failed detach copied as an inert orphan until restart;
- Pod unload while reacquisition is scheduled;
- MQTT unload while three subscriptions have been partially reacquired; and
- acquisition failure after partial reacquisition, with complete rollback.

## Finding 2 — All UART-Bearing Topics Feed Session High-Water

The reference coordinator now separately tracks:

- greatest link `frame_seq`;
- greatest application `frame_seq`;
- greatest accepted temperature payload `frame_seq`;
- greatest accepted diagnostic-event `frame_seq`; and
- the greatest accepted UART frame across all four sources.

A greater `status_seq` cannot make a lower link/application `frame_seq`
fresh. The affected gate invalidates, the new status sequence remains
consumed, and frame high-water does not roll back.

Two exact rollback scenarios establish:

```text
accepted temperature frame 200 -> same-session connection cutoff 130 -> reject
accepted diagnostic event frame 200 -> same-session connection cutoff 130 -> reject
```

In both, the active tuple remains `A/1`, dependent readiness clears, and the
session frame high-water remains `200`. This makes the written
link/temperature/application/event rule executable rather than aspirational.

During this work, one adjacent oracle defect was corrected: a byte-identical
QoS-1 temperature duplicate is ignored without refreshing freshness and
without changing existing availability. Conflicting-equal or lower
temperature sequences still invalidate.

## Finding 3 — Strict Scenario Expectations

Fixture format is now `pod3.telemetry.golden.v4`.

Every initial state is a complete oracle snapshot. Each step is constrained
three ways:

1. `scenario_expectation_requirements` names the load-bearing fields required
   for each coordinator topic/action and the complete lifecycle snapshot.
2. `coordinator_outcome_invariants` independently fixes readiness effects for
   adoption, invalidation, terminalization, and rejection outcomes.
3. Every field that changes must appear in `expect`; any unlisted field is
   asserted equal to its pre-step value.

The verifier has a negative regression test that deliberately changes an
unlisted high-water field and proves the scenario assertion fails. The
previous subset-only loop is gone.

Fixture v4 contains:

```text
71 exact-wire cases
20 executable ordered scenarios
8 exact topic suffixes
```

The HA repository must execute its real coordinator and lifecycle against
the same complete initial snapshots, required fields, outcome invariants,
step expectations, and implicit-unchanged rule.

## Properties Intentionally Unchanged

- exactly eight Pod publish topics;
- no MQTT Discovery from the Pod;
- no Pod MQTT subscription;
- no command topic/handler or UART transmit path;
- no HA MQTT publish, service, command entity, or control callback;
- retained messages provide positive evidence never, negative evidence only;
- no offline telemetry/event replay;
- MQTT faults do not close or resynchronize a healthy UART;
- UART helper/bridge exclusive ownership remains mandatory; and
- wire schema remains `pod3.telemetry.v1` because implementation has not
  begun.

## Reviewer Questions — Claude

Please review the entire exact sixth draft, fixture v4, and host verifier:

1. Is the `FAILED_UNLOAD` process-restart boundary internally consistent with
   normal C1-to-C2 reload and fail-closed callback gating?
2. Do link/application frame regressions leave their high-waters unchanged,
   and do temperature/event frame `200` cases correctly block a cutoff-`130`
   connection candidate?
3. Do required expectation fields, outcome invariants, and
   changed-versus-unchanged checking make the scenarios strict without
   circularly deriving all acceptance semantics from the oracle?
4. Are detach/reacquisition failure boundaries complete and proportionate?
5. Did any revision alter the eight-topic, no-subscription, no-publish/no-
   control capability boundary?

## Reviewer Questions — Home Assistant Agent

Please freshly review exact HA `2026.7.1` behavior and the full artifacts:

1. Does `FAILED_UNLOAD` correctly remain unavailable for the process, reject
   in-process reload, and recover only after a controlled HA restart and
   clean setup?
2. Are normal `UNLOAD_IN_PROGRESS` detachment and successful C1-to-C2
   reacquisition still valid?
3. Do the coordinator rules and scenarios now enforce link/application
   frame anti-regression and include temperature/event frames in the
   process-session cutoff gate?
4. Can the HA implementation run fixture-v4's strict
   required-field/outcome/implicit-unchanged model directly?
5. Are the modeled detach failure, scheduled-task cancellation, partial
   reacquisition, second unload, and acquisition-failure boundaries
   sufficient? If not, identify the exact missing callback transition.

## Local Mechanical Validation

```text
Python unittest discovery from tests/: 235 tests passed
MQTT contract module:                 23 tests passed
golden fixture cases:                 71 unique cases
executable ordered scenarios:         20
host-runnable shell safety suites:     10 passed
MANIFEST.sha256:                       236 entries, 0 mismatches
JSON syntax check:                     passed
git diff --check:                      passed
```

`tests/test_owner_policy_stock_root.sh` requires root plus a mounted stock
rootfs, and `tests/test_prepare_pod3_owner_access_dry_run.sh` requires the
exact read-only clone/mount arguments. Neither is relevant to this
documentation-only delta, neither was given a substitute target, and neither
is represented as a pass.

The immutable head and final manifest result are supplied after commit and
push.

Nothing in this packet authorizes merge, implementation, configuration, or
live action.
