# Pod 3 Owner-Access Clone Install and Physical Runbook — 2026-07-27

## Status

This runbook accompanies the source-only owner-access review packet. It is not
authorization to write the clone, power the Pod, or write eMMC.

The sequence has four separate gates:

1. source packet committed and pushed;
2. independent Claude review passes;
3. owner separately authorizes the clone-p1 installation;
4. returned-clone evidence from the eMMC-write boot passes review before the
   first normal/networked boot.

No secret value belongs in Git, chat, terminal transcripts, screenshots, or
review notes.

## What this milestone does

The reviewed recovery boot changes both stock eMMC rootfs slots to the same
access-only policy:

- one owner public key for `rewt`;
- key-only SSH on the existing port 8822;
- owner-only passwordless escalation to root;
- one intended Wi-Fi profile using the permanent hardware MAC;
- local-only NTP, IPv4 DHCP with DHCP-provided DNS ignored, and IPv6
  disabled;
- p3 left unmounted;
- vendor cloud, update, MCU-flash, thermal-control, alternate networking, and
  Bluetooth services masked.

It does **not** install Home Assistant control and does not command pumps,
heaters, valves, or the two subsystem MCUs.

## Gate A — private inputs

Prepare three local files outside the repository:

1. one OpenSSH public-key record;
2. one NetworkManager WPA-PSK keyfile for the intended isolated network; and
3. one file containing only the RFC1918 IPv4 address of the local NTP server.

The Wi-Fi keyfile must be owner-readable only, normally mode `0600`. It must
contain one Wi-Fi connection, one SSID, and one WPA-PSK. The payload builder
removes unrelated settings and forces:

```text
interface-name=wlan0
cloned-mac-address=permanent
mac-address-randomization=1
ipv4.method=auto
ipv4.ignore-auto-dns=true
ipv6.method=disabled
```

Do not paste the SSID, PSK, permanent MAC, private key, or NTP address into a
review message. Reviewers need paths, hashes of reviewed source, and redacted
validation results only.

## Gate B — exact-clone dry run

The exact clone identity remains:

```text
sentinel: CLONE_TOKEN_20260701T084019Z_2a1b2995
disk bytes: 63864569856
disk ID: 0x51a45943
sector-0 SHA-256:
  43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
p1 UUID: 83f23f83-4434-403f-9c23-978a11d92701
p2 UUID: 87346857-ec71-4c82-a76a-f006435fda24
p3 UUID: ef342582-9025-463a-ad78-65f588bbbf65
p4 UUID: 400554cb-10ab-446c-9100-cfcf327df0d9
```

Resolve the actual device name again after every removal/reinsertion. Never
copy `/dev/sdc` from an old session without checking it.

Required host mount state:

- clone p1 mounted `ro,norecovery` at `/mnt/podA`;
- clone p2 unmounted;
- clone p3 mounted `ro,norecovery` at `/mnt/podCage`;
- clone p4 mounted `ro,norecovery` at `/mnt/podStage`;
- whole clone and p1–p4 report kernel `RO=1`.

Run the installer without `--execute`:

```bash
sudo scripts/prepare_pod3_owner_access.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --stage-mount /mnt/podStage \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --mode initial \
  --owner-public-key /private/path/owner-key.pub \
  --wifi-profile /private/path/owner-wifi.nmconnection \
  --local-ntp-ipv4-file /private/path/local-ntp.txt
```

Acceptance:

- it reports `dry-run PASS; no files were written`;
- it reports `initial-ready`;
- no credential or network value appears;
- sector 0 and fstab remain at the pinned hashes;
- all clone devices remain kernel-read-only; and
- p1 remains mounted `ro,norecovery`.

Stop on any other result. Do not add `--execute` to “see if it works.”

## Gate C — independent review and clone-p1 installation

The clean source packet and exact post-review delta have passed independent
review, the actual-input Gate B dry run passed, and independent review of the
Gate B checkpoint cleared Gate C. Obtain a new explicit owner authorization
for the clone write before execute.

Execute uses the same arguments plus:

```text
--execute --i-understand-this-writes-to-clone
```

Only clone p1 is written. The installer:

1. creates root-only audit evidence;
2. builds the complete owner tree at a staging path;
3. disables the completed Stage A capture;
4. installs the recovery isolation masks;
5. installs the reviewed owner unit and sealed tree;
6. writes the owner unit's wants link last;
7. validates the installed state;
8. remounts p1 `ro,norecovery`; and
9. returns the whole clone and p1–p4 to kernel read-only.

