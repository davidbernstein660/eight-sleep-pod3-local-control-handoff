# Stage A First-Run Failure and Parent-Identity Fix Review — 2026-07-27

## Disposition

**The first Stage A Pod run failed safely and is closed. Independent review
of commit `17e472f` passed with no correction required. At this review
checkpoint, nothing in this note or that review authorized the clone repair
or another Pod boot.**

The completed source review is recorded in:

```text
notes/claude-review-17e472f-disposition-20260727.md
```

Later execution update: the owner separately authorized the exact one-file
repair, which completed and passed local read-only verification. The
failed-v1 runtime and exact first-run evidence remain preserved. See:

```text
notes/emmc-hardware-capture-parent-fix-install-result-20260727.md
```

Current required order:

1. independently review the repaired installed state; and
2. obtain a separate explicit authorization for a second Stage A Pod boot.

The authorizations used for the first run and clone repair are exhausted. Do
not treat either as authorization for another Pod boot.

## Physical Run Record

The authorized first run used the reviewed physical procedure:

- the original SD was separate;
- the modified clone was securely latched in the Pod;
- the J10/CP2102N fixture and external USB backup were disconnected;
- the Pod began unpowered with all LEDs dark;
- hydraulic containment was ready;
- the rear enclosure factory-reset button was held before applying power and
  released at approximately 10 seconds; and
- no heat, smell, smoke, pump movement, sound, or leak occurred.

All control-board LEDs went dark at approximately 20 seconds total elapsed.
The PSU LED remained on because upstream power was still connected. The board
remained quiet and dark through the two-minute observation point. Power was
then disconnected, the clone was returned to the laptop, kernel-locked
read-only, and mounted with journal replay disabled.

The short runtime was consistent with either Stage A success or a handled
early failure. As designed, timing and LEDs were not treated as evidence of
success.

## Authoritative Returned-Clone Result

Exactly one Stage A run directory exists:

```text
POD3STAGE/eight-pod3-hardware-region-capture/
  20210324T102521Z-118d9cc2/
```

Its exact file set is:

```text
STATUS_FAILED
emmc-hardware-regions.txt
emmc-kernel-readonly.txt
run.log
```

`STATUS_SUCCESS`, `STATUS_IN_PROGRESS`, `CAPTURE_COMPLETE`, `ext_csd.bin`,
`boot0.bin`, and `boot1.bin` are absent. The hardware-regions file is empty.

The complete runtime log is:

```text
[pod3-emmc-hardware-capture] 2021-03-24T10:25:21Z starting read-only eMMC hardware-region capture
[pod3-emmc-hardware-capture] 2021-03-24T10:25:22Z ERROR: expected exactly one parent disk for /dev/mmcblk2boot0, found 0
[pod3-emmc-hardware-capture] 2021-03-24T10:25:22Z hardware-region capture did not complete cleanly; exit code: 1
```

The pre-failure kernel-read-only record contains:

```text
/dev/mmcblk2 read_only=1
/dev/mmcblk2p1 read_only=1
/dev/mmcblk2p2 read_only=1
/dev/mmcblk2p3 read_only=1
```

Persistent evidence hashes:

```text
f8056ec50b3773a3d88086420d3b7b0d88979ac24eabe588ab1fcec7282c12c2  STATUS_FAILED
8f33b7449102e0a61884486bbf1e496b0a5cb6764efe7362e66aef5f1fe8cefa  run.log
4212898b28d4e3553599382b4ea7a650a703d2002f28bd887d7c6c66e3bb84b9  emmc-kernel-readonly.txt
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  emmc-hardware-regions.txt
```

The p4 filesystem was clean on return. Its recorded last-write time is
`2021-03-24 10:25:23 UTC`, consistent with the failed status/log finalizer.

## Safety Interpretation

This was the intended fail-closed behavior:

- the runtime selected the same exact 15.6 GB non-root A/B/cage eMMC;
- it verified that no eMMC source was mounted;
- it set and verified the kernel read-only flag on the eMMC user device and
  p1-p3;
- it stopped while resolving the first hardware boot-region identity;
- it never invoked the EXT_CSD helper;
- it never read either boot region;
- it created no success marker; and
- it persisted the error, synced/unmounted p4, and requested poweroff.

