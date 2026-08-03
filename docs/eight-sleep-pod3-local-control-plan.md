# Eight Sleep Pod 3 Local Control Plan

> **Status: historical design record.** This document captures the design,
> evidence, and reasoning as of its date. Release 1 is now deployed and in
> routine use; any statement here about what is or is not deployed, or about
> the next step, is superseded. Current state is in `START_HERE.md` and
> procedure is in `docs/operations-runbook.md`.

> **Superseded planning history.** Do not resume from this document. The
> current source of truth is `START_HERE.md`, and the selected implementation
> is specified in `docs/frank-local-control-plan.md`.

This is the coding guide for taking over an Eight Sleep Pod 3 SD-card variant with a privacy-first, 100% local-control target. It incorporates the original transcript, the Claude review, and an independent public-source review performed on 2026-07-01. It is not an execution log and does not authorize writes by itself.

## Evidence Rules

Treat claims with these grades:

- `Local transcript`: directly shown by the owner's Linux output or previous commands.
- `Public source`: verified against public project source/docs or reputable writeups.
- `Strong hypothesis`: consistent across public sources, but not yet confirmed on this owner's hardware.
- `Must confirm locally`: do not act on it until reading the owner's clone/rootfs/live pod.

Claude's review contains useful warnings, but some quoted file contents were not actually read from this owner's SD card. Do not copy those details into scripts as facts. Resolve them from the clone and, later, from the live pod.

## Authoritative Live-Commissioning Update - 2026-07-29

This section supersedes older controller-readiness language retained later as
chronology. Read
`notes/pod3-a0-passive-application-capture-result-20260728.md`,
`notes/claude-review-a0-result-20260728.md`, and
`notes/pod3-a0-second-copy-result-20260728.md`, plus
`notes/pod3-s0-thermal-disable-result-20260728.md`,
`notes/claude-review-s0-result-20260728.md`, and
`notes/pod3-s0-second-copy-result-20260728.md`, followed by
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md`,
`notes/pod3-r0p-prebracket-result-20260728.md`,
`notes/pod3-r0w-idle-reset-hold-result-20260728.md`, and
`notes/pod3-r0p-r0w-second-copy-result-20260728.md`, followed by
`notes/pod3-r1-reset-release-result-20260728.md`, plus
`docs/local-control-commissioning-plan.md` before designing the next live
step.

- Gate F owner access, the cold-boot PCAL communications-enable chain, the
  R-0/R-1 stop cycle, BL-0, post-release Ping, and one later reviewed
  bootloader-to-application transition have completed. Frozen is currently
  in application `1.4.122` / `d5b41de*`, matching retained J10 evidence and
  the bundled payload inspected offline. PCAL remains parked at
  `fd 7f fd 77`.
- The hydraulic path is reconnected and the reservoir is filled, but the
  loop remains deliberately unprimed and has not yet been pressure-tested.
  No repeat Ping/transition, reset, pump, prime, TEC, target-enable, valve,
  or vendor-service command is authorized.
- The separately authorized A-0 application capture ran for 180 seconds
  through a kernel-confirmed read-only UART descriptor. It captured `5,981`
  bytes as `169` complete CRC-valid frames. The UART driver independently
  recorded `tx:+0` and `rx:+5981`, exactly matching the captured byte count,
  with no framing, parity, break, or overrun counter.
- Autonomous telemetry is sufficient to support a receive-only Home
  Assistant sensor component: the stream included stable, plausible
  temperature updates and pump/fan/solenoid/float-valve diagnostics without
  any host query. This establishes telemetry viability, not thermal-control
  safety.
- Exact semantics of the opcode-`0x41` metadata byte observed as `9` remain
  unresolved. Do not send a TEC or temperature target until its vendor-side
  handling is understood and reviewed.
- Independent result review accepted A-0. The telemetry contract and first
  producer foundation are merged; the current work remains offline review of
  a deliberately nondeployable receive-only runtime. Current runtime
  hardening binds cadence and PUBACK to one handoff timestamp, rejects broker
  acknowledgements outside the schedulable local bound, and preserves all
  status heartbeat deadlines under bounded latest-state overwrites. The fixed
  connection preamble now ends with link `synchronizing`, keeping retained
  positive evidence powerless, and a non-running synchronizing cadence
  barrier protects delayed first-frame transitions before bridge `running`.
  The complete first post-cutoff live-link chain is therefore inside the same
  cadence proof. Target deployment, the HA read-only consumer, and the first
  bounded prime/pressure test remain separate gates. Each hardware write or
  actuation remains separately reviewed and authorized.
- Exact S-0 source and delta review passed. One separately authorized idle
  run then sent only the two reviewed `enabled=0` frames, received one exact
  disabled acknowledgement per side, reconciled `tx:+18 rx:+1111`, and
  passed physical acceptance at approximately `7 W` with no hydraulic or
  thermal actuation. S-0 must not be repeated. Independent result review and
  independent raw parsing passed. Its complete 15-file/3,587-byte protected
  evidence tree now has byte-identical, permission-preserving second-copy
  custody on unmounted, kernel-read-only `POD3BACKUP`.
- The exact R-0 source is reviewed. Its fixed-source live procedure now
  passed independent review and separates a non-mutating R0-P C-0 state
  read/A-0 proof of the active application stream from a later separately
  authorized R0-W reset hold and mandatory zero-byte post-capture. Exactly
  one R0-P passed with state `fd 7f fd 77`, `5,970` receive-only bytes,
  `169` valid frames, and exact `tx:+0 rx:+5970`; independent R0-P result
  review passed. Exactly one separately authorized R0-W later reached
  `fc 7f fc 77` and produced no UART byte immediately after reset or during
  the mandatory 180-second capture. Independent R0-W result review passed.
  Full snapshots also show Sensor `ttymxc0` remained `tx:0 rx:0`, confirming
  live protocol work stayed confined to Frozen. Both complete protected
  R0-P/R0-W evidence trees now have verified,
  permission-preserving second-copy custody on unmounted, kernel-read-only
  `POD3BACKUP`, including a post-unmount read-only reread. Exactly one later
  R-1 passed the reviewed 12-byte release-and-park chain; only P0_0 changed,
  Port 1 stayed untouched, and no UART byte was sent or received. Independent
  R-1 result review subsequently passed. Its complete protected tree now has
  verified second-copy custody on unmounted, kernel-read-only `POD3BACKUP`.
  The fixed-source BL-0 bracketed receive-only bootloader observation now
  has independent procedure PASS and precedes Ping. Its fresh physical
  report found the historically repeated all-four-indicator aged-idle
  baseline, and the documentation-only refinement passed independent
  review. Exactly one later BL-0 passed: PCAL remained `fd 7f fd 77`, the
  fixed 180.048-second receive-only capture returned zero bytes, UART
  counters remained unchanged, and the physical state remained safe.
  Independent result review and second-copy custody passed. A fixed host
  SSH-wrapper argument/exit-status correction passed independent source
  review. A later offline identity delta removes the literal owner-key
  fingerprint from the current tree and requires a live time-limited
  `ssh-agent` signature selected through the protected local `.pub` file.
  Focused independent review passed; the Pod's `authorized_keys` remains the
  authoritative remote identity gate. The access window is opened with
  `ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519`.
  LEDs remain non-gating observations rather than protocol or mode
  acceptance evidence. Exactly one later authorized Ping returned one
  CRC-valid bootloader Pong with exact `tx:+5 rx:+7`, unchanged
  PCAL/boot/service state, and no physical change. Independent result review
  passed. Verified second-copy evidence custody is complete. The original
  separate checkpoint-bound fixed-capability transition wrapper and 13 host
  tests passed focused source review at `aa19135`. A narrow offline
  RX-bracket correction now rejects counter deficits while recording
  positive timing excess and passed focused review at `0e12b4f`. A final
  offline refinement accepts and records at most `1,036` excess bytes,
  rejects a larger anomaly, and passes 17 focused tests. Focused review
  passed with no further correction at `a527fcc`. Exactly one later
  separately authorized transition passed with 37 CRC-valid frames, one
  expected Jump acceptance, exact `tx:+5 rx:+1309`, zero RX excess,
  unchanged PCAL/boot state, and a stable five-minute physical watch at
  `6 W` with only the low bottom fan. Independent result review passed.
  Its raw reconstruction also surfaced an FDC1004 configuration-write
  failure followed by cap-water unavailability; this must be dispositioned
  before the first prime but does not block receive-only telemetry. The same
  startup stream showed the right TEC locked on an unsatisfied pump
  condition, retained as one proven firmware safety layer rather than
  complete TEC coverage. The complete transition-evidence tree now has
  verified second-copy custody on unmounted, kernel-read-only `POD3BACKUP`.
- The canonical `telemetry_only` contract was merged at `4745783`, and the
  accepted first producer foundation was merged at `32e75d8`. The current
  offline branch adds bounded reader/publisher coordination and an inert
  service candidate. Runtime, temperature, and numeric-identity gates remain
  closed; nothing is installed or enabled, and no Pod, broker, or HA state
  changed.
- The raw A-0 evidence remains intentionally outside Git because it may
  contain device identity. Its complete 33-file tree now has byte-identical,
  permission-preserving second-copy custody on unmounted, kernel-read-only
  `POD3BACKUP`, including a post-unmount read-only reread.

No live action is authorized by this update.

## Authoritative Offline-Image Update - 2026-07-27

The backup-only recovery run, second physical copy, and bounded read-only
inspection are complete. This section supersedes older unresolved/root-path
language retained later as chronology. Read
`notes/offline-stock-image-inspection-results-20260726.md` before designing
access.

- A/p1 was active at capture time with high confidence. B/p2 is a complete,
  bootable stock fallback. Harden both slots in the same offline pass, retain
  rollback, and verify per-slot before/after hashes because their builds
  differ.
- The observed recovery-button environment state is on removable SD; the
  candidate eMMC user-area range at `0x400000` is zero. Hardware boot-region
  state is now captured: boot0/boot1 are all-zero and neither is enabled.
- The verified image is complete for the 15.6 GB eMMC user area, including its
  U-Boot/SPL container and A/B/persistent partitions. Separate 4 MiB `boot0`
  and `boot1` were subsequently captured and independently reread; both are
  entirely zero. EXT_CSD `PARTITION_CONFIG=0x00` enables neither. Authenticated
  RPMB contents remain outside ordinary imaging.
- The source-only Stage A capture now uses a fixed `O_RDONLY` CMD8 helper,
  forced/read-verified kernel RO state, exact device geometry, boot-region
  source rereads, and persistent status on clone p4. It exposes no generic MMC
  command interface and never clears `force_ro`. Its dry-run-first installer
  passed an exact-clone dry run without writing and independent review with no
  blocking correction. The separately authorized clone-p1 installation and
  its read-only post-verification passed. Independent installed-state/runbook
  review passed after correcting Stage A timing and the Bluetooth boundary.
  The first authorized physical run failed safely before any EXT_CSD or
  boot-region read because the recovery kernel supplies no `lsblk PKNAME` for
  `mmcblk2boot0`. The exact failed evidence is preserved. The corrected
  source uses a name-plus-sysfs parent identity gate; its tests and exact
  one-file repair dry run pass. Independent correction review passed without
  changes and confirmed the Linux 5.4 sysfs topology. The separately
  authorized repair installed the corrected runtime, preserved the failed-v1
  runtime and first-run evidence, and passed local read-only verification.
  Independent installed-state review accepted the repair and corrected the
  retry verification rule to distinguish the preserved failed run from one
  new successful nonce-suffixed run without relying on RTC timestamps. Retry
  authorization remained separate. The separately authorized retry passed
  locally: status/completion markers, checksums, source rereads, exact sizes,
  before/after RO evidence, and clone post-checks all pass. See
  `notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.
  Independent result review then passed without blocking correction, and the
  exact successful raw directory was copied and reverified on
  `POD3BACKUP`. Stage A is closed.
- Both stock slots use SSH TCP 8822, `AllowUsers rewt`, and
  `PermitRootLogin no`, but neither contains an authorized-key file. The three
  vendor keys previously discussed belong to the recovery SD rootfs.
- The owner reports a proven Firewalla MAC-scoped block policy with more than
  a year of Eight Sleep-domain denials. The stock p3 profile has no MAC policy,
  so set `cloned-mac-address=permanent`; remove the SSID-less open
  wpa_supplicant block from both slots.
