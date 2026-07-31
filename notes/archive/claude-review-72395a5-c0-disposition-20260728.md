# Claude Review Of `72395a5` / C-0 — 2026-07-28

## Disposition

**PASS. No blocking correction.**

The owner relayed independent review of exact commit
`72395a5437ec7f4bdc884cc916169d977e3427f0`, including the vendor-map note,
C-0 helper, laptop-side checker, and host-only tests.

This PASS authorizes no I2C transaction or other live action.

## Independently Verified Mechanics

The reviewer independently confirmed:

- all three source hashes match their review pins;
- the 137-file repository manifest verifies;
- all 12 C-0 tests pass;
- ARM64 `i2c_msg` is 16 bytes with its buffer pointer at offset 8;
- ARM64 `i2c_rdwr_ioctl_data` is 16 bytes with its message count at offset 8;
- the runtime asserts those four values plus 64-bit pointer width;
- the selector buffer is exactly one byte;
- only selectors `0x02` and `0x06` are accepted;
- bus, device path, address, message count, lengths, and flags are fixed;
- `I2C_M_RD` appears only on the second message;
- there is one ioctl call site;
- no `I2C_SLAVE`, `I2C_SLAVE_FORCE`, or register-data write path exists;
- reads of Output and Configuration pairs have no register side effect; and
- the `O_RDONLY` limitation and actual source-capability boundary are stated
  honestly.

No defect was found in the vendor map, call-path analysis, identity gates,
ownership checks, cleanup, or laptop-side result checks.

## Sharpened Cause Conclusion

The recovered map distinguishes reset from communications:

| Pin | Vendor steady state | PCAL power-on default |
|---|---|---|
| P0_0 Frozen reset | low latch, input/high-Z: released | input/high-Z: released |
| P0_1 Frozen communications | low latch, output: enabled | input/high-Z: disabled |

Reset is high-impedance in both expected steady states. The vendor only
drives it low for a 100 ms reset pulse. The leading explanation is therefore
more specific than “Frozen is held in reset”:

> Frozen is probably alive in its bootloader, but P0_1 never enabled the
> communications path because Capybara remained masked.

This gives C-0 a falsifiable leading prediction:

```text
ff ff ff ff
```

That is the PCAL power-on latch/direction state. Any other result remains a
valid observation, but requires the causal account to be reconsidered rather
than normalized away.

## Smaller Future C-1 Boundary

If C-0 confirms the predicted state, the smallest future communications
enable is:

1. read-modify-write Output Port 0 (`0x02`) to clear only P0_1;
2. read-modify-write Configuration Port 0 (`0x06`) to clear only P0_1;
3. preserve every other bit; and
4. program latch before direction.

That future operation needs no reset pulse and no port-1 access.

After enabling communications, passive UART listening must precede any Ping.
A separate reset pulse remains a later discriminator if the link stays
silent: it should produce the retained `BL:` startup banner and must not be
folded into communications enable.

## Input Port Suggestion

The reviewer suggested optionally adding Input Port 0 (`0x00`) to observe
the actual level on high-impedance P0_0. The existing four-byte design was
still explicitly accepted.

The project decision is to leave the passed C-0 helper unchanged:

- the STM32F030xC NRST input has a documented internal weak pull-up;
- exact vendor code deliberately uses high-impedance as reset release;
- retained stock captures prove that this release design functions on the
  board;
- Output and Configuration pairs fully answer C-0's control-posture
  question; and
- reading Input Port 0 can clear PCAL interrupt state.

An actual-level read can be proposed later if C-0 is unexpected or a
reset-specific discriminator becomes necessary. It is not load-bearing for
the first communications-enable decision.

## Boundary

Nothing in this PASS authorizes:

- C-0 execution;
- any other I2C read;
- any I2C register-data write;
- P0_1 enable;
- a reset pulse;
- a UART open or transmission;
- a service start or power cycle;
- `JumpToFirmware`; or
- an actuator command.
