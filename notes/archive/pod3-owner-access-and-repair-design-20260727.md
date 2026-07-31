# Pod 3 Owner-Access and Bounded-Repair Design — 2026-07-27

## Status and authorization boundary

This is the source-design checkpoint for the first operation that may write
the Pod eMMC. The owner authorized offline design, implementation, testing,
documentation, commit, and push. That authorization does **not** include:

- writing the modified recovery clone;
- arming or running the recovery service;
- powering the Pod;
- mounting either live eMMC slot read-write;
- changing eMMC p1, p2, or p3; or
- attempting a normal networked boot.

Those actions remain separate gates. Independent review is required after the
complete source, tests, installer, and runbook are ready and before the first
clone write.

## Outcome sought

One attended recovery-button boot should converge both stock eMMC rootfs
slots to the same access-only state:

- key-only SSH as `rewt` on the existing TCP port 8822;
- direct root SSH still prohibited;
- owner-only passwordless escalation from `rewt` to root;
- the old, possibly known `rewt` password made computationally unusable
  without marking the account locked;
- exactly one intended WPA-PSK profile on each rootfs;
- association with the permanent hardware Wi-Fi MAC;
- IPv4 address and gateway obtained by DHCP while DHCP-provided DNS is
  ignored, and IPv6 disabled for the first boot;
- local NTP by a private IPv4 address, with no public fallback;
- eMMC p3 left unmounted and kernel read-only;
- cloud, update, MCU-flash, Bluetooth/OBEX, alternate network-stack, and
  unnecessary access-only services masked; and
- equivalent policy in A and B so automatic A/B fallback cannot restore an
  unhardened networked system.

This is an access milestone, not Home Assistant control. The first normal boot
must prove local SSH, privilege, Wi-Fi identity, firewall placement, and local
time before Frank or any thermal-control path is reconsidered.

## Evidence fixed before implementation

### Slot identities

The verified user-area image contains:

```text
slot A / p1:
  start sectors: 16384
  sectors:       14235648
  bytes:         7288651776
  ext4 label:    A
  ext4 UUID:     3ee3b02d-7858-4c4e-ba41-65e8446e130f
  rat_version:   056e311771ac0279f4f236aee156fbf32a8c63c8

slot B / p2:
  start sectors: 14252032
  sectors:       14235648
  bytes:         7288651776
  ext4 label:    B
  ext4 UUID:     8c6db418-6b7b-40f5-ad9b-ced22abe83d2
  rat_version:   e0eabbaf6fe3046c7dbca5f4348d9add6a13e701
```

Both slots have the same 51-entry enabled-unit manifest when only
`*.wants/` and `*.requires/` symlinks are considered:

```text
SHA-256: 52b2e2fc323b56bd48695617a517fa9597f91baec91159d2883eda7d5b00c9a9
```

The runtime must regenerate and verify that manifest before writing. This
detects a vendor update or unexpected added activation path while ignoring
the top-level masks installed by this design.

### Corrected sudo evidence

The earlier discussion used the wrong candidate path. Neither stock slot has
`/etc/sudoers.d/001_rewt`. Both have:

```text
/etc/sudoers.d/50-rewt
rewt ALL=(ALL) ALL
```

It is password-required sudo, not absence of a sudo grant:

```text
SHA-256: 82299c0fdee1417459cc9b56917526cffb854598fa68e55c24cf8aa56228f6c4
mode:    0644
```

The payload must replace this exact file with a root-only `NOPASSWD` rule,
mode `0440`, and validate the complete `/etc/sudoers` tree with the target
slot's `visudo`. Adding an earlier `001_rewt` rule would be wrong because the
later `50-rewt` rule could change the effective tag.

### Common access/network hashes

Both slots match:

```text
/etc/passwd
  8fc95b5af929fb615f96e43e7cfd5223d317e911fe31a81882980151cb2061ef
/etc/group
  53d096b5a3954d952eda3c12a908fb4eb21ac8e95e1de887e9e67800db35fe7c
/etc/ssh/sshd_config
  e2a200d3b2b4a39f9fbc3f5e15f8f8f2ef066af0b675cec63b5d9eb4e8cdbce3
/etc/ssh/sshd_config_readonly
  d98e8549c5c43a39bbb774ae89aae988f2e44b3314c9d51ca25be0bb895af844
/etc/NetworkManager/NetworkManager.conf
  0dfcd865cda1a4469121d66e392d9852ce26e1d212aa53254e5b2ad6782fc5b2
/etc/wpa_supplicant.conf
  20aa3e3c07a134ad55c2117e9707095ad1a69fcd248c5b791b7bc647c90ffdc6
/etc/systemd/timesyncd.conf
  336bc788b2224054dc88896efaee2ac275245f409e1f824f8c2400a69545d327
/etc/sudoers
  6de95f7f32890d007e8eb30a2f6d9f3a24fd306067f2748028a480852e54de2d
```

