# On-Card eMMC Backup Result

## Disposition

**PASS. Independent review completed successfully.**

The attended recovery-button boot completed successfully. The modified clone's
partition 4 contains one complete compressed image of the stock eMMC **user
area**, one compressed archive of the eMMC cage partition, persistent success
and device-selection evidence, and matching checksum files.

This is not yet a complete device-level eMMC backup. The separate 4 MiB
`boot0`, 4 MiB `boot1`, and authenticated RPMB hardware regions were not
captured by `dd if=/dev/mmcblk2`.

The laptop-side verification in this note was read-only. The stock image was
not mounted, modified, copied into Git, or opened for credential/provisioning
inspection.

The independent review found no blocking defect. Follow-up checks below
recalculated every size and timing claim, inspected the complete persistent
boot journal, and read only the primary superblock area from each imaged
partition.

## Physical Run

- Only the verified modified clone was installed; the original SD remained
  physically separate.
- No USB target and no J10/CP2102N fixture were attached to the Pod.
- Power was applied while the smaller rear factory-reset/recovery button was
  held; it was released after 10 seconds.
- The Pod was open and drained, residual-fluid exits were contained, and the
  run was attended.
- The backup log spans `2021-03-24T10:25:21Z` through
  `2021-03-24T10:39:16Z`, or approximately 13 minutes 55 seconds. The 2021
  date is the recovery environment's unset/incorrect real-time clock, not the
  actual run date.
- Four visible control-board indicators went dark together at approximately
  `T+15m`, while the PSU indicator remained on.
- After the control-board indicators remained dark for approximately five
  minutes, upstream power was disconnected. No sound, pump or water movement,
  abnormal heat, smell, smoke, or other physical anomaly was observed.

The persistent evidence, not the LEDs, establishes success. The close timing
between the final log entry and the all-dark control-board transition makes
that transition a useful observation for this exact image and board, but not
a general standalone success test.

## Media Identity and Read-Only State

The returned clone re-enumerated as the unique exact-size device:

```text
whole disk bytes: 63864569856
p1 label/UUID:    A / 83f23f83-4434-403f-9c23-978a11d92701
p2 label/UUID:    B / 87346857-ec71-4c82-a76a-f006435fda24
p3 label/UUID:    cage / ef342582-9025-463a-ad78-65f588bbbf65
p4 label/UUID:    POD3STAGE / 400554cb-10ab-446c-9100-cfcf327df0d9
p4 PARTUUID:      51a45943-04
```

The whole disk and p1-p4 all reported kernel read-only. Partition 3 and
partition 4 were mounted on the laptop with `ro,norecovery`; p1 and p2 were
not mounted. A read-only `e2fsck -fn` of p4 passed all five passes:

```text
POD3STAGE: 45/3072000 files, 422954/12278784 blocks
```

The clone sentinel, p4 target marker, saved post-p4 sector 0, and saved
partition table all verified. The current clone sector hashes are unchanged
from the pre-run verified state:

```text
bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d  4096 bytes at 0x400000
43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02  sector 0
```

The unchanged `0x400000` hash means the recovery-SD U-Boot environment had no
net content change during this boot. That is consistent with the button branch
setting the already-saved `mmcdev/mmcblk=1` values and saving identical
content. A content hash alone cannot distinguish an identical rewrite from a
skipped physical write.

## Persistent Run Evidence

Exactly one run directory exists:

```text
eight-pod3-backup/20210324T102521Z-a80c14b8
```

It contains `STATUS_SUCCESS` and contains neither `STATUS_IN_PROGRESS` nor
`STATUS_FAILED`. The status records exit code 0 and:

```text
backup_partition=/dev/mmcblk1p4
backup_disk=/dev/mmcblk1
emmc=/dev/mmcblk2
cage_partition=/dev/mmcblk2p3
```

`device-selection.txt` independently records:

```text
root_source=/dev/mmcblk1p1
backup_partition=/dev/mmcblk1p4
backup_disk=/dev/mmcblk1
selected_emmc=/dev/mmcblk2
selected_cage_partition=/dev/mmcblk2p3
selected_emmc_removable=0
```

The runtime applied and retained the kernel read-only flag on the selected
eMMC disk and all three of its partitions:

```text
/dev/mmcblk2 read_only=1
/dev/mmcblk2p1 read_only=1
/dev/mmcblk2p2 read_only=1
/dev/mmcblk2p3 read_only=1
```

The saved mount inventories contain no `/dev/mmcblk2` or `/cage` mount because
they were captured immediately after the read-only lock and before imaging.
They prove the pre-image snapshot state, not the entire later boot. The
complete persistent journal is addressed below.

The saved `lsblk.txt` contains only:

```text
lsblk: unknown column: MOUNTPOINTS
```

This is a non-blocking diagnostic compatibility defect in the old recovery
image. Selection, parentage, size, removability, cage identity, and read-only
state were captured by the script's separate fail-closed checks and evidence
files.

## Artifact Verification

Artifacts:

```text
587616174 bytes  emmc-stock-20210324T102521Z.img.gz
 31736657 bytes  emmc-cage-20210324T102521Z.tar.gz
```

The p4 allocation report is also internally consistent:

```text
12278784 total blocks * 4096 bytes = 50293899264 bytes
  422954 used blocks  * 4096 bytes =  1732419584 bytes
artifact bytes                         =   619352831 bytes
3072000 inodes * 256 bytes             =   786432000 bytes
remaining ext4 metadata allowance      =   326634753 bytes
```

The remaining allocation is consistent with the journal, bitmaps, group
descriptors, and other ext4 metadata; it is not evidence of an unrecorded
large backup artifact.

The portable checksum files pass:

```text
6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783  emmc-stock-20210324T102521Z.img.gz
8e1932cf6a3f3bc6528d7e5e7a22b08a6439cb9626a98cd48723b2b672e42a8e  emmc-cage-20210324T102521Z.tar.gz
```

Independent `gzip -t` checks pass for both files. A complete laptop-side
stream decompression of the stock image produced exactly:

```text
15634268160 bytes
```

That exactly equals both the runtime-selected eMMC size and the `dd` byte
count in `run.log`. The runtime `dd` completed:

```text
3727+1 records in
3727+1 records out
15634268160 bytes copied
```

The record arithmetic also reconciles exactly:

```text
3727 * 4 MiB                         = 15632171008 bytes
partial final input record          =     2097152 bytes
exact total                         = 15634268160 bytes
hypothetical padded 3728 * 4 MiB    = 15636365312 bytes
```

The runtime used `iflag=fullblock` and did not use `conv=sync`; the exact
2 MiB final record was therefore not padded. The gzip container is
approximately 3.7585% of the raw image size. That low ratio is plausible for
an A/B image with large unused or zero-filled regions, but it does not by
itself quantify exactly how much meaningful data exists.

The same complete decompression has raw-device SHA-256:

```text
34538fa7351760729967dee2575fecd779faba0560269b033b630a43d8c7d00d
```

This is a fingerprint of the uncompressed eMMC bytes, not of the gzip
container.

The cage archive lists successfully and contains 130 entries. The only tar
warnings in `run.log` are two Unix-domain sockets being ignored:

```text
./deviceinfo/dac.sock
./deviceinfo/capybara-dac
```

Unix-domain sockets are runtime endpoints rather than persistent file
contents and are recreated when their owning daemons bind them. More
decisively, the raw block image includes their filesystem inodes regardless;
the cage tar is a convenience copy. These warnings do not make the backup
incomplete.

## Raw Image Header Check

Only the first 512 decompressed bytes were decoded; the stock filesystems were
not mounted. The image has a valid `55aa` MBR signature and this internally
consistent layout:

```text
p1 type 0x83  start 16384     sectors 14235648  end 14252032
p2 type 0x83  start 14252032  sectors 14235648  end 28487680
p3 type 0x83  start 28487680  sectors 2048000   end 30535680
p4 empty
```

