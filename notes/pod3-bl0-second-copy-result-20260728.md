# Pod 3 BL-0 Second-Copy Custody Result — 2026-07-28

## Disposition

**COMPLETE — BOTH BL-0 EVIDENCE TREES NOW HAVE VERIFIED NONVOLATILE CUSTODY
ON `POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, I2C bus, UART, PCAL state, reset state, or
network configuration. BL-0 was not repeated.

## Authorization And Sources

The owner explicitly authorized one BL-0 evidence custody copy.

Protected volatile sources:

```text
successful run:
  /run/user/1000/pod3-bl0-live.rp8HFEou
  43 regular files
  15,963 regular-file bytes

stopped preflight:
  /run/user/1000/pod3-bl0-live.LcOtUpVX
  6 regular files
  968 regular-file bytes
```

Both source roots were mode `0700`, owned by `1000:1000`. Every contained
object was a regular file at mode `0600`, owned by `1000:1000`; neither tree
contained a symlink, device, socket, FIFO, or nested directory.

The successful tree's `evidence-hashes.txt` verified all other 42 files
before and after custody. Exact anchors:

```text
evidence-hashes.txt:
  5e093445985e0f08f16b7670eb5cfdfa61b11fd65bcdeb1fb7b1a06ccb965866

STATUS_SUCCESS:
  30ee0ff5a6a3634182d96005add2d312711af4347b58489368867dc790bccb41

stopped PREFLIGHT_STOPPED:
  2f8f26b40f53baf3c7378e191d846849e4b34a36807cfb065eae175b23fe07ff
```

The successful copy includes
`wrapper-extra-ssh-disclosure.txt`, preserving the defect evidence covered
by independent BL-0 review. The stopped-preflight copy includes the
legitimate zero-byte stdout/stderr evidence and its
`authorization_consumed=no` marker.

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

Physical insertion initially exposed both block layers as `RO=0`. The
partition was unmounted and had not been written. Both `/dev/sdb` and
`/dev/sdb1` were immediately locked to `RO=1`; exact geometry, label, UUID,
type, prior SanDisk identity, and the root marker
`POD3_BACKUP_TARGET_OK` then passed.

An unmounted pre-copy `e2fsck -f -n` completed all five passes:

```text
POD3BACKUP: 376/1880480 files (0.3% non-contiguous),
            3628988/7515644 blocks
```

The target was then mounted only read-only with journal replay disabled to
prove both proposed final names absent. It was unmounted and remained
`RO=1` before authorization was consumed.

## Exact Write Scope

The procedure opened only `/dev/sdb` and `/dev/sdb1`, then mounted the exact
partition:

```text
rw,nosuid,nodev,noexec,relatime
```

It copied each protected source with `cp -a` into a new hidden staging
directory:

```text
.eight-pod3-bl0-aged-bootloader-passive-20260728-5e093445.staging
.eight-pod3-bl0-stopped-preflight-20260728-2f8f26b4.staging
```

Before either rename, the staging trees passed:

- exact per-file SHA-256 comparison;
- exact path/type/mode/UID/GID/mtime/regular-size inventory comparison;
- recursive `diff -rq`;
- exact file count and byte total;
- root mode and ownership;
- all-file mode and ownership; and
- the successful run's embedded evidence manifest.

Same-filesystem atomic renames established:

```text
eight-pod3-bl0-aged-bootloader-passive-20260728-5e093445
eight-pod3-bl0-stopped-preflight-20260728-2f8f26b4
```

No existing object was overwritten or removed. Both final trees were
reverified before synchronization and unmount.

## Post-Unmount Verification

Cleanup synchronized the target, unmounted it, flushed the disk, and
returned both layers to `RO=1`.

An unmounted post-copy `e2fsck -f -n` completed all five passes:

```text
POD3BACKUP: 427/1880480 files (0.2% non-contiguous),
            3629027/7515644 blocks
```

The 51-inode increase exactly reconciles to 49 copied regular files plus two
top-level destination directories.

The locked target was then freshly mounted only as:

```text
ro,nosuid,nodev,noexec,relatime,norecovery
```

The media reread repeated every staging/final verification:

```text
successful destination:  present
successful files/bytes:  43 / 15,963
stopped destination:     present
stopped files/bytes:     6 / 968
hidden staging names:    absent
per-file SHA-256:        exact
portable metadata:       exact
recursive diff:          clean
embedded manifest:       pass
source-after manifest:   pass
```

The volume was unmounted again and both block layers were rechecked.

## Final State And Boundary

```text
custody status:       success
/dev/sdb mounted:     no
/dev/sdb1 mounted:    no
/dev/sdb read-only:   1
/dev/sdb1 read-only:  1
filesystem check:     pass
post-unmount reread:  pass
Pod contact:          none
```

Both copies may contain device identity and remain excluded from Git and
ordinary cloud storage. The standing unencrypted-removable-media limitation
is unchanged.

BL-0 result review and second-device custody are now closed.
`POD3BACKUP` is safe to unplug. The corrected fixed Ping wrapper still
requires independent source review, a fresh physical report, and a new
explicit authorization.

Nothing here authorizes SSH, I2C/UART access, Ping, firmware transition,
reset, power change, prime, pump, target, TEC, service start, or Home
Assistant action.
