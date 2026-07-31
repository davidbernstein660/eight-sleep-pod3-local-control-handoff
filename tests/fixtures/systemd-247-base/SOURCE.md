# Generic systemd 247 Target Fixture

This fixture contains only the top-level `*.target` files and target aliases
from Debian's generic amd64 systemd package. It contains no Pod filesystem
material, proprietary unit, device identity, or local configuration.

- Package: `systemd_247.3-7+deb11u8_amd64.deb`
- Distribution: Debian 11 (bullseye security)
- Package URL:
  `https://security.debian.org/debian-security/pool/updates/main/s/systemd/systemd_247.3-7+deb11u8_amd64.deb`
- Package SHA-256:
  `b7e42c41fdceadb25e847c04a48dc5b9ffbf4a50499713efffa4ed6e5fe84004`
- Imported set: 57 regular `*.target` files and 9 target aliases from
  `/lib/systemd/system`
- License and attribution: `COPYRIGHT.debian`

The fixture pins generic target names and dependencies for offline
`systemd-analyze verify` graph lint. The host verifier may be newer than 247,
so this is not a substitute for the completed target-systemd namespace probe.
It also cannot detect a Pod-specific unit-name collision or an external live
enablement link. Those facts must be checked read-only on the Pod during a
separately authorized commissioning preflight.
