# GitHub Push Scope

Intended commit scope for preserving this live-session work:

Include:

- Sanitized plan and redacted findings.
- Sanitized physical-access audit, hardware bring-up findings, connector map,
  and decoded protocol evidence without raw photos or device secrets.
- Sanitized measurement procedures, corrected sweep results, and capture
  tooling without raw serial captures.
- Handoff README, primary `START_HERE.md` resume guide, pause status, and physical next-step checklist.
- The helper scripts in `scripts/`.
- Non-device mock and rendered-template safety tests in `tests/`.
- Sanitized, disabled-until-installed recovery service-unit sources. A unit
  file in Git does not authorize installing or enabling it on physical media.
- The exact 512-byte pre-p4 clone sector 0 encoded as base64 and its matching
  `sfdisk` dump in `recovery/`. This narrowly scoped recovery evidence was
  inspected before commit and contains only generic MBR bootstrap code, the
  already documented disk ID, and partition geometry.
- `MANIFEST.sha256`.

Exclude:

- Full forensics report directories.
- Complete or partial SD/eMMC images, compressed image files, cage archives,
  backup run directories, decompressed working images, and extracted
  filesystems. Treat all of them as secret material even when stored only for
  inspection.
- Raw board photos, receipts, serial captures, Pod/device identity serials, and
  unredacted hardware annotations. The CP2102N fixture identifier used to bind
  the capture tool to the tested adapter is allowed.
- `/etc/shadow` extracts, SSH keys, Wi-Fi credentials, WireGuard configs, provisioning archives, NetworkManager profiles.
- Anything copied from `/mnt`, `/run`, `/media`, or attached backup drives,
  except the two explicit inspected 512-byte-sector/partition-table recovery
  artifacts allowed above.

Preferred GitHub repo visibility: private.
