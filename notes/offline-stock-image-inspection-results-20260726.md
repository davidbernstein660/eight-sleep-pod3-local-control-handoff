# Offline Stock-Image Inspection Results

## Disposition

**PASS for bounded read-only inspection. No device or backup was modified.**

The inspection answered the named Q1–Q8 questions far enough to select the
next design direction. Both backup devices remained kernel read-only. The
compressed image was never mounted. Small ranges and two disposable sparse
partition images were written only to RAM-backed `/tmp`, then read with
`debugfs`; no journal was replayed.

Private credentials and identity were not printed or committed. Wi-Fi values,
password hashes, SSH private keys, device IDs, labels, and certificates remain
only in the private backup/scratch evidence.

## Executive Findings

- The saved U-Boot environment is on the removable SD, not inside the eMMC
  image at `0x400000`.
- Capture-time active rootfs was slot A/p1. Slot B/p2 is a complete bootable
  fallback with a different stock build.
- Both slots have the same privacy and access problems. Hardening only A would
  allow automatic rollback into unhardened B.
- Both slots map Frozen to `/dev/ttymxc2` and Sensor to `/dev/ttymxc0`.
- Both slots start `frankenfirmware`, which contains local Frozen/Sensor
  payloads and automatic version-dependent firmware-update paths.
- Stock normal-boot SSH does not provide owner access. Root is locked and
  forbidden, `rewt` has no discovered sudo grant, and neither slot contains
  any authorized-key file.
- The persistent partition has one WPA-PSK profile for `wlan0`, DHCP for IPv4
  and IPv6, and three SSH host-key pairs. No `provisions.tgz`, `wg0.conf`, or
  `machine.json` was present in its convenience archive.
- `defibrillator` forces public DNS, treats lack of public connectivity as a
  failure, and normally reboots after about five minutes offline.
- The stock persistent path can fsck, mount with `discard`, and reformat eMMC
  p3 after an fsck result it does not accept.
- The vendor DAC source discloses a simple local Unix-socket protocol to
  Frank. A small local bridge can replace the cloud-facing DAC while retaining
  stock thermal/subsystem logic.

## Q1 — Boot Environment and Console

The first 8 MiB of the eMMC image was streamed to disposable scratch:

```text
size:    8388608 bytes
SHA-256: fc69f26b07763ddbbf84a2f434760c8f1334fd4eea397833510f962b221c3257
```

The candidate 4 KiB environment range at eMMC offset `0x400000` is entirely
zero:

```text
SHA-256: ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7
```

That is the known hash of 4096 zero bytes. Therefore the recovery
`fw_env.config` path does not identify an environment stored at the same
offset on eMMC.

The boot container contains embedded/default U-Boot strings, including:

```text
baudrate=115200
bootdelay=1
console=undefined
fdt_file=imx8mm-var-som-symphony-eight.dtb
mmcpart=1
bootlimit=3
setconsole -> ttymxc3,115200
altbootcmd -> toggle mmcpart 1/2, clear bootcount, saveenv, run bootcmd
```

These are compiled defaults, not saved runtime values. This distinction is
load-bearing.

Earlier direct reads of the modified clone before its first recovery-button
boot decoded saved values:

```text
mmcdev=2
mmcblk=2
mmcpart=1
mmcautodetect=no
```

That first button boot then changed the clone's raw 4 KiB environment sector
to `mmcdev/mmcblk=1`. The eMMC sector is zero while the SD sector changed and
decoded successfully, so the saved environment backend for this unit is the
removable SD.

No saved `silent` variable was found in the earlier clone audit. Together with
the embedded `setconsole`, this supports a normal kernel console on
`ttymxc3,115200`. It still does not identify a physical carrier connector.

Limit: the untouched original SD's current environment was not re-read in this
phase. Read it independently before any future environment edit.

## Q2 — A/B State and Rollback

Both rootfs partitions are structurally bootable:

```text
slot A / p1:
  label A
  rat version 056e311771ac0279f4f236aee156fbf32a8c63c8
  build epoch 2026-03-17T21:19:00Z
  kernel Image.gz -> Image.gz-5.4.127+g19417d4a6bd6
  mount count 20210
  lifetime writes 23 GB

slot B / p2:
  label B
  rat version e0eabbaf6fe3046c7dbca5f4348d9add6a13e701
  build epoch 2026-02-23T22:38:54Z
  kernel Image.gz -> Image.gz-5.4.127+g8ddef6270a7d
  mount count 3
  lifetime writes 9 GB
```

Both contain a kernel, DTB, `/sbin/init`, systemd, a multi-user default target,
and the same enabled high-impact service set. The earlier saved
`mmcpart=1`, combined with A's much heavier use, establishes A as the active
slot at capture time with high confidence.

