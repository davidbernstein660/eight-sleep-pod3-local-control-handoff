# Gate F First Normal-Boot Result — 2026-07-27

## Disposition

**PASS. Independent review accepted with no blocking correction.**

The reviewed modified clone was used as the normal-boot carrier. The Pod
performed an ordinary power-up with no button held, booted eMMC rootfs slot
A, joined the owner's isolated network with its permanent Wi-Fi identity, and
accepted the owner key over TCP 8822. Passwordless owner escalation to root
also succeeded.

This gate proved private local administration. It did not install a Home
Assistant bridge, enable Frank, issue a thermal command, open either subsystem
UART, or write MCU firmware.

## Authorization And Physical State

The owner separately authorized Gate F after confirming:

- the modified, factory-reset-masked and disarmed clone was securely inserted;
- the golden original SD remained separate;
- Firewalla WAN blocking and the laptop-to-Pod TCP 8822 rule were active;
- fixtures were disconnected;
- the Pod was hydraulically contained; and
- normal power-up would use no button.

Observed during the accepted boot:

- PSU LED: green/on;
- all four visible control-board LEDs: on;
- steady power draw: approximately 5 W;
- no pump, valve, fan, or other audible movement;
- no unexpected heat or water movement; and
- no smell, smoke, or other physical abnormality.

These physical observations are owner-reported. They are consistent with the
intended access-only state in which all thermal-control services remain
suppressed. The approximately 5 W wall reading is physical evidence,
independent of systemd, that there was no meaningful TEC load.

## Boot And Authentication Evidence

The Pod became reachable on the reserved local address after approximately 38
seconds. The presented RSA, ECDSA, and ED25519 host-key set matched the
privately captured slot-A set exactly. No host-key bypass was used.

Strict, batch-mode SSH using the protected owner key then proved:

```text
OWNER_LOGIN_OK
uid=1001(rewt) gid=1001(rewt)
uid=0(root)
```

The live root is:

```text
/dev/mmcblk2p1  ext4
```

The live kernel command line includes:

```text
console=ttymxc3,115200
root=/dev/mmcblk2p1
```

The effective SSH policy passed all reviewed assertions:

- TCP port 8822;
- `AllowUsers rewt`;
- public-key authentication enabled;
- password and keyboard-interactive authentication disabled;
- direct root login disabled;
- X11, TCP, and agent forwarding disabled;
- tunneling disabled;
- exactly the intended owner key in `rewt`'s key file; and
- no global `/etc/ssh/authorized_keys` file.

The private key, public-key body, Wi-Fi credentials, MAC address, host-key
fingerprints, and password hash were not written to this repository or to this
note.

## Network And Time Evidence

Live NetworkManager evidence showed:

- exactly one rootfs keyfile, `owner-wifi.nmconnection`;
- exactly one active Wi-Fi connection on `wlan0`;
- one SSID and one WPA-PSK entry;
- `interface-name=wlan0`;
- `autoconnect=true`;
- `cloned-mac-address=permanent`;
- MAC randomization set to `never`;
- DHCP/automatic IPv4 with DHCP DNS ignored;
- IPv6 disabled, with zero IPv6 addresses on `wlan0`;
- NetworkManager connectivity checking disabled;
- `dns=none`; and
- no network block in the global wpa_supplicant configuration.

The driver-level current/permanent MAC comparison passed without printing the
address. The live reserved IPv4 matched the owner-provided reservation. The
owner independently confirmed that Firewalla associated the Pod with the
long-lived permanent-MAC identity, retained it in the intended group, blocked
WAN/vendor flows, and permitted only the temporary administrator path needed
for TCP 8822.

The resolver chain remains the captured NetworkManager chain:

```text
/etc/resolv.conf
  -> /etc/resolv-conf.NetworkManager
  -> ../run/NetworkManager/resolv.conf
```

Because `dns=none` and DHCP DNS is ignored, the final runtime resolver file
does not exist. This is expected for the current numeric-address-only
commissioning state and prevents vendor DNS resolution. A later local-control
design may either continue using pinned local numeric addresses or add only an
explicitly approved local resolver.

`systemd-timesyncd` is active and synchronized. Its configuration contains
exactly one numeric RFC1918 NTP source and an empty `FallbackNTP=`. The Pod's
UTC epoch matched the administering laptop with zero observed seconds of
difference.

The old image has no `ss` utility. `/proc/net/tcp*` was used instead:

- the only listening TCP port was 8822;
- the one established TCP connection during the check was private/local; and
- there was no established public TCP peer.

The owner-provided Firewalla flow evidence remains the authoritative WAN
enforcement observation.

