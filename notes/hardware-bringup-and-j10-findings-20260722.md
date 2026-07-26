# Hardware Bring-Up And J10 Findings - 2026-07-22

This note records the first powered hardware characterization of the user's
Eight Sleep Pod 3 `CONTROL BOARD 230-00030 Rev-10.7-PRD`. Raw photographs and
serial captures remain local and are intentionally not committed.

## Safety And Storage State

- The Pod is powered off at this pause point.
- The original Eight Sleep SD card remains physically stored and untouched.
- The prepared recovery clone has not been booted through the recovery-button
  path.
- Internal eMMC has not been imaged or modified.
- STM32 firmware has not been modified.
- All J10 captures were receive-only. CP2102N `TXD`, `3V`, and `5V` remained
  physically disconnected.

## Power-Up Troubleshooting

An initial power-up produced repeated clicking, a steady green PSU LED, a
steady `12.10 V` at the control-board input, and no normal control-board blue
LED. The following checks were completed on the low-voltage side:

- PSU disconnected from the Pod load: `12.10 V`, stable, no clicking.
- PSU connected to the Pod load: `12.10 V`, stable, repeated clicking.
- Main 12 V and ground lugs had continuity to both board test-point pairs.
- Input fuse `FU3` measured about `0.2 ohm` end to end.
- The 12 V rail did not present a static hard short to ground.

The SD card in the control-board slot was then found mechanically loose. After
it was fully reseated, the normal board LED sequence returned and the repeated
clicking stopped. This is strong local causal evidence for the observed boot
failure, although the exact electrical mechanism was not analyzed.

The unoccupied small white PSU header was not used. It is not part of the main
12 V load connection; its exact function and the exact PSU model remain
unconfirmed. No PSU-primary measurements or modifications were made.

## J10 Fixture And Mapping

The complete passive chain was fitted and verified by continuity:

```text
J10 -> TC2050-IDC -> ST-HDR-2-5-FT -> screw terminal
```

The coordinate system is the component-side view defined in
`notes/j10-physical-access-20260714.md`. The locally verified mapping is:

| J10 coordinate | Breakout terminal | Status |
|---|---:|---|
| B5 | 1 | continuity verified |
| B4 | 2 | continuity verified |
| B3 | 3 | continuity verified |
| B2 | 4 | continuity verified |
| B1 | 5 | continuity verified |
| A1 | 6 | continuity verified |
| A2 | 7 | continuity verified |
| A3 | 8 | continuity verified |
| A4 | 9 | continuity verified; ground |
| A5 | 10 | continuity verified |

Breakout terminal numbers are the primary operational reference. The A/B labels
are a human-defined translation tied to the documented component-side view, so
A4/terminal 9 ground must still be re-confirmed before any future transmit-capable
connection.

Ground at A4/terminal 9 was re-verified through the assembled fixture. The
selected nominal 5.1 kOhm series resistor measured `5.07 kOhm` and was placed
between the candidate breakout terminal and CP2102N RX.

## Receive-Only Capture Results

Each physical terminal move was made with the Pod powered off. Captures began
before normal power-up. No recovery button was held and no bytes were
transmitted to the Pod.

| Terminal | J10 pad | Baud | Observed result |
|---:|---|---:|---|
| 1 | B5 | 115200 | 0 bytes |
| 8 | A3 | 115200 | 841 zero bytes |
| 8 | A3 | 921600 | the same 841 zero bytes |
| 10 | A5 | 115200 | one zero byte |
| 10 | A5 | 921600 | one zero byte |
| 2 | B4 | 115200 | 0 bytes |
| 2 | B4 | 921600 | 0 bytes |
| 3 | B3 | 115200 | structured nonzero data decoded at the wrong rate |
| 3 | B3 | 921600 | 310 zero-valued bytes |
| 3 | B3 | 38400 | clean, repeating framed binary protocol |
| 5 | B1 | 115200 | 3763 bytes with the same three-times-baud alias pattern |
| 5 | B1 | 38400 | 1394 bytes; 52 CRC-valid frames, no invalid or partial frames |

Terminal 8 producing an identical fixed count of null bytes at an 8x baud-rate
change is evidence of a low/static or non-UART interaction, not valid serial
content. It is not assigned a function.

## Corrected Completion Sweep - 2026-07-25

The original missing-terminal gap was closed under the calibrated procedure in
`notes/j10-powered-receive-sweep-procedure-20260725.md`. Full results are in
`notes/j10-corrected-receive-sweep-results-20260725.md`.

Controls:

- direct CP2102N loopback passed 1024/1024 bytes at 38400, 115200, and 921600;
- the assembled terminal-5 positive control captured 6,405 bytes containing
  215 CRC-valid Frozen frames, zero invalid candidates or noise bytes, and zero
  trailing bytes; and
- each 180-second Pod capture preserved JSON metadata with
  `transmitted_bytes: 0`.

Corrected candidate results:

| Terminal | J10 pad | Baud | Result |
|---:|---|---:|---|
| 1 | B5 | 115200 | 0 bytes |
| 2 | B4 | 115200 | 0 bytes |
| 4 | B2 | 115200 | one isolated `0x00` |
| 6 | A1 | 115200 | 0 bytes |
| 7 | A2 | 115200 | 0 bytes |
| 8 | A3 | 115200 | 841 `0x00` bytes; exact historical reproduction |
| 10 | A5 | 115200 | one isolated `0x00`; exact historical reproduction |

No unresolved J10 contact produced a credible 115200-baud U-Boot or Linux
console stream. The completed sweep therefore excludes J10 as the accessible
normal-boot UART4/`ttymxc3` console under the tested conditions. It does not
assign the inactive/debug contacts or identify a J10 programming protocol.

