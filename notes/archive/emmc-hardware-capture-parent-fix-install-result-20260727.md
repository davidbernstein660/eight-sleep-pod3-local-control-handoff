# Stage A Parent-Fix Clone Repair Result — 2026-07-27

## Outcome

**PASS.** After independent source review passed with no correction, the owner
explicitly authorized the exact one-file clone-p1 Stage A runtime repair. The
reviewed repair branch:

- recognized only the pinned failed-v1 state;
- preserved the exact failed runtime and first-run evidence;
- atomically replaced only the capture runtime on clone p1;
- left the helper, service unit, masks, wants links, fstab, and p2-p4
  unchanged;
- created a persistent p1 audit;
- returned p1 to `ro,norecovery`;
- restored kernel `RO=1` on the whole clone and p1-p4; and
- passed separate read-only verification plus an idempotent post-repair
  dry run.

No Pod power, Pod eMMC access, normal boot, network admission, MCU access, or
thermal action occurred.

At execution time, this result closed the clone-repair execution gate only.
Independent review of the installed state and a separate explicit owner
authorization were still required before retrying Stage A on the Pod.

Later update: independent installed-state review accepted the repair and
found no further offline check required. It corrected the post-retry
acceptance rule to require the pinned historical failed directory plus
exactly one new successful nonce-suffixed directory, without relying on RTC
timestamps. See
`notes/claude-review-f13e919-disposition-20260727.md`. Pod power remains
separately unauthorized.

## Authorization and Scope

The owner's exact authorization, given immediately after the bounded
clone-p1 repair was presented for approval, was:

```text
i auth it
```

The authorization did not include Pod power or any eMMC write.

Authorized persistent changes:

1. replace:

   ```text
   /opt/eight-local/bin/capture_emmc_hardware_regions.sh
   ```

2. create one timestamped audit directory beneath:

   ```text
   /opt/eight-local/backups/
   ```

Everything else was outside scope.

## Immediate Preflight

Repository checkpoint:

```text
7f76b8c08e769aafdde649ebb58dd4c33c0179f6
```

The repository manifest passed before the write. The exact clone was
`/dev/sdc`, with:

```text
whole-card bytes: 63864569856
disk ID:          0x51a45943
p1 UUID:          83f23f83-4434-403f-9c23-978a11d92701
p2 UUID:          87346857-ec71-4c82-a76a-f006435fda24
p3 UUID:          ef342582-9025-463a-ad78-65f588bbbf65
p4 UUID:          400554cb-10ab-446c-9100-cfcf327df0d9
```

Before execution:

- the whole clone and p1-p4 were all `RO=1`;
- p1, p3, and p4 were mounted `ro,norecovery`;
- p2 was unmounted;
- the failed-v1 runtime hash was
  `6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb`;
- the reviewed source hash was
  `0a6b830a3492094f89c4dc60763e165135ff009d9a459f24d400a7b070d78f40`;
- helper and unit hashes matched their unchanged reviewed values; and
- the dry run returned `prepared-parent-v1-failed`.

The dry run explicitly reported that it would preserve the failed-v1 runtime,
replace only the capture runtime, and not alter the helper, unit, masks, wants
links, fstab, or p2-p4.

## Executed Operation

The reviewed installer was executed with its two required write flags against
the exact validated target. It returned:

```text
current Stage A state: prepared-parent-v1-failed
execute PASS; clone partition A returned to ro,norecovery and kernel RO
persistent audit:
/mnt/podA/opt/eight-local/backups/
  20260727T041258Z-hardware-capture-parent-fix
```

The temporary whole-card kernel write window was used only because the parent
disk's `RO=1` prevents p1 from becoming writable. The installer retained
kernel `RO=1` on p2-p4 and exposed write access only through the validated p1
filesystem mount. It contains no raw-device write operation.

## Installed Content

Runtime:

```text
0a6b830a3492094f89c4dc60763e165135ff009d9a459f24d400a7b070d78f40
/mnt/podA/opt/eight-local/bin/capture_emmc_hardware_regions.sh
mode=755 uid=0 gid=0
```

The installed runtime is byte-identical to the reviewed repository source.

Unchanged helper and unit:

```text
caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499
/mnt/podA/opt/eight-local/bin/read_mmc_extcsd.py
mode=755 uid=0 gid=0

4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203
/mnt/podA/etc/systemd/system/pod3-emmc-hardware-capture.service
mode=644 uid=0 gid=0
```

Other unchanged identities:

```text
9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8  /etc/fstab
869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579  pod3-recovery-backup.sh
0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969  pod3-recovery-backup.service
```

Clone sector 0 remains:

```text
43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
```

