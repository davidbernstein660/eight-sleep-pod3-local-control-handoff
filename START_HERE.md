# Start Here

Give a new agent this instruction:

```text
Read START_HERE.md first, then README.md, SESSION_PAUSE_STATUS.md, NEXT_PHYSICAL_STEPS.md, notes/hardware-bringup-and-j10-findings-20260722.md, docs/eight-sleep-pod3-local-control-plan.md, and notes/pod3-forensics-findings-20260701.md. Do not boot the pod or write eMMC until the physical gate and backup verification steps are satisfied.
```

This repository is the durable, sanitized source of truth for resuming the Eight Sleep Pod 3 local-control work if the current Linux live session disappears.

## Current State

- Original Eight Sleep SD card: stored away and must not be modified.
- Working 64 GB clone: sentinel written and recovery partition A prepared.
- Pod internal eMMC: still stock, not imaged yet, not modified yet.
- J10 fixture: fitted and continuity-mapped. Terminal 3/B3 is locally confirmed
  as a 38400-baud Linux-to-Frozen command line, not the Linux console.
- First-root path: modified recovery SD boots a recovery Linux environment, disables factory reset, and backs up eMMC read-only to external storage. Post-backup operator access is still gated on either a proven interactive physical console or a separately reviewed isolated-Wi-Fi SSH configuration.
- Later controller direction: sidecar/MITM first, preserving stock thermal bridge. Full opensleep-style replacement remains a later reference path only after safety proof.

## Durable State That Survives The Live Session

- The physical original SD card is the golden master.
- The physical working clone is self-identifying by sentinel:

```text
CLONE_TOKEN_20260701T084019Z_2a1b2995
```

- The working clone also contains its partition-A modification manifest:

```text
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
```

- This private GitHub repository contains sanitized docs and scripts:

```text
https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
```

## State That Does Not Need To Survive

- The full local forensics report may disappear with the live session:

```text
/home/ubuntu/eight-pod3-forensics-20260701-074825Z
```

That report is sensitive and intentionally not committed. It can be regenerated from the clone using `scripts/inspect_pod3_clone.sh` if needed.

- GitHub CLI credentials under `/home/ubuntu/.config/gh/hosts.yml` are live-session convenience only. Re-authenticate with `gh auth login` if needed in a future session.

## Resume From A Fresh Linux Session

1. Clone this private repo.

This repo is private. Authenticate before cloning, or the clone may fail with a misleading `repository not found` error. Use one of:

- `gh auth login`, then clone over HTTPS.
- A GitHub personal access token with private-repo access.
- An SSH key that has access to the repo.

```bash
gh auth login
git clone https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff.git
cd eight-sleep-pod3-local-control-handoff
```

2. Attach only the working clone. Keep the original SD physically stored elsewhere.

3. Identify the block device and mount all three partitions read-only.

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
sudo mkdir -p /mnt/podA /mnt/podB /mnt/podCage
sudo mount -o ro /dev/sdX1 /mnt/podA
sudo mount -o ro /dev/sdX2 /mnt/podB
sudo mount -o ro /dev/sdX3 /mnt/podCage
```

Replace `/dev/sdX` with the actual whole-disk device. Do not use labels or UUIDs to select the card.

4. Confirm the sentinel and dry-run identity checks.

```bash
ls -lah /mnt/podCage
sudo sed -n '1,80p' /mnt/podCage/CLONE_TOKEN_20260701T084019Z_2a1b2995
sudo scripts/mark_clone_sentinel.sh \
  --target /dev/sdX \
  --cage-mount /mnt/podCage \
  --token RESUME_DRY_RUN_ONLY
```

The dry-run must report exactly one `A`/`B`/`cage` triad and write nothing.

5. If the old forensics report is missing, regenerate it read-only.

```bash
sudo scripts/inspect_pod3_clone.sh \
  --pod-a /mnt/podA \
  --pod-b /mnt/podB \
  --pod-cage /mnt/podCage \
  --out-dir /home/ubuntu/eight-pod3-forensics-$(date -u +%Y%m%d-%H%M%SZ)
