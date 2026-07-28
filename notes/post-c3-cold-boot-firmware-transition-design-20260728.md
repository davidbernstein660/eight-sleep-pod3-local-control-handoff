# Post-C-3 Cold-Boot and Frozen Firmware-Transition Design — 2026-07-28

## Disposition

**HISTORICAL DESIGN COMPLETE. FIRST LIVE T-1c PASSED. NO FURTHER ACTION IS
AUTHORIZED BY THIS NOTE.**

C-3 proved the complete owner-controlled communications path and reported
Frozen bootloader mode. Offline follow-up then decoded the retained `0x84`
response as the exact 128-byte application header from the bundled Frozen
payload. A new fixed, literal-only transition helper and laptop checker are
then passed independent source review and one separately authorized live
T-1c run. See
`notes/pod3-t1c-firmware-transition-result-20260728.md`.

This note does not authorize:

- Pod power removal or power-up;
- hydraulic work;
- an I2C read or write;
- a UART open, Ping, or mode transition;
- Capybara, Frank, or another vendor service;
- an MCU reset, flash, erase, or update;
- a telemetry query;
- a pump, prime, TEC, fan, valve, target, or other actuator command; or
- Home Assistant control.

The currently powered Pod is not contacted by this design work.

## Accepted Findings and One Important Correction

The accepted review correctly concludes:

1. the retained `0x84` body is a real, internally consistent application
   header decode rather than a string-only pattern match;
2. another live `0x04` query would only re-read self-reported metadata and
   does not justify another transmission;
3. P0_1 communications enable is volatile and must be deliberately
   re-established after full power removal; and
4. the eventual normal owner startup sequence must fail loudly on an
   expander readback mismatch.

The phrase “hardware-level interlock that survives any bridge crash” is too
strong. The exact bounded statement is:

> The volatile P0_1 gate is a cold-start interlock. Full power removal
> restores communications-disabled state. Once owner software drives P0_1
> low, the gate remains enabled while power remains present. A bridge crash
> does not close it and is not a runtime thermal deadman.

Closing communications after a bridge failure is not currently a safe
runtime response either: until the application deadman behavior is measured,
the MCU might retain its last accepted state after host communication is
lost. Runtime safety therefore remains a separate design problem:

- a bounded MCU off/disable operation;
- measured command-duration or lease semantics;
- bridge-local freshness and sensor gates;
- independent wattage/physical monitoring; and
- smart-plug power removal only as the last physical-hazard layer.

C-3 also weakens the old bootloader-timeout concern much more strongly than
a future cold boot would. C-3 received a valid bootloader Pong at Pod uptime
about 22,648 seconds—more than six hours after power-on. No reset pulse is
needed to recover command mode on the observed build.

## Why There Is No Persistent Startup Unit Yet

A persistent unit is the correct eventual operating form, but it is not the
correct next experiment.

The first application transition should be attended and decomposed into
independently evidenced steps. Telemetry and deadman behavior are not yet
known. Automatically making the application commandable on every boot would
remove a useful cold-start barrier before the runtime safety model exists.

Therefore:

- the next commissioning boot uses the already-reviewed fixed primitives
  manually;
- no action automatically chains to the next;
- no failed or ambiguous write is retried;
- no generic opcode or frame builder is introduced; and
- persistent owner startup is deferred until passive/application telemetry
  and deadman semantics are established.

## Hydraulic Boundary

The Pod is currently open on a bench with the hoses disconnected and the
reservoir removed. It must not be re-plumbed while powered merely to preserve
the current volatile PCAL state.

Before any future firmware transition:

1. perform an ordinary controlled Pod power removal;
2. prove PSU and control-board power are dark;
3. restore the complete hydraulic path while unpowered;
4. install and fill the reservoir to the intended commissioning level;
5. perform a static containment and leak check;
6. confirm no hose is kinked, open-ended, or able to drain onto electronics;
7. retain the upstream smart plug as an attended physical stop; and
8. provide a new physical-state report before any powered commissioning
   step.

Hydraulic restoration does not itself authorize priming or a pump. Filling,
bleeding, and first circulation require their own procedure once the
application is observable.

