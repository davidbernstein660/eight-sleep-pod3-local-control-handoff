# Session Pause Status - Updated 2026-07-22

This repository preserves the sanitized state after the first powered J10
characterization. For a fresh agent or Linux session, read `START_HERE.md`
first.

## GitHub Remote

- Repository: `davidbernstein660/eight-sleep-pod3-local-control-handoff`
- URL: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
- Visibility: private
- Default branch: `main`
- Fresh sessions must authenticate before cloning.

## Physical Pause State

- Pod is powered off. No serial capture process needs to be resumed.
- Original Eight Sleep SD card remains physically stored and untouched.
- Prepared 64 GB recovery clone remains the only working SD.
- Pod eMMC is still stock, un-imaged, and unmodified.
- STM32 firmware is untouched.
- Modified recovery SD has not been button-booted.
- The TC2050 fixture is fitted. At the pause, its last characterized signal was
  breakout terminal 5/B1; the Pod is off and no further powered J10 sweep is
  recommended.
- CP2102N tests were receive-only. `TXD`, `3V`, and `5V` must remain unwired.

## New Hardware Findings

- A loose SD card in the control-board slot caused the observed no-boot state:
  repeated clicking, stable `12.10 V`, and no normal board LED. Reseating it
  restored the normal LED sequence and stopped the clicking.
- The TC2050-IDC and ST-HDR-2-5-FT fit and all ten contact paths are continuity-
  mapped. A4 maps to terminal 9 and is confirmed ground.
- The nominal 5.1 kOhm receive-only series resistor measured `5.07 kOhm`.
- Terminal 3/B3 carries valid Linux-to-Frozen-MCU command frames at
  `38400 8N1`. CRCs validate and `0x40` frames match set-target-temperature
  commands for both sides.
- Terminal 5/B1 carries the Frozen-to-Linux return direction at 38400. The
  1394-byte capture contains 52 valid frames and no invalid or partial frames.
- The exact local DTB routes logical `ttymxc3` through i.MX8 UART4; Variscite's
  datasheet maps UART4 RX/TX to SoM pins 83/85. Their carrier-board breakout is
  physically unresolved, and J10 is not the Linux recovery console.

Full sanitized evidence and the test matrix are in
`notes/hardware-bringup-and-j10-findings-20260722.md`.

## Prepared Clone Summary

Partition A changes already written to the working clone:

- `factory-reset.service` masked and its multi-user wants link removed.
- `pod3-recovery-backup.service` installed and enabled.
- `disable-serialgetty.service` masked and its sysinit wants link removed.
- `serial-getty@ttymxc3.service` enabled with recovery-only root autologin.

Clone identity:

```text
CLONE_TOKEN_20260701T084019Z_2a1b2995
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
```

## Durable And Regenerable State

Durable:

- Original SD: physical golden master.
- Modified clone: sentinel plus partition-A recovery changes.
- This private GitHub repository: sanitized docs and scripts.
- Prepared `POD3BACKUP` USB: ext4 label plus marker, and an offline sanitized
  handoff copy from the earlier checkpoint.
- Raw J10 captures plus the exact DTB/DTS are preserved on `POD3BACKUP` under
  `evidence/j10-20260722/`; its `SHA256SUMS` verification passes.

Regenerable and intentionally not committed:

- Full SD forensics report via `scripts/inspect_pod3_clone.sh`.
- Raw J10 captures and board photographs.
- GitHub CLI credentials via `gh auth login`.

## Next Step

Prepare a dry-run-first isolated-Wi-Fi SSH modifier for the recovery SD and have
it independently reviewed before execution. Do not probe the remaining low-idle
J10 contacts merely to search for a conventional UART console.

A physical-console path is still possible if an unpowered continuity trace from
SoM pins 83/85 identifies an accessible carrier pad. Do not infer or power-probe
that route.

The recovery boot remains blocked until one root-capable post-backup access path
is proven:

- an unpowered-traced UART4 route from SoM pins 83/85;
  or
- an independently reviewed isolated-Wi-Fi SSH modifier.

After that gate closes, follow `NEXT_PHYSICAL_STEPS.md` to perform the first
recovery boot and read-only eMMC backup.

## Hard Stops

- Do not infer that either side of the 38400 Frozen link is an interactive
  console.
- Do not connect CP2102N TX to J10 terminals 3 or 5; both link endpoints are
  actively driven in normal operation.
- Do not button-boot the modified recovery SD without a proven post-backup root
  access path and the prepared `POD3BACKUP` drive.
- Do not mount eMMC read-write until the stock backup completes and all hashes
  verify.
