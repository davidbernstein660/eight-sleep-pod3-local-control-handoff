# Pod 3 Telemetry — First Offline Implementation Slice Review

Date: 2026-07-29

Mode: `telemetry_only`

Review base: merged contract commit `4745783`

Live authority: none

## Requested Disposition

Review this as a bounded first implementation slice, not as a complete or
deployable bridge.

Requested outcomes:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCK — concrete source/contract mismatch
```

A BLOCK should identify a concrete counterexample, capability expansion,
privacy leak, protocol error, fail-open path, or unsupported target
assumption. General future-hardening ideas should be separated from blockers
so this implementation cycle can converge.

## Exact Scope

New production-source modules:

```text
scripts/pod3_telemetry_bridge_core.py
scripts/pod3_mqtt5_publish_only.py
scripts/pod3_mqtt5_transport.py
scripts/pod3_telemetry_platform.py
```

New host-only tests:

```text
tests/test_pod3_telemetry_bridge_core.py
tests/test_pod3_mqtt5_publish_only.py
tests/test_pod3_mqtt5_transport.py
tests/test_pod3_telemetry_platform.py
```

Documentation-only status corrections record that Draft 10 was independently
accepted and merged:

```text
README.md
docs/home-assistant-mqtt-contract.md
docs/local-control-commissioning-plan.md
```

No runtime coordinator, service unit, installer, deployment config,
credential, broker user, ACL, HA custom integration, or firewall rule is
included.

## Deliberately Non-Deployable

Two source-level gates make this slice fail closed:

```text
TEMPERATURE_ENVELOPE_APPROVED = False
SERVICE_UID = None
SERVICE_GID = None
```

Consequences:

- numeric temperature frames decode but cannot become `quality:"valid"` under
  the default production policy;
- no numeric service identity can pass the privilege-drop selection gate;
- there is no top-level executable or persistent service; and
- no file in this slice contacts a Pod, broker, Home Assistant, or network.

These are not TODO comments around a usable live path. They prevent live
completion until the review decisions and target inventory are incorporated
in a later source delta.

`TemperaturePolicy(approved=True)` remains available only for host tests of
the proposed envelope. A static test parses every production `scripts/pod3_*`
module and rejects any `TemperaturePolicy` call site carrying an `approved`
keyword. The future coordinator must construct the default policy and cannot
override the source-level gate.

## Frozen Receive And Sanitization Core

`pod3_telemetry_bridge_core.py` implements:

- incremental active-stream synchronization requiring two immediately
  consecutive CRC-valid frames;
- an opening-fragment bound of 258 bytes, a lock decision after at most 776
  buffered bytes, a 4,096-byte per-feed bound matching the UART read boundary,
  and a literal 4,871-byte transient-buffer ceiling;
- strict post-lock framing with no resynchronization after a CRC or shape
  error;
- one bridge-generated uint64 `frame_seq` increment per accepted frame;
- exact observed application payload shapes:
  `0x41=9`, `0x53=9`, `0x54=22`, `0x55=46`;
- exact well-shaped printable `FW:` diagnostic framing;
- an exact four-entry diagnostic allowlist;
- narrow version/build extraction (including preservation of the exact
  observed terminal `*` build marker), exact 64-byte contract limits, and
  immutable per-session identity fields whose conflicts raise without
  mutating the accepted pair or frame high-water, then permanently suppress
  application status for that producer session;
- drop-and-count handling for every other diagnostic, including hardware
  identity text, without retaining the raw string;
- post-CONNACK cutoff enforcement for temperature, application identity, and
  events;
- current-connection masking of pre-cutoff temperature quality; and
- compact, bounded payload construction for exactly the accepted eight-topic
  contract.

The unresolved opcode-`0x41` auxiliary/error byte is deliberately neither
published nor treated as a fault. Live evidence showed value `9` alongside
plausible temperatures and a `0 reads failed out of 1200` diagnostic, so
classifying nonzero as failed would contradict accepted evidence.

## Temperature Envelope Decision

The source proposes, but does not enable:

```text
minimum: 1 centidegree C
maximum: 12500 centidegrees C
all three zero: settling
mixed zero/nonzero: unavailable
outside bound: unavailable
inside bound: valid only after explicit approval
```

Rationale:

- opcode `0x41` carries unsigned 16-bit centidegrees;
- the known all-zero first frame is a startup settling sentinel;
- the existing independently reviewed B-1 checker already uses `0..12500` as
  a broad sensor-domain bound;
- excluding zero distinguishes the known sentinel and partial-zero sensor
  failures;
- this is a telemetry plausibility envelope, not a control/setpoint envelope;
  it confers no TEC, pump, prime, or target-temperature authority; and
- accepted wire values serialize at exact centidegree precision, including
  decimal-sensitive `16.01`, `13.07`, and `0.07` cases.

Question T-1: Is `0.01..125.00 °C` an honest broad validity envelope for
display-only telemetry, or is there concrete evidence requiring a narrower
or different envelope?

Question T-2: Is omitting the unresolved auxiliary byte, while accepting the
three temperature fields independently of its nonzero value, the conservative
reading of the existing evidence?

## MQTT 5 Publish-Only Surface

`pod3_mqtt5_publish_only.py` is a standard-library-only MQTT 5 packet codec
derived from the OASIS MQTT 5.0 standard:

```text
outbound: CONNECT, QoS-1 PUBLISH, PINGREQ, DISCONNECT
inbound:  CONNACK, PUBACK, PINGRESP, DISCONNECT
```

There is no application-delivery handler, topic-filter parser, subscription
constructor, or packet type `8` constant.

CONNECT uses:

- protocol level 5;
- clean start;
- session expiry interval `0`;
- retained QoS-1 bridge-offline Will;
- zero Will delay;
- explicit username/password fields; and
- a nonzero keepalive.

Every PUBLISH is exact-topic, QoS 1, non-DUP, with one packet identifier and
zero properties. PUBACK accepts only success `0x00` and
no-matching-subscribers `0x10`; negative or unsupported reasons fail the
connection.

Inbound property bytes are no longer opaque. Packet-specific parsers enforce
allowed identifiers, singleton/repeatability rules, exact integer widths,
strict MQTT UTF-8, and complete length reconciliation. CONNACK interpretation
rejects nonzero session expiry, zero Receive Maximum, Maximum QoS 0, retained
messages unavailable, and unusable Maximum Packet Size. It carries a valid
server packet-size ceiling and Server Keep Alive into transport state.
PUBACK accepts only Reason String and repeatable User Property with complete
syntax validation. Unsupported enhanced authentication, assigned identity,
unrequested response information, or redirection on a success CONNACK fails
closed.

`pod3_mqtt5_transport.py` adds:

- one RFC1918 canonical numeric IPv4 endpoint, with no DNS path;
- a complete 10-second TCP-through-CONNACK deadline;
- a complete 5-second PUBLISH-through-PUBACK deadline;
- at most one synchronous publish in flight in this object;
- local packet-size bounds plus the broker's negotiated outbound ceiling;
- abort on any unexpected inbound application packet; and
- generic failures that contain neither credentials nor the broker address.

This is the blocking publisher primitive for a future dedicated network
worker. It is not called by the UART reader and contains no queue.

Question M-1: Is the custom, deliberately tiny MQTT surface preferable here
to adding an unproven target dependency, and are the encoded/accepted MQTT 5
forms correct?

Question M-2: Do the packet-specific property allowlists, syntactic checks,
and negotiated-limit enforcement correctly close the prior opaque-property
finding without accepting an MQTT feature this client cannot implement?

Question M-3: Is requiring canonical RFC1918 numeric IPv4 for the initial
plain-1883 commissioning path an acceptable fail-closed restriction? It
prevents both DNS delay and accidental public broker destinations. TLS and
hostnames remain absent until separately proven.

## Deployment, UART, And Privilege Boundary

`pod3_telemetry_platform.py` implements:

- exact root-owned `0700` deployment directory and exact root-owned `0600`
  config/credential files;
- rejection of a symlink in either file or every parent component;
- `O_NOFOLLOW`, inode/device identity recheck, 4 KiB bounds, strict UTF-8,
  BOM rejection, duplicate-key rejection, exact key sets, and scalar-only
  values;
- redacted configuration representation and generic errors;
- canonical RFC1918 numeric broker host, exact plain transport on port 1883
  in both configuration and transport layers, valid node ID, and bounded
  nonempty credentials;
- the already exercised slot-A, mask, machine-hash, character-device,
  major/minor, sysfs-driver, vendor-process, and exclusive-owner gates;
- `O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC`, actual `F_GETFL` recheck, and
  reviewed 38400/8N1 raw termios;
- receive-only `os.read`, no UART write primitive;
- byte-for-byte termios restoration and post-close owner check; and
- `setgroups([]) -> setresgid -> setresuid`, exact identity proof, then
  attempted root UID/GID regain that must fail.

Question P-1: Are the secure-file and permanent-drop checks sufficient for
this slice, subject to selecting collision-free numeric IDs from a separately
reviewed target inventory?

Question P-2: Does any imported or callable primitive create an unintended
UART transmit, device-control, process-execution, network-before-drop, or
secret-disclosure path?

## Still Required Before A Complete Producer

This review does not close:

1. target import inventory for `socket`, `threading`, and every final import;
2. collision-free numeric service UID/GID selection and installer ownership;
3. approval and contract update for the temperature envelope;
4. an independent UART reader plus overwrite-only state/event slots;
5. publisher scheduling, priority-negative availability, heartbeats,
   prompt-event expiry, reconnect cutoff, fresh-client recreation, and
   backoff;
6. startup/shutdown ordering and signal behavior;
7. bounded logs and evidence counters, including an attended commissioning
   stop-and-review rule for recurring unknown-diagnostic drops;
8. systemd hardening;
9. symmetric disabled-first A/B install and rollback;
10. HA integration implementation and fixture conformance;
11. broker account/ACL and denied-subscription evidence;
12. router reservation, Firewalla, WAN-block, and plaintext/TLS decisions;
13. attended UART-counter, wire-truth, restart, and soak evidence.

## Reviewer Split

Claude focus:

- incremental framing/strict-lock counterexamples;
- decoder privacy and exact diagnostic allowlist;
- temperature-envelope reasoning;
- MQTT 5 packet correctness and capability surface;
- secure local platform/privilege boundaries; and
- whether any deliberate gate can be bypassed into a runnable live path.

HA-box agent focus, read-only:

- exact eight-topic/schema compatibility;
- temperature centidegree serialization against the canonical fixture;
- session/connection/cutoff identity semantics; and
- whether producer output assumptions would complicate or contradict the
  HA-owned coordinator.

Neither review authorizes implementation on the HA box, broker changes,
credential creation, Pod contact, or deployment.

## Validation To Reproduce

Focused tests:

```text
python3 -m unittest -v \
  tests.test_pod3_telemetry_bridge_core \
  tests.test_pod3_mqtt5_publish_only \
  tests.test_pod3_mqtt5_transport \
  tests.test_pod3_telemetry_platform
