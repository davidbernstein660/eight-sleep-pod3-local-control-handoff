# Backup-First Recovery Procedure Review — 2026-07-26

## Disposition

The read-only audit, independent review, refresh dry run, approved clone-only
write, offline post-write verification, and corrected physical-runbook review
have completed. The first physical attempt then disproved the external-USB
target assumption: both USB controllers are disabled in the active DTB. The
historical USB runbook is no longer authorized. See
`notes/first-recovery-boot-result-20260726.md`.

The proposed sequence is now:

1. stop the physical-console hunt;
2. harden and independently review the existing read-only eMMC backup path;
3. refresh that backup payload and make the recovery-only `/cage` fstab entry
   non-automatic and read-only on the already-prepared clone;
4. verify the clone identity and destructive-service mask offline;
5. perform one backup-only recovery boot;
6. verify the resulting images and hashes on the laptop; and
7. inspect the eMMC image before choosing normal-boot Wi-Fi, recovery Wi-Fi,
   or another root-access path.

No Home Assistant controller, MQTT service, recovery Wi-Fi configuration, or
owner SSH access is currently installed.

## Current Physical State

- The modified clone has been removed from the powered-off Pod and is attached
  to the laptop as `/dev/sdc`.
- The card and all three partitions have temporary kernel read-only flags.
- Partitions A, B, and cage are mounted `ro,norecovery` at `/mnt/podA`,
  `/mnt/podB`, and `/mnt/podCage`.
- The complete J10/CP2102N fixture has been removed.
- The original SD remains the golden master and must stay physically separate.
- `POD3BACKUP` is attached to the Linux laptop as UUID
  `426feb3a-3556-4579-875c-9604ca35f604`.
- Its ext4 marker `POD3_BACKUP_TARGET_OK` is present.
- It has about 27 GB available and no eMMC backup run directory yet.
- It was remounted read-only at `/mnt/pod3backup` on 2026-07-26.
- No Pod power, clone write, or eMMC access has occurred during this read-only
  audit.

Reconfirm every physical statement immediately before acting.

## Independent Audit Of The Previously Installed Backup Template

The recovery template embedded in
`scripts/prepare_recovery_sd_first_root.sh` was audited command by command.

Confirmed:

- There was no command that writes to the selected eMMC.
- The full-device image source was `dd if="$emmc"`.
- The cage partition was mounted only with `mount -o ro,noload`.
- The only `mount -o rw` target was the external volume labeled
  `POD3BACKUP`.
- There was no `dd of=`, `mkfs`, partitioning command, `wipefs`,
  `blkdiscard`, or `fw_setenv` in the recovery template.
- Candidate selection required exactly one non-root `mmcblk*` device with
  `removable=0` and `A`/`B`/`cage` labels.
- The recovery SD is authoritatively excluded by comparing every candidate
  with the current root disk. Do not rely on the SD host always reporting
  `removable=1`; MMC drivers are not consistent enough for that to be called
  an independent guarantee.

The main destructive risk remains inserting the original unmodified SD and
using the rear recovery/factory-reset button. Its enabled stock
`factory-reset.service` calls `install_yocto.sh -u` and can overwrite eMMC.

Audit boundary: the recovery script begins only after U-Boot and the kernel
have run. The read-only clone audit now proves that the rear-button branch runs
`saveenv` before Linux. Recovery `/etc/fw_env.config` maps that environment to
`/dev/mmcblk1` at offset `0x400000`, while both fstab and the installer identify
eMMC as `/dev/mmcblk2`. A direct read of clone `/dev/sdc` at byte offset
`0x400000` produced the matching environment and SHA-256
`080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a`.
Its current saved values are `mmcdev=2`, `mmcblk=2`, `mmcpart=1`, and
`mmcautodetect=no`; the button branch changes the first two to `1` and calls
`saveenv`.

The converging evidence is most consistent with the known pre-Linux
environment write landing on the modified recovery SD, not eMMC. This remains
an inference: `/etc/fw_env.config` controls Linux `fw_printenv`/`fw_setenv`,
while U-Boot `saveenv` ultimately follows the U-Boot build's configured or
board-selected environment backend. Do not conflate `mmcdev` (the selected
boot/rootfs device variable) with the environment-storage device.

The decisive test is to re-read and hash the clone's 4 KiB range at
`0x400000` after the recovery boot. Partition 1 starts at sector `16384`
(`8 MiB`), so the range is in the raw pre-partition gap and cannot be changed
by ordinary partition-A filesystem activity. A changed hash confirms the SD
write; an unchanged hash requires checking the eMMC image's corresponding
range and revisiting the backend inference.

The script still cannot prevent an unknown bootloader-side write, so the
resulting eMMC image remains accurately described as the earliest controlled
post-recovery-boot image.

## Defects Found In The Previous Blind-Backup Path

