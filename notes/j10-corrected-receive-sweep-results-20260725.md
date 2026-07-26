# J10 Corrected Receive-Only Sweep Results - 2026-07-25

## Disposition

The calibrated, protected, receive-only sweep in
`notes/j10-powered-receive-sweep-procedure-20260725.md` is complete.

No J10 contact produced credible 115200-baud U-Boot or Linux console output
during an ordinary power-up. The earlier missing-terminal gap is therefore
closed. This result does not assign every J10 contact, identify inactive SWD,
reset, boot-mode, supply, or UART-input signals, or authorize transmission on
any J10 contact.

The practical conclusion is:

> J10 is not the accessible i.MX8 UART4/`ttymxc3` console on this board under
> the tested normal-boot conditions. It should not be used as the recovery
> Linux firmware-upload path.

Later recovery-boot evidence records:

```text
console=ttymxc3,115200 root=/dev/mmcblk1p1 rootwait rw cma=640M@1376M
```

There is no `quiet`, `silent`, or `console=null` token. This confirms that
recovery Linux enables its logical `ttymxc3` console at 115200. It does not
identify that UART's carrier-board pads or prove an ordinary eMMC boot uses
identical arguments. The J10 sweep and the recovery boot were different boot
paths, so this evidence strengthens the conclusion that J10 is not the known
recovery-console breakout without overclaiming that normal-boot console
suppression has been disproved.

J10's location beside U19, the `STM32F030CCT6`, plus the confirmed 38400-baud
Frozen protocol pair still make an STM32 factory/debug/test role a strong
hypothesis. The exact SWD/reset/boot/supply assignments remain unproven.

## Safe End State

At the end of the sweep:

- normal Pod power was disconnected and every Pod LED was dark;
- CP2102N USB was disconnected;
- the resistor-protected signal ferrule remained on Schmalz terminal 8;
- direct ground remained on Schmalz terminal 9;
- no recovery, BOOT, RESET, or SD button had been pressed;
- the modified recovery clone had not been button-booted;
- eMMC and STM32 firmware remained untouched; and
- no serial transmit connection had been made to the Pod.

## Acquisition Controls

The negative results are meaningful because all of these controls passed in the
same live session:

1. The CP2102N enumerated at stable USB serial
   `9a8fba3082f4ef11b46ebb1b6d9880ab`.
2. ModemManager was runtime-masked and no other process owned the serial port.
3. With the Pod fixture isolated, direct CP2102N TXD-to-RXD loopback returned
   exactly 1024 of 1024 bytes at each of 38400, 115200, and 921600 8N1, with
   matching transmit and receive SHA-256 values.
4. The assembled Pod-to-TC2050-to-breakout-to-resistor-to-CP2102N path passed
   an end-to-end positive control on terminal 5 at 38400.
5. That terminal-5 capture contained 6,405 bytes. Parsing the entire file as
   `0x7e`, length, payload, and two-byte CRC yielded 215 valid Frozen frames,
   zero invalid candidates or noise bytes, and zero trailing bytes.
6. Every Pod capture used `scripts/capture_uart_rx.py`, whose metadata records
   `transmitted_bytes: 0`.
7. Every candidate capture lasted at least 180 seconds and began before the
   owner applied ordinary Pod power without pressing a button.

## Corrected Capture Matrix

The component-side J10 coordinates use the previously verified translation:
B5/B4/B3/B2/B1 map to terminals 1/2/3/4/5, and A1/A2/A3/A4/A5 map to
terminals 6/7/8/9/10.

| Terminal | J10 pad | Test | Result | Evidence-based interpretation |
|---:|---|---|---|---|
| 1 | B5 | 115200, 180.027 s | 0 bytes | No driven 115200 console stream observed. |
| 2 | B4 | 115200, 180.033 s | 0 bytes | No driven 115200 console stream observed. |
| 3 | B3 | retained 38400 evidence | CRC-valid framed traffic | Linux-to-Frozen command direction; not repeated because already positive and audited. |
| 4 | B2 | 115200, 180.052 s | one `0x00` at 7.426 s | Isolated power-up event; no serial stream. |
| 5 | B1 | 38400, 180.032 s | 6,405 bytes; 215/215 CRC-valid frames | Frozen-to-Linux response/diagnostic direction and end-to-end positive control. |
| 6 | A1 | 115200, 180.033 s | 0 bytes | No driven 115200 console stream observed. |
| 7 | A2 | 115200, 180.019 s | 0 bytes | No driven 115200 console stream observed. |
| 8 | A3 | 115200, 180.024 s | 841 bytes, all `0x00` | Repeatable non-console power-sequence/static-level artifact; exact electrical function unassigned. |
| 9 | A4 | passive continuity | ground | Confirmed board and CP2102N common ground; never swept as a signal. |
| 10 | A5 | 115200, 180.030 s | one `0x00` at 22.872 s | Isolated power-up event; no serial stream. |

