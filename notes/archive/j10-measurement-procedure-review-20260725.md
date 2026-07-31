# J10 Measurement And Evidence Procedure - Post-Review Draft - 2026-07-25

## Status And Authority

**Operational status: superseded.** After this revision was written, the owner
correctly pointed out that the original powered sweep was known to be
incomplete. A fresh evidence audit confirmed that terminals 4, 6, and 7 were
never captured. Therefore this document's recommendation to retire all powered
J10 work and its connector-wide console conclusion are not current.

The active procedure is
`notes/j10-powered-receive-sweep-procedure-20260725.md`. This document remains
the preserved Claude-review record and source for its still-valid unpowered,
photographic, and evidence-handling cautions.

The active procedure subsequently completed. Its results and the isolated-Wi-Fi
next-path decision are in
`notes/j10-corrected-receive-sweep-results-20260725.md`.

This is **revision 2 after independent review**, not an instruction to execute.
Nothing in this document authorizes a powered test, a recovery-button boot, a
wiring change, a serial transmission to the Pod, or a write to any Pod storage.

Claude (Opus 5) reviewed revision 1 on 2026-07-25 with disposition
**APPROVE WITH CHANGES**. The retained review file in the current live session
has SHA-256:

```text
407ada4c582aebdd64bb10a9140b0d08b14d10f917960693567e3a9188187e4b
```

The review approved the evidence-first structure and Gate 0. It rejected the
proposed powered repeat of terminals 3 and 5 because those contacts already
answered the thermal-UART question and a repeat would not locate the recovery
console. That powered-repeat procedure has been retired in this revision.

The owner must explicitly authorize each later evidence or physical step.
Recovery-access sequencing and the isolated-Wi-Fi alternative remain pending
the owner's separate discussion with Claude and are not revised here.

This document is intentionally separate from the historical record in
`notes/hardware-bringup-and-j10-findings-20260722.md`. That record must not be
silently rewritten to match this proposal.

## Review Outcome

1. Terminal 3/5 evidence is technically strong, subject to Gate 0 confirming the
   retained files and hashes.
2. No powered terminal 3/5 repeat is justified.
3. The old 180-second capture window and evidence-preservation controls were
   reasonable, but the proposed target and question were wrong.
4. The remaining physical questions should begin with photographs, externally
   unpowered impedance characterization, capture-chain bench calibration, and
   unpowered continuity—not another single-pin powered UART sweep.
5. Any future powered discovery should use a multi-channel logic analyzer and a
   new reviewed procedure, only if the unpowered work leaves a material question.

## Board And Present Physical State

- Board: Eight Sleep Pod 3, `CONTROL BOARD 230-00030 Rev-10.7-PRD`.
- Connector under investigation: J10.
- The Pod is powered off.
- The original SD remains physically separate and must not be used.
- The owner identifies the inserted SD as the prepared modified recovery clone.
  It cannot be machine-verified while it remains in the powered-off Pod.
- The external backup device is connected to the live Linux computer but has
  not been mounted in this session.
- The TC2050-IDC is seated in J10 and connected to the SchmalzTech
  `ST-HDR-2-5-FT` breakout.
- The owner confirms the complete J10-to-breakout continuity map is correct.
- Breakout terminal 9 is the confirmed J10 ground path.
- The CP2102N has exactly two Pod-side connections:
  - breakout terminal 9 to CP2102N `GND`;
  - breakout terminal 5 through a measured and heat-shrink-insulated series
    resistor to CP2102N `RXD`.
- The series resistor was previously measured as approximately `5.07 kOhm`,
  and the owner confirms that it remains inline on the terminal-5 signal lead.
  The photographs cannot independently distinguish the resistor lead from the
  direct ground lead because both have matching purple heat-shrink. End-to-end
  resistance of both leads must therefore be recorded before any future powered
  run.
- CP2102N `TXD`, `3V`, `5V`, and modem-control pins are physically unwired.
- The CP2102N is currently USB-powered by the live Linux computer.
- The owner reports slight play in the jumper connections. This is acceptable
  while the Pod remains off and no wiring is touched, but it is not an accepted
  precondition for a future powered run. The play must first be eliminated and
  the fixture rechecked.
