# Pod 3 Backup-Only Recovery Boot — Physical Runbook

## Disposition

**Historical procedure; do not repeat unchanged.** The first attempt proved
that the active DTB disables both USB controllers, so the external thumb drive
cannot enumerate. See `notes/first-recovery-boot-result-20260726.md`.
The current on-card replacement, including revised timing and media handling,
is in `notes/oncard-backup-partition-procedure-review-20260726.md`.

The clone refresh and offline post-write verification passed. This runbook
incorporates the independent review plus two conservative corrections:

- USB-drive activity is supporting evidence only. Quiet activity cannot
  distinguish a missed SD boot from highly compressible input producing very
  little output.
- The Linux backup payload has no eMMC media-write path, but the pre-Linux
  U-Boot `saveenv` destination remains an evidence question until the clone's
  raw environment sector is re-hashed after the boot.

The baseline backup target currently has no
`eight-pod3-backup/` directory. A valid attempt should create that parent and
exactly one new run directory.

## Hard gates before power

- Pod power disconnected and every LED dark.
- Original Eight Sleep SD stored separately and not on the work surface.
- Prepared clone positively identified by
  `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- `POD3BACKUP` positively identified by label, UUID
  `426feb3a-3556-4579-875c-9604ca35f604`, and marker
  `POD3_BACKUP_TARGET_OK`.
- Clone and `POD3BACKUP` cleanly unmounted from the laptop.
- TC2050/Schmalz/CP2102N fixture completely removed.
- Bed/cover unoccupied.
- Hydraulic state explicitly checked:
  - if fully assembled, reservoir level is normal; or
  - if open on the bench, hoses/ports are closed or secured so no water can
    move into an open path.
- Upstream power disconnect within reach.
- No unattended run.

The recovery partition does not run the normal thermal-control daemons.
Frozen is expected to idle pumps and valves safely, but the hydraulic check
above is still required. The partition also retains an open-network Wi-Fi
profile. The backup unit runs before networking, so this is not part of the
successful backup path; a brief association window is possible after an early
failure while poweroff is being requested.

## Exact button

Use the **smaller rear button next to the power connector**. This is the
published Pod 3 SD/factory-recovery control.

Do not substitute any exposed board switch labeled `SD`/`SW4`, `RST`, or
`BOOT`. No fine-probe continuity check is required merely to begin this run.

## Setup

1. With Pod power disconnected, insert the prepared clone into the control
   board's SD slot.
2. Push it until fully seated and latched. The earlier clicking/no-boot event
   was caused by incomplete seating.
3. Connect `POD3BACKUP` to the Pod's USB host port.
4. Position the USB drive so any activity indicator is visible.
5. Start a timer at power application and record notable LED or drive activity
   without treating either as proof of success.

## Recovery boot

1. Confirm Pod power remains disconnected and all LEDs are dark.
2. Press and hold the smaller rear button next to the power connector.
3. While continuing to hold it, apply Pod power.
4. Continue holding for 10 seconds after power application, then release.
   Twenty seconds is the absolute maximum. If the board powers down while the
   button is held, release it immediately.
5. Do not touch the Pod, SD card, USB drive, or cables while the run is active.

U-Boot samples the rear input early. Holding it before power and for 10 seconds
covers that sample while limiting exposure to uncharacterized long-press
behavior. The modified recovery image masks the stock userspace factory-reset
service. Do not depend on seeing the stock green factory-reset indication
before releasing; the modified path may not reproduce that stock userspace
behavior.

## Observation and shutdown

For the on-card replacement, expected duration is approximately 25–70 minutes.
The source is an observed 14.6 GiB and the destination is microSD;
single-threaded compression, integrity tests, and media speed determine the
actual duration.

- Automatic poweroff/all LEDs dark means the script reached its finalizer. It
  does **not** distinguish success from a handled failure; persistent status
  and logs decide that.
- Automatic poweroff in under roughly two minutes most likely means an early,
  safely handled failure. Return the USB drive to the laptop for evidence.
- USB activity supports that recovery work is occurring, but silence does not
  prove a missed boot, completion, or clean unmount.
- Do not cut power at five minutes merely because the USB indicator is quiet.
- If nothing has visibly changed by approximately 40 minutes, report the
  elapsed time and Pod LED state, but do not intervene solely for that reason.
- If the Pod has not automatically powered off by 120 minutes, report the
  elapsed time, Pod LED state, and USB-drive activity before intervening.
  If the drive is active, do not unplug it merely because the timer expired.
- At any time, a real physical-safety condition—unexpected heat, smell, smoke,
  liquid movement/leak, or electrical fault—overrides data preservation:
  remove upstream power.

After automatic poweroff, wait until every Pod LED is dark. Then disconnect
`POD3BACKUP` and remove the clone. Do not perform a later normal Pod boot with
the clone inserted.

## Laptop verification

Reconnect `POD3BACKUP` and the clone to the laptop and re-identify both by
size, label, UUID, and sentinel. Do not trust remembered `/dev/sdX` names.
Mount them read-only first.

Require:

1. exactly one new run directory under
   `POD3BACKUP/eight-pod3-backup/`;
2. `STATUS_SUCCESS`;
3. no `STATUS_IN_PROGRESS` or `STATUS_FAILED`;
4. a 14.6 GiB non-removable selected eMMC source, not the
   approximately 64 GB recovery SD;
5. kernel read-only evidence for the selected eMMC disk and all three
   partitions;
6. both basename-only SHA-256 checks passing; and
7. `gzip -t` passing for both the raw eMMC image and cage archive.

Review at least:

- `run.log`
- `device-selection.txt`
- `emmc-kernel-readonly.txt`
- `capacity-precheck.txt`
- `proc-cmdline.txt`
- `soc-machine.txt`
- `fw_printenv-recovery-config.txt`
- `dmesg.txt`

Re-hash exactly 4096 bytes of the clone at byte offset `0x400000`:

```bash
sudo dd if=/dev/sdY bs=4096 skip=1024 count=1 status=none | sha256sum
```

Compare with the pre-boot value:

```text
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
```

Any other range gives a non-comparable hash. A changed value is evidence that
the recovery boot wrote the clone's raw U-Boot environment sector. If it is
unchanged, inspect the corresponding range and environment evidence in the
eMMC image before assigning the `saveenv` destination.

Do not mount eMMC read-write or run any write-capable block, filesystem, or
U-Boot environment tool until all backup evidence has passed review.
