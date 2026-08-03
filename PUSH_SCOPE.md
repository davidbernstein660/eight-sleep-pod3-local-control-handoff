# GitHub Push Scope

Intended commit scope for preserving this live-session work:

Include:

- Sanitized plan and redacted findings.
- Sanitized physical-access audit, hardware bring-up findings, connector map,
  and decoded protocol evidence without raw photos or device secrets.
- Sanitized measurement procedures, corrected sweep results, and capture
  tooling without raw serial captures.
- Handoff README, primary `START_HERE.md` resume guide, pause status, and
  physical next-step checklist.
- `docs/operations-runbook.md`. It records procedure, fixed output
  vocabulary, and protected file paths only; it contains no credential,
  key material, broker address, or device identity.
- The sanitized telemetry-only MQTT contract, cross-repository valid/invalid
  payload fixtures, host-only contract tests, and review packets. They
  contain no broker address, credential, hardware identity, raw UART frame,
  or Home Assistant runtime state.
- The helper scripts in `scripts/`.
- Sanitized MQTT/Home Assistant adapter source, discovery contract, disabled
  unit source, broker socket doubles, and host-only tests. They contain no
  deployed broker address, account identity number, password, or live ACL.
- Non-device mock and rendered-template safety tests in `tests/`.
- The pinned non-Pod systemd-247 generic target-only test fixture, package
  provenance, and license in `tests/fixtures/systemd-247-base/`.
- Sanitized, disabled-until-installed recovery service-unit sources. A unit
  file in Git does not authorize installing or enabling it on physical media.
- Deterministic owner-access templates, the secret-safe payload builder,
  fixed-path A/B transaction/rollback source, one-shot recovery runtime,
  dry-run-first clone installer, dummy-fixture tests, sanitized design,
  physical runbook, and review packet. These sources contain no actual owner
  public key, SSID, PSK, local NTP address, generated password field, or
  device MAC. Protected local paths and hashes of non-repository gate files
  may be pinned, but literal owner-key fingerprints remain excluded.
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
- `/etc/shadow` extracts, actual SSH key material (including public owner
  keys), literal owner-key fingerprints or other identifying key-derived
  values, Wi-Fi credentials, generated payload directories, local NTP
  addresses, device MAC addresses, MQTT broker addresses/credentials/live ACL
  exports, WireGuard configs, provisioning archives, and actual
  NetworkManager profiles. The committed profile-related files are
  non-secret static policy templates only.
- Anything copied from `/mnt`, `/run`, `/media`, or attached backup drives,
  except the two explicit inspected 512-byte-sector/partition-table recovery
  artifacts allowed above.

Preferred GitHub repo visibility: private.
