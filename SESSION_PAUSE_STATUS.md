# Session Pause Status - Updated 2026-07-29

## Superseding Checkpoint — 2026-07-30

The 2026-07-29 checkpoint below is retained as chronology and is no longer
the current physical state. The Pod is powered off after attended hydraulic
work. Two bounded primes stopped cleanly. A later source-frozen ten-minute
prime was manually stopped at roughly four minutes after the assistant and
owner lost shared timing context; no leak or post-power-off abnormality was
found. Apparent both-side circulation remains unresolved, so no temperature
actuation may follow. Later D-1 preflight attempts reached no prime action.
They confirmed p3 unmounted and exposed that its kernel read-only flag is
boot-volatile; the contained correction records that value without gating
the UART-only operation.

Direct Frozen UART remains the active architecture; Frank is deferred.
Offline D-1 source is now contained for review, but no live action is
authorized. Its operator-visible handoff requires continuous reservoir
watch and immediate Pod power removal if the level approaches the pump
inlet, followed by a top-up before any further prime. Resume from:

```text
START_HERE.md
docs/local-control-architecture-realignment-20260730.md
notes/pod3-d1-bounded-prime-offline-review-20260730.md
```

This repository preserves the sanitized state after the first powered J10
characterization. For a fresh agent or Linux session, read `START_HERE.md`
first.

## Authoritative Latest Checkpoint

This section supersedes older “p4 absent,” “payload pending,” and SanDisk
retry language retained later as chronology.

- Current live checkpoint: the Pod is on hardened normal eMMC slot A with
  owner SSH, WAN isolation, the corrected normal-boot carrier, and runtime
  Wi-Fi power saving disabled for this boot. Hydraulics are reconnected and
  the reservoir is filled; a five-minute unpowered gravity check passed, but
  the drained loop is unprimed and not pressure-tested. The Frozen
  communications gate is enabled at PCAL state `fd 7f fd 77`. After the
  accepted R-0/R-1 stop cycle and post-release Ping, exactly one reviewed
  transition returned Frozen to application `1.4.122` / `d5b41de*`; the
  application is now running. T-1c passed its exact
  transition evidence and five-minute physical watch at
  approximately `6 W`, with only the low bottom fan, no pump/water motion,
  and no leak or abnormality. A-0 then completed one fixed three-minute
  receive-only application capture: `5,981` bytes, `169` CRC-valid frames,
  exact `tx:+0 rx:+5981`, 18 plausible nonzero temperature updates, and
  `0 reads failed out of 1200`. Physical state remained unchanged. Frank,
  DAC, Capybara, Defibrillator, Bluetooth, MCU updates, and vendor/cloud
  services remain masked. No Home Assistant bridge or actuation path exists.
  Independent result review accepted A-0, and its protected raw evidence now
  has verified second-copy custody on `POD3BACKUP`. Fixed S-0 two-side
  thermal-disable and separate R-0/R-1 reset hold/release source, checkers,
  and 24 focused host tests are now implemented offline. Exact commit
  `26bddf7` received a deep first-principles PASS; its five non-blocking
  findings are incorporated in exact commit `8476d61`, which received a
  second independent PASS. Exactly one separately authorized S-0 run then
  passed: one 18-byte write, one exact disabled acknowledgement per side,
  `tx:+18 rx:+1111`, raw byte/counter equality, unchanged boot, restored
  termios, and physical acceptance at approximately `7 W` with no pump,
  water movement, leak, heat, smell, or abnormal sound. Prime cancel and
  prime start source remain absent. Correct-base follow-up identifies
  `0x53` byte 1 as prime-active and distinguishes exact `0x52` start from
  `0x52 0x01` cancel. See
  `notes/stop-before-first-actuation-design-20260728.md` and
  `notes/pre-actuation-stop-controls-source-review-20260728.md`, plus
  `notes/claude-review-26bddf7-pre-actuation-stop-controls-disposition-20260728.md`
  and
  `notes/claude-review-8476d61-pre-actuation-delta-disposition-20260728.md`.
  Read `notes/pod3-s0-thermal-disable-result-20260728.md` and
  `notes/claude-review-s0-result-20260728.md`. Independent result review
  passed, including separate parsing of every raw byte. The complete
  15-file/3,587-byte protected S-0 tree now has byte-identical,
  permission-preserving second-copy custody on unmounted, kernel-read-only
  `POD3BACKUP`; see
  `notes/pod3-s0-second-copy-result-20260728.md`. The next possible live gate
  is now specified in
  `notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md`. That
  fixed-source procedure passed independent review; see
  `notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`. It
  separates a non-mutating R0-P C-0/A-0 pre-bracket from a later separately
  authorized R0-W reset hold plus mandatory post-bracket. Exactly one R0-P
  is now complete and passed: `fd 7f fd 77`, `5,970` receive-only bytes,
  `169` valid frames, exact `tx:+0 rx:+5970`, unchanged boot, and unchanged
  physical state. Independent result review passed with no blocking
  correction; see `notes/pod3-r0p-prebracket-result-20260728.md` and
  `notes/claude-review-5d5a927-r0p-disposition-20260728.md`. Exactly one
  later R0-W reset hold reached `fc 7f fc 77`; no UART byte arrived
  immediately after reset or during the mandatory 180-second capture; the
  bottom fan stopped; and the physical state remained safe at approximately
  `6 W`. See `notes/pod3-r0w-idle-reset-hold-result-20260728.md`. Frozen
  remains held in reset. Independent R0-W review passed with no blocking
  correction; see
  `notes/claude-review-24bc8fc-r0w-disposition-20260728.md`. Both protected
  R0-P/R0-W evidence trees now have verified, permission-preserving
  second-copy custody on unmounted, kernel-read-only `POD3BACKUP`; see
  `notes/pod3-r0p-r0w-second-copy-result-20260728.md`. Exactly one later R-1
  passed its exact 12-byte state chain and physical acceptance at
  approximately `5 W`, with both fans and hydraulics off; see
  `notes/pod3-r1-reset-release-result-20260728.md`. Independent R-1 result
  review passed; see
  `notes/claude-review-9bf09be-r1-disposition-20260728.md`. Its complete
  28-file/5,485-byte protected tree now has verified second-copy custody on
  unmounted, kernel-read-only `POD3BACKUP`; see
  `notes/pod3-r1-second-copy-result-20260728.md`. A fresh physical report and
  separately authorized BL-0 bracketed receive-only bootloader observation
  are next. Independent procedure review passed with its precision
  correction incorporated; see
  `notes/claude-review-131081e-bl0-disposition-20260728.md`. Ping remains
  later and separate. The fresh physical report established a stable,
  historically repeated aged-idle baseline, and its documentation
  refinement passed independent review. Exactly one later BL-0 run passed
  with zero UART bytes, unchanged counters, byte-identical PCAL brackets,
  and safe physical state; see
  `notes/pod3-bl0-bracketed-bootloader-passive-result-20260728.md`.
  Independent result review passed; see
  `notes/claude-review-736ead0-bl0-result-disposition-20260728.md`. Evidence
  custody is now complete; see
  `notes/pod3-bl0-second-copy-result-20260728.md`. The host SSH-wrapper
  correction passed independent source review; see
  `notes/pod3-fixed-bracketed-ping-wrapper-review-20260728.md` and
  `notes/claude-review-710bd4d-ping-wrapper-disposition-20260728.md`.
  A later offline-only identity delta removes the literal owner-key
  fingerprint from the current Git tree, selects the protected local `.pub`
  file, and requires a live time-limited agent signature. Focused independent
  review passed; the Pod's `authorized_keys` remains the authoritative remote
  identity gate. See
  `notes/claude-review-27bbe6a-time-limited-agent-disposition-20260728.md`.
  The access command is
  `ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519`.
  Exactly one later separately authorized Ping passed with one CRC-valid
  bootloader Pong, exact `tx:+5 rx:+7`, unchanged PCAL/boot/service state,
  and no physical change. See
  `notes/pod3-reviewed-bootloader-ping-result-20260728.md`. Independent
  result review passed; see
  `notes/claude-review-0705b45-ping-result-disposition-20260728.md`.
  Verified second-copy Ping-evidence custody is complete; `POD3BACKUP` is
  unmounted, kernel read-only, and safe to unplug. The original separate
  checkpoint-bound transition wrapper and 13 host tests passed focused
  source review at `aa19135`; see
  `notes/claude-review-aa19135-transition-wrapper-disposition-20260728.md`.
  A narrow offline RX-bracket correction now rejects counter deficits while
  recording positive timing excess and passed focused review at `0e12b4f`.
  A final offline refinement accepts and records at most `1,036` excess
  bytes, rejects a larger anomaly, and passes 17 focused tests. Focused
  review passed with no further correction at `a527fcc`; see
  `notes/claude-review-a527fcc-transition-rx-ceiling-disposition-20260728.md`.
  Exactly one later authorized transition then passed: 37 CRC-valid frames,
  one expected Jump acceptance, exact `tx:+5 rx:+1309`, zero RX excess,
  unchanged PCAL/boot state, and a stable five-minute physical watch at
  `6 W` with only the low bottom fan. See
  `notes/pod3-reviewed-firmware-transition-result-20260728.md`. Independent
  result review passed and separately surfaced an FDC1004
  configuration-write failure followed by cap-water unavailability. That
  finding is a first-prime design input, not a receive-only telemetry
  blocker. The same raw stream directly showed the right TEC locked on its
  unsatisfied pump condition; do not generalize that single observed
  interlock into complete TEC safety coverage. See
  `notes/claude-review-7e072f7-firmware-transition-result-disposition-20260728.md`.
  The complete 66-file/31,017-byte transition-evidence tree now has verified
  second-copy custody on unmounted, kernel-read-only `POD3BACKUP`; see
  `notes/pod3-reviewed-firmware-transition-second-copy-result-20260728.md`.
  Transition result review and custody are closed. No further live step is
  currently authorized.
