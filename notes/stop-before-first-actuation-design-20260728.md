# Stop-Before-First-Actuation Design — 2026-07-28

## Status

**OFFLINE DESIGN ONLY. NOTHING IN THIS NOTE AUTHORIZES A UART OR I2C OPEN,
AN MCU COMMAND, A RESET, A PUMP, A PRIME, A TEC, POD POWER, OR A PERSISTENT
POD CHANGE.**

T-1c and A-0 established that the Frozen application is running, its
communications gate is enabled, valid temperature telemetry is available,
and the complete reconnected hydraulic loop remains deliberately unprimed.
The next safety objective is to establish every relevant way to stop before
the first owner command that starts a pump or thermal controller.

The controls are not interchangeable:

1. `0x40` with `enabled=0` disables one thermal side's target controller.
2. `0x52 0x01` requests cancellation of the prime routine.
3. holding PCAL P0_0 output-low holds the Frozen MCU in reset.
4. the upstream smart plug removes power from the whole Pod.

Calling all four simply “off” would hide materially different failure
boundaries. The first owner actuation must not occur until the normal
thermal-side disable, prime cancel, and hardware interruption paths have
separately reviewed designs and the applicable pre-actuation tests have
passed.

## Evidence Reconciliation

### Correct Fixed-Address Disassembly

An apparent address conflict was investigated before this design was
written. Two linear disassemblies of the same `72,500` firmware bytes exist
in volatile working storage:

```text
134c03f6f9e23c178ec0b289374bd385d96536aba3e68e4187671a73a0922812
  disassembly incorrectly based at 0x08008000

09fdd2d86e396db74e8673ad381f7d49751489a6ef4c8a6db767c07471dba5ba
  fixed-address disassembly based at 0x0800a080
```

The earlier prime analysis pins the second file and is internally correct.
The update header records address `0x0800a000`; the 128-byte header is
followed by the application vector table at `0x0800a080`. Its reset vector
is the absolute Thumb address `0x080129f5`, which independently confirms the
`0x0800a080` application base.

Re-extracting the exact ranges from the retained raw image reproduces every
hash in the earlier note:

```text
0x0800f1aa..0x0800f1b3
  a7d74a5f6f2842ec10f00e7e621ae24953fdd8d036bf52461c4c87a7612a89d5
  prime opcode selection

0x0800f3e0..0x0800f3ff
  56741b52f1a334fc1caf4c09702307d9d5cf41ea9dc3a5af5f7a39738c96a79d
  prime command handler

0x0800eb64..0x0800eb87
  3b05578a4fdc052f81aa7359961a8ba4cda452af6581144da7d374f8c8a73c3e
  start wrapper

0x0800eb88..0x0800eb97
  1e21e887dac11a72fa334e7a37584a76d416665adf283d4557566c7c2466c029
  cancel wrapper

0x08010af4..0x08010bbb
  fea89b85638fa58026a972dc9ea67018fd0b22fadf279c9e7f58755f2b6311ab
  prime start

0x08010bbc..0x08010bd7
  ec4a66a5c9176065339744c0a39f18a1a5ae79e4fbbfa686b29884a525ed87f7
  prime cancel

0x08010be0..0x08010be3
  c843b76925fc8fed8fcbf51b7ebc6af5fadae984fa371885fc3a22c8a988ed7b
  prime-state getter

0x0800eaa8..0x0800eb03
  227eb2408715101267cce1119f3d9b77d791c209f539f88606c55610cae3ce20
  periodic 0x53 construction
```

The earlier call-graph conclusion is retained. The incorrect-base
disassembly must not be used for future address claims.

### Local Wire Evidence For Thermal Disable

The retained J10 Linux-to-Frozen capture from this exact board contains:

```text
left disabled:   7e 05 40 00 00 0a 8c 5f 69
right disabled:  7e 05 40 01 00 0a 8c 29 dd
```

Both use target field `2700` centidegrees Celsius and `enabled=0`. Their
matching Frozen-to-Linux responses recur thirteen times per side:

```text
left response payload:   c0 00 00 00 0a 8c
right response payload:  c0 00 01 00 0a 8c
```

The exact complete response frames are:

```text
7e 06 c0 00 00 00 0a 8c 30 c1
7e 06 c0 00 01 00 0a 8c 46 75
```

