# On-Card Backup Partition — Implementation and Review Gate

## Disposition

**Repository implementation complete; physical execution not authorized yet.**

The first recovery boot proved that the current DTB disables both USB
controllers. This replacement stores the first read-only eMMC backup on a new
fourth partition in the verified unused tail of the 64 GB modified recovery
clone.

No partition table, filesystem, mounted media, or Pod was changed while
preparing this revision. Both attached disks remained kernel read-only and
mounted `ro,norecovery`.

Independent review is required before either `--execute` phase.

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

There is no automatic rollback after an unexpected MBR comparison. The
script stops and leaves the disk read-only so the verified prefix rescue can
be assessed deliberately.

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
exact current three-entry table, appends p4 through `sfdisk`, accepts the exact
reviewed change, and rejects an injected change outside bytes 494–509.

## Commands withheld pending review

Do **not** run either command yet:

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

## Independent review questions

1. Does Phase 1 provide minimal complete clone restore coverage before any MBR
   write, and does its independent source re-read make the rescue admissible?
2. Can any Phase-2 path reach `sfdisk` before the prefix image, file hash,
   marker, current MBR, and fresh live-prefix hash all verify?
3. Does the MBR comparison correctly preserve bytes 0–493 and 510–511 while
   constraining all changes to p4 entry bytes 494–509?
4. Can any path pass the pre-`mkfs` gate with the whole clone disk or a
   partition other than exact parent/index-4/50,293,899,264 bytes?
5. Are archive and clone cleanup paths reliably returned to kernel read-only
   on success and handled failure?
6. Are runtime parent/index checks independent of device-name suffixes?
7. Does the runtime eMMC search fail closed if eMMC has partition 4 while
   retaining exactly-one-candidate and `EMMC != BACKUP_DISK`?
8. Is the explicit trade from an external non-MMC target to a fixed
   recovery-root p4 accurately bounded and documented?
9. Are the 25–70 minute expectation and 120-minute report-before-intervention
   threshold conservative for a 14.6 GiB source and microSD destination?
10. Is any additional blocking gate required before Phase 1 execution?
