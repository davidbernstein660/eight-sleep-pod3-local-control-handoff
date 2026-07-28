# Claude Review — `d33554a` BL-0 LED Baseline — 2026-07-28

## Disposition

**PASS — NO BLOCKING CORRECTION.**

Claude verified that no script or test changed and independently checked the
historical premise. Contemporaneous B-1 and B-2 result notes both record all
four control-board indicators on and stable during the earlier bootloader
era. The pattern predates the observation that prompted the correction.

## Correction, Not Waiver

The prior two-light baseline described the immediate post-R-1 transient,
while BL-0 explicitly targets an aged idle bootloader. Replacing it with the
historically repeated all-four steady pattern makes the precondition match
the experiment's stated scope. It does not waive a mismatched condition.

Only the physical baseline changed. Executable source, PCAL gates, UART
boundary, boot identity, counters, and interpretation rules remained
unchanged.

## Bounded LED Finding

The two small green indicators turned on after R-1 without a known command,
reset, power change, or reboot. This establishes that some observable state
advanced autonomously; it does not identify the driver, timer, or MCU
behavior.

A zero-byte BL-0 result can establish:

```text
the aged communications-enabled bootloader emitted no unsolicited UART byte
```

It must not be generalized to:

```text
the bootloader is inert
```

The blue-indicator correlation remains bounded but consistent:

- on throughout observed bootloader states;
- off in Frozen application firmware; and
- off while Frozen was held in reset.

One green indicator alone does not distinguish application-running from
MCU-halted state. LEDs therefore remain observations, not a full mode
decoder or protocol acceptance gate.

## Boundary

The review accepted all four refinement questions. Exact PCAL state, boot
ID, UART counters, and raw capture remain load-bearing. No I2C read, UART
open, BL-0, Ping, transition, reset, power change, prime, pump, target, TEC,
service start, or Home Assistant action was authorized by this review.