The first terminal-7 attempt was interrupted before a controlled power event.
It created only an empty raw placeholder and no metadata. It is excluded. The
`retry1` raw file and its completed metadata are the valid terminal-7 result.

## Terminal 8 Reproduction

The corrected terminal-8 capture arrived in five host reads:

| Arrival after capture start | Bytes | Cumulative |
|---:|---:|---:|
| 7.224743 s | 256 | 256 |
| 7.324942 s | 135 | 391 |
| 19.862591 s | 256 | 647 |
| 19.962831 s | 135 | 782 |
| 24.375906 s | 59 | 841 |

Every byte was `0x00`. All three retained terminal-8 files are byte-for-byte
identical:

```text
cd4f7ce084b9ed515a9e2696ed9dabd417a799f210c3d3e96769c6af483a4982  old 115200 capture
cd4f7ce084b9ed515a9e2696ed9dabd417a799f210c3d3e96769c6af483a4982  old 921600 capture
cd4f7ce084b9ed515a9e2696ed9dabd417a799f210c3d3e96769c6af483a4982  corrected 115200 capture
```

Because each file consists only of 841 identical zero bytes, the matching
SHA-256 values add no information beyond matching size and content; they do
not establish matching arrival timing. The reproduced count at two decoder
rates, the corrected run's recorded host-read timing, and the independently
measured 6.7-ohm unpowered resistance to ground are the useful evidence.
Together they strongly exclude an ordinary UART TX and suggest a
low-impedance, rail-related, static-level, power-sequencing, or adapter-driver
effect. They do not distinguish those mechanisms, so terminal 8 is not
assigned an exact function.

Terminal 10 likewise reproduced the same one-byte `0x00` file at both old baud
settings and in the corrected run:

```text
6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d
```

Terminal 4 produced that same one-byte content, but at a different observed
arrival time. Neither contact produced a serial stream.

## Raw Evidence

The new raw files and JSON metadata are intentionally outside Git at:

```text
POD3BACKUP/evidence/j10-20260725-corrected/
```

The retained historical files remain at:

```text
POD3BACKUP/evidence/j10-20260722/
```

The corrected evidence directory contains the adapter loopback result, the
terminal-5 positive control, one valid capture for every unresolved console
candidate, and a generated `SHA256SUMS`. Raw evidence is not committed because
the handoff repository contains only sanitized notes and scripts.

## What This Does And Does Not Establish

Established with high confidence:

- the complete passive fixture mapping and terminal-9 ground;
- a byte-transparent host/adapter receive path in this live session;
- terminal 3/B3 and terminal 5/B1 are the two active directions of the
  38400-baud Frozen protocol;
- terminals 1, 2, 4, 6, 7, 8, and 10 do not expose a credible 115200-baud
  normal-boot console transmit stream; and
- no currently observed J10 contact is an admissible physical route to the
  logical i.MX8 UART4/`ttymxc3` console.

Not established:

- the exact function of terminals 1, 2, 4, 6, 7, 8, and 10;
- SWDIO, SWCLK, NRST, BOOT0, or target-supply assignments;
- the physical carrier location of SoM UART4 pins 83/85;
- an interactive J10 receive path;
- a J10 firmware-upload protocol; or
- the Linux device-node assignment of the Frozen link.

The current OpenSleep background document cannot settle the last item because
its subsystem section assigns Frozen to `/dev/ttymxc0` while its services
section assigns Frozen to `/dev/ttymxc2`.

## Decision And Next Gate

Do not connect CP2102N TXD to J10. In particular, terminals 3 and 5 are actively
driven endpoints and must not be used for injection.

The uncertain photo-based footprint probing has already been stopped, and the
available alligator-clip meter leads are unsuitable for safe SoM/contact
tracing. Without suitable fine probes and an exact mechanical pin-numbering
procedure, more physical-console work would be guesswork.

Sequencing update on 2026-07-26: the separately reviewed backup-only recovery
boot completed and its eMMC image verified. See
`notes/oncard-emmc-backup-result-20260726.md`. Preserve a second verified copy,
then inspect the image read-only before choosing between normal-network reuse
with offline owner-key injection, recovery Wi-Fi, or another root path.

No Wi-Fi, SSH, recovery-SD, or eMMC change was made during this sweep.

The later J7 identification and public-board comparison are recorded in
`notes/j7-variscite-jtag-identification-20260726.md`. The photographed
ten-contact J7 on the removable Variscite SoM is processor JTAG, not UART and
not the 14-contact Free Sleep console footprint.
