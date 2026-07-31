# J7 Variscite JTAG Identification - 2026-07-26

## Disposition

The `J7` footprint photographed on the removable Variscite module is
conclusively identified as the module's ten-pin processor JTAG header. It is
not a UART header, is not the 14-contact Free Sleep console footprint, and must
not be connected to the CP2102N.

This finding required no powered test, probe contact, media mount, or firmware
change.

## Local Photograph Evidence

The two source photographs retained outside Git are:

```text
8BB38FA9-8258-492A-8AD5-CA1B2C09A269.jpeg
D2F4274B-F4E1-42FB-9529-37C995A06BAB.jpeg
```

They show:

- module silkscreen `VAR-SOM-MX8M-MINI/NANO V1.3`;
- an unpopulated footprint marked `J7` at the module's top-left corner;
- two rows of five plated through-holes, for ten contacts total; and
- placement and numbering marks matching the official Variscite drawing.

## Official Variscite Identification

Section 8.22 of the official
[`VAR-SOM-MX8M-MINI` datasheet](https://variscite.com/wp-content/uploads/2020/01/VAR-SOM-MX8M-MINI_Datasheet.pdf)
states that the SoM exposes JTAG on an unassembled header at the module's
top-left side. Table 49 gives this exact ten-contact pinout:

| Pin | Official signal |
|---:|---|
| 1 | `JTAG_VREF`, through 150 ohms to `SOM_3V3_PER` |
| 2 | `JTAG_TMS` |
| 3 | Ground |
| 4 | `JTAG_TCK`, with an 8.2 kohm pull-down |
| 5 | Ground |
| 6 | `JTAG_TDO` |
| 7 | Ground through a zero-ohm resistor |
| 8 | `JTAG_TDI` |
| 9 | `JTAG_TRST_B` |
| 10 | `POR_B` |

The documented contact count, board location, geometry, and visible
silkscreen all match the user's J7 photographs. No UART RX or TX signal is
present.

Pin 10 is processor power-on reset and pin 9 is JTAG reset. Connecting a UART
adapter or experimenting with this header could reset or interfere with the
SoM. JTAG access would require a suitable JTAG debugger and a separately
reviewed objective and procedure; it is not the current recovery-access path.

## Why This Is Not The Free Sleep J7

Free Sleep's current
[`INSTALLATION.md`](https://github.com/throwaway31265/free-sleep/blob/main/INSTALLATION.md)
lists a `TC2070-IDC` for its hardware-console path.
[Tag-Connect identifies that cable](https://www.tag-connect.com/product/tc2070-idc)
as a 14-pin, two-by-seven connector.
Its published
[`pinout.jpeg`](https://github.com/throwaway31265/free-sleep/blob/main/docs/jtag/pinout.jpeg)
shows that 14-contact `J7` on an Eight Sleep carrier marked
`CONTROL BOARD 625-00022 REV 1.4`.

The board in this project is `CONTROL BOARD 230-00030 Rev-10.7-PRD`. Its
complete photographed component side contains no matching 14-contact
Tag-Connect footprint. The only newly located `J7` is the unrelated ten-pin
Variscite JTAG header described above.

Free Sleep also explicitly routes Pod 3 units *with* an SD card to its
SD-modification references, while the TC2070/921600-baud instructions form the
separate hardware-console path. Therefore the public 14-pin J7 pinout, cable,
and 921600-baud procedure must not be transferred to this board by connector
name alone.

## Effect On The J10 Conclusion

OpenSleep's
[`BACKGROUND.md`](https://github.com/LiamSnow/opensleep/blob/main/BACKGROUND.md)
independently identifies the main-board Frozen controller as an
`STM32F030CCT6`, assigns it the TEC, pump, solenoid, and tank functions, and
documents a 38400-baud USART link. This corroborates the local U19 marking and
the CRC-valid Frozen traffic observed on J10 terminals 3 and 5.

It does not publish a J10 pinout. The conclusion that J10 belongs to the
Frozen/STM32 test domain therefore rests on the combination of:

- U19's local marking and immediate adjacency to J10;
- the independently documented Frozen part and function;
- the two locally captured, CRC-valid 38400-baud Frozen directions; and
- the completed receive-only sweep finding no credible Linux console on the
  remaining J10 contacts.

This is strong enough to retire J10 as the Linux-console search target without
claiming a complete SWD/reset/boot pin assignment.

OpenSleep does **not** reliably settle the Frozen Linux device node. Its
subsystem section assigns Frozen to `/dev/ttymxc0` and Sensor to
`/dev/ttymxc2`, while its services section assigns Sensor to
`/dev/ttymxc0` and Frozen to `/dev/ttymxc2`. That mapping remains unresolved
until local binary, image, or runtime evidence settles it.

## Resulting Decision

- Do not buy or attach a TC2070 based on the photographed SoM J7.
- Do not connect the CP2102N or meter to SoM J7.
- Do not repeat the powered J10 sweep.
- The physical UART4/`ttymxc3` carrier route remains unidentified. The
  official Variscite pinout still places that UART on SoM edge contacts 83/85,
  not on SoM J7.
- With the available alligator-clip probes and no identified carrier
  footprint, the practical next access task remains the separately reviewed,
  dry-run-first isolated-Wi-Fi SSH modifier.

Resistance from the remaining J10 contacts to the 3.3 V rail could add passive
classification evidence later, but it would not identify the Linux console,
complete the exact J10 functional map, or change the current access decision.

## UART4 Details Confirmed By The Same Datasheet

The official connector table and UART4 Table 36 establish:

| SoM edge pin | Function |
|---:|---|
| 83 | `UART4_RXD`, alternate function 0 |
| 85 | `UART4_TXD`, alternate function 0 |
| 87 | `I2C2_SDA` |
| 88 | `I2C2_SCL` |
| 89 | Ground |
| 95 | Ground |

Pins 83 and 85 are both annotated as the debug UART on the Variscite base
board. The exact local DTB independently selects native UART4 as
`chosen/stdout-path`, so 83/85 are the correct SoM-level targets for this unit.
The datasheet's revision history says Variscite changed its base-board debug
UART assignment from UART1 pins 54/56 to UART4 pins 83/85. Because the local
DTB also selects UART4, pins 54/56 are not a co-equal candidate unless later
runtime evidence contradicts the extracted image.

Section 9.4 states that peripheral interfaces use 3.3 V LVCMOS unless listed
among specific exceptions; UART is not an exception. UART4 is therefore a
3.3 V logic interface compatible with the CP2102N Friend's receive input.

Ground pins 89 and 95 can help cross-check connector counting, but neither is
a unique continuity anchor: the 200-pin connector contains many ground
contacts, including several other ground pairs with similar spacing. Pin 89
cannot be found “instantly” by continuity alone. Exact connector orientation
and counting remain mandatory.

## Why The Immediate Route Still Remains Wi-Fi

A generic four-contact UART header does not have a guaranteed passive
signature. It may omit a supply pin, use protection or series components, or
show pull-ups and parallel paths that make resistance-to-ground and
resistance-to-3.3 V ambiguous. Therefore:

- a four-hole group containing apparent ground, supply, and two
  high-impedance contacts is only a candidate;
- “the most console-looking pin” is not an admissible basis for a powered
  capture; and
- the earlier difficulty identifying the tiny carrier pads should not be
  bypassed with another visual guess.

With the currently available alligator-clip probes, the practical next task
remains the reviewed isolated-Wi-Fi SSH modifier.

Physical UART becomes a well-bounded alternative if suitable fine needle
probes or a connector breakout are obtained. That procedure should:

1. keep the Pod externally unpowered and remove the SoM only under a reviewed
   mechanical and connector-numbering procedure;
2. identify pins 83, 85, and the neighboring cross-check contacts
   deterministically, rather than by ground alone;
3. prove continuity from an accessible carrier pad directly to pin 85 before
   any powered test;
4. reinstall the SoM and perform one protected, receive-only ordinary-power-up
   capture on that proven pad; and
5. test 115200 first because this unit's extracted U-Boot environment says
   `baudrate=115200` and selects `ttymxc3,115200`. The public 921600 setting
   belongs to the different Free Sleep carrier path.

No further J10 work is part of that alternative.