- With a normal no-button power-up, the observed board LEDs were:
  both blue initially, one briefly green and then off, and one remaining blue.
  This establishes a repeatable power-up indication only. It does not identify
  the boot device or prove that recovery Linux ran.

## Fixed Connector Map

Breakout terminal numbers are the operational reference:

| Breakout terminal | J10 coordinate |
|---:|---|
| 1 | B5 |
| 2 | B4 |
| 3 | B3 |
| 4 | B2 |
| 5 | B1 |
| 6 | A1 |
| 7 | A2 |
| 8 | A3 |
| 9 | A4 / ground |
| 10 | A5 |

This proposal does not reopen the passive connector mapping.

## Independent Photo Findings

All fifteen JPEGs in `/home/ubuntu/Downloads` were examined in the current live
session. They establish:

- U19, immediately beside J10, is marked `STM32F030CCT6`.
- The Variscite SoM uses a keyed card-edge/SO-DIMM-style socket.
- At the board corner opposite J10, the silkscreen includes `RST`, `SD`, `SW4`,
  and `BOOT`.
- That corner contains two separate groups of four large unpopulated plated
  through-holes. Their pitch appears close to 2.54 mm, but that scaled estimate
  is not yet a measurement.
- An additional unpopulated four-pad footprint marked `J150` lies between the
  SoM socket and U19.
- The Schmalz breakout has exactly two ferruled wires in terminals 5 and 9.
- Both visible wire ends have matching heat-shrink, so the photographs alone do
  not prove which lead contains the resistor.

Primary supporting images:

| Observation | Local image |
|---|---|
| U19 marking, J10 adjacency, and J150 area | `54548AE1-0D9F-40CD-861A-46A0A4061B27.jpeg`, `36364B05-193E-41D2-B837-38D337C201E4.jpeg` |
| Whole-board layout, keyed SoM socket, and opposite-corner footprints | `2634075D-6DA9-4535-8F98-B964AAB21187.jpeg` |
| SoM socket and J150 close view | `1DF30CC7-7B88-4964-8DE1-3DA0EFD2C414.jpeg` |
| Breakout terminals 5/9 and matching heat-shrink | `DC439201-B046-47D0-863C-C6C221752308.jpeg` |

The combined facts—J10's placement beside U19, its 10-contact Tag-Connect form,
and the two observed directions of the thermal protocol—make the following a
strong, coherent hypothesis:

> J10 is primarily an STM32 factory/debug/test header, and U19 is the MCU
> previously called “Frozen.”

This is not yet a pinout or copper-level proof. In particular, the photographs
do not prove that J10 contains SWDIO, SWCLK, NRST, BOOT0, VDD, or any specific
combination of those signals. The hypothesis increases the reason not to attach
the CP2102N to the unclassified low-idle contacts: an unknown contact may affect
reset, boot mode, or debug state.

The opposite-corner through-hole groups and J150 are higher-priority physical
console candidates than J10. Their appearance and placement justify
photographic and unpowered continuity work; they do not, by themselves, prove a
UART pinout. `SD`/`SW4` is also a plausible recovery-button candidate but is not
yet confirmed as the U-Boot factory-reset input.

## Three Questions That Must Not Be Conflated

| Question | Present evidence | Appropriate next method |
|---|---|---|
| Which J10 contacts carry the normal Linux-to-Frozen thermal-controller protocol? | Historical raw captures reportedly show CRC-valid framed traffic on terminals 3 and 5 at 38400 8N1. Independent review reproduced the published CRC examples and found the zero-invalid-frame claim internally strong. | Validate the retained raw files and hashes under Gate 0. Do not repeat terminals 3 or 5 merely to reproduce this result. |
| Where is the recovery Linux console `ttymxc3` physically exposed? | The local DTB reportedly maps it to i.MX8 UART4 and Variscite SoM pins 83/85. Photos show several unpopulated candidate footprints on the i.MX8 side, but no continuity result. | Improve the footprint photographs, establish SoM pin numbering from the mechanical drawing, then perform unpowered continuity using suitable fine-contact equipment. A separately reviewed recovery-access path may supersede this work. |
| What is the function of every J10 contact? | Ground and the two observed 38400 directions are the only assigned functions. U19's identity and location make an STM32 debug/test role likely. | Start with externally unpowered resistance characterization at the breakout. Use schematic/trace work and suitable fine probes for endpoint continuity. Use a logic analyzer only if a later, separately reviewed powered question remains. |