Both have:

- `root` uid 0, locked password, `/bin/sh`;
- `rewt` uid/gid 1001, `/home/rewt`, `/bin/sh`;
- no supplementary `rewt` group;
- no owner or vendor authorized-key file in an effective stock path;
- an empty `/etc/NetworkManager/system-connections/`;
- no `/home/rewt/.ssh`;
- six complete rootfs SSH host-key files with correct private/public modes;
- `sshd.socket` enabled on 8822;
- `systemd-timesyncd.service`, NetworkManager, and Variscite Wi-Fi enabled;
- rootfs `/etc/resolv.conf` chained to NetworkManager's runtime resolver file;
  and
- identical service/socket enablement, despite different stock builds.

## Owner authentication decision

The selected design is:

1. retain `PermitRootLogin no`;
2. permit only `rewt`;
3. install exactly one plain owner public key at
   `/home/rewt/.ssh/authorized_keys`;
4. configure `AuthorizedKeysFile .ssh/authorized_keys` so a future global
   vendor-key file is ineffective;
5. disable password, challenge-response, forwarding, tunneling, X11, agent
   forwarding, and user environment processing;
6. replace `/etc/sudoers.d/50-rewt` with:

   ```text
   rewt ALL=(root) NOPASSWD: ALL
   ```

7. replace only `rewt`'s `/etc/shadow` password field with a newly generated,
   high-entropy SHA-512 crypt value whose plaintext is discarded.

The last item deliberately does not use `!` or `*`. A locked account can be
rejected by some OpenSSH/PAM combinations even after successful public-key
authentication. An unknown random password hash preserves the account state
required by PAM while invalidating the historical password. Password-based
SSH remains disabled independently.

The builder accepts one public-key record with no authorized-key options.
Private keys are never read.

## Network and time decision

The payload builder accepts one existing or owner-created NetworkManager
keyfile outside Git. It validates a single WPA-PSK Wi-Fi connection and emits
a minimal deterministic profile containing the same SSID, PSK, connection
UUID, and connection ID, but with:

```text
interface-name=wlan0
autoconnect=true
cloned-mac-address=permanent
mac-address-randomization=1
IPv4 method=auto
IPv4 ignore-auto-dns=true
IPv6 method=disabled
```

`mac-address-randomization=1` is NetworkManager's `never` value. The explicit
`cloned-mac-address=permanent` is the load-bearing association identity gate
for the existing Firewalla policy.

Both slots receive:

- exactly one `owner-wifi.nmconnection`, root-owned mode `0600`;
- a NetworkManager configuration whose keyfile path is
  `/etc/NetworkManager/system-connections/`;
- `dns=none` and disabled connectivity checking;
- a wpa_supplicant global file with no `network={...}` block and
  `update_config=0`;
- IPv6 disabled in the connection; and
- `timesyncd.conf` containing only one RFC1918 NTP server by numeric IPv4
  address and an empty `FallbackNTP=`.

The owner public key, Wi-Fi profile, generated password hash, and NTP address
are sealed into the recovery clone only during a separately authorized host
installation. They are never printed, committed, or copied into review
notes.

## First-access service suppression

The complete reviewed mask list is a separate source file. It includes:

- thermal/vendor: Frank, DAC, Capybara, Defibrillator;
- persistence: persistent-manager, persistent.mount, and the Bluetooth bind
  mount;
- telemetry/local vendor buses: Vector, jetstream-uploader, and NATS;
- updates/provisioning: SWUpdate service/socket/progress/USB path, Burrow,
  WireGuard templates/target, and DNF automatic-update units;
- Bluetooth/OBEX: Variscite BT, Bluetooth service/target/D-Bus alias,
  BlueZ-ALSA, system OBEX, and user OBEX aliases;
- alternate or unnecessary network surfaces: systemd-networkd service,
  socket, wait-online, and D-Bus alias; systemd-resolved and its D-Bus alias;
  usbnet, hostapd, dnsmasq, rdisc, and ninfod; and
- unattended schedulers not needed for access proof: atd, crond, and
  run-postinsts.

The first boot keeps:

