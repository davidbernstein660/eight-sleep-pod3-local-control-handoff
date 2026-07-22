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
- Terminal 3/B3 is confirmed as a 38400-baud Linux-to-Frozen command line. It
  is not the recovery console.
- The earlier no-boot/clicking condition was resolved by fully reseating the SD
  in the board slot. Normal board LED behavior returned.

## Optional Next J10 Characterization

The physical-console access gate is still open. If continuing J10 discovery:

1. Keep the Pod powered off while changing any fixture connection.
2. Re-check terminal 9 to CP2102N ground.
3. Move the resistor-protected CP2102N RX lead to terminal 5/B1, the remaining
   untested high-idle candidate.
4. Confirm CP2102N `TXD`, `3V`, and `5V` have no wires attached.
5. Start a receive-only `115200 8N1` raw capture before applying normal Pod
   power. Disable hardware and software flow control.
6. Preserve and classify any output before changing baud rate or terminals.
7. Power the Pod off before any physical move.

Do not connect adapter TX even if readable output appears. A candidate console
TX must first be distinguished from another MCU or factory-test stream, then
the corresponding device-RX path must be identified and reviewed separately.

If J10 does not yield a console, the alternative remains a dry-run-first,
independently reviewed isolated-Wi-Fi SSH modifier for the recovery SD. The
current recovery image is not network-ready by itself.

## Access Gate Before First Recovery Boot

Prove one root-capable post-backup operator-access path:

- Physical serial: readable recovery console plus separately proven device-RX
  path before CP2102N TX is ever connected.
- Isolated Wi-Fi: dedicated WAN-blocked SSID, no open profile, deterministic
  network configuration, and owner-key root-capable SSH on TCP 8822.

The discovered 38400 Frozen line does not satisfy this gate.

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
