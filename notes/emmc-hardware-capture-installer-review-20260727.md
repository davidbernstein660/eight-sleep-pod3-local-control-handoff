# Stage A Clone Installer Review Packet — 2026-07-27

## Disposition Requested

Review the source and dry-run only. Do not authorize or run `--execute` from
this note.

The installer source now exists:

```text
scripts/prepare_emmc_hardware_capture.sh
tests/test_prepare_emmc_hardware_capture.sh
```

Candidate hashes at this review checkpoint:

```text
b54d5b5f92a62e171999fcb2b43033e2555ea7d18531eeeeb0ab4950b1c9f519  scripts/prepare_emmc_hardware_capture.sh
0637042893b31b8c32518418357a9a4d48962bd6cfc402df9e489e9d13ec80e7  tests/test_prepare_emmc_hardware_capture.sh
6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb  scripts/capture_emmc_hardware_regions.sh
caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499  scripts/read_mmc_extcsd.py
4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203  recovery/pod3-emmc-hardware-capture.service
```

It has completed a real-device dry run against the attached modified clone.
That dry run wrote nothing and returned `unprepared`, which is the exact
expected pre-install state.

No Stage A file has been installed on the clone. The completed backup service
is still enabled, none of the new recovery masks exists, the card and p1-p4
remain kernel read-only, p1/p3/p4 remain mounted `ro,norecovery`, p2 remains
unmounted, and the Pod has not been powered.

## Intended Change

An authorized execute would modify only clone partition A:

1. preserve a before-manifest, fstab, completed-backup payload, and completed-
   backup wants symlink under the existing partition-A audit tree;
2. install exact reviewed copies of:
   - `capture_emmc_hardware_regions.sh`;
   - `read_mmc_extcsd.py`; and
   - `pod3-emmc-hardware-capture.service`;
3. remove only the completed `pod3-recovery-backup.service` wants link;
4. mask recovery:
   - `variscite-wifi.service`;
   - `systemd-networkd.service`;
   - `systemd-networkd.socket`;
   - `wpa_supplicant.service`;
   - `sshd.socket`; and
   - the existing `dbus-org.freedesktop.network1.service` alias;
5. enable only `pod3-emmc-hardware-capture.service`;
6. prove all installed hashes, masks, wants state, unchanged fstab, exact clone
   identity, mounts, and block read-only state; and
7. return partition A and the whole card to kernel read-only.

It does not alter factory-reset masking, fstab, the existing backup payload
files, serial-getty configuration, clone partition geometry, p2, p3, p4,
backup artifacts, Wi-Fi credentials, owner keys, or eMMC.

## Exact Identity Gates

The installer fails closed on:

- whole-disk byte size and DOS disk ID;
- exactly four partitions;
- each partition's number, start sector, sector count, byte size, ext4 type,
  label, UUID, and PARTUUID;
- exactly one attached `A`/`B`/`cage` triad and exactly one `POD3STAGE`;
- p1, p3, and p4 mounted at their named paths with `ro,norecovery`;
- p2 unmounted;
- p1 ext4 superblock state exactly `clean` before and after the write window;
- whole disk and p1-p4 all at kernel `RO=1`;
- the clone sentinel's token, size, UUIDs, and purpose;
- p4 marker fields and minimum free space;
- no unfinished Stage A output;
- exact safe fstab hash and exact
  `/dev/mmcblk2p3 /cage ext4 noauto,ro,noload 0 0` entry;
- factory-reset still masked with no wants link;
- exact current completed-backup runtime and unit hashes;
- exactly one completed-backup enablement link before installation, no other
  symlink or textual dependency on it, and exactly one Stage A enablement link
  afterward;
- exact stock hashes for every canonical service that will be masked;
- exact source hashes for all three Stage A payload files; and
- a clean Stage A systemd graph in a disposable copy of the real recovery
  unit graph.

It recognizes only two coherent states:

- `unprepared`: Stage A absent, completed backup enabled, canonical overrides
  absent, and the stock networkd D-Bus alias intact; or
- `prepared`: exact Stage A hashes and enablement, completed backup disabled,
  all masks exact.

Any mixed state stops for review.

## Clone Write Window

A disposable loop-device test corrected an initial assumption:

```text
parent disk RO=1, partition RO=1
blockdev --setrw partition
result: parent RO=1, partition still RO=1; writable mount refused
```

Linux does not let a child partition override a read-only parent disk. The
execute design therefore has an explicit, bounded whole-disk BLKROSET window:

1. set the exact clone whole disk kernel-writable;
2. immediately set and verify p2, p3, and p4 kernel read-only;
3. set and verify only p1 kernel-writable;
4. remount only the already-validated p1 mount read-write;
5. perform only the bounded filesystem operations above;
6. sync and remount p1 `ro,noload`;
7. set p1 and then the whole disk kernel read-only; and
8. rerun the complete read-only validation.