## Confirmed 38400-Baud Frozen Link

Terminal 3 produced valid frames at `38400 8N1`. Representative bytes:

```text
7e 01 01 dc bd
7e 01 01 dc bd
7e 05 40 00 00 0a 8c 5f 69
7e 05 40 01 00 0a 8c 29 dd
```

CRC-CCITT checks were independently reproduced with polynomial behavior
equivalent to `binascii.crc_hqx(payload, 0x1d0f)`:

```text
01             -> dcbd
40 00 00 0a 8c -> 5f69
40 01 00 0a 8c -> 29dd
```

The `0x40` payloads match the documented Pod `SetTargetTemperature` command
shape for sides 0 and 1, with a disabled flag and a `2700` centidegree-Celsius
target. Therefore terminal 3 is locally confirmed as a command-direction line
carrying Linux-to-Frozen-MCU protocol traffic at 38400 baud. It is not the
Linux console.

This observation does not yet prove whether the corresponding Linux device is
`/dev/ttymxc0` or `/dev/ttymxc2`, and it does not identify the return wire.
OpenSleep independently corroborates the Frozen MCU part, function, and
38400-baud link, but its current background document contradicts itself about
the two device-node assignments. It therefore does not close this local
evidence gap.

Terminal 5 supplies that return direction. Its valid frames include binary
status opcodes and CRC-protected firmware diagnostics such as:

```text
FW: pump[left] off @ 0.002495V 0.000000A
FW: pump[right] off @ 0.002499V 0.000000A
FW: [top-fan] 0.00 @ 0 rpm
FW: [bottom-fan] 0.20 @ 312 rpm
FW: [solenoid] solenoid_current @ 0.000862A
```

The same capture includes `0xc0` response-shaped payloads for sides 0 and 1
with target `0x0a8c`, matching the commands observed on terminal 3. Parsing the
entire capture as `0x7e`, length, payload, and two-byte CRC produced 52 valid
frames with zero invalid candidates and zero trailing partial frames.

The retained local evidence hashes are:

```text
524d2803439f63d64e98d3a3c9c4eed16bcf3d7f80c857050870a3f68db14b71  pod3-j10-terminal3-38400-live-20260722.log
eb08742a528080e95807e3ed28ce671823ba86b75bae5070860f8deb9cc3add9  pod3-j10-terminal5-38400-live-20260722.log
```

Raw captures remain outside Git.

## Recovery Console Route From The Local DTB

The exact DTB extracted from this unit's recovery rootfs has SHA-256:

```text
1db8e4cc7f7a01eeda9da236b533535b4c1d5964a27501d017122e0e078533ad  imx8mm-var-som-symphony-eight.dtb
```

Decompilation establishes:

- Model: `Variscite VAR-SOM-MX8M-MINI on EightSleep New-Rat 0.8`.
- `serial3` and `/chosen/stdout-path` both select i.MX8 UART4 at
  `serial@30a60000`, which Linux names `ttymxc3`.
- Its pinctrl group uses native `UART4_RXD` and `UART4_TXD` pads.

The upstream Linux i.MX8MM pin-function header identifies the two mux entries
as `MX8MM_IOMUXC_UART4_RXD_UART4_DCE_RX` and
`MX8MM_IOMUXC_UART4_TXD_UART4_DCE_TX`. Variscite's VAR-SOM-MX8M-MINI
datasheet maps those debug-UART signals to SoM connector pins 83 and 85.

Primary references:

- <https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/freescale/imx8mm-pinfunc.h>
- <https://variscite.com/wp-content/uploads/2020/01/VAR-SOM-MX8M-MINI_Datasheet.pdf>

This proves the logical and SoM-level console route, but not where Eight Sleep's
custom carrier exposes pins 83 and 85. No local evidence connects them to J10.

## Current Conclusions

Confirmed locally:

- The TC2050 fixture fits and all ten paths are continuity-mapped.
- A4/terminal 9 is ground.
- Terminal 3/B3 carries Linux-to-Frozen command traffic at 38400 baud.
- Terminal 5/B1 carries the CRC-valid Frozen-to-Linux return traffic at 38400.
- Every unresolved J10 contact has now been captured under a calibrated,
  protected, receive-only procedure, with no credible 115200 console output.
- Normal board power/boot behavior is restored after reseating the loose SD.

Still unresolved:

- The custom-carrier location of SoM UART4 pins 83/85 for logical recovery
  console `ttymxc3` at 115200 baud.
- The Sensor UART mapping and the Linux device node used by the Frozen link.
- Functions of the remaining J10 contacts.

## Recommended Next Step

The incomplete 2026-07-22 recommendation was superseded by the completed
2026-07-25 calibrated sweep. No credible J10 console TX was found.

The 2026-07-26 sequencing update makes the current next step the independently
reviewed backup-first clone refresh and backup-only recovery boot in
`notes/backup-first-recovery-procedure-review-20260726.md`. Choose the later
root/network path after inspecting the verified eMMC image. Physical UART4
tracing is deferred unless suitable fine probes and a deterministic SoM
pin-numbering procedure become available.

The ten-contact `J7` later photographed on the removable Variscite SoM is not
that UART route. Official Variscite documentation identifies it as processor
JTAG and reset. See
`notes/j7-variscite-jtag-identification-20260726.md`.

Do not connect CP2102N TX to terminal 3 or 5. Doing so would contend with one of
the actively driven Linux/Frozen endpoints. Interactive root access remains a
later gate before eMMC modification, but it is no longer required for the
persistent-status, read-only backup milestone.
