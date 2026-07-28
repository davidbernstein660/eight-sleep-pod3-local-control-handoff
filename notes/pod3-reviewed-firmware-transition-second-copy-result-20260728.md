# Pod 3 Reviewed Firmware-Transition Second-Copy Result — 2026-07-28

## Disposition

**COMPLETE — THE ACCEPTED TRANSITION EVIDENCE NOW HAS VERIFIED NONVOLATILE
SECOND-COPY CUSTODY ON `POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, I2C bus, UART, PCAL state, reset state,
network configuration, hydraulics, or thermal state. Ping and firmware
transition were not repeated.

## Authorization And Source

The owner explicitly authorized copying the accepted transition evidence to
`POD3BACKUP`.

Protected volatile source:

```text
/run/user/1000/pod3-transition-live.0gznk2j0
regular files:       66
regular-file bytes:  31,017
directory mode:      0700
file modes:          0600
owner:               1000:1000
```

The 65-entry `evidence-hashes.txt` verified every other file before the
copy, before finalization, and after the media reread. Exact anchors:

```text
STATUS_SUCCESS:
  5da24f78bf7b46e79dd50887b7c3b6674fb0c3aa54299d9d6e85a6f87f9c4f17

evidence-hashes.txt:
  489ff4c1fed156c110779624849524f0c65af184d7931fa05e3705801aef165e

05-transition.stdout:
  96d85c7a3e5a38b56449396ee14f7fcf583c2296c28ff9958dc3f96876829873
```

## Exact Target

The only target was:

```text
disk:            /dev/sdb
disk bytes:      30784094208
partition:       /dev/sdb1
partition bytes: 30784077824
label:           POD3BACKUP
UUID:            426feb3a-3556-4579-875c-9604ca35f604
type:            ext4
```

Its established USB serial and exact geometry, label, UUID, type, and root
marker `POD3_BACKUP_TARGET_OK` all passed. Both block layers were unmounted
and locked to `RO=1` before identity, source, collision, and filesystem
checks continued.

An unmounted pre-copy `e2fsck -f -n` passed all five stages:

```text
POD3BACKUP: 493/1880480 files (0.2% non-contiguous),
            3629085/7515644 blocks
```

A locked read-only `norecovery` mount proved both the final and hidden
staging names absent and reported `14,363,365,376` available bytes.

## Exact Copy And Verifier Stop

Only `/dev/sdb` and `/dev/sdb1` were opened for the bounded write window.
The exact partition was mounted:

```text
rw,nosuid,nodev,noexec
```

`cp -a` created:

```text
.eight-pod3-reviewed-firmware-transition-20260728-5da24f78.staging
```

The staging tree immediately passed:

- all 66 per-file SHA-256 comparisons;
- the embedded 65-entry evidence manifest;
- exact file count and `31,017` regular-file bytes;
- recursive type, mode, UID, GID, and mtime checks;
- directory mode/owner `0700` / `1000:1000`;
- all-file mode/owner `0600` / `1000:1000`; and
- absence of every non-directory/non-regular object.

The first portable-inventory comparison nevertheless stopped before rename:

```text
source root directory size: 1360   (tmpfs)
stage root directory size:  4096   (ext4)
```

This was a verifier defect, not a data mismatch. Directory `st_size`
describes filesystem-specific directory storage and is not portable across
tmpfs and ext4. Regular-file sizes are portable and all matched. Cleanup
unmounted and flushed the target and returned both block layers to `RO=1`.
The copy authorization was consumed because target data had been written.
There was no automatic retry or rename.

## Read-Only Staging Verification

The corrected portable inventory retains:

- relative path;
- object type;
- mode;
- numeric UID/GID;
- exact mtime; and
- size for regular files only.

It deliberately records no directory allocation size.

With the target locked and mounted only
`ro,nosuid,nodev,noexec,norecovery`, the staging tree passed:

- complete source/staging SHA-256 equality;
- corrected portable-metadata equality;
- recursive `diff -rq`;
- exact count and regular-file byte total;
- exact directory and file modes/ownership; and
- embedded evidence-manifest verification.

The final destination remained absent. An unmounted post-staging
`e2fsck -f -n` passed all five stages:

```text
POD3BACKUP: 560/1880480 files (0.2% non-contiguous),
            3629144/7515644 blocks
```

The 67-inode increase reconciles exactly to 66 copied files plus one
destination directory.

## Separately Authorized Finalization

The owner separately authorized finalizing the already verified staging
copy. Before any write-capable mount, finalization rechecked:

- protected-source manifest, hashes, count, bytes, modes, and owner;
- exact target identity, geometry, unmounted state, and `RO=1`;
- staging presence and final-name absence;
- all staging hashes and corrected portable metadata;
- recursive diff;
- exact permissions and ownership; and
- the embedded evidence manifest.

The only new target-data operation was one same-filesystem atomic rename:

```text
.eight-pod3-reviewed-firmware-transition-20260728-5da24f78.staging
  ->
eight-pod3-reviewed-firmware-transition-20260728-5da24f78
```

No file was recopied, overwritten, removed, or modified.

## Post-Unmount Media Verification

After synchronization, unmount, flush, and relock, a second unmounted
`e2fsck -f -n` passed all five stages with the same expected counts:

```text
POD3BACKUP: 560/1880480 files (0.2% non-contiguous),
            3629144/7515644 blocks
```

The locked target was freshly mounted only as:

```text
ro,nosuid,nodev,noexec,relatime,norecovery
```

The media reread re-established:

- final destination present;
- hidden staging name absent;
- exact 66 files and 31,017 regular-file bytes;
- complete per-file SHA-256 equality;
- corrected portable-metadata equality;
- recursive diff clean;
- root mode/owner `0700` / `1000:1000`;
- every file mode/owner `0600` / `1000:1000`; and
- embedded evidence-manifest verification.

The volatile source manifest was reverified after the media reread. The
volume was then unmounted and both block layers were relocked.

## Final State And Boundary

```text
custody status:        success
destination:           eight-pod3-reviewed-firmware-transition-20260728-5da24f78
copied files/bytes:    66 / 31,017
post-unmount reread:   pass
filesystem check:      pass
/dev/sdb mounted:      no
/dev/sdb1 mounted:     no
/dev/sdb read-only:    1
/dev/sdb1 read-only:   1
Pod contact:           none
```

The copied raw transition stream contains device identity and remains
outside Git and ordinary cloud storage. The standing unencrypted
removable-media limitation is unchanged.

Transition result review and second-device custody are now closed.
`POD3BACKUP` is safe to unplug. Receive-only Home Assistant telemetry design
may proceed without priming. FDC1004/cap-water disposition remains required
before the separately reviewed first-prime path.

Nothing here authorizes UART/I2C access, another Ping or transition, reset,
prime, pump, target, TEC, service start, Home Assistant actuation, or power
change.
