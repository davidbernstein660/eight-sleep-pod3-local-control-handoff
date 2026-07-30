# Privacy and Update Policy

> **Durable policy, historical status section.** The privacy requirements
> below still apply. For current device state, architecture, and work order,
> use `START_HERE.md` and `docs/frank-local-control-plan.md`.

## Status

This document is a project requirement and acceptance gate. Reviewed
neutralization is now installed on both stock rootfs slots, and Gate F
live-verified it on slot A: owner-only SSH, permanent-MAC Firewalla
isolation, private synchronized NTP, no IPv6/DNS path, unmounted p3, and all
reviewed cloud/update/telemetry/Bluetooth/thermal masks passed. Frank never
started and neither subsystem UART was opened. See
`notes/gate-f-first-normal-boot-result-20260727.md`.

This closes access-only commissioning, not the complete policy. No local
thermal controller or Home Assistant integration exists, safe failure
behavior has not been experimentally characterized, and the slot-B rollback
boot remains to be tested later.

## Required Outcome

The completed system must:

- provide its intended local control and monitoring with WAN access physically
  or firewall blocked;
- require no Eight Sleep account, mobile application, cloud API, vendor DNS,
  vendor VPN, or externally hosted authentication service;
- send no sleep, occupancy, temperature, device, diagnostic, usage, crash,
  log, or identity data outside the owner's local network;
- expose no inbound service to the public internet;
- accept control only from explicitly authorized local systems;
- retain no vendor-controlled remote shell, support tunnel, reverse
  connection, or privileged vendor SSH path;
- perform no automatic update check, release poll, analytics call, telemetry
  upload, or crash-report submission; and
- remain safely controllable or fail safely when every WAN route is absent.

Local data exchange with the owner's Home Assistant, local message broker,
local DNS, and local time source is allowed only to the minimum extent required
for operation. Home Assistant retention and backup policy remains under the
owner's control.

## Time Without Internet

Correct local time is a safety requirement for scheduled thermal actions, but
it must not require public NTP:

- provide a named local NTP/chrony source, such as the router or a trusted Home
  Assistant-side host;
- configure that source explicitly;
- remove or neutralize `systemd-timesyncd` public fallback servers and any
  DHCP-supplied public NTP source;
- expose clock-sync state locally;
- reject scheduled heating/cooling until time is confirmed synchronized; and
- define safe behavior if the local time source disappears.

The recovery run directly demonstrated the problem: without a trustworthy
source, the Pod reused an incorrect 2021 clock.

## Network Boundary

Privacy must not depend only on modifying closed vendor software. Use defense
in depth:

1. Enforce isolation with either a dedicated VLAN/SSID or a proven,
   equivalently strict per-device firewall policy.
2. Deny WAN egress by default at the router/firewall.
3. Do not configure port forwarding, UPnP exposure, or cloud relay access.
4. Allow only named local destinations and ports required for Home Assistant,
   a local broker, local DNS, and local NTP.
5. During commissioning, log denied egress and capture enough traffic to prove
   the allowlist is complete and no unexpected destination is reached.
6. Keep the network block in place even after vendor services are disabled, so
   a restored file, failed update, or overlooked daemon cannot exfiltrate.

The selected implementation is the owner's existing Firewalla device/group
policy keyed to the Pod's permanent Wi-Fi MAC. Its long-lived flow history
reportedly shows millions of blocked Eight Sleep requests. This is accepted in
place of a VLAN, subject to two load-bearing device requirements:

- explicitly use `cloned-mac-address=permanent`, because a randomized or
  stable-cloned MAC would create an unmanaged Firewalla identity; and
- remove every open or unintended Wi-Fi profile, because an association whose
  traffic does not cross the owner's Firewalla is outside its protection.

The Pod must not be placed temporarily on an unrestricted path merely to make
initial setup easier. See
`notes/firewalla-network-state-and-device-gates-20260726.md`.

### Planned Pod-Local Egress Allowlist

Firewalla remains the primary external WAN boundary because a privileged
process on the Pod cannot rewrite it. A second persistent Pod-local outbound
allowlist is nevertheless required before privacy commissioning is called
complete.

Implement it only after the final Home Assistant, MQTT, local NTP, optional
local DNS, and administration endpoints are known and reserved. The intended
sequence is:

```text
HA telemetry proven
-> bounded HA control proven while Firewalla remains enforced
-> exact local endpoint/port inventory frozen
-> Pod-local egress allowlist reviewed and installed
-> reboot/rollback/network-loss acceptance
-> unattended-use eligibility
```

