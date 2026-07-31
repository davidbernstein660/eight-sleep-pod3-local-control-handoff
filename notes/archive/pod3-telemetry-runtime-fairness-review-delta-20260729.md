# Pod 3 Telemetry Runtime — Timestamp And Fairness Review Delta

Date: 2026-07-29

Mode: offline `telemetry_only` correction review

Review base:
`3408791ae92a81c73de53679a053f8191afed4ba`

Live authority: none

## Review Dispositions At The Base

Claude returned `PASS WITH ONE NON-BLOCKING NOTE`. The busy-path cadence
arithmetic passed, but a phase sweep showed that the fixed idle poll could
leave only about 21 milliseconds of practical margin below the ten-second
link limit. Claude recommended a deadline-bounded condition wait.

The HA-box agent returned `BLOCK` with two concrete counterexamples:

1. the post-`sendall()` monotonic sample used to validate handoff was
   discarded, so a scheduling pause before the next sample could extend the
   PUBACK deadline and shift the coordinator's cadence timestamp; and
2. repeated legal 4.9-second PUBACKs forced link-first selection forever,
   preserving the ten-second link cadence while starving bridge status
   beyond its 30-second contract.

The exact base reproduces the second sequence:

```text
link handoff/PUBACK:
   6.5 / 11.4
  11.8 / 16.7
  17.1 / 22.0
  22.4 / 27.3
  27.7 / 32.6
  33.0 / 37.9

preceding bridge handoff:  1.0
bridge gap at final ACK:  36.9 seconds
next selection:           status/link again
```

These are serviceability defects, not capability defects. This delta changes
only transport timing, publication scheduling, their contract text, and
offline tests. It does not change topics, payload schemas, UART access,
temperature approval, credentials, deployment gates, or live authority.

## E-1 — One Authoritative Handoff Timestamp

Immediately after `sendall()` returns, the transport captures exactly one
`handoff_completed` monotonic timestamp. That same value now:

- proves the 0.5-second handoff deadline;
- anchors `handoff_completed + PUBACK_DEADLINE_SECONDS`;
- is passed as the callback argument to the runtime coordinator; and
- starts the status cadence clock.

There is no second post-handoff sample from which either deadline can be
rebased. Callback or scheduler time consumes the PUBACK budget.

The regression models the reviewer's pause:

```text
handoff_completed captured:  100.5
callback/scheduler resumes:   102.5
PUBACK activity observed:     105.4
actual post-handoff delay:      4.9 seconds
accepted PUBACK maximum:        3.5 seconds
result:                       puback_timeout; connection aborted
callback timestamp:           exactly 100.5
```

Question E-1: Can any scheduling pause between completed `sendall()` and
PUBACK processing extend the PUBACK deadline or shift the coordinator's
cadence timestamp?

## E-2 — The Accepted PUBACK Bound Is Serviceable

The prior five-second bound is mathematically incompatible with all three
status promises when there is at most one packet in flight. From a completed
link handoff, one maximum link PUBACK, one lower-priority publication, and
the following link handoff require:

```text
current link PUBACK:          5.0
lower-priority handoff:       0.5
lower-priority PUBACK:        5.0
following link handoff:       0.5
minimum wire/service total:  11.0 seconds
link maximum:                10.0 seconds
```

No priority rule can make that sequence fit. The accepted PUBACK deadline is
therefore narrowed to 3.5 seconds. A slower local broker is classified
fail-closed as `puback_timeout`, forcibly disconnected, and re-entered
through the existing fresh-client/backoff/cutoff path.

At the new maximum:

```text
current link PUBACK:          3.5
lower-priority handoff:       0.5
lower-priority PUBACK:        3.5
following link handoff:       0.5
wire/service total:           8.0 seconds
explicit scheduler margin:    1.0 second
bounded total:                9.0 seconds
link maximum:                10.0 seconds
```

This remains a very generous local-LAN acknowledgement bound. It is not an
insecure fallback and does not affect UART.

Question E-2: Is every transport timing that remains accepted schedulable
without violating the ten-second link cadence?

## E-3 — Earliest-Deadline Status Service Cannot Drift

Status scheduling now separates two concepts:

- each topic's slot remains overwrite-only latest state; but
- each topic's service deadline is stored independently and cannot move when
  a newer unsent payload overwrites that slot.

That separation closes an additional starvation mechanism found while
testing the HA sequence. Previously, repeated current bridge payloads could
continually replace an unsent application payload and move the item's
derived deadline forward. The latest payload is still published, but it
inherits the original outstanding service deadline.

Once availability dependencies are satisfied, pending bridge, link, and
application statuses use earliest-deadline-first selection ahead of
diagnostic events. Availability-negative state remains absolute priority.

Derived release points:

