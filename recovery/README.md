# Modified-Clone Sector-0 Recovery and p4 Audit Artifacts

## Purpose and Scope

These files preserve the exact sector-0 state and DOS partition-table
dump of the modified 64 GB recovery clone before partition 4 exists:

- `clone-sector0-before-p4-20260726.b64`
- `clone-sfdisk-before-p4-20260726.txt`

They also preserve the independently verified state after p4 creation:

- `clone-sector0-after-p4-20260726.b64`
- `clone-sfdisk-after-p4-20260726.txt`
- `clone-p4-stage-audit-20260726.txt`

They were captured read-only on 2026-07-26 after re-identifying the only
attached disk matching all of:

```text
whole-disk bytes: 63864569856
DOS disk ID:      0x51a45943
partition 1:      A     83f23f83-4434-403f-9c23-978a11d92701
partition 2:      B     87346857-ec71-4c82-a76a-f006435fda24
partition 3:      cage  ef342582-9025-463a-ad78-65f588bbbf65
sentinel:         CLONE_TOKEN_20260701T084019Z_2a1b2995
partition 4:      absent
disk/partitions:  kernel read-only
```

`/dev/sdc` in the saved `sfdisk` output is only the historical device name at
capture time. Never use it as a future identity assertion.

## Exact Verification

Decode sector 0 to a regular file without touching any device:

```bash
base64 --decode \
  recovery/clone-sector0-before-p4-20260726.b64 \
  > /tmp/pod3-clone-sector0-before-p4.bin
test "$(stat -c %s /tmp/pod3-clone-sector0-before-p4.bin)" = 512
printf '%s  %s\n' \
  b1a8bbfbcfa5f342cd06ac2e77ab64d0958f29d502571b7a35d80c11f78c542b \
  /tmp/pod3-clone-sector0-before-p4.bin |
  sha256sum -c -
```

The exact captured `sfdisk` dump has SHA-256:

```text
a9f56102ca395b6d4de8b8af2cef39b8c52240aa7b082cc05edab92145a5d4b2
```

The exact verified post-p4 sector and partition-table hashes are:

```text
sector 0:    43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
sfdisk dump: e57b4dc889ab8600b57c32275b1448763475ffa3522c78cf5f37799b67110935
```

The only differences between the exact pre-p4 and post-p4 sectors occur
inside zero-based bytes 494–509, the fourth 16-byte MBR partition entry.
Entries 1–3, bootstrap code, disk ID, and MBR signature are byte-identical.

Sector-0 inspection found:

```text
bytes 0..439 SHA-256:  0d0087a55200f3b6b52f32bcb39c0a267c014c4f50e90fcb95ea0039373c9d59
disk signature 440..443: 43 59 a4 51
reserved bytes 444..445: 00 00
MBR signature 510..511: 55 aa
```

The sector contains only generic MBR bootstrap code, the already documented
disk signature, partition geometry, and unused bytes. It contains no
filesystem, provisioning, credential, or user-content sector.

## Hard Stop

These files are durable insurance, not permission to write sector 0.

Do not pipe the base64 into a block device and do not feed the `sfdisk` dump
to a disk. Any future sector-0 restore is a destructive whole-disk write and
requires:

1. a confirmed MBR-only anomaly;
2. separate review and authorization;
3. fresh exact clone identity and unmounted-state checks; and
4. decode, length, and SHA-256 verification of the 512-byte artifact.

The pre-written recovery procedure is in
`notes/oncard-backup-partition-procedure-review-20260726.md`.

## Owner-Access Recovery Source

`pod3-owner-access.service` is the disabled-until-installed service source for
the reviewed-candidate A/B owner-access convergence operation. It is paired
with:

- `scripts/run_pod3_owner_access.sh`;
- `scripts/apply_pod3_slot_policy.py`;
- `scripts/build_pod3_owner_payload.py`;
- `scripts/prepare_pod3_owner_access.sh`; and
- `payload/owner-access/`.

The Git copy contains no credentials and does not arm anything. The physical
clone remains at the completed Stage A state. Read
`notes/pod3-owner-access-and-repair-design-20260727.md`,
`notes/pod3-owner-access-physical-runbook-20260727.md`, and
`notes/pod3-owner-access-review-packet-20260727.md`. Independent review and a
new explicit owner authorization are required before the installer may write
clone p1. Pod power and eMMC writes are later, separate gates.
