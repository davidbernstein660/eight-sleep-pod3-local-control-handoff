# Claude Review — Pre-T-1c Live GO — 2026-07-28

## Disposition

**GO, WITH THREE NON-BLOCKING PROCEDURE ADDITIONS. NOTHING AUTHORIZED BY
THE REVIEW.**

The independent reviewer rechecked repository and live-evidence
prerequisites immediately before the first attended T-1c firmware
transition.

## Independently Reverified

- repository HEAD was `11c6ba3`;
- worktree was clean;
- the handoff manifest had zero failures;
- all four transition source/test hashes remained byte-identical to the
  previously passed independent-review set;
- the returned Pong CRC independently recomputed as:

  ```text
  crc_hqx(81 00 42, 0x1d0f) = 0x75e0
  frame = 7e 03 81 00 42 75 e0
  ```

- the cold sequence reproduced the pre-committed model:

  ```text
  cold C-0:       ff 7f ff 77
  C-1 final:      fd 7f fd 77
  C-3 before:     fd 7f fd 77
  C-3 Pong mode:  bootloader
  C-3 after:      fd 7f fd 77
  ```

- the hydraulic path was reconnected and filled;
- the unpowered gravity leak check passed; and
- the loop was honestly recorded as not yet pressure-tested or primed.

The reviewer concluded that the full causal model had now been validated
from cold boot through bidirectional Frozen bootloader communication.

## Required Procedure Additions

### Numeric Power Tripwire

The observed pre-transition baseline is now approximately `6 W`. A displayed
reading at or above `20 W` during T-1c is pre-declared an immediate
smart-plug cutoff rather than a prompt for interpretation.

This project records one precision boundary beyond the review text:
`20 W` is a conservative unexpected-high-power tripwire, not a measured Pod
3 specification and not proof that every possible pump start must cross it.
Pump sound, water movement, leak, abnormal heat, smell, or smoke remain
independent stop conditions.

### Five-Minute Attended Window

The transition helper captures ten seconds, while retained stock evidence
first showed the low bottom fan near twelve seconds and covers only about
125 seconds of subsequent application behavior. Therefore:

- helper completion is not physical completion;
- the owner remains present for at least five minutes;
- state and power are recorded near 30 seconds, one minute, and five
  minutes; and
- no follow-on command is sent during that observation window.

### Pre-Authorized Hard Stop

The owner is instructed in advance to cut the smart plug immediately on a
tripwire or physical hazard without waiting for another message. The
filesystem trade is accepted because the verified eMMC backup has
two-device custody, both boot slots are hardened, and rootfs recovery is
bounded. Physical safety has priority.

## Minor Tracking Items

- use the filled-loop `6 W` observation as the comparison baseline rather
  than the older empty-loop `5 W` figure; and
- track the two current per-boot settings explicitly:
  P0_1 communications enabled and Wi-Fi power saving disabled.

The review did not authorize T-1c, Pod power changes, UART access, fan
startup, pump operation, or any later command. A fresh physical report,
operator/observer readiness, and explicit T-1c authorization remain
mandatory.