The earlier script was read-only with respect to eMMC, but it was not yet a
good blind operator workflow:

1. `run.log` and `DONE` existed only below volatile `/run`.
2. `POD3BACKUP` was synced but never unmounted.
3. The cage-archive `sha256sum` had no `|| fail`.
4. `dd` lacked `iflag=fullblock`.
5. There was no free-space preflight.
6. The systemd oneshot had no explicit infinite startup timeout. A platform
   default timeout could kill a long `dd | gzip`.
7. Generated checksum files contained absolute recovery mount paths, making
   later verification dependent on mounting the USB at the same path.
8. The script did not explicitly refuse a raw image if an eMMC partition had
   already been mounted by another recovery service.
9. The clone gate checked only for the sentinel filename, not the size and
   UUID values recorded inside it.
10. A timestamp collision could cause finalization to treat an old run
    directory as the current one.
11. The recovery evidence set omitted the live kernel command line, machine
    identity, kernel log, and TTY inventory.
12. An unmounted-eMMC check alone was a point-in-time observation; it did not
    prevent another recovery service from attempting a later Linux write
    during the raw backup.
13. Recovery `/etc/fstab` automatically mounted `/dev/mmcblk2p3` at `/cage`
    with `nofail,noatime,discard` and fsck pass `2`. Because the backup unit ran
    after `local-fs.target`, fsck, journal replay, a read-write mount, or
    discard could occur before the script's unmounted check and kernel
    read-only lock. The read-only file SHA-256 before any correction is
    `0c8457b3f1112f88a708827a9f648aa2e47703ccd508346f79c65a49daecd94d`.
14. `variscite-wifi.service` is enabled and orders only after
    `sysinit.target`, not after `network-pre.target`; ordering the backup
    merely before `network.target` did not serialize those two services.

## Repo-Side Changes Now Drafted

The updated generator now renders a recovery script with:

- `set -Eeuo pipefail`;
- persistent `STATUS_IN_PROGRESS`, `STATUS_SUCCESS`, or `STATUS_FAILED`;
- a persistent final `run.log`;
- a random suffix on each timestamped run directory;
- atomic, basename-only `.sha256` files;
- explicit failure on either checksum error;
- `iflag=fullblock` on the eMMC `dd`, with the old `conv=sync` removed so
  the final partial input block is not zero-padded past the device's exact
  byte length;
- `gzip -t` checks for both compressed artifacts;
- a conservative capacity requirement equal to:

```text
whole eMMC bytes + cage partition bytes + 512 MiB reserve
```

- refusal to proceed if any selected-eMMC device or partition is mounted;
- a verified kernel-only read-only lock (`blockdev --setro`) on the selected
  eMMC disk and all three partitions before imaging. This uses the Linux
  `BLKROSET` flag, does not change media content, and is discarded on reboot;
- runtime copies of:
  - `lsblk`;
  - `blkid`;
  - `findmnt`;
  - mount state;
  - recovery-config `fw_printenv` output when available;
  - `/proc/cmdline`;
  - `/proc/partitions`;
  - `/sys/devices/soc0/machine`;
  - `dmesg`;
  - `/dev/tty*`; and
  - relevant systemd enablement state;
- persistent `emmc-kernel-readonly.txt` evidence;
- flush and attempted clean unmount of `POD3BACKUP` on success and handled
  failure;
- a clean `systemctl poweroff --no-block` request after either completed
  backup finalization or handled failure, so recovery filesystems are not left
  for a blind hard cut; and
- `TimeoutStartSec=infinity` in the systemd unit.
- an actual `Wants=network-pre.target` dependency and explicit ordering before
  `network-pre.target`, `network.target`, `systemd-networkd.service`,
  `variscite-wifi.service`, and the already-masked
  `factory-reset.service`.

The LED state must not be treated as proof that the poweroff request completed.
The persistent status, logs, image presence, portable checksums, and
laptop-side verification remain authoritative.

The host-side preparation script now also has:

```text
--refresh-prepared-backup
```

That mode is specifically for the already-prepared clone. Before doing
anything, it requires:

- exactly one attached `A`/`B`/`cage` card;
- partition A and cage mounted read-only;
- the exact sentinel token;
- matching whole-card byte size and all three UUIDs from the sentinel content;
- `factory-reset.service -> /dev/null`;
- the destructive factory-reset wants link absent;
- the recovery backup unit present and enabled;
- the prior recovery script syntactically valid;
- the installed backup script and unit matching either the exact hashes
  recorded after the 2026-07-01 preparation or the current rendered payload;
- exactly one recognized `/dev/mmcblk2p3 /cage` fstab entry—either the
  observed stock automatic policy or the reviewed backup-safe policy; and
- the previously installed serial masks/drop-in still present.

With `--execute`, it backs up and replaces the two payload files and only the
single `/dev/mmcblk2p3 /cage` entry in:

