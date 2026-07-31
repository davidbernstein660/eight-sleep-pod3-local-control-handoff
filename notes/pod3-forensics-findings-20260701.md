# Eight Sleep Pod 3 Forensics Findings - 2026-07-01

Source report:

```text
/home/ubuntu/eight-pod3-forensics-20260701-074825Z
```

Treat the full report as secret material. It contains `/etc/shadow`, SSH authorized keys, device identity material, and may contain Wi-Fi or provisioning data. This note is intentionally redacted.

## Run Status

- Preflight saw exactly one `A`/`B`/`cage` triad, on `/dev/sdb`.
- `/dev/sdb1`, `/dev/sdb2`, and `/dev/sdb3` were mounted read-only at `/mnt/podA`, `/mnt/podB`, and `/mnt/podCage`.
- `inspect_pod3_clone.sh` completed successfully.
- `rootfs.tar.gz` extraction completed with exit status `0`.
- `logs/copy_errors.txt` exists and is empty.

## Confirmed Boot And Install Model

The SD card is a recovery/install environment for this unit, not merely a runtime clone.

Evidence:

- `/mnt/podA/usr/bin/install_yocto.sh`
- `logs/install_yocto_high_signal.txt`
- `logs/sd_boot_flow_inventory.txt`
- `logs/sd_boot_scripts_inventory.txt`
- `/mnt/podA/opt/eight/bin/factory-reset.sh`
- `/mnt/podA/lib/systemd/system/factory-reset.service`
- `/mnt/podA/etc/u-boot-initial-env-imx8mm-var-dart-eight-sd-1.0-r0`

Key facts:

- For the i.MX8MM Eight variant, `install_yocto.sh` sets `BLOCK=mmcblk2`.
- `install_yocto.sh -u` creates A/B/cage style partitions on internal eMMC.
- The install path zeros existing eMMC partition starts and zeros the first 8 MiB of the eMMC block device before repartitioning.
- The install path writes the bootloader to eMMC and extracts `/opt/images/Yocto/rootfs.tar.gz` to eMMC rootfs A.
- The SD boot environment enables `factory-reset.service` in `multi-user.target.wants`.
- `factory-reset.service` runs `/opt/eight/bin/factory-reset.sh`.
- `factory-reset.sh` calls `install_yocto.sh -u`, then runs fsck on `/dev/mmcblk2p1` and `/dev/mmcblk2p3`, writes `/cage/uptime.log`, sets U-Boot env values, and reboots.
- U-Boot's `factory_reset` command switches `mmcblk/mmcdev/mmcpart` to SD only when the rear button input is detected.

Decision impact:

- Pressing the button with stock cloned SD inserted is destructive to current eMMC state.
- The recovery-SD-as-tool path is viable only after modifying partition A so `factory-reset.service` cannot auto-run `install_yocto.sh`.
- eMMC image must be captured before any stock factory-reset path.

## U-Boot And Rollback

Evidence:

- `/etc/u-boot-initial-env-imx8mm-var-dart-eight-sd-1.0-r0`
- `/etc/fw_env.config`
- `logs/rootfs_bootcount_watchdog.txt`
- `/opt/eight/bin/globals.sh`
- `/opt/eight/bin/defibrillator.sh`

Key facts:

- U-Boot env includes `bootlimit=3`.
- U-Boot env includes `altbootcmd` that toggles `mmcpart` between `1` and `2`, sets `bootcount=0`, saves env, and re-runs `bootcmd`.
- `fw_env.config` points at `/dev/mmcblk1` offset `0x400000`, size `0x1000`, in the SD/recovery image and extracted rootfs.
- `factory-reset.sh` sets `mmcdev=2`, `mmcblk=2`, `mmcpart=1`, `mmcautodetect=no`, `ustate=0`, and `bootcount=0`.
- `defibrillator.sh` sets `upgrade_available=0` after booting far enough to access U-Boot env.
- `globals.sh` sets `bootcount=0` only in the `STATE_TESTING` to `STATE_OK` update success path.
- Because the config points at `/dev/mmcblk1`, live `fw_printenv`/`fw_setenv` must be tested before relying on a bootcount-clear oneshot. MMC numbering may differ between recovery-SD boot and normal eMMC boot.

Decision impact:

- Do not blindly mask `defibrillator` before replacing its useful boot-success behavior.
- A minimal boot-success oneshot should likely preserve `upgrade_available=0`; whether it also needs `bootcount=0` should be reviewed against live `fw_printenv` output before writing.
- Confirm live U-Boot env over recovery shell/UART before making bootcount changes.

