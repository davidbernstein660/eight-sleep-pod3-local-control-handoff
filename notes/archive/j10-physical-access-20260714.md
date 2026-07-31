# J10 Physical Access Audit - 2026-07-14

This note records the current evidence for temporary, receive-only access to the
`J10` test footprint on the user's Eight Sleep Pod 3. It deliberately separates
mechanical compatibility, measured voltage, logical Linux console configuration,
and physical signal assignment. None of those facts implies the others.

## 2026-07-22 And 2026-07-25 Updates

The fixture has now been fitted and continuity-mapped. Terminal 3/B3 carries
Linux-to-Frozen commands and terminal 5/B1 carries CRC-valid Frozen-to-Linux
responses and diagnostics at 38400 baud. Those two terminals are not the Linux
console. The old sweep did not capture terminals 4, 6, or 7.

That gap was closed on 2026-07-25 using calibrated, protected, receive-only
captures with preserved metadata. No unresolved J10 contact produced credible
115200-baud normal-boot console output. See
`j10-corrected-receive-sweep-results-20260725.md`.

See `hardware-bringup-and-j10-findings-20260722.md` for the current mapping,
capture matrix, CRC evidence, and power-up troubleshooting. This older note
remains the baseline audit; where statuses differ, the dated 2026-07-22 note is
historical record. The corrected current procedure is
`j10-powered-receive-sweep-procedure-20260725.md`.

## Current Stop Point

- No custom firmware has been flashed.
- The original Eight Sleep SD is stored away.
- The prepared clone has not yet been booted in recovery mode.
- Internal eMMC remains stock, un-imaged, and unmodified.
- The STM32 firmware remains untouched.
- The TC2050 fixture has been fitted and all ten paths continuity-mapped.
- Receive-only captures identify terminals 3/B3 and 5/B1 as the two directions
  of the 38400-baud Frozen link; no interactive console is present there.
- A complete corrected sweep found no credible 115200 console transmit stream
  on any remaining J10 contact.
- Historical gate, superseded 2026-07-26: physical serial or deterministic
  isolated-Wi-Fi SSH is no longer required before the backup-only recovery
  boot. The current gate is the reviewed clone-only backup refresh and
  external-target verification documented in
  `backup-first-recovery-procedure-review-20260726.md`.

## Evidence Grades

- **Local photo:** directly visible in the saved board photographs.
- **Local measurement:** reported by the owner using a DMM on the physical board.
- **Local image read:** read directly from the mounted recovery clone.
- **Primary source:** read from the manufacturer or upstream project.
- **Local continuity map:** physically fitted and checked end-to-end with a DMM.

## Board And Reference Separation

Local photographs show:

- Device family: Eight Sleep Pod 3, SD-card variant.
- Board silkscreen: `CONTROL BOARD 230-00030 Rev-10.7-PRD`.
- Target footprint: `J10`, near `U19`.
- J10 has ten exposed contacts in two columns of five, three small alignment
  holes, and four larger latch holes.

The public Free Sleep image is a different board:

- Silkscreen: `CONTROL BOARD 625-00022 REV 1.4`.
- Annotated connector: `J7`, not J10.
- Annotated J7 assignments: pin 1 ground, pin 6 RX, and pin 8 TX.
- The same reference image visibly contains a separate J10 footprint.
- The associated hardware-root guide uses `921600` baud and directs SD-card Pod 3
  owners to a different SD-based rooting route.

Therefore, neither the public J7 pinout nor its TC2070 cable choice applies to
this board's J10. References:

- <https://github.com/throwaway31265/free-sleep/blob/main/docs/jtag/pinout.jpeg>
- <https://github.com/throwaway31265/free-sleep/blob/main/INSTALLATION.md>

## Local Logical Console Evidence

The mounted clone's `/etc/u-boot-initial-env` contains:

```text
baudrate=115200
fdt_file=imx8mm-var-som-symphony-eight.dtb
setconsole=if test $console = undefined; then setenv console ttymxc3,115200; fi;
```

This confirms that the recovery image is configured for logical console
`ttymxc3` at `115200` baud. It does **not** prove that J10 exposes that UART or
establish any J10 TX/RX assignment.

`115200 8N1`, without hardware or software flow control, is the only currently
evidenced initial capture configuration. Do not try `921600` merely because the
unrelated Free Sleep J7 guide uses it. Reconsider another rate only if later
signal evidence justifies it.

## Coordinate System

This coordinate system was defined during the local measurement session. It is
not Tag-Connect's manufacturer pin numbering.

