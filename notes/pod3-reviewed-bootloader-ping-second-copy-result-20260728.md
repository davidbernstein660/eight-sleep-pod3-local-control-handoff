# Pod 3 Reviewed Bootloader Ping Second-Copy Result — 2026-07-28

## Disposition

**COMPLETE — THE ACCEPTED PING EVIDENCE NOW HAS VERIFIED NONVOLATILE
SECOND-COPY CUSTODY ON `POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, I2C bus, UART, PCAL state, reset state, or
network configuration. Ping was not repeated.

## Authorization And Source

The owner inserted `POD3BACKUP` and explicitly authorized the Ping-evidence
copy while the fixed transition wrapper underwent separate review.

Protected volatile source:

```text
/run/user/1000/pod3-ping-live.irwu7nmh
regular files:       65
regular-file bytes:  28,378
directory mode:      0700
file modes:          0600
owner:               1000:1000
```

`evidence-hashes.txt` verified the other 64 files before and after custody.
Exact anchors:

```text
STATUS_SUCCESS:
  66d4853c4a2e48c3a40d2a5fe528d97f13a7e5c809e8983ec2f6611b2121d5d6

evidence-hashes.txt:
  75ee5ec0d2cf661e0bbeec1c1c6ba8741578cd07b02668a163bc65bab5e9c1ff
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

Insertion exposed both layers as writable-capable `RO=0`. Both were
immediately locked to `RO=1` while unmounted. Exact geometry, label, UUID,
type, and root marker `POD3_BACKUP_TARGET_OK` passed.

The first shell preflight stopped after that lock because one unprivileged
`blockdev --getro /dev/sdb` could not open the whole disk. No mount or write
window had opened. The same read-only preflight was rerun with privilege
applied consistently; authorization remained unconsumed.

An unmounted pre-copy `e2fsck -f -n` passed all five stages:

```text
POD3BACKUP: 427/1880480 files (0.2% non-contiguous),
            3629027/7515644 blocks
```

A locked read-only `noload` mount confirmed the marker and proved both the
final and hidden staging names absent.

## Exact Write Scope

Only `/dev/sdb` and `/dev/sdb1` were opened for the bounded write window.
The exact partition was mounted:

```text
rw,nosuid,nodev,noexec
```

`cp -a` created:

```text
.eight-pod3-reviewed-bootloader-ping-20260728-66d4853c.staging
```

Before rename, the staging tree passed:

- complete per-file SHA-256 equality;
- exact path/type/mode/UID/GID/mtime/regular-size inventory equality;
- recursive `diff -rq`;
- exact 65-file and 28,378-byte counts;
- root mode and ownership;
- all-file mode and ownership; and
- the embedded 64-entry evidence manifest.

A same-filesystem atomic rename established:

```text
eight-pod3-reviewed-bootloader-ping-20260728-66d4853c
```

No existing object was overwritten or removed. The final tree was reverified
before synchronization and unmount.

## Post-Unmount Verification

Cleanup synchronized, unmounted, flushed, and returned both block layers to
`RO=1`.

An unmounted post-copy `e2fsck -f -n` passed all five stages:

```text
POD3BACKUP: 493/1880480 files (0.2% non-contiguous),
            3629085/7515644 blocks
```

The 66-inode increase reconciles exactly to 65 copied files plus one
destination directory.

The locked target was freshly mounted only as:

```text
ro,nosuid,nodev,noexec,relatime,norecovery
```

The media reread re-established:

- final destination present;
- hidden staging name absent;
- exact 65 files and 28,378 regular-file bytes;
- per-file SHA-256 equality;
- portable metadata equality;
- recursive diff clean;
- directory mode/owner `0700` / `1000:1000`;
- every file mode/owner `0600` / `1000:1000`; and
- embedded evidence manifest pass.

The volatile source manifest was also reverified after the media reread.

## Final State And Boundary

```text
custody status:       success
destination:          eight-pod3-reviewed-bootloader-ping-20260728-66d4853c
copied files/bytes:   65 / 28,378
post-unmount reread:  pass
filesystem check:     pass
/dev/sdb mounted:     no
/dev/sdb1 mounted:    no
/dev/sdb read-only:   1
/dev/sdb1 read-only:  1
Pod contact:          none
```

Both copies may contain device or local-network identity and remain excluded
from Git and ordinary cloud storage. The standing unencrypted-removable-media
limitation is unchanged.

Ping result review and second-device custody are closed. `POD3BACKUP` is safe
to unplug. The separately implemented fixed transition wrapper still
requires independent source review, a fresh physical report, and a new
explicit authorization.

Nothing here authorizes firmware transition, another Ping, reset, prime,
pump, target, TEC, or Home Assistant control.