```

Treat the regenerated report as secret material. Do not commit it.

6. Verify the prepared recovery-SD state if desired.

```bash
readlink /mnt/podA/etc/systemd/system/factory-reset.service
readlink /mnt/podA/etc/systemd/system/disable-serialgetty.service
readlink /mnt/podA/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service
readlink /mnt/podA/etc/systemd/system/getty.target.wants/serial-getty@ttymxc3.service
sed -n '1,40p' /mnt/podA/etc/systemd/system/serial-getty@ttymxc3.service.d/override.conf
bash -n /mnt/podA/opt/eight-local/bin/pod3-recovery-backup.sh
```

Expected:

- `factory-reset.service` -> `/dev/null`
- `disable-serialgetty.service` -> `/dev/null`
- backup unit enabled as `../pod3-recovery-backup.service`
- `serial-getty@ttymxc3.service` -> `/lib/systemd/system/serial-getty@.service`
- serial override contains `ExecStart=-/sbin/agetty --autologin root -8 -L %I 115200 $TERM`

## Next Physical Gate

Do not boot the modified recovery SD until all of these are ready:

- Read `notes/hardware-bringup-and-j10-findings-20260722.md` in full.
- Do not treat terminal 3's confirmed 38400 Frozen command stream as an
  interactive console. Logical `ttymxc3` at 115200 is still not physically
  located.
- Choose and prove one post-backup access path:
  - Physical serial: receive-only capture establishes a real recovery console signal, and device RX is separately identified and reviewed before any adapter TX connection. The fit, continuity map, and A4/terminal-9 ground checks are already complete.
  - Isolated-Wi-Fi SSH: a dry-run-first recovery-SD modifier explicitly starts wpa_supplicant/networkd for a dedicated WAN-blocked SSID, installs an owner-only root-capable key path, and has been independently reviewed.
- External USB storage with an ext4 partition labeled `POD3BACKUP`. In this live session it was prepared as `/dev/sdc1`, UUID `426feb3a-3556-4579-875c-9604ca35f604`; re-identify in future sessions.
- Marker file on that partition: `POD3_BACKUP_TARGET_OK`.
- Bed unoccupied, thermal state idle/off, upstream power kill reachable.

Then follow `NEXT_PHYSICAL_STEPS.md`.

## First Recovery Boot Success Criteria

- The selected and reviewed access path works. If physical serial is selected, boot output and the root autologin shell appear on logical `ttymxc3`; if SSH is selected, owner-key login reaches a deliberately configured root-capable recovery account on the isolated network.
- `cat /sys/devices/soc0/machine` confirms the board identity.
- `pod3-recovery-backup.service` completes.
- The backup selected the internal eMMC, expected to be about 8 GB, not the 64 GB SD.
- `sha256sum -c *.sha256` passes for the eMMC image and cage archive.

Do not mount eMMC read-write until these are true and reviewed.

## Files To Read

- `README.md` - high-level summary and file map.
- `SESSION_PAUSE_STATUS.md` - exact pause state and GitHub state.
- `NEXT_PHYSICAL_STEPS.md` - physical first-boot checklist.
- `notes/j10-physical-access-20260714.md` - baseline J10 audit, coordinates,
  voltage measurements, and Wi-Fi alternative.
- `notes/hardware-bringup-and-j10-findings-20260722.md` - current fixture map,
  power troubleshooting, receive-only capture matrix, and confirmed Frozen link.
- `docs/eight-sleep-pod3-local-control-plan.md` - full plan and reasoning.
- `notes/pod3-forensics-findings-20260701.md` - redacted local forensics findings.
- `PUSH_SCOPE.md` - what may and may not be committed.

## Files Not In This Repo

Do not expect the full forensics report, SD/eMMC images, SSH keys, Wi-Fi credentials, WireGuard configs, NetworkManager profiles, or provisioning archives to be present. They are intentionally excluded.

## Optional Offline Copy

GitHub is the durable digital copy, but it is still an online dependency. For extra resilience, copy this whole sanitized handoff repo to an offline USB drive after cloning or before shutting down the live session.

The future `POD3BACKUP` drive is a good place for this sanitized repo copy, as long as the full forensics report, eMMC images, SSH keys, Wi-Fi credentials, WireGuard configs, and provisioning material remain excluded.