Partition 3 ends at sector `30535680`; multiplied by 512, that is exactly
`15634268160` bytes. The partition table therefore reaches the exact end of
the captured device without truncation.

This proves exact length and internal layout consistency. It is not a second
end-to-end comparison against a fresh read of the source eMMC; obtaining that
would require another Pod boot. Fidelity rests on the clean `dd`, absence of
MMC/I/O errors, exact length, gzip and portable-hash verification, raw hash,
and internally consistent partition layout. Preserve
`34538fa7351760729967dee2575fecd779faba0560269b033b630a43d8c7d00d`
as the reference for any future independent source read.

## Hardware Boot-Partition Coverage Boundary

The successful run's saved kernel evidence enumerates:

```text
mmcblk2:      AJTD4R user area, 14.6 GiB
mmcblk2boot0: AJTD4R hardware boot partition 0, 4.00 MiB
mmcblk2boot1: AJTD4R hardware boot partition 1, 4.00 MiB
mmcblk2rpmb:  AJTD4R authenticated RPMB region, 4.00 MiB
```

The runtime selected `/dev/mmcblk2` and executed `dd if="$EMMC"`. That captures
the complete user area only. The hardware boot partitions are separate block
devices, and RPMB is exposed through authenticated semantics rather than as
ordinary user-area bytes. The saved `/proc/partitions` inventory also omitted
them. Therefore all earlier “whole eMMC” wording must be read as “whole eMMC
user area.”

An independent read-only extraction of the captured user area's first 8 MiB
found the expected U-Boot and SPL build strings. Non-zero-byte counts by MiB
were:

```text
MiB 0: 710456
MiB 1:  82919
MiB 2 through MiB 7: 0 each
```

This proves that bootloader material exists in the captured user area and that
the remainder of its 8 MiB pre-partition gap is zero. It does **not** prove
which eMMC boot region the SoC selects at reset. The eMMC EXT_CSD boot
partition configuration and `boot0`/`boot1` contents have not been captured,
so a user-area restore must not yet be described as guaranteed bootable.

Before any future eMMC write, a separately reviewed read-only recovery run
should:

1. record the relevant EXT_CSD boot-selection fields if a verified read-only
   tool is available;
2. record `size`, `ro`, and `force_ro` state for `boot0` and `boot1`;
3. keep both boot devices forced read-only and dump their exact 4 MiB contents;
4. hash and copy those 8 MiB of evidence to both backup devices; and
5. record RPMB as an authenticated region that conventional `dd` cannot
   preserve.

## Boot and Error Evidence

The captured machine identity is:

```text
Variscite VAR-SOM-MX8M-MINI on EightSleep New-Rat 0.8
```

The recovery boot command line is:

```text
console=ttymxc3,115200 root=/dev/mmcblk1p1 rootwait rw cma=640M@1376M
```

There is no `quiet`, `silent`, or `console=null` token. This establishes that
the recovery Linux boot configured `ttymxc3` as a 115200-baud console. It does
not assign that logical UART to J10, establish U-Boot's physical console
output, or prove the normal eMMC boot uses identical boot arguments. The
corrected J10 sweep occurred during an ordinary no-button boot before this
recovery boot, so the two observations must not be described as the same boot.

The saved `dmesg.txt` was captured before the raw image and is therefore an
early-boot snapshot. A later read-only inspection of the recovery SD's
persistent systemd journal identified the complete successful boot as:

```text
a24062b0469c46388cf3ebf8247a445b
```

The complete journal establishes this sequence:

```text
T+1.185s   eMMC mmcblk2 enumerated
T+1.205s   mmcblk2 p1/p2/p3 partition scan completed
T+5.066s   backup script started
T+5.752s   clone p4 backup target mounted
T+6.761s   eMMC selected after unmounted check and read-only lock
T+672.252s raw dd completed: 15634268160 bytes in 665.482s, 23.5 MB/s
T+812.412s mmcblk2p3 mounted without journal, option noload
T+838.279s temporary cage mount unmounted
T+840.369s backup declared complete
T+842.129s backup service succeeded
```