- The exact root-capable owner policy is now installed on both slots and has
  passed independent returned-evidence review. It retains
  `PermitRootLogin no`, admits one key-only
  `rewt` account, replaces its historical password hash with an unknown
  generated value, and grants only `rewt` passwordless root escalation.
  Stock A/B contain no global key file, so the recovery-SD vendor-key trap
  does not apply there.
- Because no physical console is proven, prepare a reviewed
  disabled-by-default access-repair recovery action before first SSH boot.
- Both slots enable `frankenfirmware`, whose version-dependent branches can
  locally flash Frozen or Sensor. No current MCU firmware backup exists; mask
  `frank.service` outright for the first owner-access boot.
- Both stock configurations map Frozen to `/dev/ttymxc2` and Sensor to
  `/dev/ttymxc0`.
- Stock persistent startup can fsck, mount with `discard`, or reformat p3
  after an unaccepted fsck result. Boot #1 must leave p3 unmounted, mask its
  manager/mount units, redirect NetworkManager to a rootfs keyfile directory,
  and use exactly one intended permanent-MAC profile.
- The preferred controller direction is a narrow local replacement for
  cloud-facing DAC over Frank's `/persistent/deviceinfo/dac.sock`, retaining
  the stock subsystem/hardware layer.
- The source-only bounded access-repair action and equivalent access-only A/B
  hardening payload are now implemented with a sealed-payload builder,
  fixed-path transaction/rollback, one-use arm, dry-run-first exact-clone
  installer, dummy tests, exact-stock A/B target-binary integration, and an
  attended runbook. The exact-clone no-write dry run passed. Gate C installed
  and armed the packet on clone p1; Gate D then consumed that arm and
  converged the policy onto both eMMC rootfs slots. Initial independent
  review passed with non-blocking notes. Exact A/B firewall, `eight-kernel`,
  and wait-online inspection is complete; the exact narrow safe-parent and
  direct-executable-hash delta at commit `5495568` passed independent review
  with no blocking defect. Future
  convenience inventories must fall back from plural
  `lsblk MOUNTPOINTS` to singular `MOUNTPOINT` on this older recovery image.
  The actual-input no-write dry run passed with no secret leakage and no
  surviving temporary sealed payload. Independent result review cleared Gate
  C; the separately authorized installation and independent local post-write
  checks then passed. Installed-state independent review also passed, and the
  owner separately authorized the attended Gate D convergence boot. Gate D
  then completed locally: both slots have complete rollback and desired-state
  evidence, passed stock target-tool validation and read-only filesystem
  checks, and were relocked. Independent Gate D/Gate E result review then
  passed with no blocking correction. Both slots carry the same reviewed
  policy, closing the unhardened-A/B-fallback exposure. Their sensitive
  rollback sets now have a byte-identical, permission-preserving second copy
  on unmounted, kernel-read-only `POD3BACKUP`.
- The modified clone's exact carrier environment was separately corrected and
  verified, after which Gate F completed on hardened normal eMMC slot A.
  Strict owner SSH and passwordless root, the permanent hardware MAC, exactly
  one active profile, private synchronized NTP, absent IPv6/DNS, unmounted p3,
  and the full service-mask set all passed live checks. Frank never started,
  neither subsystem UART was opened, and the Pod remained physically idle at
  approximately 5 W. See
  `notes/gate-f-first-normal-boot-result-20260727.md`.
- Controller work now follows
  `docs/local-control-commissioning-plan.md`: select between a proven
  no-flash Frank/`dac.sock` path and a strict query-only UART reader, then
  commission telemetry before adding any actuation surface.

## Post-Review Access Update - 2026-07-25

The corrected operational procedure in
`notes/j10-powered-receive-sweep-procedure-20260725.md` completed successfully.
Its full results are in
`notes/j10-corrected-receive-sweep-results-20260725.md`:

1. The preserved terminal-3/5 evidence was audited read-only and verifies.
2. The unpowered J10 resistance-to-ground matrix was completed.
   Photo-dependent candidate-pad probing was stopped rather than guessing.
3. The CP2102N passed exact 1024-byte loopback at 38400, 115200, and 921600.
4. The assembled terminal-5 positive control captured 6,405 bytes containing
   215 CRC-valid Frozen frames with no invalid or trailing bytes.
5. Protected 180-second receive-only captures covered every unresolved J10
   contact at 115200 with normal power-up, no recovery button, and no CP2102N
   TX or power connection.
6. No unresolved J10 contact produced a credible U-Boot or Linux console
   stream. The J10 console sweep is closed.

Photo evidence identifies U19 beside J10 as an `STM32F030CCT6`, making an
STM32/Frozen factory-debug/test role for J10 a strong hypothesis rather than a
proved pinout. The photos also show two four-hole groups near
`RST`/`SD`/`SW4`/`BOOT` and J150 on the i.MX8 side. Those remain candidate
footprints, not assigned UART headers, and must not be probed by guesswork with
the available alligator-clip leads.

The earlier practical next path was a dry-run-first isolated-Wi-Fi SSH
modifier. The 2026-07-26 backup audit supersedes that ordering: first perform
the independently reviewed backup-only recovery boot, inspect the eMMC image,
and only then choose the root/network path from local evidence.

## Backup-First Revision - 2026-07-26

The detailed audit and proposed physical sequence are in
`notes/backup-first-recovery-procedure-review-20260726.md`.

The previously installed recovery script was confirmed to contain no eMMC
write command. Its only eMMC data paths were full-device `dd if=` and a cage
mount with `ro,noload`. The blind workflow nevertheless needed persistent
status/logging, complete checksum error handling, capacity validation, portable
hash files, explicit service timeout handling, and clean external-drive
unmount.

The read-only clone audit additionally found that recovery `/etc/fstab`
automatically fscked/mounted `/dev/mmcblk2p3` before the old unit's
`After=local-fs.target` start point. The independently reviewed
`--refresh-prepared-backup` operation completed at `20260726T030546Z`,
installing the hardened two-file payload and replacing only that recovery
fstab entry with `noauto,ro,noload 0 0`. Rollback copies and before/after
hashes verify the result.

The same audit confirmed the recovery command set and found a rear-button
U-Boot `saveenv`. Recovery configuration plus a direct read at clone offset
`0x400000` make the recovery SD the leading environment-write destination
hypothesis, but `/etc/fw_env.config` does not prove U-Boot's compiled backend.
Re-hash that raw pre-partition range after boot to decide it. No `silent`
variable was present.

The revised ordering is:

1. verify and refresh the modified clone offline;
2. perform one backup-only recovery boot with no Wi-Fi or console dependency;
3. verify both artifacts and inspect the eMMC image; and
4. choose between normal-boot network reuse, recovery Wi-Fi, or another
   root-access path.

Steps 1 and 2 and the artifact-verification portion of step 3 completed on
2026-07-26. One p4 run has `STATUS_SUCCESS`; both artifact checksums and gzip
tests pass; the complete decompressed stock image is exactly
`15634268160` bytes; and eMMC selection/read-only evidence passes. See
`notes/oncard-emmc-backup-result-20260726.md`. The remaining immediate work is
minimal read-only image inspection and an independently reviewed access-path
decision.

## Public Source Review Log

Public source review was performed without touching the SD card. Git was not installed, so GitHub archives/API were used.

Reviewed public commits:

- `LiamSnow/opensleep` `main` at `29ea3f8f51d208a02b5d2691720157c7ce96c292`
  - https://github.com/LiamSnow/opensleep
- `throwaway31265/free-sleep` `main` at `dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1`
  - https://github.com/throwaway31265/free-sleep
- `Schluggi/lunaris` `main` at `8869b325b804d3017af4cf4760b2c1e5cd0c286b`
  - https://github.com/Schluggi/lunaris
- `bobobo1618/ninesleep` `master` at `f0348cfd02669da0dd8bf871f67879ce61f1b6f0`
  - https://github.com/bobobo1618/ninesleep
- `ssttevee/ninesleep-go` `trunk` at `6381d63e089ef6c3dbab7bb357b5324c5596eee4`
  - https://github.com/ssttevee/ninesleep-go

Other useful public sources:

- Variscite recovery SD docs describe the general pattern of booting a recovery SD and running `/usr/bin/install_yocto.sh` to install Yocto to internal storage:
  - https://dev.variscite.com/dart-mx8m/mx8m-yocto-scarthgap-6.6.y_2.2.2-v1.0/yocto-recovery-sd-card/
- Truffle Security reported Eight Sleep firmware remote SSH/reverse-connectivity concerns, including `remote-connectivity-api.8slp.net` and an engineer SSH key claim:
  - https://trufflesecurity.com/blog/removing-jeff-bezos-from-my-bed
- Eight Sleep published a response describing consent/physical-presence claims for diagnostic access:
  - https://www.eightsleep.com/blog/our-commitment-to-security-and-privacy-how-our-systems-work/
- Kaspersky summarized the Truffle findings:
  - https://www.kaspersky.com/blog/how-to-hack-a-smart-mattress/53232/
- NXP/U-Boot discussion confirms the generic `upgrade_available` / `bootcount` bootcount-env behavior: userspace should set both to `0` after a successful boot when that feature is enabled.
  - https://community.nxp.com/t5/i-MX-Processors/u-boot-bootcount-functionality/m-p/2035969
- A Reddit post claims details about Eight Sleep's `defibrillator` offline reboot behavior. Treat this as secondary, not authoritative. Local forensics on this clone superseded the public-source conflict: this image uses an approximately 5-minute failure threshold and checks `1.1.1.1`, `8.8.8.8`, and a VPN endpoint when Wi-Fi is configured.
  - https://www.reddit.com/r/EightSleep/comments/1b2n6vq/educational_howwhy_the_eightsleep_goes_offline/

## Current Owner State

No further work should be performed on the original Eight Sleep SD card.

Known from the transcript:

- Original SD card was imaged and put away.
- A backup image exists in split files.
- A 64GB working microSD was restored from the original backup.
- The restored clone was hash-verified against the original exact-trimmed image.
- Matching SHA-256 shown in the transcript:
  `533033c7257776a45db37a61c5676c64cf6a912553a2596efbecf0152e7ed1ee`
- The working clone appeared as `/dev/sdb` in that live Linux session.
- The clone had three partitions:
  - `/dev/sdb1` ext4 label `A`
  - `/dev/sdb2` ext4 label `B`
  - `/dev/sdb3` ext4 label `cage`
- The partitions were mounted read-only at:
  - `/mnt/podA`
  - `/mnt/podB`
  - `/mnt/podCage`

Observed from the transcript:

- `/mnt/podA` is a populated Linux/Yocto-style filesystem.
- `/mnt/podB` is effectively empty except for `lost+found`.
- `/mnt/podCage` contains `8s.txt` and `lost+found`.
- `/mnt/podA/opt/images/Yocto/rootfs.tar.gz` exists.
- `/mnt/podA/usr/bin/install_yocto.sh` exists.
- systemd and OpenSSH exist under `/mnt/podA`.

Important correction:

- The SD image is a recovery/installer image for this unit, not a complete backup of the pod's running internal eMMC. Public opensleep, ninesleep, ninesleep-go, and Variscite docs supported this model, and local forensics confirmed that the SD button-reset path runs `factory-reset.service` -> `factory-reset.sh` -> `install_yocto.sh -u`.
- For the i.MX8MM Eight variant in this clone, the recovery installer targets internal eMMC as `/dev/mmcblk2`. Still verify live block-device names in any future shell before running `dd`, `mkfs`, `mount`, or `fw_setenv`.

## End Goal

The target is a Pod 3 that can operate without Eight Sleep cloud services, official app dependency, vendor telemetry, or vendor-controlled updates.

`docs/privacy-and-update-policy.md` is the authoritative acceptance gate for
network isolation, data handling, owner authentication, updates, and proof of
local-only behavior. The Pod itself must never require WAN access. Optional
updates are fetched and reviewed on a separate trusted workstation, then
transferred locally as pinned artifacts.

Desired final architecture:

- Pod on an isolated firewall/VLAN segment.
- Pod has no WAN internet access.
- Pod communicates only with local infrastructure.
- Home Assistant is the primary UI.
- MQTT or ESPHome-native API is preferred for state/control. Both must remain fully local.
- All new code is reviewable from source.
- No Sentry, analytics, crash reporting, webhooks, release polling, or self-updaters unless explicitly reviewed and disabled.
- No unauthenticated control API exposed beyond the minimum trusted hosts. If ESPHome-native/Gosthome is used, require a reviewed encryption/auth plan such as an ESPHome Noise key or an equivalent firewall-only acceptance decision.
- A physical upstream power kill path exists before unattended thermal automation.

