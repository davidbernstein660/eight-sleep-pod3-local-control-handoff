# Independent Installed-State Review of `f13e919` — 2026-07-27

## Verdict

**PASS — accept the parent-fix repair.**

Reviewed commit:

```text
f13e9199d2a4a5f57642df58e481f24b62a57e61
Record Stage A runtime repair
```

Primary execution record:

```text
notes/emmc-hardware-capture-parent-fix-install-result-20260727.md
```

The review closes the repaired installed-state gate. It does not authorize
Pod power or another Stage A run.

## Independent Partition-A Change Sweep

The reviewer swept clone partition A for every entry with an mtime after
03:00 rather than relying only on the repair manifest. Exactly eight entries
appeared:

- the new repair-audit directory and four audit files whose mtimes reflect
  the repair;
- the installed capture runtime; and
- the containing `bin/` and `backups/` directories, whose mtimes necessarily
  changed when their contents changed.

No other partition-A entry was touched.

The audit's fifth file,
`capture_emmc_hardware_regions.sh.failed-v1.before`, retained its original
02:35 mtime and therefore correctly did not appear in that sweep. This
independently confirms the installer used `cp -a` for the preserved source
rather than replacing its metadata with a plain copy.

## Installed Identities

The reviewer ran `cmp`, not only a hash comparison, and confirmed the
installed runtime is byte-identical to the reviewed repository source:

```text
0a6b830a3492094f89c4dc60763e165135ff009d9a459f24d400a7b070d78f40
mode=0755 uid=0 gid=0
```

The following remained unchanged:

```text
caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499  EXT_CSD helper
4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203  capture unit
869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579  backup runtime
0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969  backup unit
9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8  recovery fstab
43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02  clone sector 0
```

All six recovery network/SSH masks and `factory-reset.service` still resolve
to `/dev/null`. The Stage A wants link is present; the completed backup
service wants link is absent.

The audit's preserved failed-v1 runtime hashes to:

```text
6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb
```

The before and after manifests agree with each other and with the installed
files. The historical first-run failure directory on p4 remains intact, and
the successful full eMMC user-area backup directory is unchanged.

## Final Media State

The reviewer independently confirmed:

```text
whole clone: RO=1
p1:          RO=1, mounted ro,relatime,norecovery
p2:          RO=1, unmounted
p3:          RO=1, mounted ro,relatime,norecovery
p4:          RO=1, mounted ro,relatime,norecovery
```

This is sufficient evidence that the temporary whole-disk kernel-writable
window closed cleanly.

## Required Retry-Criterion Correction

Before the retry, p4 already contains this exact historical failed run:

```text
eight-pod3-hardware-region-capture/
  20210324T102521Z-118d9cc2/
```

After a successful retry, acceptance must require exactly two total
directories beneath `eight-pod3-hardware-region-capture/`:

1. the exact pre-existing `20210324T102521Z-118d9cc2` directory, still
   byte-identical and carrying `STATUS_FAILED`; and
2. exactly one additional directory carrying `STATUS_SUCCESS`, with no
   `STATUS_IN_PROGRESS` or `STATUS_FAILED`.

The Pod RTC resets. The new directory may therefore have the same or a nearby
2021 timestamp prefix. Identify runs by their complete timestamp-plus-random-
nonce name and status contents—not by timestamp, mtime, lexical order, or
`ls -t`.

The runtime uses `mkdir` without `-p` and includes a random nonce, so an exact
collision fails rather than overwriting an earlier run. This correction is an
operator-verification rule, not a runtime defect.

## Later Run Update

No further offline check was required before retry eligibility. The owner
later separately authorized the Stage A Pod-power operation, and the
corrected run completed successfully. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`. This note
remains the authoritative installed-state and retry-interpretation review.
