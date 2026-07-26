# On-Card Backup Partition — Implementation and Review Gate

## Disposition

**The archive journal recovery and structural check succeeded, but the
mandatory post-repair image hash caused `POD3BACKUP` to disconnect for a
second time. No admissible Phase-1 rescue exists. A live-kernel test also
disproved the implementation's parent/child read-only assumption. Do not
retry the archive, finalize Phase 1, or execute Phase 2.**

See `notes/phase1-prefix-backup-attempt-20260726.md` for the exact failure,
source reference hash, successful journal recovery, failed post-repair hash,
and current safe state. Do not rerun either execute command from this document
while the storage and Phase-2 kernel-semantics failures remain unresolved.

The first recovery boot proved that the current DTB disables both USB
controllers. This replacement stores the first read-only eMMC backup on a new
fourth partition in the verified unused tail of the 64 GB modified recovery
clone.

No attached physical-media partition table, filesystem, mount state, or Pod
was changed while preparing this revision. Both attached disks remained
kernel read-only and mounted `ro,norecovery`.

The 2026-07-26 independent follow-up review approved Phase 1. It found two
Phase-2 code-path issues and three documentation gaps:

- handled cleanup failures did not force a non-zero exit or loud warning;
- the whole clone disk remained kernel-writable longer than the one `sfdisk`
  command required;
- the manual 512-byte MBR-only recovery action was not pre-written;
- the roughly 27 GB Phase-2 prerequisite read had no operator expectation; and
- copy-off capacity must be decided from the actual compressed artifacts.

The first two implementation issues are corrected in this revision. Phase 2
still requires independent review of those corrections before execution.

## Fixed geometry and arithmetic

Verified clone:

```text
whole disk bytes:        63864569856
logical sector bytes:             512
MBR ID:                    0x51a45943
p3 end / p4 start:            26505216 sectors
prefix bytes through p3:    13570670592
p4 sectors:                   98230272
p4 bytes:                   50293899264
disk end:                    124735488 sectors
```

The rescue prefix is exactly:

```text
bs=524288 count=25884
524288 * 25884 = 13570670592
```

It covers byte range `[0, 13570670592)`: MBR, raw boot container and U-Boot
environment gap, and all of partitions A, B, and cage. Partition 4 begins
exactly at the next byte and ends exactly at the clone's last sector.

Fixed partition-4 identity:

```text
partition index: 4
filesystem:      ext4
label:           POD3STAGE
UUID:            400554cb-10ab-446c-9100-cfcf327df0d9
PARTUUID:        51a45943-04
marker:          POD3_ONCARD_STAGE_TARGET_OK
bytes:           50293899264
```

These values are literals in both host preparation and rendered recovery
scripts. They are not runtime arguments.

## Two separate host write phases

The host tool is:

```text
scripts/prepare_oncard_backup_partition.sh
```

Its default and every phase without `--execute` are no-write validations.

### Phase 1 — exact prefix rescue

This phase writes only to the separately identified `POD3BACKUP` archive
volume. The clone remains kernel read-only.

Before writing, the script requires:

- exact clone whole-disk size and MBR ID;
- exact p1/p2/p3 start and size geometry;
- p4 absent;
- exact A/B/cage labels and parent/partition-number identity;
- the real clone sentinel token, recorded disk size, three UUIDs, and purpose;
- clone disk and p1/p2/p3 kernel read-only;
- exact external archive disk size, ext4 label, UUID, partition index, and
  marker;
- archive and clone resolving to different parent disks; and
- prefix bytes plus 1 GiB free-space reserve.

It then:

1. writes exactly 25,884 full 512 KiB blocks from the clone to one uncompressed
   rescue image;
2. requires the output to be exactly 13,570,670,592 bytes;
3. hashes the image;
4. re-reads and hashes the same exact live clone range independently;
5. requires both hashes to match;
6. saves the exact pre-change MBR and `sfdisk -d` output with portable hashes;
7. writes `PREFIX_BACKUP_VERIFIED` only after every check passes; and
8. syncs, remounts the archive read-only, and restores kernel read-only flags.

The fixed rescue path is:

```text
POD3BACKUP/pod3-clone-prefix-rescue-20260726/
```

An existing directory is never overwritten.

### Phase 2 — add and format only partition 4

