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
  breakout terminal 3/B3; re-check all physical wiring before a later power-up.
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
- Terminal 3 is not the Linux recovery console. Logical `ttymxc3` at 115200 and
  the interactive device-RX path remain physically unresolved.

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

Regenerable and intentionally not committed:

- Full SD forensics report via `scripts/inspect_pod3_clone.sh`.
- Raw J10 captures and board photographs.
- GitHub CLI credentials via `gh auth login`.

## Next Step

If physical J10 characterization continues, terminal 5/B1 is the only remaining
untested high-idle candidate from the recorded voltage pass. Start with a
receive-only `115200 8N1` capture using terminal 9 ground and the measured
series resistor. Do not connect CP2102N TX.

The recovery boot remains blocked until one root-capable post-backup access path
is proven:

- a real physical console receive path plus separately verified device-RX path;
  or
- an independently reviewed isolated-Wi-Fi SSH modifier.

After that gate closes, follow `NEXT_PHYSICAL_STEPS.md` to perform the first
recovery boot and read-only eMMC backup.

## Hard Stops

- Do not infer that the 38400 Frozen command line is an interactive console.
- Do not connect CP2102N TX, 3V, or 5V during signal characterization.
- Do not button-boot the modified recovery SD without a proven post-backup root
  access path and the prepared `POD3BACKUP` drive.
- Do not mount eMMC read-write until the stock backup completes and all hashes
  verify.
