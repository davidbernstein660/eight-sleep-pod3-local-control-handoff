# Pod 3 Owner-Access Source Review Packet — 2026-07-27

## Disposition requested

Historical status: Claude reviewed this exact packet at commit `4d402f9` and
returned `PASS WITH NON-BLOCKING NOTES`. The source hashes below identify that
reviewed commit. The resulting offline checks and narrow hardening delta are
recorded in `notes/claude-review-4d402f9-disposition-20260727.md`. Claude then
returned `PASS` on the exact delta at commit `5495568`; see
`notes/claude-review-5495568-disposition-20260727.md`. Any later source hash
must be reviewed from those dispositions rather than compared against this
historical table.

Review the exact pushed commit identified in the handoff message and return
one of:

- `PASS`;
- `PASS WITH NON-BLOCKING NOTES`; or
- `BLOCK`, with exact file/line references and a reproducible reason.

Approval of this packet authorizes nothing. In particular, it does not
authorize writing clone p1, arming a recovery unit, powering the Pod, writing
either eMMC slot, or attempting a normal networked boot.

## Review boundary

This packet is the first proposed operation in the project that could later
write eMMC. Its source is intentionally split into:

1. a host-only builder that accepts private inputs and emits a sealed payload;
2. a fixed-path slot mutator with snapshot, verify, and rollback operations;
3. a no-argument one-shot recovery runtime that owns device identity,
   read-only boundaries, mounts, and A/B sequencing;
4. a disabled-until-installed systemd unit;
5. a dry-run-first exact-clone installer/re-arm tool; and
6. dummy, static, exact-stock, systemd, and exact-clone dry-run tests.

The desired first normal boot is access-only. It must not run Frank, DAC,
Capybara, Defibrillator, update/telemetry paths, Bluetooth, p3 persistence, or
any MCU-flash path. Home Assistant control is explicitly later.

Read these first:

- `notes/pod3-owner-access-and-repair-design-20260727.md`
- `notes/pod3-owner-access-physical-runbook-20260727.md`
- `docs/privacy-and-update-policy.md`
- `notes/offline-stock-image-inspection-results-20260726.md`
- `notes/emmc-hardware-capture-stage-a-success-result-20260727.md`

## Exact source under review

```text
20a598b67a7b2f97d28d585c344a3f44c6ba61b0aca36af0d5c31e5373d45684  scripts/build_pod3_owner_payload.py
1b482491af85eae913a7f9126ad86e90d71d848cbf582985981044480debd0ac  scripts/apply_pod3_slot_policy.py
3d6e424d017b490c29162257a2a4a42e60190a1fd49bc3308406cef029edbd6b  scripts/run_pod3_owner_access.sh
3669c74dc93bfb63f541a10882ccfe5e06741b69894d4390abcf31a2de4e7552  scripts/prepare_pod3_owner_access.sh
a26a2f4fc0f7fae8941f4886a2aa6e91cb1d0ba5ffafbac94fbc9fdfbd4075a1  recovery/pod3-owner-access.service
315f6d982f56bb70c572c5951c246ea3a60533d7f409a5f033d15727a4f5abdd  payload/owner-access/NetworkManager.conf
002c1d9ce9a8c88584a0dd92029c93b4f0b680556b0494e7157a23dfe38bd301  payload/owner-access/mask-units.txt
0feb6281647c3b3dd047bdceb09882a603be0c6f470d0e5f8439c5c5ebe5d51a  payload/owner-access/sshd_config
9fd80628f591c74de685fba3b8ef005f61fd3b7788f3423ff840cf94357fdeb9  payload/owner-access/sshd_config_readonly
903190fe8fff42fccf85040993b0c6147f83c9523ade49f93bee62c6ba90af90  payload/owner-access/sudoers-50-rewt
772b37f639ec2407734966492097a2a06c20adf90aaefa49fa5a0d9544a02686  payload/owner-access/wpa_supplicant.conf
```

The runtime, mutator, unit, mask, and static-template hashes are also pinned
inside the installer/runtime as appropriate. The repository-wide
`MANIFEST.sha256` is the final file-integrity index.

## Intended authentication and network state

- SSH remains socket-activated on stock TCP 8822.
- `PermitRootLogin no`; only `rewt` is allowed.
- Exactly one plain owner public-key record is installed under
  `/home/rewt/.ssh/authorized_keys`.
- Password/challenge-response login and all SSH forwarding/tunneling features
  are disabled.
- The stock `/etc/sudoers.d/50-rewt` is replaced with
  `rewt ALL=(root) NOPASSWD: ALL`; the complete target sudoers tree and
  effective rule are validated.
- Only `rewt`'s shadow password field is replaced by a generated,
  subsequently unknowable SHA-512 crypt value. It is not marked locked
  because locked-account PAM behavior could reject key login.
- Exactly one WPA-PSK profile is installed on each rootfs.
- The profile pins `cloned-mac-address=permanent`, disables MAC
  randomization and IPv6, uses DHCP only for IPv4 addressing, and ignores
  DHCP DNS.
- NetworkManager uses only the rootfs keyfile directory, `dns=none`, and no
  connectivity probe.
- The global wpa_supplicant file has no network block and cannot save changes.
- `systemd-timesyncd` receives one numeric RFC1918 NTP server and no public
  fallback.

No actual key, SSID, PSK, NTP address, generated password field, permanent
MAC, host-key fingerprint, or backup content is in Git or this note.

## eMMC write and recovery boundary

- The one-use arm is consumed and the wants link removed before any eMMC
  write.
