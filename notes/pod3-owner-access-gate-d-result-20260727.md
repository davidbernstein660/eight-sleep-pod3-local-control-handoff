# Pod 3 Owner-Access Gate D Result — 2026-07-27

## Disposition

**PASS — independently accepted.** The separately authorized attended Gate D
recovery-button boot consumed the one-use arm and converged the reviewed
owner-access/privacy policy onto both stock eMMC rootfs slots. The returned
clone contains exactly one Gate D run with `STATUS_SUCCESS`,
`ACCESS_POLICY_COMPLETE`, complete per-slot rollback evidence, successful
target-tool validation, and final eMMC read-only evidence.

Independent review subsequently passed with no blocking correction. It does
not authorize a normal/networked Pod boot, SSH, Home Assistant work, MCU
flashing, or thermal actuation.

## Physical observation

- The modified clone was inserted only after its laptop mounts were cleanly
  removed and the whole card plus p1-p4 remained kernel read-only.
- The original SD remained separately stored.
- The Pod began fully dark with J10/CP2102N and other fixtures absent and
  hydraulic containment ready.
- The rear **factory reset** button was held before power-on and released at
  10 seconds.
- At approximately one minute, the PSU LED and all four observed
  control-board LEDs were on.
- All control-board LEDs were observed dark by approximately five minutes.
- At ten minutes the smart power strip reported `0 W`; the PSU LED alone
  remained lit.
- Pod input power was then disconnected, the PSU LED became fully dark, and
  the clone was removed after a 30-second wait.
- No sound, unexpected pump or water movement, heat, smell, smoke, leak, or
  other physical abnormality occurred.

The power telemetry was used only to choose a safe removal point. It is not
the success authority.

## Authoritative returned status

The sole run directory is:

```text
/eight-pod3-owner-access/20210324T102521Z-dbd46e2f/
```

Its status establishes:

```text
status=success
exit_code=0
mode=initial
arm_consumed=1
policy_committed=1
cleanup_failed=0
stage_partition=/dev/mmcblk1p4
emmc=/dev/mmcblk2
```

The same directory contains `ACCESS_POLICY_COMPLETE`; neither
`STATUS_FAILED` nor `STATUS_IN_PROGRESS` exists. The result tree contains 66
regular files totaling 150,705 bytes under 17 mode-`0700` directories. All
regular evidence files are mode `0600`, root-owned, and no symlink exists in
the evidence tree.

The Pod RTC reset again. The directory timestamp is not chronology; the
random nonce and status content are authoritative.

## Ordering and write boundary

The persistent runtime log records this order:

1. consume the one-use arm;
2. identify and kernel-lock the exact eMMC;
3. verify the user-area/cage backups and Stage A evidence;
4. capture complete fixed-path rollback sets for **both** A and B before any
   eMMC write;
5. open the bounded parent write window;
6. mutate and internally verify slot A;
7. validate slot A with its own stock target binaries;
8. repeat mutation and target validation for slot B; and
9. unmount, perform read-only filesystem checks, and relock every eMMC
   region.

No `CRITICAL`, `FAILED`, `ERROR`, or `WARNING` appears in the runtime log.

`ACCESS_POLICY_COMPLETE` records:

- both slots verified;
- p3 never mounted and no p3 write attempted;
- no boot-region write;
- `force_ro` never cleared;
- no raw-device, partition-table, or U-Boot-environment write;
- no MCU write;
- factory reset remained masked; and
- the owner action disarmed itself.

## Per-slot convergence evidence

For each of A and B:

- `ROLLBACK_READY` binds a complete 58-path rollback manifest;
- every one of the seven stored pre-state files matches its recorded size and
  SHA-256;
- the pre-state contains seven files, 48 missing future masks, and three
  stock alias symlinks;
- the redacted post-state contains ten managed files and exactly 48
  `/dev/null` policy masks;
