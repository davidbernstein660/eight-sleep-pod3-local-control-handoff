# Pod 3 Telemetry Runtime — First Review Delta

Date: 2026-07-29

Mode: offline `telemetry_only` correction review

Review base:
`7531471d21c6dc4298ab441742ecf38eb97f10ad`

Live authority: none

## Review Dispositions At The Base

Claude returned `PASS` after a stalled-publisher concurrency harness and
capability/privilege/shutdown review.

The HA-box agent returned `BLOCK` with three concrete counterexamples:

1. parser acceptance could occur before `CONNACK` while state commit occurred
   afterward, making an old frame appear post-cutoff;
2. a queued duplicate bridge heartbeat could delay link status beyond its
   ten-second publication contract; and
3. a local exception while constructing shutdown evidence could escape the
   narrow exception guard, after which `finally` sent graceful DISCONNECT and
   suppressed the LWT while retained bridge availability remained online.

This delta addresses exactly those findings and adds deterministic
regressions. It does not change the topic set, wire schema, temperature
policy, deployment gates, UART permissions, MQTT subscription boundary, or
live authority.

## D-1 — Parser Commit And Cutoff Are Atomic

Previously:

```text
reader: parser.feed(frame 3)  [outside coordinator lock]
publisher: begin_connection captures state.frame_seq == 2
reader: state.accept(frame 3) [inside coordinator lock]
```

The parser had accepted frame 3 before `CONNACK`, but HA saw:

```text
frame_seq: 3
mqtt_cutoff_frame_seq: 2
```

That violated the current-connection evidence boundary.

`RuntimeCoordinator.feed_uart()` now holds the coordinator condition/RLock
across:

```text
parser feed and CRC/shape decision
-> frame decode
-> TelemetryState.accept
-> publication scheduling
```

`begin_connection()` uses that same lock. It therefore occurs wholly before
parser acceptance or wholly after state commit; no half-accepted frame is
visible.

The regression test inserts a barrier after the real parser advances frame 3
but before `feed()` returns. A concurrent `begin_connection()` must remain
blocked. After release:

- state commits frame 3;
- cutoff is exactly 3;
- no positive post-cutoff publication exists yet; and
- only frame 4 permits bridge `running`.

Question D-1: Is there any remaining parser/state/cutoff interleaving in
which a frame accepted before the connection boundary can be represented as
`frame_seq > mqtt_cutoff_frame_seq`?

## D-2 — One In-Flight Publication And Deadline-Ordered Heartbeats

The coordinator now explicitly owns one `_in_flight` `PublishItem`.
`next_publish()` cannot return another item until the first is acknowledged
or the connection is discarded. The item is reserved at selection, but the
production cadence timestamp is updated only by an `on_sent` callback after
socket `sendall()` completes and before the client starts waiting for
PUBACK. It is neither guessed before the socket handoff nor delayed until
acknowledgement.

Consequences:

- reader ticks cannot queue a same-topic heartbeat merely because PUBACK has
  not returned;
- a queued status does not become falsely overdue while its prior instance
  is in flight;
- acknowledgement must match the exact in-flight token; and
- reconnect clears the in-flight item and all publication-start state.

Link status is admitted one complete five-second PUBACK window, plus one
publisher-poll interval of headroom, before its ten-second hard publication
deadline. This may publish a heartbeat early; it never relaxes the
ten-second maximum. A same-topic heartbeat is not admitted while that topic
is already in flight, including the bounded `sendall()` interval before the
handoff callback.

When multiple status items are pending, the scheduler chooses the earliest
hard deadline derived from the preceding publication start:

```text
link:        prior start + 10 seconds
bridge:      prior start + 30 seconds
application: prior start + 30 seconds
```

Two ordering constraints remain stronger than deadline ordering:

- the first post-cutoff bridge `running` status must precede all dependent
  positive state; and
- a healthy link status must be acknowledged before its token-bound retained
  link `online`.

Once admitted into its deadline window, status precedes an optional
diagnostic event or ordinary positive state. This is the load-shedding
choice required to preserve status cadence under a slow broker.

