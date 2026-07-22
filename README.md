# Eight Sleep Pod 3 Local-Control Handoff

This repository is a sanitized handoff bundle for the Eight Sleep Pod 3 SD-card local-control project. It is intended to survive the current Linux live session going away.

Start with [START_HERE.md](START_HERE.md). It is the primary resume guide for a new agent or a fresh Linux session.

This repository is private. A fresh machine must authenticate to GitHub with `gh auth login`, a PAT, or an authorized SSH key before cloning.

## Current Status

- Original Eight Sleep SD card: backed up earlier and physically stored away.
- Working 64 GB clone: sentinel written and recovery partition A prepared.
- Internal pod eMMC: still pristine stock; not yet imaged and not yet modified.
- J10 hardware: terminal 3/B3 is Linux-to-Frozen and terminal 5/B1 is
  Frozen-to-Linux, both at 38400 baud. J10 is not the recovery console.
- Console evidence: the local DTB maps `ttymxc3` to i.MX8 UART4 on SoM pins
  83/85; the custom carrier breakout is unidentified.
- Current path: reviewed isolated-Wi-Fi SSH access -> modified recovery SD -> read-only eMMC backup -> root-capable recovery shell -> offline eMMC hardening -> sidecar/MITM local control.
- Controller direction later: custom/hardened sidecar or MITM preserving stock thermal bridge first. Opensleep/full replacement remains a reference path, not the current first controller.

## Prepared Clone State

The clone has been modified on partition A only:

- `factory-reset.service` masked to `/dev/null`.
- `multi-user.target.wants/factory-reset.service` removed.
- `pod3-recovery-backup.service` installed and enabled.
- `disable-serialgetty.service` masked to `/dev/null`.
- `sysinit.target.wants/disable-serialgetty.service` removed.
- `serial-getty@ttymxc3.service` enabled.
- `serial-getty@ttymxc3.service.d/override.conf` installed for recovery-only root autologin.

Manifest on the clone:

```text
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
```

## Hard Stop

Do not boot the modified recovery SD until all are ready:

- One proven post-backup access path: preferably an independently reviewed
  isolated-Wi-Fi SSH configuration, or a UART4 carrier route established by
  unpowered continuity from SoM pins 83/85.
- Do not connect CP2102N TX to either side of the active J10 Frozen link.
- External ext4 backup target labeled `POD3BACKUP` with marker file `POD3_BACKUP_TARGET_OK`.

The first recovery boot is a real-world test. It should be treated as read-only with respect to eMMC. Do not mount eMMC read-write until the backup image and cage archive are verified.

## Sensitive Data Warning

Do not commit or paste the full forensics report directory. It may contain `/etc/shadow`, SSH keys, Wi-Fi/provisioning material, and device identity. This bundle intentionally includes only redacted notes and scripts.

Sensitive local report path that should remain uncommitted:

```text
/home/ubuntu/eight-pod3-forensics-20260701-074825Z
```

If that report is lost with the live session, regenerate it read-only with `scripts/inspect_pod3_clone.sh` after mounting the clone read-only. Do not commit the regenerated report.

For extra resilience, keep an offline copy of this sanitized handoff repo on a USB drive. Do not copy the full forensics report, images, or secrets into that offline handoff copy.

## Included Files

- `START_HERE.md` - primary resume guide and fresh-session procedure.
- `SESSION_PAUSE_STATUS.md` - exact pause state and GitHub state.
- `PUSH_SCOPE.md` - intended GitHub commit scope and exclusions.
- `docs/eight-sleep-pod3-local-control-plan.md` - main plan and current state.
- `notes/pod3-forensics-findings-20260701.md` - redacted evidence summary.
- `notes/j10-physical-access-20260714.md` - baseline physical-access evidence,
  J10 coordinate system, and Wi-Fi alternative.
- `notes/hardware-bringup-and-j10-findings-20260722.md` - current hardware
  troubleshooting, verified fixture map, capture matrix, and protocol finding.
- `scripts/inspect_pod3_clone.sh` - read-only clone forensics collector.
- `scripts/mark_clone_sentinel.sh` - first clone-only sentinel writer.
- `scripts/prepare_recovery_sd_first_root.sh` - recovery SD preparation script already executed against the clone.
- `NEXT_PHYSICAL_STEPS.md` - physical prep and first boot checklist.
- `MANIFEST.sha256` - hashes of included handoff files.