- The canonical Home Assistant `telemetry_only` contract/fixture received
  independent final PASS dispositions and was owner-authorized/merged at
  `4745783`. The independently accepted first producer foundation was then
  owner-authorized/merged at `32e75d8`. The current offline branch adds the
  bounded reader/publisher coordinator, overwrite-only state/event slots,
  reconnect cutoff and fresh-client lifecycle, monotonic freshness,
  negotiated keepalive, ordered negative shutdown, and an inert systemd
  candidate. Runtime approval, temperature validity, and numeric service IDs
  remain closed/unset. The unit is uninstalled and disabled; no HA, broker,
  network, credential, or Pod state changed. First runtime review returned
  Claude `PASS` and three concrete HA-agent counterexamples. The first
  offline delta closed atomic cutoff capture, heartbeat in-flight ownership,
  and abort-only incomplete shutdown; its review returned Claude `PASS` and
  one remaining HA cadence counterexample. The current narrow delta adds a
  bounded socket handoff and two-stage link admission. Its review returned a
  Claude non-blocking idle-margin note and two HA counterexamples: cadence
  and PUBACK used different post-handoff samples, and repeated accepted slow
  acknowledgements could permanently starve bridge status. The current
  offline fairness delta anchors both clocks to one handoff timestamp,
  narrows accepted PUBACK to a schedulable 3.5 seconds, preserves status
  deadlines across latest-state overwrites, uses earliest-deadline service,
  and bounds idle waits by the next release. Its review returned Claude
  `PASS` and one HA startup-cadence counterexample in the fixed preamble. The
  current startup delta publishes retained bridge `online` before the final
  non-running link `synchronizing` status and inserts an unavailable
  synchronizing cadence barrier when a delayed first frame reaches the
  protected link tail. Retained positive evidence remains unable to establish
  HA readiness; both the exact reported path and its delayed-frame
  composition remain inside cadence. It awaits convergence review.
- The attended on-card recovery-button boot completed successfully on
  2026-07-26. Exactly one p4 run contains `STATUS_SUCCESS` and contains
  neither `STATUS_IN_PROGRESS` nor `STATUS_FAILED`.
- Runtime evidence selected non-removable eMMC `/dev/mmcblk2` as the source,
  clone p4 `/dev/mmcblk1p4` as the target, and retained kernel read-only flags
  on eMMC and p1-p3.
- Both portable artifact checksums and both `gzip -t` checks pass. Full
  laptop-side stream decompression of the stock image is exactly
  `15634268160` bytes, matching both the selected device size and runtime
  `dd` count.
- The raw image has a valid MBR with three contiguous Linux partitions ending
  at the exact captured-device byte length. No filesystem from the raw image
  was mounted during laptop-side verification.
- Coverage correction: `/dev/mmcblk2` is the complete eMMC user area. The
  separate 4 MiB boot0 and boot1 regions and EXT_CSD configuration have now
  also been captured and source-reread read-only. RPMB remains an
  authenticated region outside ordinary imaging.
