# Claude Review of Owner-Access Packet `4d402f9` — 2026-07-27

## Disposition

Claude returned:

```text
PASS WITH NON-BLOCKING NOTES
```

He reported no blocking defect and explicitly stated that the review did not
authorize clone `--execute`, Pod power, eMMC writes, or a normal boot.

The reviewed commit was:

```text
4d402f90802a0b9d0f3e3ee8b6bf7558c7c0bc67
```

Claude independently verified all eleven packet source hashes,
`MANIFEST.sha256`, shell/Python syntax, absence of a runtime/mutator raw-write
primitive, the parent/partition read-only layering, both-slot snapshot
ordering, early one-use-arm consumption, target-binary validation, and
fixed-path/symlink containment.

## Non-blocking notes received

1. `replace_shadow_field()` and the state-marker write used `rooted()` rather
   than `require_safe_parents()`. Existing call order and `O_NOFOLLOW`
   prevented exploitation, but the local write helpers were inconsistent.
2. Confirm that the enabled stock iptables/ip6tables policy will not block
   first-boot inbound TCP 8822.
3. Identify enabled `eight-kernel.service`.
4. Record the 60-second NetworkManager wait-online behavior.
5. State explicitly that target validation requires an executable writable
   slot mount and therefore runs stock vendor binaries as recovery root.
6. Record that `journalbeat` belongs to recovery/installer history, not the
   captured A/B enabled-unit set.

## Independent offline resolution

No Pod power, clone write, eMMC write, or writable source-media mount was used.
Exact A and B rootfs regions were streamed from the already verified
compressed eMMC image to temporary sparse files and mounted only
`ro,noload,nosuid,nodev,noexec`.

### Firewall

Both slots match exactly:

```text
7841565c573f7f891dc0fa8d5fce8facb9ebaa255ace103c52b26e45704cf2e3  /lib/systemd/system/iptables.service
3fb1cf82cfa6889a630bedaa0a36ab3550247abc0ff5e3fd9af4b12237aa08f4  /lib/systemd/system/ip6tables.service
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  /etc/iptables/iptables.rules
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  /etc/iptables/ip6tables.rules
```

The two rule files are root-owned mode `0644`, size zero. A fresh isolated
network namespace was empirically checked: the IPv4 and IPv6 `INPUT` policies
begin `ACCEPT`; empty `iptables-restore` and `ip6tables-restore` inputs
succeed and leave the current policies unchanged. A full text search under
both slots' `/etc`, `/lib/systemd`, and `/opt/eight/bin` found no other rule
loader or firewall command. The stock units therefore do not create a TCP
8822 deny. Firewalla remains the actual network boundary.

### `eight-kernel`

Both slots match:

```text
9a8376a5aeb9127ca5288c46160c56c9b8031b025311ef15ccf3dc042ea75a2c  /lib/systemd/system/eight-kernel.service
f8d801e08484fe1811ec53701275a5a49b19038ad10ac59c8d03c516daa4b34b  /opt/eight/bin/eight-kernel.sh
```

The script's complete action is:

```bash
dmesg -W
```

It is retained as a local kernel-log source. It has no network, thermal,
update, firmware, formatting, or storage-management action. The cloud-facing
Vector service remains masked.

### Wait-online

Both slots' unit hashes are:

```text
766569bd7420fab7af4e601c545311e34f71eb068dde6f94efcab32d8868e183  /lib/systemd/system/NetworkManager-wait-online.service
```

It runs `nm-online -s -q` with `NM_ONLINE_TIMEOUT=60`. The physical runbook
now treats a roughly 60-second first-normal-boot network delay as expected
when association is slow or fails.

### Executable-mount trade

The slot write mount intentionally omits `noexec` so validation can run target
`visudo`, `sudo`, `sshd`, `ssh-keygen`, and NetworkManager under `chroot`.
The mount still uses `nosuid,nodev`, and no normal slot service is started.

The direct executable files are byte-identical in A and B and are now
individually required by SHA-256 in both initial and repair modes:

```text
09ff64fd669417cf92c5a30e4b8ecdf0e4df104eb21773f788a31319e94f4bf6  /usr/sbin/sshd
353e41d3a636efb14f65c5b0b073f7654e5666876a750a216a3afa1ebfae227e  /usr/sbin/visudo
16859fb2667442eefeca9ab165dd0578c78815f3d7956370a74d070d8c4c294  /usr/bin/ssh-keygen
89bba43124a4e866602c5b42452643495a309537cb159bb3b5dfd5228cc52228  /usr/bin/sudo
5480443bc09a3365c39d742eff91852a4b4c4a27102e36d2d0ea48280316c2df  /usr/sbin/NetworkManager
```

Their dynamic loader and libraries are not claimed as separately pinned.
They remain bounded by the exact device/slot identity, `rat_version`,
stock-file and enabled-unit checks, and verified backup.

The two firewall units, two empty rules files, `eight-kernel` unit/script, and
wait-online unit are also required by exact SHA-256 in both initial and repair
modes. The operation therefore fails before a write if any inspected
first-boot assumption has drifted.

### Write-helper consistency

Both noted calls now use `require_safe_parents()` immediately before their
atomic write. A direct fixture test presents a symlinked `/etc` parent to the
shadow helper and a symlinked `/etc/eight-local` parent to the state helper;
both must fail before writing outside the fixture root.

`journalbeat` remains absent from the mask list because it is absent from the
captured A/B enabled-unit set.

The first final exact-clone dry-run invocation was made while the two
temporary A/B inspection loop devices were still attached. It failed closed
at `attached filesystem-label cardinality is ambiguous` before any write.
After both disposable loop devices were unmounted and detached, the same
final-source dry run passed:

```text
PASS: exact-clone owner-access dry run wrote nothing and disclosed no secrets
```

The clone remained unarmed, its owner tree absent, and the whole disk plus
p1-p4 at kernel `RO=1`. The temporary sparse images were then deleted.

## Narrow source delta — confirmed

The post-review source hashes are:

```text
84abca14c3366cfc4796945e1471c7e8306417bb1e2048f98c9f617db232c58a  scripts/apply_pod3_slot_policy.py
406aac5c96fcdfceb8f3834360603a9f8dfba4afae30978a776b70f22a61efb5  scripts/run_pod3_owner_access.sh
69c69aaf5fcd6009d6afe87ba426854f3ffdf422982a08b8645a5f7235b48379  scripts/prepare_pod3_owner_access.sh
```

The runtime and installer changed only because their child-source hash pins
had to follow the mutator hardening. The resulting exact commit was:

```text
54955683e49bba52972cf902da205fc2a784c93e
```

Claude subsequently returned `PASS` on all six requested confirmation
questions. See
`notes/claude-review-5495568-disposition-20260727.md`.

The reviewed questions were:

1. the two `require_safe_parents()` changes preserve intended operation;
2. the five executable pins match the exact A/B evidence and are enforced in
   both initial and repair modes;
3. the seven unchanged first-boot evidence pins correctly bind the firewall,
   `eight-kernel`, and wait-online conclusions in both modes;
4. the propagated runtime/installer pins are correct;
5. the firewall, `eight-kernel`, wait-online, executable-mount, and
   `journalbeat` conclusions are accurately bounded; and
6. no blocking defect was introduced.

That delta confirmation authorized no physical or media action. The next gate
is preparation of private inputs followed by an actual-input no-write dry run.