Finding the 38400 thermal link does not establish a recovery console or a
firmware-upload path. Conversely, failing to receive bytes at one or two baud
rates does not establish that a contact is unused.

## Evidence Categories

### Reconfirmed In The Current Session

- Physical connector mapping is accepted by the owner.
- Terminal 9 is ground.
- The CP2102N connections are `GND` and `RXD`, not `TXD` or `RTS`.
- The series resistor is present, insulated, and previously measured.
- The signal lead is presently on breakout terminal 5.
- The Pod is off.

### Historical Claims Requiring Raw-Evidence Audit

The July 22 note reports:

- terminal 3: CRC-valid command-shaped frames at 38400 8N1;
- terminal 5: 1,394 bytes containing 52 CRC-valid response/diagnostic frames at
  38400 8N1, with no invalid or trailing partial frame;
- normal boot only, with no rear recovery button held;
- raw-file SHA-256 hashes:

```text
524d2803439f63d64e98d3a3c9c4eed16bcf3d7f80c857050870a3f68db14b71  pod3-j10-terminal3-38400-live-20260722.log
eb08742a528080e95807e3ed28ce671823ba86b75bae5070860f8deb9cc3add9  pod3-j10-terminal5-38400-live-20260722.log
```

The repository says these files, the exact DTB/DTS, and `SHA256SUMS` are on
`POD3BACKUP/evidence/j10-20260722/`. They have not yet been reopened in this
fresh live session.

### Interpretations, Not Direct Copper-Level Proof

- Calling terminal 3 “Linux-to-Frozen” and terminal 5 “Frozen-to-Linux” is a
  strong protocol-semantic interpretation of command and response content.
  Direct continuity to the driving endpoints has not been documented.
- The prior no-button captures characterize normal power-up traffic. They do
  not characterize a recovery-button boot.
- The LED sequence alone does not identify whether Linux booted from eMMC or SD.
  Subject to Gate 0 confirming the raw file, the observed
  `SetTargetTemperature` traffic is positive evidence for the stock vendor
  runtime and therefore for a normal eMMC boot rather than the minimal recovery
  partition-A environment.
- J10 has not been proven to be a Linux console or programming connector. The
  U19 photographs make an STM32 factory/debug/test role much more likely, but
  no debug-pin assignment is accepted without electrical evidence.

## Possible Incompleteness In The Earlier Process

These are review issues, not conclusions that the earlier evidence is false:

1. The earlier work pursued more than one objective: finding a Linux recovery
   console and characterizing J10. A normal-boot 38400 thermal UART result
   answers one objective but not the other.
2. No rear recovery button was held. Therefore the capture cannot demonstrate
   the prepared recovery SD's `ttymxc3` console.
3. Terminals 4, 6, and 7 do not appear in the powered capture matrix. The
   functions of those contacts remain unknown. Under the STM32-header
   hypothesis they may include reset, boot, or debug signals, so they must not
   be connected to the CP2102N before unpowered classification.
4. Zero bytes at a selected baud rate is not an admissible negative result until
   the capture chain is calibrated with known loopback and stuck-low inputs in
   the same live session. A UART input, inactive output, non-UART signal, or UART
   at another rate may all appear silent to the CP2102N.
5. The repository records byte counts, selected rates, parsed results, and
   hashes, but does not itself preserve the exact capture command, serial-port
   identity, event timestamps, or a complete operator event log. The external
   evidence directory must be checked before assuming those details are absent.