View the **component side** exactly as in the clear photograph, with `U19` and
the `J10` silkscreen above the contacts and `R132`/`R80` below:

```text
              toward U19 / J10 text

                  A1   B1
                  A2   B2
                  A3   B3
                  A4   B4
                  A5   B5

              toward R132 / R80
```

- Column `A` is the left column in that component-side view.
- Column `B` is the right column.
- Row `1` is nearest U19/J10.
- Row `5` is nearest R132/R80.
- An underside view is mirrored and must not be assigned these coordinates
  without translating the orientation.

## Local Electrical Measurements

The first powered attempt was made with the removable Variscite system-on-module
absent. It produced no normal board indication and all J10 readings were below
about `0.22 V`; those values are not representative and must not be used for
mapping.

After the module was reinstalled and secured, a board LED illuminated and the
owner measured the following DC levels relative to board ground:

```text
A1  0.005 V       B1  3.428 V
A2  0.101 V       B2  0.0007 V
A3  3.460 V       B3  3.429 V
A4  0 V           B4  3.410 V
A5  3.450 V       B5  3.420 V
```

Ground evidence:

- `A4` measured approximately `0.1 ohm` to two board points marked `GND` and
  to protective earth while the Pod was completely unplugged.
- Only A4 showed direct-ground continuity in that pass.
- The approximately 3.41-3.46 V readings establish a powered 3.3 V-class logic
  domain, not signal function.

No pad has been assigned TX or RX. A high idle voltage can also be a supply,
reference, reset, pull-up, or debug signal. Physical proximity to U19 does not
identify signal ownership.

## Mechanical Fixture Audit

The official TC2050-IDC drawing specifies the same geometry quoted during the
web-assisted measurement review, including:

- Contact pitch: `1.270 mm`.
- Four-contact span: `5.080 mm`.
- Outer alignment-hole span: `7.620 mm`.
- Latch-hole horizontal span: `5.715 mm`.
- Latch-hole vertical span: `2.540 mm`.
- Nominal alignment-hole diameter: `0.9906 mm`.
- Nominal latch-hole diameter: `2.3749 mm`.
- Nominal contact diameter: `0.7874 mm`.

The owner measured J10 against those dimensions and measured the PCB at
`1.6 mm`. The standard `TC2050-IDC` has since fitted without force, and the full
passive chain has been continuity-mapped. Mechanical compatibility is now a
local result, not a pending inference. A successful fit alone did not establish
electrical function.

Primary references:

- <https://www.tag-connect.com/product/tc2050-idc-tag-connect-2050-idc>
- <https://www.tag-connect.com/wp-content/uploads/bsk-pdf-manager/TC2050-IDC_Datasheet_7.pdf>
- <https://www.tag-connect.com/product/tc2050-idc-longlegs>

## Parts Used

The following parts are now present and were used for the passive fixture:

1. Tag-Connect `TC2050-IDC`
   - Ten-contact, legged Plug-of-Nails cable.
   - Standard 0.1-inch IDC ribbon termination.
   - No no-legs clip should be needed if the physical fit test passes.
2. SchmalzTech `ST-HDR-2-5-FT`
   - Male 2x5, 0.1-inch IDC10 breakout.
   - Breaks all ten contacts out to screw terminals.
   - Manufacturer specifies 16-26 AWG solid or stranded wire.
   - <https://www.schmalztech.com/products/2x5-header-idc-connector-breakout-board-with-rubber-feet>
3. BOJACK `B07P3MFG5D` resistor assortment
   - 1/4 W, 1%, axial metal-film assortment.
   - Listing includes 1 kOhm, 2.2 kOhm, 4.7 kOhm, 5.1 kOhm, and 10 kOhm.
   - The selected nominal 5.1 kOhm resistor measured `5.07 kOhm`.
   - <https://www.amazon.com/dp/B07P3MFG5D>

Already owned:

- Adafruit CP2102N Friend.
- Official documentation describes 3.3 V UART logic that is 5 V compliant.
- <https://learn.adafruit.com/adafruit-cp2102n-cp2104-friend-usb-to-serial-converter/pinouts>

Optional part arriving for another project:

- Mouser `71-CRCW0805-5.1K-E3`, Vishay `CRCW08055K10FKEA`.
- 5.1 kOhm, 1%, 1/4 W 0805 SMD resistor.
- Electrically suitable but mechanically inconvenient for this temporary setup;
  prefer the axial resistor.

The CP2102N was used only as a receiver. Its `TXD`, `3V`, and `5V` pins remained
physically disconnected.

