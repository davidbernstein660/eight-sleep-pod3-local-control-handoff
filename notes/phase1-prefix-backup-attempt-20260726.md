# Phase-1 Clone-Prefix Backup Attempt — USB Disconnect

## Disposition

**Phase 1 remains incomplete and inadmissible. The execution failed during
archive verification; a later cooled full-speed read proved that the complete
image bytes are exact, but the interrupted ext4 journal and missing completion
evidence still require separately reviewed recovery. Phase 2 remains
prohibited.**

The owner explicitly authorized only Phase 1. The exact source copy completed,
but `POD3BACKUP` electrically disconnected while `sha256sum` was reading the
new archive file. The script exited non-zero and emitted the expected critical
cleanup warning because the target device did not exist at cleanup time.

No checksum, verification marker, MBR evidence, or partition-table evidence
was completed by the authorized command. The full-length file was initially a
failed artifact; the later verification documented below establishes its
content, but does not by itself make Phase 1 complete or admissible.

## Preflight

Observed immediately before execution:

```text
UTC start:                    2026-07-26T06:10:32Z
repository commit:           bca9ece
exact clone-sized disks:     1
clone:                       /dev/sdc
clone bytes:                 63864569856
clone MBR ID:                0x51a45943
clone partitions:            exact p1/p2/p3; p4 absent
clone disk and partitions:   kernel read-only
clone mounts:                A/B/cage ro,norecovery
exact archive-sized disks:   1
archive:                     /dev/sdb, partition /dev/sdb1
archive bytes:               30784094208
archive UUID:                426feb3a-3556-4579-875c-9604ca35f604
archive mount:               /mnt/pod3backup ro,norecovery
archive available bytes:     28563406848
fixed rescue path:           absent
```

The final no-write `--phase prefix-backup` gate passed immediately before
execution.

## Copy Result

The authorized command wrote only to the fixed archive directory:

```text
/mnt/pod3backup/pod3-clone-prefix-rescue-20260726/
```

`dd` completed its exact-length contract:

```text
25884+0 records in
25884+0 records out
13570670592 bytes copied
```

There was no short read and no copy-stage error. The copy took about 1,057
seconds. The output file subsequently appeared with exact logical size
`13,570,670,592` bytes and allocated blocks covering the file.

## Failure Evidence

At `2026-07-26T06:30:41Z`, during the first archive-file SHA-256 pass, the
kernel recorded:

```text
usb 4-1: USB disconnect
[sdb] Read(10) failed
I/O error, dev sdb
EXT4-fs (sdb1): shut down requested
Aborting journal on device sdb1-8
lost sync page write
JBD2: I/O error when updating journal superblock
```

The same SanDisk device automatically re-enumerated on the same port about one
second later. The script reported:

```text
sha256sum: clone-prefix-through-p3.img: Input/output error
mount: special device /dev/sdb1 does not exist
blockdev: cannot open /dev/sdb1
blockdev: cannot open /dev/sdb
CRITICAL: archive cleanup did not return /dev/sdb and /dev/sdb1 to verified read-only state
```

This was an actual USB-device disappearance, not a source read error or a
checksum mismatch.

## Failed Artifact State

After re-enumeration, the archive was immediately kernel-locked read-only and
inspected only with `ro,noload`. The failed directory contained:

```text
clone-prefix-through-p3.img                         13570670592 bytes
.clone-prefix-through-p3.img.sha256.tmp.189084               0 bytes
```

It did **not** contain:

- `clone-prefix-through-p3.img.sha256`;
- `mbr-before.bin` or its checksum;
- `sfdisk-before.txt` or its checksum; or
- `PREFIX_BACKUP_VERIFIED`.

Therefore no later gate can mistake this attempt for a verified rescue.

An unmounted `e2fsck -fn` performed no repairs. It found no reported
directory/inode structural error, but it reported stale free-block and
free-inode counts while explicitly skipping journal recovery:

```text
Free blocks count wrong (7353366, counted=4040212).
Free inodes count wrong (1880388, counted=1880385).
```

At that point, neither the full-length file nor that read-only filesystem
check proved the image data valid. The later independent content verification
below closes that specific question.