- NetworkManager;
- Variscite Wi-Fi hardware setup;
- wpa_supplicant as NetworkManager's backend;
- NetworkManager wait-online;
- sshd socket activation;
- systemd-timesyncd;
- the stock IPv4/IPv6 firewall units;
- syslog, earlyoom, RNG, log rotation, and the local kernel-log producer.

Masking means creating exact `/etc/systemd/system/<unit> -> /dev/null`
symlinks while leaving stock `*.wants/` links in place for rollback evidence.
The user-level OBEX aliases are masked under `/etc/systemd/user/`.

## Sealed payload and secret boundary

The host-side builder writes a mode-`0700` directory with:

```text
files/etc/ssh/sshd_config
files/etc/ssh/sshd_config_readonly
files/etc/sudoers.d/50-rewt
files/etc/NetworkManager/NetworkManager.conf
files/etc/NetworkManager/system-connections/owner-wifi.nmconnection
files/etc/wpa_supplicant.conf
files/etc/systemd/timesyncd.conf
files/home/rewt/.ssh/authorized_keys
secrets/rewt-shadow-field
payload.manifest
```

The manifest records only relative path, SHA-256, mode, uid, and gid. The
payload is still secret because hashes and metadata do not make its contents
safe to publish.

The runtime refuses a payload with:

- an unknown or missing manifest entry;
- a symlink or non-regular payload file;
- owner/group/mode drift;
- a checksum mismatch;
- an invalid owner key;
- more than one Wi-Fi profile;
- a non-RFC1918 NTP address;
- a locked or malformed generated shadow field; or
- any unreviewed output path.

## Recovery execution design

### One-shot arming

The recovery unit is disabled and unarmed by default. The host installer must
create a distinct arm record for either:

```text
mode=initial
mode=repair
```

At service start, before eMMC is made writable, the runtime:

1. verifies the arm record, payload manifest, exact runtime/mutator/mask/unit
   hashes, recovery-clone identity, and recovery isolation masks;
2. mounts the exact clone p4 and creates persistent
   `STATUS_IN_PROGRESS` evidence;
3. removes its `multi-user.target.wants` link and atomically renames the arm
   record to a consumed record; and
4. syncs the recovery filesystem and updates the persistent status.

Therefore a power loss or handled failure does not automatically repeat an
eMMC write on the next recovery boot. A laptop-side re-arm and new explicit
authorization are required.

### Backup and Stage A gates

Before the first eMMC write, the runtime requires and verifies:

- the exact successful p4 user-area backup directory;
- `STATUS_SUCCESS` with no competing marker;
- compressed image SHA-256
  `6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783`;
- cage archive SHA-256
  `8e1932cf6a3f3bc6528d7e5e7a22b08a6439cb9626a98cd48723b2b672e42a8e`;
- `gzip -t` for both archives;
- the exact successful Stage A nonce directory;
- successful EXT_CSD, boot0, and boot1 checksums;
- EXT_CSD SHA-256
  `55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13`;
- both all-zero boot-region SHA-256 values
  `bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8`;
- `PARTITION_CONFIG=0x00`; and
- before/after `read_only=1` plus `force_ro=1` evidence.

The backup is re-hashed from p4 immediately before eMMC write. Custody on the
second device remains useful but is not required to be attached to the Pod.

### eMMC identity and write boundary

The runtime reuses the accepted Stage A identity model:

- recovery root must be partition 1 of the exact 63,864,569,856-byte clone;
- staging must be exact p4 of that root disk;
- exactly one other non-removable MMC A/B/cage triad is accepted;
- the eMMC must have no p4;
- user-area size must be exactly 15,634,268,160 bytes;
- p1/p2/p3 geometry, labels, UUIDs, and ext4 types must match the captured
  image;
- boot0/boot1 must resolve through sysfs to the chosen eMMC;
- their `force_ro` values must remain `1`; and
- no eMMC region may be mounted before the operation.

The whole eMMC disk must be temporarily kernel-writable before a partition can
be mounted read-write on this kernel. During that window:

- p3, boot0, and boot1 remain kernel read-only;
- only one of p1 or p2 is kernel-writable and mounted at a time;
- no raw write, partition-table, environment, boot-region, MCU, discard,
  formatting, or p3 operation exists in the payload;
- `e2fsck -p` runs only on the selected unmounted rootfs and accepts only exit
  0 or 1;
- all writes are fixed-path filesystem changes inside the selected mount; and
- every exit path attempts unmount, per-region relock, whole-disk relock,
  verification, status persistence, sync, and poweroff.

`force_ro` is read and verified but never cleared.

