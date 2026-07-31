# J10 Powered Receive-Only Sweep - Corrected Procedure - 2026-07-25

## Purpose And Status

This procedure corrects the incomplete 2026-07-22 sweep. Its immediate
objective is narrow:

> Determine whether any unresolved J10 contact carries the 115200-baud
> `ttymxc3` boot-console transmit stream, while preserving enough evidence to
> treat a silent result meaningfully.

**Completed 2026-07-25.** All calibration, positive-control, and candidate
capture stages ran successfully. No candidate produced credible 115200-baud
U-Boot or Linux console output. The complete results and next-path decision are
in `notes/j10-corrected-receive-sweep-results-20260725.md`.

This document remains the executed procedure and does not authorize repeating
the sweep or connecting CP2102N `TXD`, `3V`, `5V`, `CTS`, or `RTS` to the Pod.

The sweep can discover a driven asynchronous serial output. It cannot by itself
identify SWD, reset, boot-mode, supply, or inactive UART-input contacts. It also
cannot prove that a discovered UART implements a firmware-upload protocol.

## Correction To The Earlier Conclusion

The previous evidence establishes only:

- terminal 9 is J10 ground;
- terminal 3 carries Linux-to-Frozen traffic at 38400 8N1; and
- terminal 5 carries Frozen-to-Linux traffic at 38400 8N1.

It does **not** establish that the complete J10 connector lacks a Linux console:

- terminals 4, 6, and 7 were never captured;
- the prior run used normal boot without the recovery button;
- the retained directory has no capture script, serial-port metadata, or event
  timeline; and
- silent captures were not preceded by an independently preserved loopback
  calibration in that live session.

The photograph-based STM32 factory/debug-header interpretation remains a useful
hypothesis, not authority to close the powered sweep.

## Evidence Audit Completed In The Current Live Session

Read-only checks on 2026-07-25 established:

- `POD3BACKUP` is `/dev/sdb1`, ext4, label `POD3BACKUP`, UUID
  `426feb3a-3556-4579-875c-9604ca35f604`;
- marker `POD3_BACKUP_TARGET_OK` is present;
- every file in `evidence/j10-20260722/SHA256SUMS` verifies;
- there are no retained captures for terminals 4, 6, or 7;
- the Adafruit adapter enumerates as Silicon Labs USB serial
  `9a8fba3082f4ef11b46ebb1b6d9880ab` at the stable path
  `/dev/serial/by-id/usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_9a8fba3082f4ef11b46ebb1b6d9880ab-if00-port0`;
- Ubuntu ModemManager identified the adapter as a modem candidate, so
  `ModemManager.service` was runtime-masked for this live session; and
- new evidence will be stored separately under
  `POD3BACKUP/evidence/j10-20260725-corrected/`.

No old evidence file was changed.

## New Unpowered Resistance Baseline

All values below are raw owner-reported readings with terminal 9 as board
ground:

| Terminal | Resistance to ground |
|---:|---:|
| 1 | 2.681 kOhm |
| 2 | OL |
| 3 | autorange, then 14.82 kOhm |
| 4 | OL |
| 5 | 39.4 kOhm |
| 6 | OL |
| 7 | OL |
| 8 | autorange, then 6.7 Ohm |
| 9 | 0.4 Ohm, improving to 0.0 Ohm with firm TC2050 seating |
| 10 | autorange, then 14.9 kOhm |

Residual voltage from the unpowered 12 V input to ground was `0.0 V`; meter
lead resistance was `0.0 Ohm`.

These are a passive fingerprint, not signal assignments. Terminal 8 is kept
last in any powered sweep because its low unpowered resistance plus earlier
high powered voltage make a supply-related function plausible.

## Electrical Boundary

Official Adafruit documentation describes the CP2102N Friend UART pins as
3.3 V logic and 5 V compliant. The connection used here is more restrictive:

```text
Pod J10 selected contact
  -> TC2050-IDC
  -> Schmalz selected screw terminal
  -> measured 5.07 kOhm series resistor
  -> CP2102N RXD

Pod J10 terminal 9 / confirmed ground
  -> TC2050-IDC
  -> Schmalz terminal 9
  -> CP2102N GND
```