## Independent Source Reference

With `POD3BACKUP` unmounted, the exact live clone prefix was read again from
the still-kernel-read-only clone:

```text
bs=524288
count=25884
bytes=13570670592
records=25884+0
SHA-256=18d3004e81ec8507235f8023a957b600246c060df3591608e8fa7effd6b6d1ea
```

That read completed at about 98.6 MB/s without an error. The clone retained
its exact three-partition table and all clone disk/partition read-only flags.

## Cold Full-Speed Archive Verification

The tiny SanDisk drive was disconnected and allowed to cool. Because the
laptop has only one available USB-A port, it was reconnected to the same
physical port with an air-conditioning vent actively cooling it.

The device was re-identified by exact size, label, UUID, and single-partition
shape, then immediately kernel-locked read-only. It was mounted only
`ro,noload`.

At the owner's explicit request, the existing image was read at full speed
without throttling:

```text
bytes read:       13570670592
elapsed:          92.43 seconds
average rate:     about 147 MB/s
archive SHA-256:  18d3004e81ec8507235f8023a957b600246c060df3591608e8fa7effd6b6d1ea
source SHA-256:   18d3004e81ec8507235f8023a957b600246c060df3591608e8fa7effd6b6d1ea
```

No USB reset, block error, or I/O error occurred during that read. The image
data is therefore byte-identical to the independently re-read live clone
prefix.

This supports heat as a plausible contributor to the earlier reset, but one
successful cooled read does not prove causality or establish long-term drive
reliability.

## Pre-Repair Safety Copy

Before considering journal repair, the pre-existing unique archive material
was copied read-only to:

```text
/home/ubuntu/pod3backup-pre-repair-safety-SH5c5adm
```

It contains:

- both raw J10 evidence directories;
- both sanitized handoff-copy directories;
- `POD3_BACKUP_TARGET_OK`; and
- a newly generated `SHA256SUMS`.

All 69 copied source files passed the local SHA-256 manifest. Including the
manifest, the safety directory contains 70 files and 611,991 bytes. It is an
uncommitted, live-session-only safety copy and does not replace durable
storage.

## Safe End State

At the pause:

- `POD3BACKUP` is unmounted;
- `/dev/sdb` and `/dev/sdb1` are kernel read-only;
- no journal replay or filesystem repair has run;
- the failed directory has not been renamed, removed, completed, or retried;
- its full-length image has independently matched the exact clone-prefix hash;
- the pre-existing small evidence set has a verified local safety copy;
- `/dev/sdc` and p1/p2/p3 remain kernel read-only;
- clone p4 remains absent;
- the Pod and eMMC were not involved; and
- Phase 2 did not run.

## Next Gate

Do not repair the filesystem, write completion metadata, remove the failed
directory, or retry Phase 1 without a separately reviewed recovery procedure.

The proposed recovery has two independently stoppable write stages:

1. **Filesystem recovery:** while unmounted and under active cooling,
   re-identify the exact archive, temporarily permit writes only to its disk
   and partition, run a logged `e2fsck -f -p`, accept only the documented
   corrected/clean exit states, and unconditionally return both devices to
   verified kernel read-only. Then require an unmounted `e2fsck -fn` with no
   remaining inconsistency.
2. **Phase-1 finalization:** re-hash the exact archive image and live clone
   prefix; require both to equal the reference above; verify the clone still
   has exact pre-p4 geometry; then write only the portable image checksum,
   pre-p4 MBR/table evidence and checksums, and `PREFIX_BACKUP_VERIFIED`.
   Sync, unmount, re-lock, and run the existing Phase-2 dry run as the final
   no-write proof.

Before either stage, review:

- whether `e2fsck -f -p` is the correct bounded recovery mode for this
  interrupted journal and whether exit codes 0 and 1 are the only acceptable
  outcomes;
- whether the two stages should be separate commands and authorizations;
- the unconditional unmount/re-lock behavior on every exit path;
- whether another full cooled hash is required after filesystem repair and
  again after finalization; and
- whether one thermal reset is enough to reject the device despite the
  successful cooled full-speed read.
