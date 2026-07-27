# Claude Review of Stage A Success — Commit b3d67a7

## Disposition

**PASS — no blocking corrections.**

The independent review accepted all five questions in
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`. The local
read-only follow-up reproduced its material claims.

## Two-Directory Evidence

The historical failed and corrected successful directories share the exact
same RTC timestamp prefix:

```text
20210324T102521Z-118d9cc2  status=failed, exit_code=1
20210324T102521Z-baf9a577  status=success, exit_code=0
```

This is the timestamp collision the nonce design was intended to tolerate.
The distinct random suffixes, plain `mkdir` without `-p`, mutually exclusive
status markers, and each status file's own `run_directory=` field prevent
overwrite or time-based misattribution. Directory mtimes and `ls -t` are not
evidence.

## Capture and Read-Only Evidence

Independent review and local reproduction confirmed:

- exact sizes of 512, 4,194,304, and 4,194,304 bytes;
- all three portable checksum files;
- equality of each saved artifact and its source reread;
- `read_only=1` before and after for the eMMC user disk, p1-p3, boot0, and
  boot1;
- `force_ro=1` for both boot regions after capture;
- EXT_CSD byte 179 equal to `0x00`;
- `BOOT_SIZE_MULT=32`;
- `SEC_COUNT=30535680`, exactly matching the captured user-area image length;
  and
- zero non-zero bytes in each complete 4 MiB boot-region file.

`ext_csd.bin` is intentionally root-owned mode `0600`. Running its portable
checksum as an ordinary user reports `FAILED open or read`; this is a
permission failure, not corruption. The same checksum succeeds with
privilege. Boot0 and boot1 are mode `0644`.

The recovery image's `lsblk` lacks the plural `MOUNTPOINTS` column. Its
best-effort inventory failure is non-blocking because the purpose-built
identity/RO evidence and the other inventories completed. Future payloads
should retry that convenience inventory with singular `MOUNTPOINT`.

## Restore-Scope Acceptance

The review accepted the same-device conclusion:

- both hardware boot regions are entirely zero;
- `PARTITION_CONFIG=0x00` selects no hardware boot partition; and
- the captured user area contains the unit's U-Boot/SPL container.

This conclusion is explicitly device-state-specific. If a vendor update or
other operation can change EXT_CSD or boot0/boot1, fresh read-only EXT_CSD and
boot-region evidence is required before relying on a user-area-only restore.
RPMB remains outside ordinary imaging.

## Later Custody Update

After a separate explicit authorization, the exact successful 8,427,457-byte
directory was copied to `POD3BACKUP`, reverified, and both media returned to
kernel read-only. See
`notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`.

Stage A is closed. No additional independent review is required until the
access-repair and equivalent A/B owner-access payload has a concrete source,
test set, and runbook.
