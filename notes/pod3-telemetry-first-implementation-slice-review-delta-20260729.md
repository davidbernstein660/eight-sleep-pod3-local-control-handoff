# Pod 3 Telemetry First-Slice Review Delta

Date: 2026-07-29

Review base: `92fe8e198323baa4cba0d6a012e641f61860ac8d`

Mode: offline `telemetry_only` source review

Live authority: none

## Purpose

Claude returned `PASS WITH NON-BLOCKING NOTES` at the review base. The
HA-box agent returned `BLOCK` with three concrete producer defects:

1. application version/build could be overwritten independently and form a
   contract-invalid mixed pair; version length was not capped at 64 bytes;
2. CONNACK/PUBACK property suffixes were length-reconciled but semantically
   opaque; and
3. plain deployment configuration accepted a port other than `1883`.

This delta closes those three findings, incorporates all three Claude notes,
and corrects the non-blocking lock-buffer claim. It does not add a runtime
coordinator, service, installer, credential, live authorization, MQTT
subscription, UART write, or actuation path.

At correction head `7741db5af17401c0b977deac4cfb94195ae8d405`,
the HA-box agent returned `PASS`. Claude independently found one remaining
live-data mismatch: retained evidence carries the exact diagnostic bytes
`FW: d5b41de*`, while the implementation tests had normalized that input to
`FW: d5b41de`. Section B-4 closes that final producer-slice finding.

## B-1 — Application Identity Is Immutable And Bounded

The version diagnostic now accepts only an exact semantic-version token of
`1..64` ASCII bytes. The build diagnostic remains exact lowercase hexadecimal
of `7..40` bytes.

`TelemetryState.accept()` validates identity before changing `frame_seq`,
receipt time, or either identity field:

- a repeated byte-identical version or build is accepted;
- the first version and first build are retained in the process session;
- a different later version or build raises `FrameShapeError`;
- rejection leaves the earlier version/build pair and frame high-water
  unchanged; and
- a sticky identity-conflict latch makes `application_status()` unavailable
  for the rest of that producer session, even if a caller catches the error.

A new `TelemetryState` and `session_id` are required to clear the latch.
`application_status()` therefore cannot emit either a mixed pair or a
misleading post-conflict reuse of the earlier pair.

Tests cover the exact 64/65-byte version boundary and both version and build
conflicts after a publishable accepted pair.

Question B-1: Is there any sequence that can still mutate or publish an
application identity conflict within one producer process session?

## B-2 — MQTT Properties Are Packet-Specific And Load-Bearing

The former opaque suffix checker was removed. A bounded property decoder now
enforces:

- minimal variable-byte property identifiers;
- packet-specific property allowlists;
- exact one-, two-, and four-byte integer widths;
- strict length-prefixed MQTT UTF-8 and UTF-8-pair parsing;
- forbidden-code-point rejection;
- singleton versus repeatable-property cardinality; and
- exact exhaustion of the declared property section.

CONNACK supports and validates only the subset usable by this client:

```text
Session Expiry Interval
Server Keep Alive
Reason String
Receive Maximum
Topic Alias Maximum
Maximum QoS
Retain Available
User Property
Maximum Packet Size
Wildcard Subscription Available
Subscription Identifier Available
Shared Subscription Available
```

The client fails the connection for:

- nonzero session expiry;
- zero Receive Maximum;
- Maximum QoS `0`;
- Retain Available `0`;
- invalid Boolean values;
- zero or control-packet-impossible Maximum Packet Size;
- duplicate singleton properties;
- invalid UTF-8;
- Assigned Client Identifier, because this client always sends a nonempty
  configured client ID;
- enhanced-authentication properties, because this client implements no
  enhanced-authentication exchange;
- unrequested Response Information; and
- Server Reference on a success CONNACK.

A valid Maximum Packet Size becomes an enforced ceiling on every later
PUBLISH/PINGREQ/DISCONNECT. A valid Server Keep Alive replaces the configured
keepalive in exposed transport state for the future coordinator. One
in-flight QoS-1 PUBLISH is within every valid nonzero Receive Maximum.

PUBACK permits only one Reason String and repeatable User Property values,
validates their complete syntax, then still accepts only reason `0x00` or
`0x10`. DISCONNECT properties are likewise packet-specific rather than
opaque.

Question B-2: Do the accepted CONNACK, PUBACK, or DISCONNECT forms omit a
property whose semantics this exact client must honor, or accept a form it
cannot safely implement?

## B-3 — Plain Port Is Exact In Two Layers

Both strict deployment parsing and the plain socket transport now require
numeric port `1883` exactly. Values `1`, `1884`, `8883`, `65535`, and Boolean
`true` fail before a socket is created.

