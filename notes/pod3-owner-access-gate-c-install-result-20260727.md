# Pod 3 Owner-Access Gate C Install Result — 2026-07-27

## Disposition

**PASS.** Under explicit owner authorization, Gate C installed and armed the
reviewed owner-access recovery payload on modified-clone partition A only.
The installer exited `0`, emitted no `CRITICAL` line, independently re-ran
its safety suites, and returned the clone to the required read-only state.

This operation did not power the Pod and did not access or write Pod eMMC.
Gate D remains separately gated.

## Reviewed source boundary

- repository checkpoint before execution: `6974a13`;
- installer SHA-256:
  `69c69aaf5fcd6009d6afe87ba426854f3ffdf422982a08b8645a5f7235b48379`;
- execution mode: `initial`;
- target at execution time: `/dev/sdc`, resolved again as the exact modified
  63,864,569,856-byte clone;
- only the documented `--execute
  --i-understand-this-writes-to-clone` Gate C authorization was exercised.

No SSID, PSK, private key, public-key material, generated password field, MAC,
or NTP address is recorded here.

## Installer result

The installer reported:

```text
PASS: owner payload builder and secret non-disclosure checks
PASS: fixed-path slot mutation, repair convergence, and rollback checks
PASS: owner-access runtime write boundaries and ordering invariants
PASS: owner-access unit verifies against disposable recovery graph
exact clone state: initial-ready
execute PASS; clone p1 is armed once and returned ro,norecovery
```

The persistent clone audit is:

```text
/opt/eight-local/backups/20260727T164304Z-owner-access-initial-e182d67f/
```

It contains the before/after manifests, the preserved Stage A wants-link
state, rollback boundary text, and
`CONTENT_VERIFIED_BEFORE_RELOCK`. All are root-owned; the audit directory is
mode `0700` and its regular evidence files are mode `0600`.

## Independent post-write verification

The following were rechecked after the installer had relocked the card:

- owner root exists at `/opt/eight-local/owner-access`, mode `0700`,
  `root:root`;
- `ARMED` exists, is a regular mode-`0600` `root:root` file, contains the
  exact eight-field initial-mode schema, and binds the reviewed runtime,
  mutator, mask list, unit, and sealed payload;
- `pod3-owner-access.service` and its one activation link are present;
- the completed `pod3-emmc-hardware-capture.service` activation link is
  absent;
- the backup and capture units have no surviving activation links;
- all required recovery system and user isolation masks resolve exactly to
  `/dev/null`;
- the installed runtime, mutator, mask list, and unit hashes exactly match
  the reviewed sources;
- the systemd unit verifies against the disposable recovery graph;
- the sealed payload has its exact 12-file set, no symlinks, root-only
  directory traversal, and manifest-matching checksums and intended modes;
- no temporary `pod3-owner-sealed-*` directory survived in `/tmp`;
- clone sector 0 remains
  `43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02`;
- recovery `/etc/fstab` remains
  `9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8`;
- `/dev/sdc` and p1-p4 all report kernel `RO=1`;
- p1 remains mounted `ro,norecovery`, p2 remains unmounted, and the existing
  p3/p4 review mounts remain read-only.

One local verification was initially formulated too strictly by requiring
every file inside the sealed payload to be mode `0600`. That is not the
reviewed invariant: ordinary configuration files deliberately preserve their
future target modes, such as `0644`, while the complete sealed tree is behind
mode-`0700` root-only directories. The manifest-driven exact-file,
checksum, mode, and ownership validation was then run and passed. This was a
host-side check correction, not an installed-state correction.

## Current gate

The clone is now deliberately armed. Do not insert it into the Pod or power
the Pod yet.

The next step is independent review of this installed-clone evidence. Only
after that review passes may the owner separately authorize Gate D, the
attended recovery-button boot that writes the bounded owner-access policy to
both eMMC rootfs slots. A later normal isolated-network boot remains another
separate gate.