```

Canonical contract plus this slice:

```text
python3 -m unittest -v \
  tests.test_home_assistant_mqtt_contract \
  tests.test_pod3_telemetry_bridge_core \
  tests.test_pod3_mqtt5_publish_only \
  tests.test_pod3_mqtt5_transport \
  tests.test_pod3_telemetry_platform
```

## Finalized Offline Evidence

Focused implementation tests:

```text
80 tests, 0 failures
```

Canonical contract plus implementation slice:

```text
116 tests, 0 failures
```

Complete Python suite:

```text
328 tests, 0 failures
```

Shell gates:

```text
10 PASS
1 explicit SKIP — no mounted read-only stock rootfs supplied
1 not run — requires the exact read-only clone disk, mountpoints, and
            sentinel token
```

The matching static installer identity/write-boundary test passed. No
placeholder device or sentinel was substituted for the parameterized
hardware dry run.

Every new Python source parses under the Python 3.9 grammar. `git diff
--check` passes. Scans of this slice found no literal RFC1918 address, private
key material, UART `os.write`, MQTT SUBSCRIBE constructor, service installer,
or executable entry point.

Exact SHA-256:

```text
736b12b9aaf429bc1ae8c2f0f0b20d553fb59483cd7a1f4d25f4eb12e8d1e172  scripts/pod3_telemetry_bridge_core.py
2a6b4c093f2c1501a7e7623855960f781292d2724bb350e12d21f4338f36b829  scripts/pod3_mqtt5_publish_only.py
be79c481f76cecea6fb4e4999d3733761da5861488e2239cccdf83ea948f67fa  scripts/pod3_mqtt5_transport.py
9cc1a6ee1267574d13e17ee3e4149cf39db5182ea109cb2e811fdb46c5048565  scripts/pod3_telemetry_platform.py
22eb23fefe13db75b20e199f98d6c9b06aff809baf845a47661deda5ec662e35  tests/test_pod3_telemetry_bridge_core.py
ce04bdcc4878cce023a8418967819f144e302918caaff8aea149e2abe4bd8ffd  tests/test_pod3_mqtt5_publish_only.py
9cf99f7d4fbb196c315e848a122c9182deb0ce2994a7b9e32e181522c11d9ec1  tests/test_pod3_mqtt5_transport.py
f0344a792226bfd3a51589b13d5cd078a68095af230d0374697c735719525c8c  tests/test_pod3_telemetry_platform.py
2d03cbe15042e9c5c1a295b14893afb83810002f33335435159500a2ec6ada8d  docs/home-assistant-mqtt-contract.md
1df9ee47abb4f01a9c6859a08e2333605ad85ff131717d1456a17ab61f9d9f00  fixtures/mqtt/pod3-telemetry-v1-golden.json
```

The finalized manifest contains 250 entries and verifies all tracked and
intended new files. The immutable commit hash is supplied after commit.
