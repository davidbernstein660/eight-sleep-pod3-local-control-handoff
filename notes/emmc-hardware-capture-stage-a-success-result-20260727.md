# Stage A eMMC Hardware-Region Capture Success — 2026-07-27

## Outcome

**PASS on complete local verification and independent result review.**

The separately authorized corrected Stage A recovery run:

- selected the exact 15.6 GB non-removable eMMC user device;
- kept the user device, p1-p3, boot0, and boot1 kernel read-only before and
  after capture;
- kept both boot-region `force_ro` attributes equal to `1`;
- read EXT_CSD with the fixed CMD8/`write_flag=0` helper;
- captured and independently reread boot0 and boot1;
- matched every saved artifact to its source reread;
- wrote only the small evidence set to clone p4;
- preserved the exact historical failed run;
- cleanly synced and unmounted p4; and
- requested a controlled poweroff.

No eMMC filesystem was mounted. No eMMC, boot-region, RPMB, MCU, network, or
thermal-control write occurred.

## Authorization and Physical Record

The owner gave the exact authorization:

```text
i auth
```

This followed an explicit scope statement for one Stage A recovery-button Pod
boot, read-only access to eMMC/EXT_CSD/boot0/boot1, and small status/evidence
writes only to clone p4.

Physical sequence:

- the original SD remained separate;
- the corrected modified clone was securely inserted;
- J10/CP2102N and Pod USB devices were disconnected;
- hydraulic containment was ready;
- the Pod began fully unpowered;
- the rear factory-reset button was held before applying power and released
  at 10 seconds;
- all control-board LEDs went dark at approximately 24 seconds;
- the PSU LED remained on until upstream power was disconnected after the
  two-minute observation point; and
- no sound, pump or water movement, heat, smell, smoke, or leak occurred.

Poweroff timing alone was not treated as success evidence.

## Returned-Clone Gate

The returned clone was identified as the exact 63,864,569,856-byte modified
card with the pinned A/B/cage/p4 UUIDs. Before mounting, the whole card and
p1-p4 were all set and verified kernel read-only.

Only p1 and p4 were mounted:

```text
/dev/sdc1 /mnt/podA     ext4 ro,relatime,norecovery
/dev/sdc4 /mnt/podStage ext4 ro,relatime,norecovery
```

p2 and p3 remained unmounted.

Exactly two Stage A directories exist:

```text
eight-pod3-hardware-region-capture/
  20210324T102521Z-118d9cc2/  historical STATUS_FAILED
  20210324T102521Z-baf9a577/  new STATUS_SUCCESS
```

This satisfies the independently reviewed two-directory rule. The equal RTC
timestamp prefix was expected and demonstrates why the full random-nonce
suffix and status contents—not timestamp ordering—are authoritative.

The historical failed run remains byte-identical at all four pinned hashes.

## New Run Status

The new directory contains exactly 25 regular files, no subdirectories or
non-regular entries, and:

```text
STATUS_SUCCESS       present
CAPTURE_COMPLETE     present
STATUS_IN_PROGRESS   absent
STATUS_FAILED        absent
```

`STATUS_SUCCESS` records:

```text
status=success
exit_code=0
stage_partition=/dev/mmcblk1p4
stage_disk=/dev/mmcblk1
emmc=/dev/mmcblk2
boot0=/dev/mmcblk2boot0
boot1=/dev/mmcblk2boot1
```

The runtime log records all intended operations between RTC times
`10:25:21Z` and `10:25:25Z`, ending with:

```text
hardware-region capture and source reread hashes complete
```

## Read-Only Evidence

Before capture:

```text
/dev/mmcblk2      read_only=1
/dev/mmcblk2p1    read_only=1
/dev/mmcblk2p2    read_only=1
/dev/mmcblk2p3    read_only=1
/dev/mmcblk2boot0 read_only=1
/dev/mmcblk2boot1 read_only=1
```

After capture, all six remained `read_only=1`, and:

```text
/dev/mmcblk2boot0 force_ro=1
/dev/mmcblk2boot1 force_ro=1
```

Both saved `findmnt` and `mount` inventories contain no `mmcblk2` entry.
Saved dmesg contains only normal eMMC enumeration for mmc2/mmcblk2 and no
eMMC I/O, timeout, or filesystem-mount error.

The best-effort `lsblk.txt` inventory contains:

```text
lsblk: unknown column: MOUNTPOINTS
```

This is non-blocking. The recovery image's old `lsblk` lacks that display
column, while target selection, exact geometry, sysfs parent identity,
`force_ro`, kernel-RO state, `/proc/partitions`, `/dev/mmc*`, `blkid`,
`findmnt`, and `mount` evidence all completed independently. The capture
runtime deliberately treats inventory-display commands as best effort.

## EXT_CSD Result

Raw EXT_CSD:

```text
bytes:   512
SHA-256: 55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13
```

The saved hash and independent source-reread hash are identical.

`ext_csd.bin` is intentionally root-owned mode `0600`. Its portable checksum
therefore reports `FAILED open or read` when run as an ordinary user and
passes when run with privilege. That behavior is a permission boundary, not
an integrity failure.

The decoded values were independently checked against the raw byte offsets:

```text
EXT_CSD revision:             8
eMMC specification:           5.1
PARTITION_CONFIG:              0x00
boot acknowledgement:         0
boot partition enabled:       none
partition access:             user area
BOOT_CONFIG_PROT:              0x00
BOOT_BUS_CONDITIONS:           0x00
BOOT_SIZE_MULT:                32
boot-region bytes each:        4194304
RPMB_SIZE_MULT:                32
RPMB bytes:                    4194304
SEC_COUNT:                     30535680
user-area bytes:               15634268160
```