- A fixed, read-only EXT_CSD helper, boot0/boot1 capture runtime, systemd unit,
  dry-run-first clone installer, and host-only safety tests now exist in the
  repo. Independent installer review passed with no blocking correction.
  Stage A was then installed on clone p1 under separate authorization; its
  persistent audit and independent read-only post-verification passed.
  Independent installed-state/runbook review passed after correcting timing
  and the Bluetooth boundary. The first authorized Pod run then failed safely
  before invoking the helper or reading either boot region: the recovery
  kernel returned no `lsblk PKNAME` for `/dev/mmcblk2boot0`. Exact failure and
  eMMC read-only evidence are preserved on p4. A corrected name-plus-sysfs
  identity gate, synthetic fixtures, and exact one-file repair path pass the
  complete offline suite and a real-clone no-write dry run. Independent
  correction review passed and confirmed the Linux 5.4 parent topology. The
  separately authorized one-file repair then installed the corrected runtime,
  preserved the failed-v1 runtime and exact first-run evidence, left sector 0
  and all unrelated reviewed files unchanged, and returned the whole clone
  and p1-p4 to `RO=1`. Read
  `notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`.
  The execution result is
  `notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`.
  Independent installed-state review accepted the repair and found no further
  offline check required. It corrected the retry verification rule to require
  the exact historical failed run plus exactly one new successful
  nonce-suffixed run; see
  `notes/claude-review-f13e919-disposition-20260727.md`. The separately
  authorized retry then passed every local criterion. The new run has
  `STATUS_SUCCESS`/`CAPTURE_COMPLETE`, exact hashes and source rereads,
  before/after RO evidence, `PARTITION_CONFIG=0x00`, and two all-zero 4 MiB
  boot regions. See
  `notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.
  Independent result review passed with no blocking correction. The exact
  25-file/8,427,457-byte successful directory was then copied and fully
  reverified on `POD3BACKUP`. Both media are kernel read-only. Do not repeat
  Stage A.
- Clone sector 0 and the 4096-byte raw U-Boot environment range at `0x400000`
  are unchanged from their verified pre-run hashes.
- The captured logs contain no MMC, I/O, timeout, or ext4 error. The only tar
  warnings are two Unix-domain sockets correctly ignored.
- The modified clone is now on the laptop, with the whole card and p1-p4
  kernel read-only, p1/p4 mounted read-only (`norecovery`), and p2/p3
  unmounted.
- Independent review of
  `notes/oncard-emmc-backup-result-20260726.md` passed. Complete-journal and
  small superblock-header follow-up checks also pass with the limits recorded
  there.
- The complete successful run now has a verified second physical copy at
  `POD3BACKUP/eight-pod3-emmc-backup-copy-20260726`. Exact 20-file and
  619,434,776-byte counts, both portable hashes, both gzip tests, and every
  source/destination file hash passed before and after physical reconnect.
- Bounded read-only image inspection is complete. It is documented in
  `notes/offline-stock-image-inspection-results-20260726.md`; no source media
  was modified.
- A/p1 was active at capture time with high confidence. B/p2 is a complete
  bootable stock fallback. The named privacy decision is to harden both slots
  equivalently and retain rollback.
- The first-access decision is now concrete: retain `PermitRootLogin no`,
  install exactly one owner key for `rewt`, replace the historical `rewt`
  password hash with an unknown generated value, and grant only `rewt`
  passwordless escalation to root through the existing
  `/etc/sudoers.d/50-rewt`.
- The complete source-only owner-access packet, bounded initial/repair
  convergence runtime, dry-run-first clone installer, exact templates,
  tests, and physical runbook are ready for independent review. Both exact
  stock slots accepted the target `visudo`, effective `sudo`, `sshd`,
  NetworkManager, and systemd checks; the installer also passed a no-write
  dry run against the real clone. Claude passed exact commit `4d402f9` with
  non-blocking notes. Read-only firewall, `eight-kernel`, and wait-online
  checks are complete; the narrow safe-parent and direct-executable-hash delta
  at exact commit `5495568` then passed independent review with no blocking
  defect. The actual-input exact-clone dry run subsequently returned
  `initial-ready` and `dry-run PASS; no files were written`; no secret value
  appeared, no sealed temp remained, and no access change is installed or
  armed. See
  `notes/pod3-owner-access-actual-input-dry-run-result-20260727.md`.
  Independent review of exact checkpoint `3831b20` confirmed no reviewed
  source changed, reverified the untouched clone/secret boundary, and cleared
  Gate C for explicit owner authorization. See
  `notes/claude-review-3831b20-disposition-20260727.md`.
- The owner then explicitly authorized Gate C. The exact reviewed installer
  wrote clone p1 only, installed the sealed owner-access tree and recovery
  isolation masks, removed the completed Stage A wants link, created the
  owner wants link last, and exited `0` with no `CRITICAL` output.
  Independent post-write checks verify the one-use initial arm, exact
  installed-source hashes, manifest-bound sealed payload, systemd graph,
  isolation masks, persistent audit evidence, unchanged sector 0/fstab, and
  `RO=1` on the whole clone and p1-p4. The Pod remained off and eMMC was not
  accessed. See
  `notes/pod3-owner-access-gate-c-install-result-20260727.md`.
- Independent inspection of exact checkpoint `b7e126c` and the armed clone
  then passed with no blocking correction. It confirmed source identity,
  intended-only p1 writes, the intact unspent arm, rollback evidence,
  isolation, secret containment, unchanged sector 0/fstab, and restored
  read-only state. The reviewer did not authorize a boot. The owner
  subsequently provided separate authorization for Gate D Pod power and
  bounded eMMC convergence. See
  `notes/claude-review-b7e126c-gate-c-disposition-20260727.md`.
- The attended Gate D boot then completed with exactly one
  `STATUS_SUCCESS`/`ACCESS_POLICY_COMPLETE` run. The arm is consumed and the
  owner wants link is absent. Both A/B rollback sets, stored pre-state hashes,
  mutation/desired-state records, target `visudo`/sudo/SSH/NetworkManager
  validation, host-key evidence, preen and final read-only filesystem checks,
  operation ordering, and final eMMC/boot-region protections pass. p3,
  boot0/boot1, raw devices, partition table, U-Boot environment, and MCUs were
  not written. The stock backups and Stage A prerequisites reverify after the
  run. See `notes/pod3-owner-access-gate-d-result-20260727.md`.
- Independent Gate D/Gate E review passed with no blocking correction. It
  confirmed the returned status, backup prerequisites, symmetric A/B
  rollback, target-tool evidence, filesystem integrity, negative write
  boundaries, arm consumption, and final relock. Both slots now carry the
  same first-access policy, closing the unhardened-A/B-fallback privacy
  exposure. See
  `notes/claude-review-21e9172-gate-d-disposition-20260727.md`.
- The owner then authorized a bounded second copy of the sensitive Gate D
  run. Its 66 files and 150,705 regular-file bytes now have byte-identical,
  permission-preserving custody on clone p4 and `POD3BACKUP`. Every file is
  mode `0600`, every directory is mode `0700`, and ownership is `root:root`.
  `POD3BACKUP` was unmounted and returned to kernel read-only after
  verification. See
  `notes/pod3-owner-access-gate-d-second-copy-result-20260727.md`.
- The owner reports that existing Firewalla MAC-scoped rules have blocked
  millions of Eight Sleep-domain requests for more than a year. The Pod group
  blocks WAN and lateral traffic; a temporary admin-laptop TCP 8822 allow and
  an existing DHCP reservation support first access.
- The original saved p3 NetworkManager profile had no MAC override. Gate D
  installed the reviewed rootfs profile with
  `cloned-mac-address=permanent`, and desired-state verification confirms
  exactly one profile in both slots with the historical SSID-less open block
  removed.
- Before first networked boot, the reviewed disabled-by-default recovery
  action has converged the fixed A/B access/network paths and disarmed. Its
  repair mode remains available but is not armed.
- Stock `frankenfirmware` has confirmed version-dependent local update paths
  for Frozen and Sensor, and no backup of the MCUs' currently running firmware
  exists. Gate D masked `frank.service` in both slots; Gate F live-confirmed
  it masked/inactive with zero current-boot journal lines and no subsystem
  UART owner.
- Gate D verified that both slots now mask the p3 manager/mount path, redirect
  NetworkManager to a rootfs keyfile directory, and contain exactly the
  intended permanent-MAC profile. Gate F live-confirmed those properties,
  exactly one active Wi-Fi profile, no IPv6/DNS path, synchronized local NTP,
  and zero p3 mount events.
- Gate F completed on hardened normal eMMC slot A. The host-key set matched
  the private slot-A baseline; key-only `rewt` SSH and passwordless root
  succeeded; all 45 system and three user masks held; and Firewalla confirmed
  the permanent device identity and current WAN/vendor blocking. The Pod was
  physically idle at approximately 5 W with no abnormality. See
  `notes/gate-f-first-normal-boot-result-20260727.md`.
- The selected first telemetry direction is the capability-minimized custom
  UART path. Stock Frank/`dac.sock` remains parked until its automatic MCU
  update behavior can be bounded. No bridge, service unmask, I2C enable,
  firmware transition, or actuation code has run. See
  `docs/local-control-commissioning-plan.md`.
- B-0 is now closed after an accepted 60.033-second receive-only Frozen
  observation returned zero bytes with exact termios restoration and no
  physical change. Read-only follow-up found Frozen UART counters
  `tx:0 rx:0` with no nonzero error indication; this is consistent with
  silence but does not prove end-to-end RX delivery. Wi-Fi power saving is
  live and left at the profile default. Its symmetric A/B correction is a
  separately reviewed future reliability change, not a live-session tweak.
  Opcode `0x40`, including disabled payloads, remains excluded from B-1.
  See `notes/pod3-b0-passive-frozen-capture-result-20260727.md` and
  `notes/post-b0-link-and-uart-counter-findings-20260727.md`.
- Offline B-1 design has one exact candidate: `GetTemperatures` opcode
  `0x41`, frame `7e 01 41 94 79`. Read-only inspection of this Pod's bundled
  Frozen payload found its unique dispatcher branch reading four temperature
  fields and constructing a response. The live J10 boot capture and bundled
  image both identify version `1.4.122` and build `d5b41de*`. A fixed
  one-write/no-retry helper, dual quiet gates, conservative transmit-state
  failure evidence, laptop-side acceptance checker, and 25 host fixtures
  passed independent review at exact commit `50093d6` with no blocking
  correction. The owner then authorized exactly one live invocation. It
  completed with one five-byte write, zero response bytes, exact cleanup,
  `tx:0 -> tx:5`, `rx:0 -> rx:0`, and no physical change. B-1 is complete
  and must not be retried automatically. See
  `notes/pod3-b1-single-temperature-query-review-20260727.md` and
  `notes/claude-review-50093d6-b1-disposition-20260727.md`, then
  `notes/pod3-b1-single-temperature-query-result-20260727.md`.
- Post-B-1 offline analysis found the mode boundary that the query packet
  lacked. The retained J10 boot capture reports
  `Auto-jump to FW (DISABLED)`, bootloader Pong `81 00 42`, the stock
  jump-to-firmware response/diagnostic, and later firmware Pong `81 00 46`.
  Frank was masked and the pre-B-1 Frozen TX counter was zero, so the
  application-only `0x41` was almost certainly sent while Frozen remained in
  its bootloader. Exact application disassembly shows `0x01` is only a
  mode-reporting Ping and does not unlock or initialize the already-enabled
  application receive dispatcher. The smallest proposed next diagnostic is a
  one-shot Ping. Its literal-only helper, acceptance checker, and 25 host
  tests passed independent review at exact commit `802bfde` with no blocking
  correction. The owner then authorized exactly one execution. It completed
  mechanically with one five-byte write, exact cleanup, `tx:5 -> tx:10`,
  `rx:0 -> rx:0`, zero UART error counters, zero response bytes, and no
  physical change. Frozen mode remained unobserved. B-2 is complete and
  closed against automatic retry. The bootloader
  command set remains unknown; the scope is only exact replay of the locally
  observed Ping. Targeted application tracing separately finds no auto-prime
  path, identifies `0x53` as MCU-to-host status, and corroborates a safe stock
  startup apart from a later low bottom fan. This narrows but does not
  authorize `JumpToFirmware`. See
  `notes/post-b1-frozen-mode-and-uart-analysis-20260727.md`,
  `notes/pod3-b2-frozen-mode-ping-review-20260727.md`, and
  `notes/claude-review-802bfde-b2-disposition-20260727.md`, plus
  `notes/frozen-application-jump-safety-analysis-20260727.md`, then
  `notes/pod3-b2-frozen-mode-ping-result-20260727.md`.
- Read-only post-B-2 inspection resolved the missing startup prerequisite by
  converging exact live-binary evidence with pinned OpenSleep source. Stock
  Capybara owns an out-of-band subsystem reset/enable path through a
  PCAL6416A I2C GPIO expander on `/dev/i2c-1` address `0x20`, and Frank waits
  for Capybara readiness before using the UART. Because both services are
  masked, B-0/B-1/B-2 ran without that sequence. This is the leading
  explanation for all three silent runs; a power cycle alone is no longer a
  useful diagnostic. Separately authorized C-0 subsequently read the exact
  Output and Configuration pairs and returned `ff 7f ff 77`. Port 0 directly
  establishes reset input/high-Z and released, with active-low
  communications input/high-Z and disabled. No I2C state write, UART retry,
  service start, power cycle, reset pulse, or transition is authorized.
- Exact offline extraction and decompilation of this Pod's embedded Capybara
  assemblies then recovered the vendor map and ordering: P0_0 is Frozen
  reset, P0_1 is the active-low Frozen communications gate, output latches
  `fc 3f` precede directions `fd 31`, and reset is pulsed output-low for
  100 ms before returning to input/high-Z. OpenSleep's public sequence
  configures directions first and must not be replayed. P0_0 reset is
  high-Z/released in both expected steady states; P0_1 communications is the
  missing enable. C-0 passed mechanically. Its two non-default Port-1 outputs
  are the known RGB and green-debug LED controls, not thermal or hydraulic
  actuators. C-0 is complete and closed against automatic retry. See
  `notes/claude-review-dc59d3a-b2-result-disposition-20260727.md` and
  `notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, then
  `notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
  `notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
  `notes/claude-review-72395a5-c0-disposition-20260728.md` and
  `notes/pod3-c0-pcal6416a-state-read-result-20260728.md`.