The owner is open to opensleep, Free Sleep, Lunaris, or a fork of an existing project. Creating fully custom software is not the default unless existing projects cannot be made safe/private enough.

## High-Level Recommendation

Do not pre-commit to full firmware replacement.

Use this decision rule:

- For first working local control, prefer a sidecar/MITM-style approach if it can preserve the stock thermal safety loop while blocking WAN at the firewall.
- For maximum code reviewability, consider opensleep or Lunaris only after adding explicit safety guardrails and proving what safety behavior remains in the STM32 firmware.
- Avoid building a custom controller from scratch until the existing codebases have been reviewed and found unsuitable.

Privacy note:

- Once the pod is on a default-deny VLAN with WAN blocked, closed vendor daemons cannot exfiltrate to the internet. Full replacement may still be desirable for reviewability and control, but firewall isolation is the main privacy boundary.

Safety note:

- Public opensleep source at the reviewed commit sends setpoints from config directly to the Frozen MCU without an obvious hard min/max clamp or app-level deadman.
- Free Sleep uses the stock `dac.sock`/Frank path and sets a `43200` second duration when a side is turned on.
- ninesleep documents the stock duration command and ninesleep-go has a MITM pattern that can reconnect stock `dac` if the sidecar fails.
- Lunaris has Home Assistant discovery and climate min/max settings, but Pod 3 is documented as untested and it includes self-update/internet-probe behavior by default.

Therefore:

- Sidecar-first is the provisional safety default.
- Full replacement is allowed later, but only after safety criteria are met.

## First Root Access Method

This is now an explicit architecture decision. The goal is to get root and image the pod's internal eMMC without triggering a destructive factory reset.

Default order:

1. Non-destructive recovery-SD shell or oneshot, if Phase 0.5 proves it is safe.
   - Treat the cloned SD partition `A` as a recovery Linux environment, not as the running pod root.
   - Before booting from it, prove what automatically invokes `factory-reset`, `install_yocto.sh`, or any eMMC-writing path.
   - Modify only the clone so SD boot runs a narrowly scoped eMMC backup first, then drops to a controlled root shell or SSH path instead of installing `rootfs.tar.gz`.
   - From that recovery environment, image eMMC read-only first. Mount live eMMC root read-write only after the backup verifies.
   - Preferred hardening flow: apply first-boot neutralization offline from the recovery environment, after the eMMC backup, so the stock eMMC never boots networked before privacy changes are in place.
   - If read-only-rootfs hooks or volatile overlays replace `/etc`, `/root`, `/home/root`, SSH keys, or host keys at runtime, target the persistent path proven by those hooks rather than assuming an offline edit to the visible rootfs will persist.
   - Do recovery-SD work only with the pod in a thermally safe state: bed unoccupied, thermal control off or known idle, and upstream power kill available. During recovery boot, vendor thermal daemons from eMMC may not be managing the MCU.
2. UART single-user on live eMMC.
   - Interrupt U-Boot, temporarily boot with `init=/bin/bash`, mount the current eMMC root, image or edit it directly, then restore normal bootargs.
   - Public Free Sleep docs describe this pattern, but exact slot, partition labels, and bootargs must be confirmed locally.
3. Destructive `rootfs.tar.gz` rebuild plus button-reset.
   - Use only as fallback, or as a later persistence mechanism so changes survive a future factory reset.
   - Do not use this as the first root path unless eMMC has already been imaged or the owner explicitly accepts losing the current eMMC state.

Persistence decision:

- If factory-reset persistence is not required, prefer live eMMC edits after a full eMMC backup and skip rootfs tarball rebuild risk.
- If persistence is required, prefer minimal-delta tar edits over a full extract/repack when feasible.
- If a full repack is unavoidable, validate the rebuilt rootfs offline before flashing: list it, extract it, inspect ownership/modes, and run any available static checks such as `systemd-analyze verify` against copied units.

Current working path:

- First root: the non-destructive recovery-SD eMMC-backup oneshot is complete.
  Choose between reuse of the stock normal-boot network with a narrowly scoped
  owner-key change and a recovery-network SSH modifier only after inspecting
  the verified image read-only. A physically mapped UART4 console remains an
  alternative only if later established safely with suitable fine probes;
  UART single-user on live eMMC remains a later fallback.
- First controller: sidecar/MITM custom blend, preserving the stock thermal bridge.
- Primary code candidates: ninesleep-go MITM fork or a minimal `dac.sock` bridge.
- Reference projects: opensleep for Pod 3 protocol/full-replacement design, Lunaris for HA discovery ideas, Free Sleep for `dac.sock`/UI patterns and comparison. None should be installed unreviewed.

## Non-Negotiable Constraints

- Do not modify the original SD card.
- Do not attach the original and clone at the same time unless there is a strong reason and no mounts use labels/UUIDs.
- Do not install opensleep, Free Sleep, Lunaris, ninesleep, or custom control software as the first milestone.
- Do not control pumps, TECs, heaters, fans, valves, vibration motors, or thermal hardware until root access, service layout, serial interfaces, and safety behavior are understood.
- Do not run `curl | bash` or equivalent one-line installers.
- Do not run commands that write to block devices until the target has been re-identified in the current session.
- Do not assume `/dev/sdb` is stable.
- Do not trust filesystem labels, UUIDs, or `/dev/disk/by-id` alone to identify the clone. The clone is byte-identical to the original, and a USB reader's by-id path may identify the reader rather than the card.
- Do not depend on DNS blocks alone for privacy. Firewall-level WAN blocking is required.
- Do not expose unauthenticated local APIs broadly.
- Do not press the factory-reset/button-boot path until the eMMC-vs-SD model and rollback implications are understood.

## Critical Gates Before Any Destructive Action

These are hard stop gates:

1. Prove the boot/install model from the clone.
2. Decide whether the modification target is partition `A`, nested `rootfs.tar.gz`, live eMMC, or more than one of those.
3. Establish a rollback plan that accounts for internal eMMC, not only the SD card.
4. Understand `defibrillator` and bootcount/rollback behavior enough to avoid a reboot loop.
5. Have the isolated network ready before the first normal networked boot with
   modified media; the reviewed backup-only recovery boot does not require a
   network.
6. Before eMMC modification, have a root-capable path whose physical or network
   transport is proven, not inferred from logical console configuration.
7. Bake any required defibrillator/offline-reboot and bootcount neutralization
   into the first normal modified image before it boots on an isolated network.
8. Before the backup-only recovery boot, verify the exact clone sentinel
   content and factory-reset mask, verify the complete clone-prefix rescue,
   create the fixed-identity on-card p4 target, install the reviewed
   persistent-status payload, and approve the exact physical rear-button
   runbook.

## Phase 0: Preserve Evidence And Avoid Accidental Writes

Before future work:

- Confirm original SD is physically removed and stored.
- Physically label the working clone before the first write if not already labeled.
- Confirm only the 64GB clone is attached.
- Confirm all mounts are read-only before inspection.
- Record block-device layout.

Read-only commands:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,MOUNTPOINTS
blkid
findmnt
mount | grep -E '/mnt/pod(A|B|Cage)'
```

Write-script target identity rules:

- Require an explicit target block device passed by the operator.
- Resolve it with `readlink -f`.
- Validate labels only after the explicit target is selected.
- Abort if more than one disk currently has the `A`/`B`/`cage` triad.
- Abort if any duplicate UUID/label collision is visible.
- Prefer by-path plus exact byte size and human confirmation over by-id alone.
- Add a unique clone sentinel to the `cage` partition only after Phase 0.5 proves the partition is safe to touch and the owner confirms the original card is absent.

Human identity checkpoint:

- Before the sentinel exists, no script can distinguish the byte-identical clone from the original if only one card is attached.
- The sentinel script can prove it is writing to the selected disk's mounted `cage` partition, but it cannot prove the selected physical card is the clone rather than the original.
- Therefore the first sentinel write requires an explicit human check: original SD physically stored elsewhere, clone physically labeled or otherwise known, exactly one A/B/cage triad attached.

Suggested clone sentinel:

```text
/mnt/podCage/CLONE_TOKEN_<YYYYMMDD>_<short-random>
```

Do not relabel or change UUIDs until `install_yocto.sh`, fstab, and U-Boot references prove labels/UUIDs are not required.

## Phase 0.5: Offline Forensics On The Clone

This is the next recommended phase. It is read-only and should happen before any SD, eMMC, or pod boot changes. Do not write the clone sentinel until this phase has confirmed that `cage` is not used by the boot/install flow in a way that would make the sentinel risky.

Mount the clone read-only:

```bash
sudo mkdir -p /mnt/podA /mnt/podB /mnt/podCage
sudo mount -o ro /dev/<target-partition-1> /mnt/podA
sudo mount -o ro /dev/<target-partition-2> /mnt/podB
sudo mount -o ro /dev/<target-partition-3> /mnt/podCage
```

Required files and directories to inspect:

```text
/mnt/podA/usr/bin/install_yocto.sh
/mnt/podA/etc/fstab
/mnt/podA/etc/ssh/sshd_config
/mnt/podA/etc/ssh/sshd_config_readonly
/mnt/podA/etc/passwd
/mnt/podA/etc/shadow
/mnt/podA/etc/group
/mnt/podA/etc/hostname
/mnt/podA/etc/systemd/system
/mnt/podA/lib/systemd/system
/mnt/podA/etc/default/volatiles/99_sshd
/mnt/podA/etc/init.d/read-only-rootfs-hook.sh
/mnt/podA/etc/systemd/system/read-only-rootfs-hook.service
/mnt/podA/opt/images/Yocto
/mnt/podCage/8s.txt
```

Inventory `/opt/images/Yocto` fully:

```bash
sudo find /mnt/podA/opt/images/Yocto -maxdepth 3 \( -type f -o -type l \) -ls
sudo find /mnt/podA/opt/images/Yocto -maxdepth 1 -type f -print0 | sudo xargs -0 -r sha256sum
```

Search the SD partition `A`:

```bash
sudo grep -RInE "8slp|eight|frank|franken|capybara|dac|defibrillator|swupdate|update|telegraf|vector|sentry|telemetry|api|cloud|remote-connectivity|wifi|wlan|NetworkManager|ssh|authorized_keys|eng@eightsleep|8822|rootfs|Yocto|install_yocto|mmcblk|emmc|bootcount|bootlimit|upgrade_available|fw_setenv|fw_printenv|watchdog|google|microsoft|cloudflare|1\.1\.1\.1|8\.8\.8\.8" \
  /mnt/podA/etc \
  /mnt/podA/usr/bin \
  /mnt/podA/opt \
  /mnt/podA/lib/systemd \
  /mnt/podA/usr/lib/systemd \
  2>/dev/null
```

Extract `rootfs.tar.gz` to workspace only:

```bash
mkdir -p /home/ubuntu/eight-pod3-work/rootfs-extract
sudo tar -tzf /mnt/podA/opt/images/Yocto/rootfs.tar.gz | sed -n '1,120p'
sudo tar -xzf /mnt/podA/opt/images/Yocto/rootfs.tar.gz -C /home/ubuntu/eight-pod3-work/rootfs-extract \
  > /home/ubuntu/eight-pod3-work/rootfs-extract.log 2>&1
echo "tar exit status: $?"
```

If the tar extraction exits nonzero after creating files, preserve the extracted tree and continue best-effort inspection. Record the status and log. Do not discard partial extraction unless it is clearly unusable.

Preferred implementation: use `scripts/inspect_pod3_clone.sh`, which performs this read-only evidence pass with tolerant extraction, boot-flow inventory, scoped greps, and sensitive-output warnings.

Read-order priority:

1. `install_yocto.sh`, factory-reset units/scripts, fstab, and boot scripts. These decide whether recovery-SD first-root is possible and whether any boot path writes eMMC automatically.
2. Vendor DAC/Frank source and configs inside the extracted rootfs. These decide whether the stock duration/deadman behavior lives in Linux userland or is relayed to the STM32.
3. `defibrillator`, bootcount writers, U-Boot env config, remote-connectivity units, Wi-Fi profiles, SSH configs, and vendor keys.
4. `frank`, `frankenfirmware`, and subsystem-update paths that might compare
   or automatically flash Frozen/Sensor firmware during startup.
5. Remaining privacy, service, and Home Assistant integration evidence.

Inspect the extracted rootfs using the same searches:

```bash
ROOT=/home/ubuntu/eight-pod3-work/rootfs-extract
sudo grep -RInE "8slp|eight|frank|franken|capybara|dac|defibrillator|swupdate|update|telegraf|vector|sentry|telemetry|api|cloud|remote-connectivity|wifi|wlan|NetworkManager|ssh|authorized_keys|eng@eightsleep|8822|rootfs|Yocto|install_yocto|mmcblk|emmc|bootcount|bootlimit|upgrade_available|fw_setenv|fw_printenv|watchdog|google|microsoft|cloudflare|1\.1\.1\.1|8\.8\.8\.8|43200|heatTime|duration" \
  "$ROOT/etc" "$ROOT/usr/bin" "$ROOT/opt" "$ROOT/home" "$ROOT/lib/systemd" "$ROOT/usr/lib/systemd" \
  2>/dev/null
