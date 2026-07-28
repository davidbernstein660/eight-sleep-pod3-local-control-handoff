# Pod 3 A-0 Second-Copy Custody Result — 2026-07-28

## Disposition

**COMPLETE — THE PROTECTED A-0 EVIDENCE HAS VERIFIED NONVOLATILE CUSTODY ON
`POD3BACKUP`.**

This was a laptop-host storage operation only. It did not contact or modify
the Pod, eMMC, recovery clone, UART, I2C bus, or network configuration.

## Authorization And Initial No-Action Stop

The owner separately authorized one A-0 custody copy. The first invocation
stopped while trying to create an ordinary-user mountpoint beneath `/mnt`:

```text
mktemp: failed to create directory ... Permission denied
```

That occurred before the cleanup trap, target unlock, mount, or copy. No
block-device state or file changed, so the authorization remained unconsumed.
The identical bounded procedure was retried with a private temporary
mountpoint beneath `/tmp`.

## Source Gate

Protected volatile source:

```text
/run/user/1000/pod3-a0-live.zWfDGZI3
```

Pre-copy state:

```text
directories:     1
regular files:  33
apparent bytes: 13,539
directory mode: 0700
file modes:     0600
owner:          1000:1000
other types:    none
```

The primary raw capture verified before the target became writable:

```text
176f980457c505ca315217249d954d560fd5ca04a059c3a6f55214a0a3319762
  application-passive.raw
```

## Target Gate

The only target was:

```text
partition: /dev/sdb1
parent:    /dev/sdb
label:     POD3BACKUP
UUID:      426feb3a-3556-4579-875c-9604ca35f604
type:      ext4
```

Before the write:

- the UUID symlink resolved exactly to `/dev/sdb1`;
- `lsblk` resolved `/dev/sdb` as its parent;
- filesystem state was `clean`;
- neither disk nor partition was mounted; and
- both whole disk and partition reported kernel read-only state `1`.

## Exact Write Scope

The procedure temporarily opened only `/dev/sdb` and `/dev/sdb1`, mounted
the exact partition `rw,nosuid,nodev,noexec`, and copied with `cp -a` into a
new non-colliding staging directory. After complete verification, one
same-filesystem rename established the final name:

```text
eight-pod3-a0-passive-application-capture-20260728-628480c
```

No existing destination was overwritten or removed.

## Verification

Before the first unmount:

- relative path/type inventories were identical;
- every file compared byte-for-byte;
- every file size, mode, UID, and GID matched;
- directory mode, UID, and GID matched; and
- the raw capture retained its exact accepted SHA-256.

The filesystem was then synchronized, unmounted, flushed, and relocked.
`e2fsck -fn` completed all five passes without an error:

```text
POD3BACKUP: 266/1880480 files, 3628893/7515644 blocks
```

The relocked volume was mounted once more with
`ro,noload,nosuid,nodev,noexec`. The complete path/type, byte, and metadata
comparison passed again from that post-unmount read. It was then unmounted.

## Final State

```text
custody status:        success
copied files:          33
byte comparison:       pass
metadata comparison:   pass
post-unmount reread:   pass
filesystem check:      pass
/dev/sdb mounted:      no
/dev/sdb1 mounted:     no
/dev/sdb read-only:    1
/dev/sdb1 read-only:   1
```

The volatile source remains intact for the current session, but it is no
longer the only copy. The destination is secret-bearing and remains excluded
from Git and cloud storage.

No Pod action, UART open, query, prime, target, reset, service start, or
actuation is authorized by this custody result.
