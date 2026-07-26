# Unpowered DMM Characterization Worksheet - 2026-07-25

## Status

The J10 resistance-to-ground portion was completed on 2026-07-25. The
photo-dependent candidate-footprint portion was stopped because pad locations
could not be established confidently from the available images. It must not be
resumed by guessing or by using alligator clips on fine-pitch contacts.

This worksheet is retained as the measurement record and does not authorize
additional work by itself.

Scope:

- verify the two CP2102N fixture leads while isolated;
- measure resistance from every J10 breakout terminal to confirmed ground;
- measure resistance from the large unpopulated console-candidate pads to
  confirmed ground; and
- preserve uninterpreted readings for review.

Not in scope:

- Pod power;
- opening a serial port;
- pressing `SD`/`SW4`, `RST`, or `BOOT`;
- CP2102N loopback or any CP2102N transmission;
- diode, capacitance, frequency, or current mode;
- probing U19 or SoM socket contacts;
- removing the SoM;
- assigning a UART pinout during measurement; or
- changing Wi-Fi, the recovery SD, or any storage.

The web UI agent guiding the owner must not expand this scope.

## Why Diode Mode Is Excluded

The [official Klein MM420 manual](https://data.kleintools.com/sites/all/product_assets/documents/instructions/klein/MM420%20Instructions_web.pdf)
specifies a diode-test open-circuit voltage of up to `3.9 V DC` and test current
up to `1.8 mA`. Applying that to an unknown 3.3 V MCU/debug contact could
back-power a rail through an input-protection diode. Use resistance mode only
after confirming the board is discharged.

The manual also states:

- resistance and continuity must not be measured on a live circuit;
- black lead goes in `COM`;
- red lead goes in `V/Ohm`; and
- the continuity beep means only that resistance is below approximately
  `50 ohm`.

Record numeric resistance; do not substitute beep/no-beep.

## Equipment And Contact Limits

- Klein MM420.
- Black lead with an alligator clip for the confirmed ground reference.
- Red lead with a probe capable of contacting only one screw terminal or one
  large candidate pad.
- Existing TC2050-IDC and SchmalzTech breakout.

If only a large alligator clip can touch a candidate board pad, stop. Do not use
it where it could bridge adjacent pads. The current equipment is not approved
for the SoM socket or U19 pins.

## Power-Isolation Check

The guiding agent must obtain an explicit confirmation for every item:

- [ ] Pod normal power supply disconnected.
- [ ] PSU LED off.
- [ ] Both control-board LEDs dark.
- [ ] CP2102N USB cable disconnected from the computer.
- [ ] CP2102N no longer illuminated.
- [ ] Original SD remains physically separate.
- [ ] Modified clone remains seated; it need not be removed.
- [ ] No button or switch will be pressed.
- [ ] Meter black lead is in `COM`.
- [ ] Meter red lead is in `V/Ohm`, not either current jack.

Before selecting resistance mode:

1. Select DC volts.
2. Use terminal 9 as the black/reference contact.
3. Check terminal 5 and every candidate pad that will be measured.
4. Record any residual voltage.
5. Stop if any point has unexplained voltage or if the display does not settle
   near zero.

Do not switch to resistance mode while either probe is touching the board.

## Meter And Lead Baseline

1. Select numeric resistance mode, not continuity.
2. Touch the red and black probe tips together without touching the board.
3. Wait for a stable result and record meter-lead resistance:

```text
Meter-lead resistance: __________ ohm
Date/time UTC: __________________
Operator: _______________________
Guiding agent/session: __________
```

4. Separate the probes and confirm the display indicates open circuit.

Stop if either control behaves unexpectedly.

## Fixture-Lead Verification

Keep the ferrules secured in Schmalz terminals 5 and 9. Disconnect the two
female jumper ends from the CP2102N header so both are electrically free.

Measure:

| Path | Expected | Measured | Pass? |
|---|---:|---:|---|
| Schmalz terminal 9 screw to its free CP-end connector | approximately meter-lead resistance; less than about 1 ohm after compensation | | |
| Schmalz terminal 5 screw to its free CP-end connector | approximately 5.07 kOhm | | |

Photograph or label the two free CP-end connectors so their identities cannot be
swapped later. Leave them disconnected after this worksheet.

Stop on a reversed result, open circuit, unstable result, or material difference
from the expected resistor value.

## J10 Resistance-To-Ground Matrix

Keep the passive J10/Tag-Connect/breakout chain seated. Clip the black lead to
the metal of Schmalz terminal 9 without contacting an adjacent screw.

For each terminal:

1. Touch only that terminal's screw with the red probe.
2. Record the first meaningful numeric value.
3. Hold steady until the reading stabilizes or for approximately 10 seconds.
4. Record the settled value or describe its motion.
5. Remove the red probe before moving to the next terminal.

Do not name a signal while measuring.

| Terminal | Coordinate | Initial resistance | Settled resistance / behavior | Notes |
|---:|---|---:|---:|---|
| 1 | B5 | 2.681 kOhm | 2.681 kOhm | owner-reported |
| 2 | B4 | OL | OL | owner-reported |
| 3 | B3 | brief autorange | 14.82 kOhm | owner-reported |
| 4 | B2 | OL | OL | owner-reported |
| 5 | B1 | 39.4 kOhm | 39.4 kOhm | owner-reported |
| 6 | A1 | OL | OL | owner-reported |
| 7 | A2 | OL | OL | owner-reported |
| 8 | A3 | brief autorange | 6.7 Ohm | owner-reported; low value does not assign ground |
| 9 | A4 / GND control | 0.4 Ohm | 0.0 Ohm with firm TC2050 seating | owner-reported |
| 10 | A5 | brief autorange | 14.9 kOhm | owner-reported |

Completed controls:

- residual voltage from the externally unpowered 12 V input to ground:
  `0.0 V DC`;
- shorted meter-lead resistance: `0.0 Ohm`; and
- resistor-protected signal lead: `5.07 kOhm`, verified before the powered
  receive-only procedure.

If a reading is unstable or surprising, do not change modes. Repeat once with
the same polarity. A reversed-lead repeat may be performed only after all
same-polarity readings are complete; label it clearly.

## Candidate-Footprint Inventory

**Not executed.** The guiding web UI agent could not identify the requested
small-board locations reliably from the available photographs. The owner
stopped rather than collecting uncertain or short-prone measurements. The
blank table below is retained only as the superseded proposed worksheet.

Before touching a candidate pad, make or select a square-on photo and assign
temporary, orientation-specific names:

```text
Four-hole group 1: G1-1, G1-2, G1-3, G1-4
Four-hole group 2: G2-1, G2-2, G2-3, G2-4
J150: J150-1, J150-2, J150-3, J150-4
```

The annotated photo or a precise written orientation is part of the result.
Do not infer numbering from UART conventions.

Keep black referenced to terminal 9. Measure numeric resistance to ground using
the same initial/settled method:

| Candidate pad | Initial resistance to T9 | Settled resistance / behavior | Contact confidence | Notes |
|---|---:|---:|---|---|
| G1-1 | | | | |
| G1-2 | | | | |
| G1-3 | | | | |
| G1-4 | | | | |
| G2-1 | | | | |
| G2-2 | | | | |
| G2-3 | | | | |
| G2-4 | | | | |
| J150-1 | | | | |
| J150-2 | | | | |
| J150-3 | | | | |
| J150-4 | | | | |

Skip any pad that cannot be contacted individually. Record `SKIPPED - CONTACT
RISK`; do not improvise a probe.

## Optional Verified-3.3-V Measurements

Do not perform this section unless a coarse, accessible 3.3 V reference has
already been positively identified by evidence independent of the candidate
being tested.

Previous powered voltage near 3.3 V, physical proximity to a capacitor, or a
four-pad UART-looking pattern is not sufficient identification.

If no verified reference exists, record:

```text
3.3 V reference unavailable; this section was skipped.
```

Do not probe U19 or the SoM to create a reference during this worksheet.

## End State

- [ ] Pod remains unpowered.
- [ ] CP2102N remains USB-disconnected.
- [ ] Both CP-side jumper connectors remain isolated.
- [ ] No buttons were pressed.
- [ ] No diode/current/capacitance mode was applied to the board.
- [ ] No SoM or U19 contact was probed.
- [ ] Results and pad-orientation photos were saved.

Do not reconnect the CP2102N or power the Pod after completing the worksheet.
Return the raw readings and photographs for interpretation first.

## Interpretation Rules For The Reviewer

- Subtracting meter-lead resistance may help identify a direct ground, but
  report the original reading too.
- A low resistance can represent a rail or parallel circuit, not necessarily a
  dedicated ground.
- A high resistance does not prove UART TX or RX.
- A four-pad group containing one probable ground and three non-ground contacts
  is interesting, not conclusive.
- No UART4 route is assigned until suitable unpowered continuity links candidate
  pads to positively identified SoM pins 83/85.
- These measurements do not justify another powered J10 sweep.