6. A CP2102N receive sweep can identify asynchronous output traffic. It cannot,
   by itself, assign every debug-header function.
7. The historical statement that “the useful J10 result is complete” may be
   reasonable for identifying the thermal UART pair, but it is not equivalent
   to a complete pin-by-pin J10 functional map.
8. Terminal 8 produced exactly 841 zero-valued bytes at both 115200 and 921600.
   A naive continuously-low UART model should not produce the same count at an
   eight-times baud change. The result must be treated as an unexplained,
   baud-independent capture-chain or line-state observation—not discarded and
   not assigned a pad function. Bench calibration below can test the reviewer's
   hypothesis that framing errors were converted to roughly one NUL per USB
   transfer.
9. Each previous normal powered run ended in a hard power removal from the stock
   runtime. Until eMMC is backed up, every additional normal boot/power-cut pair
   has a small but nonzero filesystem-corruption cost. This independently argues
   against repeating a measurement whose answer is already strong.

## Gate 0 - Read-Only Audit Before Any New Boot

No powered repeat should be planned until the retained evidence is audited.

Proposed audit controls:

1. Re-identify the external disk by device topology, size, filesystem type,
   label, and UUID. Do not trust a historical `/dev/sdX` name.
2. Leave the recovery clone inside the powered-off Pod. Do not attach the
   original, unmodified clone, or modified clone to the workstation during this
   audit.
3. Confirm the backup partition is not mounted and resolve both its current
   whole-disk and partition device nodes.
4. Set the resolved whole disk and partition read-only at the block-device layer
   and verify that state with `blockdev --getro`. Do not use a hard-coded
   `/dev/sdb` command. The exact resolved devices and command must be shown to
   the owner before execution.
5. Mount the ext4 partition explicitly read-only with journal replay disabled
   and access-time writes suppressed (for example, `ro,noload,noatime`) at a
   dedicated mount point. If that fails or the filesystem reports that recovery
   is required, stop rather than mounting normally.
6. Confirm marker `POD3_BACKUP_TARGET_OK` without changing source content.
7. Locate `evidence/j10-20260722/`, inventory every file, and verify:
   - every entry listed in `SHA256SUMS` passes;
   - every regular evidence file except `SHA256SUMS` is covered by it;
   - the exact DTB/DTS are included;
   - `SHA256SUMS` itself receives a separately recorded SHA-256 hash.
8. Independently hash the terminal 3 and terminal 5 raw files and compare them
   with the values above.
9. Copy the evidence directory into a new task-specific working directory on
   the live workstation. Verify the copied files against the source hashes, then
   unmount the backup media before parsing.
10. Inventory any capture commands, shell-history excerpts, metadata,
    timestamps, parser source, and operator notes in the copied evidence. If a
    capture command exists, determine whether:
    - the port was put into explicit raw mode;
    - the configured baud was checked after the serial port was opened;
    - flow control and input translations were disabled.
11. Parse only the workstation copy. Record:
   - total byte count;
   - number of complete candidate frames;
   - valid and invalid CRC counts;
   - leading or trailing partial bytes;
   - representative frame structure;
   - whether the claimed command/response directions follow from content.

Audit outcome:

- If the files, hashes, and independent parsing support the historical claims,
  do not repeat powered tests merely to reproduce them.
- If evidence is absent, hashes fail, or timing completeness matters to the
  remaining question and cannot be established, stop. Do not default to another
  powered capture; reassess which unpowered method can answer the question.
- If the actual goal is locating `ttymxc3`, repeating terminals 3 and 5 at
  normal boot does not advance that goal.

## Gate 1 - Complete The Photographic Inventory

The present photographs already changed the working hypothesis. Before any
electrical characterization, obtain or identify sharp, square-on views of:

1. the `RST` / `SD` / `SW4` / `BOOT` corner with both four-hole groups;
2. J150 and its visible trace fan-out;
3. U19, its complete marking, J10, and the space between them;
4. the 16-pin IC between the SoM socket and J10, with a legible marking if
   possible;
