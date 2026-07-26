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
- `MANIFEST.sha256`.

Exclude:

- Full forensics report directories.
- Raw board photos, receipts, serial captures, Pod/device identity serials, and
  unredacted hardware annotations. The CP2102N fixture identifier used to bind
  the capture tool to the tested adapter is allowed.
- SD/eMMC images or archives.
- `/etc/shadow` extracts, SSH keys, Wi-Fi credentials, WireGuard configs, provisioning archives, NetworkManager profiles.
- Anything copied from `/mnt`, `/run`, `/media`, or attached backup drives.

Preferred GitHub repo visibility: private.
