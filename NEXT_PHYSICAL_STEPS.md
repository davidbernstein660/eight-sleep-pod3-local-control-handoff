# Next Physical Steps

The Pod is powered off. The clone is prepared, but pod eMMC remains stock and
has not been imaged. Read `START_HERE.md` and
`notes/hardware-bringup-and-j10-findings-20260722.md` before continuing.

## Completed Hardware Work

- TC2050-IDC fits J10 without force.
- Every J10 path through the IDC cable and breakout is continuity-mapped.
- A4 maps to breakout terminal 9 and is confirmed ground.
- The series resistor measures `5.07 kOhm`.
- CP2102N receive-only wiring has been exercised with `TXD`, `3V`, and `5V`
  physically disconnected.
- Terminal 3/B3 is the 38400-baud Linux-to-Frozen command direction.
- Terminal 5/B1 is the 38400-baud Frozen-to-Linux return direction; all 52
  captured frames passed CRC validation.
- The local DTB routes logical recovery console `ttymxc3` through i.MX8 UART4
  on SoM pins 83/85, whose custom carrier breakout remains unidentified.
- The earlier no-boot/clicking condition was resolved by fully reseating the SD
  in the board slot. Normal board LED behavior returned.

## Next Access Work

Stop powered J10 probing. Do not connect CP2102N TX to terminal 3 or 5; it would
contend with an actively driven endpoint of the Frozen link.

The recommended path is a dry-run-first isolated-Wi-Fi SSH modifier for the
recovery SD. It must be independently reviewed before execution and must:

- remove the open `key_mgmt=NONE` profile;
- configure only a dedicated WAN-blocked SSID, treating its PSK as secret;
- explicitly start the correct wpa_supplicant instance and networkd WLAN file;
- provide deterministic addressing or a DHCP reservation;
- install an owner-only key for root-capable SSH on TCP 8822; and
- preserve the existing read-only eMMC-backup behavior.

The only evidence-based physical-console alternative is unpowered continuity
tracing from VAR-SOM connector pins 83/85 to an accessible carrier pad. Do not
guess that path from voltage or connector proximity.

## Access Gate Before First Recovery Boot

Prove one root-capable post-backup operator-access path:

- Physical serial: UART4 carrier routing from SoM pins 83/85 is identified by
  unpowered continuity before any adapter TX connection.
- Isolated Wi-Fi: dedicated WAN-blocked SSID, no open profile, deterministic
  network configuration, and owner-key root-capable SSH on TCP 8822.

The discovered bidirectional 38400 Frozen link does not satisfy this gate.

Also confirm:

- The original SD remains physically stored elsewhere.
- The inserted card is the prepared recovery clone identified by
  `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- External USB storage is ext4 label `POD3BACKUP` and contains marker
  `POD3_BACKUP_TARGET_OK`; re-identify it rather than trusting an old `/dev/sdX`.
- Bed is unoccupied, thermal state is idle/off, and upstream power kill is
  reachable.

## First Recovery Boot

Only continue after the access gate is proven and reviewed.

1. Insert the prepared recovery clone, never the original.
2. Attach the verified `POD3BACKUP` drive.
3. Establish the reviewed serial or isolated-Wi-Fi access path.
4. Hold the rear factory-reset button while applying power to force SD recovery
   boot. Partition A has already been modified so the destructive factory-reset
   service is masked.
5. Confirm the selected root-capable recovery access works.
6. Let `pod3-recovery-backup.service` image eMMC read-only to external storage.

Offline evidence says this unit uses the VAR-SOM Symphony DTB and configures
logical `ttymxc3` at 115200. Confirm the runtime machine identity rather than
assuming the physical transport.

## Runtime Checks After Root Access

```bash
cat /sys/devices/soc0/machine
cat /proc/cmdline
findmnt /
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
systemctl status pod3-recovery-backup.service --no-pager
systemctl is-enabled factory-reset.service disable-serialgetty.service \
  pod3-recovery-backup.service serial-getty@ttymxc3.service
ls -lah /run/pod3-recovery-backup
sed -n '1,240p' /run/pod3-recovery-backup/run.log
```

Find the timestamped backup directory on `POD3BACKUP`, then verify every hash:

```bash
find /mnt/pod3-backup/eight-pod3-backup -maxdepth 2 -type f -print
cd /mnt/pod3-backup/eight-pod3-backup/<timestamp>
sha256sum -c *.sha256
ls -lh emmc-stock-*.img.gz emmc-cage-*.tar.gz
```

Capture boot-environment evidence before any future bootcount write:

```bash
fw_printenv | grep -E \
  '^(mmcdev|mmcblk|mmcpart|bootcount|bootlimit|upgrade_available|altbootcmd|bootcmd)='
```

Do not run `mount -o rw`, `dd of=`, `mkfs`, `fdisk`, `parted`, `fw_setenv`, or
service masking against eMMC until backup hashes and logs have been reviewed.