5. the SoM socket key notch and both contact rows;
6. both board faces, specifically inventorying every unpopulated connector or
   test-point cluster.

For each candidate footprint, record its silkscreen designator, pad count,
measured pitch, square/round pad distinction, nearby labels, and visible trace
directions. Do not assign `GND/TX/RX/VCC` from the footprint's appearance.

This gate requires a separate owner instruction because obtaining some views may
require moving cables. Before that happens, Pod power and CP2102N USB power must
both be removed.

## Gate 2 - Verify And Secure The Fixture

The owner's present resistor identification is accepted as the current
description, but a photo cannot audit it. Before any future powered connection:

1. Disconnect the Tag-Connect fixture from the Pod and remove CP2102N USB power.
2. Isolate both grey leads from all electronics.
3. Measure each lead end to end:
   - signal lead: expected approximately `5.07 kOhm`;
   - ground lead: expected lead resistance, less than approximately `1 ohm`
     after accounting for meter-lead resistance.
4. Label or otherwise make the two leads visually distinguishable.
5. Eliminate the reported connector play.
6. Re-establish and photograph the exact terminal-9-to-`GND` and
   terminal-5-through-resistor-to-`RXD` paths.

No disconnect, measurement, or rewiring in this gate has yet been authorized.

## Gate 3 - Externally Unpowered J10 Characterization

This is the proposed method for classifying the remaining J10 contacts. It does
not apply Pod power, but it is not literally zero-risk: resistance mode sources
a test signal and the board presents parallel paths.