CRC-CCITT with initial value `0x1d0f` reproduces all four frames. A-0
contained no autonomous `0xc0` frame while Frank was masked, so an exact
post-transmit `0xc0` pair can be attributed to the owner disable operation
if the pre-transmit input is separately drained and recorded.

The full proposed two-side literal is:

```text
7e 05 40 00 00 0a 8c 5f 69
7e 05 40 01 00 0a 8c 29 dd
```

Its concatenated `18` bytes hash to:

```text
9e6c69bb74eed11514a0834315ad4eeea64d814dcd95292f35099e115514d751
```

Stock Frank transmitted these same disabled frames before owner access.
Therefore “first `0x40`” below means the first **owner-authored** `0x40`
transmission, not the first occurrence in the device's history.

### Exact Prime Start And Cancel Semantics

The correctly based local firmware dispatcher selects opcode `0x52`.
The handler receives the count of bytes remaining after the opcode as its
stack-passed length. This interpretation is corroborated by the adjacent
`0x40` branch, which requires more than three remaining bytes before reading
the side, enabled flag, and two-byte target.

The `0x52` branch is:

```text
remaining length == 0              -> start wrapper
remaining length > 0 and byte 0==1 -> cancel wrapper
every other shape                  -> start wrapper
```

The default is actuating, not fail-safe: a source that sends bare `0x52`
while believing it is canceling will start the pump. CRC protects against
ordinary wire corruption, and the exact start/cancel frames differ in
declared length, payload, total length, and CRC. The remaining hazard is a
source/design mistake, so cancel must be a hash-pinned literal in an artifact
that cannot construct the start frame.

Only the two exact accepted shapes may ever be constructed:

```text
prime start:   7e 01 52 b6 2b
prime cancel:  7e 02 52 01 fc 3c
```

Their complete-frame SHA-256 values are:

```text
8e3dddd9ef1b43cb78007ebe1f9da7f23a07dffbe53a02966b7fa166184e4019
ea92e18ded726c0ff065ef825b51a2dd67b81e8112046c59e55de586212e50c7
```

Pinned OpenSleep corroborates the single-byte `0x52` Prime command, but it
does not expose the local firmware's cancel argument. The cancel conclusion
rests on this Pod's exact bundled application disassembly and must receive
independent review before use.

### Prime-Active Observation

The recurring application payload beginning with `0x53` is nine bytes. Its
first byte after the opcode is now locally decoded:

1. the prime constructor stores `1` in the state byte while inactive;
2. prime start stores `0` in that byte;
3. the getter at `0x08010be0` returns that byte; and
4. the `0x53` builder XORs the getter result with `1` before writing wire
   byte 1.

Therefore:

```text
0x53 byte 1 = 0  prime inactive
0x53 byte 1 = 1  prime active
```

All eighteen A-0 payloads were:

```text
53 00 01 00 00 00 00 00 00
```

The zero active byte agrees with the physical observation that no pump or
water moved. The remaining `0x53` bytes are not decoded by this finding.

Prime cancel is asynchronous in the application: its routine sets a cancel
request when prime is active. A completed write of the cancel frame is
therefore not, by itself, proof that the pump stopped. Positive completion
requires a later CRC-valid `0x53` with active byte `0`, corroborating
pump/current diagnostics, and the operator's physical observation of no
continued water movement.

## S-0 — Fixed Normal Thermal-Side Disable

The first owner `0x40` source should be a fixed-purpose helper with these
properties:

- exact `/dev/ttymxc2`, device identity, machine mapping, masks, owner scan,
  root slot, baud, and termios gates inherited from the executed helpers;
- a fresh CRC-valid application-only frame immediately before transmit, with
  no bootloader banner or mode evidence;
- no argument, frame builder, CRC builder, side selector, target selector,
  duration, enable form, retry, or generic serial endpoint;
- one literal `18`-byte write containing left-disable followed by
  right-disable;
- no second write after any full, short, failed, interrupted, or ambiguous
  write result;
- a recorded pre-transmit receive/drain window that rejects a stale `0xc0`
  response;
- post-transmit parsing that accepts the autonomous application stream but
  requires one exact disabled response for each side;
- termios restoration and close before raw evidence leaves the Pod;
- raw evidence retained only in protected volatile laptop storage; and
- kernel UART-counter reconciliation requiring exactly `tx:+18`.

The first live S-0 use is intentionally a no-op against the present physical
idle state. It proves “off before on”: both disabled responses, unchanged
approximately `6 W`, no pump/water movement, no TEC heat, and no leak or
other physical change.