This phase cannot begin unless Phase 1's complete artifact, portable checksum,
marker values, current MBR, and a fresh live-source prefix hash all verify.

The script validates the sentinel while A and cage are still mounted
read-only, then unmounts only the clone's exact partitions 1–3. It writes the
table using:

1. a fresh `sfdisk -d` dump;
2. one appended primary partition-4 line with the fixed start and size; and
3. restore of that edited dump through `sfdisk`.

It captures the 512-byte MBR immediately before and after. The post-write gate
requires:

- bytes 0–445 identical;
- bytes 446–493, covering entries 1–3, identical;
- bytes 510–511 identical;
- every differing byte confined to zero-based range 494–509;
- p4 type byte `0x83`;
- p4 start LBA exactly `26505216`;
- p4 sector count exactly `98230272`;
- MBR signature exactly `0x55aa`; and
- normalized p1–p4 geometry exactly matching the reviewed table.

Immediately before `mkfs.ext4`, the tool resolves p4 through its `lsblk`
parent plus sysfs partition number—not a path-suffix match—and requires:

```text
parent = exact clone disk
partition number = 4
partition bytes = 50293899264
operator CLI confirmation = 50293899264
partition path != whole-disk path
partition unmounted
```

Only then does it format that resolved partition with the fixed label and
UUID, write the unique marker, sync, unmount, run read-only `e2fsck -fn`,
persist MBR/table audit evidence to `POD3BACKUP`, and return the clone and all
partitions to kernel read-only.

The intended design made the whole clone disk writable only for the single
`sfdisk` restore, re-locked it, and later attempted to enable writes only on
partition 4. A live test on this kernel has now shown that `blockdev --setrw`
on a child partition can return success while the child remains effectively
read-only when its parent disk is read-only. Therefore the present Phase-2
sequence cannot reach a valid p4 `mkfs` write window and must be corrected and
reviewed before execution.

There is no automatic rollback after an unexpected MBR comparison. The
script stops and leaves the disk read-only so the verified prefix rescue can
be assessed deliberately.

### Pre-written MBR-only recovery action

If `sfdisk` succeeds but the immediate MBR byte-scope or table check fails,
stop before `mkfs`, preserve the terminal output, and obtain review. If the
failure is confirmed to be confined to the 512-byte MBR, restore the archived
`mbr-before.bin` or the independently committed base64 sector-0 artifact; a
13.57 GB prefix restore is not required for that MBR-only case.

The following is the pre-written laptop-side recovery sequence. It is a raw
whole-disk write and is **not automatic**. Run it only after separately
re-identifying the modified clone, confirming all clone partitions are
unmounted, replacing `/dev/sdX` with that newly observed whole-disk path, and
receiving approval for the recovery:

```bash
(
  set -Eeuo pipefail
  clone_dev=/dev/sdX
  repo_root="$(git rev-parse --show-toplevel)"
  mbr_encoded="$repo_root/recovery/clone-sector0-before-p4-20260726.b64"
  mbr_file="$(mktemp /tmp/pod3-clone-sector0-before-p4.XXXXXX)"
  base64 --decode "$mbr_encoded" > "$mbr_file"

  test "$clone_dev" != /dev/sdX
  test "$(sudo blockdev --getsize64 "$clone_dev")" = 63864569856
  test "$(stat -c %s "$mbr_file")" = 512
  test "$(
    sha256sum "$mbr_file" | awk '{ print $1 }'
  )" = b1a8bbfbcfa5f342cd06ac2e77ab64d0958f29d502571b7a35d80c11f78c542b
  test -z "$(
    findmnt -rn -S "$clone_dev" -o TARGET 2>/dev/null || true
  )"
  while read -r clone_part; do
    test -z "$(
      findmnt -rn -S "$clone_part" -o TARGET 2>/dev/null || true
    )"
  done < <(
    lsblk -nrpo NAME,TYPE "$clone_dev" |
      awk '$2 == "part" { print $1 }'
  )

  relock_clone() {
    sudo blockdev --setro "$clone_dev" >/dev/null 2>&1 || true
    rm -f "$mbr_file"
  }
  trap relock_clone EXIT
  sudo blockdev --setrw "$clone_dev"
  sudo dd if="$mbr_file" of="$clone_dev" bs=512 count=1 \
    iflag=fullblock conv=notrunc,fsync status=progress
  sudo blockdev --setro "$clone_dev"
  test "$(sudo blockdev --getro "$clone_dev")" = 1
  sudo cmp -n 512 "$mbr_file" "$clone_dev"
  sudo blockdev --rereadpt "$clone_dev"
  sudo udevadm settle
  sudo sfdisk -d "$clone_dev"
  rm -f "$mbr_file"
  trap - EXIT
)
```

