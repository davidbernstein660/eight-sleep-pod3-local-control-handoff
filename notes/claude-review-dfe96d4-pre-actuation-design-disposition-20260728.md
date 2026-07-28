# Independent Review — Pre-Actuation Stop Design — 2026-07-28

## Disposition

**PASS WITH TWO REQUIRED ADDITIONS BEFORE IMPLEMENTATION.**

Review target:

```text
dfe96d444c45c158cf5a7272da49cb48df654857
```

The review authorizes no executable source, UART or I2C open, transmission,
reset, pump, prime, Pod power, or Home Assistant actuation.

## Independently Reproduced Wire Evidence

The reviewer independently recomputed and accepted:

```text
7e 05 40 00 00 0a 8c 5f 69
  left disabled, CRC valid

7e 05 40 01 00 0a 8c 29 dd
  right disabled, CRC valid

7e 06 c0 00 00 00 0a 8c 30 c1
  left disabled response, CRC valid

7e 06 c0 00 01 00 0a 8c 46 75
  right disabled response, CRC valid
```

The two transmit frames concatenate to 18 bytes with SHA-256:

```text
9e6c69bb74eed11514a0834315ad4eeea64d814dcd95292f35099e115514d751
```

The target field is `2700` centidegrees Celsius, or `27.00 C`.

The disassembly-derived `0x52` dispatcher and `0x53` XOR conclusions could
not be independently recomputed because the proprietary firmware remains
outside Git. The reviewer found them internally consistent but correctly
bounded that part of the PASS to the recorded analysis.

## Required Addition 1 — Replace The Quiet Gate

The executed B-1/B-2/C-3 helpers required an empty UART before transmit.
That gate is invalid in application mode: A-0 proved that the application
emits an unsolicited telemetry bundle approximately every ten seconds.

S-0 must instead:

- capture, drain, retain, and hash pre-transmit input;
- prove a recent CRC-valid application-only frame;
- reject a bootloader indication or malformed locked stream;
- explicitly require no complete `0xc0` frame in the pre-transmit evidence;
- tolerate periodic `0x41`/`0x53`/`0x54`/`0x55` and diagnostic frames
  interleaved with the two post-transmit `0xc0` responses; and
- avoid any “exactly N total frames” assumption.

A-0's absence of `0xc0` from the autonomous set is the explicit attribution
basis. The pre-transmit bytes are evidence, not an error condition.

## Required Addition 2 — Validate Prime-Active Polarity Live

All eighteen A-0 `0x53` frames were observed while prime was inactive. They
therefore corroborate the inactive wire value but do not demonstrate a
live transition or independently prove polarity.

The first bounded prime acceptance criteria must require:

```text
0x53 byte 1: 0 -> 1 after prime start
```

If the pump is physically running while the byte remains `0`, the decode is
not accepted as the positive stop interlock. Send the already reviewed
normal cancel while application mode remains freshly evidenced, stop the
experiment, and do not infer successful stop from that byte.

After cancel, a later return to `0` is accepted as stop evidence only if the
same run first observed the required `0 -> 1` transition and physical plus
pump/current evidence also agrees.

## Malformed-Cancel Hazard

The locally traced application dispatcher has an inverted fail-safe shape:

```text
no remaining byte          -> start
first remaining byte == 1  -> cancel
every other shape          -> start
```

Therefore a design error that sends bare `0x52` while intending cancel starts
prime. This consequence must remain adjacent to the table in implementation
documentation.

Wire corruption is materially bounded:

- the CRC rejects a damaged framed command rather than asking the
  application to reinterpret it; and
- start `7e 01 52 b6 2b` and cancel `7e 02 52 01 fc 3c` differ in declared
  length, payload, total frame length, and CRC.

The residual is source/design error, which is why the first owner `0x52`
artifact must be cancel-only, literal, hash-pinned, and incapable of
constructing the start frame.

## Disable-Frame Fail-Safe Property

Both replayed disable frames carry:

```text
enabled = 0
parked target = 27.00 C
```

A-0 observed ambient temperatures near `25.8 C`. Even if a firmware defect
ignored the disabled flag, the replayed target is near room temperature and
not an extreme thermal request. This is a secondary fail-safe property of
replaying exact vendor traffic; it does not replace the required disabled
responses or physical no-change observation.

## Accepted Control Separation

The review accepted the distinction among:

- two-side thermal disable;
- prime cancel;
- P0_0 reset hold/release; and
- whole-Pod power removal.

It also accepted cancel-while-inactive as the safest first `0x52`
experiment, exact latch-before-direction reset ordering, mode-aware cancel,
the operator pump hold, refill opportunity, and the new pressure-leak
checkpoint.

## Implementation Gate

Before source review:

1. add the active-stream pre-transmit gate and interleaving-aware S-0
   checker;
2. keep the malformed-cancel consequence explicit;
3. make `0 -> 1` a mandatory later P-0b acceptance result; and
4. preserve every existing non-authorization boundary.

Nothing in this PASS authorizes execution.
