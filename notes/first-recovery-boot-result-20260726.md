# First Backup-Only Recovery Boot Result — 2026-07-26

## Disposition

The first physical recovery boot **failed safely before backup-target mount**.
No eMMC image was created. The Pod is not bricked.

The modified recovery SD booted successfully, the reviewed backup service
started, found no block device labeled `POD3BACKUP`, and requested a clean
poweroff. Persistent journal evidence proves that factory reset did not run
and eMMC was only enumerated, not mounted, during this attempt.

Do not repeat the same USB-thumb-drive procedure. The active device tree
disables both i.MX8 USB controller nodes, so adding a delay alone cannot make
the current external USB target appear.

## Physical observations

- Original SD remained separately stored and labeled.
- Verified modified clone and `POD3BACKUP` were inserted before power.
- Smaller rear factory-reset/recovery button was held through power-on for
  approximately 10 seconds.
- Two control-board LEDs illuminated and then went dark during the hold.
- PSU LED remained illuminated until upstream power was removed.
- No pump, water movement, heat, smell, smoke, or abnormal sound occurred.
- With no USB activity indicator, the already-halted state was not observable;
  upstream power was removed after 70 minutes.

The long wait did not interrupt work. The journal proves shutdown had already
completed approximately 6.9 seconds after kernel start.

## Exact current-boot evidence

Persistent systemd journal boot ID:

```text
eba227eb73204316ac8d86a15ba564b5
```

Key monotonic events:

```text
[1.209] internal eMMC mmcblk2 enumerated as 14.6 GiB
[1.785] recovery SD mmcblk1 enumerated
[1.870] recovery root mmcblk1p1 mounted
[5.159] pod3-recovery-backup.service starting
[5.226] backup script starting
[5.396] ERROR: expected exactly one external backup partition labeled
        POD3BACKUP, found 0
[5.453] clean poweroff requested
[6.513] systemd poweroff reached
[6.895] journal stopped
```

Kernel command line:

```text
console=ttymxc3,115200 root=/dev/mmcblk1p1 rootwait rw cma=640M@1376M
```

Current-boot `factory-reset.service` query:

```text
-- No entries --
```

The only current-boot `mmcblk2` messages are device and partition
enumeration. There is no eMMC ext4 mount, cage mount, fsck, format, discard,
installer, or backup read in this boot.

## Backup-target evidence

After returning `POD3BACKUP` to the laptop:

- UUID matched `426feb3a-3556-4579-875c-9604ca35f604`;
- kernel read-only lock was applied before mount;
- it mounted `ro,norecovery`;
- filesystem state was `clean`;
- last read-write mount and write time remained
  `2026-07-25 22:53:21 UTC`;
- mount count remained `2`; and
- no `eight-pod3-backup/` directory or partial artifact existed.

This proves the Pod never mounted the target read-write.

## U-Boot environment result

The exact 4096-byte clone range at byte offset `0x400000` changed from:

```text
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
```

to:

```text
bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d
```

Decoded post-boot values include:

```text
bootcount=1
mmcautodetect=no
mmcblk=1
mmcdev=1
mmcpart=1
```

Therefore the rear-button U-Boot `saveenv` wrote the recovery SD's raw
environment sector. The earlier destination question is closed for this unit
and boot. A no-button boot should now select SD, but the reviewed second-boot
procedure deliberately reuses the already-proven, idempotent rear-button path
instead of adding an untested boot variable.

## Root cause

The active DTB is:

```text
1db8e4cc7f7a01eeda9da236b533535b4c1d5964a27501d017122e0e078533ad  imx8mm-var-som-symphony-eight.dtb
```

It exactly matches the previously preserved/decompiled copy. Both controller
nodes are disabled:

```text
usb@32e40000 { status = "disabled"; };
usb@32e50000 { status = "disabled"; };
```

The current boot contains generic USB-PHY initialization but no USB host
controller, SCSI disk, USB-storage, or `/dev/sdX` enumeration. The backup
service behaved correctly against the devices Linux actually exposed.

This invalidates the external-USB backup architecture for the current recovery
kernel/DTB. A polling delay would not correct it.

## Replacement implementation — execution not yet authorized

The 64 GB modified clone uses an MBR/DOS partition table with three primary
partitions and has one remaining primary slot plus:

```text
46.85 GiB unpartitioned
start sector 26505216
98230272 contiguous sectors
```

The live eMMC is 14.6 GiB. A dedicated fourth ext4 partition on the recovery
clone has enough space for the raw-compressed eMMC image, cage archive,
integrity passes, logs, and reserve.

A two-phase implementation now:

1. preserve the clone's partition table, raw boot/environment gap, and current
   A/B/cage payload before changing its partition table;
2. add only primary partition 4 in the currently unallocated range;
3. format only partition 4 as ext4 with a new fixed UUID, label, and marker;
4. revise the backup script to accept only that exact partition-4 identity on
   the already-validated recovery root disk;
5. retain all eMMC candidate, unmounted, BLKROSET, exact-length image,
   checksum, gzip-test, status, sync, unmount, and poweroff gates;
6. perform a new offline dry run and independent review;
7. reuse the proven rear-button boot with the clone inserted only after that
   review; and
8. after successful shutdown, verify partition 4 read-only on the laptop and
   copy the verified artifacts to separate external storage.

Enabling unknown carrier USB wiring in the DTB is a less deterministic
alternative because host mode, VBUS control, and the physical port route have
not been established.

The exact implementation, no-write results, and current independent-review
questions are in
`notes/oncard-backup-partition-procedure-review-20260726.md`.

No partition-table, partition-4 filesystem, refreshed payload, or Pod change
for this replacement path has been made.
