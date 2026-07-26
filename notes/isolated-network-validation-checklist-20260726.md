# Isolated Network Validation Checklist

## Purpose

The owner will build and manage the Pod's isolated network. This checklist
defines the acceptance boundary before the Pod is ever admitted.

DNS filtering alone is insufficient. The Pod must be unable to reach the WAN
by hostname, direct IPv4 address, direct IPv6 address, alternate DNS server,
or router fallback.

## Required Topology

- Dedicated SSID/VLAN or an equivalently strict per-device policy.
- Default deny from the Pod VLAN to WAN.
- Default deny from the Pod VLAN to other LAN segments.
- Explicit administration/HA-to-Pod rules only.
- No inbound forwarding from WAN.
- No UPnP, NAT-PMP, automatic port forwarding, or captive-portal bypass.
- IPv6 either disabled on the Pod VLAN or filtered with the same default-deny
  policy as IPv4.
- Router/firewall rules persist across reboot and WAN failover.

## Minimal Local Services

Allow only what the selected design requires:

- DHCP from the local router, if static addressing is not used;
- local DNS, with no external recursion available directly to the Pod;
- local NTP from a named LAN host;
- SSH TCP 8822 from the owner administration host only;
- future local bridge/API or MQTT traffic only between the Pod and its
  explicitly named HA/broker hosts; and
- optional logged ICMP within the management boundary.

Do not open the Pod broadly to the main LAN merely because WAN is blocked.

## Test With a Laptop First

Before connecting the Pod, place a test laptop on the exact SSID/VLAN and
confirm:

1. it receives the intended address, prefix, gateway, and local DNS/NTP;
2. it cannot ping or connect to public IPv4 addresses such as `1.1.1.1` or
   `8.8.8.8`;
3. it cannot connect to public TCP 53, 80, 443, 5684, or other arbitrary
   ports by direct IP;
4. it cannot resolve vendor or arbitrary public names through an external DNS
   server;
5. any permitted local DNS response does not create a usable WAN path;
6. it has no usable IPv6 default route to the Internet;
7. it cannot reach unrelated LAN clients;
8. the administration/HA host can reach only the explicitly allowed test
   ports on the isolated client;
9. local NTP succeeds while public time servers fail; and
10. firewall logs show the denied attempts on the expected interface/policy.

Repeat the tests after router reboot and, if applicable, WAN failover.

## Pod-Specific Deny Targets

Do not depend on this list for security—the default deny is authoritative—but
use it to confirm logging:

```text
device-api.8slp.net:5684
update-api.8slp.net
public DNS including 1.1.1.1 and 8.8.8.8
public NTP including time1.google.com through time4.google.com
AWS/Kinesis telemetry destinations
```

## Credential Handling

- Do not paste the isolated SSID or PSK into Git, chat, or review notes.
- Supply it only during the separately reviewed media-write step.
- Store the resulting modified media and images as secret material.
- Use a dedicated credential that can be revoked without changing the main
  home network.

## First-Pod-Boot Gate

Before the first modified normal boot:

- validate this checklist with the laptop;
- ensure the Pod's existing saved Wi-Fi profile cannot join a WAN-capable
  network;
- install the owner-only SSH key offline;
- neutralize vendor egress, automatic updates, defibrillator, and MCU-write
  paths in both A/B slots;
- configure local NTP and remove public fallbacks; and
- capture firewall logs during the attended boot.

Any successful outbound WAN packet is a failed privacy test. Power down,
preserve logs, and correct the network or image before retrying.