```

Compare SD partition `A` to extracted rootfs:

```bash
sudo diff -ruN --no-dereference /mnt/podA/etc/ssh "$ROOT/etc/ssh" || true
sudo diff -ruN --no-dereference /mnt/podA/etc/systemd "$ROOT/etc/systemd" || true
sudo diff -ruN --no-dereference /mnt/podA/etc/NetworkManager "$ROOT/etc/NetworkManager" || true
```

Questions this phase must answer:

- Does `install_yocto.sh` install to internal eMMC?
- Which block device does it write to?
- Does it write bootloader, kernel, DTB, rootfs, `cage`, or all of them?
- Does it zero or re-partition eMMC before writing?
- Is partition `A` only a recovery environment, or can it also be a runtime root?
- Does `rootfs.tar.gz` contain vendor runtime services that are absent from SD partition `A`?
- Where do SSH keys persist?
- Which `sshd_config` is authoritative?
- Does read-only-rootfs/volatile handling replace `/root`, `/home/root`, `/etc/ssh`, or host keys at boot?
- Which users exist and which passwords are locked?
- Are vendor authorized keys present?
- Are remote-connectivity or reverse-SSH components present?
- Which NetworkManager profiles exist, and do any auto-join untrusted/open networks?
- Which services contact Eight Sleep domains?
- What exactly does `defibrillator` do on this image?
- Does this image use U-Boot bootcount rollback, and if so what clears `bootcount`?
- What normal-boot bootargs and console policy are stored in the eMMC
  pre-partition U-Boot environment?
- Does any startup path automatically compare or flash
  `firmware-frozen.bbin` or `firmware-sensor.bbin`?
- Is the stock thermal duration/deadman implemented in DAC/Frank/Linux or in the Frozen STM32?
- Is this hub Wi-Fi-only? If so, any rootfs or SD backup containing the isolated SSID PSK must be treated as a secret artifact.

After Phase 0.5, if `cage` is safe to touch, write the clone sentinel as a separate, explicit, logged operation. This is the first intentional write to the clone.

## Local Forensics Results - 2026-07-01

Phase 0.5 has been run read-only against the mounted clone. Full report:

```text
/home/ubuntu/eight-pod3-forensics-20260701-074825Z
```

Treat that report as secret material. Redacted review note:

```text
/home/ubuntu/notes/pod3-forensics-findings-20260701.md
```

Confirmed locally:

- Exactly one `A`/`B`/`cage` triad was visible during the run, on `/dev/sdb`, mounted read-only.
- `rootfs.tar.gz` extracted successfully.
- The SD is a recovery/install environment for this unit. Button-triggered SD boot leads to partition-A `factory-reset.service`, which runs `/opt/eight/bin/factory-reset.sh`, which calls `install_yocto.sh -u`.
- For the i.MX8MM Eight variant, `install_yocto.sh` targets internal eMMC as `/dev/mmcblk2`.
- The stock factory-reset path is destructive: it zeros existing eMMC partition starts, zeros the first 8 MiB of eMMC, recreates A/B/cage partitions, writes bootloader, extracts rootfs, and reboots.
- U-Boot env includes `bootlimit=3` and `altbootcmd` that toggles `mmcpart` between `1` and `2`.
- `defibrillator.sh` has the offline reboot behavior locally confirmed: 7 second initial wait, 10 second heartbeat cycle, about 5 minutes to failure, pinging `1.1.1.1`, `8.8.8.8`, and a VPN endpoint when configured.
- `defibrillator.sh` writes `upgrade_available=0`; `bootcount=0` appears in factory reset and update-success paths, not every normal defibrillator startup path.
- Runtime rootfs enables `dac`, `frank`, `capybara`, `defibrillator`, `burrow`, `cagekeeper`, `journalbeat`, `NetworkManager`, `systemd-resolved`, `systemd-timesyncd`, `NetworkManager-wait-online`, `systemd-networkd-wait-online`, and `sshd.socket`.
- SSH uses port `8822`, `PasswordAuthentication no`, `AllowUsers rewt`, and `/etc/ssh/authorized_keys`.
- The recovery rootfs `/etc/ssh/authorized_keys` contains three existing keys
  by comment, including `eng@eightsleep.com`; later inspection found none of
  these files in captured stock eMMC A/B.
- The read-only-rootfs hook only overlays `/var/lib` in this image; no evidence that `/etc/ssh` is volatile.
- Privacy surfaces confirmed: `device-api.8slp.net`, `update-api.8slp.net`, `nrl.8slp.net:5044`, public DNS/NTP fallback defaults, WireGuard/VPN logic, and an open `key_mgmt=NONE` wpa_supplicant profile.
- `burrow.sh` is a high-priority privacy/provisioning path: it can unpack `/cage/provisions.tgz`, install `wg0.conf` into `/etc/wireguard`, copy Wi-Fi profiles and SSH host keys from `/cage`, and personalize `swupdate.cfg`.
- The extracted rootfs has `/etc/wireguard` but no `wg0.conf`; the live eMMC `/cage` must be inspected for `provisions.tgz`, NetworkManager profiles, SSH host keys, and other provisioned state.
- The copied `fw_env.config` points at `/dev/mmcblk1` offset `0x400000`; live `fw_printenv`/`fw_setenv` must be sanity-checked before trusting any bootcount oneshot, because MMC numbering can change with SD insertion.
- The cloned SD inspection found no alternate timer/udev/systemd invoker for `install_yocto.sh`; the destructive Linux chain observed is `factory-reset.service` -> `factory-reset.sh` -> `install_yocto.sh -u`. Future write scripts must re-check this before modifying partition `A`.
- DAC proxies cloud function calls to Frank through `/deviceinfo/dac.sock`; no clear DAC-side duration clamp was found.
- `7200` appears in the DAC tester path, but `43200` was not found in this rootfs.
- Frank binary contains `/dev/ttymxc0` and `/dev/ttymxc2`, but this pass did not prove which one is Frozen versus Sensor.
- No `/opt/eight/config/machine.json` was found in this extracted rootfs. Serial mapping remains unresolved.
- Partition `A` boots to `multi-user.target` in the recovery environment and has `sshd.socket`, `systemd-networkd`, `systemd-networkd-wait-online`, and `variscite-wifi.service` enabled.
- Partition `A` has `serial-getty@ttymxc3.service` enabled, but `disable-serialgetty.service` runs at sysinit when `/etc` is read-write and can disable `ttymxc3` on DART-MX8M-MINI boards while enabling `ttymxc0`.
- Offline console evidence supports logical `ttymxc3` at 115200 for this unit: U-Boot initial env sets `fdt_file=imx8mm-var-som-symphony-eight.dtb`, the recovery image already enabled `serial-getty@ttymxc3.service`, and `ttymxc3` is distinct from Frank's observed thermal UART candidates `/dev/ttymxc0` and `/dev/ttymxc2`. This does not identify a physical console connector. First recovery boot should still confirm `/sys/devices/soc0/machine`.
- Recovery SSH is possible in principle on port `8822`, but the current `wpa_supplicant.conf` only contains an open `key_mgmt=NONE` profile, no wpa_supplicant instance is enabled, and no active WLAN station `.network` file exists.
- `sshd_config` uses `AllowUsers rewt`; the current unknown-password/password-required-sudo policy is not deterministic owner-key root access.
- A Wi-Fi route therefore needs a dedicated dry-run-first modifier for supplicant startup, networkd configuration, deterministic addressing, removal of the open profile, and owner-only root-capable key policy.
- Recovery console login is not usable by default: `root` is locked and `rewt` has an unknown MD5 password hash. `rewt` also has password-required sudo, so a `rewt` login alone is not a root-capable recovery path.
- `/etc/securetty` includes `ttymxc3`, and the recovery image's `/sbin/agetty` contains `--autologin` support, so the clone's logical recovery console is correctly prepared. Physical transport remains unresolved.

Decision updates:

- Do not press the stock button-reset path before eMMC imaging.
- Recovery-SD-as-tool remains the preferred first-root path, but only after cloned partition A is modified so `factory-reset.service` cannot run `install_yocto.sh`.
- Revised after the first 2026-07-26 boot: disable factory reset on the clone,
  preserve the exact clone prefix externally, create fixed clone p4, install
  the independently reviewed on-card persistent-status payload, boot recovery
  without a Wi-Fi/console dependency, image eMMC read-only to p4, verify
  hashes, and inspect the image before choosing a root path.
- A root-capable shell is still required for later modification, but it is no
  longer a prerequisite for the backup-only boot. The current clone prepares
  logical `ttymxc3` root autologin, but no physical connector is proven to
  carry it. Recovery Wi-Fi SSH is also unprepared.
- If recovery-SD-as-tool is not chosen, UART single-user remains the next safest first-root path.
- Sidecar/MITM-first remains the controller direction. Full replacement is still blocked on serial mapping and safety/deadman proof.
- Recovery Wi-Fi SSH, if ever used, must deliberately add the selected
  root-capable account to `AllowUsers` and use an owner-only key file that
  cannot make the recovery rootfs vendor keys valid for root.
- Normal eMMC access must install only an owner-controlled per-user key in
  both slots. Choose `rewt` plus escalation or key-only direct root only after
  independent review; do not retain a global authorized-key lookup.
- First privacy neutralization should focus on firewall first, then local changes for `journalbeat`, `swupdate`, open Wi-Fi profile, public DNS/NTP fallbacks, and defibrillator offline-reboot behavior while preserving boot-success env handling.

## Sentinel Preflight - 2026-07-01

No-write preflight immediately before the first sentinel checkpoint:

- `lsblk` showed exactly one visible `A`/`B`/`cage` triad, on `/dev/sdb`.
- `/dev/sdb` size was `63864569856` bytes.
- `/dev/sdb1`, `/dev/sdb2`, and `/dev/sdb3` were mounted read-only at `/mnt/podA`, `/mnt/podB`, and `/mnt/podCage`.
- `/dev/disk/by-path` resolved the attached card reader path to `/dev/sdb` and partitions.
- `mark_clone_sentinel.sh` dry-run with token `REVIEW_DRY_RUN` passed and wrote nothing.

Stop condition:

- The real sentinel write has not been run.
- The next step is a physical/human checkpoint: original SD physically stored elsewhere, clone physically labeled or otherwise unmistakable, and no physical media changes between dry-run and execute.

## Sentinel Written - 2026-07-01

First intentional clone write completed after owner physical confirmation.

Sentinel:

```text
/mnt/podCage/CLONE_TOKEN_20260701T084019Z_2a1b2995
```

Verification:

- `mark_clone_sentinel.sh` wrote the sentinel to `/mnt/podCage`.
- Sentinel contents record target `/dev/sdb`, size `63864569856` bytes, and the expected partition UUIDs for `A`, `B`, and `cage`.
- `/mnt/podCage` was remounted read-only after the write.
- `prepare_recovery_sd_first_root.sh` dry-run with sentinel token `20260701T084019Z_2a1b2995` passed and wrote nothing.

Stop condition:

- Historical gate satisfied: the access-path revision was reviewed and
  `prepare_recovery_sd_first_root.sh --execute` completed against the clone.
- Historical gate, superseded 2026-07-26: a root-capable serial or reviewed
  isolated-Wi-Fi access path was required before the first recovery boot. The
  current gate instead requires the independently reviewed persistent-status
  backup refresh and external `POD3BACKUP`; choose root access after inspecting
  the backup.

## Recovery Access Revision - 2026-07-01

`prepare_recovery_sd_first_root.sh` was revised after local access-path review.

Added default recovery-only serial access provisions:

- Mask `/etc/systemd/system/disable-serialgetty.service`.
- Remove `/etc/systemd/system/sysinit.target.wants/disable-serialgetty.service` if present.
- Ensure `/etc/systemd/system/getty.target.wants/serial-getty@ttymxc3.service` is enabled.
- Install `/etc/systemd/system/serial-getty@ttymxc3.service.d/override.conf` with `/sbin/agetty --autologin root -8 -L %I 115200 $TERM`.

Validation:

- `bash -n scripts/prepare_recovery_sd_first_root.sh` passed.
- The generated embedded recovery-backup script passed `bash -n`.
- Dry-run with sentinel token `20260701T084019Z_2a1b2995` passed and wrote nothing.
- `/mnt/podA` and `/mnt/podCage` remained mounted read-only after the dry-run.
- No `/mnt/podA/opt/eight-local`, recovery unit, serial drop-in, or `disable-serialgetty` mask was created by the dry-run.

Stop condition:

- Send the revised script and access-path evidence for review before `prepare_recovery_sd_first_root.sh --execute`.
- Historical gate, superseded 2026-07-26: the current backup-only path no
  longer requires console or Wi-Fi first. It does require the reviewed
  clone-only backup refresh and external ext4 `POD3BACKUP` with marker
  `POD3_BACKUP_TARGET_OK`.

## Recovery SD Prepared - 2026-07-01

`prepare_recovery_sd_first_root.sh --execute` was run against the verified clone after review.

Command target:

- Target disk: `/dev/sdb`
- Partition A mount: `/mnt/podA`
- Cage mount: `/mnt/podCage`
- Sentinel token: `20260701T084019Z_2a1b2995`
- Backup label expected at recovery boot: `POD3BACKUP`
- Recovery serial autologin: `root` on `ttymxc3`

Manifest:

```text
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
```

Written changes verified:

- `/mnt/podA/etc/systemd/system/multi-user.target.wants/factory-reset.service` removed.
- `/mnt/podA/etc/systemd/system/factory-reset.service` now masks to `/dev/null`.
- `/mnt/podA/opt/eight-local/bin/pod3-recovery-backup.sh` installed and executable.
- `/mnt/podA/etc/systemd/system/pod3-recovery-backup.service` installed.
- `/mnt/podA/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service` enabled.
- `/mnt/podA/etc/systemd/system/sysinit.target.wants/disable-serialgetty.service` removed.
- `/mnt/podA/etc/systemd/system/disable-serialgetty.service` now masks to `/dev/null`.
- `/mnt/podA/etc/systemd/system/getty.target.wants/serial-getty@ttymxc3.service` enabled.
- `/mnt/podA/etc/systemd/system/serial-getty@ttymxc3.service.d/override.conf` installed with root autologin.

Verification:

- `/mnt/podA/opt/eight-local/bin/pod3-recovery-backup.sh` passed `bash -n`.
- No `__BACKUP_LABEL__` placeholder remains in the installed recovery artifacts.
- `/mnt/podA`, `/mnt/podB`, and `/mnt/podCage` are mounted read-only after execution.
- `/mnt/podCage` still contains only `8s.txt`, `lost+found`, and `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- `sync` completed after verification.

