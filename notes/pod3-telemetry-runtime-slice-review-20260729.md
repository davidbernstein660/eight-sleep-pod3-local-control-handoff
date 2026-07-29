# Pod 3 Telemetry Runtime Slice Review

Date: 2026-07-29

Mode: offline `telemetry_only` implementation review

Review base: merged producer-foundation commit
`32e75d84afb0171704528419fb458aa07b293d8e`

Live authority: none

## Requested Disposition

Review this as the second bounded producer slice. It completes an offline
runtime candidate around the accepted parser, publisher, transport, and
platform primitives. It does not authorize installation or contact with the
Pod, broker, or Home Assistant.

Requested outcomes:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — concrete counterexample
```

A BLOCK should identify a reproducible contract mismatch, unsupported target
assumption, capability expansion, privacy leak, stale/replay path, unbounded
resource, or fail-open lifecycle. Suggestions without such a counterexample
should remain non-blocking so this slice can converge.

## Exact Scope

New production/runtime artifacts:

```text
scripts/pod3_telemetry_runtime.py
systemd/pod3-telemetry.service
```

New host-only tests:

```text
tests/test_pod3_telemetry_runtime.py
```

Narrow extensions to accepted producer primitives:

```text
scripts/pod3_telemetry_bridge_core.py
scripts/pod3_mqtt5_transport.py
tests/test_pod3_telemetry_bridge_core.py
tests/test_pod3_mqtt5_transport.py
```

Documentation/status changes:

```text
README.md
START_HERE.md
SESSION_PAUSE_STATUS.md
NEXT_PHYSICAL_STEPS.md
docs/eight-sleep-pod3-local-control-plan.md
docs/local-control-commissioning-plan.md
notes/pod3-telemetry-runtime-slice-review-20260729.md
MANIFEST.sha256
```

There is no installer, broker account, ACL, credential, enable marker, HA
custom integration, firewall rule, live command, or evidence collector in
this slice.

## Deliberately Non-Deployable

Three independent source gates remain closed:

```text
scripts/pod3_telemetry_runtime.py:
    RUNTIME_DEPLOYMENT_APPROVED = False

scripts/pod3_telemetry_bridge_core.py:
    TEMPERATURE_ENVELOPE_APPROVED = False

scripts/pod3_telemetry_platform.py:
    SERVICE_UID = None
    SERVICE_GID = None
```

The runtime gate is checked before service-identity lookup, deployment-file
access, UART open, or client construction. The temperature gate is checked
at the same boundary, and the selected non-root identity must be re-proved
inside `TelemetryRuntimeService.run()` before the publisher client object can
be created.

The systemd candidate adds another inert condition:

```text
ConditionPathExists=/etc/eight-local/mqtt/ENABLE_REVIEWED_TELEMETRY
```

The unit is not installed or enabled, the marker is not created, and no
installer exists. Creating the marker alone cannot bypass the three source
gates.

## Runtime Ownership And Concurrency

`TelemetryRuntimeService` owns exactly two worker threads:

```text
UART reader/parser     MQTT publisher
------------------     --------------
os.read only           CONNECT
Frozen framing         QoS-1 PUBLISH
state observation      PINGREQ
freshness tick         DISCONNECT
no network wait        no UART access
```

The reader must complete its first nonblocking read/tick cycle before the
publisher thread is started. It continues reading every 50 ms while connect,
PUBACK, PINGRESP, backoff, or shutdown publication waits occur.

Communication between the threads is bounded:

- seven overwrite-only latest-state slots, one for each non-event publish
  topic;
- one non-overwriting diagnostic-event slot;
- no FIFO queue;
- no disk buffer;
- replacement drops an older unsent state;
- a second event is dropped and counted while the event slot is occupied;
- an event not selected for publication within two seconds is dropped and
  counted; and
- reconnect destroys every pending slot and establishes a new cutoff.

There is at most one synchronous QoS-1 publication in flight. The publisher
can block only itself; the UART reader owns no network callable.

Question C-1: Is there any interleaving in which network delay can block UART
draining, produce an unbounded backlog, replay a pre-reconnect observation,
or allow more than one event/state value per bounded slot?

## Post-CONNACK And Positive-Evidence Ordering

Every successful connection creates a new `mqtt_connection_seq`, records the
current `frame_seq` as `mqtt_cutoff_frame_seq`, clears old slots, and
publishes this exact acknowledged preamble:

```text
1. availability/link        offline  retained
2. availability/temperature offline  retained
3. status/bridge            starting non-retained
4. status/link              synchronizing non-retained
5. availability/bridge      online   retained
```

Before a newly accepted post-cutoff UART frame, only bounded `starting` and
`synchronizing` heartbeats can follow. Positive dependent evidence then uses
acknowledgement tokens:

```text
bridge running ACK
  -> healthy link status ACK
     -> retained link online
     -> application status when identity is complete
     -> valid temperature ACK
        -> retained temperature online
