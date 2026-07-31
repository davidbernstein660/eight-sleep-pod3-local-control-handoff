# Claude Review — `5d5a927` R0-P Result — 2026-07-28

## Disposition

Claude independently parsed the protected R0-P evidence and returned:

```text
PASS — no blocking correction before a fresh physical report and separate
R0-W authorization in the same continuous attended session.
```

This review authorizes no R0-W, R-1, UART/I2C access, reset, prime, pump,
target, TEC, service start, power change, or Home Assistant action.

## Independent Raw Verification

Claude independently established:

- `a0.raw` is exactly `5,970` bytes and matches its recorded SHA-256;
- all `169` frames are CRC-valid and consume all `5,970` bytes;
- there is no initial fragment or trailing partial;
- the opcode histogram is exactly
  `07:97,41:18,53:18,54:18,55:18`;
- `c0.raw` is exactly `fd 7f fd 77`;
- all five recorded exit statuses are zero; and
- termios before and after is the same accepted digest,
  `af75bbe6...`.

The capture is structurally identical to the original A-0 run: 169 frames
with the same opcode histogram, hours apart. The 11-byte size difference is
fully attributable to variable-length diagnostic text. This demonstrates an
exceptionally deterministic periodic emitter and strengthens the later
zero-byte post-reset comparison.

## Kernel And Continuity Verification

Claude accepted:

- exact `rx:+5970 == A0_BYTES`;
- exact `tx:+0`;
- zero framing, parity, break, and overrun counters;
- unchanged boot ID;
- uptime advance of `181.09` seconds around a `180.052`-second capture; and
- exact three-link UART continuity:
  A-0 after = S-0 before, S-0 after = R0-P before, with every intervening
  byte accounted for.

## Sensor-Follow-Up Corrections

The earlier left-channel zero-variance concern is retired. Across the three
captures:

```text
A-0:  left constant; right/heatsink varied
S-0:  left constant; right/heatsink varied
R0-P: left varied; right/heatsink constant
```

A latched channel would remain latched. The changing zero-variance channel
is consistent with quantization-bin placement, not a stuck sensor. No
per-channel variance/staleness fault is justified by this evidence.
Bridge-level freshness must still use arrival time of new CRC-valid frames,
with plausibility and cross-channel checks kept separate.

The final opcode-`0x41` byte is also corrected. It was constant at `152`
during S-0, but R0-P observed `158` and `164`. It advances much more slowly
than the ten-second telemetry cadence, so it remains unusable as a
per-update freshness or sequence signal. Its semantics and spacing remain
undecoded.

All three R0-P temperature channels again tracked ambient within `0.31 C`,
which continues to support the field layout and centidegree decode.

## Closed Gate

Independent R0-P result review is complete. The next possible live gate is:

```text
fresh physical-state report
-> separate explicit R0-W authorization
-> exactly one reviewed reset-hold write
-> mandatory unchanged 180-second receive-only post-capture
-> stop with reset held
```

The same-continuous-session expiry rules remain binding.