Hashes:

```text
7127483546129d15ae875abf5c14f5683bd7f6672e2e8efc3298ca46827c043b  /mnt/podA/opt/eight-local/bin/pod3-recovery-backup.sh
330e7448eb42f74f3c678409b120af9cbb2ec9ac785897f4113dfeb76c29bb2f  /mnt/podA/etc/systemd/system/pod3-recovery-backup.service
2eb351c6655c00020d5e75db89fff13cce64e1ef2d9d79c82a122216fa330210  /mnt/podA/etc/systemd/system/serial-getty@ttymxc3.service.d/override.conf
e905f7b8924f06c6ff9578d5568e74fdde1957f51ac644c22d8b76d77d2a0c92  /mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
```

Stop condition:

- Historical gate, superseded 2026-07-26: console or Wi-Fi is no longer
  required before the backup-only boot. The physical clone has now received
  and passed offline verification of the reviewed reliability refresh, and
  the marked `POD3BACKUP` target is ready.
- The first recovery boot completed as a safe early failure: recovery Linux
  booted, factory reset did not run, and the service cleanly powered off after
  finding no USB target. Both USB controllers are disabled in the active DTB.
- Implement and review a non-USB backup target, then verify all backup hashes
  before mounting eMMC read-write or making eMMC changes.

## Recovery SD Cross-Check - 2026-07-01

Claude's post-write review was independently checked against the mounted clone.

Confirmed:

- `/mnt/podA`, `/mnt/podB`, and `/mnt/podCage` are still `ro,relatime`.
- `factory-reset.service` masks to `/dev/null`, and the `multi-user.target.wants/factory-reset.service` symlink is absent.
- `disable-serialgetty.service` masks to `/dev/null`, and the `sysinit.target.wants/disable-serialgetty.service` symlink is absent.
- `serial-getty@ttymxc3.service` is enabled and points to `/lib/systemd/system/serial-getty@.service`.
- `pod3-recovery-backup.service` is enabled and points to `../pod3-recovery-backup.service`.
- The serial override is exactly `ExecStart=-/sbin/agetty --autologin root -8 -L %I 115200 $TERM`.
- The installed backup script has `BACKUP_LABEL="POD3BACKUP"`, `set -uo pipefail`, non-removable MMC filtering, an ext4 backup-target gate, an `[[ -b "$emmc" ]]` guard, and `dd if="$emmc" bs=4M conv=sync status=progress | gzip -c > "$img"`.
- No `__BACKUP_LABEL__` placeholders remain and no `noerror` option is present.
- The installed backup script passes `bash -n`.
- `/mnt/podCage` still contains only `8s.txt`, `lost+found`, and `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- Original rollback symlink artifacts are present under `/mnt/podA/opt/eight-local/backups/20260701T090039Z`.

No additional media writes were made during this cross-check.

## J10 Physical Access Audit - 2026-07-14

The complete sanitized record is `notes/j10-physical-access-20260714.md`.

Confirmed:

- The user's board is `CONTROL BOARD 230-00030 Rev-10.7-PRD`; Free Sleep's public J7 mapping is from a different `625-00022 REV 1.4` board and does not map this J10.
- In the documented component-side coordinates, A is the left column, B is the right column, row 1 is nearest U19/J10, and row 5 is nearest R132/R80.
- A4 is the only direct-ground contact found and measured about 0.1 ohm to labeled ground and protective earth while unpowered.
- With the removable SoM installed, several pads idle around 3.41-3.46 V while A1/A2/B2 are near zero. Idle level does not assign TX, RX, supply, reset, or debug function.
- The recovery image proves logical `ttymxc3` at 115200. It does not prove that J10 carries that console.
- No custom firmware has been flashed; eMMC and STM32 remain stock.

Fixture state:

- Standard `TC2050-IDC` fits J10 and all ten paths through the `ST-HDR-2-5-FT` are continuity-mapped.
- A4 maps to breakout terminal 9 and is re-confirmed as ground through the assembled fixture.
- Electrical characterization remains receive-only through a measured `5.07 kOhm` series resistor to CP2102N RX. CP2102N TX, 3V, and 5V remain physically unwired.
- Terminal 3/B3 is locally confirmed as a 38400-baud Linux-to-Frozen command-direction line. It is not logical recovery console `ttymxc3`.

Alternative recovery access:

- Isolated-Wi-Fi SSH can avoid J10, but the current clone is not ready: it has no enabled wpa_supplicant instance, no active WLAN station `.network` file, and only `rewt` is allowed by SSH policy.
- A Wi-Fi path requires a separate dry-run-first and independently reviewed modifier for the dedicated no-WAN SSID, supplicant ordering, networkd, deterministic addressing, and owner-only root-capable SSH access.

Later J7 identification:

- Two 2026-07-26 photographs show a ten-contact `J7` on the removable
  `VAR-SOM-MX8M-MINI/NANO V1.3`.
- The official Variscite datasheet identifies that exact top-left footprint as
  the SoM's unassembled processor JTAG header. Its signals include JTAG VREF,
  TMS/TCK/TDO/TDI, three grounds, TRST, and POR; it contains no UART.
- This is not Free Sleep's 14-contact TC2070 carrier-board J7 on
  `625-00022 REV 1.4`. No matching 14-contact footprint is visible in the
  complete component-side photographs of this project's carrier.
- Do not connect the CP2102N, meter, or TC2070 to SoM J7. Full evidence is in
  `notes/j7-variscite-jtag-identification-20260726.md`.
- The same datasheet independently confirms SoM pin 83 as UART4 RX, pin 85 as
  UART4 TX, and ordinary UART logic as 3.3 V LVCMOS. Nearby pins 89 and 95 are
  ground, but the connector contains many ground contacts; continuity to
  ground alone does not uniquely locate pin 89.
- This makes direct, unpowered pin-85 continuity a stronger future fallback
  once suitable fine probes are available. It does not validate a generic
  four-hole resistance signature or a powered test on the “most
  console-looking” pad.

Historical hard stop, superseded 2026-07-26:

- An interactive post-backup access path is no longer a prerequisite for the
  backup-only recovery boot. The current hard stop is the independently
  reviewed prefix rescue, fixed-identity clone p4, on-card payload refresh,
  verified factory-reset mask/clone identity, and approved physical
  rear-button runbook. Choose the root-access path only after inspecting the
  verified eMMC image.

## Hardware Bring-Up And J10 Capture - 2026-07-22

The complete sanitized record is
`notes/hardware-bringup-and-j10-findings-20260722.md`.

Key local results:

- A no-boot state with repeated clicking, stable `12.10 V`, and no board blue LED was resolved by fully reseating a loose SD card in the control-board slot. Normal LED behavior returned and clicking stopped.
- Breakout mapping is B5/B4/B3/B2/B1 -> terminals 1/2/3/4/5 and A1/A2/A3/A4/A5 -> terminals 6/7/8/9/10.
- Receive-only tests found no valid console on terminals 1, 2, 8, or 10 at the tested 115200/921600 rates.
- Terminal 3 produced valid frames at 38400. Representative payloads `40 00 00 0a 8c` and `40 01 00 0a 8c` have valid CRC-CCITT values and match documented set-target-temperature commands for sides 0 and 1.
- This functionally identifies terminal 3 as Linux-to-Frozen command traffic, but does not resolve `/dev/ttymxc0` versus `/dev/ttymxc2`, the return wire, Sensor mapping, or physical `ttymxc3` console location.
- Terminal 5/B1 was subsequently captured at 38400 and produced 52 CRC-valid
  Frozen-to-Linux response/diagnostic frames with no invalid or partial frames.
- J10 terminals 3 and 5 are therefore the two directions of the Frozen link.
  Neither is the recovery console, and CP2102N TX must not be connected to
  either actively driven endpoint.
- Decompiling this unit's exact DTB confirms `chosen/stdout-path` is i.MX8
  UART4 (`ttymxc3`) using native UART4 RXD/TXD pads. Variscite maps those to
  VAR-SOM connector pins 83/85; the Eight Sleep carrier breakout remains
  unidentified.

## Phase 0.6: Recovery Path And eMMC Backup

The SD clone is not enough. Local forensics confirmed the factory-reset path installs to internal eMMC (`/dev/mmcblk2` on the i.MX8MM Eight variant).

Before any eMMC write or normal modified boot:

- Independently review the two-phase on-card procedure.
- Preserve and independently verify the exact 13,570,670,592-byte clone
  prefix on `POD3BACKUP` before changing the clone's MBR.
- Add and format only exact clone p4 after its parent, partition index, and
  50,293,899,264-byte size are confirmed.
- Install and verify the fixed-identity on-card backup payload.
- Re-verify the exact clone sentinel, card size, partition UUIDs, and
  `factory-reset.service` mask offline.
- Perform the backup-only recovery boot to marked clone p4.
- Verify persistent status/logs, device selection, both portable hashes, and
  both compressed streams on the laptop.
- Inspect the raw image for U-Boot environment, live network configuration,
  `/cage`, and persistent identity/calibration state before choosing the
  later access method.

Preferred pre-reset backup targets:

```text
emmc-stock.img.gz
emmc-stock.img.gz.sha256
uboot-env-stock.txt
fw-env-config-stock.txt
persistent-stock.tar.gz
cage-stock.tar.gz
```

Selected path:

- The prepared clone masks factory reset and runs a backup-only recovery
  oneshot before network startup. The pending refreshed payload binds its only
  writable target to exact recovery-root partition 4 by parent, partition
  number, byte size, label, UUID, PARTUUID, marker, and cardinality. It selects
  exactly one separate non-removable A/B/cage eMMC candidate, rejects an eMMC
  with p4, places eMMC under a verified kernel read-only lock, images it to
  clone p4, archives cage read-only with `noload`, verifies the compressed
  artifacts, persists status/logs, unmounts p4, and requests clean poweroff.
- UART, recovery Wi-Fi, or normal-boot Wi-Fi are later access choices, not
  prerequisites for this backup.

Example only after target confirmation:

```bash
dd if=/dev/mmcblk2 bs=4M iflag=fullblock status=progress | gzip -c > /path/to/emmc-stock.img.gz
sha256sum /path/to/emmc-stock.img.gz > /path/to/emmc-stock.img.gz.sha256
```

`/dev/mmcblk2` is confirmed for this cloned recovery installer, but still verify live block-device names in the recovery/live shell before running any backup or write command.

## Phase 0.7: Isolated Network Before First Network-Enabled Boot

The backup-only recovery unit is ordered ahead of network startup and requests
poweroff when it completes or fails. Before any later network-enabled recovery
or normal-eMMC boot, the network barrier below must exist. Offline service
masking is defense in depth, not the primary privacy boundary.

Initial firewall posture:

- Pod WAN internet: block all.
- Pod to other LAN clients: block all except explicitly allowed hosts.
- Admin workstation to pod SSH: allow only when needed.
- Pod to local DNS: allow only to trusted local resolver.
- Pod to local NTP/chrony: allow. Local NTP is mandatory because the pod may lack a reliable RTC; the router or Home Assistant host can provide it.
- Pod to Home Assistant/MQTT: allow only after local-control software is intentionally installed.

Defense-in-depth domain block list:

```text
raw-api-upload.8slp.net
update-api.8slp.net
device-api.8slp.net
remote-connectivity-api.8slp.net
8slp.net
```

Also inspect and likely neutralize:

- `systemd-timesyncd` public fallback NTP.
- `systemd-resolved` fallback DNS.
- NetworkManager hardcoded DNS.
- `network-online.target` waits that can hang boot.
- mDNS/Avahi.
- Bluetooth/BLE provisioning surfaces. Recovery Stage A leaves
  `variscite-bt.service`, `bluetooth.service`, `bluez-alsa.service`, and
  `obex.service` activation paths intact, so it is IP-network isolated rather
  than completely radio-airgapped. The later access-hardening payload must
  inventory and suppress the full Bluetooth/OBEX activation surface unless a
  reviewed local function requires it; apply the same decision independently
  to both normal eMMC slots, including Capybara if not needed.
- Hostname and DHCP hostname leakage.

If the pod is Wi-Fi-only, the isolated SSID credentials will likely be baked into `rootfs.tar.gz` or live eMMC. Store all resulting SD, rootfs, and eMMC backups as secrets. Do not rely on "leave Wi-Fi unconfigured" as the privacy or defibrillator workaround unless local firmware inspection proves that is safe.

Use firewall logs or packet capture from boot time:

```bash
tcpdump -i <iot-vlan-interface> host <pod-ip-or-mac>
```

## Phase 1: Written Modification Plan Before Writes

Before any write to the clone, produce a written implementation plan that states:

- Exact target block device and how it was selected.
- Confirmation that original SD is absent.
- Confirmation that exactly one `A`/`B`/`cage` triad is attached.
- Whether a clone sentinel exists.
- Exact partitions that will be remounted read-write.
- Exact files that will change.
- Whether `rootfs.tar.gz` will be rebuilt.
- Whether changes apply to SD partition `A`, nested rootfs, live eMMC, or multiple targets.
- Which first-root method is being used: recovery-SD shell/oneshot, UART single-user, existing SSH, or destructive rootfs/button-reset fallback.
- File-level backup plan.
- Hashes before and after.
- Restore plan.
- Verification plan before boot.
- Verification plan after boot.

First-change scope:

- Add owner-controlled SSH key.
- Ensure SSH is reachable in the intended boot/install mode.
- Prove the owner key works and preserve a separate recovery path.
- Only then remove or disable every vendor/default SSH key.
- Disable or neutralize vendor cloud/update/reverse-connectivity paths.
- Preserve stock thermal-control behavior.
- Preserve or replace any bootcount reset behavior needed for successful boots.
- Do not install thermal-control replacement software yet.

## Phase 2: Write Script Requirements

Any write script must have:

- `--dry-run`.
- Explicit `--target`.
- Refusal if original-card ambiguity exists.
- Refusal if two disks share the `A`/`B`/`cage` triad.
- Refusal if expected clone sentinel is missing after the sentinel phase.
- Read-back validation of partition labels from the resolved target.
- File-level backups with timestamps.
- A manifest of every changed file.
- Hashes for original and modified `rootfs.tar.gz`.
- Clear logs to stdout and a log file.
- No network access.
- No package installation.
- No destructive block-device operation unless that operation has its own separate hardened script and confirmation.

Suggested structure:

```text
scripts/
  inspect_pod3_clone.sh
  mark_clone_sentinel.sh
  prepare_recovery_sd_first_root.sh
  prepare_pod3_ssh_only.sh
  rebuild_rootfs_tarball.sh
  verify_pod3_clone_changes.sh
  restore_pod3_clone_files.sh
