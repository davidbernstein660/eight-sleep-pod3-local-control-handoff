# eMMC User-Area Restore Design

## Status

**DESIGN ONLY — NOT IMPLEMENTED OR AUTHORIZED.**

This note demonstrates a feasible recovery path for the verified stock eMMC
**user-area** backup. It deliberately does not contain a ready-to-paste
destructive command. Any implementation is Tier 2; any physical restore is
Tier 3 and requires independent review, an attended runbook, and explicit
owner authorization.

**Updated coverage:** the image contains every byte of `/dev/mmcblk2`,
including the user-area boot container, A/B root filesystems, and persistent
partition. Stage A subsequently captured and independently reread the separate
boot0 and boot1 regions and EXT_CSD. Both 4 MiB boot regions are entirely zero,
and `PARTITION_CONFIG=0x00` enables neither one. RPMB remains outside ordinary
imaging. This now supports a same-device user-area restore for the observed
boot configuration; it is not a replacement-eMMC provisioning design or an
RPMB clone.

That conclusion is conditional on device state. Before relying on this design
after any vendor update or other operation capable of changing eMMC boot
configuration, recapture EXT_CSD, boot0, and boot1 read-only. Require
`PARTITION_CONFIG=0x00`, exact all-zero boot regions, and the reviewed region
identity/RO gates again. If those facts change, this design must be
re-derived.

## Authoritative Source

Compressed stock user-area image:

```text
emmc-stock-20210324T102521Z.img.gz
compressed bytes: 587616174
compressed SHA-256:
6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783
```

Decompressed device:

```text
raw bytes: 15634268160
raw SHA-256:
34538fa7351760729967dee2575fecd779faba0560269b033b630a43d8c7d00d
```

The raw MBR contains:

```text
p1 start 16384     size 14235648 sectors
p2 start 14252032  size 14235648 sectors
p3 start 28487680  size 2048000 sectors
device end          30535680 sectors
```

The preferred source is clone p4. The verified SanDisk copy is an independent
fallback source, not a sustained decompression workspace.

## Restore Scope

The default user-area recovery operation should restore the complete
`15634268160`-byte image from byte zero through the exact `/dev/mmcblk2` user
area end. That restores the MBR, user-area boot gap, both rootfs slots, and
persistent partition as one internally consistent snapshot.

Per-partition recovery may be designed later for a known single-slot failure,
but it should not be the first restore implementation. Whole-user-area restore
has fewer state-consistency assumptions.

## Captured Hardware Regions

The successful backup boot also enumerated:

```text
mmcblk2boot0  4.00 MiB
mmcblk2boot1  4.00 MiB
mmcblk2rpmb   4.00 MiB, authenticated
```

They are not part of `/dev/mmcblk2`. Stage A later established:

```text
boot0 bytes:       4194304, entirely zero
boot1 bytes:       4194304, entirely zero
boot0/boot1 SHA-256:
bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8
PARTITION_CONFIG:  0x00
enabled boot area: none
RPMB bytes:        4194304, contents not captured
```

Saved and independent source-reread hashes match for EXT_CSD, boot0, and
boot1, with `read_only=1` and `force_ro=1` verified. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.

The first 8 MiB of the captured user area contains the U-Boot/SPL container,
while MiB 2–7 are entirely zero. Together, the evidence establishes that
boot0/boot1 do not hold this unit's bootloader and are not enabled as eMMC
hardware boot sources.

Before implementing any eMMC write path:

- use the independently accepted Stage A result;
- verify its p4 artifacts or the verified `POD3BACKUP` second copy against the
  recorded hashes;
- re-establish the captured boot state if any intervening vendor update or
  boot-configuration operation occurred;
- keep boot0 and boot1 forced and kernel read-only;
- default to a user-area-only restore for this same device; and
- document RPMB as non-clonable by ordinary `dd`, rather than improvising an
  unauthenticated access method.

## Future Boot-Region Restore Boundary

No boot-region write is required for a default same-device restore: both
regions are zero, neither is enabled, and the user-area image holds the known
boot material. The design below is retained only for an exceptional future
case such as replacement-media provisioning or independently proven
boot-region corruption.

Independent review of the Stage A parent-identity correction exposed two
requirements for any such future `boot0`/`boot1` restore design.

First, MMC hardware boot regions are separate disks, not conventional
partitions. `lsblk PKNAME` is therefore not a valid parent relationship for
them. A future restore tool must reuse the reviewed Stage A identity model:

- construct `mmcblkXboot0` and `mmcblkXboot1` only from the already-selected
  `mmcblkX` eMMC;
- require exact device-name equality;
- require each resolved sysfs node to be nested beneath the selected eMMC
  block-device node;
- require each region's sysfs `device` link to resolve to that eMMC node; and
- require the selected card type to be exactly `MMC`.

Second, reading a boot region works while its `force_ro` attribute remains
`1`, but restoring it requires deliberately clearing that protection. That is
a materially different and more dangerous operation than the user-area
restore described in this note because it write-enables bootloader storage.

Any implemented boot-region restore must therefore be a separately reviewed
and separately authorized stage. It must:

1. validate a successfully reviewed Stage A capture, the exact selected
   source image, and relevant EXT_CSD boot-selection state;
2. start with both boot regions at `force_ro=1` and kernel `RO=1`;
3. preserve before-state identity, size, hashes, and protection state;
4. clear protection only for the one exact boot region being restored and
   only immediately before its bounded write;
5. use exact-length write and complete source-versus-target reread
   verification;
