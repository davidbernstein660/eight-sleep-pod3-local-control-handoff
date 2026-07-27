# Gate F Boot-Medium Correction Review — 2026-07-27

## Disposition

**Independent review passed on 2026-07-27 with one implementation
requirement. No media write, Pod power, normal boot, or SSH action is
authorized by this note.**

The required ordering is now incorporated below: after opening the modified
clone's whole-disk read-only flag, re-assert and verify `RO=1` on p1-p4 before
performing the exact-range write. Opening the parent can release child
read-only flags, so setting the children first is not sufficient.

The earlier Gate F instruction to remove the SD before a normal eMMC boot is
wrong for this exact SD-variant. A prior no-SD power-on did not complete the
normal control-board boot sequence. The observed removable-SD U-Boot
environment chooses whether Linux comes from SD or eMMC; removing the SD also
removes the known working boot path.

The correction should preserve the irreplaceable original SD and use the
already-backed-up modified clone as a normal-boot carrier after restoring only
its exact 4 KiB saved U-Boot environment to the independently verified
pre-recovery value.

## Read-Only Media Identification

No filesystem was mounted and no media write was made during these checks.

### Card labeled as the separate plain clone

The card physically inserted through the Realtek USB card reader enumerated as
`/dev/sdc`:

```text
whole-disk bytes: 31914983424
partition table:  DOS, ID 0x0004f171
p1:               FAT32, bootable, label UBUNTU 24_0, UUID C0FE-7C1E
partitions:       exactly one
```

The kernel hotplug trace ties `/dev/sdc` to that card reader and records this
card appearing after the 63.86 GB modified clone was removed. Its sole FAT32
partition spans almost the entire card. It is an Ubuntu live medium, not a Pod
recovery clone, regardless of its physical label. It remains unmounted and
kernel read-only.

### Original Pod SD

The separately labeled original was then inserted through a second USB-C card
reader and enumerated as `/dev/sdd`:

```text
whole-disk bytes: 15931539456
partition table:  DOS, ID 0x51a45943
p1 label/UUID:    A / 83f23f83-4434-403f-9c23-978a11d92701
p2 label/UUID:    B / 87346857-ec71-4c82-a76a-f006435fda24
p3 label/UUID:    cage / ef342582-9025-463a-ad78-65f588bbbf65
```

The exact hashes are:

```text
b1a8bbfbcfa5f342cd06ac2e77ab64d0958f29d502571b7a35d80c11f78c542b  sector 0
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a  4096 bytes at 0x400000
```

Both match the independently established pre-p4 and pre-recovery baselines.
The raw environment decodes to:

```text
bootcount=0
bootlimit=3
mmcautodetect=no
mmcblk=2
mmcdev=2
mmcpart=1
upgrade_available=0
```

No `silent` variable was found. The whole original disk and p1-p3 were
immediately set kernel read-only and verified `RO=1`; all remain unmounted.
The original has not been written.

## Why The Original Must Not Be The Gate F Carrier

The original is now positively identified as the correct normal-boot
baseline, but using it in the Pod would create two avoidable risks:

1. U-Boot can update its saved environment on the removable SD. Even an
   otherwise successful normal boot could therefore change the golden
   original.
2. If the rear factory-reset/recovery button were accidentally asserted, the
   original SD's stock, unmasked recovery service could run the destructive
   eMMC installer.

The original should remain a read-only source and must not be inserted into
the Pod.

## Proposed Carrier

Use the 63,864,569,856-byte modified clone already used for the reviewed
recovery work. Before removal it had these pinned identities:

```text
p1 label/UUID: A / 83f23f83-4434-403f-9c23-978a11d92701
p2 label/UUID: B / 87346857-ec71-4c82-a76a-f006435fda24
p3 label/UUID: cage / ef342582-9025-463a-ad78-65f588bbbf65
p4 label/UUID: POD3STAGE / 400554cb-10ab-446c-9100-cfcf327df0d9
p4 PARTUUID:   51a45943-04
sector 0:      43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
```

Its current 4 KiB environment hash is:

```text
bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d
```

That current environment was produced by the first recovery-button boot and
selects `mmcdev=1`, `mmcblk=1`, `mmcpart=1`; it would boot the recovery SD
rootfs and is therefore unsuitable for Gate F as-is.

The modified clone is the safer carrier because:

- the stock factory-reset service is masked;
- Stage A and owner-access actions are consumed/disarmed;
- its partitions and recovery changes have durable audit evidence;
- its critical data and rollback material have verified second copies; and
- a future U-Boot bootcount/environment update would affect a controlled
  working clone rather than the golden original.

## Proposed Exact-Range Correction

This is a Tier-2 raw-media write and needs independent review plus separate
owner authorization.

The range is wholly inside the raw pre-partition gap:

```text
environment start: 0x400000 = 4194304 bytes
environment end:   0x401000 = 4198400 bytes
partition 1 start: 16384 sectors * 512 = 8388608 bytes = 0x800000
```

