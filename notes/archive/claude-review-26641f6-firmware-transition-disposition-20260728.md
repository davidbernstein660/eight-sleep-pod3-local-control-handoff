# Independent Review of `26641f6` — Frozen Firmware Transition

## Disposition

**PASS — NO BLOCKING CORRECTION. SOURCE REVIEW ONLY.**

The reviewer independently verified the four pinned source/test hashes,
executed all 30 focused tests, and verified the repository manifest at exact
commit:

```text
26641f6bd106a3799976590a20ffcd3ffa29384b
```

Verified files:

```text
54c386bdfd3e98562cac25a0f590a2cd3f99ae12edfa3a163b1e99f49ad1ffc8
  scripts/jump_pod3_frozen_to_firmware_once.py

97a2844c4252856c94aa507231810a125d7583f1dfdb087875dec34bbdfc713a
  scripts/check_pod3_frozen_firmware_transition.py

1026f8d8666a0650d9a5563647ba934db69db99509837137f37cc41f051d5285
  tests/test_jump_pod3_frozen_to_firmware_once.py

b6a5678e8ae4fc2c455a64ecbe05e02171e61f7698dd66c3c009b914e90de34d
  tests/test_check_pod3_frozen_firmware_transition.py
```

## Accepted Findings

The review independently confirmed:

1. `crc_hqx(b"\x10", 0x1d0f) == 0xdead`, yielding exact frame
   `7e 01 10 de ad`, matching the retained transition.
2. The helper has one `os.write`, one `\x10` literal, no generic frame or
   CRC builder, no caller-controlled payload, no retry, no I2C path, and no
   service-control path.
3. Short, failed, ambiguous, interrupted, and complete writes never retry.
4. The platform boundary is stronger than C-3: it adds exact
   `capybara.service` masking and repeated absence checks for
   `Eight.Capybara`/`frankenfirmware`.
5. Termios restoration and descriptor close precede metadata/raw evidence
   emission.
6. The checker correctly verifies all complete frame CRCs while recording
   one final partial frame as a capture-window boundary rather than
   manufacturing a protocol failure.
7. Version/build banners are correctly bounded as application
   self-identification, not cryptographic flash readback.
8. The P0_1 cold-start interlock is distinguished from the unresolved
   runtime deadman.
9. Cold-state read, P0_1 enable, bootloader Ping, and firmware transition
   remain separate, non-chained stages.
10. No blocking correction is required before a future separately
    authorized T-1c run.

The review does not authorize Pod power, hydraulics, I2C, UART, firmware
transition, or actuation.

## Operator Note Accepted

The reviewed helper observes for ten seconds. In the retained stock
transition, the quiet bottom fan did not settle near `0.20` / 312 RPM until
roughly twelve seconds after the jump.

Therefore the helper can report completion and the bottom fan can begin
about two seconds later. That delayed, quiet air-side fan is an expected
possibility and is not by itself an anomaly. A loud fan, pump or water
movement, unexpected wattage/heat, a leak, smell, or smoke remains outside
the expected envelope and must not be dismissed as this fan behavior.

## Reset-Fallback Note — Accepted With Tighter Language

The reviewer proposed a future P0_0 reset-pulse helper before actuating
Stage 3 commands so the Frozen subsystem could be interrupted without
cutting Linux power.

The useful architectural point is accepted, but “graceful MCU stop” is too
strong:

- a pulse abruptly resets the MCU and releases it into bootloader mode;
- it is not a normal thermal off command;
- holding reset and pulsing/releasing reset are different operations;
- MCU reset makes its output pins enter reset/default states, but safe
  physical pump/TEC/valve behavior under an already-active command must be
  established rather than assumed; and
- P0_1 communications enable remains a separate line.

Before any thermal actuation, design should therefore include:

1. a fixed, reviewed normal off/disable command;
2. a separately reviewed P0_0 emergency interruption primitive;
3. exact latch-before-direction and release ordering;
4. proof that all physical actuator outputs move to safe states during the
   reset/hold experiment;
5. no automatic reset retry; and
6. the smart plug retained as the independent last physical-hazard stop.

Until those exist and are tested on an empty bed with commissioned
hydraulics, the smart plug remains the only established whole-system abort.
