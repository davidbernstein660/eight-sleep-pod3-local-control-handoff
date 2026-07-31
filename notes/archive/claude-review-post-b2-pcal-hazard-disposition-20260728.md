# Claude Review — Post-B-2 PCAL6416A Hazard — 2026-07-28

## Disposition

**FINDING ACCEPTED; DO NOT REPLAY THE OPENSLEEP RESET SEQUENCE.**

The owner relayed an independent review of the first post-B-2 cause
analysis. The review authorized no I2C read, I2C write, service start, UART
operation, power cycle, Ping, or firmware transition.

## Accepted Cause Finding

The reviewer independently confirmed at pinned OpenSleep commit
`29ea3f8f51d208a02b5d2691720157c7ce96c292`:

- `/dev/i2c-1`;
- PCAL6416A address `0x20`;
- the register sequence in `src/reset.rs`; and
- `reset_subsystems()` running before the UART managers in `src/main.rs`.

The reviewer also accepted the stronger local evidence:

- exact `frankenfirmware` has no identified GPIO, libgpiod, or I2C reset
  implementation;
- exact `Eight.Capybara` contains the managed Pod 3 hardware path,
  `SetFrozenReset`, `RebootFrozen`, `SetFrozenComm`, `SensorPower`, and the
  I/O-expander address; and
- Frank waits for Capybara readiness before starting.

The missing Capybara path remains the accepted leading explanation for
B-0/B-1/B-2 silence.

## Blocking Hazard In The Public Sequence

The reviewer identified that the public OpenSleep implementation writes:

```text
Configuration Port 1 (0x07) = 0x31
```

without first deliberately programming Output Port 1 (`0x03`).

On PCAL6416A power-up, both output latches are `0xff` and both configuration
registers are `0xff` (inputs). Changing a configuration bit from input to
output immediately exposes the existing output-latch value on that pin.
`0x31` configures five port-1 pins as outputs. At the time of this review,
their local meanings had not yet been decompiled, so blindly driving five
outputs high was unacceptable on the dry bench.

The review further noted that OpenSleep configures directions before writing
Output Port 0. That order can also glitch a pin even where the eventual value
is benign.

## Separate Communications Gate

`SetFrozenComm` is distinct from `SetFrozenReset`. Releasing reset alone may
therefore leave the UART path unavailable. A future fixed write must account
for both controls from the exact vendor map rather than assume the public
sequence works for the same reason it appears to work.

## Required Sequence Before Any Write

The review required:

1. decompile this Pod's exact `Eight.Capybara.Pod3Hardware.dll`;
2. recover the pin map, output defaults, direction defaults, and call order;
3. read the expander's current state through a separately reviewed fixed
   helper; and
4. only then design the smallest output-before-direction read-modify-write.

Unattributed SoC GPIOs remain excluded. No public implementation is an
authorization substitute.

## Boundary

Bringing Frozen out of reset is not itself the identified dry-bench hazard:
the retained evidence says it initially enters its inert bootloader. The
hazard is collateral expander output changes.

No live operation was authorized by this review.