Negative availability still has absolute first priority. Diagnostic events
remain prompt and bounded; if a reserved status or slow broker prevents
their selection within two seconds, they are dropped and counted rather than
replayed.

The regression recreates the reviewer's allowed slow-PUBACK timeline with
the preceding link publication at `20.5` and bridge deadline at `30.6`.
It verifies:

- link is reserved and starts at `25.5`;
- a pending diagnostic event cannot preempt that reserved link status;
- no second item can be selected while it is in flight;
- at `30.6`, bridge has the earlier deadline and is selected;
- reader ticks while bridge is selected, both before socket handoff and
  during the later PUBACK wait, cannot queue/select a duplicate bridge; and
- the next link publication starts at `35.5`, exactly ten seconds after the
  preceding link start.

Question D-2: Can a status heartbeat still duplicate while in flight, or can
deadline/positive-dependency ordering delay a link publication start beyond
ten seconds in the reproduced sequence?

Question D-3: Is completed socket handoff, rather than later PUBACK
completion, the correct interpretation of the contract's publication cadence
while the separate five-second PUBACK deadline diagnoses broker slowness?

## D-3 — Failed Shutdown Can Only Abort

Previously, `_shutdown_connected()` constructed the shutdown sequence before
entering its `try`. A local construction failure escaped, then the outer
`finally` observed a connected client and called `graceful_disconnect()`.
That suppressed the LWT without proving retained bridge offline.

The complete operation is now inside one guard:

```text
construct nonempty shutdown sequence
-> publish every item successfully
-> only then remain eligible for graceful DISCONNECT
```

Any `Exception` during construction, serialization/counter allocation, or
publication:

- calls `abort()`;
- marks cleanup failed;
- leaves the client disconnected;
- makes the outer graceful-disconnect condition false; and
- preserves the bridge-offline LWT fallback.

An empty sequence while a client is connected is also an error and aborts.

The regression sets the publication token to `UINT64_MAX` immediately after
the accepted five-item preamble. Shutdown construction raises on its first
token request. The test proves:

```text
abort:              yes
graceful disconnect:no
shutdown publishes: 0
cleanup failed:     yes
```

Question D-4: Is there any local or transport failure before completion of
the final retained bridge-offline publication that can still reach graceful
MQTT DISCONNECT?

## Capability And Deployment Boundary

Unchanged:

- exactly eight publish topics;
- no MQTT SUBSCRIBE;
- no UART write or device-control primitive;
- no command, service, or actuation surface;
- no raw diagnostic or hardware-identity publication;
- no credential or private endpoint in Git;
- runtime and temperature source approvals remain false;
- numeric service UID/GID remain unset;
- the service is uninstalled and the enable marker is absent; and
- no Pod, HA, broker, credential, ACL, firewall, or network state changed.

Question D-5: Did any correction expand the accepted
`telemetry_only` capability or privacy boundary?

## New Deterministic Tests

```text
test_cutoff_waits_for_atomic_parser_and_state_commit
test_link_heartbeat_reservation_prevents_bridge_starvation
test_shutdown_construction_failure_aborts_without_disconnect
test_sent_callback_runs_after_send_and_before_puback_receive
test_status_cadence_uses_socket_handoff_not_puback_completion
```

Final offline evidence:

```text
focused transport/runtime tests: 46, pass
full Python discovery:           363, pass
randomized runtime actions:      80,000, pass
host-safe shell suites:          10 pass, 2 expected target skips
Python 3.9 grammar/compile:       pass
systemd unit verification:       pass
diff/privacy/capability scans:   pass
manifest entries/check:          255 / pass
```

The two pre-existing root/mount shell suites were not run without elevation;
they do not cover this runtime delta. The manifest is regenerated only after
this note and all tracked changes are finalized.

## Requested Disposition

Review only this delta against exact base
`7531471d21c6dc4298ab441742ecf38eb97f10ad`.

Requested outcomes:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — concrete remaining counterexample
```

Claude: focus on D-2 through D-5, especially publication timing and the
abort-only shutdown invariant.

HA-box coding agent: focus on D-1 through D-5, especially the exact
pre-CONNACK race and producer cadence semantics.

Neither review authorizes merge, installation, credentials, HA/broker
changes, Pod contact, or live execution.