The policy should default-deny outbound traffic and permit only what the
reviewed local design needs, including:

- loopback;
- established/related replies, including responses on the owner SSH
  connection;
- DHCP traffic required to obtain the reserved local address;
- the exact MQTT broker address and selected authenticated port;
- the exact local NTP source;
- an exact local DNS source only if numeric addressing is not retained; and
- any separately justified local diagnostic destination and protocol.

Do not replace this with a broad “allow RFC1918” rule. Validate both IPv4 and
IPv6 behavior even though the current Wi-Fi profile disables IPv6.

Deployment is a persistent Tier-2 change, not an ad hoc shell command. It
must:

- use the target's actual iptables/systemd versions;
- preserve before-state and complete rollback artifacts for both A/B slots;
- stage rules with a timed automatic rollback unless SSH and broker checks
  pass;
- activate early enough on boot that vendor or restored processes do not get
  an unfiltered startup window;
- keep Firewalla's WAN deny in place throughout;
- prove direct public-IP traffic fails, not merely public DNS;
- prove HA/MQTT, NTP, DHCP, and owner administration still work;
- test broker loss, Wi-Fi reconnect, reboot, and A/B fallback; and
- fail closed without creating a reboot loop or an unsafe stale-control
  condition.

The Pod-local allowlist reduces the consequence of an accidental Firewalla
policy lapse. It does not justify restoring vendor services or treating a
root-compromised Pod as trustworthy, and it does not replace the external
Firewalla boundary.

## On-Device Neutralization

After the stock image is inspected and exact service names are known, the
reviewed access plan should:

- disable vendor telemetry, analytics, journal shipping, cloud agents, update
  checkers, remote-support daemons, reverse tunnels, and VPN services;
- prevent an offline-health daemon from reboot-looping the Pod solely because
  public internet targets are unreachable;
- remove or deny every existing non-owner privileged login key without
  accidentally removing the owner's recovery path;
- install an owner-only authentication path with unique local credentials;
- avoid storing Wi-Fi secrets, SSH private keys, provisioning archives, or
  device identity in Git;
- preserve only the local services needed for safe thermal control; and
- record exact rollback files and before/after hashes for every persistent
  change.

Prefer disabling and isolating a component over deleting it until a tested
rollback exists. Remove it later only when its dependencies and safety role
are understood.

Radio privacy is broader than IP egress. The short Stage A recovery capture
masks Wi-Fi/IP networking and SSH but leaves recovery Bluetooth setup,
BlueZ/BlueZ-ALSA, and OBEX activation paths intact. That bounded exposure is
accepted only for the reviewed capture boot. Before the access-hardening boot
or persistent normal operation, inventory and suppress Bluetooth/OBEX
services, aliases, and wants in the relevant image unless an explicitly
reviewed local function requires them. Do not pair the Pod during recovery.

Scope correction: the recovery SD rootfs has a global
`/etc/ssh/authorized_keys` containing three existing vendor keys by comment,
including `eng@eightsleep.com`. Neither captured stock eMMC slot has an
authorized-key file at any configured path. The recovery keys therefore do not
create a vendor-key trap in stock A/B. A normal-boot access plan must ensure
that every effective key location contains only the owner's intended key; a
per-user-only path is useful defense in depth but is not required merely
because the recovery image has a global file. The implemented review
candidate uses an owner key for `rewt`, retains `PermitRootLogin no`, replaces
the historical password field with an unknown generated SHA-512 crypt value
so PAM does not treat the account as locked, and grants only `rewt`
passwordless escalation to root through the existing `50-rewt` sudoers path.
Target `sshd`, `sudo`, and `visudo` validation passed against disposable
overlays of both exact stock slots. The exact source and post-review
hardening delta passed independent review. An actual-input sealed payload was
built only inside protected volatile scratch for the no-write dry run and was
removed by cleanup. Nothing is installed or armed, and execution remains
unauthorized.
If recovery networking is ever enabled, its three existing keys must not
become an accepted login or root path.

## A/B Privacy Boundary

Both eMMC rootfs slots are complete bootable stock systems. U-Boot has
`bootlimit=3` and an alternate boot path that changes `mmcpart` between slots.
At capture time A/p1 was active with high confidence; B/p2 was a lightly used
but bootable fallback.

The selected policy is **harden both slots and retain rollback**:

- apply equivalent access, network, telemetry, update, MCU-write, and safety
  controls to A and B in the same offline pass before either can boot on a
  network;
