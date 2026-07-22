# GitHub Push Scope

Intended commit scope for preserving this live-session work:

Include:

- Sanitized plan and redacted findings.
- Sanitized physical-access audit, hardware bring-up findings, connector map,
  and decoded protocol evidence without raw photos or device secrets.
- Handoff README, primary `START_HERE.md` resume guide, pause status, and physical next-step checklist.
- The three helper scripts in `scripts/`.
- `MANIFEST.sha256`.

Exclude:

- Full forensics report directories.
- Raw board photos, receipts, serial captures, USB serial identifiers, and
  unredacted hardware annotations.
- SD/eMMC images or archives.
- `/etc/shadow` extracts, SSH keys, Wi-Fi credentials, WireGuard configs, provisioning archives, NetworkManager profiles.
- Anything copied from `/mnt`, `/run`, `/media`, or attached backup drives.

Preferred GitHub repo visibility: private.
