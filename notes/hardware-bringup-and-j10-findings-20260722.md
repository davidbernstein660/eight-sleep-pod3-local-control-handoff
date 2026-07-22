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

Terminal 8 producing an identical fixed count of null bytes at an 8x baud-rate
change is evidence of a low/static or non-UART interaction, not valid serial
content. It is not assigned a function.

## Confirmed 38400-Baud Link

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

## Current Conclusions

Confirmed locally:

- The TC2050 fixture fits and all ten paths are continuity-mapped.
- A4/terminal 9 is ground.
- Terminal 3/B3 carries valid Linux-to-Frozen command traffic at 38400 baud.
- Normal board power/boot behavior is restored after reseating the loose SD.

Still unresolved:

- The physical J10 location, if any, of logical recovery console `ttymxc3` at
  115200 baud.
- The physical device-RX line needed for an interactive console.
- The return direction of the Frozen link and the Sensor UART mapping.
- Functions of the remaining J10 contacts.

## Next Safe Characterization Step

Terminal 5/B1 is the only remaining untested high-idle candidate from the
recorded voltage pass. The next test, if J10 characterization continues, is a
receive-only `115200 8N1` capture on terminal 5 using the same ground and
measured series resistor. Preserve and classify any output before trying a
different baud rate.

Do not connect CP2102N TX merely because the 38400 command line was found. The
interactive recovery-access gate remains open until a real console receive
path and its corresponding device-RX path are separately proven, or a reviewed
isolated-Wi-Fi SSH path is prepared.
