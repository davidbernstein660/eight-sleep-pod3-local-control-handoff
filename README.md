# Eight Sleep Pod 3 Local-Control Handoff

This repository is a sanitized handoff bundle for the Eight Sleep Pod 3 SD-card local-control project. It is intended to survive the current Linux live session going away.

Start with [START_HERE.md](START_HERE.md). It is the primary resume guide for a new agent or a fresh Linux session.

This repository is private. A fresh machine must authenticate to GitHub with `gh auth login`, a PAT, or an authorized SSH key before cloning.

## Current Status

- Live commissioning checkpoint: the Pod is on hardened normal eMMC slot A
  with owner SSH and WAN isolation. Hydraulics are reconnected and the
  reservoir is filled; the gravity leak check passed, but the drained loop is
  unprimed and not pressure-tested. The Frozen communications gate is
  enabled at `fd 7f fd 77`. After the accepted R-0/R-1 stop cycle and
  post-release Ping, exactly one reviewed transition returned Frozen to
  application `1.4.122` / `d5b41de*`; the application is now running. T-1c
  passed its exact protocol evidence and
  five-minute physical watch at
  approximately `6 W`, with only the low bottom fan, no pump/water movement,
  and no leak or abnormality. A-0 then captured `5,981` bytes across `169`
  CRC-valid frames with an exact UART delta of `tx:+0 rx:+5981`. Eighteen
  autonomous updates carried plausible nonzero left/right/heatsink
  temperatures, and the firmware reported `0 reads failed out of 1200`.
  Physical state remained unchanged. One later, separately authorized S-0
  run sent only the exact two-side `enabled=0` pair, received both exact
  acknowledgements, and passed counter and physical acceptance with no
  actuation. Vendor thermal/cloud services remain masked. No Home Assistant
  bridge or enable path exists. The next work is receive-only telemetry
  decoding and bridge design, followed separately by the first-prime safety
  path. Independent
  A-0 and S-0 result reviews and verified second-copy custody are complete.
  The fixed-source, pre/post-stream-bracketed idle R-0 procedure passed
  independent review. Exactly one R0-P pre-bracket then passed with exact
  PCAL state `fd 7f fd 77`, `5,970` receive-only bytes across `169` valid
  frames, and kernel reconciliation at `tx:+0 rx:+5970`; independent R0-P
  result review passed. Exactly one separately authorized R0-W later reached
  reset-held state `fc 7f fc 77` and produced no UART byte
  immediately after reset or during the mandatory three-minute capture. The
  bottom fan stopped; current draw is approximately `6 W`, and the physical
  state remains safe. Independent R0-W result review passed. Both complete
  protected R0-P/R0-W evidence trees now have byte-identical,
  permission-preserving second-copy custody on unmounted, kernel-read-only
  `POD3BACKUP`, including a post-unmount read-only reread. R-1 is now
  complete: its exact 12-byte state chain and local checker passed, only P0_0
  changed, Port 1 stayed untouched, the boot/UART counters stayed unchanged,
  and the physical state remained safe at approximately `5 W` with both fans
  off. Independent R-1 result review passed. The blue-plus-green LED result
  supports a bounded bootloader-mode hypothesis that will be checked for
  free at the next firmware transition. R-1's complete 28-file/5,485-byte
  protected tree now has verified second-copy custody on unmounted,
  kernel-read-only `POD3BACKUP`. The fixed-source BL-0 bracketed receive-only
  bootloader procedure passed independent review after a temporal-scope
  precision correction. The fresh report identified the historically
  repeated all-four-indicator aged-idle baseline; its documentation-only
  refinement passed independent review. Exactly one later BL-0 run passed:
  PCAL stayed `fd 7f fd 77`, the fixed 180.048-second receive-only capture
  returned zero bytes, and UART TX/RX counters stayed unchanged. Independent
  result review and evidence custody passed. The fixed host SSH-wrapper
  argument/exit-status correction passed independent source review. A later
  offline identity delta removes the literal owner-key fingerprint from the
  current tree and requires a live time-limited agent signature for the
  protected local `.pub` file. Focused review passed; the Pod's
  `authorized_keys` remains the actual remote identity gate. Laptop access
  is granted for at most four hours with
  `ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519`; see
  `docs/time-limited-owner-ssh-access.md` and
  `notes/claude-review-27bbe6a-time-limited-agent-disposition-20260728.md`.
  Exactly one later authorized Ping returned one CRC-valid bootloader Pong
  with exact `tx:+5 rx:+7`, unchanged PCAL/boot/service state, and no
  physical change. Independent result review and verified second-copy
  evidence custody passed. The original separate checkpoint-bound fixed
  transition wrapper and 13 host tests passed focused source review at
  `aa19135`. A narrow offline RX-bracket correction now rejects counter
  deficits while recording timing excess and passed focused review at
  `0e12b4f`. A final offline refinement accepts and records at most `1,036`
  excess bytes, rejects a larger anomaly, and passes 17 focused tests.
  Focused review passed with no further correction at `a527fcc`. The
  separately authorized transition then passed: 37 CRC-valid frames, one
  expected Jump acceptance, exact `tx:+5 rx:+1309`, zero RX excess,
  unchanged PCAL/boot state, and a stable five-minute physical watch at
  `6 W` with only the low bottom fan. Independent result review passed after
  separately parsing all `1,309` bytes. It also surfaced one
  `FDC1004` configuration-write failure followed by cap-water
  unavailability; that finding must be dispositioned before the first prime
  but does not block receive-only HA telemetry. The same stream directly
  showed the right TEC locked on its unsatisfied pump condition, a useful
  firmware safety layer that does not replace owner-side interlocks.
  The complete 66-file/31,017-byte transition-evidence tree now has
  byte-identical, permission-preserving second-copy custody on unmounted,
  kernel-read-only `POD3BACKUP`, including a post-unmount read-only reread.
  Transition result review and custody are closed.