```text
/opt/eight-local/bin/pod3-recovery-backup.sh
/etc/systemd/system/pod3-recovery-backup.service
/etc/fstab
```

The fstab replacement is exactly:

```text
/dev/mmcblk2p3   /cage   ext4   noauto,ro,noload   0 0
```

This prevents fstab-generated fsck and automatic mount work before the backup;
the recovery payload mounts the same cage partition itself with `ro,noload`.
The refresh does not change factory-reset masking, serial configuration, SSH,
Wi-Fi configuration, the clone cage partition, or eMMC. It writes a
before/after manifest and `fstab.before` under partition A's existing
`/opt/eight-local/backups/` directory and returns partition A to read-only.

## Validation Already Completed

Repo-side checks:

- host script `bash -n`: passed;
- extracted rendered recovery script `bash -n`: passed;
- `git diff --check`: passed;
- static scan found no recovery-template `dd of=`, filesystem formatter,
  partitioner, discard/wipe command, `fw_setenv`, or eMMC read-write mount;
- mocked portable-checksum test: passed;
- mocked success status/log/unmount/poweroff-request path: passed;
- mocked failure status/log/poweroff-request path: passed;
- mocked adequate-capacity preflight: passed;
- mocked insufficient-capacity fail-closed path: passed;
- mocked mounted-eMMC refusal: passed; and
- the two known prepared-payload hashes were independently reproduced from the
  committed pre-change generator and match the 2026-07-01 recorded hashes.

Tests have not accessed a real Pod block device.

## External Review Disposition And Blocking Checks

The 2026-07-26 external review disposition was `APPROVE WITH ONE BLOCKING
FIX`.

The blocking early-logging defect has now been corrected:

```bash
LOG_TEE_PID="${!:-}"
```

Under `set -u`, a bare `LOG_TEE_PID="$!"` can terminate before the `EXIT`
trap is installed if a Bash version does not populate `$!` for process
substitution. The default expansion prevents that untrapped exit.

The read-only clone session has now established:

- Bash `5.1-r0`;
- coreutils `8.32-r0`;
- gzip `1.10-r0`;
- util-linux `2.36.2-r0`;
- systemd `247.6-r0`;
- GNU tar `1.34-r0`; and
- gawk `5.1.0-r0`.

The critical commands resolve to their native package binaries, not BusyBox.
Binary option strings independently confirm `dd iflag=fullblock`,
`gzip -t`, `blockdev --setro/--getro`, and `systemctl --no-block`.
GNU Bash's 5.0 release notes state that `wait` can wait for the last process
substitution; the installed Bash is 5.1. The early logger and flush-wait path
are therefore supported on this recovery image.

The dry run against the kernel-read-only physical clone passed the exact
sentinel contents, card size, all three UUIDs, installed-payload hashes,
factory-reset mask, service enablement, and recognized stock fstab policy. It
wrote nothing.

The service now both wants and orders itself before `network-pre.target`.
Merely declaring `Before=network-pre.target` would be conditional on another
unit pulling that passive target into the transaction.

The kernel `BLKROSET` state is a verified software read-only barrier, not
hardware write protection. A privileged process could deliberately clear it;
the purpose here is to fail ordinary or accidental concurrent write opens
during the backup.

## Review Questions

An independent reviewer should answer all of these before a clone write:

1. Does any rendered recovery command allow data to flow to the selected
   eMMC, directly or through a dynamically constructed path?
2. Is mounting the uniquely labeled, marked, non-MMC backup disk before eMMC
   selection safe and sufficient to preserve a zero-candidate failure log?
3. Can the `EXIT` finalizer ever publish `STATUS_SUCCESS` before both artifact
   integrity checks have passed?
4. Can it overwrite a prior run directory or prior success marker?
5. Is the conservative free-space formula sufficient for the compressed raw
   image plus separate cage archive?
6. Is `TimeoutStartSec=infinity` supported by the recovery image's systemd?
7. Is requesting clean poweroff after either finalized success or handled
   failure preferable to leaving recovery Linux and its filesystems running?
8. Does `--refresh-prepared-backup` validate enough of the already-prepared
   state and remain strictly limited to the two payload files, the one exact
   fstab entry, and its partition-A audit directory?
9. Does changing only the recovery SD's `/dev/mmcblk2p3 /cage` fstab entry to
   `noauto,ro,noload 0 0` eliminate all generated pre-backup fsck/mount work
   while preserving the script's private `mount -o ro,noload` archive step?
10. Does setting and verifying the temporary kernel read-only flag on the
    whole eMMC and all three partitions correctly prevent concurrent recovery
    services from opening a write path without interfering with `dd if=` or
    `mount -o ro,noload`?