- Read-only post-C-0 checks attribute Port 1 exactly to U-Boot commands:
  Output `0x7f`, Configuration `0x77`, followed by Port-0 Configuration
  reset to `0xff`. No kernel `1-0020` device, pca953x-family gpiochip, or
  expander driver is bound. Source-only C-1 now permits only fixed writes
  `02 fd`, then `06 fd`, with exact preimage/intermediate/final gates and
  Port 1 structurally unreachable. Nineteen focused tests and the real
  target's import/argument-rejection probe pass. Independent source review
  passed exact commit `9af6bf8` with no blocking correction. A fresh
  physical report and separate owner authorization then gated one live C-1
  invocation. It passed the exact `ff 7f ff 77` -> `fd 7f ff 77` ->
  `fd 7f fd 77` sequence; only P0_1 changed, reset remained safe, Port 1
  remained unchanged, and communications is now enabled. Frozen UART
  counters remained `tx:10 rx:0`, and physical state remained approximately
  5 W with normal LEDs, no sounds, and nothing abnormal. C-1 is complete.
  Independent result review accepted the complete chain with no blocking
  correction. The unchanged, already-reviewed B-0 listener and B-2 Ping
  helpers were reused as C-2 and C-3 without another source-review cycle.
  Each live experiment required its own physical report and authorization.
  The owner separately authorized
  C-2; its receive-only run completed for 60.033 seconds with
  zero bytes, exact cleanup, unchanged `tx:10 rx:0` counters, and unchanged
  approximately 5 W physical state. C-2 is the pre-declared inconclusive
  passive-silence outcome and is now complete. After its own fresh physical
  report and explicit authorization, C-3 completed exactly once. PCAL state
  was `fd 7f fd 77` before and after, boot ID was unchanged, uptime increased
  monotonically, and UART counters changed exactly `tx:+5 rx:+7`. One
  CRC-valid response `7e 03 81 00 42 75 e0` proved the end-to-end link and
  reported Frozen bootloader mode. Post-run state remained approximately
  5 W with normal LEDs, no sounds, and nothing abnormal. C-3 is complete and
  must not be repeated. Offline follow-up decoded the retained J10 `0x84`
  response as success plus the exact 128-byte application header from the
  bundled Frozen payload. It carries matching application size/CRC32
  metadata, version `1.4.122`, and build `d5b41de*`, not bootloader version
  `1.0.0`. A live `0x04` query is omitted because it cannot prove the
  current application body byte-for-byte. C-1 state is volatile. The
  post-power-cycle chain subsequently completed as separate authorizations:
  cold-state proof `ff 7f ff 77`, fixed P0_1 enable to `fd 7f fd 77`,
  CRC-valid bootloader Pong, and one literal-only `7e 01 10 de ad`
  transition. Hydraulics were restored while fully unpowered, the reservoir
  was filled, and the gravity leak check passed before T-1c. T-1c then
  received 1,410 bytes across 39 valid frames, including application
  self-identification `1.4.122` / `d5b41de*`; its five-minute watch stayed at
  approximately `6 W` with only the expected low bottom fan and no hydraulic
  motion or abnormality. P0_1 is a cold-start interlock, not a runtime
  deadman; persistent startup remains deferred. A-0 subsequently completed
  one independently reviewed, fixed three-minute receive-only application
  capture with no UART transmit path. It returned `169` CRC-valid frames,
  including 18 autonomous nonzero temperature updates, with exact
  `tx:+0 rx:+5981` accounting and no physical change. No follow-on command
  was sent.
  See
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
  `notes/post-c3-cold-boot-firmware-transition-design-20260728.md` and
  `notes/claude-review-26641f6-firmware-transition-disposition-20260728.md`,
  followed by `notes/pod3-t1c-firmware-transition-result-20260728.md`,
  `notes/claude-review-t1c-result-20260728.md`, and
  `notes/pod3-a0-passive-application-capture-review-20260728.md`, followed
  by `notes/pod3-a0-passive-application-capture-result-20260728.md`.
