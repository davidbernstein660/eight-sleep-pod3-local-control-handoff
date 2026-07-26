# Backup-First Recovery Procedure Review — 2026-07-26

## Disposition

This is a repo-side draft for independent review. It does not authorize a Pod
boot or a write to the physical recovery clone.

The proposed sequence is now:

1. stop the physical-console hunt;
2. harden and independently review the existing read-only eMMC backup path;
3. refresh only that backup payload on the already-prepared clone;
4. verify the clone identity and destructive-service mask offline;
5. perform one backup-only recovery boot;
6. verify the resulting images and hashes on the laptop; and
7. inspect the eMMC image before choosing normal-boot Wi-Fi, recovery Wi-Fi,
   or another root-access path.

No Home Assistant controller, MQTT service, recovery Wi-Fi configuration, or
owner SSH access is currently installed.

## Physical State At Draft Time

- The modified clone is reported to be inserted in the powered-off Pod.
- The original SD remains the golden master and must stay physically separate.
- `POD3BACKUP` is attached to the Linux laptop as UUID
  `426feb3a-3556-4579-875c-9604ca35f604`.
- Its ext4 marker `POD3_BACKUP_TARGET_OK` is present.
- It has about 27 GB available and no eMMC backup run directory yet.
- It was remounted read-only at `/mnt/pod3backup` on 2026-07-26.
- No Pod power, SD-card removal, clone write, or eMMC access occurred while
  preparing this draft.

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
have run. It cannot prevent a bootloader-side bootcount or environment update
that occurs before Linux. No current evidence shows that the first rear-button
SD selection performs such an eMMC write, and the known destructive installer
is a later masked Linux service, but the resulting image must honestly be
described as the earliest controlled post-recovery-boot image—not guaranteed
pre-boot bit-for-bit media state.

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
- explicit ordering before `network-pre.target`, `network.target`, and the
  already-masked `factory-reset.service`.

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
  and
- the previously installed serial masks/drop-in still present.

With `--execute`, it backs up and replaces only:

```text
/opt/eight-local/bin/pod3-recovery-backup.sh
/etc/systemd/system/pod3-recovery-backup.service
```

It does not change factory-reset masking, serial configuration, SSH, Wi-Fi,
the clone cage partition, or eMMC. It writes a before/after manifest under
partition A's existing `/opt/eight-local/backups/` directory and returns
partition A to read-only.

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
substitution. The default expansion prevents that untrapped exit. The
read-only clone session must still establish the recovery image's Bash version
and behavior: if that Bash does not expose the process-substitution PID, the
empty guard prevents the early crash but cannot wait for `tee` to flush. In
that case the asynchronous logger must be replaced before `--execute`.

The same read-only session must confirm that every command and option used by
the rendered payload is present in the recovery rootfs. In particular, do not
run `--execute` until native GNU/util-linux implementations or compatible
behavior have been established for `dd iflag=fullblock`, `gzip -t`,
`blockdev --setro/--getro`, `mountpoint`, `findmnt`, and
`systemctl --no-block`.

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
   state and remain strictly limited to the two intended payload files plus
   its partition-A audit directory?
9. Are any commands assumed by the new template absent from the recovery
   image (`gzip -t`, `df -Pk`, `blockdev`, `mountpoint`, or
   `systemctl --no-block`)?
10. Does setting and verifying the temporary kernel read-only flag on the
    whole eMMC and all three partitions correctly prevent concurrent recovery
    services from opening a write path without interfering with `dd if=` or
    `mount -o ro,noload`?
11. Does the local U-Boot environment or bootcount implementation perform any
    persistent write before Linux during the first rear-button SD boot, and if
    so, which device receives it?
12. Does the added pre-network/factory-reset ordering avoid unwanted recovery
    service concurrency without creating a systemd ordering cycle on this
    image?

## Proposed Physical Sequence After Approval

### A. Read-only clone verification

1. Leave Pod power disconnected and every LED dark.
2. Remove the complete J10/CP2102N fixture.
3. Confirm the original SD is physically stored elsewhere.
4. Remove the reported modified clone from the Pod and label it physically.
5. Attach only that card to the laptop.
6. Identify its whole-disk device without trusting an old `/dev/sdX`.
7. Mount partition A and cage read-only.
8. Display and verify
   `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
9. Verify `factory-reset.service` resolves to `/dev/null`.
10. Run the new `--refresh-prepared-backup` mode without `--execute`.
11. Save the full dry-run output for review.

### B. Explicit clone-only refresh

Only after the dry run is reviewed:

1. rerun the exact command with:

```text
--execute --i-understand-this-writes-to-clone
```

2. verify the generated manifest;
3. verify the installed script with `bash -n`;
4. verify `TimeoutStartSec=infinity`;
5. reconfirm the factory-reset mask and backup-unit enablement;
6. confirm partition A and cage are read-only; and
7. cleanly unmount the clone.

### C. Backup-only recovery boot

Only after a second review of the post-write state:

1. cleanly unmount `POD3BACKUP` from the laptop;
2. insert and fully latch the verified modified clone;
3. connect `POD3BACKUP` to the Pod;
4. keep the cover unoccupied and thermal hardware idle;
5. keep an upstream power disconnect reachable;
6. use the rear recovery/factory-reset input while applying power to select
   SD recovery; and
7. do not infer success solely from LEDs or drive activity.

The exact button identification and release timing must be stated in the final
physical runbook before this stage. Do not substitute an onboard `BOOT`,
`RST`, or `SD` switch by appearance.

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
6. confirm the selected source was the expected approximately 8 GB internal
   eMMC, not the 64 GB SD;
7. run `sha256sum -c` on both basename-only checksum files;
8. run `gzip -t` on both archives; and
9. keep eMMC unmodified until the evidence is reviewed.

## Hard Stops

- Do not press the recovery/factory-reset button with card identity inferred
  from memory.
- Do not boot with the original SD.
- Do not unplug `POD3BACKUP` while it is mounted on the laptop.
- Do not apply the repo-side generator change by rerunning the original
  first-preparation path; use only the reviewed refresh mode.
- Do not install Wi-Fi, SSH, Home Assistant, MQTT, or controller software
  during the backup milestone.
- Do not mount eMMC read-write after the backup until both hashes and the
  device-selection evidence have been reviewed.
