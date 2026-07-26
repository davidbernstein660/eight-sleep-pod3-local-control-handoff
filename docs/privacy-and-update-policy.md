# Privacy and Update Policy

## Status

This document is a project requirement and acceptance gate. It does not claim
the current stock Pod satisfies the policy. The verified stock image may still
contain vendor network profiles, credentials, telemetry agents, remote-access
services, and cloud dependencies; it must remain offline until those are
inventoried and a reviewed neutralization plan exists.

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

1. Put the Pod or replacement controller on a dedicated local VLAN/SSID.
2. Deny WAN egress by default at the router/firewall.
3. Do not configure port forwarding, UPnP exposure, or cloud relay access.
4. Allow only named local destinations and ports required for Home Assistant,
   a local broker, local DNS, and local NTP.
5. During commissioning, log denied egress and capture enough traffic to prove
   the allowlist is complete and no unexpected destination is reached.
6. Keep the network block in place even after vendor services are disabled, so
   a restored file, failed update, or overlooked daemon cannot exfiltrate.

The Pod must not be placed temporarily on an unrestricted home network merely
to make initial setup easier.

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

The extracted stock rootfs has a global `/etc/ssh/authorized_keys` containing
three existing keys by comment, including `eng@eightsleep.com`. The final
system must not accept any of those keys. Ordering is mandatory: first install
and prove the owner's key through the intended local path, preserve a separate
recovery route, and only then disable or remove every pre-existing key.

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

## Update Policy

The fact that the Pod has been offline for more than a year justifies a version
and vulnerability inventory; it does not justify reconnecting stock firmware
to the internet or blindly applying a vendor image.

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
- prefer an encrypted second drive, such as a reviewed LUKS container, with
  the recovery secret stored separately;
- use owner-only filesystem permissions; and
- delete temporary extracts securely when they are no longer needed, subject
  to the limitations of flash-media erase.

Hashes, sanitized geometry, package versions, and redacted findings may enter
the private handoff repository. Credentials, keys, profiles, raw images, and
unredacted logs may not.

## MCU Firmware Safety Gate

Read-only inspection of the stock recovery rootfs archive confirms:

```text
/opt/eight/bin/frankenfirmware
/opt/eight/lib/subsystem_updates/firmware-frozen.bbin
/opt/eight/lib/subsystem_updates/firmware-sensor.bbin
```

This proves update payloads and an updater/bridge binary exist; it does not
prove an automatic flash occurs. Before any normal eMMC boot, determine
offline:

- whether `frank`, `frank.sh`, `frankenfirmware`, a service, or another boot
  path compares STM32 versions;
- whether a mismatch automatically flashes Frozen or Sensor;
- which files, flags, or command-line options trigger that path;
- whether local rootfs changes could accidentally create a mismatch; and
- how to prevent an unreviewed MCU write without disabling required thermal
  safety behavior.

No STM32 write is authorized merely because the vendor payload is present.

## Acceptance Tests

Before calling the project privacy-complete:

- cold boot with WAN physically blocked;
- obtain owner access without a vendor service;
- operate every supported Home Assistant control locally;
- observe telemetry for a representative period;
- verify no unexpected DNS query or non-local connection succeeds;
- confirm firewall logs and a packet capture agree with the explicit allowlist;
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

The completed eMMC backup and cage archive have passed integrity review. A
filename-only archive check found an existing
`system-connections/customer-wifi.nmconnection` and SSH host-key files. Their
contents have not been printed, committed, or used. The archive did not contain
a top-level `provisions.tgz` or `wg0.conf` under those names; do not assume
another Pod's cage layout applies to this unit.

A verified second compressed copy now exists on `POD3BACKUP`, satisfying the
immediate two-device custody gate before sensitive inspection. Keep clone p4
as an independent source. Because the SanDisk previously disconnected during
larger sustained operations, do not use it as the only long-term copy or as a
general decompression workspace; use a reliable SSD for that later role.
