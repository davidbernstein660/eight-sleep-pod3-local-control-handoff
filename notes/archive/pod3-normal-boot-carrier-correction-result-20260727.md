# Pod 3 Normal-Boot Carrier Correction Result — 2026-07-27

## Disposition

**SUCCESS.** The modified recovery clone now carries the exact pristine
normal-boot U-Boot environment that selects eMMC:

```text
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
```

The correction changed exactly 4096 bytes at byte offset `0x400000` on the
modified clone. It did not power the Pod, access Pod eMMC, write a clone
partition or partition table, or touch the golden original.

Both the correction design and its exact implementation passed independent
review before the separately authorized execute step.

## Source And Pre-Write Gates

The original Pod SD was positively identified by:

- exact 15,931,539,456-byte size;
- exact three-partition A/B/cage geometry and UUIDs;
- sector-0 SHA-256 `b1a8bbfb...c542b`; and
- pristine environment SHA-256 `080ba98f...92a`.

Capture mode first forced the original disk and p1-p3 kernel read-only and
required every region unmounted. It copied exactly 4096 bytes into:

```text
/run/user/1000/pod3-normal-carrier/original-normal-env.bin
```

That volatile file was 4096 bytes, mode `0600`, owned by UID/GID 1000, and
matched the pinned hash. Variable-name-only inspection found `ethaddr` and
`serial#`, so the raw block is secret/device-identity material and is not
tracked in Git.

The owner physically removed the original. Its absence was verified before
the modified clone was introduced and was enforced twice by the execute
tool.

The actual-device dry run then passed all gates:

- exact 63,864,569,856-byte modified clone;
- exact A/B/cage/POD3STAGE identities and geometry;
- unchanged sector 0 `43f5cd10...eb02`;
- exact current environment preimage `bb24247e...9b4d`;
- clone sentinel and POD3STAGE marker;
- factory-reset masked;
- Stage A and owner-access actions consumed/disarmed;
- exact successful Gate D evidence; and
- exact, separate `POD3BACKUP` identity.

After the dry run, both devices and all their partitions were unmounted and
reported `RO=1`.

## Durable Preimage Custody

Before opening the modified-clone write window, execute mode wrote both 4 KiB
blocks to:

```text
POD3BACKUP/
  pod3-normal-boot-carrier-environments/
    20260727T190212Z-4929cb97/
```

Contents:

```text
0600  original-normal-env.bin
0600  modified-clone-recovery-env-before.bin
0600  SHA256SUMS
0600  METADATA
0700  containing run directory
```

Hashes:

```text
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a  original-normal-env.bin
bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d  modified-clone-recovery-env-before.bin
```

Both files passed SHA-256 and byte-for-byte comparisons before unmount.
`POD3BACKUP` was synced, unmounted, and kernel-relocked, then remounted
`ro,noload` and verified again. A separate post-execute read-only verification
also passed both checks.

## Exact Write And Scope Proof

Partition 1 begins at `0x800000`; the environment occupies
`0x400000–0x400fff`, wholly inside the raw pre-partition gap.

Immediately before opening the parent write flag, the target range was read
again and required to hash to `bb24247e...9b4d`. Execute then:

1. opened only the modified-clone whole-disk read-only flag;
2. re-asserted `RO=1` on p1-p4 after the parent opened;
3. positively verified the parent was writable and every child remained
   read-only;
4. required every clone filesystem unmounted;
5. wrote exactly one 4096-byte block at `0x400000`;
6. flushed buffers;
7. restored and verified `RO=1`; and
8. independently reread the result.

The tool captured the complete 8 MiB pre-partition prefix before and after.
It proved:

- every byte before `0x400000` was identical;
- every byte after `0x401000` through the partition-1 boundary was identical;
  and
- the 4096-byte postimage was byte-identical to the pristine source.

The tool exited successfully.

## Local Post-Write Verification

Codex ran separate read-only commands outside the tool in the same live
hardware session while the modified clone was still attached. This was an
independent command path relative to the execute script, but it was not a
separate reviewer's on-device re-observation. Those commands confirmed:

```text
postimage SHA-256: 080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
postimage vs source: byte-identical
sector 0 SHA-256: 43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
```

Decoded selection:

```text
bootcount=0
bootlimit=3
mmcautodetect=no
mmcblk=2
mmcdev=2
mmcpart=1
upgrade_available=0
```

The exact four-partition table remained:

```text
p1 start 16384     size 12787712
p2 start 12804096  size 12791808
p3 start 25595904  size 909312
p4 start 26505216  size 98230272
```

Final state:

```text
POD3BACKUP disk/p1:            unmounted, RO=1
modified clone disk/p1-p4:     unmounted, RO=1 at verification; later removed
golden original:               physically separate
Pod:                           unpowered
```

Claude's subsequent review could not re-read the device because the modified
clone was no longer attached. It accepted the fail-closed success path and
confirmed commit `e5abe3a` contained the reviewed implementation without
source drift, but correctly declined to describe the result as independently
re-observed on-device.

After the correction and review, the protected volatile source file was
verified one final time and deleted from:

```text
/run/user/1000/pod3-normal-carrier/original-normal-env.bin
```

The now-empty volatile directory was removed as well. The verified protected
copy on `POD3BACKUP` and the physically separate golden original remain.

## Gate F Boundary

The modified clone is now the reviewed normal-boot carrier. For Gate F it
must be inserted securely in the Pod and powered ordinarily with **no button
held**. Its U-Boot environment selects hardened eMMC slot A; both A and B
carry the equivalent privacy/access policy.

An accidental rear factory-reset-button boot is non-destructive because the
modified clone's factory-reset service is masked and both custom actions are
disarmed. It would nevertheless save `mmcdev/mmcblk=1` again. After any
unexpected recovery boot, re-check the environment before retrying.

Gate F Pod power, network admission, host-key acceptance, and SSH remain a
separate owner authorization.