The runtime contains no eMMC media-write primitive and never clears
`force_ro`. The reviewed recovery fstab also prevents automatic eMMC-cage
fsck, journal replay, or mount before the runtime applies the kernel lock.
Accordingly, there is no evidence of a Linux-side eMMC write in this run.
This statement is deliberately limited to the controlled recovery-Linux
path; it is not a general claim about every action that boot firmware could
ever perform.

## Root Cause

The failed-v1 runtime treated `/dev/mmcblk2boot0` like an ordinary partition:

```bash
parent="$(disk_from_part "$device")"
```

`disk_from_part` asks `lsblk -no PKNAME`. The recovery kernel exposes the eMMC
boot regions as additional logical block devices, not ordinary numbered
partitions, and `lsblk` returned no `PKNAME` for `mmcblk2boot0`. The resulting
zero-parent count triggered the recorded failure.

This does not mean `boot0` was missing or had the wrong parent. Linux
documents the relationship in the device names:

```text
/dev/mmcblkX       parent MMC user-area device
/dev/mmcblkXboot0  that device's boot region 0
/dev/mmcblkXboot1  that device's boot region 1
```

The sysfs relationship is stronger than suffix inference alone:

```text
/sys/block/mmcblkX
  -> .../mmcX:0001/block/mmcblkX
/sys/block/mmcblkXboot0
  -> .../mmcX:0001/block/mmcblkX/mmcblkXboot0
/sys/block/mmcblkXboot0/device
  -> .../mmcX:0001/block/mmcblkX
```

Sources:

- Linux kernel documentation:
  <https://www.kernel.org/doc/html/latest/driver-api/mmc/mmc-dev-parts.html>
- ChromiumOS storage code comments documenting the same sysfs topology:
  <https://chromium.googlesource.com/chromiumos/platform/installer/+/e35a7e55874ec42157cc051acd1a3d1540258663%5E%21/>

## Corrected Runtime Identity Gate

The corrected `assert_mmc_hardware_region_identity` fails closed unless all
of the following agree:

1. the already-selected eMMC has an exact kernel name matching
   `mmcblk[0-9]+`;
2. the candidate is the literal `/dev/${emmc_name}boot0` or
   `/dev/${emmc_name}boot1` requested by that loop iteration;
3. both the parent and candidate resolve under `/sys/block`;
4. the candidate's resolved sysfs directory is exactly nested beneath the
   selected eMMC block-device directory;
5. the candidate's sysfs `device` link resolves exactly to that selected
   eMMC block-device directory; and
6. the selected card's `device/type` is exactly `MMC`.

Only after those checks does the unchanged runtime require:

- a real block device;
- `force_ro=1`;
- exact size `4194304` bytes;
- exact sector count `8192`; and
- a successful `BLKROSET` plus `BLKROGET` read-only verification.

It then records the selected eMMC path as the parent. No generic device-name
argument, suffix-only search, write opcode, `force_ro` write, or eMMC mount
was added.

Runtime hashes:

```text
failed-v1 installed at this historical review checkpoint:
6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb

corrected source proposed at this historical review checkpoint:
0a6b830a3492094f89c4dc60763e165135ff009d9a459f24d400a7b070d78f40
```

The fixed EXT_CSD helper and service unit are unchanged:

```text
caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499  scripts/read_mmc_extcsd.py
4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203  recovery/pod3-emmc-hardware-capture.service
```

## Host Tests

New fixture test:

```text
tests/test_mmc_hardware_region_identity.sh
SHA-256 2a2e1b2d1557a8c91e4c9dbb793b447b5357d76fd6743651466cd3cbb43cd11e
```

It extracts the production identity function and exercises synthetic sysfs
fixtures. Positive fixtures cover boot0 and boot1. Negative fixtures require
rejection of:

- a wrong expected suffix;
- a hardware-region `device` link resolving to another MMC disk;
- a same-looking name whose sysfs node is nested under another MMC disk; and
- a selected card whose type is `SD`, not `MMC`.

Updated static safety tests also pin the new identity checks and their order
before boot-region size validation and capture.

Current source hashes:

```text
fe9b2f433ff212002354f6f3f9ef07f10a7d3f12c8ceae84bd0c2790ba172bbb  scripts/prepare_emmc_hardware_capture.sh
eb85d48f42af41e866d2401d28ba0d83452f1a6662ebd774f67f8252110a140d  tests/test_emmc_hardware_capture_safety.sh
0174485ae763c26980bde9b9a6dbfcdcccd669678c12b66689a1462f064bc155  tests/test_prepare_emmc_hardware_capture.sh
```