notes/
logs/
manifests/
backups/
```

The whole-disk SD restore workflow is dangerous enough to require its own hardened script. Do not bury `dd of=/dev/...` in a general helper.

## Phase 2.5: Pre-Boot Service Classification And Watchdog Neutralization

This phase is a prerequisite for the first isolated boot, even though no thermal-control software is installed yet. Do not boot the modified image on an air-gapped VLAN until the offline reboot/watchdog and bootcount behavior has been classified from the extracted rootfs.

Do not simply mask every vendor service. Some services are cloud/update surfaces; others are part of the stock thermal safety path.

Local-forensics classification:

- Pure telemetry/OTA: disable or mask before first normal eMMC boot if present and not needed for recovery. Confirmed examples: `journalbeat` -> `nrl.8slp.net:5044`, `swupdate`, `swupdate-progress`, `swupdate.socket`.
- Provisioning/reverse-connectivity: inspect first, then neutralize after preserving needed local identity. Confirmed high-priority example: `burrow`, because it can unpack `/cage/provisions.tgz`, install WireGuard `wg0.conf`, copy Wi-Fi profiles and SSH host keys, and personalize `swupdate.cfg`.
- Thermal bridge for sidecar path: keep alive for sidecar/MITM control unless intentionally doing full replacement. Confirmed examples: `dac`, `frank`, `frankenfirmware`.
- Runtime support/identity: keep until live state is understood. Examples: `capybara`, `cagekeeper`.
- Health/watchdog: replace only the unsafe/offline-reboot part with a minimal local equivalent if needed. Confirmed example: `defibrillator`, which also clears `upgrade_available=0`.

Safest first-boot posture:

- Privacy comes from the firewall/VLAN first.
- Prefer offline neutralization from the recovery environment after eMMC imaging, so the unmodified stock eMMC never performs a normal networked boot.
- Disable only pure telemetry/OTA components offline until service dependencies are known.
- Preserve the stock thermal bridge for first SSH inspection.
- If `defibrillator` or another health service reboots the pod when WAN is blocked, neutralize that offline-reboot behavior before first isolated boot.
- If any service clears U-Boot bootcount or `upgrade_available`, preserve that specific boot-success behavior with a minimal local oneshot before disabling the service.

Public sources support these service names as likely relevant, but exact names differ by firmware and must be confirmed locally:

```text
dac
frank
frankenfirmware
capybara
defibrillator
swupdate
swupdate-progress
swupdate.socket
journalbeat
burrow
cagekeeper
eight-kernel
telegraf
vector
```

Specific offline tasks:

- Identify all cloud/update/reverse-connectivity units.
- Identify `defibrillator` behavior on this firmware.
- Identify whether U-Boot bootcount rollback is enabled.
- Grep the whole extracted rootfs for every writer of `fw_setenv`, `bootcount`, and `upgrade_available`; do not assume `defibrillator` is the only writer.
- Verify `fw_env.config` against the live recovery environment before relying on any `fw_setenv` oneshot; the extracted config points at `/dev/mmcblk1`, and MMC numbering can change depending on whether the SD is present.
- Inspect live eMMC `/cage` for `provisions.tgz`, `*.nmconnection`, `ssh_host*`, `wg0.conf`, and persistent `/persistent` state before disabling `burrow`.
- Re-check both partition `A` and the extracted/live rootfs for every `install_yocto.sh`, `factory-reset.sh`, and `factory-reset.service` caller before booting a modified recovery SD.
- Recovery backup target must be an external ext4 filesystem; FAT32/vfat is not acceptable for large eMMC images.
- Back up U-Boot environment before editing, if accessible.
- If a watchdog service is responsible for clearing bootcount, replace only that part with a minimal local boot-success oneshot before disabling its network/offline reboot behavior.

Possible boot-success oneshot, only after local proof:

```bash
fw_setenv upgrade_available 0
fw_setenv bootcount 0
```

Do not add that blindly. First confirm `fw_env.config`, environment location, current env contents, and which bootcount variables the firmware actually uses.

Searches:

```bash
sudo grep -RInE "fw_setenv|fw_printenv|bootcount|bootlimit|upgrade_available|altbootcmd|mmcpart|current_slot|defibrillator|heartbeat|brain|google|microsoft|cloudflare|1\.1\.1\.1|8\.8\.8\.8" "$ROOT" 2>/dev/null
```

## Phase 3: SSH-Only / No-Thermal-Control Milestone

Desired outcome:

- Owner can SSH into the pod on the isolated network.
- SSH uses owner-controlled key auth.
- Vendor/default keys are removed or disabled.
- Password login is disabled unless explicitly retained for temporary recovery.
- Root login policy is explicit.
- The pod cannot reach WAN.
- No custom thermal-control code is running.
- Stock thermal bridge services are preserved for the first sidecar-oriented SSH inspection unless Phase 2.5 proves a narrower safe disablement.
- Any offline-reboot/watchdog and bootcount issue discovered in Phase 2.5 is already neutralized before this first isolated boot.

Potential SSH paths:

```text
/etc/ssh/authorized_keys
/etc/ssh/sshd_config
/etc/ssh/sshd_config_readonly
/root/.ssh/authorized_keys
/home/root/.ssh/authorized_keys
/home/*/.ssh/authorized_keys
/etc/systemd/system/sockets.target.wants/sshd.socket
/lib/systemd/system/sshd.socket
/lib/systemd/system/sshd@.service
```

Verify persistence before relying on SSH:

- read-only-rootfs hooks,
- volatile overlays,
- `/persistent`,
- `/deviceinfo`,
- `/cage`,
- authorized-key path from `sshd_config`.

If UART console is available, verify the key path from the live boot before disconnecting recovery access.

## Phase 4: Live Pod Inspection Over SSH

Once SSH works and firewall isolation is active, collect live state before replacing anything.

Read-only live commands:

```bash
hostnamectl
uname -a
cat /etc/os-release
mount
findmnt
ip addr
ip route
ss -tulpn
systemctl --no-pager --type=service --state=running
systemctl --no-pager list-unit-files
systemctl --no-pager list-timers
journalctl -b --no-pager | tail -300
ps auxww
fw_printenv 2>/dev/null || true
wdctl 2>/dev/null || true
ls -lah /dev/watchdog* 2>/dev/null || true
```

Hardware/interface discovery:

```bash
ls -lah /dev/serial* /dev/tty* 2>/dev/null
dmesg | grep -Ei "tty|serial|usb|i2c|spi|uart|watchdog"
lsmod
```

Do not write to UARTs or MCU interfaces yet.

Avoid "sniffing" stock serial by opening a live UART from a second process. UART is point-to-point and a second reader can steal bytes from the vendor daemon. Prefer static source review or a `dac.sock` MITM/proxy approach if live protocol validation is needed.

## Phase 5: Candidate Project Review

Review exact commits before running any project.

Required review searches:

```bash
rg -n "sentry|telemetry|analytics|crash|webhook|discord|update|self-update|github.com|curl|wget|8slp|eight|device-api|raw-api|remote-connectivity|mqtt|http|listen|0.0.0.0|password|token|auth|retain|LastWill|QoS|temperature|duration|43200|watchdog|fw_setenv"
```

Review checklist:

- Outbound network destinations.
- Telemetry/crash reporting.
- Update checks and self-update code.
- Calls to Eight Sleep domains.
- Install scripts and service files.
- What runs as root.
- Open ports and authentication.
- LAN control surface.
- Dependency lockfiles.
- Reproducible build path.
- Temperature min/max clamps.
- Deadman/fail-off behavior.
- Behavior on crash, UART stall, MQTT outage, HA outage, broker outage, and sensor invalid data.
- Whether release binaries can be built from source.

### opensleep Review Notes

Verified at reviewed commit:

- Pod 3 is documented as fully supported and the only tested version.
- It is a Rust full replacement for stock DAC/Frank/Capybara-style userland.
- It uses MQTT and manual Home Assistant YAML examples.
- Setup docs tell users to disable `dac`, `frank`, `capybara`, `swupdate-progress`, `swupdate`, and `defibrillator`.
- Public opensleep source/docs contain conflicting mapping wording, but both
  captured stock configurations independently resolve Frozen to
  `/dev/ttymxc2` and Sensor to `/dev/ttymxc0`. The reviewed opensleep manager
  source uses the same mapping; only its `BACKGROUND.md` subsystem prose says
  the opposite. Use the local stock evidence for this unit.
- It publishes MQTT availability `online` retained, but the Last Will `offline` is not retained at the reviewed commit. That can leave stale retained availability.
- Temperature profile values are read from `config.ron` and converted to centidegrees without an obvious hard clamp in the reviewed source.

Use opensleep as:

- Best protocol and full-replacement reference for Pod 3.
- A possible final path only after adding explicit clamps, deadman behavior, retained-availability fix, and external kill-switch integration.

### Free Sleep Review Notes

Verified at reviewed commit:

- Supports Pod 3 with SD card, Pod 3 no-SD, Pod 4, and Pod 5 per README/install docs.
- Provides local web UI and REST API on port `3000`.
- Install docs use `/bin/bash -c "$(curl ... install.sh)"`.
- `scripts/install.sh` downloads the repo, installs Volta via `curl | bash`, installs Node, creates systemd services, and attempts to update time from Google.
- `scripts/update.sh` unblocks internet, re-runs the remote install script, then blocks internet again.
- `scripts/block_internet_access.sh` allows Sentry IPs by default unless `ALLOW_SENTRY=false`.
- Server-side Sentry exists but default service DB has `sentryLogging.enabled: false`.
- Frontend Sentry exists in `app/src/sentry.tsx` and initializes when `VITE_ENV=prod`.
- Biometrics Sentry exists and defaults to enabling Sentry if its service check fails.
- REST routes have no obvious authentication middleware in the reviewed route setup; CORS is not authentication.
- `updateDeviceStatus.ts` sets `43200` seconds when a side is turned on.

Use Free Sleep only as:

- A practical local UI path after forking or building offline.
- Must strip Sentry, disable updater, remove update sudoer, bind/limit API exposure, and add network firewall rules.
- Do not use its default install/update scripts for this privacy target.

### Lunaris Review Notes

Verified at reviewed commit:

- Rust, Home Assistant first, MQTT discovery.
- README says Pod 3 "should work, untested"; Pod 4 is the focus.
- Default topic prefix is `lunaris/pod4`.
- `--pod 3` exists and changes sensor baud default to `115200`.
- Frozen default serial device is `/dev/ttyS1`, but machine config and CLI can override; docs note Pod 3 opensleep-style paths. Treat all serial paths as `Must confirm locally` before running Lunaris on Pod 3.
- Self-update polling defaults to `43200` seconds and can be disabled with `--self-update-poll-secs 0`.
- Internet access sensor probes the configured URL every 60 seconds; default URL is the Lunaris GitHub project.
- Self-update/probe HTTP uses native TLS with certificate verification disabled in source.
- Climate min/max defaults are 13 C and 47 C; source clamps received climate temperatures to this range before building `SetTargetTemperature`.
- MQTT Last Will uses retained `offline`.
- Lunaris restores some retained state topics at startup and can re-enqueue target temperature commands based on retained climate state.

Use Lunaris as:

- A Home Assistant discovery reference.
- A later experimental path only with self-update disabled, internet probe disabled/pointed local, Pod 3 serial paths confirmed, retained-state replay reviewed, and safety guardrails tested.

### ninesleep / ninesleep-go Review Notes

Verified at reviewed commits:

- ninesleep documents modifying `/opt/images/Yocto/rootfs.tar.gz` on SD partition 1 and factory-resetting from it.
- ninesleep replaces `dac` and exposes HTTP bound to `0.0.0.0`.
- ninesleep documents disabling update/telemetry services and notes Frank may still send to `raw-api-upload.8slp.net`.
- ninesleep-go documents copying and patching `rootfs.tar.gz`.
- ninesleep-go defaults to a MITM mode in its systemd unit.
- ninesleep-go exposes Gosthome/ESPHome-style API on `0.0.0.0:6053` and optional HTTP UI on `0.0.0.0:8080`.
- ninesleep-go MITM logic stops/restarts `dac` and attempts to let stock DAC reconnect if ninesleep-go fails.
- ninesleep-go has a heat loop that refreshes a 21600 second duration hourly.

Use these as:

- References for rootfs patching and `dac.sock`/MITM patterns.
- Possible basis for a sidecar-first controller if LAN exposure is locked down and auth/firewall posture is acceptable.

## Phase 6: Controller Decision

Do not choose based on polish alone.

Decision matrix:

- Current default: sidecar/MITM-first custom blend, not full replacement first.
- `Sidecar/MITM fork`: likely safest first local-control architecture if it preserves stock thermal duration/deadman behavior and WAN is blocked.
- `Free Sleep fork`: fastest UI path, but largest privacy/supply-chain surface.
- `ninesleep-go fork`: useful MITM/fallback architecture and HA native API, but needs LAN auth/exposure review, an ESPHome-native encryption/auth decision, and maturity review of its Gosthome dependency.
- `opensleep fork`: strongest code-review/full-replacement posture for Pod 3, but needs safety patches.
- `Lunaris fork`: best HA discovery model, but Pod 3 support and self-update/probe behavior must be tamed.
- `Custom`: only if the above cannot be made acceptable.

Full-replacement acceptance criteria:

- Hard temperature clamp immediately before any `SetTargetTemperature`.
- Conservative min/max, initially no wider than approximately 13-43 C unless owner explicitly changes it.
- App-level deadman that sends disabled/off on controller stall where possible.
- Correct offline retained MQTT availability.
- No retained command replay that can reheat unexpectedly.
- Safe behavior on MQTT/HA/broker outage.
- External smart-plug kill automation.
- No MCU flashing. The only permitted future `JumpToFirmware` experiment is
  the separately reviewed literal-only known startup flow, with no automatic
  retry or follow-on command.
- Treat the volatile Frozen communications gate as a cold-start interlock,
  never as the runtime deadman; once enabled it persists until full power
  loss.

## Phase 7: Home Assistant Integration Design

Preferred local transports:

- MQTT for opensleep/Lunaris/custom MQTT paths.
- ESPHome-native/Gosthome for ninesleep-go-style sidecar paths if encryption/auth and LAN exposure are reviewed.

MQTT-specific preferences:

- MQTT broker on trusted always-on host, usually same host/network zone as Home Assistant.
- Pod has a dedicated MQTT username/password.
- Decide explicitly between MQTT over TLS, usually port `8883`, and plaintext MQTT on a truly isolated VLAN. If plaintext is accepted, document that acceptance.
- Pod can publish only its own state/availability topics and subscribe only its own command topics.
- Home Assistant or another trusted publisher owns `homeassistant/#` discovery topics; the pod should not need write access to all discovery topics unless reviewed.

ESPHome-native/Gosthome policy:

- Do not expose the API broadly on `0.0.0.0` without firewall restrictions.
- Prefer an ESPHome Noise key or equivalent reviewed auth/encryption.
- Disable optional HTTP UI unless explicitly needed and separately firewalled.

Retain policy for MQTT:

- Command topics: `retain=false`, QoS 1.
- State topics: `retain=true` where needed for HA repopulation.
- Availability: retained `offline` Last Will and retained `online` on connect.
- Never rely on retained command topics for thermal state.
- Review any project that replays retained state into hardware commands on restart.

Minimum useful entities:

- One climate entity per active side.
- Water/current temperature sensors.
- Availability binary sensor.
- Presence left/right/any binary sensors if reliable.
- Prime button behind confirmation.
- Diagnostics for controller version, link status, and time sync.

Exclude for MVP:

- Biometrics stream, HR/HRV/sleep-stage pipeline, and on-device biometric DB. These add CPU, storage, privacy, and attack surface for low initial value.

Safety automations:

- If controller availability goes offline, turn off upstream smart plug.
- If water temperature or state timestamp stops changing for N minutes while heating/cooling is active, turn off upstream smart plug.
- If target temperature exceeds configured safe range, turn off upstream smart plug and notify.

Time:

- Local NTP/chrony is mandatory.
- Scheduled thermal actions should require a confirmed synced clock.

## Phase 8: Thermal Safety Model

Treat thermal control as safety-relevant.

Before enabling control:

- Identify which process enforces duration limits.
- Determine whether the Frozen STM32 enforces duration/auto-off without Linux.
- Determine whether Frank/DAC must periodically refresh duration.
- Define max/min water target temperatures.
- Define ramp-rate limits if applicable.
- Define sensor validity checks.
- Define pump/fan/reservoir interlocks.
- Define safe state on crash, reboot, network loss, MQTT loss, HA loss, broker loss, UART stall, and sensor error.
- Define watchdog and bootcount behavior.
- Preserve or replicate any stock safety constraints.

Initial controller progression:

1. Read-only monitoring.
2. Presence and water-temperature reading.
3. Current setpoint reading.
4. Conservative setpoint write with short duration.
5. Timed run while awake and observing.
6. Unattended run only after external kill automation is tested.
7. Alarms/scheduling.
8. Prime/calibration.

Never flash the STM32 MCUs unless the owner explicitly changes the project scope and has a tested recovery method.

## Rollback Plan

Rollback must account for eMMC.

Possible rollback methods:

- Restore files inside cloned SD `rootfs.tar.gz`.
- Rebuild clone from the verified SD image.
- Button-reset from a known-good rootfs if confirmed safe.
- Restore eMMC from `emmc-stock.img.gz` if captured.
- Use UART console to repair systemd/fstab/ssh errors.
- Power kill through upstream smart plug if thermal behavior is unsafe.

Do not rely on "reinsert original SD" as a passive rollback unless local evidence proves the pod normally boots from SD. Public evidence suggests normal runtime is eMMC.

Before booting a modified clone, record:

- Partition table.
- Hashes of original and modified `rootfs.tar.gz`.
- Changed-file manifest.
- U-Boot environment backup if available.
- eMMC backup hash or documented accepted risk.

## Deliverables For The Coding Agent

Initial deliverables:

- `notes/pod3-layout.md`
  - Partition layout, install flow, eMMC/SD evidence, rootfs target decision.
- `notes/pod3-cloud-update-services.md`
  - Services, endpoints, reverse-connectivity, and disablement plan.
- `notes/pod3-watchdog-bootcount.md`
  - Defibrillator, watchdog, U-Boot bootcount, and safe replacement plan.
- `notes/pod3-thermal-safety.md`
  - Stock duration/deadman evidence and controller safety requirements.
- `scripts/inspect_pod3_clone.sh`
  - Read-only inspection script.
- `scripts/mark_clone_sentinel.sh`
  - First explicit clone-only write script.
- `scripts/prepare_recovery_sd_first_root.sh`
  - Dry-run-first recovery SD modifier that disables factory reset, masks the
    service that can remove the `ttymxc3` serial console, installs a
    recovery-only root serial autologin drop-in, and installs a guarded
    read-only eMMC backup oneshot. It also has a narrowly scoped
    `--refresh-prepared-backup` mode for updating the backup script/unit and
    only the recovery SD's `/dev/mmcblk2p3 /cage` fstab entry on the
    already-prepared clone. The current rendered oneshot requires exact marked
    recovery-root partition 4, persists status/logs, uses fail-closed device
    and capacity checks, verifies portable hashes, cleanly unmounts the target,
    and requests clean poweroff after either completion or handled failure.
- `scripts/prepare_oncard_backup_partition.sh`
  - Two-phase fixed-identity host tool that first writes and independently
    verifies the complete clone prefix on `POD3BACKUP`, then—under a separate
    acknowledgment—adds and formats only exact clone p4 with MBR byte-scope and
    pre-`mkfs` size proof.
- `scripts/prepare_pod3_ssh_only.sh`
  - Dry-run-first SSH-only modifier.
- `scripts/verify_pod3_clone_changes.sh`
  - Offline verification script.
- `manifests/`
  - Change manifests and hashes.

Later deliverables:

- Source review report for exact chosen project commit.
- Offline build/install procedure without one-line installers.
- Home Assistant MQTT entity/discovery plan.
- Firewall rule list.
- Recovery procedure.

## Claude Review Follow-Up Notes

Claude's earlier reviews were useful, but several specifics were public-source inference until Phase 0.5. Local forensics now resolves some of those assumptions:

- Confirmed: the stock SD button-reset path installs to internal eMMC and is destructive to current eMMC state.
- Confirmed: for this i.MX8MM Eight recovery image, `install_yocto.sh` targets `/dev/mmcblk2`; future live commands must still re-check block-device names before acting.
- Confirmed: `defibrillator.sh` uses an approximately 5-minute offline failure threshold and probes `1.1.1.1`, `8.8.8.8`, and a VPN endpoint when Wi-Fi is configured.
- Confirmed: the SD U-Boot initial env includes `bootlimit=3` and an `altbootcmd` that toggles `mmcpart` between `1` and `2`.
- Confirmed in extracted rootfs: `defibrillator.sh` writes `upgrade_available=0`; `factory-reset.sh` writes `bootcount=0`; `globals.sh` writes `bootcount=0` in the update-success path. Live `fw_printenv` is still required before writing any bootcount replacement logic.
- Partially resolved: Frank exposes `heatTimeL/heatTimeR`, a
  `TemperatureScheduler`, and a timeout-off path; the vendor tester uses a
  finite `7200` argument. The exact maximum and any independent Frozen-side
  enforcement remain unresolved and require safe dynamic acceptance tests.
- Partially resolved: J10 terminal 3/B3 is Linux-to-Frozen and terminal 5/B1 is
  Frozen-to-Linux at 38400. The completed calibrated sweep found no credible
  115200 UART4 console output on any other J10 contact. The associated Linux
  physical carrier breakout of UART4 SoM pins 83/85 remain unresolved. Stock
  image evidence now maps Frozen to `/dev/ttymxc2` and Sensor to
  `/dev/ttymxc0`. Do not run any UART-owning full-replacement controller until
  its ownership and safety behavior are separately validated.
- Still unresolved: Free Sleep frontend Sentry behavior in normal installs must be verified from its build config and shipped bundle before use.
- Still preferred: sidecar/MITM-first for basic private Home Assistant control with stock safety preserved. Leading candidates are a hardened ninesleep-go-style MITM fork or a minimal `dac.sock` bridge; Free Sleep is faster but has a larger audit surface.
- Still valid: opensleep remains valuable, but unattended full replacement requires clamp, deadman, retained availability fix, off-on-exit, time-sync gate, and external kill integration.
- Still valid: destructive `rootfs.tar.gz` rebuild/button-reset should be fallback or persistence work, not the primary first-root path, unless eMMC is already backed up or the owner accepts the risk.
- Still valid: ESPHome-native via a hardened ninesleep-go-style sidecar may be less infrastructure than MQTT for basic Home Assistant control, but it still needs an explicit auth/encryption and firewall decision.
- Latest script review status: `mark_clone_sentinel.sh` executed successfully
  and the sentinel is verified. The original preparation and external-target
  reliability refresh completed against the clone. The
  `20260726T030546Z-backup-refresh` audit verifies that installed historical
  payload, safe fstab policy, masks, and rollback copies. After the safe USB
  failure, the fixed on-card replacement and its two actual-device no-write
  dry runs were completed. Phase 1 later copied the exact clone prefix but
  failed when the SanDisk archive disconnected during hashing. A cooled full
  read verified the exact image, and durable pre-p4 sector-0 insurance is now
  committed. Authorized journal recovery and an immediate read-only
  filesystem check succeeded, but the mandatory post-repair hash caused a
  second physical disconnect under active cooling. Phase-1 finalization never
  ran; the owner later waived that prerequisite and authorized the
  sector0-insured p4 and payload path documented below.
- First physical recovery result: recovery SD boot and U-Boot button selection
  succeeded, but the backup service failed at 5.4 seconds because no
  `POD3BACKUP` block device existed. The active DTB disables both USB
  controllers. Clean poweroff completed by 6.9 seconds; factory reset had no
  current-boot entries and eMMC was only enumerated, not mounted. The clone's
  raw environment changed to `mmcdev/mmcblk=1`, proving `saveenv` wrote the
  SD. The external-USB design is closed. The exact clone-prefix rescue,
  p4-creation tool, fixed runtime identity gates, sparse-MBR test, and draft
  second-boot runbook are implemented in
  `notes/oncard-backup-partition-procedure-review-20260726.md`.
- Current storage hard stop: the SanDisk has now disappeared from USB twice
  during sustained reads/writes. The owner decided the full-prefix rescue will
  not block progress and accepted the exact committed sector-0 artifact as the
  rollback basis. The corrected p4 workflow no longer uses `POD3BACKUP`, keeps
  p1–p3 individually read-only while the parent/p4 write window is open, and
  persists its audit inside p4. After one safe stop on legacy CHS
  normalization and an exact sector-0 rollback, the bounded-sector retry
  created and verified p4. The fixed on-card partition-A payload refresh then
  completed at `20260726T081635Z` and passed offline verification. The next
  gate is final physical-runbook review and explicit owner authorization; see
  `notes/oncard-backup-payload-refresh-result-20260726.md`.
- Latest physical review status: the TC2050 fixture fits and all ten paths are
  continuity-mapped. Terminal 3/B3 is Linux-to-Frozen and terminal 5/B1 is
  Frozen-to-Linux at 38400. The corrected calibrated sweep found no credible
  normal-boot console output on J10. Exact DTB and Variscite evidence place
  `ttymxc3` UART4 on SoM pins 83/85, but their carrier breakout is not proven.
  At pause, Pod power and CP2102N USB are disconnected and every Pod LED is
  dark.
- 2026-07-27 coverage correction: the raw backup is exact and complete for
  `/dev/mmcblk2`, which is the eMMC user area. Recovery dmesg separately
  enumerated `boot0`, `boot1`, and RPMB; those regions are not in the image.
  U-Boot/SPL are present in the user area, but bootability after a restore
  remains unproven until `boot0`/`boot1` and EXT_CSD boot selection are
  captured read-only.
- 2026-07-27 first-access correction: harden both slots in one offline pass;
  mask `frank.service` outright; keep p3 unmounted; redirect NetworkManager's
  keyfile path to each rootfs; and derive the minimalist suppression set from
  each stock slot's actual unit symlinks. Stock uses Vector/Jetstream rather
  than Journalbeat, and Burrow exists but is not enabled.
- 2026-07-27 owner-access implementation checkpoint: the candidate keeps
  direct root SSH disabled, installs one owner key for `rewt`, makes its prior
  password unusable without locking PAM access, grants `rewt` passwordless
  root escalation, installs one permanent-MAC WPA-PSK profile and private
  NTP, suppresses p3/cloud/update/MCU/thermal/Bluetooth paths, and converges
  both A and B through a fixed-path transaction with rollback. Source tests,
  exact-stock target-binary checks, and an exact-clone no-write dry run pass.
  The pushed packet and its exact post-review hardening delta passed
  independent review. Private-input preparation and the actual-input
  no-write dry run are complete. Independent review of that checkpoint also
  passed. Separately authorized Gate C clone-p1 installation then completed
  with independent local verification and restored read-only state. The
  installed-state review passed and the owner separately authorized Gate D.
  The attended Gate D run subsequently returned local success for both A and
  B, consumed the arm, preserved complete rollback evidence, and relocked all
  eMMC regions. Independent Gate D/Gate E review passed with no blocking
  correction. Verified two-device custody of the sensitive rollback sets
  subsequently passed. The later no-SD Gate F assumption was disproven on
  this unit: the SD supplies the known working bootloader/environment path.
  The golden original was identified and preserved, and two independent
  reviews passed an exact-range method to restore its pristine
  `mmcdev/mmcblk=2` environment onto the safe modified clone. The separately
  authorized 4 KiB correction, full 8 MiB byte-scope proof, durable preimage
  custody, and independent post-write checks all passed. The modified clone
  is now the normal-boot carrier. Gate F was subsequently authorized and
  passed locally on slot A; no Home Assistant or actuation path was enabled.
- 2026-07-27 UART-source correction: A and B were read separately and both map
  Sensor to `/dev/ttymxc0` and Frozen to `/dev/ttymxc2`. Opensleep's manager
  source matches; its `BACKGROUND.md` contradicts itself. This does not block
  the selected Frank-owned `dac.sock` bridge.

Remaining questions for a second opinion after local forensics:

- Review the locally captured terminal-3 frames in `notes/hardware-bringup-and-j10-findings-20260722.md`: do they support any stronger mapping than Linux-to-Frozen command direction at 38400 without overclaiming the Linux device node?
- Review the completed corrected sweep in
  `notes/j10-corrected-receive-sweep-results-20260725.md`: does any result
  justify a narrower conclusion than “no accessible normal-boot UART4 console
  on J10,” or any further powered J10 test?
- Review every question in
  `notes/oncard-backup-partition-procedure-review-20260726.md`, especially
  prefix-restore admissibility, MBR byte scope, exact pre-mkfs identity,
  cleanup read-only state, and runtime eMMC-p4 exclusion.
- Review the implemented normal-boot owner-key path and equivalent A/B
  hardening packet: chosen root-capable policy, owner-only effective key
  lookup, p3 suppression plus rootfs NetworkManager path, explicit permanent
  MAC, open-profile removal, local NTP, bounded access repair, complete
  first-boot vendor/MCU-update suppression, eMMC write-window containment,
  and rollback/failure behavior.
- For bootcount handling, is `upgrade_available=0` sufficient on this U-Boot build, or should a boot-success oneshot also set `bootcount=0` after live `fw_printenv` confirms the active env?
- Which sidecar base is easiest to harden while preserving stock thermal behavior: ninesleep-go MITM fork or a minimal new `dac.sock` bridge?
- What exact rootfs files prove the stock duration/deadman location, and what tests should confirm it without unsafe heat runs?
- Review the local Frozen `/dev/ttymxc2` and Sensor `/dev/ttymxc0` mapping
  evidence before any component takes exclusive ownership of either UART.
- If ESPHome-native/Gosthome is used, what is the cleanest auth/encryption configuration and does Home Assistant support it reliably for this implementation?
- Review the leading replacement for disabled recovery USB: a dedicated
  fourth ext4 partition in the clone's verified 46.85 GiB unallocated range,
  with exact root-disk/partition/UUID/marker gates and immediate post-backup
  copy to separate storage.

## Open Questions For The Owner

These are not blockers for offline documentation, but they matter before writes:

- What SSH public key should be installed?
- Is a dedicated WAN-blocked SSID with deterministic static addressing ready
  for the isolated-Wi-Fi recovery path?
- What isolated SSID and PSK should be installed, if any?
- What local DNS and NTP servers should the pod use?
- What Home Assistant IP and MQTT broker IP will be used?
- Is root SSH key login acceptable, or do you want a named admin user if feasible?
- Should password login be fully disabled on first modified boot?
- Are you willing to require an upstream smart plug for unattended thermal control?
- If eMMC cannot be imaged before reset, are you willing to accept that risk?

## Definition Of Done For First Milestone

The first milestone is complete only when:

- Original SD remains untouched.
- Clone identity is unambiguous.
- The boot/install model is proven from local files.
- The modification target is proven.
- eMMC backup exists, or owner explicitly accepted the risk of proceeding without it.
- The backup-only recovery run has persistent success evidence and portable
  hashes.
- The later SSH-only modification is documented and reversible.
- Vendor cloud/update/reverse-connectivity services are identified and disabled or blocked.
- Defibrillator/watchdog/bootcount behavior is understood enough to avoid reboot loops.
- An isolated network is active before the first normal networked boot.
- Owner can SSH in with their key before any eMMC modification phase that
  depends on remote access.
- Firewall logs show no successful WAN access.
- No custom thermal-control code has been installed.
- Live inspection report has been captured.