An interrupted preparation before the final wants link is inert. A handled
failure while p1 is still writable removes that wants link. If a failure is
reported after p1 has already been relocked, the tool emits a `CRITICAL`
warning that the wants link remains: do not boot; return for review.

After execute, independently recheck the exact sector-0/fstab hashes, mounts,
RO flags, owner source hashes, one-use arm, isolation masks, and systemd graph.
Then unmount p1, p3, and p4 before removing the clone.

Gate C completed under separate owner authorization on 2026-07-27. The
installer exited `0` with no `CRITICAL` output, and every listed independent
post-write check passed. The clone is armed and remains attached read-only
for independent installed-state review. See
`notes/pod3-owner-access-gate-c-install-result-20260727.md`. Do not remove the
clone for Pod use or proceed to Gate D until that review passes and the owner
provides a new explicit authorization.

Independent review of exact checkpoint `b7e126c` and the installed clone then
passed with no blocking correction. The owner subsequently provided separate
authorization for Gate D Pod power and bounded eMMC convergence. Final
pre-removal identity, arm, immutable-boundary, mount, and read-only checks
passed; the clone remains on the laptop until verified unmount.

## Gate D — attended recovery-button eMMC convergence

Prerequisites:

- Claude has passed the installed-clone evidence;
- the owner has separately authorized Pod power and eMMC writes;
- the original SD is physically separate;
- the modified clone is securely latched;
- the Pod is fully dark;
- J10/CP2102N and other fixtures are absent;
- hydraulic containment is ready; and
- no normal/networked boot is allowed yet.

Physical sequence:

1. press and hold the rear **factory reset** button;
2. apply Pod power while continuing to hold it;
3. release at 10 seconds;
4. do not hold past 20 seconds; and
5. observe only—do not press onboard RST, SD/SW4, BOOT, or pairing.

Recovery Wi-Fi, networkd, SSH, Bluetooth, and factory-reset execution are
masked. The runtime first consumes its one-use arm, verifies the backup and
Stage A artifacts, snapshots every managed path from both slots to p4, and
only then opens the bounded eMMC write window.

During each bounded slot write window, the mount intentionally permits
execution so the recovery environment can run five individually pinned stock
target binaries for `visudo`, effective sudo, SSH, host-key, and
NetworkManager validation. It remains `nosuid,nodev`; no normal target
service is started. This accepted trade is detailed in the design.

There is no reliable live completion indicator. Control-board LEDs may go
dark early and are not success evidence. The backup verification, two
filesystem checks, two fixed-path transactions, and final checks can take
several minutes. Treat roughly 5–25 minutes as plausible, but do not infer
failure from timing alone.

Report at:

- 10 minutes;
- 25 minutes if still powered;
- 45 minutes if unchanged; and
- 120 minutes before any intervention.

Do not cut power merely because LEDs are dark. Immediate intervention remains
limited to smoke, electrical smell, abnormal heat, a leak, or unexpected
hydraulic movement.

When directed to end the run, disconnect power and confirm the PSU LED is
dark before removing the clone.

## Gate E — returned-clone evidence

Mount only clone p1 and p4 `ro,norecovery`; keep p2/p3 unmounted unless a
specific read-only check requires p3.

Expect one new nonce-qualified directory under:

```text
/mnt/podStage/eight-pod3-owner-access/
```

Do not order directories by timestamp; the Pod RTC is wrong. Use status
content and nonce.

Success requires all of:

- exactly one new `STATUS_SUCCESS`;
- no competing in-progress or failed marker in that same directory;
- `ACCESS_POLICY_COMPLETE`;
- both `slot-A/rollback/ROLLBACK_READY` and
  `slot-B/rollback/ROLLBACK_READY`;
- both slots' `MUTATION_COMPLETE` and desired-state evidence;
- target `visudo`, effective `sudo -l -U rewt`, `sshd -t/-T`,
  NetworkManager configuration, and host-key fingerprint evidence;
- final `read_only=1` for eMMC, p1, p2, p3, boot0, and boot1;
- final `force_ro=1` for boot0 and boot1;
- `p3_write_attempted=no`, `force_ro_cleared=no`,
  `raw_device_write_attempted=no`, and `mcu_write_attempted=no`; and
