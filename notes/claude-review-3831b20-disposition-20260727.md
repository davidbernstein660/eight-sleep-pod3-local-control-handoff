# Claude Review of Gate B Checkpoint `3831b20` — 2026-07-27

## Disposition

Claude returned:

```text
Brief review complete — clear to authorize Gate C.
```

The reviewed pushed checkpoint was:

```text
3831b20  Record owner-access actual-input dry run
```

This review does not itself authorize Gate C. Clone installation still
requires an explicit owner authorization. Pod power and eMMC writes remain
separate later gates.

## Source boundary

Claude confirmed that the delta since the source commit he previously passed
is documentation-only. No file under `scripts/`, `payload/`, or `recovery/`
changed, so his earlier source `PASS` stands unmodified.

Local re-verification agrees: the installed-source candidate retains the
reviewed installer hash:

```text
69c69aaf5fcd6009d6afe87ba426854f3ffdf422982a08b8645a5f7235b48379  scripts/prepare_pod3_owner_access.sh
```

## Clone state confirmed

Claude independently confirmed:

- the whole clone and p1-p4 all report kernel `RO=1`;
- sector 0 remains at
  `43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02`;
- fstab remains at
  `9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8`;
- no owner unit, owner wants link, or owner tree is installed; and
- no temporary sealed payload remains.

He also confirmed that no secret-bearing file is tracked and that
`notes/pod3-owner-access-actual-input-dry-run-result-20260727.md` contains no
SSID, PSK, private key, public key, or generated password field.

These points were rechecked locally after receipt of the review.

## Stage A wants link

Claude specifically investigated the still-present Stage A capture wants
link. It is the required `initial-ready` precondition, not an oversight.

The Gate C installer:

1. requires the Stage A wants link in the initial state;
2. records and removes it during installation;
3. retains its prior state for rollback;
4. verifies its absence after installation; and
5. creates the owner-access wants link last.

The Stage A and owner-access recovery units therefore cannot both remain
armed after a successful Gate C installation.

## Gate C write boundary

The next eligible operation writes clone p1 only. It:

- does not power the Pod;
- does not write eMMC;
- briefly opens the clone's whole-disk `BLKROSET` flag so p1 can be made
  writable;
- immediately reasserts read-only protection on p2-p4;
- uses the already reviewed cleanup path; and
- creates the owner wants link last.

A post-relock failure that leaves the owner wants link present must produce a
`CRITICAL` warning and is an unconditional **do not boot** condition.

## Required post-install acceptance

After an authorized Gate C run, verify:

- `pod3-owner-access.service` and its wants link are present;
- the Stage A wants link is absent;
- `ARMED` is present, mode `0600`, owner `root:root`;
- sector 0 and fstab retain the hashes above;
- the whole clone and p1-p4 return to `RO=1`;
- p1 returns to `ro,norecovery`;
- the audit records the Stage A wants-link pre-state; and
- the installer exits zero with no `CRITICAL` line.

After Gate C the clone is armed. The next recovery boot would be the first
operation that writes both eMMC slots. It requires a separate review of the
installed clone state and a separate explicit Pod-power authorization.