The same shape was verified on a disposable loop device:

```text
before: disk_ro=1 part_ro=1
window: disk_ro=0 part_ro=0
after:  disk_ro=1 part_ro=1, intended filesystem marker present
```

The whole-disk flag is therefore temporarily writable, which deliberately
trades away the earlier structural guarantee at that layer. The compensating
boundary is narrow and test-enforced:

- there are exactly two `blockdev --setrw` calls, for `$TARGET` and `$P1`;
- p2/p3/p4 are relocked before p1 is exposed;
- there is exactly one rw mount, `remount,rw "$MOUNT_A"`;
- there is no `dd ... of=`, `mkfs`, `wipefs`, `blkdiscard`, partition-table
  mutation, or other raw-device write;
- all destination paths are beneath the validated p1 mount; and
- the EXIT finalizer remounts p1 read-only and relocks p1 and the whole disk,
  forcing a nonzero result if cleanup cannot be proved.

The cleanup flags are armed before each write-enabling/remount command so a
failure immediately after a successful command still takes the cleanup path.

## Recovery Network Masks

Masking only `systemd-networkd.service` is insufficient for this image. The
existing D-Bus alias:

```text
/etc/systemd/system/dbus-org.freedesktop.network1.service
  -> /lib/systemd/system/systemd-networkd.service
```

can still resolve as an alias in an offline systemd graph. The installer
therefore preserves that symlink, replaces it with `/dev/null` for Stage A,
and records the exact restore target. `wpa_supplicant.service` is also masked
even though it is not currently enabled, because its D-Bus service file can
request it by canonical unit name.

This is recovery-SD-only privacy containment. It does not change either stock
eMMC slot.

## Rollback Evidence

Before changing enablement, execute mode creates a unique p1 audit directory
containing:

```text
manifest.before.txt
ROLLBACK-NOT-EXECUTABLE.txt
pod3-recovery-backup.service.wants.before
pod3-recovery-backup.service.before
pod3-recovery-backup.sh.before
fstab.before
dbus-org.freedesktop.network1.service.before
```

After exact content verification it adds:

```text
manifest.after.txt
CONTENT_VERIFIED_BEFORE_RELOCK
```

The marker deliberately claims only content verification before the final
remount/relock. It does not claim that cleanup succeeded; authoritative
success still requires a zero installer exit and a second read-only dry run.
The rollback note is intentionally not executable. A partial or failed
installer run is a hard stop; it is not permission to boot or improvise a
rollback.

## Reproduced Dry Run

The exact command used was:

```bash
sudo scripts/prepare_emmc_hardware_capture.sh \
  --target /dev/sdc \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --stage-mount /mnt/podStage \
  --sentinel-token 20260701T084019Z_2a1b2995
```

`/dev/sdc` is only the current enumeration, never a durable identity.

The dry run passed:

- capture runtime safety tests;
- six EXT_CSD helper tests;
- recovery systemd-graph verification;
- exact clone, sentinel, fstab, payload, p4, mount, and RO gates; and
- coherent `unprepared` state detection.

The final live checks remained:

```text
/dev/sdc and p1-p4: RO=1
p1: /mnt/podA     ro,norecovery
p2: unmounted
p3: /mnt/podCage  ro,norecovery
p4: /mnt/podStage ro,norecovery
```

## Review Questions

1. Are the exact disk, partition, sentinel, mount, fstab, source-hash, and
   current-state gates sufficient to exclude the original card or another
   disk?
2. Is the whole-disk BLKROSET window unavoidable and acceptably bounded by
   locking p2-p4, exposing only the validated p1 filesystem, and forbidding
   raw-device write primitives?
3. Does every success and failure path remount p1 read-only and restore both
   p1 and whole-disk RO flags, with an observable nonzero failure if not?
4. Can a partial write be misclassified as either coherent `unprepared` or
   coherent `prepared`?
5. Are the five canonical masks plus the networkd D-Bus alias sufficient to
   keep recovery Wi-Fi, network configuration, and SSH unavailable on success
   and ordinary service failure paths?
6. Is removing only the completed backup wants link sufficient to prevent
   its second execution while preserving its payload and audit history?
7. Are the rollback artifacts complete enough for a separately reviewed
   pre-boot rollback?
8. Can any installer path change fstab, p2/p3/p4, the partition table, backup
   artifacts, credentials, or eMMC?
9. Do the source pins and disposable recovery-graph verification bind the
   installed service to the independently reviewed Stage A payload?

## Hard Stop

Do not run `--execute` until:

1. this installer, its test, the Stage A runtime/helper/unit, and the two
   Stage A design notes pass independent review;
2. any required correction is committed, pushed, and rechecked;
3. the real-device dry run is repeated from that exact source state; and
4. the owner separately authorizes the clone write.

Pod power remains a later and separate authorization after installed-state
verification and a physical runbook.
