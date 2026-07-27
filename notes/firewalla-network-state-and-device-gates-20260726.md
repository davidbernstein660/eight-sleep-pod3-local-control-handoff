# Firewalla Network State and Device-Side Gates

## Status and Evidence Boundary

The owner reports that the Firewalla policy is built and has enforced the
Pod's isolation for more than a year. Historical flow logs contain millions
of blocked requests to Eight Sleep domains. This is substantially stronger
operational evidence than a newly created untested rule, but Codex has not
logged into or independently audited the Firewalla.

Nothing in this note authorizes a Pod boot or a media write.

## Selected Architecture

The owner deliberately selected Firewalla device/group rules keyed to the
Pod's presented Wi-Fi MAC instead of rebuilding the home network around a
dedicated VLAN.

Reported current state:

- Firewalla group `IoT` contains only the Pod.
- Pod-to-Internet traffic is blocked.
- Pod-to/from-local-network traffic is blocked by default.
- Redundant named blocks cover the known Eight Sleep domains and parent
  domain so attempted destinations remain visible in flow logs.
- No WAN port forward exists.
- A pre-existing DHCP reservation provides the Pod's expected address.
- DNS is not allowed; management is by IP.
- A temporary admin-laptop-to-Pod TCP 8822 allow expires after 24 hours.
- A Pod-to-local-NTP UDP 123 allow will be added when device-side local-time
  configuration is ready.

The temporary rule is not a deadline. Let it expire and recreate it shortly
before the first SSH boot.

### Boundary

MAC-scoped policy follows the device across Firewalla-managed home
networks only while it presents the MAC already assigned to the group. It
does not protect the Pod if the Pod:

- presents a randomized/stable-cloned MAC and becomes a new unmanaged device;
  or
- associates with an open or unintended network whose traffic does not cross
  the owner's Firewalla.

The device-side gates below close those two bypasses.

## Read-Only Image Findings

Both stock slots contain NetworkManager 1.30.4. Their NetworkManager
`conf.d` directories are empty, and the root configuration only redirects
keyfile profiles to `/persistent/system-connections/`.

The single saved p3 NetworkManager profile:

- is WPA-PSK on `wlan0`;
- has IPv4 and IPv6 automatic addressing;
- has no explicit `autoconnect`;
- has no `mac-address`, `cloned-mac-address`,
  `assigned-mac-address`, MAC-randomization, or mask setting; and
- contains an SSID and PSK whose values remain suppressed.

Both stock slots also contain an `/etc/wpa_supplicant.conf` network block with:

```text
SSID: absent
key_mgmt: NONE
mac_addr: absent
```

Whether normal NetworkManager startup consumes that file was not established.
Its removal is nevertheless mandatory because retaining an SSID-less open
profile creates an unnecessary future association path outside the Firewalla
boundary.

## Device-Side Gates Before Networked Boot

### 1. Preserve the Firewalla Identity

Set this explicitly in the intended NetworkManager profile:

```text
[wifi]
cloned-mac-address=permanent
```

Do not use `stable` or `random`. If a future design uses wpa_supplicant
directly, leave `mac_addr` absent or set it to `0`.

The owner should privately record the permanent MAC shown by the long-lived
Firewalla device entry. Do not commit it. Before and immediately after the
first boot, confirm:

- the profile contains the explicit permanent-MAC policy;
- the Pod appears under that same existing Firewalla device/group entry; and
- it receives the existing reserved address.

The historical Firewalla entry is the identity authority; extracting and
committing a MAC from the image is unnecessary.

### 2. Permit Exactly One Intended Wi-Fi Profile

The captured p3 archive contains one saved NetworkManager profile. If the
owner intends to reuse that same Firewalla-managed network, update that profile
in place rather than adding a duplicate. If the intended SSID changes, replace
the old profile rather than retaining both.

For boot #1, p3 must not be mounted. The stock `[keyfile]` override points only
to `/persistent/system-connections/`; NetworkManager must not be assumed to
also read its default rootfs directory. The access payload must therefore:

- mask `persistent-manager.service` and `persistent.mount`;
- change both A/B NetworkManager configurations to use
  `/etc/NetworkManager/system-connections/`;
- place the intended profile in that rootfs directory with root ownership and
  mode `0600`; and
- leave the saved p3 profile unchanged until owner access is proven.

In all cases:

- retain exactly one intended WPA-PSK profile;
- remove the SSID-less `key_mgmt=NONE` block from both A and B;
- do not enable a generic open-network or fallback profile; and
- keep SSID and PSK out of Git and review messages.

Before p3 is ever enabled again, remove or reconcile its old profile so a
duplicate UUID or competing connection cannot silently return.

