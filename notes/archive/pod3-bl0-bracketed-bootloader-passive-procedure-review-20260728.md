# Pod 3 BL-0 Bracketed Bootloader Passive Procedure — 2026-07-28

## Status

**OFFLINE PROCEDURE-REVIEW PACKET ONLY. BL-0 HAS NOT BEEN AUTHORIZED OR
EXECUTED.**

BL-0 is one fixed, receive-only observation of the aged idle bootloader
after the accepted R-1 release:

```text
read-only PCAL state
-> fixed 180-second receive-only Frozen capture
-> read-only PCAL state
-> stop
```

It transmits no UART byte and writes no PCAL register data. It must not
automatically Ping, jump to firmware, repeat R-1, or perform any later step.

## Purpose And Decision Output

The expected result is confirmation of zero bytes:

- C-2 directly observed `60.033` seconds of communications-enabled
  bootloader silence after C-1; and
- C-3's successful bootloader Ping passed its fixed pre-transmit quiet gate.

C-2 did not reread the volatile PCAL state during its own capture, while
C-3's quiet gate covered only the short pre-transmit interval. BL-0 extends
that established quiet observation to 180 seconds while proving the PCAL
state stayed stable around the capture.

Several hours and evidence-custody work have elapsed since R-1. BL-0
therefore characterizes an aged, communications-enabled idle bootloader. It
cannot establish what the bootloader emitted at or immediately after reset
release: that transient passed while the UART was closed. This limitation
does not weaken the intended persistent startup design. On every cold boot,
the MCU starts long before Linux can run the future owner startup unit, so
that unit will also enable communications into an already-idle bootloader.
The unobserved release transient is relevant only to the separately gated
R-0/R-1 path.

BL-0 also determines whether the unchanged reviewed Ping helper remains
usable:

| BL-0 result | Consequence |
|---|---|
| zero bytes | bootloader silence established for 180 seconds; the existing Ping helper's quiet-input precondition remains appropriate |
| any bytes | stop; the existing Ping helper is expected to refuse transmission, and no Ping is authorized until the traffic is interpreted and the pre-transmit design is reviewed |

BL-0 does not itself authorize Ping in either outcome.

## Exact Existing Sources

No new executable source is introduced.

### Read-Only PCAL Reader

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py
```

Each reader invocation performs only two combined I2C read transactions:

- selector `0x02`, then two Output-register bytes; and
- selector `0x06`, then two Configuration-register bytes.

The selector messages are one byte each. No two-byte `[register,data]`
message can be constructed, so no PCAL register-data write exists.

### Fixed Receive-Only A-0 Helper

```text
1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py

f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py

5aea4001374f8ec0bd77dac9405b551c76d72a0fb7c422ccf87578814ccebd7d
  tests/test_capture_pod3_frozen_application_passive.py

0ac0c3927c421460731499cf8b8bb9ef99e4fa5a41c898940c1058f63e063b90
  tests/test_check_pod3_frozen_application_passive.py