- Original Eight Sleep SD card: backed up earlier and physically stored away.
- Home Assistant MQTT handoff: the canonical `telemetry_only` contract and
  shared fixture were accepted by both independent reviewers and merged to
  `main` at `4745783`. Its frozen tenth draft removes Pod-owned MQTT
  Discovery, restricts
  the Pod to eight publish-only topics, and assigns raw-byte validation,
  non-restoring entities, process-session high-water/terminal-state handling,
  MQTT config-entry reload ownership (including non-recoverable
  `FAILED_UNLOAD` and distinct connection-listener/topic-subscription orphan
  handling), retained/live-positive filtering, load-bearing
  temperature-quality gating, valid startup/fault-state handling,
  exact `starting`/`synchronizing` reconnect ordering, sequence-error
  accounting, negative-latch composition with nonempty retirement
  preservation, fully primed offline/deadline new-process startup with
  complete old-session clearing, canonical diagnostic-event
  deduplication/counting, a bounded fail-closed retired-session set,
  transactional setup, and freshness enforcement to a read-only HA-owned
  custom integration. Strict executable golden wire/lifecycle fixtures now
  drive malformed-input invalidation and declared HA effects;
  bounded non-replay publishing, UART diagnostic ownership, and separate
  Pod/HA rollback gates are defined.
  Deployment remains unauthorized. The independently accepted producer
  foundation was merged to `main` at `32e75d8`: an offline-only Frozen
  parser/state core, minimal MQTT 5 publish-only packet/transport layers, and
  strict local configuration/UART/privilege boundaries. The current review
  branch adds a bounded two-thread runtime coordinator and an inert systemd
  candidate. The UART reader never waits on network work; seven
  overwrite-only state slots plus one prompt-event slot prevent replay
  queues; reconnects use a new cutoff and client; and negative availability,
  freshness, keepalive, and shutdown ordering are host-tested. Runtime,
  temperature-validity, and numeric-service-identity source gates remain
  closed, the unit is neither installed nor enabled, and no deployment
  marker or credential exists. Target inventory, installer/rollback, HA
  integration, broker/ACL, and network commissioning remain open. First
  review returned Claude `PASS` and three concrete HA-agent counterexamples.
  The first delta closed atomic cutoff capture, in-flight duplication, and
  abort-only shutdown; its review returned Claude `PASS` and one remaining HA
  timing counterexample. The current narrow cadence delta bounds socket
  handoff and protects both sides of lower-priority admission. Its review
  returned Claude `PASS WITH ONE NON-BLOCKING NOTE` on the thin idle margin
  and two HA-agent counterexamples: a discarded handoff timestamp could
  extend PUBACK time, and repeated legal slow acknowledgements could starve
  bridge status. The current fairness delta uses one authoritative handoff
  timestamp, a serviceable 3.5-second PUBACK bound, immutable
  earliest-deadline status service, a full one-second scheduling margin, and
  deadline-bounded idle waits. Its review returned Claude `PASS` and one
  HA-agent startup counterexample: the fixed preamble placed link
  `synchronizing` early enough that the first post-cutoff live link handoff
  could be 12 seconds later. The current startup-cadence delta places
  retained bridge `online` before the final non-running link
  `synchronizing` observation and inserts another unavailable
  `synchronizing` cadence barrier if a delayed first frame leaves too little
  room for the ordered bridge-running chain. Retained positive evidence
  remains powerless; both the immediate and delayed maximum-timing paths
  stay within link cadence. It awaits independent convergence review.
- Working 64 GB clone: sentinel written and recovery partition A prepared.
- Internal Pod eMMC: its pre-change stock user area, cage, EXT_CSD, and
  boot0/boot1 evidence are preserved. Gate D has deliberately converged the
  reviewed access/privacy policy onto rootfs A and B only. Returned evidence
  verifies both slots, both rollback sets, clean filesystems, and final
  relock; p3, boot regions, raw devices, partition table, U-Boot environment,
  and MCUs were not written.
- J10 hardware: terminal 3/B3 is Linux-to-Frozen and terminal 5/B1 is
  Frozen-to-Linux, both at 38400 baud. U19 beside J10 is an
  `STM32F030CCT6`; J10 is now strongly suspected to be its factory/debug/test
  header, but the remaining exact pin functions are unproven. The corrected,
  calibrated 2026-07-25 receive-only sweep covered every unresolved contact
  and found no credible 115200-baud normal-boot console output on J10.
- Console evidence: the local DTB maps `ttymxc3` to i.MX8 UART4 on SoM pins
  83/85. The newly photographed ten-contact `J7` on the removable
  `VAR-SOM-MX8M-MINI/NANO V1.3` is conclusively the SoM's processor JTAG
  header, not UART and not Free Sleep's 14-contact carrier-board J7. Other
  unpopulated carrier footprints remain unidentified.
- Current path: the reviewed on-card recovery boot completed in approximately
  13 minutes 55 seconds. Exactly one p4 run has `STATUS_SUCCESS`; selection
  evidence identifies the 15.6 GB non-removable eMMC; kernel read-only evidence
  covers the disk and p1-p3; both artifact checksums and gzip tests pass; and
  complete decompression is exactly `15634268160` bytes. Independent review
  passed. The complete 20-file/619,434,776-byte compressed backup set now has
  a second physical copy on `POD3BACKUP`; hashes and gzip tests passed before
  and after a physical reconnect. Bounded read-only image inspection is now
  complete. Coverage is complete for the eMMC user area and conventional
  boot0/boot1 regions. RPMB remains outside ordinary imaging.
