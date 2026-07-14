# Next Physical Steps

Stop here until hardware is ready. The clone is prepared; the pod eMMC is still untouched.

Read `START_HERE.md` and `notes/j10-physical-access-20260714.md` before using this checklist in a fresh session.

## Parts / Setup

- Adafruit CP2102N Friend is available but must not yet be connected to J10.
- Tag-Connect `TC2050-IDC`, SchmalzTech `ST-HDR-2-5-FT`, and an axial resistor assortment are ordered. They have not yet passed the physical fit and continuity-map gates.
- Initial characterization is receive-only. CP2102N `TX`, `3V`, and `5V` remain physically unwired; only confirmed ground and one candidate signal through a measured 4.7 kOhm resistor may reach `GND` and `RX`.
- J10 mechanical fit, complete cable mapping, and electrical purpose remain unproven until the ordered fixture is tested unpowered.
- External USB storage is prepared as ext4 label `POD3BACKUP` with marker `POD3_BACKUP_TARGET_OK`. Current live-session identity: `/dev/sdc1`, UUID `426feb3a-3556-4579-875c-9604ca35f604`. Re-identify it in any future session before trusting device names.
- Enough free space for an approximately 8 GB eMMC image, compressed, plus cage archive/logs.
- Offline sanitized handoff copy is present on the USB drive under `handoff-copy/eight-sleep-pod3-local-control-handoff/`; keep full forensics reports, images, and secrets out of that handoff copy.
- Upstream power kill reachable. Bed unoccupied and thermal state idle/off.

## Access Gate Before First Recovery Boot

Prove one post-backup operator-access path before booting the modified recovery SD:

### Physical serial path

1. Perform a no-force, unpowered TC2050 fit test.
2. Continuity-map all ten J10 contacts through the pogo probe, ribbon cable, and breakout.
3. Re-confirm A4 ground through the assembled fixture.
4. With CP2102N `TX`, `3V`, and `5V` physically unwired, use receive-only captures to establish whether J10 carries the logical `ttymxc3` console at `115200 8N1`.
5. Identify and review any device-RX connection separately before enabling adapter TX. A receive-only signal is not enough to prove an interactive shell path.

### Isolated-Wi-Fi SSH path

Prepare and independently review a dry-run-first recovery-SD modifier that:

- removes the open `key_mgmt=NONE` profile;
- installs a temporary dedicated WAN-blocked SSID and treats its PSK as secret;
- explicitly starts the correct wpa_supplicant instance after `variscite-wifi.service`;
- installs an active networkd WLAN configuration with a deterministic address or DHCP reservation;
- enables owner-key, root-capable recovery access on TCP 8822 without making the vendor keys root-capable.

The current image is not sufficient for this path: it powers the Wi-Fi radio but has no enabled wpa_supplicant instance or active station `.network` file, and SSH currently permits only user `rewt`.

## First Recovery Boot Expected Behavior

Only continue after one access path above has been proven and reviewed.

1. Insert the modified cloned SD, not the original.
2. Attach the external `POD3BACKUP` drive.
3. Establish the reviewed physical-serial or isolated-Wi-Fi SSH access path.
4. Hold the rear button on power-on to force SD recovery boot.
5. Expect the selected root-capable recovery access path to become available.
6. Expect `pod3-recovery-backup.service` to image eMMC read-only to the external backup target.

Offline evidence says this unit boots the VAR-SOM Symphony DTB (`fdt_file=imx8mm-var-som-symphony-eight.dtb`), and partition A already enables a logical root-autologin console on `ttymxc3` at 115200. That does not establish which physical connector, if any, exposes `ttymxc3`. Still confirm the runtime machine string during first recovery boot.

## Runtime Checks After Root Access

Run these after a serial shell or root-capable recovery SSH session appears:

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