11. Historical question, resolved by the first physical boot: the exact raw
    clone environment sector changed and decoded to `mmcdev/mmcblk=1`.
    Rear-button `saveenv` wrote the SD clone.
12. Does the added pre-network, networkd, Variscite-Wi-Fi, and factory-reset
    ordering avoid unwanted recovery service concurrency without creating a
    systemd ordering cycle on this image?

## Proposed Physical Sequence After Approval

### A. Read-only clone verification

Completed:

1. Pod power remained disconnected and every LED dark.
2. The complete J10/CP2102N fixture was removed.
3. The original SD remains physically stored elsewhere.
4. The modified clone was removed and attached to the laptop.
5. Its whole-disk identity was established as `/dev/sdc`, exactly
   `63864569856` bytes.
6. The card and partitions were kernel-locked read-only.
7. Partitions A, B, and cage were mounted `ro,norecovery`.
8. The dry run displayed and verified
   `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
9. `factory-reset.service` resolved to `/dev/null`.
10. The refresh mode completed without `--execute` and wrote nothing.
11. Command availability and the U-Boot environment were characterized
    read-only.

The newly discovered fstab correction requires review before section B.

### B. Explicit clone-only refresh

Completed at `20260726T030546Z` after the dry run and seven review points were
approved:

1. the exact command was rerun with:

```text
--execute --i-understand-this-writes-to-clone
```

2. the generated manifest was verified;
3. the installed script passed `bash -n`;
4. `TimeoutStartSec=infinity` and service ordering were verified;
5. the exact safe `/dev/mmcblk2p3 /cage` fstab entry and `fstab.before` were
   verified;
6. the factory-reset mask and backup-unit enablement were reconfirmed;
7. the installed files exactly match the rendered hashes:

```text
1a240973fd8ab19ce4edd6f6e96fb0059ea9bd8b8d51640634379389edb77d63  pod3-recovery-backup.sh
0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969  pod3-recovery-backup.service
9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8  /etc/fstab
```

8. the card and all partitions were returned to kernel read-only, and A/B/cage
   were remounted `ro,norecovery`; and
9. the raw environment-sector hash remained at its pre-boot value, proving the
   partition-A refresh did not touch the `0x400000` range.

### C. Backup-only recovery boot

The post-write review passed. Follow the conservative physical procedure in
`notes/pod3-backup-only-physical-runbook-20260726.md`:

1. cleanly unmount `POD3BACKUP` from the laptop;
2. insert and fully latch the verified modified clone;
3. connect `POD3BACKUP` to the Pod;
4. keep the cover unoccupied and thermal hardware idle;
5. keep an upstream power disconnect reachable;
6. use the rear recovery/factory-reset input while applying power to select
   SD recovery; and
7. do not infer success solely from LEDs or drive activity.

Use the smaller rear button next to the power connector and do not substitute
an onboard `BOOT`, `RST`, or `SD` switch by appearance. USB-drive silence
alone is not proof of a missed boot, completion, or safe unmount.

### D. Laptop-side verification

After the Pod has cleanly halted, or after a separately reviewed timeout and
shutdown decision:

1. return `POD3BACKUP` to the laptop;
2. mount it read-only first;
3. inspect exactly one new run directory;
4. require `STATUS_SUCCESS` and reject `STATUS_IN_PROGRESS` or
   `STATUS_FAILED`;
5. read `run.log`, `device-selection.txt`, `emmc-kernel-readonly.txt`, and
   `capacity-precheck.txt`;
6. confirm the selected source was the subsequently observed 14.6 GiB internal
   eMMC, not the approximately 64 GB SD;
7. run `sha256sum -c` on both basename-only checksum files;
8. run `gzip -t` on both archives; and
9. keep eMMC unmodified until the evidence is reviewed.

Also return the modified clone to the laptop and re-read exactly 4 KiB at
byte offset `0x400000`. Compare its SHA-256 with the pre-boot value:

```text
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
```

The clone is not expected to remain bit-identical: its `/dev/root` fstab entry
uses `defaults 1 1`, and recovery Linux uses partition A as a writable root.
Filesystem fsck/journal and ordinary recovery-root activity may therefore
change partition A. That expected filesystem activity cannot touch the raw
`0x400000` environment range because partition A begins at `0x800000`.

## Hard Stops

- Do not press the recovery/factory-reset button with card identity inferred
  from memory.
- Do not boot with the original SD.
- Do not unplug `POD3BACKUP` while it is mounted on the laptop.
- Do not apply the repo-side generator change by rerunning the original
  first-preparation path; use only the reviewed refresh mode.
- The approved `--execute` refresh is complete. Do not rerun it without a new
  evidence-based need and review.
- Do not install Wi-Fi, SSH, Home Assistant, MQTT, or controller software
  during the backup milestone.
- Do not mount eMMC read-write after the backup until both hashes and the
  device-selection evidence have been reviewed.