- Hardware-region capture: a fixed read-only EXT_CSD helper, boot0/boot1
  capture runtime, recovery unit, dry-run-first clone installer, and host-only
  tests now exist. Independent installer review passed with no blocking
  correction. The separately authorized clone-p1 installation passed, its
  read-only post-verification passed, and independent installed-state/runbook
  review passed. The first authorized Pod run then failed safely before any
  EXT_CSD or boot-region read because `lsblk` exposes no `PKNAME` for
  `mmcblk2boot0`. Its exact `STATUS_FAILED`, log, and read-only evidence are
  preserved on p4. A source-only name-plus-sysfs parent correction, fixture
  tests, and an exact failed-state one-file repair path now pass the full
  offline suite and a real-clone no-write dry run. Independent review of
  commit `17e472f` passed with no correction required and specifically
  validated the Linux 5.4 sysfs relationship. The separately authorized
  one-file repair has now installed the corrected runtime, preserved the
  failed-v1 runtime and first-run evidence, left sector 0 and every unrelated
  reviewed payload unchanged, and returned the clone and p1-p4 to `RO=1`.
  Independent installed-state review accepted the repair. The retry
  acceptance rule now requires the exact historical failed run plus exactly
  one new successful nonce-suffixed run; timestamps and `ls -t` are not
  authoritative because the Pod RTC resets. The separately authorized retry
  then passed every local criterion. EXT_CSD is eMMC 5.1 with
  `PARTITION_CONFIG=0x00`; boot0 and boot1 are each 4 MiB of verified zeros;
  saved/source-reread hashes match; and all eMMC regions remained read-only
  before and after. Independent result review passed with no blocking
  correction. The exact 25-file/8,427,457-byte successful directory now has
  a fully verified second copy on `POD3BACKUP`; both media are read-only. See
  `notes/emmc-hardware-capture-stage-a-success-result-20260727.md` and
  `notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`.
- Stock state: A/p1 was active at capture time; B/p2 is a bootable fallback.
  The selected policy is to harden both slots and retain rollback. Stock Frank
  can locally update Frozen/Sensor firmware on a version mismatch, and no
  backup of the MCUs' current firmware exists. Mask `frank.service` outright
  for the first owner-access boot.
- Access direction: install an owner-only key in both slots. The selected
  policy retains `PermitRootLogin no`, uses one key-only `rewt` account,
  replaces the historical password hash with an unknown generated value, and
  grants only `rewt` passwordless root escalation. A source-only fixed-path
  A/B convergence/repair runtime, sealed-payload builder, dry-run-first clone
  installer, tests, and attended runbook passed initial independent review.
  The non-blocking notes were resolved offline, and the exact narrow
  hardening delta at commit `5495568` passed independent review with no
  blocking defect. The actual-input exact-clone dry run also passed with no
  write or secret leakage. Independent review of that exact checkpoint
  cleared Gate C for explicit owner authorization. The separately authorized
  Gate C clone-p1 installation has now passed, including independent local
  checks of the installed hashes, one-use arm, recovery isolation, systemd
  graph, audit evidence, unchanged immutable boundaries, and restored
  read-only state. The Pod remained off and eMMC was still stock at that
  checkpoint. See
  `notes/pod3-owner-access-gate-c-install-result-20260727.md`. Independent
  installed-clone review then passed, and the owner separately authorized the
  attended Gate D recovery boot. Gate D has now returned a local PASS with
  both slots verified and relocked. See
  `notes/pod3-owner-access-gate-d-result-20260727.md`. Independent Gate
  D/Gate E review passed with no blocking correction; both slots now carry
  the same reviewed first-access policy. See
  `notes/claude-review-21e9172-gate-d-disposition-20260727.md`. The sensitive
  Gate D rollback sets now have a byte-identical, permission-preserving second
  copy on unmounted, kernel-read-only `POD3BACKUP`; see
  `notes/pod3-owner-access-gate-d-second-copy-result-20260727.md`.
- Network state: the owner reports more than a year of successful
  MAC-scoped Firewalla blocking. Gate D verified that both slots now use the
  permanent-MAC rootfs profile, contain exactly one intended WPA-PSK profile,
  and no longer contain the historical open profile. The p3 manager/mount
  paths are masked. Gate F subsequently verified the live permanent hardware
  MAC, single active profile, reserved local address, local-only synchronized
  time, absent IPv6/DNS path, unmounted p3, and effective Firewalla isolation.
- Gate F: the first ordinary isolated-network boot from eMMC slot A passed.
  The complete presented host-key set matched the privately captured slot-A
  set; owner-key SSH as `rewt` and passwordless root escalation succeeded;
  all reviewed privacy/update/Bluetooth/thermal masks held; Frank never
  started; and neither subsystem UART was opened. The Pod remained physically
  idle at approximately 5 W. Independent review passed with no blocking
  correction. See `notes/gate-f-first-normal-boot-result-20260727.md` and
  `notes/claude-review-22acf55-gate-f-disposition-20260727.md`.
