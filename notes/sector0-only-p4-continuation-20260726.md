# Sector-0-Insured Partition-4 Continuation

## Disposition

The owner explicitly decided that further delay for a complete 13.57 GB
clone-prefix rescue is not worthwhile and accepted continuing with the exact
committed 512-byte sector-0 recovery artifact as the rollback basis.

This supersedes the full-prefix prerequisite for creating clone partition 4.
It does not relax target identity, geometry, MBR byte-scope, protected
partition, or exact-format-target gates.

The first authorized create-stage attempt reached the partition-table write
and then stopped at the immediate byte-scope gate, before `mkfs` or any p4
filesystem write. The card was returned unmounted and kernel read-only.

## Why This Is an Informed Trade

The complete-prefix image was conservative secondary insurance. The
continuation retains:

- the original Eight Sleep SD, physically separate and labeled;
- all modified-clone preparation code and audit notes in the private GitHub
  repository;
- the exact pre-p4 512-byte sector 0, independently captured, decoded, hashed,
  and committed under `recovery/`;
- the exact pre-p4 `sfdisk` geometry;
- a fixed whole-clone byte size, DOS disk ID, A/B/cage labels, partition
  UUIDs, and clone sentinel;
- byte-scope verification that permits changes only inside the fourth
  16-byte MBR partition entry;
- explicit read-only protection for partitions 1–3; and
- a pre-written, separately gated 512-byte sector-0 restore procedure.

If the removable clone itself fails completely, it can be rebuilt from the
stored original and repository. The unique backup that still matters most is
the Pod's internal eMMC; p4 is the temporary staging area needed to obtain it.

`POD3BACKUP` is no longer read, mounted, written, or required by the
`plan`, `create-stage`, or `verify` paths.

## Revised Write-Window Model

A live kernel probe established both sides of the actual behavior:

1. a child partition cannot become effectively writable while its parent disk
   is read-only; and
2. when the exact parent clone disk is temporarily writable, partitions 1–3
   retain their individual kernel read-only flags and read-only mount state.

The revised create-stage implementation therefore:

1. validates the exact pre-p4 clone and committed sector-0 artifact;
2. requires three independent execution acknowledgments:
   - clone write acknowledgment;
   - explicit sector0-only recovery acceptance; and
   - exact p4 byte count `50293899264`;
3. unmounts only clone partitions 1–3;
4. verifies p1–p3 are individually kernel read-only;
5. temporarily makes the exact parent clone disk writable;
6. constructs an exact 512-byte post-p4 sector from the committed pre-p4
   sector, replacing only bytes 494–509 with the reviewed primary-p4 entry;
7. reasserts and verifies p1–p3 read-only after the partition-table reread;
8. proves bytes 0–493 and 510–511 remain unchanged and all differences are
   confined to the fourth entry;
9. resolves p4 through parent plus sysfs partition index—not a path suffix;
10. requires exact p4 start, sector count, and byte size;
11. makes only p4 effectively writable and verifies both the parent/p4 write
    state and p1–p3 protection;
12. formats only p4 with fixed label and UUID;
13. writes the target marker and before/after MBR/table audit inside p4;
14. syncs, unmounts, and returns p4 plus the whole clone to kernel read-only;
15. runs an unmounted read-only `e2fsck`; and
16. provides a separate read-only `verify` phase for marker, UUID, geometry,
    audit checksums, and live post-p4 MBR comparison.

Cleanup attempts to unmount p4 and return the whole clone plus every partition
to verified read-only on every exit path.

## Verification Completed Without Media Writes

Completed against the actual clone:

```text
clone disk:                      /dev/sdc at this session only
whole-disk bytes:                63864569856
pre-p4 sector-0 SHA-256:         b1a8bbfbcfa5f342cd06ac2e77ab64d0958f29d502571b7a35d80c11f78c542b
partition 4:                     absent
plan dry run:                    PASS
create-stage dry run:            PASS
parent-RW / p1-p3-RO probe:      PASS
probe cleanup/read-only state:   PASS
repository safety suites:        PASS
```

The actual device name is ephemeral and is not an identity assertion.

## First Authorized Attempt and Safe Stop

The 2026-07-26 attempt used `sfdisk` to restore the reviewed table plus p4.
On the physical USB card reader, this `sfdisk` invocation normalized legacy
CHS fields in entries 1–3 in addition to creating p4. The safety gate rejected
that broader byte change and stopped before formatting p4.

Exact inspection showed:

- bytes 0–445, including bootstrap code and disk ID, unchanged;
- boot flags, partition types, LBA starts, and sector counts for p1–p3
  unchanged;
- bytes 510–511 (`55 aa`) unchanged;
- only legacy CHS bytes within p1–p3 changed outside the intended p4 entry;
- p4 geometry itself exactly matched the reviewed start and size; and
- the clone disk plus p1–p4 were unmounted and kernel read-only after cleanup.

Although CHS normalization is nonfunctional on this LBA-addressed media, it
violated the stronger byte-identity gate. The retry implementation therefore
does not use `sfdisk` for the write. It builds the complete desired 512-byte
sector from the committed recovery artifact, injects the fixed reviewed
16-byte p4 entry, validates that image before writing, writes exactly one
sector, and then requires the live sector to equal that image byte-for-byte.

Before the retry, the committed 512-byte pre-p4 sector was restored under the
separately approved recovery procedure. Its live SHA-256 and complete
three-partition `sfdisk` dump then matched the committed artifacts exactly.

## Completed Exact Operation

After a fresh exact-device preflight and explicit owner authorization, the
following command completed successfully:

```bash
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase create-stage \
  --execute \
  --i-understand-this-writes-to-clone \
  --i-accept-sector0-only-recovery \
  --confirm-partition-bytes 50293899264
```

Expected intentional changes:

- MBR bytes within the fourth partition entry only;
- a new primary p4 spanning sectors `26505216..124735487`;
- an ext4 filesystem only on p4;
- fixed p4 label `POD3STAGE`;
- fixed p4 UUID `400554cb-10ab-446c-9100-cfcf327df0d9`;
- a small marker and audit directory inside p4.

No p1, p2, p3, Pod, or eMMC content write is intended or authorized.

## Verified Postcondition

All immediate postconditions passed:

1. the separate read-only `--phase verify` passed;
2. every on-card audit checksum passed;
3. the live post-p4 MBR matched the recorded audit exactly;
4. only the fourth 16-byte MBR entry differs from the committed pre-p4 sector;
5. p4 has exact label `POD3STAGE`, UUID
   `400554cb-10ab-446c-9100-cfcf327df0d9`, PARTUUID `51a45943-04`, and byte
   size `50293899264`;
6. the clone and all four partitions are kernel read-only; and
7. A/B/cage are mounted `ro,norecovery`.

The exact post-p4 sector, table, and compact audit are committed under
`recovery/`. The separately authorized fixed on-card recovery payload refresh
also completed and passed offline verification; see
`notes/oncard-backup-payload-refresh-result-20260726.md`. Do not boot the Pod
until the physical runbook receives final review and explicit authorization.