```

The capture helper:

- opens literal `/dev/ttymxc2`
  `O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC`;
- rechecks the descriptor with `F_GETFL`;
- contains no `os.write`, transmit ioctl, subprocess, frame, opcode, or
  builder;
- fixes the duration at `180.0` seconds and cap at 1 MiB;
- accepts no runtime argument;
- restores termios byte-for-byte and closes before emitting evidence; and
- writes raw bytes only to stdout for laptop-side custody.

The checker mechanically accepts an empty raw file as:

```text
A0_PROTOCOL_OUTCOME=negative-no-bytes
```

## Empty-File Rules

Zero-byte files are expected evidence, not absent evidence.

The procedure must:

- require each expected evidence path to exist as a regular file even when
  its size is zero;
- hash a zero-byte raw file as the known empty-string SHA-256
  `e3b0c442...b855`;
- accept zero-byte `.stderr` files as successful clean-output artifacts;
- treat GNU `stat` descriptions `regular file` and `regular empty file` as
  the same regular-file class; and
- compare numeric UID/GID using `stat -c %u:%g`, not the name-producing GNU
  `find -printf %u:%g`.

No verifier may reinterpret an unmatched type, ownership, or size condition.
It must stop before any later gate.

## Preconditions

Immediately before BL-0:

1. `POD3BACKUP` and every unrelated removable evidence device are detached.
2. The Pod remains on the accepted hardened eMMC slot-A boot.
3. Hydraulics remain connected; the deliberately drained loop remains
   unprimed and not pressure-tested.
4. Physical baseline remains approximately `5 W`, PSU green, all four
   control-board indicators steady (main blue, main green, and two small
   green), both fans off, no pump/water movement, and no leak, heat, smell,
   clicking, or other abnormality. The immediate post-R-1 two-light state
   later settled to this historically repeated aged-idle bootloader pattern;
   see
   `notes/pod3-bl0-aged-idle-led-baseline-refinement-20260728.md`.
5. Strict saved-host-key SSH and passwordless root pass.
6. Frank, DAC, Capybara, Defibrillator, and vendor update/cloud paths remain
   masked with no forbidden owner of `/dev/ttymxc2` or `/dev/i2c-1`.
7. All seven exact source/test hashes above match, the repository manifest
   verifies, and the worktree has no source/test drift.
8. A new protected laptop directory is created mode `0700`, with each
   evidence-producing shell setting its own `umask 077`.

Any failed precondition stops before I2C or UART access. R-1 must not be
repeated or repaired automatically.

## Exact Composite Sequence

After the preconditions pass:

1. Record boot ID, uptime, the complete IMX-UART driver snapshot, masked-unit
   state, and prohibited-owner scan.
2. Stream the exact PCAL reader once.
3. Run its unchanged laptop checker.
4. Require:

   ```text
   raw state: fd 7f fd 77
   register-data write bytes: 0
   Port-1 register-data write bytes: 0
   ```

5. Record the exact Frozen UART counter line immediately before capture.
6. Mark the one BL-0/A-0 invocation as started.
7. Stream the exact A-0 helper once. Raw stdout and metadata stderr land only
   in the protected laptop directory.
8. Run the unchanged A-0 laptop checker. A zero-byte raw file with checker
   exit `0` is a valid result.
9. Record the exact Frozen UART counter line immediately afterward.
10. Stream the exact PCAL reader a second time and run its unchanged checker.
11. Require the post-state raw bytes to equal exactly `fd 7f fd 77` and to
    match the pre-state byte-for-byte.
12. Record boot ID, uptime, complete IMX-UART snapshot, masked-unit state,
    and owner scan again.
13. Require:
    - boot ID unchanged;
    - uptime monotonic;
    - UART TX counter unchanged;
    - no new framing, parity, break, or overrun count;
    - `rx_delta >= A0_BYTES`; and
    - explicit reporting of `rx_delta - A0_BYTES` as bracket excess.
14. Hash every evidence file, record exact modes/ownership/counts, and stop.

The post-state reader should still be attempted after a mechanically valid
nonzero, malformed, interrupted, or checker-negative capture if the Pod
remains reachable. It is read-only and completes the bracket; it confers no
permission to continue.

## Pre-Committed Interpretation

### Expected Zero-Byte Result

Require jointly:

```text
A0_STATUS=success
A0_STOP_REASON=timeout
A0_BYTES=0
A0_PROTOCOL_OUTCOME=negative-no-bytes
UART tx delta=0
UART rx delta=0
PCAL before=after=fd7ffd77
boot ID unchanged
```

This confirms that the aged, communications-enabled idle bootloader emitted
no unsolicited byte across the full fixed window. It supports later use of
the existing reviewed Ping helper but does not authorize it.

### Any Nonzero Byte

Preserve the raw file even if the application-oriented checker rejects its
shape. Record the counter reconciliation and inspect bytes offline. Do not
run Ping: its quiet-input gate is now a known mismatch for the observed
state.

### Other Failure

Any PCAL mismatch, boot change, TX increment, UART error increment, owner
conflict, cleanup failure, counter contradiction, or physical anomaly is a
stop-and-review result. Do not rewrite PCAL, reset Frozen, retry the capture,
Ping, or jump.

## Physical Boundary

BL-0 has no transmit path and should produce no physical change. During the
three-minute capture, the owner watches:

- wattage;
- PSU and all control-board LEDs;
- both fans;
- pump/water movement;
- leaks, heat, smell, clicking, and other abnormality.

The current four-indicator pattern is expected to remain steady. The main
blue bootloader-candidate LED and the delayed small-green indicators remain
non-gating because their exact drivers and timing semantics are unresolved.
Any isolated LED change is preserved and reviewed before Ping; it is not
silently discarded or treated as protocol proof.

Any rise above the established approximately `20 W` hazard threshold, pump
or water movement, unexpected fan acceleration, leak, heat, smoke, smell, or
clicking requires immediate smart-plug power removal. Filesystem recovery is
preferable to hesitation during a physical hazard.

## Result And Custody Gates

BL-0 requires:

```text
fresh physical report
-> separate explicit BL-0 authorization
-> exactly one bracketed receive-only run
-> fresh physical result
-> independent result review
-> protected evidence custody
```

Only then may a later fresh physical report and separate Ping authorization
be considered.

## Review Questions

1. Does BL-0 reuse only unchanged, previously reviewed read-only sources?
2. Do both exact PCAL state gates prove that communications remained enabled
   without writing register data?
3. Does the fixed A-0 helper remain structurally incapable of UART
   transmission in bootloader state?
4. Are legitimate zero-byte raw/stderr files handled without weakening
   fail-closed type, size, hash, or ownership checks?
5. Do boot identity, PCAL equality, TX invariance, RX accounting, and UART
   error counters form a sufficient bracket?
6. Is zero bytes correctly connected to continued suitability of the
   existing Ping quiet gate without carrying Ping authorization?
7. Does any nonzero byte correctly block the existing Ping helper pending
   offline interpretation and design review?
8. Is any blocking correction required before a fresh physical report and
   separately authorized BL-0 run?

Nothing in this packet authorizes I2C/UART access, BL-0, Ping, firmware
transition, reset, power change, prime, pump, target, TEC, service start, or
Home Assistant control.