That no-op description is specific to the present state, in which neither
thermal side has ever been enabled. Once a side is active, S-0 is intended
to change physical state by disabling it.

The earlier quiet-input gate is forbidden here. A-0 proved the application
is expected to be chatty. S-0 must capture and hash the pre-transmit stream,
use CRC-valid application-only frames as the mode gate, require `0xc0` to be
absent before transmit, retain an exact write-boundary offset, and allow
periodic frames to interleave with the post-transmit response pair.

Both literals carry a parked target of `27.00 C`, close to A-0's approximate
`25.8 C` ambient observation. If a firmware defect ignored `enabled=0`, this
replayed target would still be near room temperature rather than an extreme
thermal request. That secondary bound does not replace response and physical
acceptance.

S-0 does not stop an active prime. Its name and checker must say
“thermal-side disable,” not “all actuators off.”

S-0 must compute CRCs to validate the active receive stream. This is a wider
source-level capability than the earlier literal-only Ping/jump helpers.
The transmit boundary is instead: exactly one `os.write` of the pinned
18-byte literal, with no received or computed byte reaching that call and no
retry.

If that write returns short, a complete frame in the written prefix may
already have executed. CRC bounds an incomplete trailing frame from becoming
a valid command, but the MCU parser is conservatively treated as being in an
unknown state. Do not retry. Recover only through separately authorized R-0
hold, R-1 release, bootloader Ping, reviewed firmware transition, and fresh
application-stream proof before considering another S-0 authorization.

The required fresh application stream is also an implicit communications
gate check. If volatile P0_1 communications enable has been lost, S-0 cannot
obtain its two-frame lock and freshness advance and therefore cannot write.

## R-0/R-1 — Frozen Reset Hold And Deliberate Release

The present PCAL state is:

```text
Output Port 0/1:        fd 7f
Configuration Port 0/1: fd 77
```

P0_0 reset is input/high-impedance with its latch high. P0_1 communications
is output-low and enabled.

### R-0 Assert And Hold

A fixed reset-hold helper should accept only exact preimage `fd 7f fd 77`
and perform:

```text
write [0x02, 0xfc] -> require fc 7f fd 77
write [0x06, 0xfc] -> require fc 7f fc 77
```

The first write parks the reset latch low while reset remains an input. It is
electrically inert. The second changes only P0_0 to output-low and holds the
MCU in reset. P0_1 remains output-low, and Port 1 is never constructible.

Each I2C data transaction must be exactly two bytes. No arbitrary bus,
address, register, value, delay, retry, reset pulse, or release path belongs
in R-0.

R-0 deliberately has no cleanup that releases reset:

- failure after the first write leaves reset high-impedance;
- failure after the second write leaves the MCU held in reset; and
- an uncertain final state requires a read-only PCAL observation and, for a
  physical hazard, the smart plug.

This is an abrupt subsystem interruption, not a graceful off command. Its
first test must occur while every actuator is already physically idle.
That test can establish that asserting reset does not itself start a pump,
TEC, or valve, and can observe whether firmware telemetry ceases and how the
low bottom fan changes. It cannot by itself prove how an already-driven
external actuator behaves under reset.

There is supporting but bounded evidence for a default-off outcome. STM32
GPIOs begin high-impedance during reset, and repeated cold starts of this
board have stayed near `5–6 W` without pump, TEC, or valve actuation before
the owner transitions Frozen into application firmware. That is consistent
with undriven actuator controls resting off. It is not a loaded R-0 test; it
is weaker for an unknown floating TEC enable and does not cover a latching
external driver.