- The Pod is currently powered in its accepted owner-controlled,
  non-actuating application state. Gate D/Gate E is independently accepted
  and its rollback evidence has verified two-device custody. `POD3BACKUP`
  remains unmounted and kernel read-only.
- The no-SD Gate F assumption was wrong for this unit. The original was
  identified and preserved; the separately reviewed and authorized
  exact-range correction restored its pristine `mmcdev/mmcblk=2` environment
  onto the factory-reset-masked, disarmed modified clone. The 4 KiB
  postimage, full 8 MiB byte scope, partition table, sector 0, archive custody,
  and final RO state all verify. That clone is now the reviewed normal-boot
  carrier. Gate F later used that clone with no button held and passed
  independent review without a blocking correction. An unexpected future
  recovery-button boot can still rewrite the carrier environment back to SD
  selection, so recheck the environment before a retry if the recovery path
  is ever entered.
- The final architecture must satisfy
  `docs/privacy-and-update-policy.md`: full function with WAN blocked, no
  vendor telemetry/cloud/remote-access path, owner-only local access, and
  manually approved locally transferred updates.
- The privacy gate requires local-only NTP with public fallbacks neutralized,
  secret handling of backup artifacts, and a default of no vendor updates.
  Scope correction: the three existing vendor SSH keys are in the recovery
  SD rootfs; neither captured stock eMMC slot has an authorized-key file.
- Gate D suppressed the confirmed `frankenfirmware` version-dependent local
  Frozen/Sensor update path before any normal eMMC boot.
- The owner waived the unreliable full-prefix prerequisite and accepted the
  committed exact 512-byte sector-0 rollback basis.
- The first authorized p4 attempt stopped before `mkfs` when physical-device
  `sfdisk` normalized legacy CHS bytes in p1–p3.
- The exact pre-p4 sector was restored and verified, the implementation was
  changed to a preconstructed bounded sector, and the authorized retry
  created exact p4 successfully.
- p4 identity, marker, filesystem, audit checksums, live MBR equality, and
  read-only `e2fsck` all pass.
- The fixed on-card partition-A payload refresh completed at
  `20260726T081635Z` and passed offline verification. Installed backup-script
  SHA-256 is
  `869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579`.
- The historical pre-boot p4/payload state below is retained for chronology;
  it is superseded by the successful run above.

## 2026-07-25 Review Update

- Claude independently reviewed the first proposed procedure with disposition
  `APPROVE WITH CHANGES`. Its STM32-header interpretation remains a hypothesis.
- A later first-principles audit corrected the resulting overreach: because
  the old sweep omitted terminals 4, 6, and 7, that evidence alone could not
  exclude a J10 console.
- Gate 0 has now run read-only. Every retained J10 evidence hash verifies, and
  the missing-terminal gap is confirmed.