- preserve per-slot before/after hashes rather than copying across different
  stock builds;
- do not make B unbootable merely to simplify privacy;
- do not allow a stock or newly updated slot to become the automatic fallback
  until the same hardening has been applied and verified offline; and
- include a rollback boot in privacy acceptance testing.

Hardening only the active slot is prohibited because automatic rollback could
silently restore cloud-capable stock behavior.

## Home Assistant Boundary

The controller should expose the smallest practical local interface:

- read-only telemetry first;
- authenticated local commands second;
- explicit hard temperature and duration limits;
- watchdog and fail-safe off behavior;
- no arbitrary command execution through Home Assistant;
- no unauthenticated HTTP or MQTT listener;
- no Home Assistant cloud dependency; and
- no automatic discovery broadcast beyond the dedicated local segment unless
  explicitly needed.

MQTT, an ESPHome-compatible local API, or a narrow custom integration remain
implementation choices. Privacy and safety requirements apply equally to all
three.

The telemetry/control commissioning sequence is defined in
`docs/local-control-commissioning-plan.md`. In particular:

- bundled MCU payloads are possible recovery inputs, not a proven MCU
  rollback path;
- a bridge-loss test does not by itself locate the deadman in the bridge,
  Frank, or an STM32;
- a smart plug is an emergency stop rather than the routine response to a
  brief broker/network outage; and
- any MQTT thermal command must be non-retained, finite-lived, and
  non-replayable.

## Update Policy

The owner's observation that the Pod has had no Internet access for more than
a year justifies a version and vulnerability inventory; it does not justify
reconnecting stock firmware or blindly applying a vendor image. The captured
slots report build epochs in February and March 2026. Those filesystem values
must be inventoried, but they do not by themselves prove when or how the unit
last contacted a vendor service.

The default decision is **do not install vendor updates**. This platform uses
an A/B rootfs and SWUpdate-style system images; a vendor update must be treated
as capable of replacing the root filesystem wholesale, overwriting local
hardening, and restoring cloud, telemetry, keys, and remote-access services.
It is not treated as a routine package patch. Any future vendor image requires
a fresh re-derivation and revalidation of every privacy and safety change.

Default update flow:

1. The Pod remains WAN-blocked.
2. A separate trusted workstation checks upstream sources only when the owner
   requests it.
3. Pin the exact version, source commit, package hash, and signature when one
   exists.
4. Review the diff, dependencies, build process, network behavior, and
   migration steps.
5. Build from source reproducibly where practical, or retain the exact
   verified binary artifact and its provenance.
6. Transfer the reviewed artifact to the local network or removable media.
7. Take or confirm a current rollback snapshot before installation.
8. Apply one bounded update at a time, verify local-only behavior, and retain a
   tested rollback.

Automatic download or installation on the Pod is prohibited. A later local
tool may make the manual flow convenient by:

- displaying the currently installed version;
- accepting a locally supplied signed/hash-pinned update bundle;
- verifying it before installation;
- showing a local Home Assistant notification; and
- supporting one-command rollback.

That tool must not contact an external release API itself.

Vendor firmware, bootloader, kernel, or STM32 updates require a higher gate
than ordinary local-controller updates. Apply one only when a specific safety,
security, or hardware-compatibility benefit is identified, the package can be
inspected sufficiently, a fresh backup exists, and restoration of cloud or
telemetry behavior has been addressed.

## Secret Backup Artifacts

The raw/compressed eMMC image, cage archive, decompressed working image, and
any extracted filesystem contain or may contain:

- password hashes;
- Wi-Fi credentials;
- SSH host and authorization keys;
- VPN/provisioning material;
- device identity and serial data;
- historical operational logs; and
- user-associated or biometric-adjacent data.

Treat every complete or partial copy as secret material:

- never commit it to Git or paste its contents into review messages;
- prevent automatic cloud backup or desktop indexing;
- keep it on physically controlled storage;
- for the planned long-term SSD mirror, encrypt the **whole volume** with
  reviewed LUKS rather than selectively encrypting individual folders;
- decide and test recoverable passphrase custody before creating that volume:
  the only copy must never live in an ephemeral Linux-live session, and its
  recovery secret must be stored separately from the encrypted SSD;
- use owner-only filesystem permissions; and
- delete temporary extracts securely when they are no longer needed, subject
  to the limitations of flash-media erase.