`PARTITION_CONFIG=0x00` establishes that neither boot0 nor boot1 is enabled
as the hardware boot partition at capture time.

## Boot0 and Boot1 Result

Each saved region is exactly 4,194,304 bytes:

```text
boot0 SHA-256:
bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8

boot1 SHA-256:
bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8
```

For each region:

- the checksum file passes;
- the saved hash equals the independent source-reread hash;
- boot0 and boot1 compare byte-identically; and
- a full 4 MiB comparison against `/dev/zero` passes.

Both hardware boot regions are therefore entirely zero. They contain no
bootloader or saved environment.

Together with `PARTITION_CONFIG=0x00`, successful ordinary eMMC boot history,
and the U-Boot/SPL container already verified at the start of the captured
user area, this establishes that the normal boot material for this unit is in
the user area—not boot0 or boot1.

## Core Artifact Hashes

```text
5cfc82a5189387b66235dacb25a49fe542ce23030cbaa8546e099e0b83fb1c16  CAPTURE_COMPLETE
ba671d4aa20a3d3ab0d53e54b78c53a1a88d7bf5a9a8e0d915442894a63bfa7f  STATUS_SUCCESS
ca554720b1a1747bd94c9abf7025b4d985feeed01840c455e0036c3a106a014a  run.log
55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13  ext_csd.bin
499b8329c83822846ff5398146db24df44b176bf7fe149406c5f1860955d087d  ext_csd-summary.txt
f0f708201413bfcd34fd90d2d2ee121798f93eb0f0be621e42c1394b193502bb  ext_csd-source-reread.txt
bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8  boot0.bin
38acb5e18e7d495576f01e31db8c481486c4b7ccf66a019f35fe5af826236882  boot0-source-reread.txt
bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8  boot1.bin
e4efb38f453de578b9479b977a7dfa88a3a348c32f878495fa7d3e0b69b4c9c3  boot1-source-reread.txt
30ef769ccc8f221dbddefe034aec794fb5e97269711453c04160004123d5af3b  emmc-kernel-readonly.txt
b02e4106009443a83e7382931761d81e9e67932ffe75f3ad54f8c5d947bb3e1d  emmc-kernel-readonly-after.txt
d6f36b6bd3a225fba58b6d52c4ab37a8f4ded6b26f02f37af5eebc9ea4941227  emmc-hardware-regions.txt
3bda19c180b428c4f3dd951c92f83e5a200a4f31233db0efda9dba333aed7f33  dmesg.txt
```

The raw files and potentially identifying inventories remain only on private
media and are not committed.

## Clone and Existing-Backup Post-Checks

After the run:

- clone sector 0 remains
  `43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02`;
- the clone's 4 KiB environment at `0x400000` remains
  `bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d`;
- the installed runtime, helper, unit, fstab, masks, and wants links retain
  their reviewed identities;
- p1 and p4 both report a clean ext4 filesystem state; and
- the pre-existing compressed user-area image and cage archive still pass
  both portable SHA-256 files and both `gzip -t` checks.

## Coverage Conclusion

For this exact eMMC in its captured configuration:

- the full user area is backed up and independently copied;
- the normal boot container is in that user area;
- boot0 and boot1 are captured, independently reread, and entirely zero;
- neither hardware boot region is enabled;
- a same-device user-area restore should not need to clear `force_ro` or
  write boot0/boot1; and
- RPMB remains an authenticated region outside ordinary imaging.

This substantially closes the bootability uncertainty for a same-device
restore. It does **not** claim that a replacement eMMC can be provisioned from
these artifacts alone, that RPMB has been cloned, or that a restore payload
has been implemented or tested.

This conclusion is device-state-specific. It rests on the captured
`PARTITION_CONFIG=0x00` and all-zero boot0/boot1 contents. After any vendor
update or other operation capable of changing eMMC boot configuration, repeat
the read-only EXT_CSD and boot-region checks before relying on a
user-area-only restore.

## Custody and Current Gate

Independent review passed with no blocking correction; see
`notes/claude-review-b3d67a7-disposition-20260727.md`.

After separate authorization, the exact 25-file/8,427,457-byte successful
directory was copied to `POD3BACKUP`. The complete trees, portable checksums,
status markers, ownership, and mode `0600` all passed after a clean unmount,
read-only filesystem check, and read-only remount. Both devices are again
kernel read-only. See
`notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`.

Stage A is closed. Resume source-only design and testing of the access-repair
and equivalent A/B access-only hardening payload. Require independent review
when that concrete payload and runbook are ready.

No normal Pod boot, eMMC write, network admission, or thermal actuation is
authorized by this result.

## Resolved Review Questions

1. Does the exact two-directory/status evidence establish a successful retry
   without relying on RTC ordering?
2. Do the saved checksums, source rereads, raw EXT_CSD cross-check, and
   before/after RO evidence close Stage A?
3. Does `PARTITION_CONFIG=0x00` plus two all-zero boot regions and the known
   user-area boot container justify the same-device restore conclusion?
4. Is the `lsblk.txt` display-column error correctly treated as a
   non-blocking best-effort inventory limitation?
5. Is any further read-only verification needed before proceeding to raw
   second-copy custody and access-payload design?

Independent disposition: yes to questions 1–4; no further Stage A
verification was required for question 5. The second-copy custody step is now
also complete.