Throughout a Pod capture:

- CP2102N `TXD` is physically empty;
- CP2102N `3V` and `5V` are physically empty;
- CP2102N `CTS` and `RTS` are physically empty;
- no wire is moved while either the Pod or CP2102N is powered;
- only one J10 signal contact is connected to RXD;
- the series resistor remains in the signal path, never the ground path; and
- the TC2050 is seated firmly enough that terminal 9 continuity is repeatable.

The capture program is `scripts/capture_uart_rx.py`. It contains no serial-port
write call and records `transmitted_bytes: 0` in its metadata. Its filesystem
writes are only the raw evidence and JSON metadata files.

## Gate A - Isolated CP2102N Loopback

This gate happens with the Pod fixture electrically isolated.

Required physical state:

- Pod PSU disconnected and all Pod LEDs dark;
- both project jumper ends removed from the CP2102N header;
- CP2102N `3V`, `5V`, `GND`, `CTS`, and `RTS` not connected to the Pod or
  another circuit; and
- a separate, known-good jumper directly connects CP2102N `TXD` to `RXD`.

Only after the owner confirms that state, run:

```bash
sudo scripts/calibrate_cp2102n_loopback.py \
  --device /dev/serial/by-id/usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_9a8fba3082f4ef11b46ebb1b6d9880ab-if00-port0 \
  --output /mnt/pod3backup/evidence/j10-20260725-corrected/cp2102n-loopback.json \
  --fixture-isolated-and-txd-rxd-looped
```

The gate passes only if byte-for-byte tests pass at 38400, 115200, and 921600
8N1. Remove the loopback and unplug CP2102N USB before restoring the project
jumpers.

## Gate B - End-To-End Positive Control

The known terminal-5 Frozen output is used once as an end-to-end control. This
repeat is not intended to rediscover its function; it tests the new live
workstation, USB adapter, RXD resistor lead, TC2050 seating, and capture
software together.

With both devices unpowered:

1. Connect the direct ground jumper between CP2102N `GND` and Schmalz terminal
   9.
2. Connect the resistor-protected signal jumper between CP2102N `RXD` and
   Schmalz terminal 5.
3. Confirm `TXD`, `3V`, `5V`, `CTS`, and `RTS` remain empty.
4. Firmly seat the TC2050.
5. Plug the CP2102N into the laptop while the Pod remains off.
6. Start a 180-second 38400 8N1 receive-only capture.
7. Apply normal Pod power without pressing or holding any button.
8. Do not touch the fixture during capture.
9. After `CAPTURE_DONE`, disconnect normal Pod power.
10. Wait until all Pod LEDs are dark, then unplug CP2102N USB.

The gate passes only if the capture contains valid Frozen frames consistent
with the retained terminal-5 evidence. Stop rather than sweep unknown terminals
if this positive control fails.

## Gate C - 115200 Normal-Boot Console Sweep

Normal boot is deliberate for connector discovery. The retained U-Boot
environment and exact DTB select the serial console at 115200, so a physical
console TX route should emit during an ordinary boot. The recovery button is
not required to establish that physical transmit path.

Do **not** use the recovery button during this gate. Button-triggered SD boot is
a separate, higher-consequence operation: if the modified clone is wrong, the
stock factory-reset service can overwrite eMMC; if it is correct, its recovery
oneshot starts a full eMMC backup that must not be interrupted.

Sweep order:

1. terminal 4;
2. terminal 6;
3. terminal 7;
4. terminal 1;
5. terminal 2;
6. terminal 10; and
7. terminal 8 last.

Terminals 4, 6, and 7 are first because they are the missing historical
measurements. Terminals 1, 2, 10, and 8 are then repeated under the calibrated
process so the old silent results are not treated as authoritative. Terminals
3 and 5 are not console candidates in this gate because their two 38400
directions are already positively identified. Terminal 9 is ground and is
never connected to RXD.

For every selected terminal:

1. Confirm Pod PSU disconnected and all Pod LEDs dark.
2. Confirm CP2102N USB disconnected.
3. Move only the resistor-protected Schmalz signal ferrule to the selected
   terminal.