The final dump must reproduce the reviewed three-partition pre-p4 table.
Broader corruption, any write beyond the first 512 bytes, or a failed exact
comparison requires a separately designed full-prefix restore instead.

### Phase-2 pre-write validation time

Both dry-run and execute forms of `--phase create-stage` first read about
27.14 GB without writing the clone:

```text
13,570,670,592 bytes: hash the complete archived prefix image
13,570,670,592 bytes: freshly read and hash the live clone prefix
```

At card-reader speed this can appear inactive for roughly 10–20 minutes.
`sha256sum` emits no progress while hashing the archive; the script now logs
before that wait. This is expected prerequisite validation, not a hang, and
it occurs before `sfdisk`.

## Recovery runtime identity gates

`scripts/prepare_recovery_sd_first_root.sh` now renders a fixed on-card target.
At recovery boot it:

- finds exactly one partition with the literal stage UUID;
- derives the recovery root parent via `lsblk -no PKNAME`;
- requires root partition number 1 via sysfs;
- requires the fixed-UUID target to have that same root parent and partition
  number 4;
- requires the exact clone and partition byte sizes, label, UUID, PARTUUID,
  ext4 type, and marker;
- requires the root disk's A/B/cage triad;
- selects exactly one separate non-removable MMC A/B/cage eMMC candidate;
- fails immediately if that eMMC candidate has a partition 4; and
- retains the independent `EMMC != BACKUP_DISK` assertion.

The old external-target payload had two structural guards:

```text
backup disk != recovery root disk
backup disk basename is not mmcblk*
```

Those guards are deliberately retired for this exact on-card design. Their
replacement is stricter identity binding to recovery-root partition 4:
literal UUID, PARTUUID, label, marker, parent, partition number, partition
size, root-disk size, and exactly-one-UUID cardinality.

No eMMC media-write primitive was added. The runtime still has no `dd of=`,
`mkfs`, `wipefs`, `blkdiscard`, `fw_setenv`, or `blockdev --setrw`. It mounts
only exact clone p4 read-write; eMMC is unmounted, kernel-locked read-only,
read by `dd if=`, and cage is mounted `ro,noload`.

## eMMC partition-4 exclusion

The eMMC candidate gate scans real sysfs partition-number metadata and
resolves every candidate's parent with `lsblk`. A candidate with p4 fails
closed. This avoids confusing the clone's staging p4 with any future
four-partition eMMC.

## Capacity

The observed source is 14.6 GiB, not the older approximately-8-GB assumption.
Partition 4 is 46.84 GiB raw. A default ext4 filesystem should provide about
43.8 GiB after metadata and reserved blocks, leaving roughly 2.5–2.8× the
estimated requirement for:

- one raw-compressed 14.6 GiB eMMC image;
- the separately compressed cage archive;
- hashes, status, inventory, and logs; and
- the runtime 512 MiB safety reserve.

No `mkfs.ext4 -m 0` optimization is needed.

After the recovery backup, do not assume its compressed output fits in the
space remaining on `POD3BACKUP`. Phase 1 is expected to leave only about
13.4 GB free there, while worst-case compressed eMMC output can be larger.
Measure the actual run-directory size and current destination availability,
retain at least a 1 GiB margin, and use a second external volume if the gate
does not pass.

## Button and timing for the second recovery boot

Use the already-proven smaller rear factory-reset/recovery button:

1. hold it before applying power;
2. keep holding for 10 seconds after power-on;
3. release immediately if the board powers down while held; and
4. never exceed 20 seconds.

Although the measured SD U-Boot environment now selects `mmcdev/mmcblk=1`,
the reviewed button path is proven and idempotently writes those same values.
The no-button hypothesis is deferred until a failed boot is inexpensive.

Expected runtime is **25–70 minutes** because the source is 14.6 GiB and the
destination is microSD. At about 40 minutes, report state if nothing has
changed. The intervention threshold is **120 minutes**, and the operator must
report state before cutting power unless a physical-safety condition requires
immediate removal of upstream power.

