# Claude Review — `131081e` BL-0 Procedure — 2026-07-28

## Disposition

**PASS — NO BLOCKING CORRECTION.**

Claude independently verified:

- `git diff 9fbb470..131081e -- scripts/ tests/` is empty;
- all four helper hashes match the previously reviewed sources;
- `MANIFEST.sha256` verifies with no mismatch; and
- all 178 tests pass.

BL-0 introduces no executable source. It reuses:

- the fixed read-only PCAL reader before and after capture; and
- the fixed 180-second A-0 helper, whose UART descriptor is kernel-confirmed
  read-only and which has no transmit path.

## Review Conclusions

The review accepted all eight procedure questions:

1. Both PCAL reads require exact state `fd 7f fd 77`, zero register-data
   write bytes, and byte-for-byte equality.
2. The capture's receive-only boundary is independent of MCU state:
   `O_RDONLY`, post-open `F_GETFL` verification, and no `os.write`.
3. The legitimate zero-byte path has already executed successfully during
   R0-W and is not an untested checker branch.
4. Boot identity, PCAL equality, TX invariance, RX accounting, and UART
   error counters sufficiently close the observation bracket.
5. Zero bytes supports later consideration of the unchanged Ping helper but
   carries no Ping authorization.
6. Any byte blocks that Ping helper because its quiet-input precondition
   would be a known mismatch.
7. Empty regular files, empty stderr, numeric UID/GID, and the known
   empty-string digest are handled without weakening fail-closed behavior.
8. No blocking correction is required before a fresh physical report and
   separately authorized BL-0 run.

## Precision Correction Incorporated

BL-0 does not observe a freshly released MCU. Several hours and evidence
custody have elapsed since R-1, and the reset-release transient passed while
the UART was closed.

The procedure now states its exact scope:

```text
aged, communications-enabled idle bootloader
```

This is also the operationally relevant state for a future persistent
startup unit. At cold boot the MCU starts before Linux; owner userspace can
only enable communications later, after the bootloader is already idle.
The unseen release transient remains bounded to the separately gated
R-0/R-1 path.

C-2 already directly established 60.033 seconds of communications-enabled
bootloader silence, and C-3's quiet gate passed in the same mode. A
zero-byte BL-0 result therefore confirms and extends that evidence to 180
seconds with stable PCAL bracketing; it is not framed as a new discovery.

## Boundary

This review authorizes no I2C read, UART open, BL-0 capture, Ping, firmware
transition, reset, power change, prime, pump, target, TEC, service start, or
Home Assistant control.
