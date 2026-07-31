# Pod 3 Telemetry Runtime — Startup Cadence Review Delta

Date: 2026-07-29

Mode: offline `telemetry_only` correction review

Review base:
`66f3a885441ca35981440554ae74bc216cf246a0`

Live authority: none

## Review Dispositions At The Base

Claude returned `PASS`. Independent phase sweeps and 18 adversarial
steady-state combinations confirmed:

- one authoritative handoff timestamp;
- the schedulable 3.5-second PUBACK bound;
- deadline-bounded idle wakeups;
- worst observed steady-state bridge/link/application gaps of
  `24.0 / 8.5 / 16.5` seconds; and
- no capability or deployment-boundary change.

The HA-box agent passed E-1, steady-state E-3, E-4, and E-5, but returned one
startup-specific `BLOCK`. The fixed five-publication preamble bypasses normal
admission scheduling, and its former order placed link `synchronizing`
before retained bridge `online`.

At maximum accepted timing, the exact review base reproduces:

```text
availability/link offline:         handoff  0.5, PUBACK  4.0
availability/temperature offline:  handoff  4.5, PUBACK  8.0
bridge starting:                   handoff  8.5, PUBACK 12.0
link synchronizing:                handoff 12.5, PUBACK 16.0
bridge online:                     handoff 16.5, PUBACK 20.0

fresh post-cutoff frames:                   20.0
bridge running:                   handoff 20.5, PUBACK 24.0
following link healthy:           handoff 24.5

link handoff gap:                 12.0 seconds
contract maximum:                 10.0 seconds
```

All timings are individually legal. This delta incorporates the complete
preamble into the cadence proof.

The exact preamble reorder below closes that reported sequence. It is not the
entire correction. Adversarial follow-up found that a first fresh frame
arriving later in the protected link tail could still make the mandatory
`bridge running`-before-`link healthy` chain exceed ten seconds. The runtime
therefore also adds an explicit non-running startup cadence barrier described
in F-3. Review the reorder and barrier as one correction.

## F-1 — Safe Preamble Reordering

The five preamble items are now:

```text
1. availability/link         offline        retained
2. availability/temperature  offline        retained
3. status/bridge             starting       non-retained
4. availability/bridge       online         retained
5. status/link               synchronizing  non-retained
```

Only items 4 and 5 changed order.

This does not establish positive HA state early:

- retained bridge `online` is historical/negative-only input at the accepted
  HA consumer and can never establish readiness;
- retained link and temperature remain `offline`;
- the fresh bridge status remains `starting`, so bridge and all dependent
  gates remain unavailable; and
- the final fresh link status is `synchronizing`, which also cannot establish
  link readiness.

If the process crashes between items 4 and 5, the retained bridge LWT becomes
`offline`; link and temperature are already retained `offline`. A consumer
that reconnects in that interval receives no positive current-generation
evidence.

Question F-1: Does moving retained bridge `online` before fresh link
`synchronizing` weaken any retained-negative, active-tuple, freshness, or
fail-closed HA gate?

## F-2 — Exact Sequential-Preamble Regression

The regression uses:

- the real five-item tuple from `begin_connection()`;
- `publish_started()` and `publish_succeeded()` for every item;
- maximum accepted 0.5-second handoffs;
- maximum accepted 3.5-second PUBACKs;
- two real CRC-valid framed inputs immediately after bridge-online ACK; and
- the normal `finish_connection_startup()` and `next_publish()` path.

Result:

```text
availability/link offline:         handoff  0.5, PUBACK  4.0
availability/temperature offline:  handoff  4.5, PUBACK  8.0
bridge starting:                   handoff  8.5, PUBACK 12.0
bridge online:                     handoff 12.5, PUBACK 16.0
fresh post-cutoff frames:                   16.0
link synchronizing:                handoff 16.5, PUBACK 20.0
bridge running:                    handoff 20.5, PUBACK 24.0
following link healthy:            handoff 24.5

link handoff gap:                   8.0 seconds
contract maximum:                  10.0 seconds
margin:                             2.0 seconds
```

The test fails against the review base with the observed 12-second gap. It
does not complete all preamble items at one timestamp, mutate internal slots,
or inject private scheduler state.

Question F-2: Does this exact sequential regression close the HA reviewer's
reported five-preamble-item counterexample without collapsing the preamble
onto one synthetic timestamp?

## F-3 — Delayed-Frame Startup Cadence Barrier

The ordered first-positive chain consumes at most:

```text
bridge-running handoff:  0.5 seconds
bridge-running PUBACK:   3.5 seconds
healthy-link handoff:    0.5 seconds
total:                   4.5 seconds
```

The runtime permits that chain directly while no more than the derived
4.5-second lower-priority admission interval has elapsed since the preceding
link handoff. Above that boundary it first publishes and acknowledges another
link `synchronizing` observation. This cadence barrier:

- is non-retained and non-running;
- cannot establish link or temperature readiness;
- atomically discards unsent link/temperature positive slots while leaving
  the preamble's acknowledged retained offline gates in force;