## Completed Continuity Map

Before powered characterization, the following controls were completed:

1. Keep the Pod, CP2102N, and all USB cables unpowered and disconnected.
2. Dry-fit the TC2050-IDC without force.
3. Connect its IDC end to the SchmalzTech breakout.
4. Use continuity mode to map every physical pogo contact to its exact breakout
   screw terminal.
5. Record all ten paths. Do not infer orientation from the cable stripe, IDC key,
   silkscreen, or manufacturer numbering.
6. With the probe attached to the unpowered Pod, verify that the terminal mapped
   to coordinate A4 measures near zero ohms to a labeled board-ground point.
7. Remove the probe and resolve any mismatch before continuing.

Verified coordinate-to-breakout map:

| J10 coordinate | Breakout terminal | Result |
|---|---:|---|
| A1 | 6 | continuity verified |
| A2 | 7 | continuity verified |
| A3 | 8 | continuity verified |
| A4 | 9 | continuity verified; ground |
| A5 | 10 | continuity verified |
| B1 | 5 | continuity verified |
| B2 | 4 | continuity verified |
| B3 | 3 | continuity verified |
| B4 | 2 | continuity verified |
| B5 | 1 | continuity verified |

## Receive-Only Policy

The initial serial test may contain only these two electrical paths:

```text
confirmed J10 ground -> breakout -> CP2102N GND
one candidate pad -> breakout -> measured series resistor -> CP2102N RX
```

The following CP2102N pins must remain physically unwired:

- `TX`
- `3V`
- `5V`
- all modem-control and GPIO pins

The powered tests used a measured `5.07 kOhm` axial resistor.
It is defense in depth against a mapping mistake or unexpected clamp current; it
does not make an unknown voltage safe and cannot protect against a probe short.
If a materially higher baud rate is justified, reassess the resistor value and
cable/input capacitance because the series resistance may degrade edges.

Start serial logging before applying normal Pod power. Use `115200 8N1`, no
hardware flow control, and no software flow control. Do not type into the
terminal. Power the Pod down before changing candidate pads.

## Isolated Wi-Fi SSH Alternative

This remains a viable way to avoid J10 for the eMMC-backup milestone, but the
current recovery image is **not ready for it**:

- `variscite-wifi.service` powers the radio and waits for `wlan0`.
- `/etc/wpa_supplicant.conf` contains only an open `key_mgmt=NONE` network.
- No `wpa_supplicant@wlan0` instance is enabled.
- No active WLAN station `.network` file exists; only an example is present.
- `sshd.socket` is enabled on TCP 8822.
- `sshd_config` has key-only authentication but `AllowUsers rewt`.
- A root-capable key path and deterministic address are not yet configured.

A future reviewed recovery-Wi-Fi preparation must, at minimum:

- Remove the open network profile.
- Install a temporary dedicated isolated SSID/PSK with no WAN.
- Start the correct wpa_supplicant instance after Wi-Fi hardware initialization.
- Install an active networkd WLAN configuration with deterministic DHCP
  reservation or static addressing.
- Install an owner-only SSH key and deliberately choose a root-capable account
  policy without activating vendor keys for root.
- Verify service ordering and preserve the recovery backup's read-only eMMC
  behavior.
- Treat the SD and all copies containing the PSK as secret material.

Do not boot the modified recovery SD merely because Wi-Fi SSH is possible in
principle. That path needs a dry-run-first script and independent review.

## Unresolved Questions After Corrected Receive-Only Testing

- Where does the custom carrier expose SoM pins 83/85 for logical recovery
  console `ttymxc3`?
- Which pins carry Sensor traffic, and which Linux device node owns the
  confirmed Frozen pair?
- What are the exact non-UART functions of the unresolved J10 contacts?

The current practical decision is to prepare reviewed isolated-Wi-Fi SSH.
UART4 tracing remains an alternative only if suitable fine probes and an exact
SoM connector procedure become available.

## Prohibited Shortcuts

- Do not apply the public J7 pinout to J10.
- Do not assign TX/RX from idle voltage.
- Do not connect CP2102N TX, 3V, or 5V.
- Do not power the Pod from USB UART.
- Do not move the pogo fixture or change terminals while powered.
- Do not force the Tag-Connect cable into the PCB.
- Do not trust cable stripe, connector keying, or silkscreen without continuity.
- Do not use unsecured Dupont pins or meter probes as a serial fixture.
- Do not solder to J10 or flash eMMC/STM32 during characterization.