This is intentionally more conservative than the earlier static/dynamic
jump analysis, which found no autonomous pump, TEC, valve, solenoid, or
prime path at application startup. The uncertainty costs little to remove:
the unit must be replumbed before any useful thermal work anyway.

## Attended Cold-Boot Sequence

The proposed sequence after hydraulics are safely restored is:

### T-0 — Cold-Boot State Proof

1. Ordinary normal boot; do not hold the factory-reset button.
2. Prove owner SSH, strict host-key matching, Firewalla WAN block, and the
   expected approximately 5 W idle physical state.
3. Record boot ID, uptime, Frozen UART counters, masks, and owner scans.
4. Run the existing C-0 read-only PCAL helper once.
5. Require exact cold-boot state:

   ```text
   ff 7f ff 77
   ```

6. Stop if the state differs. Do not “repair” an unexpected preimage.

### T-1a — Communications Enable

After a fresh physical report and separate authorization:

1. run the unchanged, already-executed C-1 helper once;
2. require the complete three-state chain:

   ```text
   ff 7f ff 77
   fd 7f ff 77
   fd 7f fd 77
   ```

3. read C-0 state again and require `fd 7f fd 77`; and
4. stop. Do not automatically Ping.

### T-1b — Bootloader Mode Proof

After a fresh physical report and separate authorization:

1. bracket the unchanged C-3 Ping with read-only PCAL state;
2. require `fd 7f fd 77` before and after;
3. require unchanged boot ID and monotonic uptime;
4. require exactly one valid bootloader Pong:

   ```text
   request:  7e 01 01 dc bd
   response: 7e 03 81 00 42 75 e0
   ```

5. stop. Do not automatically transition.

### T-1c — One Firmware Transition

**Operator fan hold:** stop before this stage and explicitly tell the owner
that the firmware transition is the first step expected to start a physical
fan. The owner wants a deliberate opportunity to bring an observer to the
bench before that visible/audible milestone. Do not execute T-1c until the
owner reports that everyone is ready and gives a fresh green light. Earlier
boot, communications-enable, and Ping authorizations do not satisfy this
hold.

Before accepting that green light, also require:

- the smart-plug wattmeter visible to the owner;
- immediate smart-plug control within reach;
- a fresh idle baseline near the currently observed `6 W`;
- the complete loop still leak-free; and
- the owner and observer ready for an uninterrupted five-minute watch.

The green light pre-authorizes immediate smart-plug power removal, without
waiting for further advice, if any of these occurs:

- displayed power reaches or exceeds `20 W`;
- any pump sound, water movement, dry-pump/cavitation sound, or new leak;
- smoke, electrical smell, abnormal heat, or another physical hazard; or
- fan behavior materially louder or more aggressive than the expected
  quiet low bottom fan.

The `20 W` value is a conservative high-power tripwire derived from the
stable `5–6 W` live baseline, not a measured specification and not proof
that every possible pump start must cross it. Physical pump/water and hazard
criteria remain independent hard-stop conditions. The meter may also update
with delay, so it does not replace direct observation.

After another fresh physical report, independent source review, and separate
authorization:

1. prove the same boot ID and `fd 7f fd 77` immediately before the UART
   helper;
2. capture the Frozen UART driver counter line;
3. invoke the fixed transition helper exactly once;
4. never retry an ambiguous, short, failed, or complete write;
5. capture driver counters, boot ID, uptime, and PCAL state afterward;
6. require the same boot ID and exact PCAL state `fd 7f fd 77`;
7. run the laptop checker using the explicit named interface:

   ```text
   check_pod3_frozen_firmware_transition.py \
     --metadata META \
     --raw RAW
   ```

8. retain all raw bytes even if protocol classification is inconclusive;
9. record a fresh physical report; and
10. stop. Do not send Ping, GetTemperatures, a target, or another command.

No stage inherits authorization from the preceding stage.

## Exact Transition Packet

The one transmittable frame is:

```text
7e 01 10 de ad
```

Breakdown:

```text
7e       frame start
01       payload length
10       JumpToFirmware opcode
de ad    CRC-CCITT, init 0x1d0f, over payload 10
```

SHA-256:

```text
4c8da5e907870cfd37fbaf2e0a41f58aef6d695c1e025fbe7798cff715616d3a
```