The builds are not identical. Notable differences include
`frankenfirmware`, `defibrillator.sh`, `machine.json`, and one Sensor-G0
payload. Both nevertheless retain the same automatic MCU-update and offline
reboot behaviors.

### Named A/B Decision

**Harden both slots and retain rollback.**

Do not disable fallback or make B unbootable merely to simplify privacy.
Those choices sacrifice a useful recovery layer. Apply equivalent access,
network, telemetry, update, MCU-write, and safety policies to both A and B.
Every future slot update must be hardened offline before it can become a
rollback target.

## Q3 — Owner Access

Both slots have the same effective SSH policy:

```text
Port 8822
ListenAddress 0.0.0.0
PermitRootLogin no
PasswordAuthentication no
ChallengeResponseAuthentication no
UsePAM yes
AllowUsers rewt
AuthorizedKeysFile /etc/ssh/authorized_keys .ssh/authorized_keys
```

Account state in both slots:

```text
root: uid 0, /bin/sh, password locked
rewt: uid 1001, /bin/sh, password hash present
```

No owner-capable authorized key exists at any checked location in either
slot:

```text
/etc/ssh/authorized_keys
/home/rewt/.ssh/authorized_keys
/root/.ssh/authorized_keys
```

No `rewt` sudo rule was found. The only relevant explicit sudo rule was the
ordinary root rule.

This corrects an earlier scope error: three vendor keys exist in the recovery
SD rootfs, but not in either captured stock eMMC slot. A normal-boot access
plan therefore does not need to remove those three keys from stock eMMC.

Follow-up resolved the `sshd_config_readonly` question:

- `sshd.socket` listens on 8822 and invokes socket-activated `sshd -i`;
- no `-f` option is present and `/etc/default/ssh` is absent;
- normal `/etc/ssh/sshd_config` is therefore authoritative; and
- `sshd_config_readonly` has the same access policy and differs only by
  selecting host keys under `/var/run/ssh`.

The access design remains a reviewed choice between:

- owner key for `rewt` in both slots, retaining `PermitRootLogin no` and
  adding a deliberate owner-only privilege path; or
- key-only direct root with a per-user-only key lookup and no global
  authorized-key path.

Either choice must keep port 8822 reachable only from the administration
trust boundary and must remove the global authorized-key path from effective
policy. No such change has been made.

Do not ignore an SSH host-key mismatch. Record the intended final host-key
fingerprints privately before first connection.

## Q4 — Network and Privacy

The p3 convenience archive contains one NetworkManager profile:

```text
type=wifi
interface-name=wlan0
key-mgmt=wpa-psk
ssid present, value suppressed
psk present, value suppressed
IPv4 method=auto
IPv6 method=auto
```

The profile omits an explicit `autoconnect` setting, so normal NetworkManager
default behavior must be treated as autoconnect enabled.

Both slots contain NetworkManager 1.30.4 with empty NetworkManager `conf.d`
directories. The saved profile has no `mac-address`, `cloned-mac-address`,
`assigned-mac-address`, or MAC-randomization setting. Because the owner's
Firewalla isolation is keyed to the historically observed device MAC, the
future payload must explicitly set:

```text
cloned-mac-address=permanent
```

Both slots also contain an SSID-less `key_mgmt=NONE` network block in
`/etc/wpa_supplicant.conf`, with no `mac_addr` setting. Its current use by
normal startup was not proven, but it must be removed before a networked boot
because it is an association path outside the Firewalla boundary.

The rootfs config directs NetworkManager to:

```text
[keyfile]
path=/persistent/system-connections/
```

Normal network access therefore depends on mounting eMMC p3 at
`/persistent`. The stock mount path is unsafe for a first modified boot:

- `persistent-manager.sh` hardcodes `/dev/mmcblk2p3`;
- it runs `e2fsck -p`;
- on an unaccepted result it runs `mkfs.ext4`;
- it starts `persistent.mount`; and
- that mount unit has an fsck requirement and options
  `nofail,noatime,discard`.

Both slots enable:

```text
NetworkManager
systemd-networkd
systemd-resolved
systemd-timesyncd
variscite-wifi
defibrillator
swupdate and swupdate.socket
vector
jetstream-uploader
nats-server
dac
frank
capybara
persistent-manager
sshd.socket
```

Privacy-relevant behavior:

- DAC connects by TLS to `device-api.8slp.net:5684`.
- `swupdate` is enabled and uses vendor update configuration.
- Vector ingests the journal and local NATS metrics and has AWS Kinesis
  sinks.
- `defibrillator` probes public services, rewrites the Wi-Fi profile's DNS to
  `1.1.1.1` and `8.8.8.8`, and normally reboots after approximately five
  minutes without public connectivity.
- `systemd-timesyncd` has no explicit server override and contains compiled
  Google time fallbacks.
- The local NATS broker listens only on `127.0.0.1:4222`.

