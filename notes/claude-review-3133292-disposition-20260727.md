# Disposition of Claude Review for Commit 3133292

## Result

**ACCEPTED WITH CORRECTIONS. No media, Pod, or backup was modified.**

Later update: the boot-region gap identified by this review has now been
closed locally. The separately authorized Stage A capture found boot0 and
boot1 entirely zero and EXT_CSD `PARTITION_CONFIG=0x00`, with saved/source-
reread hashes and read-only protections verified. This note remains the
historical review record; see
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md` for the new
evidence.

The review correctly changed the first-owner-access posture and exposed one
real backup-coverage gap. Its conclusions were checked against the captured
run evidence, both extracted stock slots, the exact recovery script, upstream
NetworkManager 1.30 documentation, and opensleep source at commit
`29ea3f8f51d208a02b5d2691720157c7ce96c292`.

## Accepted Findings

1. Harden A and B in the same offline pass. `bootlimit=3` can otherwise place
   the Pod on an unhardened fallback after repeated failures. The slots contain
   different builds, so preserve per-slot before/after hashes and do not copy
   one slot's files blindly over the other.
2. Treat automatic subsystem firmware update as the highest-severity
   persistent-write path currently known. The filesystem holds bundled update
   payloads, not a backup of the firmware now running on Frozen or Sensor.
3. Mask `frank.service` outright for boot #1. No thermal service is needed to
   prove SSH, and hiding payload files would depend on untested binary behavior.
4. Leave eMMC p3 unmounted for boot #1. Mask `persistent-manager.service` and
   `persistent.mount`; the stock manager can reformat p3 after an fsck result
   it does not accept.
5. The verified raw image covers `/dev/mmcblk2`, which is the complete eMMC
   user area. It does not cover the separately enumerated 4 MiB `boot0`, 4 MiB
   `boot1`, or authenticated RPMB region.
6. Stock A/B have no authorized-key file. The recovery SD's three vendor keys
   do not create a vendor-key trap in the captured normal-boot slots.
7. A disabled-by-default, bounded access-repair recovery action must exist
   before the first SSH boot.

## Independent Coverage Check

The successful recovery run's `dmesg.txt` enumerates:

```text
mmcblk2       14.6 GiB user area
mmcblk2boot0   4.0 MiB hardware boot partition
mmcblk2boot1   4.0 MiB hardware boot partition
mmcblk2rpmb    4.0 MiB authenticated region
```

The runtime selected `/dev/mmcblk2` and used it as the `dd` input. The other
three regions were not selected or imaged.

The captured user area's first 8 MiB contains the expected U-Boot and SPL build
strings. MiB 0 has 710,456 non-zero bytes, MiB 1 has 82,919, and MiB 2–7 have
zero each. This proves useful bootloader material exists in the user-area
backup. It does not prove the ROM's selected eMMC boot region because the
relevant EXT_CSD configuration and hardware boot partitions are absent.

Resulting label:

```text
complete, verified eMMC user-area backup
boot0/boot1 coverage pending
RPMB conventional-image coverage unavailable
device-level restore bootability not yet proven
```

## Corrections to the Review

### NetworkManager Keyfile Location

Both stock root filesystems set:

```ini
[keyfile]
path=/persistent/system-connections/
```

NetworkManager 1.30 documents `keyfile.path` as the location where keyfiles are
read and stored. It is unsafe to assume that the default
`/etc/NetworkManager/system-connections/` directory is also read while this
override remains active.

Boot #1 must therefore change the path in each rootfs to
`/etc/NetworkManager/system-connections/` and install the intended profile
there. Merely adding a “redundant” rootfs profile without changing the path
would not establish network access.

Reference:
<https://www.networkmanager.dev/docs/api/1.30/NetworkManager.conf.html>

### Frozen/Sensor Source Conflict

Both slot-specific `machine.json` files were read independently:

```text
Sensor: /dev/ttymxc0
Frozen: /dev/ttymxc2
```

opensleep's `BACKGROUND.md` contradicts itself. Its subsystem prose says the
opposite, but its service section matches the local files. The actual manager
source also matches the local files:

```text
src/sensor/manager.rs -> /dev/ttymxc0
src/frozen/manager.rs -> /dev/ttymxc2
```

The mapping is therefore locally resolved. It does not gate the selected
`dac.sock` bridge because Frank retains UART ownership.

Reference:
<https://github.com/LiamSnow/opensleep/blob/main/BACKGROUND.md>

### Restore Bootability

The review's statement that a user-area restore “would boot” is stronger than
the evidence. U-Boot/SPL are present in the user area, but the eMMC boot
partition selected by EXT_CSD is unknown. Do not call a restore guaranteed
bootable until `boot0`, `boot1`, and boot-selection evidence have been
captured.

### First-Boot Service Names

The captured stock A/B enablement manifests agree. This build uses Vector and
`jetstream-uploader`, not Journalbeat. `burrow.service` exists but is not
enabled. It may still be masked defensively, but the final access-only
suppression set must come from each slot's actual unit symlinks rather than a
recovery image or sibling board.

## Resulting First-Access Gate

Before any eMMC write:

1. prepare and independently review the bounded access-repair payload;
2. add a read-only, forced-RO dump and hash of `boot0` and `boot1`;
3. record relevant EXT_CSD boot-selection evidence with a verified read-only
   tool; and
4. document RPMB without attempting an ordinary `dd`.

The access payload must then, in both slots during one offline pass:

- install the selected owner-only, explicitly root-capable SSH policy;
- mask `frank.service`;
- mask `persistent-manager.service` and `persistent.mount`;
- leave p3 unmounted;
- redirect NetworkManager to the rootfs keyfile directory;
- install exactly one intended WPA-PSK profile with
  `cloned-mac-address=permanent`;
- remove the SSID-less open wpa_supplicant block;
- mask the exact reviewed nonessential egress, update, provisioning, and
  actuation services; and
- preserve per-slot rollback files and hashes.

No first-access payload or write-capable recovery action has been implemented
or authorized by this review.
