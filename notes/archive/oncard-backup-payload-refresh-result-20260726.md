# On-Card Backup Payload Refresh Result

## Disposition

The fixed on-card recovery payload refresh completed successfully on the
verified modified clone at `20260726T081635Z`. No Pod was powered and no eMMC
device was attached or accessed.

The refresh was explicitly authorized after:

- exact p4 creation and independent read-only verification;
- a no-write payload-refresh dry run;
- rendered-runtime syntax and invariant tests;
- exact clone, sentinel, mount, mask, service, and p4 identity checks; and
- confirmation that the repository and `origin/main` matched.

## Write Scope

Only clone partition A was made writable. An outer fail-safe temporarily made
the clone parent disk and p1 writable while keeping p2, p3, and p4
individually kernel read-only. It synced, remounted A read-only, and relocked
the whole clone plus all four partitions on every exit path.

The refresh:

1. created one rollback/audit directory on partition A;
2. replaced `/opt/eight-local/bin/pod3-recovery-backup.sh`;
3. rewrote the already-identical
   `/etc/systemd/system/pod3-recovery-backup.service`;
4. rewrote the already-identical `/etc/fstab`; and
5. changed no SSH, Wi-Fi, serial, factory-reset, p2, p3, or p4 content.

The persistent audit is:

```text
/opt/eight-local/backups/20260726T081635Z-backup-refresh/
```

It contains the prior script, unit, and fstab plus a before/after manifest.

## Exact Hashes

```text
backup script before:
1a240973fd8ab19ce4edd6f6e96fb0059ea9bd8b8d51640634379389edb77d63

backup script after:
869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579

systemd unit before and after:
0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969

fstab before and after:
9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8
```

The new script binds its writable destination to the recovery root disk's
exact partition 4:

```text
label:       POD3STAGE
UUID:        400554cb-10ab-446c-9100-cfcf327df0d9
PARTUUID:    51a45943-04
start:       26505216 sectors
size:        98230272 sectors
bytes:       50293899264
marker:      POD3_ONCARD_STAGE_TARGET_OK
```

It independently selects exactly one non-root, non-removable MMC A/B/cage
triad as eMMC, rejects an eMMC candidate with p4, kernel-locks eMMC and its
three partitions read-only, images only with `dd if=`, mounts cage
`ro,noload`, verifies both gzip streams and portable hashes, persists status
and logs, unmounts p4, and requests clean poweroff.

## Offline Verification

All checks passed:

- installed script `bash -n`;
- installed script and unit hashes equal the rendered reviewed payload;
- `TimeoutStartSec=infinity`;
- backup service ordered before networkd, Variscite Wi-Fi, network targets,
  and factory reset;
- exactly one eMMC-cage fstab entry:

  ```text
  /dev/mmcblk2p3   /cage   ext4   noauto,ro,noload   0 0
  ```

- `factory-reset.service -> /dev/null`;
- destructive factory-reset wants link absent;
- backup service enabled with the expected relative symlink;
- p4 marker intact and no backup run directory yet;
- live sector-0 hash unchanged at
  `43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02`;
- A/B/cage/p4 mounted read-only with journal replay disabled where applicable;
  and
- whole clone plus p1–p4 kernel read-only.

## Next Gate

Do not boot merely because the refresh succeeded. First give
`notes/pod3-oncard-backup-physical-runbook-20260726.md` a final independent
review and obtain explicit owner authorization for the attended recovery
button boot.

The physical boot must use only the modified clone, no USB backup drive, the
smaller rear factory-reset/recovery button for 10 seconds, the documented
hydraulic containment, and the 120-minute report-before-intervention rule.
