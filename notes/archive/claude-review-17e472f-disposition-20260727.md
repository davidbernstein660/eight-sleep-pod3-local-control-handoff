# Independent Review Disposition for `17e472f` — 2026-07-27

## Verdict

**PASS — no correction required.**

Reviewed commit:

```text
17e472fd69e1a71f5cb72a8f85ea943a09e52da9
Fix Stage A MMC boot-region identity
```

Primary packet:

```text
notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md
```

This pass closes the source-review gate only. It makes the exact one-file
clone-p1 repair eligible for a new explicit owner authorization. It does not
authorize that write or a later Pod boot.

Later execution update: the owner separately authorized the exact repair. It
completed and passed local read-only verification, with the failed-v1 runtime
and first-run evidence preserved. See
`notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`. This
review remains the authoritative source-review record. Independent
installed-state review later accepted the repair in
`notes/claude-review-f13e919-disposition-20260727.md`, and the separately
authorized retry later completed successfully as recorded in
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.

## Challenged Kernel Relationship

The reviewer initially attempted to block the change on the theory that
`mmcblk2boot0` and `mmcblk2boot1` were sysfs siblings of `mmcblk2` beneath the
MMC card device. Under that model, both the implementation and synthetic
fixture would have encoded the same wrong assumption.

Linux 5.4 source resolves the question:

- the main MMC disk is allocated with the card device as its parent; and
- the hardware boot disks are allocated with the main disk device as their
  parent.

Therefore:

```text
/sys/block/mmcblk2boot0
  -> .../block/mmcblk2/mmcblk2boot0

/sys/block/mmcblk2boot0/device
  -> .../block/mmcblk2
```

The corresponding boot1 relationship is the same. Kernel log messages that
name `mmc2:0001` identify the card containing each region; they do not state
the child block device's sysfs parent.

This also independently confirms the first-run root cause. `lsblk PKNAME`
represents partition relationships. An MMC boot area is a separate disk, not
an ordinary numbered partition, so it can have no `PKNAME` even while sysfs
correctly records its parent block device.

Primary sources:

- Linux 5.4 MMC block driver:
  <https://raw.githubusercontent.com/torvalds/linux/v5.4/drivers/mmc/core/block.c>
- Linux MMC partition documentation:
  <https://www.kernel.org/doc/html/latest/driver-api/mmc/mmc-dev-parts.html>

## Findings

### Boot-region identity

The corrected gate was accepted as conclusive because:

- `BOOT0` and `BOOT1` are constructed from the already-selected eMMC rather
  than discovered by a broad search;
- the parent eMMC name must exactly match `mmcblk[0-9]+`;
- the boot-region name uses exact equality against that parent plus the
  expected `boot0` or `boot1` suffix;
- both sysfs paths are canonicalized;
- the boot-region sysfs path must be nested exactly beneath the selected
  eMMC;
- its `device` link must resolve exactly to the selected eMMC block device;
  and
- the parent card type must be exactly `MMC`, independently excluding the SD
  recovery clone.

Suffix-only, ambiguous-prefix, and wrong-device matches are structurally
excluded.

### No-write and `force_ro` boundaries

The reviewer found no eMMC write primitive in the corrected runtime. Every
`force_ro` reference is a read:

- the attribute must exist and be readable;
- its value must equal `1` before capture; and
- it is reread and required to remain `1` afterward.

The runtime never writes a `force_ro` attribute and exposes no generic MMC
opcode or write flag.

### Tests

The synthetic fixture was accepted as matching the real Linux 5.4 topology.
Its positive boot0/boot1 cases and negative wrong-suffix, wrong-device-link,
wrong-nesting, and non-MMC cases all passed.

The reviewer independently ran the relevant suites and reported them passing.

### Exact failed-state repair

The repair branch was accepted as correctly bounded:

- failed-v1 and corrected runtime hashes are distinct and pinned;
- `capture_state` distinguishes them;
- exact persistent failure evidence is required;
- only the runtime is replaced;
- the failed-v1 runtime is preserved in the p1 audit directory;
- helper, unit, masks, wants links, fstab, and p2-p4 remain unchanged; and
- the existing cleanup/relock discipline remains intact.

### Blind-failure architecture

The first run is affirmative validation of the failure architecture, not
merely a bug record. With no console and no IP network:

- the runtime failed before reading boot0/boot1;
- it never invoked the EXT_CSD helper;
- it had already recorded `RO=1` for the user-area eMMC and p1-p3;
- it left the hardware-region record empty;
- it persisted an exact `STATUS_FAILED` and diagnostic log; and
- it requested a controlled shutdown.

The returned-media evidence identified the exact failing assumption without
an unsafe retry or ambiguous LED inference.

## Forward Restore Requirement

Any future design that restores `boot0` or `boot1` must not treat those
hardware regions as conventional partitions. It must reuse the reviewed
name-plus-sysfs identity relationship rather than `lsblk PKNAME`.

A boot-region restore also has a materially different safety boundary from
this capture:

- reading works while `force_ro=1`;
- writing a boot region requires deliberately clearing `force_ro`;
- that write-enables bootloader storage;
- the enablement must be separately reviewed and authorized; and
- every exit path must explicitly restore and verify `force_ro=1`.

This is a future restore-design requirement, not permission to implement or
execute such a path now.

## Historical Gate at Review Time

At the time of this source review, the required sequence was:

1. obtain explicit owner authorization for the exact one-file clone-p1
   repair;
2. run only the reviewed repair branch;
3. return the clone to `ro,norecovery` with the whole disk and p1-p4 at
   `RO=1`;
4. verify the installed runtime and preserved failed-run evidence;
5. independently review that installed state; and
6. obtain a separate explicit owner authorization before retrying Stage A on
   the Pod.

Steps 1–4 later completed under separate authorization. Steps 5–6 remain.