This exact request was observed in the retained, CRC-valid J10 stock
transition and is independently named by pinned OpenSleep source. It tells
the bootloader to execute the already-stored application. It is not the
bootloader update/flash path.

Evidence pins:

```text
2f6702fb91d56cb46e0c228163d5d85bf14f99ebaf5877a6329b4589b19dbcdd
  retained corrected Frozen return capture

https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/command.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/packet.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/manager.rs
```

The helper still uses `O_RDWR`, so unlike receive-only B-0, safety is
reviewed code discipline rather than a kernel-enforced no-write boundary.
The source has:

- exactly one `os.write` call;
- exactly one hash-pinned literal five-byte frame;
- no frame builder, CRC builder, hex parser, opcode argument, payload
  argument, CLI option, retry, reset, I2C, subprocess, or service action;
- fixed `/dev/ttymxc2`, 38400 baud, character-device and sysfs identity;
- exact slot-A `machine.json` mapping;
- exact Capybara and Frank masks;
- repeated absence checks for the `Eight.Capybara` and `frankenfirmware`
  executables;
- exclusive-owner scans before, during, and after the UART operation;
- two quiet gates before the single write;
- conservative write attribution (`not-sent`, `write-outcome-unknown`,
  `short-write-returned`, or `one-complete-write`);
- byte-for-byte termios restoration and descriptor close before output; and
- a fixed 10-second, 64 KiB response capture.

Ten seconds is deliberately bounded but generous. In the retained stock
record, the `0x90` response and jump diagnostic were effectively immediate;
application initialization, version, pump, TEC, fan, and valve diagnostics
appeared within about three seconds. The low bottom-fan state appeared
later, around twelve seconds, so its absence from a ten-second capture is
not evidence that it will not occur.

## Expected Evidence and Classification

The historical expected sequence is:

```text
90 00
BL: Jumping to FW
FW: ... startup diagnostics ...
FW: Firmware initialized v1.4.122
FW: d5b41de*
```

Application diagnostics continue after startup, so the fixed capture window
can end inside the next frame. The checker:

- requires the complete mechanical metadata;
- verifies CRC-CCITT on every complete frame;
- allows only one final incomplete frame beginning with `0x7e`, records its
  exact byte count as capture-boundary evidence, and otherwise rejects
  non-frame or corrupt data;
- accepts extra CRC-valid diagnostic frames;
- counts exact successful `90 00` responses;
- identifies the bootloader jump diagnostic;
- identifies the expected application version and build-prefix banners;
- distinguishes an accepted jump without an observed application banner;
- distinguishes application startup without a retained acceptance frame;
- reports an unexpected application version as a mismatch; and
- never turns a classification into a follow-on action.

The strongest positive result is:

```text
T1_PROTOCOL_OUTCOME=positive-expected-application-startup
T1_JUMP_ACCEPT_COUNT=1
T1_EXPECTED_FW_VERSION_COUNT>=1
T1_EXPECTED_FW_BUILD_COUNT>=1
T1_UNEXPECTED_FW_VERSION_COUNT=0
```

The post-jump banner is an execution-time self-identification and useful
corroboration. It is not a cryptographic MCU flash readback.

## Physical Interpretation

The reviewed application evidence predicts:

- pumps off;
- TECs off/locked until valid temperatures and a host target;
- solenoid and float valve inactive;
- priming inactive and command-gated on opcode `0x52`;
- no host-heartbeat-absence fail-on path; and
- a possible quiet bottom fan settling near `0.20` / 312 RPM.

A low air-side bottom fan is expected and is not hydraulic actuation.
The ten-second helper can finish before that fan begins: the retained record
places it near twelve seconds after the jump. A quiet fan starting roughly
two seconds after tool completion is therefore an expected possibility, not
by itself a failed transition.

The helper exiting does not end the attended stage. After the one transition:

1. send no further command for at least five minutes;
2. record physical state and displayed power near 30 seconds;
3. record them again near one minute;
4. record them again near five minutes; and
5. declare T-1c physically complete only if power and behavior remain inside
   the expected envelope for that whole interval.