This matches the committed post-p4 sector and proves the temporary whole-disk
kernel-write window did not alter the partition table or MBR.

## Persistent Repair Audit

Directory:

```text
/mnt/podA/opt/eight-local/backups/
  20260727T041258Z-hardware-capture-parent-fix/
```

Exact files and hashes:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  CONTENT_VERIFIED_BEFORE_RELOCK
e1f1b5faaab6dd25bf24b3a6e122049514b4674a258c3450b724e64e6f2eb988  ROLLBACK-NOT-EXECUTABLE.txt
6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb  capture_emmc_hardware_regions.sh.failed-v1.before
f5cd66f79ecbaa4f884f6c617d3219b0f666d0d6e984aa484f52f0c451bad14e  manifest.after.txt
46f48109e21fa65148bd21a9c1e37051371f95da0f7176e3aaa798f6ea055e42  manifest.before.txt
```

The before manifest records:

- exact clone geometry and disk ID;
- state `prepared-parent-v1-failed`;
- old and expected-new runtime hashes;
- unchanged helper, unit, and fstab hashes;
- the exact failed run name and artifact hashes; and
- intent `replace-only-capture-runtime`.

The after manifest records:

- state before the write;
- exact new runtime hash;
- unchanged fstab/helper/unit hashes;
- unchanged capture and backup enablement;
- all six recovery network/SSH masks still resolving to `/dev/null`;
- the failed-v1 runtime preserved at its pinned hash;
- `failure_evidence_preserved=yes`; and
- `content_verification=PASS`.

## Historical Failure Evidence Preserved

The first run remains exactly:

```text
POD3STAGE/eight-pod3-hardware-region-capture/
  20210324T102521Z-118d9cc2/
```

It still contains exactly four regular files:

```text
STATUS_FAILED
emmc-hardware-regions.txt
emmc-kernel-readonly.txt
run.log
```

Hashes remain:

```text
f8056ec50b3773a3d88086420d3b7b0d88979ac24eabe588ab1fcec7282c12c2  STATUS_FAILED
8f33b7449102e0a61884486bbf1e496b0a5cb6764efe7362e66aef5f1fe8cefa  run.log
4212898b28d4e3553599382b4ea7a650a703d2002f28bd887d7c6c66e3bb84b9  emmc-kernel-readonly.txt
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  emmc-hardware-regions.txt
```

No success, in-progress, completion, EXT_CSD, boot0, or boot1 artifact was
added to the historical directory.

## Enablement and Masks

Unchanged:

```text
pod3-emmc-hardware-capture.service
  -> ../pod3-emmc-hardware-capture.service

pod3-recovery-backup.service wants link
  -> ABSENT

variscite-wifi.service                 -> /dev/null
systemd-networkd.service               -> /dev/null
systemd-networkd.socket                -> /dev/null
wpa_supplicant.service                 -> /dev/null
sshd.socket                            -> /dev/null
dbus-org.freedesktop.network1.service  -> /dev/null
factory-reset.service                  -> /dev/null
```

## Final Storage State

Separate post-write checks:

```text
/dev/sdc     RO=1
/dev/sdc1    RO=1
/dev/sdc2    RO=1
/dev/sdc3    RO=1
/dev/sdc4    RO=1

/dev/sdc1 /mnt/podA      ext4 ro,norecovery
/dev/sdc2                unmounted
/dev/sdc3 /mnt/podCage   ext4 ro,norecovery
/dev/sdc4 /mnt/podStage  ext4 ro,norecovery

p1 filesystem state: clean
```

## Post-Repair Validation

A second installer invocation without write flags returned:

```text
current Stage A state: prepared
clone already matches the exact reviewed Stage A prepared state
no files were written
```

The following also pass after the repair:

```text
PASS: MMC hardware-region sysfs identity fixtures
PASS: hardware-region capture identity and no-eMMC-write invariants
PASS: Stage A installer clone identity and bounded-write invariants
PASS: all six EXT_CSD helper tests
PASS: Stage A unit against a disposable recovery systemd graph
PASS: repository manifest
```

## Review Questions

1. Does the persistent audit prove that the authorized scope was limited to
   the corrected runtime and new p1 audit files?
2. Are the installed source hash, modes, enablement, masks, preserved failure
   evidence, sector-0 hash, clean filesystem state, mounts, and kernel
   read-only flags sufficient for installed-state acceptance?
3. Is any further offline check required before the corrected Stage A
   physical retry becomes eligible for a separate owner authorization?
4. Does any observation suggest that p2, p3, p4, or Pod eMMC was modified?

## Later Run Update

Independent installed-state review passed, the owner later gave a new
explicit Pod-power authorization, and the corrected Stage A retry completed
successfully. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`. Do not
repeat Stage A.
