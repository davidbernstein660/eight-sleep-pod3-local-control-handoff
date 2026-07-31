# Isolated Network Validation Checklist

## Current Status

The owner selected and configured Firewalla device/group isolation keyed to
the Pod's long-lived Wi-Fi MAC. The rules have reportedly blocked millions of
Eight Sleep requests for more than a year. This replaces the earlier proposed
VLAN requirement with an equivalently strict per-device boundary.

See `notes/firewalla-network-state-and-device-gates-20260726.md` for the
reported rule set and the device-side consequences.

DNS filtering alone is insufficient. The Pod must be unable to reach the WAN
by hostname, direct IPv4 address, direct IPv6 address, alternate DNS server,
or router fallback.

## Selected Boundary

- Firewalla `IoT` group containing only the existing Pod identity.
- Default deny from the Pod to WAN.
- Default deny from the Pod to/from other local networks.
- Explicit administration/HA-to-Pod rules only.
- No inbound forwarding from WAN.
- No UPnP, NAT-PMP, automatic port forwarding, or captive-portal bypass.
- IPv6 either disabled for the Pod or filtered by the same default-deny
  policy as IPv4.
- Router/firewall rules persist across reboot and WAN failover.
- The Pod must present its permanent hardware MAC; a cloned/randomized MAC
  creates a new unmanaged identity and invalidates the boundary.

## Minimal Local Services

Allow only what the selected design requires:

- DHCP from the local router, using the existing reservation;
- no DNS for the selected by-IP-only design;
- local NTP from a named LAN host by IP;
- SSH TCP 8822 from the owner administration host only;
- future local bridge/API or MQTT traffic only between the Pod and its
  explicitly named HA/broker hosts; and
- optional logged ICMP within the management boundary.

Do not open the Pod broadly to the main LAN merely because WAN is blocked.

The temporary laptop-to-Pod TCP 8822 rule may expire before the device payload
is ready. Recreate it shortly before the attended boot rather than rushing.

## Pre-Boot Firewalla Check

Immediately before the first networked boot, confirm:

1. the historical Pod entry remains the only member of Firewalla `IoT`;
2. its private MAC matches the existing DHCP reservation and group identity;
3. Internet and local-network block rules are active;
4. no WAN port forward exists;
5. the temporary admin-laptop-to-Pod TCP 8822 allow is active;
6. the Pod-to-local-NTP UDP 123 allow is active;
7. no DNS allow exists; and
8. the device-side profile explicitly says
   `cloned-mac-address=permanent`.

The stock p3 profile currently contains no MAC policy. It must be made
explicit before boot. For boot #1, keep p3 unmounted, redirect each slot's
NetworkManager keyfile path from `/persistent/system-connections/` to
`/etc/NetworkManager/system-connections/`, and put exactly one intended
WPA-PSK profile there. Remove the SSID-less `key_mgmt=NONE` block from both
A/B rootfs slots.

## Pod-Specific Deny Targets

Do not depend on this list for security—the default deny is authoritative—but
use it to confirm logging:

```text
device-api.8slp.net:5684
update-api.8slp.net
remote-connectivity-api.8slp.net
nrl.8slp.net
raw-api-upload.8slp.net
public DNS including 1.1.1.1 and 8.8.8.8
public NTP including time1.google.com through time4.google.com
AWS/Kinesis telemetry destinations
```

## Credential Handling

- Do not paste the intended SSID, PSK, permanent MAC, or reserved address into
  Git, chat, or review notes.
- Supply it only during the separately reviewed media-write step.
- Store the resulting modified media and images as secret material.
- Use a dedicated credential that can be revoked without changing the main
  home network when practical.

## First-Pod-Boot Gate

Before the first modified normal boot:

- verify the Firewalla state above;
- ensure the Pod uses the permanent MAC and exactly one intended
  Firewalla-managed WPA-PSK profile;
- keep p3 unmounted and use the reviewed rootfs NetworkManager keyfile path in
  both slots;
- remove the SSID-less open wpa_supplicant block from both slots;
- install the owner-only SSH key offline;
- mask `frank.service` outright and neutralize vendor egress, automatic
  updates, defibrillator, and all other nonessential first-boot services in
  both A/B slots;
- configure local NTP and remove public fallbacks; and
- prepare the reviewed bounded access-repair path; and
- capture Firewalla flows during the attended boot.

After association, confirm the Pod appears under its existing Firewalla entry
and receives the reserved address before attempting SSH. An empty flow log is
not proof of silence; first verify the group still matches the presented MAC.

Optionally disconnect the modem/ONT while proving local association and SSH,
then reconnect it only after the MAC, group, and reserved address match.

Any successful outbound WAN packet is a failed privacy test. Power down,
preserve logs, and correct the network or image before retrying.