Selective encryption of the Gate D rollback directory would not materially
improve the current threat model: the same unencrypted `POD3BACKUP` volume
already contains the complete eMMC image, cage, credentials, host keys, and
network state. The correct future protection boundary is therefore the whole
archive volume. Until that migration is deliberately designed, physical
custody, root-only modes, unmounting, and kernel read-only locks are the
accepted controls.

Hashes, sanitized geometry, package versions, and redacted findings may enter
the private handoff repository. Credentials, keys, profiles, raw images, and
unredacted logs may not.

## MCU Firmware Safety Gate

Read-only inspection of both stock eMMC rootfs slots confirms:

```text
/opt/eight/bin/frankenfirmware
/opt/eight/lib/subsystem_updates/firmware-frozen.bbin
/opt/eight/lib/subsystem_updates/firmware-sensor.bbin
```

Both slots enable `frank.service` with
`ExecStart=/opt/eight/bin/frankenfirmware`. Targeted binary inspection found
current-version queries, local Frozen/Sensor payload paths, and explicit
version-dependent firmware-update branches. Therefore a normal boot can flash
either subsystem MCU on a detected version mismatch without WAN access.

The current MCU versions and currently running MCU firmware are not present in
the filesystem backup. The bundled `.bbin` files are update payloads, not
backups of the controllers' present contents. MCU readout protection or
another access limitation may make an after-the-fact dump impossible; that
state is untested. An automatic flash is therefore potentially irreversible
with no rollback artifact and is the highest-severity persistent-write path
found so far.

For the first owner-access boot, mask `frank.service` outright in both slots.
Do not infer missing-payload behavior by renaming files or hiding the update
directory during a boot with no proven shell. No thermal daemon is needed to
prove SSH. After access is established, read live versions without writing and
design a separately reviewed long-term method that permits thermal operation
while preventing automatic MCU updates. No STM32 write is authorized merely
because the vendor payload is present.

## Acceptance Tests

Before calling the project privacy-complete:

- cold boot with WAN physically blocked;
- obtain owner access without a vendor service;
- operate every supported Home Assistant control locally;
- observe telemetry for a representative period;
- verify no unexpected DNS query or non-local connection succeeds;
- confirm both Firewalla and the persistent Pod-local egress policy deny
  direct public-IP and DNS-based egress;
- confirm firewall logs and a packet capture agree with the exact local
  destination/port allowlist;
- confirm vendor SSH keys and remote-support paths cannot authenticate;
- confirm a normal boot cannot unexpectedly flash either STM32;
- confirm loss of Home Assistant, broker, Wi-Fi, or local DNS causes a bounded
  safe state rather than uncontrolled heating/cooling or reboot loops;
- reboot and verify all privacy controls persist;
- restore from rollback evidence in a non-destructive test where practical;
  and
- install one locally supplied test update and roll it back without granting
  the Pod WAN access.

## Current Evidence Boundary

The completed eMMC **user-area** backup and cage archive have passed integrity
review. A later read-only Stage A run captured and independently reread both
separate 4 MiB boot regions and EXT_CSD while retaining `force_ro=1` and
kernel RO. Boot0 and boot1 are entirely zero; `PARTITION_CONFIG=0x00` enables
neither one. RPMB is an authenticated 4 MiB region and remains outside
ordinary imaging.

This supports a same-device user-area restore for the captured boot
configuration without write-enabling boot0/boot1. It does not claim
replacement-eMMC provisioning or RPMB cloning. Independent review passed.
The exact raw Stage A result now has a verified second copy on
`POD3BACKUP`.

This restore conclusion is conditional on the captured device state. After
any vendor update or operation capable of changing eMMC boot configuration,
recapture EXT_CSD and boot0/boot1 read-only before relying on a user-area-only
restore. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md` and
`notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`.

Bounded read-only inspection found one saved WPA-PSK NetworkManager profile
for `wlan0`, with DHCP/automatic addressing, plus three SSH host-key pairs.
Secret values were suppressed and were not printed, committed, or used. The
archive did not contain `provisions.tgz`, `wg0.conf`, or `machine.json` under
the checked paths; do not assume another Pod's cage layout applies to this
unit.

A verified second compressed copy now exists on `POD3BACKUP`, satisfying the
two-device custody gate. Keep clone p4 as an independent source. Because the
SanDisk previously disconnected during larger sustained operations, do not use
it as the only long-term copy or as a general decompression workspace; use a
reliable SSD for that later role.

The full sanitized inspection result is
`notes/offline-stock-image-inspection-results-20260726.md`. The owner-managed
network must pass
`notes/isolated-network-validation-checklist-20260726.md` before the first
modified normal boot.