It is therefore outside every filesystem. Requiring the current target bytes
at that exact range to hash to `bb24247e...` before opening any write window
is also the pre-write offset-arithmetic proof: a wrong seek or wrong device
does not contain that pinned preimage and must fail before a write.

1. Read exactly 4096 bytes at `0x400000` from the still-read-only original
   into protected volatile storage. Require SHA-256
   `080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a`
   and decode the values listed above.
2. Persist both the modified clone's current 4 KiB preimage and the proposed
   4 KiB normal environment, with hashes and mode `0600`, on the already
   secret-bearing `POD3BACKUP`. Verify the copies, unmount it, and return it to
   kernel read-only.
3. Physically remove the original before making any destination writable.
4. Insert and identify the modified clone by exact whole-disk size, all four
   label/UUID/PARTUUID gates, its p4 marker, sector-0 hash, and current
   `bb24247e...` environment hash. Require all filesystems unmounted.
5. Capture and hash a fresh destination preimage and require the exact
   `bb24247e...` hash before opening any write window. Open the whole-disk
   read-only flag, then **re-assert `RO=1` on p1-p4 and positively verify each
   child flag** before the one exact raw write:

   ```text
   offset: 0x400000
   length: 4096 bytes
   source: exact original environment block
   ```

   Keep every partition unmounted and independently kernel read-only. Do not
   rely on child flags set before the parent was opened. The implementation
   must reject a short source, short write, wrong device, wrong preimage, or
   any identity mismatch.
6. Flush the device, immediately return the whole disk and every partition to
   kernel read-only, then independently reread the range.
7. Require the reread to be byte-identical to the source and hash to
   `080ba98f...`. Decode and require `mmcdev=2`, `mmcblk=2`, `mmcpart=1`,
   `mmcautodetect=no`, `bootcount=0`, and `upgrade_available=0`.
8. Reverify unchanged sector 0, unchanged partition geometry and identities,
   unchanged p4 marker, no mounts, and `RO=1` on the disk and p1-p4.

An exact environment-block replacement is proposed instead of `fw_setenv`.
It carries its already-valid CRC and restores the complete known-good
environment atomically at the reviewed byte range rather than reconstructing
selected variables through a host-side U-Boot tool.

## Corrected Gate F Physical Path

Only after the carrier correction passes:

1. Remove the corrected modified clone cleanly from the laptop.
2. Insert that clone securely into the Pod.
3. Keep the original SD physically separate.
4. Confirm Firewalla isolation and laptop-to-Pod TCP/8822 allowance.
5. Apply ordinary Pod power with **no factory-reset, pairing, SD, BOOT, or
   RESET button held**.
6. Validate the presented SSH host key against the already captured A/B
   fingerprints before accepting it.

The SD supplies the known working bootloader/environment path; the restored
values select eMMC slot A for Linux. Both eMMC slots already carry the same
reviewed privacy/access policy, so bootlimit fallback does not expose an
unhardened slot.

An accidental rear-button boot remains non-destructive because the modified
clone's factory-reset service is masked and both custom actions are
consumed/disarmed. It would, however, run the U-Boot button branch and save
`mmcdev/mmcblk=1` again. After any unexpected recovery-button boot, re-read
the 4 KiB environment rather than assuming the normal-carrier correction
survived.

## Questions For Independent Review

1. Does the exact media evidence establish that the original is the valid
   normal-boot baseline and that the other labeled card is not a Pod clone?
2. Is preserving the original and correcting the modified clone safer than
   either using the original in the Pod or making a new full-device clone?
3. Is exact replacement of the 4 KiB environment block preferable to
   host-side `fw_setenv` here, given the matching U-Boot lineage and pinned
   source/preimage hashes?
4. Are the source-removal, target-identity, exact-range, reread, and relock
   gates sufficient to prevent a wrong-device or wider-than-intended write?
5. Should both 4 KiB environment blocks be persisted to `POD3BACKUP` before
   the raw write, and is any additional rollback artifact needed?
6. After the correction, does an ordinary no-button boot reliably express
   the intended split: U-Boot/environment from the SD carrier, Linux rootfs
   from eMMC?
7. Does the masked factory-reset service on the modified clone adequately
   bound an accidental rear-button boot, or is another pre-Gate-F control
   required?
8. Are `bootcount=0`, `upgrade_available=0`, `bootlimit=3`, and equivalent
   hardened A/B slots sufficient for the first normal boot?
9. Is there any reason to prefer rebuilding the mislabeled 32 GB card from
   the original despite the larger write surface and the need to mask its
   destructive recovery service afterward?

## Independent Review Result

Claude's 2026-07-27 disposition was **PASS**. It independently matched the
original sector 0 to the committed pre-p4 artifact, matched the original
environment to the previously measured pre-recovery hash, confirmed the
mislabeled Ubuntu card, and accepted the modified-clone carrier design.