Before the read-only lock and raw image, the full journal contains only eMMC
enumeration and partition discovery. It contains no eMMC ext4 mount or fsck.
The sole eMMC mount occurs much later, after the authoritative raw image, and
the kernel explicitly reports `mounted filesystem without journal. Opts:
noload`. The disk and p3 already had verified kernel read-only flags.

The pre-lock conclusion rests on kernel records in the complete persistent
systemd journal. The saved `dmesg.txt` is only an early snapshot and
`run.log` begins at service start; neither file alone covers the full
kernel-start-to-lock interval.

A targeted scan of the complete journal, saved `dmesg.txt`, and `run.log`
found no MMC error, timeout, I/O error, block I/O error, or ext4 filesystem
error. The log ends with both:

```text
backup complete; verify hashes before mounting eMMC read-write
backup payload and hashes complete
```

The full service runtime was approximately 835 seconds, but the raw `dd`
itself took 665.482 seconds. Therefore the measured raw-read rate is
approximately 23.5 MB/s; 18.7 MB/s describes whole-service elapsed time, not
the `dd` phase.

## Superblock Header Check

Only the first 1 MiB of each imaged partition was streamed to temporary local
files. `dumpe2fs -h` read their primary superblock fields; no filesystem was
mounted. The excerpts were deleted afterward.

```text
p1: ext4, 1779456 blocks * 4096 bytes, state clean,
    last mount/write 1970-01-01, needs_recovery present
p2: ext4, 1779456 blocks * 4096 bytes, state clean,
    last mount/write 2026-03-05, no needs_recovery flag
p3: ext4, 256000 blocks * 4096 bytes, state clean,
    last mount/write 2021-03-24 10:25:20, needs_recovery present
```

Every filesystem byte size exactly matches its MBR partition size. The p3
clock value resembles the recovery environment's reset clock, but it does not
show a write by this backup run: the raw image was completed before this run's
later cage mount, and the complete journal proves there was no pre-image eMMC
mount or fsck. Repeated embedded boots can reuse the same invalid clock, so
the timestamp cannot uniquely identify a boot.

The `needs_recovery` flags are a reason to keep using `noload` or a
filesystem-aware read-only inspection tool. Do not perform a plain read-only
mount that could replay a journal.

## Safety Boundary and Next Gate

The controlled Linux backup path:

- prevented the recovery fstab from fscking or mounting eMMC cage;
- selected the unique non-removable 15.6 GB A/B/cage device;
- applied kernel read-only flags before imaging;
- read the complete eMMC user area with `dd if=`;
- mounted cage only `ro,noload` for its archive; and
- contains no eMMC write command.

This is strong evidence that the recovery Linux path did not modify eMMC. It
does not retroactively place a kernel lock around pre-Linux ROM/U-Boot code,
so the image remains the earliest controlled stock backup after the recovery
button path, as previously documented.

Do not commit the image, cage archive, run directory, Wi-Fi material, SSH
keys, provisioning state, or other stock contents. Keep p4 read-only.

The second-device custody step is complete. The entire 20-file,
`619434776`-byte compressed run was copied to `POD3BACKUP` and passed both
artifact hashes, both gzip tests, and an all-file source/destination hash
comparison before and after physical reconnect. See
`notes/sandisk-secondary-backup-copy-result-20260726.md`.

Next:

1. preserve both p4 and the secondary compressed copy read-only;
2. preserve the hardware-boot-partition gap as a named prerequisite before
   any future eMMC write;
3. inspect the stock image minimally and read-only to choose the least
   invasive owner-access path; and
4. do not mount or modify live eMMC, boot the Pod normally, install owner SSH,
   configure Wi-Fi, or begin Home Assistant work until that path is separately
   reviewed and authorized.
