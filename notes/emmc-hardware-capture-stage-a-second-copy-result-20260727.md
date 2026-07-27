# Stage A Hardware-Region Second-Copy Result — 2026-07-27

## Outcome

**PASS. Stage A raw evidence now has verified two-device custody.**

The owner explicitly authorized the documentation update and exact
second-copy operation:

```text
i auth it
```

No Pod power or eMMC access occurred. The clone remained mounted and
kernel-locked read-only throughout. Only the SanDisk `POD3BACKUP` disk and
partition were temporarily made writable.

## Exact Source and Destination

Source:

```text
disk:       /dev/sdc
disk bytes: 63864569856
partition:  /dev/sdc4
label:      POD3STAGE
UUID:       400554cb-10ab-446c-9100-cfcf327df0d9
mount:      /mnt/podStage, ro,norecovery
directory:
/mnt/podStage/eight-pod3-hardware-region-capture/20210324T102521Z-baf9a577
```

Destination:

```text
disk:       /dev/sdb
disk bytes: 30784094208
partition:  /dev/sdb1
label:      POD3BACKUP
UUID:       426feb3a-3556-4579-875c-9604ca35f604
directory:
/mnt/pod3backup/eight-pod3-hardware-region-capture/20210324T102521Z-baf9a577
```

The destination parent did not exist before the write.

## Preflight

Before making the SanDisk writable:

- the repository was clean at commit `b3d67a7`;
- the source contained exactly 25 regular files and 8,427,457 regular-file
  bytes;
- `STATUS_SUCCESS` and `CAPTURE_COMPLETE` were present;
- failed and in-progress markers were absent;
- the EXT_CSD, boot0, and boot1 portable checksums passed with privilege;
- `ext_csd.bin` was root-owned mode `0600`;
- the clone disk and p1-p4 all reported kernel `RO=1`; and
- an unmounted `e2fsck -f -n` of `POD3BACKUP` completed all five passes with
  exit 0.

## Bounded Write

Only `/dev/sdb` and `/dev/sdb1` were temporarily changed to kernel writable.
The partition was mounted:

```text
rw,nosuid,nodev,noexec
```

The source was copied with metadata preservation to a new temporary
destination. Before an atomic same-filesystem rename:

- source and destination counts were both 25 files;
- source and destination regular-file bytes were both 8,427,457;
- a recursive binary comparison reported no difference;
- all three portable checksum files passed;
- `ext_csd.bin` remained root-owned mode `0600`; and
- success/completion marker exclusivity passed.

The destination was synced, the filesystem was unmounted, and both the
SanDisk partition and whole disk were returned to kernel `RO=1`.

## Post-Write Verification

While the SanDisk remained unmounted and kernel read-only,
`e2fsck -f -n` again completed all five passes with exit 0. It was then
mounted:

```text
ro,norecovery,nosuid,nodev,noexec
```

The complete source/destination comparison, 25-file and 8,427,457-byte
counts, all portable checksums, status-marker gate, root ownership, and
`0600` EXT_CSD mode passed again from the read-only mount.

Final media state:

```text
/dev/sdb  RO=1
/dev/sdb1 RO=1, mounted /mnt/pod3backup ro,norecovery
/dev/sdc  RO=1
/dev/sdc1 RO=1, mounted /mnt/podA ro,norecovery
/dev/sdc2 RO=1, unmounted
/dev/sdc3 RO=1, unmounted
/dev/sdc4 RO=1, mounted /mnt/podStage ro,norecovery
```

No physical USB disconnect/reconnect was needed for this small copy. The
post-write unmount, clean filesystem check, read-only remount, and full tree
comparison validate the stored result. The SanDisk's historical limitation
for large sustained writes remains; it is not the preferred decompression or
general workspace.

## Current Gate

Stage A capture, independent result review, and two-device custody are
complete. Do not repeat Stage A.

The next work is source-only design and testing of:

1. a bounded recovery action capable of repairing owner access; and
2. equivalent access-only hardening for stock A and B.

Those designs require independent review when their concrete source, tests,
installer, and attended runbook are ready—before any clone installation, Pod
power, or eMMC write.