This is not authorization to use plaintext. Stable addressing, dedicated
credentials, exact publish-only ACLs, denied-SUBSCRIBE evidence, Firewalla
restriction, WAN blocking, existing-client regression tests, and explicit
owner acceptance remain deployment gates. TLS remains absent with no silent
fallback.

Question B-3: Can any accepted deployment object or transport call direct the
plain credential-bearing CONNECT to a non-`1883` listener?

## B-4 — Exact Live Build Identity Is Preserved

The exact retained diagnostic text is:

```text
ASCII: FW: d5b41de*
hex:   46573a20643562343164652a
```

The trailing `0x2a` marker is part of the observed build identity. The
implementation preserves it in `application_build` and in the MQTT
application-status payload. It does not strip the marker, add a new schema
field, or claim to know the marker's vendor semantics.

The accepted producer form is now exactly:

```text
[0-9a-f]{7,40}\*?
```

This accepts a clean lowercase hexadecimal identifier or the same identifier
with one terminal marker. Uppercase, whitespace, a second marker, and any
other suffix remain diagnostic-drop cases. The canonical contract already
permits bounded printable ASCII in `build`; preserving the marker therefore
changes observed content, not the wire schema.

The host test carries the retained bytes as a hex-materialized fixture,
decodes them through the real diagnostic path, and proves that
`application_status()` emits `d5b41de*`. A separate clean-build case retains
support for a future clean vendor build.

Question B-4: Does any real `FW: d5b41de*` path still drop or normalize the
marker, or can any unreviewed suffix enter application identity?

## Claude Notes Incorporated

### Temperature override

`TemperaturePolicy(approved=True)` remains available for host-only envelope
tests. A static AST test scans every production `scripts/pod3_*` module and
rejects:

- any call keyword named `approved`; and
- any direct `TemperaturePolicy` construction with positional or keyword
  arguments.

The future runtime must use the no-argument default policy. The shipped
constant remains `False`.

### Plaintext deployment gate

Exact port enforcement is now code-level defense in depth. The broader
attended-commissioning and network requirements remain explicit and cannot
be inferred from a successfully parsed config.

### Unknown diagnostics

Raw unknown diagnostics remain dropped without retention or publication. The
commissioning plan now requires sampling the local saturating drop counter
throughout the attended soak. Recurring or increasing drops are
stop-and-review evidence; they do not authorize forwarding raw text.

## Lock-Bound Precision Correction

The parser previously made its no-lock decision at 776 bytes but appended an
arbitrarily large caller chunk first. The old phrase “total lock buffer bound
of 776 bytes” was therefore false.

The corrected implementation and claim are:

```text
maximum opening fragment:       258 bytes
lock decision threshold:        776 bytes
maximum one feed/read:         4096 bytes
maximum transient buffer:      4871 bytes
```

The transient ceiling is `(776 - 1) + 4096`: the largest below-threshold
opening buffer plus one maximum UART read. Oversized input is rejected before
append; repeated calls after a framing failure cannot grow the buffer beyond
the ceiling.

## Capability Boundary

Unchanged:

- exactly eight publish topics;
- no MQTT SUBSCRIBE builder or packet type;
- no MQTT application-delivery callback;
- no UART write;
- no command topic or handler;
- no I2C/GPIO/process-execution path;
- no runtime entry point, service, or installer;
- temperature validity defaults disabled; and
- numeric service UID/GID remain unset.

## Requested Convergence Review

Please review the exact correction head, not `92fe8e1`.

A new `BLOCK` should provide at least one concrete counterexample showing:

- a mixed/overlong application identity can be emitted;
- the exact retained `FW: d5b41de*` diagnostic is dropped or normalized;
- an unreviewed build suffix can enter the application identity;
- a malformed, incompatible, or load-bearing MQTT property is accepted;
- a negotiated MQTT limit can be violated;
- plain credentials can be sent to a non-`1883` listener;
- the documented parser memory ceiling can be exceeded;
- a privacy/capability boundary regressed; or
- the code contradicts the accepted wire contract.

Suggestions for the later coordinator, service, installer, TLS path, or live
commissioning should be labeled non-blocking unless this delta makes that
future work unsafe or impossible.

## Reproduction

```text
python3 -m unittest -v \
  tests.test_pod3_telemetry_bridge_core \
  tests.test_pod3_mqtt5_publish_only \
  tests.test_pod3_mqtt5_transport \
  tests.test_pod3_telemetry_platform

python3 -m unittest discover -s tests -p 'test_*.py'

sha256sum -c MANIFEST.sha256
```

Finalized offline evidence:

```text
focused implementation:          80 tests, 0 failures
contract plus implementation:   116 tests, 0 failures
complete Python suite:          328 tests, 0 failures
manifest:                       250 entries, all verified
Python 3.9 grammar:               4 source files, all parsed
git diff --check:                 pass
```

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

The correction commit is supplied with the immutable review handoff.
