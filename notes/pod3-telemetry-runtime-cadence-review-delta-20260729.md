# Pod 3 Telemetry Runtime — Link Cadence Review Delta

Date: 2026-07-29

Mode: offline `telemetry_only` correction review

Review base:
`8d9c210abdd25b1b218f0549b20a219d254a2499`

Live authority: none

## Review Dispositions At The Base

Claude returned `PASS` after discriminating shutdown injection, in-flight
heartbeat, cadence-boundary, and capability tests.

The HA-box agent returned `BLOCK` with one remaining D-2 timing sequence:

```text
preceding link handoff:                         1.3
diagnostic event selected:                     6.1
diagnostic event PUBACK:                      11.0
following link selected:                      11.0
following link handoff:                       11.4
observed link-handoff gap:                    10.1 seconds
contract maximum:                             10.0 seconds
```

The exact base implementation reproduces that sequence. Its prior
reservation budget covered the lower-priority publication's PUBACK and one
publisher poll, but not the following link packet's own nonzero socket
handoff.

This delta addresses only that counterexample and its transport-bound
prerequisite. It does not change the topic set, payload schema, UART path,
temperature policy, credentials, deployment gates, or live authority.

## C-1 — Publish Handoff Has Its Own Enforced Bound

The transport now separates two phases:

```text
MQTT PUBLISH socket sendall handoff:  0.5 seconds maximum
PUBACK after completed handoff:       5.0 seconds maximum
```

Before `sendall()`, the socket timeout is set to exactly 0.5 seconds. A
handoff timeout:

- aborts the connection;
- raises `MqttPublishHandoffTimeout`;
- classifies as `transport_lost`, not `puback_timeout`; and
- cannot call the cadence callback.

An absolute monotonic deadline is checked again after `sendall()` returns.
A socket implementation that returns successfully after the deadline is
therefore rejected identically and cannot advance cadence.

Immediately after `sendall()` returns, the transport captures the independent
five-second PUBACK deadline. It captures that deadline before invoking the
coordinator callback, so callback execution consumes rather than extends the
PUBACK budget. The absolute deadline is checked again after packet receipt;
a late successful receive is still a `puback_timeout`.

The callback remains the only production path that records a publication
start. Selection does not start or alter the cadence clock.

Question C-1: Can any successful MQTT `PUBLISH` take more than 0.5 seconds to
complete its socket handoff, or receive more than five additional seconds for
PUBACK?

## C-2 — Two-Stage Link Admission

The hard link-status cadence is measured between completed socket handoffs.
With one MQTT packet in flight, safe admission must cover:

```text
remaining lower-priority handoff:       0.5
remaining lower-priority PUBACK:        5.0
following link handoff:                 0.5
one publisher-poll headroom:            0.1
total protected tail:                   6.1 seconds
```

The derived admission points are:

```text
lower-priority admission closes:  10.0 - 6.1 = 3.9 seconds
idle link heartbeat releases:     10.0 - 0.5 - 0.1 = 9.4 seconds
```

After 3.9 seconds from the preceding link handoff:

- a pending lower-priority item causes link status to publish first;
- no lower-priority item can be selected ahead of link;
- keepalive `PINGREQ` is suppressed throughout the protected tail;
- if no work is pending, the publisher remains idle rather than flooding
  early heartbeats; and
- an idle heartbeat is released at 9.4 seconds, leaving its complete
  handoff bound plus poll headroom before the ten-second maximum.

Availability-negative publications retain absolute fail-closed priority.
A diagnostic event that cannot meet its two-second prompt window is dropped
and counted; it is never replayed. A keepalive round trip has a shorter
complete bound than the protected lower-priority publish, so the same
admission cutoff covers it when selected before the protected tail.

Question C-2: Does any lower-priority status, event, positive availability,
telemetry, or keepalive path remain selectable after the 3.9-second
admission cutoff and before the protected link handoff?

## C-3 — Exact Boundary Regressions

The new regressions use only coordinator public operations and real framed
input. They do not inject slot, timestamp, or state internals.

### Review counterexample

```text
preceding link handoff:            1.3
event arrival:                     6.1  (elapsed 4.8)
selected item:                     status/link, not event
link handoff with 0.4 s duration:  6.5
link gap:                          5.2 seconds
```