4. Leave the direct ground ferrule on terminal 9.
5. Confirm the CP-side ends are still direct ground to `GND` and protected
   signal to `RXD`.
6. Confirm `TXD`, `3V`, `5V`, `CTS`, and `RTS` remain empty.
7. Firmly seat the TC2050 without changing its orientation.
8. Plug the CP2102N into the laptop.
9. The guiding agent verifies the stable USB identity, inactive ModemManager,
   and unused serial device.
10. The guiding agent starts the named 180-second 115200 8N1 capture and waits
    for `CAPTURE_READY`.
11. Only after `CAPTURE_READY`, apply normal Pod power without pressing any
    button and report that power was applied.
12. Do not touch the fixture or laptop USB cable during capture.
13. After `CAPTURE_DONE`, the guiding agent records byte count and hashes.
14. Disconnect normal Pod power.
15. Wait until all Pod LEDs are dark, then unplug CP2102N USB.
16. Do not move to another terminal until the current raw and metadata files
    are synced and reviewed for obvious console output.

Stop immediately on unexpected clicking, abnormal LEDs, heat, odor, a loose
TC2050, a loose ground connection, a capture-process error, an unexpected USB
identity, or evidence that another process opened the serial port.

Also stop the sweep on the first credible 115200-baud U-Boot or Linux output.
Do not transmit a key or command. Preserve and review the raw bytes first.

## Evidence Naming

The positive control uses:

```text
terminal5-normal-38400.raw
terminal5-normal-38400.raw.json
```

Each console candidate uses:

```text
terminalN-normal-115200.raw
terminalN-normal-115200.raw.json
```

Every file is created with exclusive-create semantics and is never
overwritten. After each run, add hashes to a session `SHA256SUMS` only after
the capture and metadata have been reviewed.

## Recovery-Button Gate After A Candidate Is Found

Do not perform this gate merely to complete the normal-boot sweep.

Before the first recovery-button boot:

1. remove the modified clone from the unpowered Pod;
2. identify it by full disk topology, A/B/cage labels, size, and its unique
   clone sentinel;
3. mount all three partitions read-only;
4. verify the factory-reset unit is masked, its wants link is absent, the
   recovery backup unit is enabled, and the `ttymxc3` serial-getty override is
   present;
5. verify `POD3BACKUP` and its marker;
6. cleanly unmount and reinsert the clone; and
7. prepare one reviewed recovery capture on the discovered TX contact.

Only then may a separate instruction specify holding the rear factory-reset
button while applying power. The eMMC backup must be allowed to finish and its
hashes must verify before any transmit experiment or eMMC write.

## Transmission Remains A Separate Gate

A CP2102N can transmit UART. Nothing in this receive-only procedure claims
otherwise. Transmission is deferred because:

- a console TX discovery does not automatically identify the corresponding
  target RX contact;
- terminals 3 and 5 already connect two active endpoints, so injecting there
  would create contention;
- UART voltage and idle state must be confirmed for the chosen RX candidate;
  and
- a shell, bootloader, or firmware-upload protocol must be identified before
  sending bytes.

After a console TX and plausible RX are positively identified, write and review
a separate limited-interaction procedure. Until then, CP2102N `TXD` remains
physically disconnected.

## Execution Result

The 2026-07-25 execution established:

- isolated CP2102N loopback passed byte-for-byte at 38400, 115200, and 921600;
- the terminal-5 positive control produced 6,405 bytes containing 215
  CRC-valid Frozen frames and no invalid or trailing bytes;
- terminals 1, 2, 6, and 7 captured zero bytes;
- terminals 4 and 10 each captured one isolated `0x00`;
- terminal 8 reproduced the historical deterministic 841-`0x00` artifact; and
- no unresolved J10 terminal produced a credible 115200 console stream.

The powered sweep is closed. Do not repeat it merely to reconfirm silence.
Follow `notes/j10-corrected-receive-sweep-results-20260725.md` for evidence
interpretation and the isolated-Wi-Fi SSH next gate.
