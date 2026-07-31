# Pod 3 S-0 Second-Copy Custody Result — 2026-07-28

## Disposition

**COMPLETE — THE PROTECTED S-0 EVIDENCE HAS VERIFIED NONVOLATILE CUSTODY ON
`POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, UART, I2C bus, or network configuration.

## Source And Target Gates

Protected volatile source:

```text
/run/user/1000/pod3-s0-live.v52BfIkq
regular files:       15
regular-file bytes:  3,587
file modes:          0600
directory modes:     0700
other file types:    none
```

The accepted raw capture hash was reverified:

```text
1a639762fd72957c6a6c48d7309372289bf3a4916a99a927848bd9c8b321c708  s0.raw
```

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

Before either authorized write window, the exact disk and partition were
unmounted, both reported kernel read-only state `1`, and the identity and
geometry gates matched.

## First Attempt: Safe Stop After Staging

The first authorized procedure:

1. completed an unmounted `e2fsck -f -n` with exit `0`;
2. temporarily opened only `/dev/sdb` and `/dev/sdb1`;
3. mounted the exact partition `rw,nosuid,nodev,noexec`;
4. copied the source with `cp -a` into the new hidden staging directory
   `.eight-pod3-s0-thermal-disable-20260728-2f13b75f.staging`; and
5. stopped before the final rename when its metadata comparison failed.

The failure was in the verifier, not the copy. It compared directory
`st_size`, which is filesystem-specific:

```text
source root on tmpfs: 340
staging root on ext4: 4096
```

Every other field in that comparison matched. The cleanup path unmounted and
relocked the drive. A subsequent unmounted filesystem check returned `0`.
A read-only `noload` diagnostic then established:

```text
hidden staging present:       yes
final destination absent:     yes
regular files:                15
regular-file bytes:           3,587
SHA-256 manifest:             match
recursive diff:               clean
portable metadata:            match
raw capture SHA-256:          match
```

The corrected portable inventory compares path, type, mode, UID, GID, and
mtime for every object, plus size for regular files. It deliberately excludes
directory `st_size`.

Because the staging copy had already written the target, the first
authorization was treated as consumed. No finalization occurred until the
owner separately authorized finalizing the already-verified staging copy.

## Authorized Finalization

The finalization rechecked the volatile source, target identity, filesystem,
read-only state, staging hashes, portable metadata, exact file/byte counts,
and absence of the final destination.

The only new target-data operation was one same-filesystem atomic rename:

```text
.eight-pod3-s0-thermal-disable-20260728-2f13b75f.staging
  ->
eight-pod3-s0-thermal-disable-20260728-2f13b75f
```

There was no second copy, overwrite, removal, or Pod-side operation. The
volume was synchronized, unmounted, flushed, and returned to kernel
read-only state immediately afterward.

## Post-Unmount Verification

An unmounted `e2fsck -f -n` completed all five passes with exit `0`:

```text
POD3BACKUP: 282/1880480 files (0.4% non-contiguous), 3628905/7515644 blocks
```

The relocked target was then mounted only as:

```text
ro,nosuid,nodev,noexec,relatime,norecovery
```

That independent media reread confirmed:

- the hidden staging name was absent and the final name was present;
- all 15 regular files and all 3,587 regular-file bytes were present;
- the complete per-file SHA-256 manifest matched the volatile source;
- `diff -rq` was clean;
- every regular file remained `0600`;
- every directory remained `0700`;
- path, type, UID, GID, mtime, and regular-file size metadata matched;
- no symlink or other unexpected file type existed; and
- `s0.raw` retained its accepted SHA-256.

The drive was unmounted and relocked again after that reread.

## Final State And Boundary

```text
custody status:        success
destination:           eight-pod3-s0-thermal-disable-20260728-2f13b75f
/dev/sdb mounted:      no
/dev/sdb1 mounted:     no
/dev/sdb read-only:    1
/dev/sdb1 read-only:   1
Pod contact:           none
```

The raw capture may contain device identity. Both the volatile source and
the `POD3BACKUP` copy remain excluded from Git and ordinary cloud storage.
`POD3BACKUP` already contains secret-bearing device evidence, so its existing
unencrypted-media limitation remains unchanged.

S-0 result review and second-device custody are now closed. This result does
not authorize R-0, R-1, prime cancel, prime start, pump, TEC, UART/I2C
activity, a Pod power change, or Home Assistant actuation. The next possible
live gate still requires a fresh physical-state report and separate explicit
authorization for exactly one idle R-0 reset-hold run.