The persistent archive contains three SSH host-key pairs but no WireGuard
configuration or provisioning archive. Treat all six host-key files and the
Wi-Fi profile as secret.

The owner reports that existing Firewalla MAC-scoped rules have produced
millions of blocked Eight Sleep-domain flows over more than a year. That
history validates the firewall behavior, not the future modified profile. The
first boot must prove that the permanent MAC still maps to the same Firewalla
group and DHCP reservation.

See `notes/firewalla-network-state-and-device-gates-20260726.md` and
`notes/isolated-network-validation-checklist-20260726.md`.

## Q5 — Automatic STM32 Writes

Both slots enable:

```text
frank.service
ExecStart=/opt/eight/bin/frankenfirmware
```

No command-line opt-out is present. Both binaries contain:

- all local Frozen/Sensor payload paths;
- current-version queries;
- `SubsysFirmwareUpdate.cpp`;
- explicit `Update to FW` branches for Frozen and Sensor; and
- `no firmware update, starting fw anyway` branches.

The Frozen and principal Sensor payloads are identical across A/B; one
Sensor-G0 payload and the Frank binaries differ between builds.

Conclusion: an ordinary boot can write a subsystem MCU when its observed
version does not match the bundled image. WAN is not required because the
payloads are local. The current MCU versions are not in the filesystem
backup, so a no-write outcome cannot be proven offline.

Before any normal boot, prevent stock Frank from entering this path. A later
review must choose a reversible method that still allows read-only version
discovery and eventual safe thermal service.

## Q6 — Frozen/Sensor Mapping

Both builds independently resolve the local mapping:

```text
Frozen: /dev/ttymxc2
Sensor: /dev/ttymxc0
```

This supersedes contradictory public descriptions for this unit. J10's two
38400-baud directions are therefore the Frozen `/dev/ttymxc2` link.

The configuration also records 38400 baud for relevant subsystem bootloaders
and 115200 baud for their normal firmware paths.

## Q7 — Thermal Safety and Local-Control Path

Frank contains:

- `heatTimeL` and `heatTimeR`;
- a `TemperatureScheduler` implementation;
- a log path stating a side is turned off due to timeout; and
- target-temperature command handling.

The exact maximum duration was not recoverable from strings and must not be
invented.

More importantly, the vendor DAC TypeScript source is present. It documents
the local interface:

```text
socket: /persistent/deviceinfo/dac.sock
message terminator: two newline characters
function request: command number, newline, argument
state request command: 14
state polling in DAC: once per second
```

Relevant command numbers include:

```text
1  SET_TEMP
9  HEAT_LEFT
10 HEAT_RIGHT
11 LEVEL_LEFT
12 LEVEL_RIGHT
13 PRIME
14 PLEASE_SEND_VARIABLES
18 STOP_PRIME
```

The included vendor tester calls `HEAT_LEFT` with argument `7200`, strongly
indicating a finite duration in seconds. Frank exposes the remaining
`heatTimeL/heatTimeR` values.

This supports a privacy-first architecture:

1. keep the stock Frozen/Sensor hardware layer;
2. disable the cloud-facing DAC;
3. run a small local bridge implementing the documented Frank socket;
4. expose only a bounded local API/MQTT surface to Home Assistant; and
5. enforce conservative finite durations, renewals, range limits, state
   checks, and an independent stop path.

No bridge or thermal command has been built or run. Dynamic protocol tests,
temperature limits, restart behavior, and a deadman acceptance test remain
mandatory before actuation.

## Q8 — Restore

A feasible restore path exists but no restore payload is installed. The
design is recorded in:

```text
notes/emmc-restore-design-20260726.md
```

It restores from clone p4 or the verified secondary copy, validates the exact
compressed and raw hashes, writes only a uniquely identified eMMC of the
captured size, and verifies a complete target reread. It also treats the
removable-SD U-Boot environment as a separate recovery object.

The design is not authorization and contains no ready-to-run destructive
command.

## Next Recommendation

The next persistent milestone should be an **access-only hardened boot**, not
Home Assistant actuation:

1. prepare equivalent hardening for both A and B;
2. install owner-only `rewt` SSH access;
3. retain A/B rollback but make both slots privacy-equivalent;
4. replace the p3 fsck/format path with a reviewed read-only first-access
   mount;
5. disable Frank, DAC, Capybara, defibrillator, swupdate, Vector,
   jetstream-uploader, and other vendor egress/actuation services;
6. explicitly preserve the permanent Wi-Fi MAC, remove the open profile, and
   use only the owner's validated Firewalla-managed path and local NTP;
7. prepare a disabled-by-default, bounded access-repair recovery path; and
8. boot attended with hydraulics contained and no thermal daemon running.

That future work is Tier 2/Tier 3. It requires a bounded implementation,
independent review, and new explicit authorization.