The event remains bounded. Under a near-deadline link PUBACK it expires,
drops, and increments the visible diagnostic-event drop counter.

### Threshold minus epsilon

The complementary regression proves the guard is not over-conservative:

```text
event selection:          admission cutoff - 0.1
event handoff duration:   0.4 seconds
event PUBACK wait:        4.9 seconds
publisher headroom:       represented before link release
link handoff duration:    0.4 seconds
resulting link gap:       9.81 seconds
```

The event is admitted and acknowledged, the link is then selected, and its
nonzero handoff remains below the ten-second limit.

An additional 162-case boundary grid crosses the cutoff from both sides and
combines handoff durations `0/0.25/0.5`, PUBACK waits `0/2.5/5`, and following
link handoffs `0/0.25/0.5`. Every resulting link-handoff gap is at most ten
seconds.

The existing in-flight regression still proves that neither reader ticks nor
elapsed heartbeat deadlines can create a duplicate while a packet is
sending or awaiting PUBACK.

Question C-3: Do the two regressions cover both sides of the admission
boundary, including a near-deadline lower-priority PUBACK and nonzero
following link handoff?

## C-4 — Contract And Failure Semantics

The canonical contract now names:

- the 0.5-second handoff bound;
- the independent post-handoff five-second PUBACK deadline;
- the 3.9-second lower-priority cutoff;
- early link-first behavior when work is pending;
- the idle 9.4-second heartbeat release; and
- the arithmetic from which both admission points derive.

A handoff timeout is a network/transport fault. It does not touch, close,
drain, reopen, or resynchronize UART. The fresh-client reconnect and
post-CONNACK cutoff rules are unchanged.

Question C-4: Are the transport implementation, scheduler arithmetic,
contract wording, and failure classification mutually consistent?

## Capability And Deployment Boundary

Unchanged:

- exactly eight publish topics;
- no MQTT `SUBSCRIBE`;
- no UART write or device-control primitive;
- no command, service, or actuation surface;
- no raw diagnostic or hardware-identity publication;
- no credential or private endpoint in Git;
- runtime and temperature source approvals remain false;
- numeric service UID/GID remain unset;
- the service is uninstalled and the enable marker is absent; and
- no Pod, HA, broker, credential, ACL, firewall, or network state changed.

Question C-5: Did this timing correction expand the accepted
`telemetry_only` capability, privacy, or deployment boundary?

## New Or Strengthened Deterministic Tests

```text
test_publish_handoff_timeout_is_transport_loss
test_late_successful_handoff_return_is_rejected
test_late_successful_puback_return_is_rejected
test_sent_callback_runs_after_send_and_before_puback_receive
test_link_admission_blocks_review_counterexample
test_link_admission_allows_safe_threshold_minus_epsilon
test_link_admission_boundary_grid_preserves_handoff_cadence
test_link_admission_prevents_lower_priority_starvation
test_keepalive_is_withheld_inside_link_admission_guard
test_status_cadence_uses_socket_handoff_not_puback_completion
```

Final offline evidence:

```text
focused transport/runtime tests: 53, pass
full Python discovery:           370, pass
randomized runtime actions:      80,000, pass
host-safe shell suites:          10 pass, 2 expected target skips
Python 3.9 grammar/compile:       pass
systemd unit verification:       pass
diff/privacy/capability scans:   pass
manifest entries/check:          256 / pass
```

The two pre-existing root/mount shell suites were not run without elevation;
they do not cover this runtime delta. The manifest is regenerated only after
this note and all tracked changes are finalized.

## Requested Disposition

Review only this delta against exact base
`8d9c210abdd25b1b218f0549b20a219d254a2499`.

Requested outcomes:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — concrete remaining counterexample
```

Claude: focus on C-1 through C-5, especially whether the separated transport
deadlines and derived admission arithmetic are complete.

HA-box coding agent: reproduce the prior 10.1-second sequence, then focus on
the threshold-minus-epsilon case and the exact 3.9/9.4 boundaries.

Neither review authorizes merge, installation, credentials, HA/broker
changes, Pod contact, or live execution.