- `MUTATION_COMPLETE` and `desired-state.json` agree with the consumed arm,
  reviewed payload, reviewed 48-entry mask list, slot identity, and exact
  enabled-unit manifest;
- eight managed payload files are present in the verified desired state;
- target `visudo` parsed successfully;
- effective `sudo -l -U rewt` contains the intended root
  `NOPASSWD` grant;
- target `sshd -t` passed and effective SSH policy is key-only `rewt` on TCP
  8822 with root login, passwords, forwarding, X11, tunnels, and DNS lookup
  disabled;
- target NetworkManager resolves `dns=none` and the rootfs-only
  `/etc/NetworkManager/system-connections/` keyfile path;
- all three target host-key fingerprints were captured privately;
- preen returned exit `0`; and
- the final read-only `e2fsck -f -n` returned exit `0`.

The rollback directory contains sensitive stock state, including shadow and
network material. It remains only on private removable media and must never
be committed or pasted.

## eMMC and clone protection

The before, immediately-before-write, and final evidence each record all of:

```text
/dev/mmcblk2 read_only=1
/dev/mmcblk2p1 read_only=1
/dev/mmcblk2p2 read_only=1
/dev/mmcblk2p3 read_only=1
/dev/mmcblk2boot0 read_only=1
/dev/mmcblk2boot1 read_only=1
/dev/mmcblk2boot0 force_ro=1
/dev/mmcblk2boot1 force_ro=1
```

The returned inventory contains no surviving slot mount and no p3 mount.
Captured dmesg has no MMC I/O, ext4, journal, or block error signature. The
only matched use of the word `timeout` is the normal watchdog announcement,
not a storage error.

After reinsertion in the laptop:

- the exact 63,864,569,856-byte clone was resolved again;
- whole clone and p1-p4 report kernel `RO=1`;
- only clone p1 and p4 are mounted, both `ro,norecovery`;
- p2 and p3 remain unmounted;
- sector 0 remains
  `43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02`;
- the 4 KiB SD U-Boot environment range at `0x400000` remains
  `bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d`;
- recovery `/etc/fstab` remains
  `9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8`;
- `ARMED` is absent;
- `CONSUMED` is byte-identical to the returned `ARM_RECORD`; and
- the owner and Stage A wants links are absent.

## Backup prerequisites reverified

After Gate D, a separate laptop-side read-only pass reconfirmed:

- the complete user-area image SHA-256;
- the cage archive SHA-256;
- `gzip -t` on both archives;
- all three Stage A portable checksums;
- the pinned EXT_CSD and boot0/boot1 hashes;
- Stage A success/completion markers; and
- the all-regions read-only/`force_ro` prerequisite evidence.

No pre-write recovery artifact was lost or changed.

## Honest verification boundary

The successful runtime performed post-mutation desired-state checks while
each slot was mounted, ran five individually pinned stock target binaries,
unmounted each slot, ran a final read-only filesystem check, and then
relocked all eMMC regions. The laptop independently verified all returned
evidence and rollback hashes.

The laptop cannot directly reread the now-modified eMMC while the Pod is off.
An additional raw readback would require another recovery boot and is not
required by the reviewed acceptance plan. First normal-boot behavior remains
unproven until the separately gated isolated-network boot.

## Current gate

Keep the Pod unpowered and the modified clone on the laptop. Independent
Gate D/Gate E review is complete; see
`notes/claude-review-21e9172-gate-d-disposition-20260727.md`.

The complete Gate D run and both sensitive rollback sets currently exist only
on clone p4. Before that clone is erased, repartitioned, re-imaged, or
repurposed, make and byte-verify a second private copy. This result does not
itself authorize that write.

The owner may separately authorize:

1. a bounded second-copy custody operation;
2. removal of the recovery clone;
3. a first normal eMMC boot on the already-validated isolated Firewalla
   policy; and
4. owner-key SSH verification against the captured private host-key
   fingerprint.

Home Assistant and local control development begin only after first-access
acceptance closes.