The review's only implementation requirement was the parent-open,
child-relock, child-verify ordering incorporated above. It also recommended
making the pre-partition boundary and preimage-as-offset-proof explicit,
which this revision does.

The review accepted `POD3BACKUP` custody of both 4 KiB blocks as sufficient.
It suggested Git custody only if the complete environment contains no
identifiers such as `ethaddr` or `serial#`. The implementation will classify
the full block before making that decision; the conservative default is to
keep both raw blocks off Git.

## Implementation Candidate — Review Required Before Execute

The fail-closed implementation is:

```text
scripts/prepare_pod3_normal_boot_carrier.sh
SHA-256: 6362e47a82d57f8bce69bc1a2a6a0462ef7d3bf3e03a3a88cb4217add4609922
```

Its static/invariant test is:

```text
tests/test_prepare_pod3_normal_boot_carrier.sh
SHA-256: c343ea4b79160a11491ff21835d3ea6d8a40f127930cdff6584c3365f1a6a185
```

Local results:

```text
bash -n:   pass
ShellCheck: pass
test:      PASS: normal-boot carrier exact-range and ordering invariants
diff check: pass
```

The tool has two modes:

1. `capture` validates the exact original-card size, disk ID, sector 0,
   three-partition geometry/identities, and normal environment hash. It first
   forces the original disk and p1-p3 kernel read-only, requires them
   unmounted, and writes only the 4 KiB source block to mode-`0600` protected
   volatile storage under `/run/user/UID/pod3-normal-carrier/`.
2. `apply` defaults to dry-run. Execute requires two numeric confirmations and
   an exact long acknowledgement. It validates the source file, requires the
   original physically absent, validates the exact modified clone and
   `bb24247e...` preimage, validates the consumed/disarmed/masked recovery
   state and Gate D evidence, and validates the exact `POD3BACKUP` disk.

Execute first writes and verifies both 4 KiB blocks on `POD3BACKUP`, unmounts
and relocks it, then remounts it read-only and verifies the persisted bytes
again. Only afterward does it revalidate the target, require the original
absent again, and open the modified-clone parent.

There is exactly one raw target write:

```text
dd if="$SOURCE_ENV" of="$TARGET" bs=4096 seek=1024 count=1 \
  iflag=fullblock conv=notrunc,fsync
```

After opening the parent, the implementation re-asserts and verifies `RO=1`
on p1-p4 before that command. All target filesystems remain unmounted. It
captures the complete 8 MiB raw pre-partition prefix before and after, proves
bytes before `0x400000` and after `0x401000` are identical, proves the 4 KiB
postimage is byte-identical to the source, revalidates sector 0 and all media
markers, and returns the modified clone and `POD3BACKUP` unmounted and
kernel-read-only.

Cleanup separately tracks the modified-clone parent, `POD3BACKUP` parent,
`POD3BACKUP` partition, archive mount, and temporary read-only validation
mounts. Any cleanup/relock verification failure forces a nonzero result and a
`CRITICAL` message.

### Implementation-review questions

1. Can any code path write the original SD, a clone partition, the clone
   partition table, or anything other than ordinary files on `POD3BACKUP` and
   the one exact 4 KiB target range?
2. Is the parent-open, child-relock, child-verify, raw-write ordering enforced
   in the executable path rather than merely asserted by the test?
3. Are the exact target identities, immediate `bb24247e...` preimage, physical
   original-absence checks, and separate archive identity sufficient at
   write time?
4. Does every failure path attempt to unmount and restore kernel `RO=1` on
   both media, and does a cleanup failure remain visible/nonzero?
5. Is the post-unmount archive reread plus 8 MiB before/after byte-scope check
   sufficient evidence of durable rollback custody and exact write scope?
6. Does capture mode structurally lack a media-write path?
7. Are the protected volatile-source path, no-symlink check, private-mode
   check, and off-Git default sufficient for possible environment
   identifiers?
8. Is any correction required before capturing the source or running an
   actual-device dry run?

No actual source capture, actual-device dry run, archive write, modified-clone
write, Pod power, or SSH action has occurred under this implementation.

### Implementation review result

Claude's second 2026-07-27 disposition was **PASS with no correction
required**. It independently verified:

- the parent-open, child-relock, child-verify ordering in the executable path;
- the exact `4096 * 1024 = 0x400000` arithmetic and 8 MiB partition boundary;
- all four source, preimage, and sector-0 hashes;
- the sole raw target-write command and its `notrunc`, `fsync`, and subsequent
  buffer-flush behavior;
- the full 8 MiB before/after byte-scope proof;
- both physical-original-absence gates;
- archive-before-write and post-unmount archive verification;
- the three independent execute confirmations;
- target revalidation before and after the write;
- protected volatile source handling; and
- the passing invariant test.

The implementation is cleared for actual-device capture and dry-run. Archive
and modified-clone writes still require a separate owner authorization.
Gate F Pod power remains a later, separate authorization.