- Controller direction: Frank remains masked. B-0 used a fixed Frozen-only
  passive UART listener with no transmit-capable descriptor and is now
  complete. Offline B-1 design has selected exactly one candidate:
  `GetTemperatures` opcode `0x41`, frame `7e 01 41 94 79`. Static inspection
  of this Pod's exact bundled Frozen image found the unique `0x41` handler
  reading four temperature fields and constructing a response, while the
  retained live boot capture matches its version `1.4.122` and build
  identifier `d5b41de*`. The fixed one-write helper, laptop-side acceptance
  checker, and 25 host-only tests passed independent review at exact commit
  `50093d6` with no blocking correction. The owner then separately authorized
  one live execution. It completed mechanically with one five-byte write,
  zero response bytes, exact termios restoration, Frozen counters
  `tx:0 -> tx:5` and `rx:0 -> rx:0`, and no physical change. B-1 is complete
  and must not be retried automatically. Post-result offline analysis found
  the missing mode boundary: the local J10 boot capture says
  `Auto-jump to FW (DISABLED)`, records bootloader Pong `81 00 42`, then the
  stock jump exchange and firmware Pong `81 00 46`. Frank was masked and the
  pre-B-1 Linux TX counter was zero, so Frozen was almost certainly still in
  its bootloader when B-1 sent the application-only `0x41`. Exact application
  tracing shows `0x01` is a mode-reporting Ping rather than a session opener.
  The fixed literal-only B-2 Ping helper, strict laptop-side checker, and 25
  host-only tests passed independent review at exact commit `802bfde` with no
  blocking correction. The owner then separately authorized exactly one live
  execution. It completed mechanically with one five-byte write, exact
  termios restoration, Frozen counters `tx:5 -> tx:10` and
  `rx:0 -> rx:0`, zero UART error counters, zero response bytes, and no
  physical change. Frozen mode was not observed; B-2 is complete and must
  not be retried automatically. The bootloader command set remains unknown,
  so the accepted proposal is only replay of the exact locally observed
  `7e 01 01 dc bd` frame—not a claim that arbitrary bootloader opcodes are
  safe. No Ping retry or mode transition is authorized. See
  `notes/pod3-b2-frozen-mode-ping-result-20260727.md`.
  Read-only post-B-2 analysis then found the missing prerequisite. This Pod's
  exact Capybara bundle contains the subsystem-reset implementation, and the
  pinned OpenSleep source identifies the matching controller as a PCAL6416A
  GPIO expander on `/dev/i2c-1` at address `0x20`. Exact offline decompilation
  of this Pod's embedded vendor assemblies now maps P0_0 to Frozen reset and
  P0_1 to the separate active-low Frozen communications gate. It also proves
  that vendor initialization writes output latches `fc 3f` before directions
  `fd 31`, then pulses reset for 100 ms. OpenSleep reverses that critical
  ordering and does not deliberately program Output Port 1, so its sequence
  must not be replayed. P0_0 reset is high-Z/released in both expected steady
  states, while P0_1 communications changes from high-Z/disabled at power-on
  to output-low/enabled under the vendor configuration. Missing P0_1 enable
  was the leading cause. Separately authorized C-0 then completed
  mechanically and returned `ff 7f ff 77`. Port 0 directly shows P0_0 reset
  input/high-Z and released, with active-low P0_1 communications
  input/high-Z and disabled. The two non-default Port-1 outputs are the known
  RGB and green-debug LED controls, not thermal or hydraulic actuators. C-0
  is complete; no I2C state write, Ping retry, service start, power cycle,
  reset pulse, or mode transition is authorized. See
  `notes/claude-review-dc59d3a-b2-result-disposition-20260727.md` and
  `notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, then
  `notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
  `notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
  `notes/claude-review-72395a5-c0-disposition-20260728.md` and
  `notes/pod3-c0-pcal6416a-state-read-result-20260728.md`.
  Read-only follow-up then attributed the partial Port-1 state exactly to
  U-Boot's LED commands and established that no kernel expander gpiochip or
  driver is bound. A source-only C-1 packet permits only literal `02 fd` and
  `06 fd` writes with exact intermediate/final readback, preserving a high
  reset latch, input reset direction, and every Port-1 bit. Independent
  source review passed exact commit `9af6bf8` with no blocking correction.
  A separately authorized single run then passed the exact
  `ff 7f ff 77` -> `fd 7f ff 77` -> `fd 7f fd 77` sequence. Only P0_1
  changed, reset remained safe, Port 1 remained unchanged, and the
  communications gate is enabled. UART counters stayed `tx:10 rx:0`, and
  the approximately 5 W physical state remained unchanged. C-1 is complete;
  independent result review also passes. The unchanged, already-reviewed
  B-0 listener and B-2 Ping helpers were reused as C-2 and C-3 without
  another source review. Separately authorized C-2
  completed receive-only for 60.033 seconds with zero bytes, exact cleanup,
  unchanged UART counters, and unchanged approximately 5 W physical state.
  The result is the pre-declared inconclusive passive silence. C-2 is
  complete. Separately authorized C-3 completed exactly once, bracketed by
  exact read-only PCAL states `fd 7f fd 77`, unchanged boot ID, and
  monotonic uptime. UART counters changed by exactly `tx:+5 rx:+7`, and one
  CRC-valid response `7e 03 81 00 42 75 e0` proved the end-to-end link and
  reported Frozen bootloader mode. Physical state remained approximately
  5 W with normal LEDs, no sounds, and nothing abnormal. C-3 is complete
  and must not be repeated. No firmware transition or actuator action is
  authorized. Offline follow-up decoded the retained J10 `0x84` response as
  the exact 128-byte application header from the bundled Frozen payload,
  including matching size/CRC32 metadata, version `1.4.122`, and build
  `d5b41de*`. Because a fresh `0x04` response would not prove the current
  application body byte-for-byte, it is omitted from the live critical
  path. C-1 state is volatile. The offline post-power-cycle design is now
  complete for independent source review: cold-state proof, the fixed P0_1
  enable, bootloader Ping, and one literal-only `7e 01 10 de ad` transition
  remain separate and non-chained. Hydraulics must be restored while fully
  unpowered before that transition. P0_1 is a cold-start interlock, not the
  runtime deadman. See
  `notes/pod3-c1-frozen-communications-enable-review-20260728.md` and
  `notes/claude-review-9af6bf8-c1-disposition-20260728.md`, then
  `notes/pod3-c1-frozen-communications-enable-result-20260728.md`,
  `notes/claude-review-eaef9b1-c1-result-disposition-20260728.md`, and
  `notes/post-c1-communications-enabled-decision-tree-20260728.md`, followed
  by `notes/pod3-c2-passive-post-enable-result-20260728.md`,
  `notes/claude-review-f739be2-c2-result-disposition-20260728.md`, and
  `notes/pod3-c3-bracketed-post-enable-ping-procedure-20260728.md`, followed
  by `notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md` and
  `notes/post-c3-getfirmware-offline-analysis-20260728.md`, then
  `notes/post-c3-cold-boot-firmware-transition-design-20260728.md`.
  Independent review of exact commit `26641f6` passes with no blocking
  correction; see
  `notes/claude-review-26641f6-firmware-transition-disposition-20260728.md`.
  Telemetry-only commissioning comes
  before Home Assistant actuation. See
  `docs/local-control-commissioning-plan.md`. The exact B-0 source, eleven
  passing host-only tests, and attended procedure passed independent review
  without a blocking correction. See
  `notes/pod3-b0-passive-frozen-capture-review-20260727.md` and
  `notes/claude-review-76975c7-b0-disposition-20260727.md`. No live UART open
  occurred on the first authorized attempt: target Python stopped at a
  missing `dataclasses` import before defining or invoking the UART path. A
  dependency-free correction passed all host tests and a target import-only
  probe. Independent delta review passed with no blocking correction. The
  separately authorized B-0 run then completed successfully: 60.033 seconds,
  zero received bytes,
  258 owner checks, exact termios restoration, unchanged approximately 5 W
  physical idle state, and no UART transmission. See
  `notes/pod3-b0-first-attempt-import-failure-20260727.md` and
  `notes/claude-review-dd6cba1-b0-portability-disposition-20260727.md`, then
  `notes/pod3-b0-passive-frozen-capture-result-20260727.md`.
- B-0/B-1/B-2 conclusion: all three are complete negative observations and
  none is awaiting a retry. The B-1/B-2 TX deltas account for exactly ten
  driver-level bytes. Omitted Linux UART error fields establish zero
  framing/parity/break/overrun counters, but do not alone prove electrical
  connectivity. Exact Capybara-binary evidence plus the pinned OpenSleep
  implementation now identifies the missing out-of-band prerequisite:
  Capybara normally operates a PCAL6416A I2C GPIO expander before Frank uses
  the Frozen UART. With Capybara and Frank masked, that reset/enable sequence
  did not run. This strongly explains all three silent experiments without
  implying a failed UART or MCU. The exact vendor pin map and
  output-before-direction startup order are now recovered; the public
  OpenSleep ordering is explicitly rejected. C-0 then passed mechanically
  with `ff 7f ff 77`: reset released and P0_1 communications disabled. Its
  non-default Port-1 bits are known LED controls. This directly confirms the
  missing communications-enable state. C-1 subsequently enabled only P0_1,
  and bracketed C-3 returned the exact bootloader Pong with driver-level
  `tx:+5 rx:+7`, proving restored UART traffic end to end. C-0 through C-3
  are closed against retry. Targeted
  application tracing separately finds no
  auto-prime path, identifies `0x53` as an outbound status heartbeat, and the
  retained stock jump showed pumps/TECs/valves remaining off while a low
  bottom-fan state appeared later. T-1c subsequently reproduced the expected
  transition once: 39 CRC-valid frames, application self-identification,
  unchanged PCAL/boot instance, and a stable five-minute `6 W` physical
  watch. Wi-Fi power saving is disabled for the current boot only; the
  persistent profile still requires a symmetric reviewed A/B correction
  before long-running control. See
  `notes/post-b0-link-and-uart-counter-findings-20260727.md`,
  `notes/pod3-t1c-firmware-transition-result-20260728.md`, and
  `notes/pod3-a0-passive-application-capture-review-20260728.md`, followed
  by `notes/pod3-a0-passive-application-capture-result-20260728.md` and
  `notes/claude-review-a0-result-20260728.md`, then
  `notes/pod3-a0-second-copy-result-20260728.md`, followed by
  `notes/pod3-s0-thermal-disable-result-20260728.md`,
  `notes/claude-review-s0-result-20260728.md`, and
  `notes/pod3-s0-second-copy-result-20260728.md`.
  The exact B-1 disposition is
  `notes/claude-review-50093d6-b1-disposition-20260727.md`; the result is
  `notes/pod3-b1-single-temperature-query-result-20260727.md`; its offline
  resolution is
  `notes/post-b1-frozen-mode-and-uart-analysis-20260727.md`; the B-2 packet
  disposition and jump analysis are
  `notes/pod3-b2-frozen-mode-ping-review-20260727.md` and
  `notes/claude-review-802bfde-b2-disposition-20260727.md`, plus
  `notes/frozen-application-jump-safety-analysis-20260727.md`, then
  `notes/claude-review-dc59d3a-b2-result-disposition-20260727.md` and
  `notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, followed by
  `notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
  `notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
  `notes/claude-review-72395a5-c0-disposition-20260728.md`.
