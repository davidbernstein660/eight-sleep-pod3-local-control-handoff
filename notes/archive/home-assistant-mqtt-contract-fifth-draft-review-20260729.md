# Home Assistant MQTT Contract Fifth-Draft Review

Date: 2026-07-29 UTC

## Scope And Authority

This is a documentation, exact-wire fixture, lifecycle fixture, and host-only
reference-oracle review. It does not authorize merge, implementation, Pod
contact, UART access, MQTT provisioning, Home Assistant configuration,
broker changes, network changes, priming, or actuation.

Review base:

```text
draft PR: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff/pull/1
base commit: d4f8f8d819f33c274c408b65c017edc6cfd05a27
base document contract: 0.1.0-draft.4
review document contract: 0.1.0-draft.5
wire schema unchanged: pod3.telemetry.v1
topic generation unchanged: v1
```

No Pod executable, recovery artifact, owner payload, UART helper, or live
configuration is changed by this revision.

## Exact Review Artifacts

```text
1ca8adf29b511c058a321793f65e1d28745fe1730aa6e0d2982dc96c0da8fd2e  docs/home-assistant-mqtt-contract.md
3cbdb71e31422d527ac86af8d8243dc8257bc3ea872006f0d816335929c7d8f9  fixtures/mqtt/pod3-telemetry-v1-golden.json
78947db44ebd9f863adb1c1053658df2456f109d91c2eca9472ac0054be0b482  tests/test_home_assistant_mqtt_contract.py
```

The immutable review commit is supplied after validation and push.
Reviewers must rehash that exact commit and must not review a floating
branch.

## Why Draft 5 Exists

The HA `2026.7.1` review found three remaining contract defects:

1. MQTT config-entry reload can copy subscriptions into a replacement client
   while unsubscribe closures retained by this integration still target the
   old client.
2. same-process MQTT connection advancement reset process-session
   frame/cutoff/counter/application high-water state, while offline,
   stopping, and deadline recovery did not terminalize, retire, and disarm
   with sufficient precision.
3. ordered fixtures named cases but did not execute a coordinator oracle;
   link/application scenarios did not first establish a bridge tuple, and no
   MQTT-client ownership lifecycle was executable.

Claude also identified a non-blocking fixture hole: every accepted Celsius
example happened to survive a binary-float `* 100` check, so a
`Decimal -> float` parser regression would remain green.

All four are addressed together.

## Independent HA Source Verification

The lifecycle finding was checked directly against the immutable HA
`2026.7.1` source:

- `MQTT.async_subscribe` tracks a `Subscription` on the current client and
  returns `partial(self._async_remove, subscription)`, binding cleanup to
  that client:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L983-L1044>
- `async_restore_tracked_subscriptions` copies tracked subscriptions into the
  replacement client:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/client.py#L886-L910>
- MQTT unload snapshots remaining subscriptions only after its unload
  sequence:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/components/mqtt/__init__.py#L701-L730>
- `ConfigEntry.async_on_state_change` is public, synchronous, and observes
  `UNLOAD_IN_PROGRESS` before the integration unload coroutine runs:
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/config_entries.py#L1024-L1062>
  and
  <https://github.com/home-assistant/core/blob/2026.7.1/homeassistant/config_entries.py#L1261-L1287>.

The reported failure is real. Waiting for a broker disconnect callback is
not equivalent to detaching before MQTT snapshots its tracked subscriptions.

## Finding 1 — MQTT Client Replacement Ownership

The contract now defines two cleanup scopes:

- a Pod config-entry scope that owns entities, coordinator, timers,
  `hass.data`, platform forwarding, and one listener on the exact MQTT
  `ConfigEntry`; and
- a current-MQTT-client scope that owns the connection listener and eight
  exact subscription unsubscribe callbacks.

On `UNLOAD_IN_PROGRESS`, the state listener synchronously invalidates the HA
generation, clears readiness, removes the current connection listener, and
invokes all eight current-client unsubscribe callbacks before returning.
That occurs before MQTT snapshots tracked subscriptions, so zero
**Pod-owned** subscriptions can enter `subscriptions_to_restore`.

This is intentionally not a requirement that HA's global restore set be
empty. Other integrations may legitimately own subscriptions and must remain
untouched.

Only a later `LOADED` state on the same MQTT entry permits one
lifecycle-token-tagged, transactional acquisition against the replacement
client. `FAILED_UNLOAD` and every other state remain detached and
unavailable. Pod unload removes the MQTT-entry state listener before normal
cleanup so it cannot schedule a reacquisition.

Fixture scenarios mechanically cover:

```text
C1 -> unload-in-progress -> C2 -> Pod unload -> Pod retry
C1 -> unload-in-progress -> failed-unload -> C2 recovery
```

At every step, the expected state names Pod-owned current subscriptions,
Pod-owned restored subscriptions, connection/state listeners, coordinator
count, and entity availability.

## Finding 2 — Process-Session High-Water And Terminal State

Same-process `mqtt_connection_seq` advancement now preserves:

- greatest connection, cutoff, and accepted UART frame;
- uptime and bridge fault/drop counters;
- link CRC/shape and temperature-frame counters;
- bridge version; and
- observed application version/build.

Only per-connection status-sequence/deduplication/readiness state resets.
A candidate newer connection must carry a cutoff at or beyond every frame HA
already accepted and preserve all session-scoped bridge high-waters before it
can be adopted. Later link/application messages must preserve their own
session high-waters.

Negative/recovery semantics are now distinct:

- exact bridge `offline` terminalizes only the current tuple; the same
  session can recover only with a valid higher connection;
- accepted `stopping` retires the whole process session;
- deadline expiry arms a possible session change without terminalizing the
  current tuple;
- a strictly newer current-tuple heartbeat recovers and disarms deadline
  adoption; and
- a complete foreign-session candidate received while unarmed is rejected
  and added to the bounded retired set, preventing that delayed process from
  becoming eligible during a later deadline.

Malformed/conflicting/regressed bridge evidence invalidates but never arms a
session change.

## Finding 3 — Executable Fixture V3

Fixture format `pod3.telemetry.golden.v3` contains exact wire cases plus
ordered scenarios with:

- an explicit model;
- an explicit named initial state;
- one wire case or lifecycle action per step; and
- machine-readable expected values for every load-bearing field affected by
  that step.

The host verifier now implements two pure reference oracles:

- coordinator identity/status/high-water/terminal-state behavior; and
- MQTT-client subscription ownership across reload/failure/unload/retry.

It materializes and schema-validates each referenced wire case, executes
every step, and compares the oracle snapshot to each declared expectation.
The old case-existence-only check is removed. Link and application
status-sequence scenarios first establish a valid bridge tuple.

New cases/scenarios cover:

- equal-sequence conflicting bytes for bridge, link, and application;
- frame/cutoff/uptime/counter regression across connection advancement;
- stable and changed application identity across advancement;
- offline followed by a late same-tuple heartbeat;
- deadline followed by current-tuple recovery and delayed foreign session;
- stopping followed by a higher connection from the retired session; and
- both normal and failed MQTT config-entry reload ownership.

The HA repository must run its real implementation against these same
ordered steps; checking case IDs or fixture hashes alone is insufficient.

## Claude Decimal Fixture

The load-bearing principle is adopted, but the suggested `13.07` literal is
not binary-float-sensitive in the Python runtime used here:

```text
13.07 * 100 -> 1307.0
```

The accepted fixture instead uses `16.01`, inside a realistic cooling band:

```text
Decimal("16.01") * 100 -> Decimal("1601")
float("16.01") * 100   -> 1601.0000000000002
```

The test proves the exact Decimal path accepts it and that the binary-float
path fails the exact-integer-centidegree check. This makes a parser
regression mechanically visible.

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

Please review the entire exact fifth draft, fixture, and host verifier:

1. Do process-session high-waters now survive same-session MQTT connection
   advancement without blocking a legitimate fresh process session?
2. Are offline tuple terminalization, stopping session retirement, deadline
   recovery/disarm, and unarmed foreign-session retirement mutually
   consistent and fail closed?
3. Does the reference oracle encode the written contract without silently
   weakening retained-negative-only or current-generation requirements?
4. Does `16.01` reliably lock in the Decimal requirement?
5. Did lifecycle hardening alter any no-subscription/no-publish capability
   boundary?

## Reviewer Questions — Home Assistant Agent

Please review against exact HA `2026.7.1`, including the cited source:

1. Does synchronously invoking the old client's unsubscribe callbacks from
   the MQTT entry's `UNLOAD_IN_PROGRESS` state listener remove Pod-owned
   subscriptions before MQTT snapshots them?
2. Does keeping only that entry-state listener across reload, then acquiring
   a fresh connection listener and eight subscriptions after `LOADED`, avoid
   old-client callback ownership and duplicate coordinators?
3. Is remaining detached on `FAILED_UNLOAD`, with transactional acquisition
   only after later `LOADED`, the correct fail-closed recovery?
4. Do the exact tuple rules close both reported rollback sequences,
   including high-water preservation across a higher connection?
5. Can the HA implementation execute fixture-v3 lifecycle/coordinator steps
   directly, and do any expected fields conflict with HA callback ordering?
6. Are any additional failure-injection boundaries required around the
   MQTT-entry state listener or reacquisition task?

## Local Mechanical Validation

```text
Python unittest discovery from tests/: 232 tests passed
MQTT contract module:                 20 tests passed
golden fixture cases:                 65 unique cases
executable ordered scenarios:         12
host-runnable shell safety suites:     10 passed
MANIFEST.sha256:                       235 entries, 0 mismatches
JSON syntax check:                     passed
git diff --check:                      passed
```

`tests/test_owner_policy_stock_root.sh` requires root plus a mounted stock
rootfs, and `tests/test_prepare_pod3_owner_access_dry_run.sh` requires the
exact read-only clone/mount arguments. Neither is relevant to this
documentation-only delta, neither was given a substitute target, and neither
is represented as a pass.

The immutable head is supplied after commit and push.

Nothing in this packet authorizes merge, implementation, configuration, or
live action.