- The resulting corrected procedure,
  `notes/j10-powered-receive-sweep-procedure-20260725.md`, completed
  successfully; its conclusions are in
  `notes/j10-corrected-receive-sweep-results-20260725.md`.
- Photographs identify U19 beside J10 as an `STM32F030CCT6`. J10 is now treated
  as likely to be the STM32/Frozen factory-debug/test header, but its unassigned
  pins remain unproven.
- Photographs show two unpopulated four-hole groups near
  `RST`/`SD`/`SW4`/`BOOT` and a four-pad J150 footprint on the i.MX8 side.
  These are physical-console candidates, not assigned UART headers.
- The J10 resistance-to-ground matrix is complete. Photo-dependent probing of
  other candidate footprints was stopped rather than guessing pad locations.
- The Klein MM420 diode mode is excluded because the official manual specifies
  up to 3.9 V open-circuit and 1.8 mA test current.
- Direct continuity to SoM pins 83/85 is deferred until suitable fine probes,
  exact connector orientation, and a separate reviewed procedure are available.
- The corrected receive-only sweep is complete. Off-board loopback passed at
  all three tested baud rates, the terminal-5 end-to-end positive control
  produced 215 CRC-valid frames, and every unresolved J10 contact was captured.
- No credible 115200-baud normal-boot console stream was found on J10. The
  physical-console hunt is closed; do not repeat it merely to reconfirm the
  negative result.
- Two new photographs show a ten-contact `J7` on the removable
  `VAR-SOM-MX8M-MINI/NANO V1.3`. The official Variscite datasheet identifies
  that exact top-left footprint as processor JTAG: VREF, TMS, three grounds,
  TCK, TDO, TDI, TRST, and POR. It contains no UART signals.
- Free Sleep's TC2070/921600 path uses a different 14-contact carrier-board
  `J7` on photographed board `625-00022 Rev-1.4`. No matching footprint is
  visible on the complete component-side photographs of this project's
  `230-00030 Rev-10.7-PRD` board.
- OpenSleep independently corroborates the Frozen MCU part, function, and
  38400-baud link, but its own background file contradicts itself about
  `/dev/ttymxc0` versus `/dev/ttymxc2`. Later per-slot inspection resolved the
  local mapping as Sensor `/dev/ttymxc0`, Frozen `/dev/ttymxc2`; opensleep's
  manager source matches that mapping.
- The Variscite connector table independently confirms SoM pin 83 as
  `UART4_RXD`, pin 85 as `UART4_TXD`, and UART logic as 3.3 V LVCMOS. Pins
  89 and 95 are nearby grounds useful for checking a correctly oriented pin
  count, but ground continuity alone cannot uniquely identify pin 89 because
  the connector contains many ground contacts.

## 2026-07-26 Backup-First Update

- The next milestone is now the read-only eMMC backup, not a blind recovery
  Wi-Fi modifier.
- The existing recovery template was independently audited. It contains no
  eMMC write command, but its blind-completion behavior needed hardening.
- Repo-side changes now add persistent status and logs, portable checksum
  files, complete error checking, `iflag=fullblock`, capacity preflight,
  mounted-eMMC refusal, a verified kernel-only read-only lock on eMMC and its
  partitions, runtime evidence, clean backup-target unmount, and a
  clean-poweroff request after either completion or handled failure.
- The systemd unit now has `TimeoutStartSec=infinity`; the earlier unit could
  otherwise have inherited a platform startup timeout shorter than a 14.6 GiB
  compressed backup.
- A new `--refresh-prepared-backup` mode updates the backup script/unit and
  changes only the recovery SD's `/dev/mmcblk2p3 /cage` fstab entry to
  `noauto,ro,noload 0 0`, after checking the sentinel content and
  destructive-service masks.
- Read-only inspection found the old fstab entry was
  `nofail,noatime,discard 0 2`. Because the backup unit starts after
  `local-fs.target`, that could fsck or mount eMMC cage before the script's
  kernel read-only lock. The reviewed clone refresh corrected it to the exact
  safe policy.
- The recovery image has Bash 5.1, coreutils 8.32, gzip 1.10, util-linux
  2.36.2, and systemd 247.6. The critical commands are native package
  binaries and the required options are present.
- The rear-button U-Boot branch calls `saveenv`. Recovery
  `/etc/fw_env.config` and a direct read of the environment sector at clone
  offset `0x400000` established a pre-boot hash. The first physical boot
  changed that exact clone sector and decoded values now select
  `mmcdev/mmcblk=1`; `saveenv` wrote the SD clone for this unit. No `silent`
  variable was found.
- Mocked success, failure, checksum, capacity, and mounted-eMMC refusal tests
  pass. No physical Pod block device was accessed.
- Full audit and proposed procedure:
  `notes/backup-first-recovery-procedure-review-20260726.md`.
- The approved external-target clone refresh completed at
  `20260726T030546Z`. Its installed script, unit, and safe fstab entry matched
  that reviewed payload; rollback copies and before/after hashes are in
  `/opt/eight-local/backups/20260726T030546Z-backup-refresh/`.
- The clone is attached to the laptop as `/dev/sdc`, kernel-locked read-only,
  with A/B/cage mounted `ro,norecovery`.
- Before the authorized attempt, `POD3BACKUP` was attached as `/dev/sdb`,
  kernel-locked read-only, and mounted `ro,norecovery`.
- The first recovery-button boot completed a clean early-failure shutdown;
  see `notes/first-recovery-boot-result-20260726.md`.
- The active DTB disables both USB controllers, so the external target cannot
  enumerate in recovery Linux.
- The exact two-phase on-card replacement is implemented in
  `scripts/prepare_oncard_backup_partition.sh`. Its actual-device `plan` and
  `prefix-backup` dry runs pass without changing either disk.
- Sparse-MBR byte-scope/arithmetic tests and rendered-runtime identity/
  no-eMMC-write tests pass.
- No verified full-prefix rescue exists; this is an accepted historical
  limitation. Exact p4 and its fixed on-card payload now exist and verify.
- Independent follow-up review approved Phase 1; the owner later authorized
  its first execution.
- The same review found two Phase-2 code-path issues: handled cleanup failures
  were not promoted to a non-zero result, and whole-disk write access lasted
  longer than the one `sfdisk` command required. Both are corrected and covered
  by the strengthened mock test.
- A later live-kernel guard test exposed a further Phase-2 defect not modeled
  by that mock: setting a child partition writable is ineffective while its
  parent disk remains read-only. At that point Phase 2 was withheld pending a
  correction.
- The historical pre-correction Phase-2 dry run failed closed because no
  prefix rescue existed. Clone and archive remained kernel read-only, and the
  clone retained only p1/p2/p3.
- The owner then authorized Phase 1 only. Its exact 13,570,670,592-byte copy
  completed, but the SanDisk `POD3BACKUP` device electrically disconnected
  during the first archive hash and automatically re-enumerated one second
  later.
