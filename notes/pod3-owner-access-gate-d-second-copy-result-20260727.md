# Gate D Owner-Access Second-Copy Result — 2026-07-27

## Outcome

**PASS. The Gate D evidence and rollback sets now have verified two-device
custody.**

The owner authorized resolving the single-copy security concern. No Pod power,
eMMC access, partition-table write, clone write, Gate F action, or SSH
connection occurred.

## Exact source and destination

Source:

```text
disk:       /dev/sdc
partition:  /dev/sdc4
label:      POD3STAGE
UUID:       400554cb-10ab-446c-9100-cfcf327df0d9
mount:      /mnt/podStage, ro,norecovery
directory:
/mnt/podStage/eight-pod3-owner-access/20210324T102521Z-dbd46e2f
```

Destination:

```text
disk:            /dev/sdb
disk bytes:      30784094208
partition:       /dev/sdb1
partition bytes: 30784077824
label:           POD3BACKUP
UUID:            426feb3a-3556-4579-875c-9604ca35f604
directory:
/mnt/pod3backup/eight-pod3-owner-access-gate-d-copy-20260727
```

The distinct destination did not exist before the write.

## Credential boundary

The source tree contains sensitive rollback state, including account and
network configuration. Its contents were not displayed, pasted, or placed in
the repository.

Before the copy, the complete source tree verified as:

```text
regular files:        66
regular-file bytes:   150705
regular-file mode:    0600
directory mode:       0700
ownership:            root:root
symlinks:             0
```

The copy used archive/metadata preservation into a new root-only temporary
directory followed by an atomic same-filesystem rename. No existing
`POD3BACKUP` path was replaced.

## Bounded write and verification

Only `/dev/sdb` and `/dev/sdb1` were temporarily made kernel-writable. The
clone whole disk and p1-p4 remained kernel read-only, and the source remained
mounted read-only throughout.

`POD3BACKUP` was mounted only as:

```text
rw,nosuid,nodev,noexec
```

Before the write and again after a clean unmount, an unmounted
`e2fsck -f -n` completed all five passes without error.

The temporary copy and the final destination were each checked against the
source for:

- exact 66-file and 150,705-byte counts;
- recursive binary equality;
- per-file SHA-256 equality;
- identical relative-path type, mode, owner, group, and size metadata;
- exact `0600` mode on every regular file;
- exact `0700` mode on every directory;
- `root:root` ownership throughout; and
- absence of symlinks.

Every check passed. The final verification was performed from a
`ro,norecovery,nosuid,nodev,noexec` mount.

## Final media state

`POD3BACKUP` was unmounted after verification. Final state:

```text
/dev/sdb  RO=1, unmounted
/dev/sdb1 RO=1, unmounted
/dev/sdc  RO=1
/dev/sdc1 RO=1, mounted /mnt/podA ro,norecovery
/dev/sdc2 RO=1, unmounted
/dev/sdc3 RO=1, unmounted
/dev/sdc4 RO=1, mounted /mnt/podStage ro,norecovery
```

Clone sector 0 remains:

```text
43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
```

Recovery `/etc/fstab` remains:

```text
9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8
```

## Classification and current gate

Both copies are private, secret-bearing recovery material. They must never be
committed, uploaded, pasted, or stored in ordinary cloud storage.

The immediate Gate D rollback-custody gap is closed. A future wholesale mirror
of `POD3BACKUP` to a higher-quality external SSD remains prudent because the
SanDisk has a known history of disconnecting during sustained transfers, but
that does not invalidate this short, fully verified copy.

An independent follow-up confirmed the final unmounted/read-only media state,
unchanged clone boundaries, and intact p4 source. It deliberately did not
remount `POD3BACKUP` merely to repeat the byte checks; the completed
source/destination comparison, per-file hashes, metadata check, and pre/post
filesystem checks remain the authorities for copied content.

When the higher-quality SSD is obtained, use full-volume LUKS rather than
per-folder encryption. Decide and test passphrase recovery before creating the
volume; a passphrase held only in this ephemeral Linux-live session would make
the evidence permanently inaccessible when the session ends. Encrypting only
this 150,705-byte directory would not materially reduce exposure because the
same destination already holds a complete secret-bearing eMMC image.

Gate F, normal Pod power, SSH, Home Assistant work, MCU flashing, and thermal
actuation remain separately unauthorized.