The following all pass:

```text
bash syntax checks for the runtime, installer, and shell tests
PASS: MMC hardware-region sysfs identity fixtures
PASS: hardware-region capture identity and no-eMMC-write invariants
PASS: Stage A installer clone identity and bounded-write invariants
PASS: six EXT_CSD helper unit tests
PASS: Stage A unit against a disposable copy of the recovery systemd graph
PASS: on-card backup arithmetic and MBR byte-scope tests
PASS: rendered recovery backup identity and no-eMMC-write invariants
git diff --check
```

## Exact Failed-State Repair Path

`scripts/prepare_emmc_hardware_capture.sh` now recognizes a second admissible
state, `prepared-parent-v1-failed`, only when all of these are exact:

- installed runtime hash equals the known failed-v1 hash;
- helper and unit hashes, modes, and ownership remain reviewed values;
- the capture wants link is the only Stage A enablement;
- the completed full-backup wants link remains absent;
- all five recovery IP-network/SSH masks and the networkd D-Bus alias mask
  remain exact;
- the recovery fstab and factory-reset mask remain exact;
- exactly one Stage A run directory exists and has the pinned name;
- that directory contains exactly the four reviewed regular files;
- all four hashes match; and
- no success, in-progress, completion, EXT_CSD, boot0, or boot1 artifact
  exists.

The proposed execute path for that state:

1. revalidates the exact failed evidence;
2. uses the previously reviewed bounded whole-clone kernel-write window;
3. explicitly retains p2, p3, and p4 kernel read-only;
4. makes only p1 and its already-validated filesystem temporarily writable;
5. creates a persistent audit directory on p1;
6. preserves the failed-v1 runtime and before-state manifest;
7. atomically replaces only the capture runtime;
8. does not reinstall or alter the helper, unit, masks, wants links, fstab,
   p2, p3, or p4;
9. verifies the exact prepared state and original failed-run evidence;
10. syncs, remounts p1 `ro,noload`, and restores `RO=1` on the whole card and
    p1-p4; and
11. reruns the read-only clone and systemd-graph validation.

The cleanup trap retains the earlier unconditional remount/relock checks.
Failure evidence is preserved; the old runtime is deliberately not described
as a safe executable rollback.

## Real-Clone Dry Run

The corrected installer was run without `--execute` against the attached
clone. It wrote nothing and reported:

```text
current Stage A state: prepared-parent-v1-failed
dry-run PASS; no files were written
would preserve the exact failed-v1 runtime and replace only:
  /mnt/podA/opt/eight-local/bin/capture_emmc_hardware_regions.sh
would not alter helper, unit, masks, wants links, fstab, or p2/p3/p4
```

After that historical dry run, `/dev/sdc` and p1-p4 all remained `RO=1`; p1,
p3, and p4 remained mounted `ro,norecovery`; p2 remained unmounted. The
installed runtime still had the failed-v1 hash. No repair audit directory was
created by the dry run. The later authorized execution is recorded separately
in `notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`.

## Review Questions

1. Is the documented name-plus-sysfs relationship sufficient to associate
   `mmcblkXboot0` and `mmcblkXboot1` with the already-selected `mmcblkX`
   without relying on unsupported `PKNAME` output?
2. Does the corrected function reject every plausible wrong-device or
   suffix-only match before reading either boot region?
3. Is `"$emmc_sysfs/device/type" == MMC` the correct card-type gate for this
   sysfs topology?
4. Does the corrected runtime preserve the reviewed no-eMMC-write boundary,
   including never clearing either `force_ro` attribute?
5. Is the new exact four-file failure-evidence gate sufficiently strict and
   free of `set -u` or unexpected-file edge cases?
6. Can the repair branch change anything beyond clone p1's runtime and new p1
   audit files?
7. Do all success and handled-failure paths restore p1 and the whole clone to
   kernel read-only and p1 to `ro,noload`?
8. Are the fixture and static tests adequate for this correction?
9. Is any additional offline check required before authorizing the one-file
   clone repair?

## Current Hard Stop

The separately authorized installer execution and installed-state review
completed. The later separately authorized retry also completed successfully;
see `notes/emmc-hardware-capture-stage-a-success-result-20260727.md`. This
note remains the historical failure/correction record. Do not repeat Stage A
or apply any eMMC/access hardening before independent result review.
