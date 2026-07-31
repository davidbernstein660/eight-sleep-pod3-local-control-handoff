# Stage A Clone Installation Result — 2026-07-27

## Later First-Run Update

This installation result remains the authoritative record of the original
clone-p1 write, but its installed runtime has now been exercised once. The
first authorized Pod run failed safely before any EXT_CSD or boot-region read
because `lsblk` returned no `PKNAME` for `/dev/mmcblk2boot0`. The exact failed
evidence is preserved on p4. The separately authorized parent-fix repair has
since installed the corrected runtime and preserved this failed-v1 runtime in
its p1 audit. Independent installed-state review later accepted the repair.
Do not repeat the Pod run until it is separately authorized. See
`notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`
for the source-only correction and
`notes/emmc-hardware-capture-parent-fix-install-result-20260727.md` for the
later repair result. The completed installed-state review is
`notes/claude-review-f13e919-disposition-20260727.md`.

## Outcome

**PASS.** The independently reviewed Stage A payload was installed only on
partition A of the exact modified recovery clone. The installer returned the
clone to `ro,norecovery`, relocked the whole clone and all four partitions
kernel read-only, and passed an independent read-only verification afterward.

This operation did not power the Pod, access Pod eMMC, run Stage A, modify
clone p2/p3/p4, or modify the clone partition table. The hardware-region
capture has therefore not happened yet.

## Authorization and Reviewed Source

The owner explicitly authorized the Stage A clone write immediately before
execution.

Repository checkpoint:

```text
ca14901ab783a8d60615d037e674b416ad61f793
```

The installer remained byte-identical to the independently reviewed source:

```text
b54d5b5f92a62e171999fcb2b43033e2555ea7d18531eeeeb0ab4950b1c9f519  scripts/prepare_emmc_hardware_capture.sh
```

The immediate pre-write checks reconfirmed:

- clean repository state at the checkpoint above;
- exact clone size `63864569856`;
- disk ID `0x51a45943`;
- the pinned p1/p2/p3/p4 geometry, labels, UUIDs, and PARTUUIDs;
- p2 unmounted;
- p1, p3, and p4 mounted read-only with `norecovery`; and
- the whole clone and all four partitions at kernel `RO=1`.

## Execution

The authorized command was:

```bash
sudo scripts/prepare_emmc_hardware_capture.sh \
  --target /dev/sdc \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --stage-mount /mnt/podStage \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --execute \
  --i-understand-this-writes-to-clone
```

`/dev/sdc` was only the enumeration observed in this session; all persistent
identity gates were also enforced.

The installer reported:

```text
current Stage A state: unprepared
execute PASS; clone partition A returned to ro,norecovery and kernel RO
persistent audit:
/mnt/podA/opt/eight-local/backups/20260727T023540Z-hardware-capture-install
```

## Installed State

The following exact payload hashes and ownership/modes were verified from the
returned read-only p1 mount:

```text
6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb  capture_emmc_hardware_regions.sh
caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499  read_mmc_extcsd.py
4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203  pod3-emmc-hardware-capture.service
```

```text
755:0:0 capture_emmc_hardware_regions.sh
755:0:0 read_mmc_extcsd.py
644:0:0 pod3-emmc-hardware-capture.service
```

Enablement and suppression state:

```text
multi-user.target.wants/pod3-emmc-hardware-capture.service
  -> ../pod3-emmc-hardware-capture.service

multi-user.target.wants/pod3-recovery-backup.service
  -> ABSENT

variscite-wifi.service                 -> /dev/null
systemd-networkd.service               -> /dev/null
systemd-networkd.socket                -> /dev/null
wpa_supplicant.service                 -> /dev/null
sshd.socket                            -> /dev/null
dbus-org.freedesktop.network1.service  -> /dev/null
```

The recovery fstab remained byte-identical:

```text
9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8  /etc/fstab
```

The installer audit contains the before-state copies, before/after manifests,
the non-executable rollback note, and
`CONTENT_VERIFIED_BEFORE_RELOCK`.

## Independent Post-Write Verification

A second invocation without `--execute` returned:

```text
current Stage A state: prepared
clone already matches the exact reviewed Stage A prepared state
no files were written
```

The Stage A unit passed verification against a disposable copy of the real
recovery systemd graph. Final storage state:

```text
/dev/sdb and /dev/sdb1:            RO=1
/dev/sdc and /dev/sdc1..sdc4:      RO=1
/dev/sdc1 /mnt/podA:               ro,norecovery
/dev/sdc2:                         unmounted
/dev/sdc3 /mnt/podCage:            ro,norecovery
/dev/sdc4 /mnt/podStage:           ro,norecovery
/dev/sdb1 /mnt/pod3backup:         ro,norecovery
```

## Superseded Remaining Gate

At the time of the original installation, the next operation was a separate,
blind recovery boot that would read EXT_CSD, eMMC `boot0`, and eMMC `boot1`
and write only the small evidence set to clone p4. That first run has since
failed safely, and the corrected runtime was installed. At that historical
checkpoint, the remaining requirements were:

1. separate explicit owner authorization for Pod power;
2. safe unmount and removal of the clone from the laptop; and
3. physical preflight.

No normal boot, network boot, eMMC write, or thermal-control action is
authorized by this result.

The owner later separately authorized the corrected retry, which completed
successfully. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.