The writable slot is mounted `rw,nosuid,nodev`, intentionally without
`noexec`, because validation executes the slot's own `visudo`, `sudo`,
`sshd`, `ssh-keygen`, and NetworkManager binaries under `chroot`. Running
stock vendor binaries as recovery root is an accepted execution trade, not an
accidental mount omission. The five directly invoked binaries are
individually SHA-256-pinned and identical in A and B. Their dynamic loader and
shared libraries are not individually enumerated; they remain bounded by the
exact eMMC geometry/UUID, slot `rat_version`, stock-file hashes, enabled-unit
manifest, and the verified backup. The mount retains `nosuid,nodev`, binds
only `/dev`, `/proc`, and `/run` for validation, removes those binds before
unmount, and never launches a normal service from the slot.

### Per-slot transaction

Before changing either slot, the runtime mounts it `ro,noload`, records a
fixed-path before-state manifest, and saves exact rollback copies on p4.
Rollback material is root-only because it contains password hashes, the owner
key, and Wi-Fi credentials.

For each slot:

1. run the accepted preen filesystem check while unmounted;
2. mount that slot read-write;
3. require its label, UUID, rat version, account structure, base binary
   presence, and enabled-unit manifest;
4. in `initial` mode, require exact stock hashes and stock absences;
5. in `repair` mode, allow drift only at the fixed managed paths while still
   requiring the same base build and enablement boundary;
6. apply files atomically and masks by exact relative path;
7. replace only `rewt`'s shadow field;
8. validate the complete sudoers policy with target `visudo`;
9. validate effective passwordless root escalation with target
   `sudo -l -U rewt`;
10. validate target SSH syntax and effective `rewt` policy with target
    `sshd -t/-T`;
11. validate the effective NetworkManager DNS and keyfile-path policy with
    target `NetworkManager --print-config`;
12. record all slot-specific host-key fingerprints privately on p4;
13. verify desired file hashes, ownership, modes, exact directory contents,
    masks, and p3 suppression;
14. write the slot state marker last;
15. sync and unmount; and
16. run a read-only filesystem check and relock the slot.

If an in-process check fails, the fixed-path mutator restores that slot from
its recorded before state. If a later slot or final validation fails, the
runtime attempts fixed-path rollback on every slot already changed. Any
rollback or cleanup uncertainty forces nonzero status and a `CRITICAL` log.

Abrupt power loss can still interrupt a filesystem transaction. The repair
mode is deliberately a convergence operation over the same fixed allowlist
and can reapply the desired state to stock, managed, or partially managed
files without becoming a generic eMMC editor.

## Implemented offline validation

The source packet now includes:

- a secret-safe deterministic payload builder;
- the fixed-path transactional slot mutator;
- a one-shot A/B recovery runtime and unit;
- a dry-run-first exact-clone installer/re-arm tool;
- builder, mutation/repair/rollback, runtime-boundary, installer-boundary,
  systemd-graph, and exact-clone dry-run tests; and
- an attended clone-install, recovery-boot, returned-evidence, and
  first-network-boot runbook.

The target-policy integration test was run against disposable overlays over
both exact stock rootfs slots extracted from the verified backup. Aarch64
user-mode execution used the stock binaries themselves:

```text
Bash:           5.1.4
NetworkManager: 1.30.4
visudo:         target slot binary
sudo:           target slot binary
sshd:           target slot binary
ssh-keygen:     target slot binary
```

Both A and B accepted:

- the full sudoers tree and effective `(root) NOPASSWD: ALL` rule;
- SSH syntax and effective public-key-only `rewt` policy;
- NetworkManager's `dns=none` and rootfs keyfile path; and
- the masked stock systemd graph without a new ordering cycle.

The direct target-binary hashes common to both captured slots are:

```text
09ff64fd669417cf92c5a30e4b8ecdf0e4df104eb21773f788a31319e94f4bf6  /usr/sbin/sshd
353e41d3a636efb14f65c5b0b073f7654e5666876a750a216a3afa1ebfae227e  /usr/sbin/visudo
16859fb2667442eefeca9eab165dd0578c78815f3d7956370a74d070d8c4c294  /usr/bin/ssh-keygen
89bba43124a4e866602c5b42452643495a309537cb159bb3b5dfd5228cc52228  /usr/bin/sudo
5480443bc09a3365c39d742eff91852a4b4c4a27102e36d2d0ea48280316c2df  /usr/sbin/NetworkManager
```

The exact-clone dry run was then executed with fixture credentials while p1,
p3, and p4 were mounted `ro,norecovery` and the whole clone plus all
partitions were kernel-read-only. It wrote nothing, disclosed no fixture
secret, and returned every RO/hash check unchanged.