### 3. Neutralize Network-Dependent Vendor Behavior

Before boot:

- disable `defibrillator` so blocked public-connectivity probes cannot produce
  five-minute reboot loops or rewrite DNS;
- disable cloud DAC, Vector, jetstream-uploader, swupdate, Capybara, and other
  reviewed vendor egress paths;
- mask `frank.service` outright for boot #1 so `frankenfirmware` cannot enter
  its local automatic MCU-update path;
- keep p3 unmounted by masking `persistent-manager.service` and
  `persistent.mount`;
- remove `systemd-resolved` public DNS fallback behavior; and
- configure `systemd-timesyncd` to use only the named local NTP server by IP,
  with public fallback servers neutralized.

The stock A/B enablement manifests use Vector and `jetstream-uploader`, not
Journalbeat. `burrow.service` exists but is not enabled; mask it defensively
for the access-only boot so no dependency can invoke its provisioning writes.
Build the final suppression set from each slot's actual unit symlinks rather
than from the recovery image or a sibling Pod.

### 4. Match the Firewall's SSH Surface

The stock socket already listens on TCP 8822 and permits only `rewt`.
Password authentication is disabled and direct root login is disabled.

The exact root-capable owner policy remains under independent review. Two
possible designs are:

1. retain `PermitRootLogin no`, install only the owner's per-user key for
   `rewt`, and add a reviewed owner-only escalation rule; or
2. use key-only direct root after target-compatible validation of the locked
   root/PAM behavior.

Do not apply either by assumption. The stock A/B images contain no
`/etc/ssh/authorized_keys` or per-user authorized-key file. The three vendor
keys discussed earlier exist only on the recovery SD. A newly created global
file containing only the owner's key is therefore not a vendor-key trap on
stock A/B; a per-user-only path remains a defense-in-depth option.

Read-only follow-up also resolves the alternate config question:

- `sshd.socket` invokes `sshd -i` without `-f`;
- `/etc/default/ssh` is absent;
- normal `/etc/ssh/sshd_config` is therefore the active policy;
- `sshd_config_readonly` has the same access settings and differs only by
  pointing host keys into `/var/run/ssh`.

Before applying an access payload, validate its effective configuration and
syntax in the closest available target-compatible environment.

### 5. Pin the SSH Host Identity

Do not dismiss a host-key warning as cosmetic. Before first connection,
privately record the expected host-key fingerprints from the selected final
host keys or replace them with owner-generated keys during the reviewed
payload step.

If SSH reports a mismatch, stop and compare it to the recorded expected
fingerprints. Do not bypass the warning.

### 6. Prepare a Bounded Access-Repair Path

There is no physical console and the current recovery payload intentionally
keeps eMMC read-only. Before the first networked boot, design and independently
review a disabled-by-default recovery action that can repair only the access
configuration on both A/B slots after explicit activation.

It must:

- retain exact clone/eMMC/slot identity gates;
- keep factory reset masked;
- require a distinct one-time marker or token;
- preserve before copies and hashes on clone p4;
- change only the reviewed access/network files;
- restore kernel read-only state after sync/unmount; and
- record persistent success/failure evidence.

This is not the full-image restore tool and must not become a generic
unattended eMMC writer.

## First Networked Boot Verification

Before power:

1. Recreate the temporary laptop-to-Pod TCP 8822 allow if it expired.
2. Add the Pod-to-local-NTP UDP 123 allow.
3. Confirm the Firewalla Pod entry, group membership, historical permanent
   MAC, DHCP reservation, Internet block, local-network block, and absence of
   a WAN port forward.
4. Confirm p3 will remain unmounted and each slot points NetworkManager to its
   rootfs keyfile directory.
5. Confirm the reviewed device payload uses that permanent MAC and exactly one
   intended Wi-Fi profile.
6. Confirm `frank.service` and the exact per-slot access-only suppression set
   are masked.
7. Have the bounded access-repair path ready but inactive.

During the attended boot:

- confirm Firewalla associates the Pod with the existing device entry and
  reserved address before trusting any other observation;
- connect from the temporary admin rule using `ssh -p 8822`;
- prove owner privilege without enabling another key;
- prove local NTP works and public DNS/NTP do not;
- inspect Firewalla flows for blocked known Eight Sleep destinations; and
- treat an empty flow log as a reason to recheck device/group identity, not as
  proof that the Pod is quiet.

For additional first-boot assurance, the owner may disconnect the WAN
modem/ONT while proving local association and SSH, then reconnect it only after
the MAC, group, and reserved address match. This is optional defense in depth,
not a substitute for the Firewalla rules.
