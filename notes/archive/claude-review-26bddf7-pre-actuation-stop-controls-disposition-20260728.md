# Claude Review — `26bddf7` Pre-Actuation Stop Controls — 2026-07-28

## Disposition

Claude performed a deeper first-principles and cross-file review of exact
commit:

```text
26bddf75d4138dac42f7d93b7f77bc943ce3be73
```

Disposition: **PASS**, with five non-blocking findings incorporated by the
next offline checkpoint.

This review and its disposition authorize no live UART or I2C open,
transmission, reset operation, prime, pump, TEC, Pod power change, persistent
Pod change, or Home Assistant actuation.

## Independently Verified

Claude reported:

- all `tests/test_*.py` suites passed: 177 tests, zero suites failed;
- all 184 files in `MANIFEST.sha256` verified;
- all eight hashes pinned by the source-review packet matched;
- the fixed 18-byte disable pair reconstructed byte-for-byte and retained
  SHA-256 `9e6c69bb...`;
- both disable frames and both expected `0xc0` response frames independently
  passed CRC-CCITT with initial value `0x1d0f`;
- `LEFT_ACK` and `RIGHT_ACK` matched the verified response payloads;
- opcode `0x52` was absent from all of `scripts/`;
- the S-0 source contained only the two intended `\x40` opcode literals and
  no `\x52`, `\x10`, or `\x41` literal; and
- the hand-rolled CRC implementation matched `binascii.crc_hqx` over 20,000
  differential inputs.

The cross-file PCAL transition chain also reconciled exactly:

```text
cold boot:  ff 7f ff 77
C-1:        fd 7f ff 77 -> fd 7f fd 77
R-0:        fc 7f fd 77 -> fc 7f fc 77
R-1:        fc 7f fd 77 -> fd 7f fd 77
```

R-0 correctly uses latch-before-direction to avoid a reset glitch. R-1
correctly reverses the safety ordering: direction-to-input before parking the
latch high. The six platform/device/ownership gates were identical across
the three I2C controls. S-0's checker independently reparsed the receive
stream at every boundary and rejected any `0xc0` not strictly after the
write boundary.

## Findings And Adopted Disposition

### 1. A short S-0 write is not retryable

CRC bounds an incomplete trailing frame from becoming a valid command. A
complete frame before that tail may already have executed, while the tail
may leave the MCU receive parser mid-frame or otherwise in an unknown parser
state. The conservative recovery is:

```text
stop; never retry S-0
-> separately authorize R-0 reset hold
-> separately authorize R-1 release/park
-> separately prove bootloader mode with Ping
-> separately run the already-reviewed firmware transition
-> freshly prove application telemetry
-> only then consider a newly authorized S-0 attempt
```

This is a conservative recovery rule; it does not overclaim that every short
host write necessarily leaves the MCU desynchronized.

### 2. R-0 has supporting default-off evidence, not loaded-stop proof

STM32 GPIOs begin high-impedance during reset. Repeated cold starts on this
board have also remained near 5–6 W with no pump, TEC, or valve actuation
before owner transition into application firmware. That is useful supporting
evidence that undriven actuator controls rest off.

It is not direct proof that R-0 will stop an already-driven output. The
argument is weaker for an unknown floating TEC enable and does not cover a
latching external driver. The live sequence therefore remains:

- normal P-0b completion uses the exact prime-cancel command;
- R-0 is the pre-authorized emergency subsystem abort;
- whole-Pod smart-plug power removal remains the physical-hazard backstop;
- after a successful bounded prime, confirmed cancel, pressure leak check,
  and any needed reservoir refill, R-0 receives a separate attended
  pump-active characterization whose planned endpoint is reset hold and
  whose immediate backstop is smart-plug power removal; and
- no TEC actuation or unattended Home Assistant control is allowed until
  that loaded R-0 behavior is observed.

This deliberately keeps normal cancellation and abrupt reset characterization
as separate controls rather than using reset as the nominal end of the first
prime. A successful pump-active R-0 test proves pump behavior only; it does
not prove how an enabled TEC bridge or another latching load behaves under
reset. TEC commissioning retains separate off/deadman gates.

### 3. S-0's source-level capability boundary is wider

Earlier one-frame helpers contained no CRC implementation or frame builder.
S-0 necessarily contains a working CRC implementation to validate the
already-active receive stream. Its safety property is therefore not
“construction primitives are wholly absent.”

The actual transmit boundary remains exact and auditable: one
`os.write(descriptor, DISABLE_FRAMES)` call, one hash-pinned literal, no
caller-controlled bytes, and no retry. A structural test now also requires
exactly two `\x40` literals. Future revisions must preserve that data-flow
boundary and must not treat the mere absence of a named frame-builder
function as sufficient.

### 4. CRC equivalence is now permanent test evidence

A deterministic differential test compares the hand-rolled CRC against
`binascii.crc_hqx(..., 0x1d0f)` over fixed edge cases, the complete 256-byte
sequence, a longer input, and 20,000 seeded protocol-length payloads. This
turns the review's one-time computation into a repository-enforced property.

### 5. The first S-0 run is explicitly an expected physical no-op

At the current accepted checkpoint, neither side has ever been enabled and
the application has remained at the idle 5–6 W baseline. The first S-0
transmission is therefore expected to change no physical state. Its purpose
is to prove:

- the fixed owner command path;
- active-stream precondition handling;
- exact post-boundary response attribution; and
- physical agreement that pump, water motion, TEC heat, and power remain
  unchanged.

This is state-specific. S-0 is not universally a no-op: when a thermal side
is enabled later, the same command is intended to disable it.

## Additional Accepted Observations

The active application-stream precondition also proves the volatile
communications gate is open: with P0_1 gated, the required fresh
application-only frames cannot arrive, so S-0 fails before transmission.

The first two assignments to `pre_initial_fragment_bytes` and
`pre_trailing_partial_bytes` were dead stores. They were removed without
changing live behavior; only the final immediate-prewrite parse populates
the reported metadata.

## Offline Response Verification

After incorporating the findings:

- the 24 focused S-0/R-0/R-1 tests pass;
- the full host suite passes 178 tests;
- Python compilation passes for all eight pinned source/test files;
- `git diff --check` passes; and
- all 185 files in the regenerated `MANIFEST.sha256` verify.

## Stop Point

The resulting checkpoint requires a narrow independent delta review because
the S-0 source and test hashes changed. Until that review passes, do not
request a physical-state report or authorize S-0.

That delta gate was later closed by **PASS** on exact commit `8476d61`; see
`notes/claude-review-8476d61-pre-actuation-delta-disposition-20260728.md`.
The PASS does not itself authorize S-0.
