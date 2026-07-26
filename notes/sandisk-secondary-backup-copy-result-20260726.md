# SanDisk Secondary Backup Copy Result

## Disposition

**PASS. The immediate two-device custody gate is satisfied.**

The complete successful recovery run was copied from clone partition 4 to a
new directory on `POD3BACKUP`. The copy passed artifact checksums, gzip
integrity tests, and an all-file source/destination hash comparison both
before and after a physical SanDisk disconnect/reconnect.

This is a second copy of the complete compressed backup set. It is not a
decompressed working image and does not make the historically unstable
SanDisk suitable for sustained extraction work.

## Source and Destination

The source remained the verified modified-clone partition:

```text
whole disk bytes: 63864569856
partition:        POD3STAGE
UUID:             400554cb-10ab-446c-9100-cfcf327df0d9
source:           /mnt/podStage/eight-pod3-backup/20210324T102521Z-a80c14b8
mount:            ro,norecovery
```

The destination was identified independently by its fixed properties:

```text
whole disk bytes: 30784094208
partition bytes:  30784077824
label:            POD3BACKUP
UUID:             426feb3a-3556-4579-875c-9604ca35f604
destination:      /mnt/pod3backup/eight-pod3-emmc-backup-copy-20260726
```

Before authorization, the SanDisk was kernel-locked read-only and
`e2fsck -f -n` completed all five passes with exit 0. It had
`14992728064` available bytes. Existing J10 evidence and both sanitized
handoff manifests also verified read-only. The proposed destination did not
exist.

## Authorized Bounded Write

Only the SanDisk whole disk and partition were temporarily made
kernel-writable. The clone whole disk and all four clone partitions remained
kernel read-only, and the source stayed mounted read-only.

The SanDisk was mounted `rw,nosuid,nodev,noexec`. A new destination directory
was created, and the complete source run was copied into it without targeting
or overwriting any existing path:

```text
regular files:       20
regular-file bytes:  619434776
```

After the copy, `sync` completed. The destination contained
`STATUS_SUCCESS` and neither a failed nor an in-progress status marker.

The recorded artifact checksums passed:

```text
6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783  emmc-stock-20210324T102521Z.img.gz
8e1932cf6a3f3bc6528d7e5e7a22b08a6439cb9626a98cd48723b2b672e42a8e  emmc-cage-20210324T102521Z.tar.gz
```

Both archives passed `gzip -t`. A SHA-256 comparison of every one of the 20
regular files matched the source. The SanDisk was then unmounted, and its
whole disk and partition were returned to kernel read-only state.

## Physical Reconnect Verification

The SanDisk was physically unplugged and reconnected while the clone remained
attached. It re-enumerated with the same size, label, and UUID. Because a USB
reconnect clears a volatile Linux block-device lock, the whole disk and
partition were explicitly returned to read-only before mounting.

The reconnected SanDisk was mounted:

```text
ro,norecovery,nosuid,nodev,noexec
```

The independent post-reconnect checks passed:

- exact 20-file and `619434776`-byte source/destination counts;
- `STATUS_SUCCESS` present and no failed/in-progress marker;
- both portable SHA-256 checks;
- both `gzip -t` checks; and
- SHA-256 equality for every regular file against clone p4.

At the end of verification, both the SanDisk disk/partition and the clone
disk/p4 reported kernel read-only.

## Safety Boundary and Next Gate

The verified stock eMMC backup now has two independent physical copies:

1. the authoritative source on modified-clone p4; and
2. the byte-verified compressed copy on `POD3BACKUP`.

The SanDisk previously disconnected during two much larger sustained
operations. This successful bounded 619 MB copy does not erase that history.
Keep clone p4 as an independent source, do not use the SanDisk as the only
long-term custody location, and do not use it for a 15.6 GB decompression or
other sustained-write workspace. A quality SSD remains the preferred future
inspection workspace and long-term additional copy.

The immediate custody gate no longer blocks minimal, read-only inspection.
Next, inspect only the smallest stock-image regions and files needed to:

1. decode the normal-boot U-Boot environment and console policy;
2. determine whether stock startup can automatically flash either STM32; and
3. compare owner-access paths without exposing secrets or modifying either
   backup.
