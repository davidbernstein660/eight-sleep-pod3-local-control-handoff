# Claude Review Disposition — Gate D Result — 2026-07-27

## Scope

This records the independent review returned after the local Gate D result was
documented and pushed at repository checkpoint `21e9172`.

No reviewed owner-access source changed after checkpoint `3831b20`. This note
contains no owner key, Wi-Fi credential, password field, host-key
fingerprint, or private rollback content.

## Disposition

**PASS — no blocking correction.**

Gate E, the returned-clone evidence gate for the separately authorized Gate D
boot, is closed successfully. This review does not authorize Gate F, a normal
Pod boot, SSH, Home Assistant work, thermal actuation, or another eMMC write.

## Independently accepted evidence

The reviewer independently confirmed:

- the sole owner-access run has `STATUS_SUCCESS` and no failed or in-progress
  status;
- its status records `exit_code=0`, `mode=initial`, `arm_consumed=1`,
  `policy_committed=1`, and `cleanup_failed=0`;
- the stock user-area and cage backups, their gzip checks, and the Stage A
  EXT_CSD/boot-region prerequisites were revalidated before either slot was
  written;
- every final eMMC region reports read-only, and both boot regions retain
  `force_ro=1`;
- p3, boot regions, raw devices, the partition table, U-Boot environment, and
  MCUs were not written;
- both slots passed target `visudo`, effective sudo, SSH, NetworkManager, and
  read-only filesystem validation;
- both slots retain symmetric fixed-path rollback sets and desired-state
  evidence;
- the one-use arm is consumed and the owner-access wants link is absent; and
- clone sector 0, recovery fstab, partition geometry, and final kernel
  read-only state remain correct.

The A/B privacy exposure identified during design is therefore closed:
automatic U-Boot fallback can no longer land on an unhardened stock slot,
because both rootfs slots now carry the same reviewed first-access policy.

## Sensitive rollback custody

The complete Gate D run, including both sensitive rollback sets, currently
exists only on clone p4:

```text
/eight-pod3-owner-access/20210324T102521Z-dbd46e2f/
```

Read-only inspection found no owner-access run copy on `POD3BACKUP` at this
checkpoint. Before the modified clone is erased, repartitioned, re-imaged, or
repurposed, copy the complete run to a second private physical device and
verify the copy byte-for-byte. The rollback material contains password and
network state and must never be committed, uploaded, pasted, or placed in
ordinary cloud storage.

This is a custody recommendation, not permission to remount either device
writable. A copy operation requires its own explicit owner authorization.

## Subsequent custody closure

The owner later authorized that bounded copy. The exact 66-file,
150,705-byte run now has a byte-identical and metadata-identical second copy
on `POD3BACKUP`. Every file remains mode `0600`, every directory remains mode
`0700`, and ownership remains `root:root`. The destination was unmounted and
returned to kernel read-only after verification. See
`notes/pod3-owner-access-gate-d-second-copy-result-20260727.md`.

## Timestamp anchor

Most returned evidence carries the Pod's reset 2021 RTC time. `ARM_RECORD`
instead preserved the laptop-side Gate C mtime:

```text
2026-07-27 16:43:06.546256796 +0000
```

That is a useful wall-clock anchor, but status contents and hashes remain the
authorities for success and identity.

## Current gate

- Pod: powered off.
- Modified clone: on the laptop, whole disk and p1-p4 kernel read-only.
- Mounted clone filesystems: p1 and p4 only, both `ro,norecovery`.
- Gate D/Gate E: independently accepted.
- Gate D rollback custody: verified on clone p4 and unmounted,
  kernel-read-only `POD3BACKUP`.
- Gate F, normal Pod power, and SSH: not authorized.
