# Phase-1 Clone-Prefix Backup Attempt — USB Disconnect

## Disposition

**Phase 1 failed during archive verification and is not complete or
admissible. Phase 2 remains prohibited.**

The owner explicitly authorized only Phase 1. The exact source copy completed,
but `POD3BACKUP` electrically disconnected while `sha256sum` was reading the
new archive file. The script exited non-zero and emitted the expected critical
cleanup warning because the target device did not exist at cleanup time.

No checksum, verification marker, MBR evidence, or partition-table evidence
was completed. The full-length file is failed evidence, not a verified backup.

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

Do not interpret the full-length file or that read-only check as proof the
image data is valid.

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

## Safe End State

At the pause:

- `POD3BACKUP` is unmounted;
- `/dev/sdb` and `/dev/sdb1` are kernel read-only;
- no journal replay or filesystem repair has run;
- the failed directory has not been renamed, removed, completed, or retried;
- `/dev/sdc` and p1/p2/p3 remain kernel read-only;
- clone p4 remains absent;
- the Pod and eMMC were not involved; and
- Phase 2 did not run.

## Next Gate

Do not repair the filesystem, write completion metadata, remove the failed
directory, or retry Phase 1 yet.

The next bounded diagnostic is:

1. with the archive unmounted, disconnect only the SanDisk `POD3BACKUP`
   device;
2. allow it to cool;
3. reconnect it to a different physical USB port;
4. re-identify its exact size, UUID, partition index, and marker;
5. immediately apply and verify kernel read-only flags;
6. mount it `ro,noload`; and
7. hash the existing full-length image read-only.

If its hash exactly equals the independent source reference above and the
device remains stable, design and review a recovery path for filesystem
consistency plus the missing Phase-1 evidence. If it mismatches or disconnects
again, reject this thumb drive as the clone-prefix rescue target and use a
different independently identified volume.
