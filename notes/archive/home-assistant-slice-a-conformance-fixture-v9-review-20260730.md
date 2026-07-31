# Home Assistant Slice A Conformance Fixture v9 Review

Date: 2026-07-30 UTC

Status: offline review candidate; no merge, Home Assistant change, broker
change, credential use, Pod contact, or live action

Authority base:

```text
repository main: 24b8b795802c2947522f274f83d724bf138ecfff
document contract: 0.1.0-draft.11
fixture format: pod3.telemetry.golden.v9
wire schema: pod3.telemetry.v1
topic generation: v1
```

## Why This Revision Exists

Home Assistant Slice A review found implementation paths that the accepted
fixture v8 prose covered but its ordered scenarios did not compose:

1. Pod unload could erase a detach-failure `restart_required` latch and orphan
   record.
2. A delayed link status could advance trackers for a terminal bridge tuple.
3. Active-cutoff violations on link, application, and temperature could fail
   closed without incrementing the HA diagnostic counter or naming the actual
   cause.
4. A healthy link received while bridge was still `starting` could be labeled
   `accept_link` even though link readiness remained false.

The correction is intentionally canonical-first. It extends the shared
fixture and its independent firmware-repository oracle before the HA
implementation changes, so both repositories must satisfy the same exact
inputs, transitions, and counters.

## Scope

The wire interface is unchanged:

- exactly eight topic suffixes;
- no MQTT Discovery publication;
- no Pod MQTT subscription;
- no command, service, control entity, or UART transmit path;
- no schema-field, payload-type, retain, QoS, identity, or privacy change.

The review delta contains:

- three context-valid exact-wire cases:
  `link_active_cutoff_mismatch`,
  `application_frame_at_active_cutoff`, and
  `temperature_frame_at_active_cutoff`;
- five coordinator scenarios covering terminal-tuple tracker immutability,
  per-bearing-topic cutoff accounting/classification, and non-ready healthy
  link classification;
- two lifecycle scenarios covering subscription-orphan and global-listener
  detach failures across Pod unload;
- modeled rejected setup, replacement-load, and partial-reacquisition
  attempts while the process restart latch remains set; and
- a nine-boundary verifier sweep proving Pod unload cannot clear any detach
  failure.

The fixture inventory is now:

```text
100 unique exact-wire cases
44 ordered scenarios
8 exact topic suffixes
```

## Load-Bearing Expected Behavior

### Terminal tuple

After `bridge running -> bridge offline`, delayed link status from the same
tuple is rejected. It cannot advance link `status_seq`, link/frame/error
high-waters, session frame high-water, refresh count, identity, arm, or
terminal state.

### Active cutoff

The three schema-valid contextual violations are distinct:

- link payload cutoff different from the active bridge cutoff:
  `reject_link_session_regression`;
- application `frame_seq <= active cutoff`:
  `reject_application_before_cutoff`; and
- temperature `frame_seq <= active cutoff` after fresh bridge/link gates:
  `reject_temperature_before_cutoff`.

Each increments `invalid_message_count` exactly once, invalidates only its
affected readiness, and does not roll back or fabricate an accepted
high-water.

### Non-running bridge

`bridge starting -> link healthy` may advance accepted link high-waters but
cannot establish link or temperature readiness. Its exact outcome is
`accept_link_nonhealthy`, not `accept_link`.

### Restart-only lifecycle latch

After either a topic-unsubscribe failure or connection-status-listener
removal failure:

- Pod unload removes resources still owned by the integration;
- `restart_required`, the orphan count, detach-error count, and the specific
  still-live orphan resource remain represented;
- Pod setup, MQTT replacement load, and partial reacquisition are rejected
  without changing that state; and
- only an HA process restart destroys the orphan and clears the latch.

The two orphan kinds remain distinct: a failed topic unsubscribe is a tracked
subscription that may enter MQTT's restore snapshot; a failed global
connection-status-listener removal is not a topic subscription.

## Discriminating Evidence

The exact new fixture was driven against HA Slice A draft PR head
`00bdf02f593bd6fd31b7c5a6f63eaa8f4c7cd4a4` in a disposable read-only clone.
It failed all five new coordinator scenarios for the intended reason:

```text
terminal delayed link: advanced frame/error/status trackers
link cutoff mismatch: no counter; identity classification
application at cutoff: no counter; identity classification
temperature at cutoff: no counter
healthy link before running: accept_link classification
```

Both detach-failure kinds also lost `restart_required`, orphan state, and the
detach-error count on Pod unload. This demonstrates that fixture v9 is
discriminating rather than a restatement that already passes the target.

The firmware-repository reference oracle passes the same exact fixture and
expects the corrected transitions.

## Verification

```text
python3 -B -m unittest tests.test_home_assistant_mqtt_contract
Ran 38 tests
OK

python3 -B -m unittest discover -s tests
Ran 379 tests
OK

jq inventory check: 100 cases / 44 scenarios / 8 topics
git diff --check: PASS
```

Artifact hashes before this review note and manifest refresh:

```text
0c39641d1ef3548930576785b1c0248a62b7307293fdd66384b78b9225602334  docs/home-assistant-mqtt-contract.md
f05d67278dfe9a92ceb3c63f57725f4d5c90a6dfd1c2e134b935486e3cf69eb2  fixtures/mqtt/pod3-telemetry-v1-golden.json
0d6e1ce4e37a1af048f8c748ef9f7ffeb671513ec0da5013ce009d599225573d  tests/test_home_assistant_mqtt_contract.py
```

## Reviewer Questions

1. Does terminal-tuple rejection now leave every active/retired identity,
   arm, sequence, refresh, and high-water field unchanged for delayed
   non-bridge evidence?
2. Do all three active-cutoff cases increment diagnostics exactly once,
   preserve prior trackers, and use a cause-specific outcome?
3. Does `accept_link_nonhealthy` correctly distinguish accepted link
   observations from established link readiness while bridge is non-running?
4. Do both orphan kinds survive Pod unload accurately, with all setup/load/
   reacquisition entry points rejected until process restart?
5. Are fixture v9's expectations sufficiently direct for the real HA
   coordinator/lifecycle tests, including the three modeled rejected actions?
6. Is the eight-topic telemetry-only capability and privacy boundary
   unchanged?

For convergence, a blocking response should provide a concrete violating
sequence against these exact artifacts or a specific HA `2026.7.1`
incompatibility. General future hardening belongs to implementation follow-up,
not another contract expansion.

No merge, installation, deployment, Home Assistant reload/restart,
MQTT/broker operation, credential handling, or Pod contact is authorized by
this packet.