The [official Klein MM420 manual](https://data.kleintools.com/sites/all/product_assets/documents/instructions/klein/MM420%20Instructions_web.pdf)
specifies that diode mode can apply up to `3.9 V` open-circuit at `1.8 mA`.
That could back-power a 3.3 V rail through an IC protection diode. **Diode mode
is therefore excluded from this J10 session.** The manual requires power to be
removed for resistance/continuity measurements and identifies `COM` and
`V/Ohm` as the applicable lead jacks.

### Preconditions

1. Disconnect the Pod's normal power supply.
2. Disconnect CP2102N USB power and electrically remove or isolate both CP2102N
   leads from the breakout. The CP2102N must not influence the readings.
3. Keep the passive J10-to-Tag-Connect-to-breakout chain seated.
4. Wait until all board LEDs are dark.
5. Put the DMM leads only in `COM` and `V/Ohm`; never use a current jack for this
   gate.
6. In DC-voltage mode, confirm each candidate is discharged relative to
   terminal 9 before selecting resistance mode. Stop on any unexplained residual
   voltage.
7. Use breakout terminal numbers as the only operational contact identity.

### Proposed Measurements

For every terminal, including controls:

1. Measure resistance to terminal 9. Record both the initial value and any
   settled value because capacitors and parallel rails may make the reading
   move.
2. Measure resistance to a **positively identified** 3.3 V rail reference only
   after that reference has been established independently. Do not select a
   capacitor side or J10 contact merely because its previous powered voltage was
   near 3.3 V.
3. Prefer numeric resistance mode over treating the continuity beep as a
   classification. On the MM420, the beep means only that measured resistance is
   below approximately `50 ohm`.
4. Repeat resistance with the meter leads reversed if a reading is unstable or
   polarity-sensitive, and record both results rather than forcing one value.
5. Do not probe U19's 0.5 mm-pitch pins with the current alligator-clip setup.
   Endpoint continuity remains a later optional step requiring suitable fine
   contacts and board support.

Record results without immediately converting them into pin names:

| Terminal | Coordinate | R to T9 initial | R to T9 settled | Reverse-lead R to T9 | R to verified 3V3 | Observation | Confidence |
|---:|---|---:|---:|---:|---:|---|---|
| 1 | B5 | | | | | | |
| 2 | B4 | | | | | | |
| 3 | B3 | | | | | | |
| 4 | B2 | | | | | | |
| 5 | B1 | | | | | | |
| 6 | A1 | | | | | | |
| 7 | A2 | | | | | | |
| 8 | A3 | | | | | | |
| 9 | A4 / GND | | | | | control | |
| 10 | A5 | | | | | | |

Interpret resistance bands as triage, not exact component values. A near-zero
reading may identify another ground or the same rail; a kilohm-range reading may
indicate a pull or a parallel path; a high reading may indicate a high-impedance
node. Semiconductor junctions and capacitors can make the result polarity- or
time-dependent.

The earlier voltage observations create falsifiable hypotheses only:

- terminals 4/B2 and 6/A1 may be additional grounds;
- terminal 7/A2 may have a pull-down;
- terminals 8/A3 and 10/A5 may be supply or strongly pulled-up contacts;
- terminals 1/B5 and 2/B4 may be pulled-up or high-impedance contacts.

Do not use those predictions to choose a reference or skip a measurement.
Terminals 4, 6, and 7 must not be connected to any powered adapter input before
this classification is reviewed.

## Gate 4 - Bench-Calibrate The USB-UART Capture Chain

This gate is electrically isolated from the Pod. It exists to determine what
the old “zero bytes” and “NUL bytes” observations mean; it does not justify a
new Pod capture.

Preconditions:

- Remove the Tag-Connect from J10.
- Ensure the CP2102N and calibration jumpers have no connection to the Pod,
  breakout, or Pod ground.
- Use the stable `/dev/serial/by-id/` path, not `/dev/ttyUSB0`.
- Write all calibration captures to the live workstation, never to
  `POD3BACKUP`.

Proposed calibration:

1. Loop CP2102N `TXD` to `RXD` only in this isolated bench configuration.
2. Transmit known binary patterns containing at least `00`, `0a`, `0d`, `11`,
   `13`, `7e`, `7f`, `80`, and `ff` at 38400, 115200, and 921600 8N1.
3. Require byte-for-byte equality between transmitted and captured files.
4. Configure explicit raw mode with echo, hardware/software flow control,
   CR/LF translations, and stripping disabled. Record `stty -F <device> -a`
   after configuration and again after capture.
5. With `TXD` no longer connected, hold `RXD` at ground for controlled intervals
   at each baud and record how the driver represents a stuck-low/framing-error
   condition. This directly tests the 841-NUL hypothesis.
6. Measure CP2102N `RXD` open-circuit voltage relative to CP2102N ground.
   Characterize any pull-up with a known resistor load and a loaded-voltage
   measurement, rather than placing the DMM ammeter directly across `RXD` and
   ground. For load `Rload`, open voltage `Voc`, and loaded voltage `Vload`, the
   first-order Thevenin estimate is:

```text
Rth = Rload * (Voc / Vload - 1)
```

Stop if the pin identity, meter configuration, or loaded-voltage behavior is
unexpected. The exact calibration commands and known-pattern generator must be
reviewed before execution.

The prohibition on CP2102N `TXD` applies absolutely whenever any part of the
fixture is connected to the Pod. This isolated loopback is the sole proposed
exception. A prior negative UART result is admissible only after a known-input
calibration in the same live session.

## Gate 5 - Locate The Physical UART4 Route Without Power

The photo evidence makes the opposite-corner through-hole groups and J150
candidate investigation points. It does not identify their functions.

Proposed order:

1. Complete Gate 1 and select accessible candidate pads.
2. Verify the Variscite connector numbering, row convention, and key-notch
   orientation against the exact mechanical drawing. Pins 83 and 85 should be
   adjacent odd-numbered contacts on one row, but that is only a sanity check,
   not a substitute for resolving orientation.
3. Determine whether the corresponding carrier socket solder tails can be
   contacted without removing the SoM.
4. Obtain suitable fine probes or micro-grabbers and ESD controls before
   touching socket tails. The current alligator clips are unsuitable.
5. With the board externally unpowered and discharged, test continuity from the
   positively identified carrier-side pins 83/85 to each candidate footprint.
6. Require repeatable continuity plus isolation from adjacent contacts before
   assigning a route.

Removing the SoM is not part of this revision. Although the module was
previously reseated, another removal adds connector, ESD, orientation, and
boot-risk considerations and requires its own reviewed checklist.

## Superseded Recommendation: Powered J10 Work Is Retired

The former Gate 2 terminal-5 repeat must not be executed. Gate 0 is expected to
close the terminal 3/5 question, and another normal boot would:

- answer no current recovery-console question;
- end in another hard power cut of the not-yet-backed-up stock eMMC;
- expose a fixture whose mechanical play has not yet been eliminated; and
- continue using a single-channel decoder where discovery would require a
  multi-channel logic analyzer.

No powered sweep of terminals 4, 6, or 7 is proposed. If Gates 0–5 leave a
specific material question that genuinely requires power, write a separate
procedure using an appropriately protected multi-channel logic analyzer,
explicit capture-chain calibration, raw evidence preservation, and one bounded
power cycle. Recovery-button behavior and Wi-Fi/network behavior must be settled
in their own review before approving such a run.

The Linux device-node identity of the Frozen link (`/dev/ttymxc0` versus
`/dev/ttymxc2`) is explicitly deferred. It can be answered from the eMMC image,
runtime configuration, or process ownership once root/read-only evidence exists;
it does not justify more J10 probing.

## Physical Console Versus Isolated Wi-Fi Decision

The owner and Claude reviewed whether to abandon physical-console work and move
directly to Wi-Fi. The decision is:

> Perform one timeboxed, externally unpowered characterization session first.
> Historical revision-2 recommendation: do not perform another powered J10
> read. Use the unpowered results to choose between a physical UART4 route and
> an isolated-Wi-Fi recovery path.

The currently available MM420/alligator setup can safely address the coarse
breakout and large candidate pads when used under Gate 3. It must **not** be used
on SoM socket contacts. Split the timebox:

1. With the CP2102N isolated, record the J10 resistance-to-ground matrix.
2. Record resistance to ground for every pad in the two four-hole groups and
   J150.
3. Measure resistance to 3.3 V only if a coarse, positively identified 3.3 V
   reference becomes available without fine-pitch probing.
4. Treat a four-pad pattern resembling ground, supply, and two high-impedance
   contacts as a promising UART-header screen—not proof.
5. If a candidate is promising, stop and prepare a separate fine-probe
   continuity procedure for SoM pins 83/85.
6. If no candidate is promising, or safe contact to pins 83/85 is impractical,
   pivot to the reviewed isolated-Wi-Fi modifier.

The physical path remains plausible: the DTB identifies UART4, the photographs
show accessible unpopulated footprints on the i.MX8 side, and a console is useful
for diagnosing every later boot/network mistake. The Tag-Connect work was not
wasted; it established the 38400 thermal protocol and remains relevant to the
later sidecar/MITM controller. It simply did not expose the recovery console.

Wi-Fi is viable but not guaranteed merely by putting the Pod on a network. A
reviewed partition-A modifier must, at minimum:

1. remove the open `key_mgmt=NONE` profile;
2. install only the dedicated isolated SSID/PSK;
3. start the correct `wpa_supplicant` instance after
   `variscite-wifi.service`;
4. install an active `wlan0` networkd configuration with deterministic
   addressing;
5. install the owner's SSH public key;
6. provide a root-capable account/key path without granting root access to
   vendor keys in the existing global authorized-key file; and
7. preserve the guarded read-only eMMC-backup service.

Those edits are individually straightforward, but a first-boot failure can be
silent without a console. Wi-Fi-specific implementation and recovery-boot
sequencing remain outside this document until the separate Claude discussion is
fully incorporated.

## Interpretation Standard

Strong evidence for an asynchronous serial signal requires more than nonzero
bytes:

- stable framing at a stated baud and format;
- repeated structured messages;
- independently reproducible CRC or checksum validation when the protocol has
  one; and
- content consistent with the claimed direction.

A readable substring alone is not sufficient. A run with no decoded bytes does
not prove that a contact is unused. Protocol content can support a directional
label, but direct endpoint attribution remains an inference until continuity or
schematic evidence establishes the copper route. A negative serial result is
admissible only if the capture chain was calibrated against known inputs in the
same live session.

## Stop Conditions

Stop the current gate without improvising if:

- the resolved storage device differs from the documented topology, size,
  filesystem, label, or UUID;
- the evidence filesystem is already mounted, refuses block-level read-only
  state, or requires journal recovery;
- any evidence hash fails or a file is not covered by the checksum inventory;
- any board LED is lit or a candidate J10 contact retains unexplained voltage
  during an externally unpowered procedure;
- the meter lead is in a current jack or the selected meter mode is uncertain;
- the Tag-Connect, breakout, resistor lead, or jumper moves unexpectedly;
- a required reference pad or SoM contact cannot be positively identified;
- a probe cannot contact one point without possible contact to an adjacent pad;
- the CP2102N is found connected to any Pod net during isolated bench
  calibration; or
- observed behavior conflicts with the procedure's assumptions.

Document the discrepancy before changing the setup. A stop is not permission to
try a nearby terminal, a different meter mode, normal mounting, or a powered
test.

## Work Explicitly Outside This Procedure

- Pressing or holding the rear recovery/factory-reset button.
- First boot of the prepared recovery SD.
- Writing, mounting read-write, imaging to, or flashing eMMC.
- Transmitting on any J10 contact.
- Connecting CP2102N `TXD`, `3V`, or `5V` to the Pod. The only `TXD` exception
  proposed here is isolated CP2102N `TXD`-to-`RXD` bench loopback with the
  Tag-Connect physically removed from J10.
- Connecting to terminals 3 or 5 with a driven adapter output.
- Guessing the recovery UART from idle voltage or connector proximity.
- Flashing or halting the STM32.
- Connecting a powered adapter input or output to terminals 4, 6, or 7 before
  Gate 3 classifies them and a later plan is independently reviewed.
- Attempting fine-pitch continuity at the SoM connector with alligator clips.
- Removing the SoM.
- Applying the MM420's diode mode to J10 or an unknown console-candidate pad.
- Measuring CP2102N pull-up strength by directly shorting `RXD` through the DMM
  current range.
- Modifying Wi-Fi, SSH, recovery-boot, watchdog, or bootcount configuration.

The present Klein MM420 and alligator-clip accessories are suitable for the
already completed coarse continuity and voltage work, but not for safely
probing adjacent fine-pitch SoM contacts. A UART4 continuity plan requires
suitable contact access before it can be considered executable.

## Review Record And Remaining Review

Reviewer: Claude (Opus 5)

Review date: 2026-07-25

Disposition on revision 1: `APPROVE WITH CHANGES`

Principal corrections incorporated:

1. Gate 0 retained and tightened.
2. Powered repetition of terminals 3 and 5 retired.
3. Photo evidence and the STM32-header hypothesis added.
4. Unpowered J10 characterization added with a results table.
5. Isolated capture-chain calibration added.
6. Physical-console work redirected toward the unpopulated candidate
   footprints and unpowered SoM-route continuity.
7. Series-lead ambiguity, mechanical play, negative-result validity, and
   un-backed-up-eMMC power-cycle cost added.

Codex qualifications to the review:

- J10's STM32 ownership and exact debug signals remain a strong hypothesis, not
  a proven pinout.
- The unpowered DMM work is low-energy but not literally zero-risk; meter source
  behavior and parallel paths must be respected.
- Direct RXD short-circuit-current measurement was replaced by a known-resistor
  loaded-voltage method.
- SoM removal is not accepted as zero-risk and is excluded from this revision.
- Historical note: Wi-Fi/recovery-access sequencing was pending. On
  2026-07-26 it was revised to the backup-first sequence in
  `notes/backup-first-recovery-procedure-review-20260726.md`; Wi-Fi is deferred
  until after verified eMMC-image inspection.

Revision 2 should be returned to Claude if the owner wants confirmation that the
corrections and qualifications are acceptable. Any approval remains advisory.
Execution of Gate 0 or any physical gate still requires a separate, explicit
owner instruction.