- leaves `bridge running` unacknowledged;
- resets the link-handoff cadence before the ordered positive chain; and
- is followed by `bridge running`, then `link healthy`, never the reverse.

The delayed-frame regression completes the real preamble sequentially at
maximum accepted timing, waits until 0.1 seconds before the ordinary link
release, and then feeds two real CRC-valid frames:

```text
preceding link synchronizing:      handoff 16.5, PUBACK 20.0
fresh post-cutoff frames:                  24.9
cadence-barrier synchronizing:     handoff 25.4, PUBACK 28.9
  preceding-link gap:                       8.9 seconds
bridge running:                    handoff 29.4, PUBACK 32.9
following link healthy:            handoff 33.4
  barrier-to-healthy gap:                   8.0 seconds
```

A separate exact-boundary regression selects bridge `running` at both
`4.5 - 0.001` and exactly `4.5` seconds after the preceding link handoff,
then selects the `synchronizing` barrier at `4.5 + 0.001` seconds. Equality is
schedulable at exactly the ten-second outer bound when the complete
one-second execution allowance is consumed; treating equality as blocked
would allow the just-acknowledged barrier to reinsert itself indefinitely.

A 51-phase deterministic sweep places the first frame at every 0.1-second
offset from 3.5 through 8.5 seconds after the final fixed link handoff. Each
phase runs twice: with no scheduler delay and with the complete one-second
execution allowance after every relevant wake/PUBACK. Across all 102 timing
combinations it drives every selected item through maximum handoff and
PUBACK timing until `link healthy`; every consecutive link handoff remains
at or below ten seconds.

The barrier is also exercised with an approved valid-temperature observation
to model the future gated configuration. The regression proves that pending
numeric telemetry and positive link/temperature availability are discarded,
no redundant negative publication is inserted into the protected cadence,
and the next selected item after barrier PUBACK remains bridge `running`,
followed by link `healthy` eight seconds after the barrier handoff.

Question F-3: Can a fresh frame before, during, or after the final fixed
`synchronizing` item bypass the barrier or produce two consecutive
link-status handoffs more than ten seconds apart under accepted handoff,
PUBACK, and scheduler bounds?

## F-4 — Ordering After The Preamble

The positive-evidence chain remains unchanged:

```text
bridge running ACK
  -> healthy link status ACK
     -> retained link online
     -> application status when identity is complete
     -> valid temperature ACK
        -> retained temperature online
```

`bridge running` keeps its required precedence over `link healthy`. The
correction moves one non-running synchronization observation within the
all-unavailable preamble and may add another non-running synchronization
barrier before `bridge running`; it never lets healthy link state precede
running bridge state.

Question F-4: Are the preamble, optional cadence barrier, and post-cutoff
orders mutually consistent with the accepted HA state machine and token
dependencies?

## F-5 — Capability And Deployment Boundary

Unchanged:

- exactly eight publish topics;
- no MQTT `SUBSCRIBE`;
- no UART write or device-control primitive;
- no command, service, or actuation surface;
- no raw diagnostic or hardware-identity publication;
- no credential or private endpoint in Git;
- runtime and temperature approvals remain false;
- numeric service UID/GID remain unset;
- the systemd unit remains uninstalled and its enable marker absent; and
- no Pod, HA, broker, credential, ACL, firewall, or network state changed.

Question F-5: Did this startup-order/cadence correction expand capability,
privacy, deployment, or UART authority?

## New Or Strengthened Deterministic Tests

```text
test_post_connack_preamble_is_exact_and_cutoff_bound
test_sequential_preamble_preserves_first_live_link_cadence
test_delayed_first_frame_inserts_synchronizing_cadence_barrier
test_startup_cadence_barrier_brackets_direct_admission_boundary
test_startup_first_frame_phase_sweep_preserves_link_cadence
test_startup_barrier_supersedes_pending_positive_temperature
test_status_cadence_uses_socket_handoff_not_puback_completion
```

Final offline evidence:

```text
focused contract/transport/runtime tests: 98, pass
focused transport/runtime tests:          61, pass
full Python discovery:                    378, pass
host-safe shell suites:                    10 pass, 2 expected target skips
Python 3.9 grammar/compile:                pass
systemd unit verification:                pass
diff/privacy/capability scans:             pass
manifest entries/check:                    258 / pass
```

The two pre-existing root/mount shell suites remain outside this offline
runtime delta and require no live target action.

## Requested Convergence Disposition

Review only this delta against exact base
`66f3a885441ca35981440554ae74bc216cf246a0`.

Requested outcomes:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — one concrete sequence that violates a stated hard invariant
```

Claude: focus on F-1 through F-5, especially whether the reordered retained
positive and optional synchronization barrier remain structurally powerless,
and try to construct an unmodeled first-frame phase that exceeds cadence.

HA-box coding agent: rerun the exact five-publication sequence at maximum
timings; test fresh frames before, during, and after the final fixed
link-synchronizing publication; and attack both sides of the 4.5-second
direct-admission boundary.

Neither review authorizes merge, installation, credentials, HA/broker
changes, Pod contact, or live execution.