A subsequent read-only raw reread of the carrier environment after Gate F
still hashed exactly:

```text
080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
```

This proves no net content change across the normal boot. It does not prove
the absence of a same-byte physical rewrite, and `bootcount=0` must not be
used alone to infer the exact compiled U-Boot bootcount backend.

## Privacy And Safety Runtime Evidence

All 45 reviewed system-level mask entries were both masked and inactive. All
three user-level Bluetooth/OBEX masks pointed to `/dev/null`. The suppressed
set includes:

- Frank, DAC, Capybara, and Defibrillator;
- persistent-manager and `persistent.mount`;
- Vector, jetstream-uploader, and NATS;
- SWUpdate and DNF automatic-update paths;
- Burrow and WireGuard;
- Bluetooth, BlueZ-ALSA, OBEX, and Variscite BT;
- systemd-networkd, resolved, usbnet, hostapd, and dnsmasq; and
- unattended cron/at/post-install paths.

Retained services behaved as intended:

- NetworkManager active;
- Variscite Wi-Fi setup exited successfully;
- NetworkManager wait-online exited successfully;
- NetworkManager's wpa_supplicant backend active;
- `sshd.socket` active;
- `systemd-timesyncd` active;
- IPv4/IPv6 stock firewall services active with empty ACCEPT-only rulesets;
  and
- `eight-kernel.service` active as the retained local kernel-log producer.

There were no running Frank/frankenfirmware, DAC, Capybara, Defibrillator,
Vector, Jetstream, NATS, Burrow, SWUpdate, Bluetooth, or OBEX processes.
Neither `/dev/ttymxc0` nor `/dev/ttymxc2` had an open file descriptor.
`frank.service` was live-observed as masked and inactive and had zero journal
lines for this boot. Therefore this boot did not start the known automatic
MCU-update path.

eMMC p3 was not mounted, and the boot log contained zero p3 ext4 mount events.
Both conventional eMMC boot regions retained `force_ro=1`.

The removable carrier's saved environment remained readable and reported:

```text
mmcdev=2
mmcblk=2
mmcpart=1
bootcount=0
upgrade_available=0
```

This confirms that the exact 4 KiB carrier correction survived the boot and
still selects normal eMMC slot A.

The owner heard no fan. An earlier J10 capture taken while stock Frank was
running/polling reported a bottom-fan diagnostic near 312 rpm. A small fan at
that speed may be inaudible. Gate F did not sample live Frozen telemetry, so
it does not establish whether that fan was stopped or running.

## Live Hardware-Configuration Confirmation

The live slot-A `/opt/eight/config/machine.json` was read without exposing
unrelated device identity. It independently reports:

```text
Frozen  /dev/ttymxc2
Sensor  /dev/ttymxc0
```

Its SHA-256 is:

```text
e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470
```

The bundled local payloads are present:

```text
firmware-frozen.bbin
  size:   72628
  SHA256: 1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd

firmware-sensor.bbin
  size:   42292
  SHA256: a377d1be27d868c65fa4c90a34f70e9d3d45580236f67905ec56fe84cc595ba2
```

Their presence is not proof that the currently running MCU images can be
dumped, that a failed MCU can enter its bootloader, or that a recovery flash
has been validated on this unit. They are retained evidence and a possible
future recovery input, not an accepted rollback path.

## Non-Blocking Observation

The only failed system unit was `psplash-start.service`:

```text
Error opening /dev/fb0
```

This is a missing splash framebuffer. It is unrelated to storage integrity,
networking, privacy, thermal control, or subsystem firmware and does not
block Gate F.

The audit made no configuration or actuation change. Normal SSH/system
journaling occurred. One pair of volatile diagnostic files was briefly
created under `/tmp` to probe for the absent `ss` command and was immediately
removed; no reviewed path or persistent policy was changed.

## Conclusion And Boundary

Gate F is closed:

- owner access works;
- owner root escalation works;
- slot A is identified;
- the permanent network identity and isolated Firewalla policy hold;
- local time works without public NTP;
- no public DNS path is configured;
- p3 remained unmounted;
- every reviewed cloud/update/telemetry/Bluetooth/thermal mask held;
- Frank never started;
- no subsystem UART was opened; and
- the Pod remained physically idle and normal.

The next milestone is not immediate thermal actuation. It is an independently
reviewed, telemetry-first local-control design that preserves a default-off
state and resolves how to obtain telemetry without exposing Frank's automatic
MCU-update path. The accepted review and B-0/B-1 controller decision are
recorded in
`notes/claude-review-22acf55-gate-f-disposition-20260727.md`.