The exact idle live procedure now brackets R-0 with the unchanged fixed
180-second A-0 receive-only helper. A passing pre-capture must prove a fresh
CRC-valid application stream and then stop for a separate R-0 authorization.
After the one R-0 write, exact PCAL state plus a zero-byte/zero-RX
post-capture establish the MCU halt. Any post-reset byte is review-required
and is not automatically explained away as a boundary artifact. Fan behavior
is recorded separately as `stops`, `unchanged`, `faster`, or `other`; it
characterizes an external output rather than deciding the MCU-halt result.
A non-stopping fan blocks treating R-0 as a proven loaded-actuator stop, and
a stopping fan does not generalize to pumps, TEC bridges, valves, or
latching loads. Record LED behavior as a non-gating observable. R-1 remains
separately authorized. See
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md`.

The first idle R0-W later passed. Exact reset state plus an unchanged UART
counter immediately after reset and throughout a zero-byte three-minute
capture establish the MCU halt. The low bottom fan stopped, while the one
green control-board LED remained unchanged. This validates only that fan's
idle-reset behavior; loaded pump and TEC behavior remain separate gates.
Full snapshots also show Sensor `ttymxc0` remained `tx:0 rx:0`, confirming
the experiment did not touch the Sensor subsystem. See
`notes/pod3-r0w-idle-reset-hold-result-20260728.md`.

### R-1 Release And Park

Release must be a separate helper and authorization. It should accept only
exact held preimage `fc 7f fc 77` and perform:

```text
write [0x06, 0xfd] -> require fc 7f fd 77
write [0x02, 0xfd] -> require fd 7f fd 77
```

The first write returns P0_0 to input/high-impedance, releasing the MCU into
its bootloader while keeping communications enabled. Only after release does
the second write park the reset latch high so an accidental later direction
change cannot assert reset.

R-1 must not automatically Ping or jump. Mode proof and the already-reviewed
firmware transition remain separate authorizations.

## P-0a — Prime Cancel While Already Inactive

Before any prime-start source exists, transmit the exact cancel frame once
while physical state and `0x53` both say prime is inactive:

```text
7e 02 52 01 fc 3c
```

This is the first owner `0x52` transmission. Its accepted result is:

- one complete six-byte write and `tx:+6`;
- later CRC-valid `0x53` active byte remains `0`;
- pump/current observations remain off;
- approximately `6 W` and physical state remain unchanged; and
- no automatic retry or follow-on command.

This does not prove cancellation from an active prime. It does prove that
the fixed cancel shape is accepted without starting prime, which is the
smallest available live test of the locally derived cancel branch.

## P-0b — First Bounded Prime Interval

The start/cancel source is intentionally deferred until S-0, R-0/R-1, and
P-0a have passed. Its later review must freeze an exact short duration in
source; this architecture note does not authorize a vague or
operator-selected duration.

Minimum required behavior:

1. require a recent CRC-valid application stream and `0x53` active byte `0`;
2. require S-0, R-0/R-1, and P-0a acceptance evidence;
3. send exact start frame once;
4. arm one cancel attempt as soon as the start write call is entered;
5. never retry start;
6. at the fixed monotonic deadline—or sooner on a handled signal or
   exception—require fresh post-start application-only traffic and then send
   exact cancel once;
7. never send a second cancel automatically;
8. continue receiving until `0x53` active byte returns to `0` or the fixed
   post-cancel observation deadline expires;
9. report start/cancel transmit attribution separately;
10. never contain `0x40`, a target, a TEC, a valve, a fan command, a generic
    opcode builder, or an automatic second prime interval.

The same P-0b run must observe `0x53` byte 1 transition `0 -> 1` after
physical prime begins. The all-inactive A-0 record cannot wire-corroborate
polarity. If the pump is running and the byte stays `0`, cancel while fresh
application evidence remains, stop, and treat the decode as unvalidated.
A later return to `0` is positive stop evidence only after that run first
observed `1` and physical plus pump/current evidence agrees.

If the start write is short, failed, or ambiguous, the cancel attempt still
occurs once **when fresh application-mode evidence remains present**, because
a complete start may have reached the application. This is a deliberate
exception to the no-follow-on rule used for diagnostic queries: the only
follow-on capability is the exact application cancel request and it cannot
start prime under the locally traced application handler.

That statement is application-scoped. The lower bootloader command set is
unknown, so `0x52 0x01` must not be transmitted after a bootloader banner,
bootloader Pong, MCU reset indication, or loss of fresh application evidence.
If mode is uncertain at the cancel deadline, use the separately tested R-0
hold or the smart plug instead of sending an application opcode into the
bootloader.

If normal cancel is not positively confirmed, do not refill and do not send
another UART command. Use the already reviewed R-0 hold procedure if its
live idle test has passed; use the smart plug immediately for any physical
hazard.

Normal P-0b completion must use the exact cancel command and positive
pump-off evidence. R-0 is the pre-authorized emergency subsystem abort, not
the nominal end of the first prime; the smart plug remains its physical
hazard backstop. After a successful bounded prime, confirmed cancel, first
pressure-leak inspection, and any required reservoir refill, perform a
separately authorized attended pump-active R-0 characterization whose
planned endpoint is reset hold and whose immediate backstop is smart-plug
power removal. That later test must establish whether reset actually stops
an already-running pump before any TEC experiment or unattended Home
Assistant control. A pass proves only pump behavior; it does not prove an
enabled TEC bridge or another latching load drops safe under reset. TEC
commissioning retains separate off and deadman evidence.

## Physical Procedure Boundary

The owner has deliberately drained both the base and cover. Before P-0b:

- announce plainly that the next command will start the pump;
- stop at the existing operator pump hold so the owner can bring the
  requested observer;
- have additional correct fill fluid ready;
- keep the reservoir installed and adequately filled;
- keep the bed empty and all fittings visible;
- retain containment and the smart-plug stop;
- record the current approximately `6 W` baseline; and
- require a fresh report of no leak, heat, smell, abnormal sound, or water
  motion.

During the fixed interval, continuously watch the reservoir, all fittings,
pump sound, return flow, wattage, and electronics. After cancellation:

1. positively establish pump off;
2. perform the first **pressure** leak inspection;
3. inspect the cover and all connections, not only the Pod;
4. allow the owner to refill the reservoir if the empty loop consumed the
   first load;
5. do not refill while the pump is running; and
6. require a new authorization before any later interval.

No result from P-0b authorizes a TEC or target. Full circulation, air
reduction, stable reservoir level, plausible telemetry, and post-prime
temperature/flow interlocks remain separate gates.

## Telemetry Consequences

A-0 already proves that the Home Assistant telemetry component can remain
receive-only. Its first parser must:

- use arrival of new CRC-valid frames plus monotonic age as the primary
  freshness gate;
- keep plausible-range, rate-of-change, and cross-channel checks separate
  from stream freshness, without declaring a channel failed merely because
  valid consecutive samples are identical;
- expose prime-active only after the `0x53` byte-1 decode receives
  independent review;
- keep the remaining `0x53` bytes, `0x41` byte 7, and the final `0x41` byte
  explicitly unknown; S-0/R0-P prove the final byte advances much slower
  than the cadence and is not usable as a per-update freshness counter;
- fail stale/unavailable rather than reuse old measurements; and
- keep TEC state unavailable until event-driven/startup-only observability
  is resolved.

R0-P observed left vary while right and heatsink remained constant—the
inverse of A-0/S-0. The earlier left-channel zero-variance concern is
retired as quantization happenstance. Generic frame-arrival freshness and
plausibility checks remain required.

This parser work can proceed in parallel in host fixtures. It does not
authorize actuation or persistence on the Pod.

## Required Order

```text
offline source + tests for S-0, R-0, and R-1
-> independent source review
-> separately authorized idle S-0
-> separately authorized idle R-0 hold
-> attended physical observation while held
-> separately authorized R-1 release
-> separately authorized mode proof and existing transition
-> offline P-0a cancel-only source + independent review
-> separately authorized inactive cancel-only test
-> offline exact-duration P-0b source + independent review
-> operator pump hold
-> fresh physical report
-> separately authorized first bounded prime
-> positive pump-off plus pressure leak/refill checkpoint
-> separately authorized attended pump-active R-0 characterization
-> R-1 release, mode proof, and application restoration
-> only then consider TEC commissioning or unattended control
```

No step inherits authorization into the next one.

## Independent Review Questions

1. Does the correct-base reconciliation fully retire the apparent
   disassembly-address conflict?
2. Are the two exact `0x40 enabled=0` frames and matching `0xc0` responses
   sufficient for a fixed normal thermal-side disable test?
3. Does the local `0x52` handler establish exact start and cancel shapes as
   stated, including the asynchronous nature of cancel?
4. Is `0x53` byte 1 correctly traced as prime-active?
5. Are S-0 thermal disable, P-0a prime cancel, R-0 reset hold, and whole-Pod
   power removal kept honestly distinct?
6. Are the R-0/R-1 latch-before-direction order and fail states correct?
7. Is cancel-only while inactive the right first owner `0x52` experiment?
8. Is the later rule—one cancel attempt after an attempted start, including
   ambiguous start attribution, but only while fresh application evidence
   persists—the safest bounded behavior?
9. Does the physical sequence adequately preserve the refill opportunity
   and add a true pressure leak check after pump head first exists?
10. Is any additional correction required before source is implemented?

## Independent Review Result

Exact commit `dfe96d444c45c158cf5a7272da49cb48df654857` received
**PASS with the two required additions now incorporated above**:

- replace the obsolete quiet-input gate with retained active-stream
  attribution; and
- require live `0 -> 1` prime-active validation in the first bounded prime.

The review also required the malformed-cancel/start consequence to remain
prominent and accepted the near-ambient parked target as a secondary
disable-frame safety property. See
`notes/claude-review-dfe96d4-pre-actuation-design-disposition-20260728.md`.
The PASS authorizes no source execution.

Exact implementation commit
`26bddf75d4138dac42f7d93b7f77bc943ce3be73` later received a deeper
first-principles **PASS**. Its five non-blocking findings are incorporated in
this checkpoint: explicit short-write reset recovery, bounded R-0
default-off evidence and loaded-test sequencing, the wider S-0 CRC
capability boundary, permanent CRC differential testing, and the
state-specific first-run no-op framing. See
`notes/claude-review-26bddf7-pre-actuation-stop-controls-disposition-20260728.md`.
Because those changes alter S-0 source/test hashes, a narrow delta review is
required before any live authorization. Exact commit
`8476d6147661a6861134848e6421e9929d5de2b9` subsequently received **PASS**,
closing that source gate without authorizing execution. See
`notes/claude-review-8476d61-pre-actuation-delta-disposition-20260728.md`.

## Implemented Source-Review Checkpoint

S-0, R-0, and R-1 now exist as offline source plus independent laptop
checkers and host-only tests:

```text
scripts/disable_pod3_thermal_both_once.py
scripts/check_pod3_thermal_disable_both.py
scripts/hold_pod3_frozen_reset_once.py
scripts/check_pod3_frozen_reset_hold.py
scripts/release_pod3_frozen_reset_once.py
scripts/check_pod3_frozen_reset_release.py
tests/test_disable_pod3_thermal_both_once.py
tests/test_pod3_frozen_reset_controls.py
```

The implementation adds two conservative bounds beyond the first design:

1. because bootloader and application diagnostics share opcode `0x07`, S-0
   accepts diagnostic mode evidence only when the diagnostic is well-shaped
   and begins exactly `FW:`; and
2. the initial 12-second application observation is followed by a second
   12-second observation that must add at least one new complete CRC-valid
   frame. Previously captured but now-stale application traffic is
   insufficient.

After both observations, S-0 drains pending input, revalidates the entire
pre-write stream, records its exact write-boundary offset, performs one
fixed 18-byte write, and captures five further seconds into the same
continuous stream. The checker allows periodic application frames to cross
the boundary but accepts only one exact post-boundary disabled response per
side. Because two-frame synchronization may skip one valid opening decoy,
both runtime and checker also scan every pre-write byte offset and reject a
complete `0xc0`, bootloader diagnostic, or other non-application frame even
when it precedes the chosen lock.

R-0 and R-1 are separate sources with exact preimage and intermediate-state
readbacks. Neither helper contains the other's operation. Prime-cancel and
prime-start source remain absent.

The implementation and its 24 focused tests are summarized for independent
review in:

```text
notes/pre-actuation-stop-controls-source-review-20260728.md
```

At creation of this source-review checkpoint, none of these helpers had been
sent to or executed on the Pod. The later S-0 result is recorded separately
below.

## S-0 Live Result

Exactly one separately authorized idle S-0 invocation is now complete. It
made one exact 18-byte write, received one attributable disabled
acknowledgement per side, reconciled `tx:+18 rx:+1111` against the raw
evidence, restored termios, preserved the same boot, and passed the
laptop-side checker. Physical state remained idle at approximately `7 W`
with no pump, water movement, heat, leak, smell, or abnormal sound.

Read:

```text
notes/pod3-s0-thermal-disable-result-20260728.md
```

The S-0 authorization is consumed; do not repeat it. Independent result
review passed; see `notes/claude-review-s0-result-20260728.md`. Give the raw
evidence verified second-device custody before the separately gated idle
R-0 hold.

## Explicit Non-Authorization

This note authorizes none of:

```text
live UART or I2C open
thermal-side disable transmission
prime cancel or start
reset assert, hold, pulse, or release
mode Ping or firmware transition
pump, TEC, fan, valve, vibration, or Sensor command
Pod power cycle
persistent Pod change
Home Assistant actuation
```