- Backup and Stage A hashes/markers are revalidated before any eMMC write.
- The exact eMMC A/B/p3 geometry and sysfs boot-region parent relationships
  are revalidated.
- Boot0/boot1 `force_ro=1` is read before and after and is never cleared.
- eMMC p3 is never mounted and remains kernel read-only.
- The whole eMMC parent is writable only because this kernel requires it
  before a child rootfs can be mounted read-write.
- At most one of p1/p2 is writable and mounted at a time; the other slot, p3,
  boot0, and boot1 remain read-only.
- No raw-device, partition-table, formatter, discard, U-Boot environment,
  RPMB, boot-region, or MCU write primitive exists in the recovery runtime.
- Each slot has a fixed-path rollback snapshot on clone p4 before its write
  window.
- Handled failure triggers fixed-path rollback of every changed slot,
  filesystem checks, unmount, relock, persistent failure evidence, and
  poweroff.
- Abrupt power loss remains the explicit residual risk. It forbids a normal
  boot and requires evidence review plus separately authorized repair
  convergence or restore.

## Validation already performed

The following source-only suite passed:

```text
PASS: owner payload builder and secret non-disclosure checks
PASS: fixed-path slot mutation, repair convergence, and rollback checks
PASS: owner-access runtime write boundaries and ordering invariants
PASS: owner-access installer identity, disarm, and p1-only write invariants
PASS: owner-access unit verifies against disposable recovery graph
```

Additional checks passed:

- `bash -n` on every new shell source and shell test;
- `shellcheck` on every new shell source and shell test;
- Python bytecode compilation;
- `git diff --check`;
- forbidden/destructive-primitive scans;
- systemd graph verification against a disposable copy of exact clone p1;
- builder rejection of open Wi-Fi, more than one key, and non-private NTP;
- initial, repair, rollback, and interrupted-state dummy fixtures;
- exact target-binary validation on disposable overlays of both captured
  stock slots with stock AArch64 Bash, NetworkManager, `visudo`, `sudo`,
  `sshd`, and `ssh-keygen`; and
- one dry run against the real modified clone with fixture credentials,
  p1/p3/p4 mounted `ro,norecovery`, p2 unmounted, and the whole disk plus
  p1–p4 kernel-read-only.

The real-clone dry run returned:

```text
PASS: exact-clone owner-access dry run wrote nothing and disclosed no secrets
```

It also caught an initially incorrect expansion of an abbreviated sector-0
hash. The pin was corrected to the independently read live/committed value
before any physical write:

```text
43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
```

Temporary extracted stock images, overlays, test secrets, and the temporary
read-only p3 mount were removed. The clone remains at the completed Stage A
state, unarmed and unmodified by this packet.

## Questions requiring an explicit review answer

1. Does the device-selection logic bind the staging partition, recovery root,
   eMMC user area, A/B/p3 partitions, and boot0/boot1 to the intended physical
   devices without a suffix, label-only, or `lsblk PKNAME` ambiguity?
2. Given the demonstrated kernel behavior, is the parent-eMMC writable window
   acceptably bounded by per-partition locks, one mounted slot, and absence of
   raw-device operations?
3. Does the fixed managed-path allowlist include every intentional mutation
   and exclude every unrelated rootfs path?
4. Are the before-state snapshots, atomic apply, desired-state verification,
   automatic rollback, and repair convergence complete for ordinary handled
   failures and partial prior state?
5. Is the one-use arm consumed early enough, and do installer wants-last plus
   failure cleanup prevent an accidental repeat or partially installed boot?
6. Do exact A/B stock pins and the enabled-unit manifest prevent applying this
   policy to a vendor-updated or otherwise drifted slot while still permitting
   explicitly armed repair of managed paths?
7. Are target `visudo`, effective `sudo -l -U rewt`, `sshd -t/-T`,
   NetworkManager `--print-config`, SSH host-key, and systemd checks
   sufficient before first network access?
8. Does the selected permanent-MAC/DNS/IPv6/NTP configuration preserve the
   proven Firewalla identity boundary without creating another external
   dependency?
9. Does the mask list suppress p3 management, vendor/cloud/update/telemetry,
   MCU flashing, thermal actuation, Bluetooth/OBEX, alternate networking, and
   unattended schedulers while retaining only what Wi-Fi, SSH, local time,
   logging, and basic boot need?
10. Do all runtime exit paths persist an honest status and re-establish
    unmounted/kernel-read-only state, including rollback or cleanup failure?
11. Does the host installer write only clone p1, install the complete reviewed
    tree before creating its wants link, and safely distinguish initial from
    repair state?
12. Can any actual secret reach stdout/stderr, Git, the audit manifest, or
    world-readable storage?
13. Is the physical runbook correctly gated, including removal of the recovery
    SD before the later first normal eMMC boot?
14. Identify every blocking defect before clone `--execute`. Do not authorize
    `--execute`, Pod power, eMMC writes, or a normal boot as part of this
    review.

## Known limits that are not hidden

- No real eMMC mutation has been tested; this is the pre-write review gate.
- An unexpected power loss during an ext4 write can leave a partial
  filesystem transaction despite fixed-path rollback logic.
- No physical console is available; returned p4 evidence is authoritative.
- The private Wi-Fi/key/NTP inputs cannot be independently reviewed without
  disclosing secrets; the builder validates their structure and policy.
- Firewalla rules are owner-managed external state and were not changed by
  this packet.
- This milestone proves access only. It deliberately disables thermal
  services and does not provide Home Assistant control.