- The script failed non-zero before any checksum, MBR/table evidence, or
  `PREFIX_BACKUP_VERIFIED` marker. A later cooled full-speed read verified the
  full-length file's bytes, but it remains an incomplete Phase-1 artifact.
- The archive was initially re-locked read-only and left unmounted. A
  read-only, no-journal-replay check found stale free-space counters after the
  interrupted journal.
- A fresh exact read of the kernel-read-only clone produced source SHA-256
  `18d3004e81ec8507235f8023a957b600246c060df3591608e8fa7effd6b6d1ea`
  without error. See `notes/phase1-prefix-backup-attempt-20260726.md`.
- After cooling and adding active airflow, an unthrottled 13,570,670,592-byte
  read of the failed archive image completed at about 147 MB/s with the exact
  same SHA-256 and no USB reset. The image bytes are valid; the filesystem and
  missing evidence are not yet recovered.
- Both raw J10 evidence sets and both sanitized handoff copies were copied
  read-only to the uncommitted live-session safety directory
  `/home/ubuntu/pod3backup-pre-repair-safety-SH5c5adm`; its 69 source files
  pass the generated local `SHA256SUMS`.
- Before any archive repair, the exact 512-byte clone sector 0 and matching
  pre-p4 `sfdisk` dump were captured read-only, inspected, verified, and
  committed under `recovery/`. This places the critical MBR-only recovery
  artifact in durable custody independent of `POD3BACKUP`.
- The owner then authorized filesystem recovery only. A first narrower guard
  attempt stopped before `e2fsck` because this kernel kept the child partition
  effectively read-only while its parent disk was read-only. Both devices
  were verified read-only afterward.
- The reviewed disk-plus-partition write window then ran `e2fsck -f -p`.
  Journal recovery returned accepted exit 1; both devices were re-locked; an
  immediate unmounted `e2fsck -f -n` completed all passes with exit 0.
- The mandatory post-repair full image hash then failed at 6,983,516,160 bytes
  when the SanDisk physically disconnected a second time, despite active
  cooling. It re-enumerated and was immediately returned to unmounted,
  kernel-read-only state.
- No Phase-1 finalization ran. The second disconnect rejects the SanDisk as a
  reliable continued workflow target. It also proved the then-current Phase-2
  parent/child read-only sequencing required correction.
- The owner then explicitly waived the full 13.57 GB prefix prerequisite and
  accepted the committed exact sector-0 artifact as the recovery basis.
- The p4 implementation now removes `POD3BACKUP` from plan/create/verify,
  keeps the parent writable through the exact p4 operation while preserving
  p1–p3 as individually read-only, and stores before/after audit evidence
  inside p4.
- Both repository safety suites pass. Actual-clone `plan` and `create-stage`
  dry runs pass. A kernel-flag-only actual-clone probe proved the parent can
  be writable while p1–p3 remain individually and mount-level read-only, and
  cleanup returned all devices read-only.
- Exact p4 creation and the fixed partition-A payload refresh have completed
  under explicit authorization.

## GitHub Remote

- Repository: `davidbernstein660/eight-sleep-pod3-local-control-handoff`
- URL: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
- Visibility: private
- Default branch: `main`
- Fresh sessions must authenticate before cloning.
- Commit `a63b931` contains the corrected J10/J7 checkpoint.
- The backup-first hardening checkpoint beginning at commit `8cacf84` is
  pushed to `origin/main`; use `git log -1` for the latest follow-up commit.

## Physical Pause State

- Pod is powered off. No Pod serial capture is running.
- Original Eight Sleep SD card remains physically stored and untouched.
- Prepared 64 GB recovery clone remains the only working SD. It is currently
  attached to the laptop as `/dev/sdc`; the card and all four partitions
  report kernel read-only. Cage is mounted at `/mnt/podCage` and p4 at
  `/mnt/podStage`, both `ro,norecovery`; p1/p2 are unmounted. Do not remove
  the clone until p3 and p4 are explicitly unmounted and the device state is
  rechecked.
- Pod eMMC remains stock under the controlled Linux path and is now captured
  as a verified compressed image on clone p4. No eMMC filesystem was mounted
  before the raw image; afterward, p3 alone was temporarily mounted
  `ro,noload` under verified kernel read-only flags for the convenience cage
  archive.
- STM32 firmware is untouched.
- Modified recovery SD was button-booted for the successful on-card backup.
  The control-board indicators went dark at about 15 minutes; upstream power
  was removed after five further minutes with the board indicators steadily
  dark.
- The physical clone has exact verified p4 and the fixed on-card runtime
  payload. Its latest refresh manifest is
  `/opt/eight-local/backups/20260726T081635Z-backup-refresh/manifest.txt`.
- The complete TC2050/Schmalz/CP2102N fixture has been removed from the Pod.
- The corrected receive-only sweep is complete. No Pod serial capture is
  running, normal Pod power is disconnected, every Pod LED is dark, and the
  CP2102N USB cable is unplugged.
- CP2102N tests were receive-only. `TXD`, `3V`, and `5V` must remain unwired.
- In the current live Linux session, the CP2102N enumerates by stable USB
  serial; ModemManager is runtime-masked so it cannot probe the adapter.
- `POD3BACKUP` is attached as `/dev/sdb`, unmounted, and kernel read-only. Its
  historical failed Phase-1 artifact remains incomplete and distinct from the
  verified eMMC, Stage A, and Gate D copies. Do not use the SanDisk as the
  only long-term custody location or as a sustained decompression workspace.

## New Hardware Findings

- A loose SD card in the control-board slot caused the observed no-boot state:
  repeated clicking, stable `12.10 V`, and no normal board LED. Reseating it
  restored the normal LED sequence and stopped the clicking.
- The TC2050-IDC and ST-HDR-2-5-FT fit and all ten contact paths are continuity-
  mapped. A4 maps to terminal 9 and is confirmed ground.
- The nominal 5.1 kOhm receive-only series resistor measured `5.07 kOhm`.
- Terminal 3/B3 carries valid Linux-to-Frozen-MCU command frames at
  `38400 8N1`. CRCs validate and `0x40` frames match set-target-temperature
  commands for both sides.
- Terminal 5/B1 carries the Frozen-to-Linux return direction at 38400. The
  corrected 6,405-byte positive control contains 215 valid frames and no
  invalid or trailing bytes.
- Corrected 115200 captures found zero bytes on terminals 1, 2, 6, and 7; one
  isolated `0x00` on terminals 4 and 10; and the reproducible 841-`0x00`
  terminal-8 artifact. None is credible console output.
- Terminal 8 reproduced the historical count of 841 zero bytes, including at
  the old 921600 decoder rate. Identical hashes merely confirm that equal-size
  all-zero files have the same content; they add no timing evidence. Its
  measured 6.7-ohm unpowered resistance to ground strongly excludes an
  ordinary UART TX and suggests a low-impedance or rail-related net, but does
  not assign its exact function.
