# Next Physical Steps

Stop here until hardware is ready. The clone is prepared; the pod eMMC is still untouched.

Read `START_HERE.md` before using this checklist in a fresh session.

## Parts / Setup

- 3.3 V USB-UART adapter, not 5 V. User has an Adafruit CP2102N Friend.
- Jumper leads for GND, TX, RX. Do not connect 5 V/VCC to the pod.
- External USB storage is prepared as ext4 label `POD3BACKUP` with marker `POD3_BACKUP_TARGET_OK`. Current live-session identity: `/dev/sdc1`, UUID `426feb3a-3556-4579-875c-9604ca35f604`. Re-identify it in any future session before trusting device names.
- Enough free space for an approximately 8 GB eMMC image, compressed, plus cage archive/logs.
- Offline sanitized handoff copy is present on the USB drive under `handoff-copy/eight-sleep-pod3-local-control-handoff/`; keep full forensics reports, images, and secrets out of that handoff copy.
- Upstream power kill reachable. Bed unoccupied and thermal state idle/off.

## First Recovery Boot Expected Behavior

1. Insert the modified cloned SD, not the original.
2. Attach the external `POD3BACKUP` drive.
3. Attach UART to the confirmed console header at 115200 8N1.
4. Hold the rear button on power-on to force SD recovery boot.
5. Expect root autologin on `ttymxc3`.
6. Expect `pod3-recovery-backup.service` to image eMMC read-only to the external backup target.

Offline evidence says this unit boots the VAR-SOM Symphony DTB (`fdt_file=imx8mm-var-som-symphony-eight.dtb`), and partition A already enabled `serial-getty@ttymxc3.service`. Still confirm the runtime machine string during first recovery boot.

## Runtime Checks Over Serial

Run these after the recovery shell appears:

```bash
cat /sys/devices/soc0/machine
cat /proc/cmdline
findmnt /
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
systemctl status pod3-recovery-backup.service --no-pager
systemctl is-enabled factory-reset.service disable-serialgetty.service pod3-recovery-backup.service serial-getty@ttymxc3.service
ls -lah /run/pod3-recovery-backup
sed -n '1,240p' /run/pod3-recovery-backup/run.log
```

Find the backup output directory on the mounted `POD3BACKUP` drive, then verify hashes before any eMMC write:

```bash
find /mnt/pod3-backup/eight-pod3-backup -maxdepth 2 -type f -print
cd /mnt/pod3-backup/eight-pod3-backup/<timestamp>
sha256sum -c *.sha256
ls -lh emmc-stock-*.img.gz emmc-cage-*.tar.gz
```

Also capture boot-env evidence before relying on any future bootcount edits:

```bash
fw_printenv | grep -E '^(mmcdev|mmcblk|mmcpart|bootcount|bootlimit|upgrade_available|altbootcmd|bootcmd)='
```

Do not run any `mount -o rw`, `dd of=`, `mkfs`, `fdisk`, `parted`, `fw_setenv`, or service masking against eMMC until the backup hashes pass and the logs are reviewed.