```

If a status/temperature overwrite changes the dependency while its positive
availability is still pending, the availability item is replaced with one
bound to the new token. A negative state clears any pending numeric
temperature and has selection priority over ordinary status.

Question H-1: Does this order match the accepted HA consumer contract, and
can any positive availability be published before its corresponding fresh
current-generation payload is acknowledged?

## Freshness And Fail-Closed State

The coordinator derives state from monotonic receipt time:

```text
link stale:         30 seconds without any accepted Frozen frame
temperature stale: 35 seconds without a valid temperature observation
link heartbeat:     at most 10 seconds
bridge heartbeat:   at most 30 seconds
application status: at most 30 seconds
ordinary coalesce:  at least 1 second between enqueues per status topic
```

Link staleness queues both retained link and temperature `offline`.
Temperature staleness queues temperature `offline` while a still-current
non-temperature stream may leave link healthy. All-zero startup temperature
remains settling, mixed/invalid temperature remains unavailable, and this
slice cannot label numeric temperature valid because the reviewed source gate
is still false.

A post-lock CRC or shape failure is terminal. There is no parser
resynchronization. Shutdown attempts retained temperature/link offline,
bridge/link fault status, and retained bridge offline; a transport failure
instead leaves the bridge LWT as the crash backstop.

Question C-2: Can any stale, settling, unavailable, CRC-invalid, shape-invalid,
or pre-cutoff observation remain eligible for positive temperature/link
publication?

Question H-2: Are the status cadence, cutoff, temperature-quality, negative
availability, and dependency semantics compatible with
`pod3.telemetry.v1` and the frozen HA fixtures?

## Broker Faults, Keepalive, And Reconnect

The transport now distinguishes:

```text
connect-through-CONNACK timeout -> connect_timeout
QoS-1 PUBACK timeout            -> puback_timeout
MQTT parse/semantic failure     -> protocol_error
TCP close/error                 -> transport_lost
PINGRESP timeout                -> transport_lost
```

The last case has its own `MqttPingrespTimeout` subclass so it cannot be
misreported as a PUBACK failure while remaining within the contract's
existing wire enum.

The negotiated Server Keep Alive is honored. The publisher sends a bounded
PINGREQ/PINGRESP exchange after half the negotiated idle interval; ordinary
publication resets that interval. Zero disables keepalive pings. A timeout
aborts the client and enters the same fresh-client reconnect path.

Every network fault:

- increments the saturating per-process broker-fault counter;
- preserves a contract enum as `last_broker_fault`;
- counts an in-flight or pending diagnostic event as dropped;
- clears every slot and acknowledgement token;
- aborts and destroys the client;
- leaves UART synchronized and continuously serviced; and
- creates a new client after backoff `1, 2, 4, 8, 16, 32, 60` seconds with
  bounded plus/minus ten-percent jitter and a hard 60-second ceiling.

Question C-3: Is any MQTT failure misclassified, left with reusable in-flight
state, or able to trigger UART close/drain/resynchronization?

## Startup, Privilege, And Service Boundary

Fixed startup is:

```text
source approval gates
-> selected numeric UID/GID
-> strict root-only config/credential load
-> exact read-only /dev/ttymxc2 open and validation
-> permanent setgroups/setresgid/setresuid drop and no-regain proof
-> default-policy coordinator
-> re-prove exact non-root identity
-> start reader and complete first read/tick
-> create publisher thread/client/socket
```

No network-facing object exists before privilege drop. Directly constructing
and calling the public service object still fails before client creation
unless the source approvals and exact runtime identity proof pass.

The service candidate:

- starts as root only for the bounded file/UART/drop sequence;
- grants the process read-only access to `/dev/ttymxc2`;
- uses `NoNewPrivileges`, strict filesystem protection, closed device policy,
  SUID/SGID restriction, and no executable pre/post hooks;
- has bounded restart rate and a 35-second stop timeout; and
- remains installation-disabled as described above.

Target Python `3.9.9`, systemd `247.6`, import availability, exact numeric
UID/GID, and rendered installed paths remain live deployment gates. This
slice does not claim host tests prove the target.

Question C-4: Can initialization, direct service use, systemd configuration,
or a failure path create a socket before permanent privilege loss, obtain a
writable UART, regain root, execute another process, or become enabled by
this source alone?

## Shutdown

Clean connected shutdown attempts, in order:

```text
temperature offline
link offline
bridge stopping
bridge offline
UART restore and close
MQTT DISCONNECT
```

Fatal connected shutdown adds bridge and link `fault` statuses between the
negative link gates and bridge offline. Every publish has the existing
five-second acknowledgement bound. If any shutdown publish fails, the client
is aborted so its bridge-offline LWT remains the fallback. UART restoration
still occurs before any graceful MQTT DISCONNECT.

The runtime sends no Frozen command on startup, operation, fault, or
shutdown. Stopping this service changes HA telemetry availability but is not
an actuator stop.

Question C-5: Is there a stop/fault timing window that can gracefully
disconnect while leaving bridge availability retained online, or close UART
after rather than before graceful MQTT disconnect?

## Capability And Privacy Boundary

Unchanged:

- the Pod publishes only the exact eight contract topics;
- the MQTT codec has no SUBSCRIBE builder or application-delivery handler;
- the runtime has no MQTT subscription call;
- UART is opened and rechecked `O_RDONLY`;
- no UART write, I2C, GPIO, process execution, service control, thermal,
  pump, prime, valve, target, or MCU-update primitive exists;
- no diagnostic raw string is forwarded outside the existing exact
  allowlist;
- no hardware identity enters client ID, topic, payload, or session ID;
- no password, key, token, broker address, node ID, or hardware identifier is
  added to Git; and
- runtime source has no `print` or logging call that could disclose a
  credential-bearing object.

Question C-6/H-3: Does any new source path expand beyond publish-only,
receive-only `telemetry_only`, add a ninth topic, or expose unreviewed
diagnostic/identity material?

## Host-Only Evidence

At this draft:

```text
focused transport + runtime: 42 tests
full Python discovery:       358 tests
```

The focused runtime suite directly exercises:

- exact startup preamble and post-cutoff recovery;
- UART progress while the first PUBACK is deliberately blocked;
- fresh client creation and visible fault state after failed connect;
- negotiated short keepalive;
- no replay after reconnect;
- status/availability dependency replacement;
- link and temperature freshness independently;
- event occupancy, expiry, and drop counting;
- post-lock CRC terminal behavior;
- clean and fatal shutdown ordering;
- stop immediately after CONNACK;
- source/identity gates before network;
- static capability absence; and
- inert read-only service-unit properties.

Additional final-draft evidence:

```text
10 host-safe shell suites:                       pass
2 target-graph shell verifiers:                  expected self-skip
2 pre-existing root/mount shell suites:          not run without elevation
systemd-analyze verify on the candidate unit:    pass
Python 3.9 AST compatibility for changed Python: pass
git diff --check:                                pass
manifest entries/check:                          254 / pass
secret/private-address scans:                    no finding
offline randomized runtime ordering stress:     80,000 steps, pass
```

The manifest was regenerated only after this note and all tracked files were
finalized.

No test in this packet opens the real UART, creates a real network socket,
loads a real credential, or contacts the Pod, broker, HA, or GitHub at
runtime.

## Explicitly Open After This Review

A PASS does not close or authorize:

1. Pod target import/library inventory;
2. collision-free numeric UID/GID selection;
3. approval of the broad display-only temperature envelope;
4. exact deployment path rendering and target systemd validation;
5. installer, uninstall, A/B parity, and rollback source;
6. creation of the marker, config, credential, MQTT principal, or ACL;
7. denial tests for Pod SUBSCRIBE and out-of-scope publish;
8. stable broker reservation and `1883` owner decision;
9. Firewalla Pod-to-broker-only validation and WAN isolation proof;
10. attended dry run and commissioning soak;
11. HA custom-integration implementation and fixture execution;
12. HA entity naming, area, recorder, and dashboard decisions; or
13. any UART transmit, prime, pump, TEC, or temperature-control work.

The next step after a dual PASS is still another bounded offline slice, not a
live start: freeze this runtime design, select and prove target deployment
facts, and implement the HA read-only consumer and/or reviewed installer in
an explicitly ordered gate.

## Reviewer Split

Claude:

- C-1 through C-6;
- concurrency, buffer/slot bounds, ordering, reconnect, keepalive, fault,
  shutdown, privilege, service, capability, and privacy.

HA-box coding agent:

- H-1 through H-3;
- exact producer order and schemas, cutoff/current-generation semantics,
  status cadence, retained-negative behavior, HA fixture compatibility,
  and exact topic/capability boundary.

Either reviewer should report a concrete issue outside the assigned focus if
found. Neither review authorizes merge, install, credentials, broker changes,
HA changes, Pod contact, or live execution.