Stop further commands and preserve evidence on any result outside the
expected protocol/physical envelope. Smoke, electrical smell, a leak, dry
pump behavior, or abnormal heat is a physical-hazard stop and justifies
immediate smart-plug power removal despite filesystem risk. Unexpected
circulation during this still-unprimed T-1c run is an immediate smart-plug
stop even though the loop has been filled, because established circulation
and pump-off control do not yet exist.

The hard-stop choice is pre-authorized deliberately. A verified full eMMC
backup exists on two devices, both A/B slots carry the owner policy, and
filesystem recovery is a bounded, rehearsed problem. During an actual
physical hazard, protecting the hardware and water/electrical boundary takes
priority over avoiding an unclean Linux shutdown.

## Current Per-Boot Volatile State

Immediately before the first attended T-1c run:

- Frozen communications P0_1 is enabled at PCAL state `fd 7f fd 77`; full
  Pod power loss restores the documented disabled state `ff 7f ff 77`;
- Wi-Fi power saving was disabled with `iw` for this boot only and may
  return after a reboot or connection reapply; and
- Frozen has answered a CRC-valid Ping in bootloader mode.

The firmware transition, if successful, changes only the current MCU
execution state. It does not make either communications enable or the Wi-Fi
setting persistent. These items must be carried into the later
owner-controlled startup-service design.

## What This Does Not Solve

Even a completely successful transition does not establish:

- temperature-query response semantics in application mode;
- sensor freshness or fault behavior;
- pump-flow or TEC interlocks;
- an MCU-side target timeout or command lease;
- a safe owner off command;
- safe priming;
- safe unattended thermal operation;
- Wi-Fi control-link reliability;
- a persistent startup service; or
- Home Assistant actuation.

The first post-transition protocol work remains telemetry-only. Runtime
deadman design starts only after application telemetry and command-duration
behavior are measured with the hydraulics commissioned and the bed empty.

## Source Review Packet

New source:

```text
54c386bdfd3e98562cac25a0f590a2cd3f99ae12edfa3a163b1e99f49ad1ffc8
  scripts/jump_pod3_frozen_to_firmware_once.py

97a2844c4252856c94aa507231810a125d7583f1dfdb087875dec34bbdfc713a
  scripts/check_pod3_frozen_firmware_transition.py

1026f8d8666a0650d9a5563647ba934db69db99509837137f37cc41f051d5285
  tests/test_jump_pod3_frozen_to_firmware_once.py

b6a5678e8ae4fc2c455a64ecbe05e02171e61f7698dd66c3c009b914e90de34d
  tests/test_check_pod3_frozen_firmware_transition.py
```

The two focused suites contain 30 host-only tests.

Independent review should answer:

1. Is `7e 01 10 de ad` exactly the retained and independently corroborated
   JumpToFirmware frame?
2. Can any path construct or transmit a second frame, another opcode, or a
   caller-controlled payload?
3. Does any short, failed, ambiguous, interrupted, or complete write retry?
4. Are Capybara, Frank, slot, UART, sysfs, machine mapping, ownership, and
   termios gates equivalent to or stronger than the executed C-3 helper?
5. Does the ten-second capture restore and close the descriptor before
   emitting evidence?
6. Does the checker validate the exact mechanical record and every returned
   frame CRC without rejecting expected extra diagnostics?
7. Are version/build observations correctly treated as self-identification
   rather than flash readback?
8. Is the cold-start interlock distinguished clearly from a runtime deadman?
9. Does the attended sequence keep PCAL read, enable, Ping, transition, and
   later telemetry as separate non-chained authorizations?
10. Is any additional correction required before a future T-1c live run?

Independent source review does not authorize execution.

## Independent Review Result

Exact commit `26641f6bd106a3799976590a20ffcd3ffa29384b` received:

```text
PASS — no blocking correction
```

All four pinned hashes, 30 focused tests, and the manifest verified. The
review accepted all ten source/design questions. It added the delayed-fan
operator note above and proposed a future P0_0 emergency interruption
primitive before Stage 3 actuation.

That future reset path is recorded as an abrupt subsystem reset/fallback,
not yet as a graceful or proven-safe normal stop. It requires its own
design, output-state evidence, review, and authorization. See
`notes/claude-review-26641f6-firmware-transition-disposition-20260728.md`.