Automatic poweroff proves only that the finalizer ran. Persistent
`STATUS_SUCCESS`, absence of failure/in-progress markers, logs, `gzip -t`, and
both checksum files determine success.

## DTB USB alternative

Enabling the two disabled USB controller nodes would make a smaller on-media
change than repartitioning. It was not selected because controller status
alone does not prove the carrier port's host-mode wiring, VBUS regulator and
GPIO, PHY configuration, or physical route. A bad DTB could silently fail or
prevent recovery Linux from booting.

The p4 method has a larger one-time partition-table blast radius but
deterministic storage, exact full-prefix restore coverage, byte-scoped MBR
verification, and no dependency on unknown carrier USB hardware.

## No-write validation already completed

Both commands passed against the currently attached physical devices:

```bash
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdc \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --archive-mount /mnt/pod3backup \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase plan
```

```bash
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdc \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --archive-mount /mnt/pod3backup \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase prefix-backup
```

Observed dry-run result:

```text
dry-run passed: exact clone, pre-p4 table, sentinel, and archive identities verified
would write exactly 13570670592 source bytes as 25884 blocks of 524288
would verify archive hash against a fresh exact-range source re-read
```

A no-write `--phase create-stage` invocation before Phase 1 was also exercised
and failed exactly at:

```text
ERROR: prefix-rescue directory is missing:
/mnt/pod3backup/pod3-clone-prefix-rescue-20260726
```

The clone table remained the original three entries and both disks remained
kernel read-only. This is the expected prerequisite gate.

Post-command checks still showed:

```text
/dev/sdb kernel_ro=1, /mnt/pod3backup ro,norecovery
/dev/sdc kernel_ro=1, /mnt/podA ro,norecovery, /mnt/podCage ro,norecovery
```

Mock validation also passed:

```text
PASS: on-card backup arithmetic and MBR byte-scope tests
PASS: rendered recovery backup identity and no-eMMC-write invariants
```

The MBR test uses a sparse 63,864,569,856-byte temporary image, constructs the
exact current three-entry table, seeds all 440 bootstrap bytes with non-zero
data, appends p4 through `sfdisk`, requires the bootstrap to remain
byte-identical, accepts the exact reviewed table-entry change, and rejects an
injected change outside bytes 494–509.

The independent reviewer separately seeded a loop device with the clone's real
512-byte MBR and observed all 62 non-zero bootstrap bytes preserved, with
changes confined to zero-based offsets 495–509. The strengthened repository
mock no longer depends on that external empirical test.

## Command authorization state

Phase 1 passed independent review and its first execution was authorized. That
attempt failed at archive hashing after a USB disconnect. The command remains
recorded for audit, but must not be rerun. The image matched the exact source
before repair, journal recovery later succeeded, and the mandatory
post-repair hash caused a second physical disconnect. A more reliable custody
and verification path is required:

```bash
# Phase 1: writes only the exact rescue archive volume.
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --archive-mount /mnt/pod3backup \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase prefix-backup \
  --execute --i-understand-this-writes-to-archive
```

Phase 2 remains withheld. In addition to the failed archive gate, the live
kernel disproved the assumption that p4 can become effectively writable after
the parent clone disk is re-locked. Correct that sequencing and obtain fresh
review before considering this command:

```bash
# Phase 2: changes the clone table and formats exact partition 4.
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --archive-mount /mnt/pod3backup \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase create-stage \
  --execute --i-understand-this-writes-to-clone \
  --confirm-partition-bytes 50293899264
```

Re-identify `/dev/sdX` immediately before each command. Never substitute a
remembered device name.

## Follow-up independent review questions

1. Does `cleanup()` now attempt both relock paths, report either failure
   loudly, and force a non-zero exit when the original status was zero?
2. Does Phase 2 now return the whole clone disk to verified kernel read-only
   immediately after the sole `sfdisk` write and before partition-4 write
   access?
3. Is the pre-written 512-byte MBR recovery sequence correctly limited,
   fail-closed, and sufficient for an MBR-only anomaly before `mkfs`?
4. Are the roughly 27.14 GB/10–20 minute pre-write read and post-backup
   copy-capacity gate now clear enough for the operator?
5. Is Phase 2 safe to authorize after the updated synthetic and repository
   tests pass?