- Current physical constraint: hoses are reconnected and the reservoir is
  filled, but the deliberately drained cover/base loop is still unprimed and
  not pressure-tested. The first prime requires bounded pump intervals,
  positive pump-off checks, leak/level inspection, and owner refill pauses;
  one reservoir fill must not be assumed sufficient. Every TEC/target remains
  prohibited until valid temperature telemetry and stable full-loop
  circulation are established. See
  `notes/pod3-t1c-firmware-transition-result-20260728.md` and
  `notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.
- Privacy target: complete operation with WAN blocked, no vendor telemetry,
  cloud authentication, remote-support tunnel, or automatic update polling.
  Local NTP replaces public time sources. The recovery SD's vendor keys must
  never become an accepted network path; captured stock A/B currently have no
  authorized-key file. Vendor updates are disabled by default. Local-software
  updates, when chosen, are fetched and verified on a separate workstation
  and transferred locally. After HA telemetry and bounded control identify
  the exact local endpoints, a separately reviewed persistent Pod-local
  outbound allowlist is required before unattended use or final privacy
  acceptance. See
  `docs/privacy-and-update-policy.md`.
- No Home Assistant, MQTT, local controller, or thermal actuation exists yet.
  Live owner SSH and passwordless root escalation are now proven on hardened
  slot A. Slot B carries the same independently verified policy but has not
  yet undergone a deliberate rollback-boot acceptance test.

## Prepared Clone State

The clone has been modified on partition A only:

- `factory-reset.service` masked to `/dev/null`.
- `multi-user.target.wants/factory-reset.service` removed.
- completed `pod3-recovery-backup.service` payload preserved but its wants
  link disabled;
- `disable-serialgetty.service` masked to `/dev/null`.
- `sysinit.target.wants/disable-serialgetty.service` removed.
- `serial-getty@ttymxc3.service` enabled.
- `serial-getty@ttymxc3.service.d/override.conf` installed for recovery-only root autologin.
- corrected `pod3-emmc-hardware-capture.service` runtime and fixed EXT_CSD
  helper preserved, with its completed Stage A wants link now removed; the
  failed-v1 runtime is preserved in the repair audit;
- the reviewed owner-access recovery tree and root-only sealed payload
  preserved, with `CONSUMED` replacing the one-use `ARMED` record and no
  owner wants link remaining;
- recovery Wi-Fi, networkd service/socket, wpa_supplicant, SSH socket,
  Bluetooth entry points, resolved entry points, and their D-Bus aliases
  masked to `/dev/null`; and
- `/dev/mmcblk2p3 /cage` constrained to `noauto,ro,noload 0 0`.

Read-only audit found that recovery `/etc/fstab` automatically fscked/mounted
eMMC cage before the old backup unit started. The independently reviewed
clone-only refresh completed at `20260726T030546Z`. The fixed on-card
replacement then completed at `20260726T081635Z`: rollback copies and
before/after hashes are preserved, the runtime is bound to exact clone p4,
and the card is again kernel-locked read-only. See
`notes/oncard-backup-payload-refresh-result-20260726.md`.

Manifest on the clone:

```text
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
/mnt/podA/opt/eight-local/backups/20260726T081635Z-backup-refresh/manifest.txt
/mnt/podA/opt/eight-local/backups/20260727T023540Z-hardware-capture-install/
/mnt/podA/opt/eight-local/backups/20260727T041258Z-hardware-capture-parent-fix/
/mnt/podA/opt/eight-local/backups/20260727T164304Z-owner-access-initial-e182d67f/
```

The failed first-run evidence is on clone p4 under
`eight-pod3-hardware-region-capture/20210324T102521Z-118d9cc2/`.
The successful corrected run is beside it under
`eight-pod3-hardware-region-capture/20210324T102521Z-baf9a577/`.

## Hard Stop

The backup-only recovery boot is complete. Do not repeat it or perform a
normal Pod boot while the modified clone is installed. Before any later boot
or eMMC change:

- The completed corrected receive-only results have been reviewed; J10 is not
  the accessible UART4 console under the tested normal-boot conditions.
- The backup-first patch and
  `notes/backup-first-recovery-procedure-review-20260726.md` have been
  independently reviewed.
- The exact sentinel content, card size, partition UUIDs, factory-reset mask,
  refreshed backup payload, exact `noauto,ro,noload 0 0` eMMC-cage fstab
  entry, and post-write read-only state have been verified offline.
- Do not connect CP2102N TX to either side of the active J10 Frozen link.
- The external `POD3BACKUP` volume remains a laptop-side evidence/archive
  target, but cannot enumerate under the current recovery DTB. The replacement
  on-card partition implementation and no-write dry run are complete. The
  authorized Phase-1 attempt failed at archive hashing after a real USB
  disconnect. A later cooled full-speed read proves its full-length file is
  byte-correct. The authorized journal recovery later succeeded, but the
  mandatory post-repair full hash triggered a second USB disconnect under
  active cooling. The owner accepted proceeding without that full-prefix gate.
  The SanDisk was not required for the Pod boot. It was later reused under a
  separate bounded authorization for a 619 MB second copy, which passed all
  checks before and after reconnect. Exact p4 creation, audit preservation,
  and the fixed partition-A payload refresh are complete and verified.
- Two-device custody and bounded read-only image inspection are complete.
  The access-only A/B hardening payload and attended runbook passed source
  review, Gate C installation, and independent installed-state review. Gate D
  then completed with a local PASS and passed independent result review.
  Gate F subsequently passed; do not repeat it merely to reconfirm access.
  Keep the historical SanDisk reliability limitation in force for sustained
  decompression or workspace use.
- The reviewed read-only capture of `mmcblk2boot0`, `mmcblk2boot1`, and
  relevant EXT_CSD boot-selection evidence is complete and independently
  accepted.
  Both boot regions are all-zero and disabled by `PARTITION_CONFIG=0x00`;
  RPMB remains outside ordinary image coverage. The raw result has verified
  two-device custody. Do not repeat Stage A. Gate C installed-state review
  passed; Gate D/Gate E is complete and independently accepted.

The first recovery boot failed safely before target mount: the active DTB
disables both USB controllers, so the external thumb drive never enumerated.
Recovery Linux booted, factory reset did not run, and eMMC was not mounted.
See `notes/first-recovery-boot-result-20260726.md`. Do not repeat the same USB
procedure or mount eMMC read-write.

The corrected second boot then wrote the read-only eMMC backup to clone p4 and
passed laptop-side verification. See
`notes/oncard-emmc-backup-result-20260726.md`. Keep p4 read-only and do not
commit or paste its sensitive contents.

The complete compressed run was subsequently copied to `POD3BACKUP` and
independently reverified after reconnect. See
`notes/sandisk-secondary-backup-copy-result-20260726.md`.

## Sensitive Data Warning

Do not commit or paste the full forensics report directory. It may contain `/etc/shadow`, SSH keys, Wi-Fi/provisioning material, and device identity. This bundle intentionally includes only redacted notes and scripts.

Sensitive local report path that should remain uncommitted:

```text
/home/ubuntu/eight-pod3-forensics-20260701-074825Z
```

If that report is lost with the live session, regenerate it read-only with `scripts/inspect_pod3_clone.sh` after mounting the clone read-only. Do not commit the regenerated report.

For extra resilience, keep an offline copy of this sanitized handoff repo on a USB drive. Do not copy the full forensics report, images, or secrets into that offline handoff copy.

## Included Files

- `START_HERE.md` - primary resume guide and fresh-session procedure.
- `SESSION_PAUSE_STATUS.md` - exact pause state and GitHub state.
- `PUSH_SCOPE.md` - intended GitHub commit scope and exclusions.
- `recovery/` - exact, restorable 512-byte pre-p4 clone sector 0 encoded as
  base64, matching `sfdisk` evidence, verification instructions, and hard
  restore gate.
- `docs/eight-sleep-pod3-local-control-plan.md` - main plan and current state.
- `docs/privacy-and-update-policy.md` - mandatory WAN isolation, telemetry and
  remote-access removal, secrets handling, offline update flow, and acceptance
  tests.
- `notes/offline-stock-image-inspection-plan-20260726.md` - bounded questions,
  source-handling rules, and risk tiers for offline analysis.
- `notes/offline-stock-image-inspection-results-20260726.md` - authoritative
  stock A/B, owner-access, network, MCU-update, subsystem-map, and local bridge
  findings.
- `notes/claude-review-3133292-disposition-20260727.md` - independently checked
  review disposition, accepted first-boot corrections, and corrections to the
  NetworkManager, opensleep, service-list, and restore claims.
- `notes/emmc-restore-design-20260726.md` - non-executed eMMC user-area
  restore design, hardware-region limitation, and strict source/target
  verification.
- `notes/emmc-hardware-region-capture-design-20260727.md` - fixed read-only
  EXT_CSD and boot0/boot1 capture boundary, Stage A artifacts, Stage B
  pre-write gates, and review questions.
- `notes/emmc-hardware-capture-installer-review-20260727.md` - exact clone
  gates, bounded p1 write window, recovery-network masks, rollback evidence,
  reproduced dry run, and installer review questions.
- `notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`
  - exact failed-run evidence, root cause, corrected sysfs identity gate,
  one-file clone-repair boundary, tests, dry-run result, and review questions.
- `notes/claude-review-17e472f-disposition-20260727.md` - independent PASS on
  the Linux 5.4 parent topology, runtime boundaries, fixture accuracy,
  one-file repair scope, blind-failure architecture, and restore follow-up.
- `notes/emmc-hardware-capture-parent-fix-install-result-20260727.md` -
  authorized one-file repair execution, installed hashes, persistent audit,
  preserved failed-run evidence, and the execution-time review boundary.
- `notes/claude-review-f13e919-disposition-20260727.md` - independent
  installed-state PASS, partition-A change sweep, final media state, and the
  corrected two-directory retry acceptance rule.
- `notes/emmc-hardware-capture-stage-a-success-result-20260727.md` -
  authorized successful retry, exact artifacts and hashes, EXT_CSD decode,
  all-zero boot regions, read-only evidence, and restore-scope conclusion.
- `notes/claude-review-b3d67a7-disposition-20260727.md` - independent
  no-blocker acceptance, nonce/status reasoning, permission boundary, and
  state-specific restore condition.
- `notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md` -
  authorized 8.43 MB raw-evidence copy, exact media gates, full comparison,
  post-write filesystem check, and final read-only state.
- `notes/isolated-network-validation-checklist-20260726.md` - owner-run
  firewall acceptance gate before the first modified normal boot.
- `notes/firewalla-network-state-and-device-gates-20260726.md` - selected
  MAC-scoped Firewalla boundary and the resulting permanent-MAC, profile, SSH,
  repair, and first-boot requirements.
- `notes/pod3-forensics-findings-20260701.md` - redacted evidence summary.
- `notes/j10-physical-access-20260714.md` - baseline physical-access evidence,
  J10 coordinate system, and Wi-Fi alternative.
- `notes/hardware-bringup-and-j10-findings-20260722.md` - current hardware
  troubleshooting, verified fixture map, capture matrix, and protocol finding.
- `notes/j10-measurement-procedure-review-20260725.md` - post-review measurement
  and evidence gates, including the console-versus-Wi-Fi decision.
- `notes/unpowered-dmm-characterization-worksheet-20260725.md` - bounded
  externally unpowered resistance worksheet.
- `notes/j10-powered-receive-sweep-procedure-20260725.md` - corrected,
  calibrated receive-only J10 sweep and recovery-button separation.
- `notes/j10-corrected-receive-sweep-results-20260725.md` - completed sweep
  evidence, capture matrix, limits, and isolated-Wi-Fi next-path decision.
- `notes/j7-variscite-jtag-identification-20260726.md` - official
  identification of the removable SoM's ten-pin J7 as processor JTAG and
  comparison with Free Sleep's different 14-contact carrier-board J7.
- `notes/backup-first-recovery-procedure-review-20260726.md` - independent
  backup-template audit, reliability patch, review questions, and proposed
  physical sequence.
- `notes/oncard-backup-partition-procedure-review-20260726.md` - exact
  two-phase clone-prefix rescue and partition-4 implementation, runtime
  identity gates, no-write results, Phase-1 approval state, and current
  Phase-2 follow-up review questions.
- `notes/phase1-prefix-backup-attempt-20260726.md` - exact authorized Phase-1
  attempt, USB-disconnect evidence, failed-artifact state, independent source
  hash, cooled full-speed verification, accepted journal recovery, second USB
  disconnect, and current hard stop.
- `notes/sector0-only-p4-continuation-20260726.md` - authoritative owner-
  accepted continuation, safe-stop/rollback record, and completed exact p4.
- `notes/oncard-backup-payload-refresh-result-20260726.md` - authorized
  partition-A refresh scope, exact hashes, and offline verification.
- `notes/oncard-emmc-backup-result-20260726.md` - completed recovery run,
  persistent status, exact artifact verification, raw-image header check, and
  post-backup safety boundary.
- `notes/oncard-recovery-boot-led-observations-20260726.md` - observed
  recovery-boot indicators and their correlation with the persistent
  completion time.
- `notes/pod3-oncard-backup-physical-runbook-20260726.md` - second
  recovery-boot physical gates, proven button path, observation policy, and
  completed post-halt verification procedure.
- `scripts/calibrate_cp2102n_loopback.py` - off-board byte-for-byte adapter
  loopback calibration.
- `scripts/capture_uart_rx.py` - raw receive-only capture with metadata and no
  serial transmission.
- `scripts/inspect_pod3_clone.sh` - read-only clone forensics collector.
- `scripts/mark_clone_sentinel.sh` - first clone-only sentinel writer.
- `scripts/prepare_recovery_sd_first_root.sh` - recovery SD preparation
  generator plus a dry-run-first mode that refreshes only the backup payload
  on an already-prepared clone.
- `scripts/prepare_oncard_backup_partition.sh` - fixed-identity, two-phase
  host tool for rescuing the complete clone prefix before adding and formatting
  only the reviewed fourth backup-staging partition.
- `scripts/prepare_emmc_hardware_capture.sh` - dry-run-first, exact-identity
  clone-p1 installer for the separately reviewed read-only Stage A payload,
  including a pinned one-file repair path for the exact failed-v1 state.
- `tests/test_oncard_backup_safety.sh` and
  `tests/test_recovery_backup_template.sh` - sparse-MBR arithmetic/byte-scope
  test and rendered-runtime safety-invariant test.
- `tests/test_prepare_emmc_hardware_capture.sh` - installer identity,
  write-window, mask, ordering, and forbidden-primitive invariants.
- `tests/test_mmc_hardware_region_identity.sh` - positive and negative
  synthetic-sysfs fixtures for the boot0/boot1-to-parent identity gate.
- `docs/home-assistant-mqtt-contract.md` - accepted canonical
  `telemetry_only` MQTT topics, schemas, retained-negative availability,
  HA-owned read-only integration, security, compatibility, and deployment
  boundaries.
- `docs/full-owner-home-assistant-experience-vision.md` - durable owner
  product direction for a polished dedicated bed UI, complete validated
  observability, advanced local control, and guided maintenance without
  weakening the current telemetry-only or safety boundaries.
- `fixtures/mqtt/pod3-telemetry-v1-golden.json` - canonical valid and
  deliberately invalid cross-repository MQTT wire-byte and state-machine
  fixtures.
- `tests/test_home_assistant_mqtt_contract.py` - host-only contract/fixture
  byte-envelope, schema, boundary, scenario, consistency, and secret checks.
- `scripts/pod3_telemetry_bridge_core.py` - dependency-free receive-side
  Frozen framing, sanitized decoding, freshness state, and wire-payload core;
  numeric temperature validity defaults fail closed.
- `scripts/pod3_mqtt5_publish_only.py` and
  `scripts/pod3_mqtt5_transport.py` - minimal MQTT 5 QoS-1 publish-only codec
  and bounded plain IPv4 transport with no application receive/subscription
  surface.
- `scripts/pod3_telemetry_platform.py` - strict root-only deployment-file,
  exact read-only UART, ownership, restoration, and permanent privilege-drop
  boundary; numeric service IDs remain unselected.
- `scripts/pod3_telemetry_runtime.py` - deliberately gated two-thread
  receive/publish coordinator with bounded latest-state slots, reconnect
  cutoff, freshness, keepalive, and fail-closed shutdown.
- `systemd/pod3-telemetry.service` - inert, uninstalled service candidate
  requiring a separately reviewed enable marker and allowing only read
  access to the Frozen UART.
- `tests/test_pod3_telemetry_bridge_core.py`,
  `tests/test_pod3_mqtt5_publish_only.py`,
  `tests/test_pod3_mqtt5_transport.py`, and
  `tests/test_pod3_telemetry_platform.py`, plus
  `tests/test_pod3_telemetry_runtime.py` - offline capability, protocol,
  freshness, privacy, timeout, configuration, concurrency, UART, lifecycle,
  and privilege tests.
- `notes/pod3-telemetry-first-implementation-slice-review-20260729.md` -
  exact bounded review packet for the deliberately non-deployable first
  producer slice, including the temperature-envelope decision and reviewer
  split.
- `notes/pod3-telemetry-runtime-slice-review-20260729.md` - bounded review
  packet for the still-nondeployable coordinator/service slice, including
  exact concurrency, freshness, reconnect, shutdown, and reviewer questions.
- `notes/pod3-telemetry-runtime-review-delta-20260729.md` - narrow correction
  packet for atomic cutoff capture, deadline-ordered heartbeat publication,
  and abort-only failed shutdown after the first runtime review.
- `notes/pod3-telemetry-runtime-cadence-review-delta-20260729.md` - second
  narrow correction packet for the remaining ten-second link-cadence
  counterexample and its explicit socket-handoff bound.
- `notes/pod3-telemetry-runtime-fairness-review-delta-20260729.md` - third
  narrow correction packet for one authoritative handoff/PUBACK timestamp,
  serviceable multi-status fairness under repeated slow acknowledgements,
  immutable status deadlines, and deadline-bounded idle wakeups.
- `notes/pod3-telemetry-runtime-startup-cadence-review-delta-20260729.md` -
  fourth narrow correction packet incorporating all five sequential startup
  publications into the link-cadence proof without weakening retained
  negative or fresh-evidence gates.
- `notes/home-assistant-mqtt-contract-review-delta-20260729.md` - bounded
  second-round packet reconciling Claude's UART-ownership finding and the
  HA `2026.7.1` blocking corrections.
- `notes/home-assistant-mqtt-contract-consolidated-review-20260729.md` -
  third-round full-contract packet for the HA-owned integration pivot.
- `notes/home-assistant-mqtt-contract-fourth-draft-review-20260729.md` -
  fourth-round packet for non-restoring diagnostic entities, raw-byte
  validation, tuple/status anti-rollback, and transactional HA setup.
- `notes/home-assistant-mqtt-contract-fifth-draft-review-20260729.md` -
  fifth-round packet for MQTT-client reload ownership, process-session
  high-water preservation, terminal/armed tuple recovery, and executable
  coordinator/lifecycle scenario oracles.
- `notes/home-assistant-mqtt-contract-sixth-draft-review-20260729.md` -
  sixth-round packet for non-recoverable MQTT unload failure, link/application
  frame regressions, temperature/event session high-water coverage, strict
  scenario expectations, and lifecycle failure injection.
- `notes/home-assistant-mqtt-contract-seventh-draft-review-20260729.md` -
  seventh-round packet for executable retained-positive filtering, malformed
  and negative HA effects, the independent temperature-quality gate, and the
  distinct global connection-listener detach-failure continuation.
- `notes/home-assistant-mqtt-contract-eighth-draft-review-20260729.md` -
  eighth-round packet for diagnostic sequence accounting, valid non-running
  state execution, retained/live edge coverage, and the 64-entry
  retired-session fail-closed boundary.
- `notes/home-assistant-mqtt-contract-ninth-draft-review-20260729.md` -
  ninth-round packet for online-after-offline latch preservation,
  offline/deadline new-process startup, primed fault clearing, and
  diagnostic-event deduplication/rejection accounting.
- `notes/home-assistant-mqtt-contract-tenth-draft-review-20260729.md` -
  convergence packet for nonempty retired-set preservation, fully primed
  old-session clearing, isolated event rejection/state preservation, and the
  bounded final-review criterion.
- `NEXT_PHYSICAL_STEPS.md` - physical prep and first boot checklist.
- `MANIFEST.sha256` - hashes of included handoff files.