- The exact local DTB routes logical `ttymxc3` through i.MX8 UART4; Variscite's
  datasheet maps UART4 RX/TX to SoM pins 83/85. Their carrier-board breakout is
  physically unresolved, but the completed calibrated sweep found no UART4
  console transmit stream on J10.

Full sanitized evidence and the test matrix are in
`notes/j10-corrected-receive-sweep-results-20260725.md`.

## Prepared Clone Summary

Partition A changes already written to the working clone:

- `factory-reset.service` masked and its multi-user wants link removed.
- completed `pod3-recovery-backup.service` payload preserved but disabled;
- `disable-serialgetty.service` masked and its sysinit wants link removed.
- `serial-getty@ttymxc3.service` enabled with recovery-only root autologin.
- corrected Stage A runtime, fixed EXT_CSD helper, and capture unit installed;
  the failed-v1 runtime is preserved in the repair audit;
- only the capture unit enabled;
- recovery Wi-Fi, networkd service/socket, wpa_supplicant, SSH socket, and
  networkd's D-Bus alias masked; and
- the eMMC-cage fstab entry fixed at `noauto,ro,noload 0 0`.

The first Stage A attempt is recorded on p4 as an exact handled failure. The
parent-identity correction and separately authorized one-file p1 repair are
complete, locally verified, and independently accepted. Do not button-boot
the clone again until the retry receives another explicit authorization.

Clone identity:

```text
CLONE_TOKEN_20260701T084019Z_2a1b2995
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
/mnt/podA/opt/eight-local/backups/20260726T081635Z-backup-refresh/manifest.txt
/mnt/podA/opt/eight-local/backups/20260727T023540Z-hardware-capture-install/
/mnt/podA/opt/eight-local/backups/20260727T041258Z-hardware-capture-parent-fix/
```

## Durable And Regenerable State

Durable:

- Original SD: physical golden master.
- Modified clone: sentinel plus partition-A recovery changes.
- This private GitHub repository: sanitized docs and scripts.
- Prepared `POD3BACKUP` USB: ext4 label plus marker, and an offline sanitized
  handoff copy from the earlier checkpoint.
- Raw J10 captures plus the exact DTB/DTS are preserved on `POD3BACKUP` under
  `evidence/j10-20260722/`; its `SHA256SUMS` verification passes.
- Corrected loopback, raw captures, JSON metadata, and checksums are preserved
  under `POD3BACKUP/evidence/j10-20260725-corrected/`.
- A separate sanitized current handoff copy is preserved at
  `POD3BACKUP/handoff-copy/eight-sleep-pod3-local-control-handoff-20260725-corrected/`;
  every entry in its `MANIFEST.sha256` verifies.

Regenerable and intentionally not committed:

- Full SD forensics report via `scripts/inspect_pod3_clone.sh`.
- Raw J10 captures and board photographs.
- GitHub CLI credentials via `gh auth login`.

## Next Step

The corrected J10 sweep is closed. Do not repeat it merely to reconfirm the
negative result.

Completed: first-attempt diagnosis, fixture removal, clone/archive
re-identification, exact p4 arithmetic, two-phase host implementation,
actual-device no-write plan/prefix dry runs, and mock MBR/runtime tests.

Next:

1. Treat Stage A, Gate D/Gate E, carrier correction, and Gate F as complete.
2. Treat independent Gate F acceptance and raw carrier environment stability
   as complete.
3. Preserve the first B-0 attempt as a safe pre-open import failure:
   target Python lacked `dataclasses`, raw output is empty, and no UART path
   was defined or invoked.
4. Treat the independent PASS on the dependency-free correction as complete.
   The separately authorized retry completed successfully for 60.033 seconds
   with zero bytes, exact termios restoration, 258 owner checks, and no
   physical change.
5. Treat B-0, B-1, and B-2 as complete negative observations. B-1 and B-2
   transmitted exactly ten reviewed bytes in total and received zero; do not
   repeat them.
6. Preserve C-0 through C-3 and T-1c as completed, non-repeat experiments.
   The cold-state preimage, P0_1 enable, bootloader Pong, exact firmware
   transition, application identity, and five-minute physical state are all
   evidenced. Do not substitute a power cycle, Ping retry, service start,
   reset pulse, `0x04`, or another `JumpToFirmware`.
7. Preserve A-0 as a completed, non-repeat receive-only experiment. Its
   exact UART accounting, framing, temperature ranges, and physical
   acceptance are recorded in
   `notes/pod3-a0-passive-application-capture-result-20260728.md`.
8. Preserve the accepted independent A-0 result review and completed
   second-copy custody in `notes/claude-review-a0-result-20260728.md` and
   `notes/pod3-a0-second-copy-result-20260728.md`. Review and freeze the
   current nondeployable receive-only runtime, then close target inventory,
   installer/rollback, broker/ACL, and HA read-only consumer gates in
   separately reviewed slices. Keep every Home Assistant actuation surface
   absent until normal off/reset, hydraulic, and deadman behavior are
   accepted.
9. Preserve the finding that prime is `0x52` command-gated and `0x53` is
   outbound MCU status. The hydraulic path is now reconnected and filled but
   remains unprimed and not pressure-tested. The first bounded prime must use
   positive pump-off/refill checkpoints, leak and level observation, and no
   automatic restart. Valid temperature telemetry remains mandatory before
   any TEC. See
   `notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.

The owner has provided and live-validated the isolated network. Owner SSH is
proven. No Home Assistant integration, broker provisioning, installed local
bridge, or thermal actuation exists yet.

Do not substitute a generic resistance “UART signature” or a
“most console-looking” carrier pad for direct pin-85 continuity. If the
physical route is resumed with suitable equipment, this unit's local
`baudrate=115200` evidence takes precedence over the different Free Sleep
carrier's public 921600 setting.

Follow `NEXT_PHYSICAL_STEPS.md`,
`notes/first-recovery-boot-result-20260726.md`, and the backup-first review
note. The original external-USB runbook is historical and must not be repeated
unchanged.

## Hard Stops

- Do not infer that either side of the 38400 Frozen link is an interactive
  console.
- Do not connect CP2102N TX to J10 terminals 3 or 5; both link endpoints are
  actively driven in normal operation.
- Do not repeat or extend the powered J10 sweep without a new evidence-based
  question and separately reviewed procedure.
- Do not apply MM420 diode mode to J10 or unknown console-candidate pads.
- Do not probe U19 or the SoM socket with alligator clips.
- Do not connect the CP2102N, meter, or TC2070 to the removable SoM's J7. It is
  a processor JTAG/reset header, not UART.
- Do not repeat either recovery-button backup procedure. Both backup copies
  are verified and the historical SanDisk/USB route is closed.
- Do not mount eMMC or either image read-write. The next persistent work must
  be a separately reviewed, explicitly authorized access-only payload.