That dry run also caught an initially incorrect expansion of an abbreviated
sector-0 hash before any write. The corrected pin was read independently from
the live clone and the committed 512-byte post-p4 artifact:

```text
43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
```

The temporary stock images and read-only p3 mount were removed after testing.
The clone remains at the pre-install Stage A-complete state.

## Post-review offline first-boot checks

After the first independent review, exact A and B images were re-extracted
from the verified user-area backup and mounted only
`ro,noload,nosuid,nodev,noexec`.

- Both slots' `iptables.service` and `ip6tables.service` units are
  byte-identical.
- `/etc/iptables/iptables.rules` and
  `/etc/iptables/ip6tables.rules` are zero-byte regular files in both slots.
  A fresh network namespace begins with IPv4 and IPv6 `INPUT ACCEPT`, and
  empty `iptables-restore` and `ip6tables-restore` inputs leave those policies
  unchanged. No other text configuration under `/etc`, `/lib/systemd`, or
  `/opt/eight/bin` installs firewall rules. Therefore the stock units do not
  block first-boot inbound TCP 8822.
- `eight-kernel.service` is byte-identical in both slots and invokes only
  `/opt/eight/bin/eight-kernel.sh`, whose complete executable content is
  `dmesg -W`. It has no network, update, storage-format, thermal, or MCU
  action. It is deliberately retained as a local kernel-log producer while
  Vector remains masked.
- Both slots use the same `NetworkManager-wait-online.service` with
  `NM_ONLINE_TIMEOUT=60`. A failed or slow Wi-Fi association can therefore
  delay the first normal boot's online milestone by up to roughly 60 seconds;
  that delay is not evidence of eMMC damage or a recovery-runtime hang.
- `journalbeat` is absent from the captured slots' enabled-unit fixture and
  therefore correctly absent from the mask list. Its earlier appearance came
  from recovery/installer material, not normal-boot A/B.

The mutator requires exact hashes for the two firewall units, two empty rule
files, `eight-kernel` unit/script, and wait-online unit in both initial and
repair modes. These conclusions are therefore runtime preconditions, not only
documentation.

## Persistent evidence and interpretation

Each attempt creates a nonce-qualified directory:

```text
POD3STAGE/eight-pod3-owner-access/<RTC-stamp>-<nonce>/
```

It contains:

- mutually exclusive `STATUS_SUCCESS` or `STATUS_FAILED`;
- the consumed arm record and payload manifest hash;
- backup/Stage A gate results;
- selected device geometry;
- before/after kernel read-only evidence;
- e2fsck logs;
- per-slot redacted before/after manifests;
- root-only rollback files;
- target `visudo` and filtered `sshd -T` results;
- private A/B SSH host-key fingerprints;
- persistent run log; and
- an `ACCESS_POLICY_COMPLETE` marker only after both slots and final relock
  pass.

Poweroff is only a completion signal. Success requires returned-p4 evidence.

## Failure states

- **Before eMMC write:** no eMMC change; the one-shot is consumed and must be
  reviewed/re-armed.
- **Handled per-slot failure:** automatic fixed-path rollback is attempted,
  eMMC is relocked, and `STATUS_FAILED` is authoritative.
- **Power loss during a slot write:** filesystem state may be partial, but the
  complete user-area backup and per-run rollback evidence exist. Do not
  normally boot. Use reviewed repair mode or the separate restore design.
- **A succeeds and B fails:** no normal boot is allowed. The runtime attempts
  A rollback; if that is uncertain, use repair convergence on both slots.
- **First normal boot has no SSH:** keep WAN blocked, power down safely, return
  the clone to the laptop, inspect Firewalla and p4 evidence, then explicitly
  arm the bounded repair mode. Do not enable stock p3 or vendor services as a
  shortcut.

## Review gate

Claude review is requested only when all of the following are in one clean,
pushed commit:

1. deterministic non-secret templates;
2. secret-safe payload builder;
3. fixed-path transactional slot mutator;
4. recovery runtime and unit;
5. dry-run-first exact-clone installer/re-arm tool;
6. dummy-fixture tests for builder, initial apply, repair, rollback, and
   secret non-disclosure;
7. static tests excluding raw/boot/p3/destructive write paths;
8. systemd graph verification;
9. exact source-hash pins;
10. attended clone-install and Pod-run instructions; and
11. a question list focused on the eMMC RW window, rollback completeness,
    target `sshd`/`visudo` validation, A/B convergence, and secret handling.

No clone installation or Pod power is authorized by approval of this source
packet.
