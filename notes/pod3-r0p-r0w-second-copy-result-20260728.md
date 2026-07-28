# Pod 3 R0-P/R0-W Second-Copy Custody Result — 2026-07-28

## Disposition

**COMPLETE — BOTH PROTECTED R0-P AND R0-W EVIDENCE TREES NOW HAVE VERIFIED
NONVOLATILE CUSTODY ON `POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, UART, I2C bus, PCAL expander, reset state, or
network configuration. Frozen remains held in reset at `fc 7f fc 77`.

## Authorization And Sources

The owner explicitly authorized one combined R0-P/R0-W custody copy.

Protected volatile sources:

```text
R0-P: /run/user/1000/pod3-r0p-live.kFLQV35S
R0-W: /run/user/1000/pod3-r0w-live.mqL0KJ2M
```

Both source directories were mode `0700`; every regular file was mode
`0600`. Before the target became writable:

- the R0-P `evidence-hashes.txt` verified all other 29 files;
- the R0-W `evidence-hashes.txt` verified all other 32 files;
- R0-P contained exactly 30 regular files and 25,673 regular-file bytes; and
- R0-W contained exactly 33 regular files and 21,457 regular-file bytes.

The sources remained intact and their per-file hashes were rechecked after
the copy.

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

Before the write window, the exact disk and partition were unmounted, both
reported kernel read-only state `1`, the identity and geometry gates
matched, both final destination names were absent, and an unmounted
read-only filesystem check passed.

## Exact Write Scope

The procedure briefly opened only `/dev/sdb` and `/dev/sdb1`, mounted the
exact partition:

```text
rw,nosuid,nodev,noexec,relatime
```

and copied each source with `cp -a` into a distinct hidden staging
directory. It verified each staging tree before establishing these final
names through same-filesystem atomic renames:

```text
eight-pod3-r0p-prebracket-20260728-da6ceb88
eight-pod3-r0w-idle-reset-hold-20260728-2938740c
```

No existing destination was overwritten or removed.

## Verification

For both trees, verification established:

- source-before and source-after per-file SHA-256 manifests were identical;
- staging and final per-file SHA-256 manifests matched the source;
- `diff -rq` was clean at staging and final reread;
- path, object type, mode, UID, GID, mtime, and regular-file size matched;
- exact regular-file counts and byte totals matched;
- every embedded `evidence-hashes.txt` verified; and
- all files remained `0600` beneath `0700` directories.

The volume was synchronized, unmounted, flushed, and relocked. The
post-copy unmounted `e2fsck -f -n` completed all five passes:

```text
POD3BACKUP: 347/1880480 files (0.3% non-contiguous), 3628963/7515644 blocks
```

The relocked target was then mounted only as:

```text
ro,nosuid,nodev,noexec,relatime,norecovery
```

A complete post-unmount media reread repeated the hash, portable metadata,
recursive-diff, count, byte-total, and embedded-manifest checks. The volume
was then unmounted again.

## Final State And Boundary

```text
custody status:        success
R0-P destination:      eight-pod3-r0p-prebracket-20260728-da6ceb88
R0-P files/bytes:      30 / 25,673
R0-W destination:      eight-pod3-r0w-idle-reset-hold-20260728-2938740c
R0-W files/bytes:      33 / 21,457
post-unmount reread:   pass
filesystem check:      pass
/dev/sdb mounted:      no
/dev/sdb1 mounted:     no
/dev/sdb read-only:    1
/dev/sdb1 read-only:   1
Pod contact:           none
```

The evidence may contain device identity and remains excluded from Git and
ordinary cloud storage. `POD3BACKUP` already carries secret-bearing Pod
evidence; its standing unencrypted-removable-media limitation is unchanged.

R0-P/R0-W result review and second-device custody are now closed. This result
does not authorize R-1, a power cycle, Ping, firmware transition, prime,
pump, target enable, TEC actuation, service start, UART/I2C access, or Home
Assistant control. R-1 remains a separate source-reviewed gate requiring a
fresh physical-state report and explicit authorization. R-1 releases Frozen
into bootloader only; later Ping and firmware transition remain separate
gates.