```text
link lower-priority admission closes:
  10.0 - 3.5 - 2(0.5) - 1.0 = 4.5 seconds

idle link heartbeat releases:
  10.0 - 0.5 - 1.0 = 8.5 seconds

one link/lower/link service cycle with margin:
  2(3.5) + 2(0.5) + 1.0 = 9.0 seconds

bridge/application heartbeat release:
  30.0 - 2(9.0) = 12.0 seconds
```

The 12-second release permits two simultaneous non-link status heartbeats to
receive separate link-bounded service cycles before either 30-second
deadline.

The sustained regression uses only public coordinator operations and real
framed input. It applies continuous fresh UART frames, continuous diagnostic
event pressure, maximum 0.5-second handoffs, and maximum accepted 3.5-second
PUBACKs for 160 publication decisions. Observed maxima were:

```text
link handoff gap:         8.0 seconds  (limit 10)
bridge handoff gap:      24.0 seconds  (limit 30)
application handoff gap: 16.0 seconds  (limit 30)
```

Diagnostic events expired and were counted rather than replayed.

Question E-3: Under repeated maximum accepted PUBACKs, can link protection,
payload overwrites, or event pressure still starve bridge or application
status?

## E-4 — Idle Scheduling Is Deadline-Bounded

The publisher no longer treats a fixed 0.1-second poll as its only wakeup
bound. Before waiting, it calculates the earliest outstanding:

- bridge, link, or application heartbeat release; or
- diagnostic-event expiry.

The condition wait is capped by that time. A dedicated boundary regression
checks the full delay, one millisecond before release, and exact release.

The idle link release is also moved from 9.4 to 8.5 seconds. Even if thread
execution consumes the complete explicit one-second scheduler margin and the
socket consumes its complete 0.5-second handoff bound, the cadence reaches
at most ten seconds. The fix therefore does not depend on the approximately
21-millisecond margin observed at the review base.

Question E-4: Does any quiet-UART idle path still rely on repeated fixed
polls or sub-scheduler-tick timing margin to notice a status deadline?

## E-5 — Failure And Capability Boundary

Unchanged:

- exactly eight publish topics;
- no MQTT `SUBSCRIBE`;
- no UART write or device-control primitive;
- no command, service, or actuation surface;
- no raw diagnostic or hardware-identity publication;
- no credential or private endpoint in Git;
- runtime and temperature source approvals remain false;
- numeric service UID/GID remain unset;
- the systemd unit remains uninstalled and its enable marker absent; and
- no Pod, HA, broker, credential, ACL, firewall, or network state changed.

An over-3.5-second PUBACK remains a broker fault. It cannot close, drain,
reopen, or resynchronize UART. The reader thread continues independently.

Question E-5: Did any timestamp or fairness correction expand the
`telemetry_only` capability, privacy, deployment, or UART boundary?

## New Or Strengthened Deterministic Tests

```text
test_one_handoff_timestamp_anchors_callback_and_puback_deadline
test_link_admission_blocks_review_counterexample
test_link_admission_allows_safe_threshold_minus_epsilon
test_link_admission_boundary_grid_preserves_handoff_cadence
test_repeated_maximum_pubacks_serve_every_status_deadline
test_idle_wait_targets_status_release_deadline
test_status_cadence_uses_socket_handoff_not_puback_completion
```

The existing 162-case boundary grid now spans the 4.5-second admission point
with handoffs `0/0.25/0.5`, PUBACK waits
`0/1.75/3.5`, and following link handoffs `0/0.25/0.5`.

Final offline evidence:

```text
focused contract/transport/runtime tests: 93, pass
focused transport/runtime tests:          56, pass
full Python discovery:                    373, pass
randomized runtime actions:               80,000, pass
host-safe shell suites:                    10 pass, 2 expected target skips
Python 3.9 grammar/compile:                pass
systemd unit verification:                pass
diff/privacy/capability scans:             pass
manifest entries/check:                    257 / pass
```

The two pre-existing root/mount shell suites remain outside this offline
runtime delta and require no live target action.

## Requested Convergence Disposition

Review only this delta against exact base
`3408791ae92a81c73de53679a053f8191afed4ba`.

Requested outcomes:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — one concrete sequence that violates a stated hard invariant
```

Coverage suggestions without a violating sequence should be recorded for
the implementation/commissioning phase rather than reopening this bounded
correction.

Claude: focus on E-1 through E-5, especially the same-timestamp proof, idle
deadline wakeup, and whether the one-second scheduling margin is real.

HA-box coding agent: rerun both base counterexamples, then drive multiple
maximum accepted PUBACK cycles with simultaneous bridge/application demand.
Check that an overwritten status payload cannot move its existing deadline.

Neither review authorizes merge, installation, credentials, HA/broker
changes, Pod contact, or live execution.