6. restore and verify `force_ro=1` on every success, handled-failure, signal,
   and cleanup exit path; and
7. refuse to report success unless both boot regions end forced read-only.

Do not combine boot-region restore with the first user-area restore merely
because all artifacts later become available. The observed failure and the
captured EXT_CSD state must drive an explicit scope decision. This section is
not an implementation and contains no authorization to clear `force_ro`.

## Recovery-Media Boundary

Use the modified recovery clone as the boot medium. A future restore payload
must:

- retain the clone sentinel and exact p4 identity gates;
- keep `factory-reset.service` masked;
- remain disabled by default;
- require a new restore-specific marker/token that is absent from ordinary
  backup media;
- never infer authorization merely from holding the rear button;
- never select the current root disk as the restore target; and
- never write the source p4 or its backup files.

The existing backup service is intentionally read-only and must not be
silently transformed into an automatic restore service.

## Required Preflight

Before making any target writable, a restore implementation must verify:

1. the running machine identity matches the captured Eight Sleep carrier;
2. the root disk is the exact modified clone;
3. source p4 has its fixed UUID, PARTUUID, byte size, and marker;
4. the selected source file passes its portable SHA-256 and `gzip -t`;
5. decompression produces exactly `15634268160` bytes;
6. exactly one non-root, non-removable MMC candidate has exact byte size
   `15634268160` and the expected current three-partition shape;
7. the candidate is not mounted and has no holder;
8. no automatic fsck, mount, update, network, or thermal service can race the
   operation;
9. stable power and physical thermal/hydraulic containment are ready; and
10. a separately generated one-time operator confirmation matches the target
    device identity.

The observed Linux name `/dev/mmcblk2` is evidence, not a hardcoded identity.

## Write Window

The reviewed implementation should:

1. start with the target user-area disk, every user-area partition, and both
   hardware boot devices kernel read-only, with `boot0`/`boot1` forced
   read-only;
2. record current target geometry and sector 0 as failure evidence;
3. verify the source completely before opening the write window;
4. make only the selected target user-area block device writable and reassert
   that both hardware boot devices remain forced read-only;
5. stream-decompress the image from the read-only source into the target user
   area with exact-length semantics and no error-skipping or zero-padding;
6. issue a final media flush;
7. return the target disk and discovered partitions to kernel read-only;
8. reread the partition table; and
9. perform a complete target reread and require raw SHA-256
   `34538fa7351760729967dee2575fecd779faba0560269b033b630a43d8c7d00d`.

Success must be recorded persistently on source p4 only after the complete
target reread passes. A status marker is evidence, not a substitute for the
hash.

## Interrupted Restore

A power or target-I/O failure can leave the eMMC user area unbootable. It does
not destroy the recovery clone or either verified source copy.

Recovery policy:

- do not attempt an offset resume;
- boot the modified recovery clone again;
- re-identify the partial target from immutable hardware/size evidence rather
  than filesystem labels that may be half-written;
- rerun the complete user-area restore from byte zero; and
- require the same full target reread.

Stable upstream power and an attended run are mandatory because the full
write plus reread is a long operation.

## U-Boot Environment Boundary

The observed recovery-button flow saved its environment on the removable SD,
not in the eMMC user image's zeroed `0x400000` range. No saved environment was
found anywhere in the captured 8 MiB user-area pre-partition gap. Stage A now
also proves boot0 and boot1 are zero and disabled, so they do not contain a
second saved environment.

A same-device user-area restore leaves the eMMC's existing EXT_CSD
configuration unchanged and restores the complete user-area boot material.
Initial recovery-versus-normal boot selection can still depend on which
removable SD is inserted and its saved environment; do not infer that policy
from the eMMC image alone.

After a successful eMMC restore, choose one separately reviewed SD action:

1. inspect and use the untouched original SD for an ordinary no-button boot;
   or
2. restore validated normal-boot variables to the modified clone's raw
   environment sector.

Never press the rear recovery/factory-reset button with the untouched original
SD inserted. Its stock destructive Linux service is not masked.

The untouched original SD must be read and checksum-validated before either
choice is finalized.

## Access-Repair Recovery Is Separate

The first networked boot has no proven physical console. A syntactically valid
but ineffective SSH/network change could therefore leave the normal system
unreachable even when eMMC remains healthy.

Before that boot, prepare a much narrower recovery path than whole-user-area
restore: a disabled-by-default action on the modified recovery clone that can
restore only the reviewed access/network files on both A/B slots after an
explicit one-time activation.

That path must:

- use the same strict recovery-clone and eMMC identity gates;
- retain the factory-reset mask;
- require a distinct repair marker/token;
- save exact before files and hashes to clone p4;
- touch only a predeclared allowlist of access/network files;
- apply equivalent repairs to both bootable slots unless the reviewed incident
  procedure states otherwise;
- sync, unmount, and re-lock every target; and
- persist success/failure evidence.

It must not expose a generic command channel or automatically run merely
because the rear recovery button is held. Design and tests are still pending;
this paragraph is not authorization or a ready recovery procedure.

## Acceptance Gate

A future restore tool is acceptable only after:

- independent review of the completed read-only `boot0`, `boot1`, and EXT_CSD
  result;
- if boot-region writes are in scope, separate review of the non-`PKNAME`
  sysfs identity gate and every `force_ro` clear/reassert path;
- static destructive-primitive review;
- mocked exact-size success and every handled-failure path;
- proof that source and root disks are structurally excluded as targets;
- cleanup verification after simulated errors;
- independent review; and
- explicit owner authorization for the exact physical run.