## Defibrillator / Offline Reboot

Evidence:

- `/opt/eight/bin/defibrillator.sh`
- `/lib/systemd/system/defibrillator.service`
- `/opt/eight/bin/fallback.sh`

Key facts:

- `defibrillator.service` is enabled in the extracted rootfs.
- `defibrillator.service` has `WatchdogSec=300s`, `Restart=always`, and `ExecStopPost=/opt/eight/bin/fallback.sh defibrillator`.
- `defibrillator.sh` waits 7 seconds before initial heartbeat.
- It runs heartbeat checks every 10 seconds.
- It declares failure after `TIME_TO_BRAIN_DEATH=$((5 * 60))`.
- Heartbeat checks ping Cloudflare `1.1.1.1`, Google `8.8.8.8`, and a WireGuard/VPN endpoint.
- If no Wi-Fi connection is configured, heartbeat returns success because rebooting would not help.
- If Wi-Fi is configured but WAN/VPN checks fail for about 5 minutes, it can reboot or fall back.

Decision impact:

- First isolated boot must either avoid Wi-Fi configuration, provide controlled local handling, or neutralize the offline reboot path before boot.
- For a Wi-Fi-only isolated VLAN, do not rely on `defibrillator` staying quiet.

## Runtime Services

Enabled runtime services observed in the extracted rootfs include:

- `dac.service`
- `frank.service`
- `capybara.service`
- `defibrillator.service`
- `burrow.service`
- `cagekeeper.service`
- `journalbeat.service`
- `NetworkManager.service`
- `systemd-networkd.service`
- `systemd-resolved.service`
- `systemd-timesyncd.service`
- `NetworkManager-wait-online.service`
- `systemd-networkd-wait-online.service`
- `sshd.socket`
- Bluetooth/OBEX/Variscite Wi-Fi/BT services

Decision impact:

- Keep `dac`, `frank`, `capybara`, and `cagekeeper` for first boot if using sidecar-first safety posture.
- Pure telemetry/update candidates for first neutralization include `journalbeat`, `swupdate`, `swupdate-progress`, `swupdate.socket`, public NTP/DNS fallbacks, and reverse/provisioning surfaces after confirming service dependencies.
- `burrow` is first-boot/provisioning-sensitive and touches `/cage`, `/persistent`, Wi-Fi credentials, `swupdate.cfg`, and WireGuard provisioning. Do not disable it blindly without understanding whether the target eMMC has already completed burrowing.
- `journalbeat` is pure telemetry in this image and sends to `nrl.8slp.net:5044`.

## SSH

Evidence:

- `/etc/ssh/sshd_config`
- `/etc/ssh/sshd_config_readonly`
- `/etc/ssh/authorized_keys`
- `/etc/default/volatiles/99_sshd`
- `/etc/init.d/read-only-rootfs-hook.sh`

Key facts:

- SSH listens on port `8822`.
- `ListenAddress 0.0.0.0` is configured.
- `AuthorizedKeysFile` includes `/etc/ssh/authorized_keys` and `.ssh/authorized_keys`.
- `PasswordAuthentication no` is configured.
- `AllowUsers rewt` is configured.
- `/etc/ssh/authorized_keys` contains three keys by comment: `momerath@gene`, `root@pizzapi-vpn`, and `eng@eightsleep.com`.
- The read-only-rootfs hook overlays `/var/lib` only when root is read-only.
- No evidence in this pass that `/etc`, `/root`, `/home/root`, or `/etc/ssh` are overlaid by tmpfs.

Decision impact:

- The first SSH edit should add the owner key to `/etc/ssh/authorized_keys`.
- Because `AllowUsers rewt` is set, first login should target `rewt` unless that policy is changed deliberately.
- Do not remove vendor/default keys until owner SSH is proven working, ideally via serial/recovery console.

## Recovery SD Access Path

Evidence:

- `/mnt/podA/etc/systemd/system/default.target`
- `/mnt/podA/etc/systemd/system/getty.target.wants/serial-getty@ttymxc3.service`
- `/mnt/podA/lib/systemd/system/serial-getty@.service`
- `/mnt/podA/lib/systemd/system/disable-serialgetty.service`
- `/mnt/podA/lib/systemd/system/disable-serialgetty.sh`
- `/mnt/podA/etc/securetty`
- `/mnt/podA/etc/passwd`
- `/mnt/podA/etc/shadow`
- `/mnt/podA/etc/sudoers.d/001_rewt`
- `/mnt/podA/lib/systemd/system/sshd.socket`
- `/mnt/podA/etc/wpa_supplicant.conf`

Key facts:

- Partition `A` recovery boot targets `multi-user.target`.
- `sshd.socket` is enabled and listens on port `8822`.
- `systemd-networkd`, `systemd-networkd-wait-online`, and `variscite-wifi.service` are enabled, but the current `wpa_supplicant.conf` contains only an open `key_mgmt=NONE` profile.
- `serial-getty@ttymxc3.service` is enabled in `getty.target.wants`.
- `disable-serialgetty.service` runs at sysinit when `/etc` is read-write and its script disables `serial-getty@ttymxc3.service` on DART-MX8M-MINI boards, enabling `ttymxc0` instead.
- U-Boot initial env sets `fdt_file=imx8mm-var-som-symphony-eight.dtb`, which supports the VAR-SOM/`ttymxc3` console path for this unit. The DART/`ttymxc0` branch appears to be multi-board image logic, not the expected path for this Pod.
- `root` is locked and `rewt` has an unknown MD5 password hash.
- `rewt` has sudo configured as `rewt ALL=(ALL) ALL`, which still requires a password.
- `/etc/securetty` includes `ttymxc3`.
- `/sbin/agetty` contains `--autologin` support.

Decision impact:

- A default recovery login prompt is not enough, because no known password is available and `rewt` cannot sudo without one.
- The clone is configured for a logical root-autologin console on `ttymxc3`, limited to the recovery SD. Offline software evidence does not identify a physical connector carrying that UART.
- Confirm `/sys/devices/soc0/machine` during the first recovery boot as a runtime check of the offline VAR-SOM evidence.
- The recovery SD prep script should mask `disable-serialgetty.service`, ensure `serial-getty@ttymxc3.service` is enabled, and install a `serial-getty@ttymxc3.service.d` drop-in using `/sbin/agetty --autologin root`.
- Recovery SSH remains possible but requires more than a `wpa_supplicant.conf` edit: an enabled supplicant instance, active networkd station configuration, deterministic addressing, and a deliberate owner-only root-capable SSH policy. The open profile must be removed.
- Historical gate, superseded 2026-07-26: an interactive physical console or
  isolated-Wi-Fi SSH path is no longer required before the backup-only
  recovery boot. After the disabled-USB first attempt, the current gate is the
  independently reviewed exact prefix rescue, fixed-identity clone p4,
  on-card backup refresh, exact clone/mask verification, and approved physical
  runbook.

Script status:

- `scripts/prepare_recovery_sd_first_root.sh` now includes the recovery-only `ttymxc3` root autologin path by default.
- `bash -n` passed for the host script and the embedded recovery-backup template.
- Dry-run against `/dev/sdb` with sentinel token `20260701T084019Z_2a1b2995` passed and wrote nothing.
- `/mnt/podA` and `/mnt/podCage` remained read-only after dry-run validation.
- `prepare_recovery_sd_first_root.sh --execute` was run against `/dev/sdb` after review.
- Execution manifest: `/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt`.
- Written state verified: factory reset masked, `pod3-recovery-backup.service` installed/enabled, `disable-serialgetty.service` masked, `serial-getty@ttymxc3.service` enabled, and `serial-getty@ttymxc3.service.d/override.conf` installed for root autologin.
- Installed `/mnt/podA/opt/eight-local/bin/pod3-recovery-backup.sh` passed `bash -n`.
- `/mnt/podA`, `/mnt/podB`, and `/mnt/podCage` were read-only after execution and verification.
- Current gate: do not boot the modified recovery SD until the backup payload
  refresh and exact clone/mask checks pass, and an external ext4
  `POD3BACKUP` target with `POD3_BACKUP_TARGET_OK` is ready. Choose the
  post-backup root-access path after inspecting the verified image.
- Post-write cross-check was repeated independently after Claude review: factory reset and `disable-serialgetty` are masked, the recovery backup unit and `ttymxc3` root autologin are installed/enabled, the installed script is the hardened rendered version, all mounts remain read-only, and cage contents are unchanged after the 09:00 partition-A write.

## J10 And Recovery Access Update - 2026-07-14

See `notes/archive/j10-physical-access-20260714.md` for the full audited record.
This section records the 2026-07-14 baseline. Current powered findings are in
`notes/archive/hardware-bringup-and-j10-findings-20260722.md`.

Confirmed local measurements:

- Board: `CONTROL BOARD 230-00030 Rev-10.7-PRD`.
- J10 uses two columns by five contacts. In the documented component-side coordinate system, A is left, B is right, row 1 is nearest U19/J10, and row 5 is nearest R132/R80.
- A4 measured about 0.1 ohm to labeled board ground and protective earth while unpowered.
- With the removable SoM installed and the board powered, A3/A5/B1/B3/B4/B5 idled around 3.41-3.46 V; A1/A2/B2 were near zero. These values do not assign signal function.
- At this baseline no J10 pad was identified as TX or RX. Later receive-only
  testing confirmed terminal 3/B3 as 38400-baud Linux-to-Frozen command traffic,
  but still found no physical `ttymxc3` console.

Reference and fixture conclusions:

- Free Sleep's public J7 mapping belongs to a different `625-00022 REV 1.4` board and cannot be applied to this J10.
- The standard `TC2050-IDC` subsequently passed the no-force fit test and the
  complete probe-to-IDC-to-breakout chain was continuity-mapped.
- Powered characterization remains receive-only; CP2102N TX, 3V, and 5V remain
  physically unwired.

Recovery Wi-Fi conclusions:

- The current image has no enabled wpa_supplicant instance and no active WLAN station `.network` file.
- `sshd.socket` listens on 8822, but `AllowUsers rewt` and the current account policy do not provide deterministic owner-key root access.
- Isolated-Wi-Fi SSH is viable only after a separate dry-run-first modifier is written and reviewed.

## Privacy / Egress Surfaces

Evidence:

- `logs/rootfs_privacy_network.txt`
- `logs/rootfs_network_domains_broad.txt`
- `/home/dac/app/config/default.json`
- `/etc/swupdate.cfg`
- `/etc/default/swupdate`
- `/etc/journalbeat/journalbeat.yml`
- `/etc/systemd/resolved.conf`
- `/etc/systemd/timesyncd.conf`
- `/etc/wpa_supplicant.conf`
- `/opt/eight/bin/defibrillator.sh`
- `/opt/eight/bin/burrow.sh`

Key facts:

- DAC/device-api client targets `device-api.8slp.net`.
- SWUpdate targets `update-api.8slp.net`.
- Journalbeat targets `nrl.8slp.net:5044`.
- `systemd-timesyncd` has public Google fallback NTP in commented defaults.
- `systemd-resolved` has public DNS fallback defaults in commented config.
- `wpa_supplicant.conf` contains an open `key_mgmt=NONE` network block.
- No NetworkManager system-connections files were present in the extracted rootfs.
- No WireGuard config file was present in the extracted rootfs, but `burrow.sh` can install one from `/cage/provisions.tgz`.
- `burrow.sh` can also copy `/cage/*.nmconnection` into NetworkManager, copy `/cage/ssh_host*` into `/etc/ssh`, and personalize `swupdate.cfg`.
- The mounted SD `/cage` only showed `8s.txt`, but that does not prove the live eMMC `/cage` is empty. Live eMMC `/cage` must be inspected for `provisions.tgz`, `wg0.conf`, `*.nmconnection`, SSH host keys, and persistent identity state.

Decision impact:

- Firewall remains the primary privacy boundary.
- Offline edits should remove/open-disable the open wpa_supplicant profile before Wi-Fi boot.
- If local DNS/NTP are used, set them explicitly rather than relying on default fallback behavior.
- Review `/cage` before assuming no customer Wi-Fi/provisioning exists there; current mounted SD cage had only `8s.txt`, but live eMMC cage may differ.

## Thermal / Sidecar Decision

Evidence:

- `/home/dac/app/src/*`
- `/home/dac/app/build/*`
- `/home/dac/app/config/*`
- `/opt/eight/bin/frank.sh`
- `/opt/eight/bin/frankenfirmware`
- `logs/rootfs_dac_frank_deadman.txt`

Key facts:

- `dac.service` runs Node code from `/home/dac/app`.
- DAC connects to `device-api.8slp.net`.
- DAC opens `/deviceinfo/dac.sock` and proxies cloud function calls to Frank.
- Frank runs `/opt/eight/bin/frankenfirmware` via `frank.sh`.
- `frank.sh` sets `DAC_SOCKET=/deviceinfo/dac.sock`.
- DAC source maps `leftHeat` and `rightHeat` to Frank command numbers `9` and `10`.
- DAC source forwards function arguments to Frank without an obvious local clamp or duration substitution.
- A tester file calls `HEAT_LEFT` with argument `7200`.
- No `43200` duration was found in this rootfs pass.
- Frank binary contains `/dev/ttymxc0` and `/dev/ttymxc2`.
- This pass did not prove which UART is Frozen versus Sensor.
- No `/opt/eight/config/machine.json` was found in the extracted rootfs, so the mapping cannot be resolved from that file in this report.

Decision impact:

- Sidecar/MITM-first remains the safest controller direction.
- Do not choose full opensleep-style replacement yet; we have not proven STM32-enforced duration/deadman behavior independent of Frank.
- A minimal `dac.sock` sidecar or ninesleep-go-style MITM should preserve Frank for first local control.
- Serial mapping remains `Must confirm locally` before any UART-owning/full-replacement controller.

## Recovery-SD-As-Tool Viability

Likely viable, but only after editing the cloned SD first.

Required changes for a recovery-SD shell/oneshot concept:

- Disable or replace `factory-reset.service` on cloned SD partition A before button boot.
- Ensure no boot path calls `install_yocto.sh`.
- Boot into a controlled oneshot that images eMMC read-only before any eMMC write, then gives the operator a shell or SSH path.
- Historical external-target requirement: require an explicitly marked ext4
  destination so the image is not written into the recovery root filesystem or
  truncated. The active DTB later proved external USB unavailable; the current
  replacement binds an exact marked ext4 partition 4 on the recovery root disk
  by UUID, PARTUUID, parent, index, and byte size.
- After backup verification, apply first-boot privacy hardening offline against the eMMC rootfs and `/cage`; the unmodified stock eMMC should not do a normal networked boot first.
- The generated recovery backup oneshot should select only a non-root, non-removable MMC A/B/cage candidate, require ext4 for the backup target, and fail closed with `pipefail` if `dd` or `gzip` fails.
- Historical ordering, superseded 2026-07-26: operator access was required
  before backup. The current plan first uses a persistent-status, clean-unmount
  backup-only oneshot, verifies the image offline, and then chooses the
  operator-access path from that evidence.
- Keep the pod thermally safe: bed unoccupied, thermal state idle/off, upstream power kill available.

Historical first-write checkpoint, now completed:

- `mark_clone_sentinel.sh` was used for the first clone-only write after human confirmation that the original SD was physically stored elsewhere and exactly one A/B/cage card was attached.
- Before the sentinel exists, software cannot prove the single attached byte-identical card is the clone. This is intentionally a human-owned gate.
- Latest no-write preflight: `/dev/sdb` was the only visible `A`/`B`/`cage` triad, size `63864569856` bytes, all three pod mounts were read-only, and `mark_clone_sentinel.sh` dry-run with token `REVIEW_DRY_RUN` passed without writing.

Sentinel write result:

- First intentional clone write completed after owner physical confirmation.
- Sentinel path: `/mnt/podCage/CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- Sentinel records target `/dev/sdb`, size `63864569856` bytes, and expected A/B/cage partition UUIDs.
- `/mnt/podCage` was read-only after the write.
- `prepare_recovery_sd_first_root.sh` dry-run with sentinel token `20260701T084019Z_2a1b2995` passed and wrote nothing.

Current questions for independent review:

- Review
  `notes/archive/backup-first-recovery-procedure-review-20260726.md` and the
  completed `20260726T030546Z` refresh record before the first
  recovery-button boot.
- The 2026-07-26 read-only clone audit found that recovery `/etc/fstab`
  automatically fscked/mounted `/dev/mmcblk2p3` before the backup unit's
  existing start point. The independently reviewed narrowly scoped replacement
  with `noauto,ro,noload 0 0` is now installed and verified.
- The rear-button U-Boot branch calls `saveenv`; recovery
  `/etc/fw_env.config` and the raw environment sector at clone offset
  `0x400000` originally made the SD clone the leading hypothesis. The first
  physical boot changed that exact sector to values selecting
  `mmcdev/mmcblk=1`, proving `saveenv` wrote the clone. No `silent` variable
  was present.
- The corrected calibrated sweep later found no credible normal-boot UART4
  console output on J10. Choose the later network/root path only after
  inspecting the verified eMMC image.
- Does the valid terminal-3 protocol evidence support any mapping stronger than
  Linux-to-Frozen command direction without a live Linux device-node check?
- If isolated-Wi-Fi SSH is selected, does the proposed dedicated no-WAN SSID, explicit supplicant/networkd ordering, deterministic address, and owner-only root-capable key policy preserve the read-only eMMC-backup boundary?
- For bootcount handling, is `upgrade_available=0` sufficient on this U-Boot build, or should the boot-success oneshot also set `bootcount=0` after live `fw_printenv` confirms the current env?
- Can Frank binary context or public source identify `/dev/ttymxc0` vs `/dev/ttymxc2` mapping with enough confidence, or should this remain live-confirm only?
- For thermal duration, what non-heating or low-risk test can distinguish Frank-enforced versus STM32-enforced duration without unsafe overnight operation?
