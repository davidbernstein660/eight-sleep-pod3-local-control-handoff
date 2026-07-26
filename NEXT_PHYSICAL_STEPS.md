# Next Physical Steps

The Pod is powered off. The clone is prepared, but pod eMMC remains stock and
has not been imaged. Read `START_HERE.md` and
`notes/j10-corrected-receive-sweep-results-20260725.md` before continuing.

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
- The CP2102N passed byte-for-byte loopback at 38400, 115200, and 921600.
- A corrected terminal-5 end-to-end control captured 6,405 bytes containing
  215 CRC-valid frames with no invalid or trailing bytes.
- The complete corrected 115200 normal-boot sweep found no credible console
  stream on unresolved J10 terminals 1, 2, 4, 6, 7, 8, or 10.
- The local DTB routes logical recovery console `ttymxc3` through i.MX8 UART4
  on SoM pins 83/85, whose custom carrier breakout remains unidentified.
- The earlier no-boot/clicking condition was resolved by fully reseating the SD
  in the board slot. Normal board LED behavior returned.
- Current photographs identify U19 beside J10 as an `STM32F030CCT6` and show
  two unpopulated four-hole groups near `RST`/`SD`/`SW4`/`BOOT`, plus J150 on
  the i.MX8 side. These are evidence and candidate locations, not pinouts.
- New photographs and the official Variscite datasheet conclusively identify
  the removable SoM's ten-contact `J7` as processor JTAG, including TRST and
  POR reset. It is not a UART header and is not Free Sleep's 14-contact J7.
- The same primary source confirms SoM pin 83 as UART4 RX, pin 85 as UART4 TX,
  and ordinary UART logic as 3.3 V. This improves a future direct-continuity
  fallback but does not make visual carrier-pad guessing safe.

## Next Access Work

The corrected procedure completed on 2026-07-25. It closed the missing-terminal
gap under a calibrated, metadata-preserving process. J10 did not expose
credible 115200-baud U-Boot or Linux console output during ordinary power-up.
Do not repeat the sweep or connect CP2102N TXD to J10.

The earlier unpowered resistance session produced a complete J10-to-ground
matrix. The photo-dependent candidate-footprint portion was stopped because
the pads could not be identified confidently. Do not resume that work with
alligator clips or uncertain pad locations.

The next practical access task is a dry-run-first isolated-Wi-Fi SSH modifier.
The photo-based J10-as-STM32-header interpretation remains a strong hypothesis,
not a complete pinout. It does not authorize STM32 flashing.

Do not attach the CP2102N or TC2070 to the removable SoM's J7. The public
TC2070/921600 procedure applies to a different 14-contact carrier footprint on
a different control-board revision.

Do not perform a powered capture merely because a four-hole group has a
ground/supply/high-impedance-looking resistance pattern. Resume physical UART
work only with suitable fine probes and direct, unpowered continuity from an
accessible carrier pad to SoM pin 85. Ground pin 89 is a useful local
cross-check after connector orientation is known, but it is not unique among
the connector's many ground contacts.

The Wi-Fi modifier must be independently reviewed before execution and must:

- remove the open `key_mgmt=NONE` profile;
- configure only a dedicated WAN-blocked SSID, treating its PSK as secret;
- explicitly start the correct wpa_supplicant instance and networkd WLAN file;
- provide deterministic addressing;
- install an owner-only key for root-capable SSH on TCP 8822 without granting
  root access to existing vendor keys; and
- preserve the existing read-only eMMC-backup behavior.

Wi-Fi is viable but not guaranteed: a bad supplicant unit, service ordering,
networkd file, address, or SSH policy can fail silently without a console. Do
not guess either access path from voltage or connector appearance.

## Access Gate Before First Recovery Boot

Prove one root-capable post-backup operator-access path:

- Current practical route: isolated Wi-Fi with a dedicated WAN-blocked SSID,
  no open profile, deterministic network configuration, and owner-key
  root-capable SSH on TCP 8822.
- Alternative only with new equipment: physical UART4 established by
  deterministic continuity using suitable fine probes. J10 has not supplied
  that route.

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
