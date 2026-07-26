# On-Card eMMC Backup Result

## Disposition

**PASS, pending independent review of this recorded evidence.**

The attended recovery-button boot completed successfully. The modified clone's
partition 4 contains one complete compressed image of the stock internal eMMC,
one compressed archive of the eMMC cage partition, persistent success and
device-selection evidence, and matching checksum files.

The laptop-side verification in this note was read-only. The stock image was
not mounted, modified, copied into Git, or opened for credential/provisioning
inspection.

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

The unchanged `0x400000` hash means the already-established recovery-SD
U-Boot environment did not change again during this idempotent button boot.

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

The saved mount inventories contain no `/dev/mmcblk2` or `/cage` mount. The
target p4 was the only persistent backup mount.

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

Socket contents cannot be archived as ordinary files; these warnings do not
indicate missing persistent data or backup failure.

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

## Boot and Error Evidence

The captured machine identity is:

```text
Variscite VAR-SOM-MX8M-MINI on EightSleep New-Rat 0.8
```

The recovery boot command line is:

```text
console=ttymxc3,115200 root=/dev/mmcblk1p1 rootwait rw cma=640M@1376M
```

This records the recovery boot's configured console. It does not assign that
console to J10 or prove the normal eMMC boot uses an identical environment.

A targeted scan of the persistent `dmesg.txt` and `run.log` found no MMC
error, timeout, I/O error, block I/O error, or ext4 filesystem error. The log
ends with both:

```text
backup complete; verify hashes before mounting eMMC read-write
backup payload and hashes complete
```

## Safety Boundary and Next Gate

The controlled Linux backup path:

- prevented the recovery fstab from fscking or mounting eMMC cage;
- selected the unique non-removable 15.6 GB A/B/cage device;
- applied kernel read-only flags before imaging;
- read the whole eMMC with `dd if=`;
- mounted cage only `ro,noload` for its archive; and
- contains no eMMC write command.

This is strong evidence that the recovery Linux path did not modify eMMC. It
does not retroactively place a kernel lock around pre-Linux ROM/U-Boot code,
so the image remains the earliest controlled stock backup after the recovery
button path, as previously documented.

Do not commit the image, cage archive, run directory, Wi-Fi material, SSH
keys, provisioning state, or other stock contents. Keep p4 read-only.

Next:

1. obtain independent review of this post-boot evidence;
2. preserve p4 as the current primary copy until a verified second copy is
   made to a more reliable external device;
3. inspect the stock image read-only to choose the least invasive owner-access
   path; and
4. do not mount or modify live eMMC, boot the Pod normally, install owner SSH,
   configure Wi-Fi, or begin Home Assistant work until that path is separately
   reviewed and authorized.