- the clone arm moved to `CONSUMED` with the owner wants link absent.

Poweroff is not proof. A fast or slow halt is not proof. The returned files
are authoritative.

Any failure means: do not normally boot. Preserve the clone and p4 evidence,
review the run, and use a newly authorized `--mode repair` re-arm only if the
evidence supports it.

Gate D and Gate E completed on 2026-07-27. Exactly one nonce-qualified run
contains `STATUS_SUCCESS` and `ACCESS_POLICY_COMPLETE`; all listed Gate E
criteria pass locally, the arm is now `CONSUMED`, and both pre-write backup
sets reverify. See
`notes/pod3-owner-access-gate-d-result-20260727.md`. Independent result review
subsequently passed with no blocking correction; see
`notes/claude-review-21e9172-gate-d-disposition-20260727.md`. The sensitive
rollback sets subsequently gained a byte-identical, permission-preserving
second copy on `POD3BACKUP`; see
`notes/pod3-owner-access-gate-d-second-copy-result-20260727.md`. Keep the Pod
off and the returned clone mounted p1/p4 read-only. `POD3BACKUP` is unmounted
and kernel read-only. Do not proceed to Gate F without a separate owner
authorization.

## Gate F — first normal, isolated-network boot

This is a later Tier-3 authorization, not part of the eMMC convergence boot.

**Boot-medium correction, 2026-07-27:** do not follow the earlier instruction
to remove the SD. This exact SD-variant did not complete its control-board boot
sequence without an SD present. The removable SD supplies the observed saved
U-Boot environment even when that environment selects the normal eMMC rootfs.

The labeled original SD has now been identified read-only and matches the
known untouched baseline, including `mmcdev=2`, `mmcblk=2`, and `mmcpart=1`.
Do not use that irreplaceable original for Gate F: a normal U-Boot boot may
update its saved environment, and an accidental rear-button boot would expose
the original unmasked factory-reset path.

The correction in
`notes/gate-f-boot-medium-correction-review-20260727.md` passed two
independent reviews and was separately authorized. The exact 4 KiB
normal-boot environment was then restored onto the already-backed-up,
factory-reset-masked, disarmed modified clone. The postimage is byte-identical
to the pristine source, the full 8 MiB raw-prefix scope check passed, and both
preimages have verified custody on `POD3BACKUP`. See
`notes/pod3-normal-boot-carrier-correction-result-20260727.md`.

The modified clone is now the reviewed Gate F bootloader carrier. Until the
separate Gate F Pod-power authorization:

- do not put the original SD in the Pod;
- do not put the modified clone in the Pod;
- do not power the Pod; and
- do not attempt SSH.

For Gate F, confirm the Firewalla isolation and temporary laptop-to-Pod
TCP/8822 access are active. Insert the reviewed modified-clone carrier,
perform an ordinary power-up with **no button held**, and keep the boot
attended with containment ready.

The first connection is:

```text
ssh -p 8822 rewt@<reserved-local-address>
```

Do not bypass a host-key warning. Compare the presented key against the
private A/B fingerprints captured on p4; matching either known slot key is
acceptable and identifies the booted slot.

First-access acceptance includes:

- key login as `rewt`;
- `sudo -n` succeeds to root without a password;
- the presented Wi-Fi MAC matches the permanent MAC already known to
  Firewalla;
- the Pod is in the intended rule group;
- WAN and vendor-domain traffic remain blocked;
- only the one intended NetworkManager profile is active;
- IPv6 is disabled on that profile;
- time comes from the local numeric NTP address;
- p3 is not mounted;
- Frank, DAC, Capybara, Defibrillator, update, telemetry, Bluetooth, and
  alternate network services are masked/inactive; and
- no pump, valve, fan, heater, or MCU update is commanded.

Both captured slots have zero-byte IPv4 and IPv6 iptables restore files, so
their enabled firewall units install no inbound deny policy for TCP 8822.
`eight-kernel.service` is intentionally retained and only runs `dmesg -W`;
Vector remains masked. If Wi-Fi association fails or is slow,
`NetworkManager-wait-online.service` can wait up to 60 seconds. Do not
interpret that bounded delay as a failed hardening operation or filesystem
damage; use Firewalla presence, SSH, and returned evidence rather than boot
speed.

Only after this gate closes should development of the local Frank-socket
bridge and Home Assistant integration resume.
