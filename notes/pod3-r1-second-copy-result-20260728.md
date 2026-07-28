# Pod 3 R-1 Second-Copy Custody Result — 2026-07-28

## Disposition

**COMPLETE — THE PROTECTED R-1 EVIDENCE NOW HAS VERIFIED NONVOLATILE CUSTODY
ON `POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, I2C bus, UART, reset state, or network
configuration. R-1 was not repeated.

## Authorization Interpretation

After inserting `POD3BACKUP`, the owner wrote `i auth r-1`. In the immediate
context this was explicitly treated as authorization for the **R-1 evidence
custody copy only**, not authorization to repeat the already completed R-1
hardware action. That boundary was stated before any target operation.

## Source And Target Gates

Protected volatile source:

```text
/run/user/1000/pod3-r1-live.qAdKA0iW
regular files:       28
regular-file bytes:  5,485
directory mode:      0700
file modes:          0600
owner:               1000:1000
```

`evidence-hashes.txt` verified the other 27 files before and after custody.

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

Physical reinsertion reset the kernel block flags to writable-capable
`RO=0`. The target was unmounted and had not been written. Both whole disk
and partition were immediately locked to `RO=1` before identity,
filesystem, source, or destination checks continued. The exact
label/UUID/geometry gates passed, and an unmounted `e2fsck -f -n` completed
all five passes with exit `0`.

## First Local Verifier Stop — Before Any Target Mount

The first copy invocation stopped while building the source portable
inventory:

```text
unexpected object type: preflight.txt: regular empty file
```

GNU `stat -c %F` describes a zero-byte regular file as `regular empty file`,
while the verifier initially allowed only the literal text `regular file`.
The stop occurred before any target mount or write window. Cleanup retained
the unmounted `RO=1` target, and another unmounted filesystem check exited
`0`. The copy authorization remained unconsumed.

The verifier was corrected to accept the `regular*` type family while still
rejecting every non-directory/non-regular object.

## Staging Copy And Second Verifier Stop

The corrected procedure:

1. reverified the source manifest and portable inventory;
2. mounted the locked target once as
   `ro,nosuid,nodev,noexec,norecovery`;
3. proved both candidate names absent;
4. briefly opened only `/dev/sdb` and `/dev/sdb1`;
5. mounted the exact partition `rw,nosuid,nodev,noexec`;
6. copied with `cp -a` into a new hidden staging directory; and
7. verified source/staging hashes, portable inventory, recursive diff,
   counts, and bytes.

It then stopped at a redundant ownership assertion. GNU `find -printf
'%u:%g'` emitted names:

```text
ubuntu:ubuntu
```

while the check expected numeric `1000:1000`. The already-completed portable
inventory used numeric `stat` fields and had matched exactly. No data defect
existed, but the procedure correctly stopped rather than reinterpret a failed
assertion.

Cleanup unmounted and relocked both target layers. A separate read-only
`noload` inspection proved:

```text
hidden staging present:       yes
final destination absent:     yes
regular files:                28
regular-file bytes:           5,485
per-file SHA-256:             match
portable metadata:            match
recursive diff:               clean
embedded evidence manifest:   pass
directory mode/owner:         0700 / 1000:1000
file mode/owner:              0600 / 1000:1000
```

An unmounted post-staging `e2fsck -f -n` completed all five passes with exit
`0`. Because target data had been written, the copy authorization was
consumed. No rename or retry occurred without new authorization.

## Separately Authorized Finalization

The owner separately authorized finalizing the already-verified staging
copy. Finalization rechecked:

- source hashes, embedded manifest, inventory, modes, owner, count, and
  bytes;
- exact target identity, geometry, unmounted state, and `RO=1`;
- the successful post-staging filesystem check;
- final destination absence;
- hidden staging presence; and
- complete staging hashes, inventory, diff, modes, owner, count, bytes, and
  embedded manifest.

The only new target-data operation was this same-filesystem atomic rename:

```text
.eight-pod3-r1-reset-release-20260728-c5b0af41.staging
  ->
eight-pod3-r1-reset-release-20260728-c5b0af41
```

There was no recopy, overwrite, removal, Pod access, or hardware action.

## Post-Unmount Media Verification

After synchronization, unmount, flush, and relock, an unmounted
`e2fsck -f -n` completed all five passes:

```text
POD3BACKUP: 376/1880480 files (0.3% non-contiguous), 3628988/7515644 blocks
```

The relocked target was mounted only as:

```text
ro,nosuid,nodev,noexec,relatime,norecovery
```

The complete media reread established:

- the hidden staging name was absent;
- the final destination was present;
- all 28 files and 5,485 regular-file bytes were present;
- the complete per-file SHA-256 manifest matched the volatile source;
- the portable path/type/mode/UID/GID/mtime/regular-size inventory matched;
- `diff -rq` was clean;
- directory mode/owner remained `0700` / `1000:1000`;
- every file remained `0600` / `1000:1000`; and
- the embedded `evidence-hashes.txt` verified all other 27 files.

The volume was then unmounted and both block layers were relocked.

## Final State And Boundary

```text
custody status:        success
destination:           eight-pod3-r1-reset-release-20260728-c5b0af41
copied files/bytes:    28 / 5,485
post-unmount reread:   pass
filesystem check:      pass
/dev/sdb mounted:      no
/dev/sdb1 mounted:     no
/dev/sdb read-only:    1
/dev/sdb1 read-only:   1
Pod contact:           none
```

The protected source remains intact for this live session but is no longer
the sole copy. Both copies may carry device identity and remain outside Git
and ordinary cloud storage.

R-1 result review and second-device custody are closed. `POD3BACKUP` is safe
to unplug. This result authorizes no passive capture, I2C/UART access, Ping,
firmware transition, power change, prime, pump, target, TEC, service start,
or Home Assistant control.
