# Start Here

Give a new agent this instruction:

```text
Read START_HERE.md first, then README.md, SESSION_PAUSE_STATUS.md, NEXT_PHYSICAL_STEPS.md, notes/oncard-backup-payload-refresh-result-20260726.md, notes/sector0-only-p4-continuation-20260726.md, notes/pod3-oncard-backup-physical-runbook-20260726.md, notes/phase1-prefix-backup-attempt-20260726.md, notes/first-recovery-boot-result-20260726.md, notes/oncard-backup-partition-procedure-review-20260726.md, notes/backup-first-recovery-procedure-review-20260726.md, notes/j7-variscite-jtag-identification-20260726.md, notes/j10-corrected-receive-sweep-results-20260725.md, notes/j10-powered-receive-sweep-procedure-20260725.md, notes/j10-measurement-procedure-review-20260725.md, notes/unpowered-dmm-characterization-worksheet-20260725.md, notes/hardware-bringup-and-j10-findings-20260722.md, docs/eight-sleep-pod3-local-control-plan.md, and notes/pod3-forensics-findings-20260701.md. Do not boot the pod or write eMMC until the applicable physical gate and backup verification steps are satisfied.
```

This repository is the durable, sanitized source of truth for resuming the Eight Sleep Pod 3 local-control work if the current Linux live session disappears.

## Current State

- Original Eight Sleep SD card: stored away and must not be modified.
- Working 64 GB clone: sentinel written and recovery partition A prepared.
- Pod internal eMMC: still stock, not imaged yet, not modified yet.
- J10 fixture: terminal 3/B3 is Linux-to-Frozen and terminal 5/B1 is
  Frozen-to-Linux at 38400. A corrected, calibrated sweep completed on
  2026-07-25 and found no credible 115200-baud normal-boot console output on
  any unresolved J10 contact. U19's identity and location make an
  STM32/Frozen debug-test role a strong hypothesis, not a completed pin
  assignment.
- Exact DTB evidence routes `ttymxc3` through i.MX8 UART4 on SoM pins 83/85;
  their custom-carrier breakout is not identified.
- The photographed ten-pin `J7` on the removable Variscite SoM is officially
  documented processor JTAG, not UART. Free Sleep's TC2070 procedure targets a
  different 14-contact J7 on a different carrier revision.
- Photos show two four-hole groups near `RST`/`SD`/`SW4`/`BOOT` and J150 on
  the i.MX8 side. They are console candidates, not assigned pinouts.
- Immediate path: the first physical recovery boot failed safely because the
  active DTB disables both USB controllers; `POD3BACKUP` could never enumerate.
  Recovery Linux booted, factory reset did not run, eMMC was not mounted, and
  clean shutdown completed at about 6.9 seconds. Review
  `notes/first-recovery-boot-result-20260726.md`. The dedicated partition-4
  implementation and no-write dry run are complete. The authorized Phase-1
  copy reached exact length, but `POD3BACKUP` electrically disconnected during
  its first hash. A cooled full-speed read now proves the image bytes exactly
  match the independent clone-prefix hash. The later authorized ext4 journal
  recovery and structural check succeeded, but the mandatory post-repair hash
  caused a second physical USB disconnect under active cooling. Read
  `notes/phase1-prefix-backup-attempt-20260726.md` before touching that drive.
  The critical pre-p4 sector-0 and partition-table insurance is now committed
  under `recovery/`. The owner waived the full-prefix prerequisite; the
  corrected no-SanDisk p4 workflow created and independently verified the
  exact staging partition after one safe stop and exact sector-0 rollback.
  The fixed on-card payload refresh then completed and passed every offline
  hash, mask, ordering, mount, and read-only check. Continue from
  `notes/oncard-backup-payload-refresh-result-20260726.md` and the physical
  runbook; do not repeat the completed host writes.
- First-root path: use the modified recovery SD to back up eMMC read-only
  without requiring Wi-Fi or a console, after the reviewed exact clone-prefix
  rescue and on-card target are created. Inspect that image before selecting
  the later root-access path.
- Later controller direction: sidecar/MITM first, preserving stock thermal bridge. Full opensleep-style replacement remains a later reference path only after safety proof.
- No Home Assistant, MQTT, local-controller, recovery-Wi-Fi, or deterministic
  owner-SSH software is installed yet.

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
- Read the post-review procedure and unpowered worksheet:
  - `notes/j10-corrected-receive-sweep-results-20260725.md`
  - `notes/j10-powered-receive-sweep-procedure-20260725.md`
  - `notes/j10-measurement-procedure-review-20260725.md`
  - `notes/unpowered-dmm-characterization-worksheet-20260725.md`
- Do not treat either direction of the confirmed 38400 Frozen link as an
  interactive console or connect CP2102N TX to it.
- The corrected calibrated J10 sweep is complete. Do not repeat or extend it,
  use MM420 diode mode, or probe U19/SoM contacts with alligator clips.
- Do not choose the post-backup root-access path yet. It is no longer a
  prerequisite for the backup-only recovery boot; choose it after the verified
  eMMC image reveals the live normal-boot network, provisioning, and
  boot-environment state.
- Exact p4 creation and the updated clone-only payload refresh are complete.
  Do not rerun either host write.
- Give `notes/pod3-oncard-backup-physical-runbook-20260726.md` a final
  independent review and obtain explicit owner authorization before powering
  the Pod.
- The refresh must replace the recovery SD's old automatic
  `/dev/mmcblk2p3 /cage` entry with exactly
  `noauto,ro,noload 0 0`; otherwise local-fs can fsck or mount eMMC cage
  before the backup script's kernel read-only lock.
- `POD3BACKUP` is used on the laptop for the exact prefix rescue and audit
  evidence. Do not connect it to the Pod again under the current DTB.
- Clone p4 is exact ext4 label `POD3STAGE`, UUID
  `400554cb-10ab-446c-9100-cfcf327df0d9`, size `50293899264`, with marker
  `POD3_ONCARD_STAGE_TARGET_OK`.
- Bed unoccupied, thermal state idle/off, upstream power kill reachable.

Then follow `NEXT_PHYSICAL_STEPS.md`.

## First Recovery Boot Success Criteria

- One new backup directory contains `STATUS_SUCCESS`, persistent `run.log`,
  device-selection evidence, and no `STATUS_IN_PROGRESS` or `STATUS_FAILED`.
- Saved `/sys/devices/soc0/machine` output confirms the board identity.
- `pod3-recovery-backup.service` completed and cleanly unmounted clone
  partition 4.
- The backup selected the 14.6 GiB internal eMMC, not the approximately 64 GB
  recovery SD.
- `sha256sum -c *.sha256` passes for the eMMC image and cage archive.
- `gzip -t` passes for both compressed artifacts.

Root access, recovery Wi-Fi, and Home Assistant control are explicitly later
milestones.

Do not mount eMMC read-write until these are true and reviewed.

## Files To Read

- `README.md` - high-level summary and file map.
- `SESSION_PAUSE_STATUS.md` - exact pause state and GitHub state.
- `NEXT_PHYSICAL_STEPS.md` - physical first-boot checklist.
- `notes/backup-first-recovery-procedure-review-20260726.md` - independent
  audit and historical external-target hardening.
- `notes/oncard-backup-partition-procedure-review-20260726.md` - current exact
  clone-prefix rescue, p4 creation, runtime identity gates, no-write results,
  and review questions.
- `notes/phase1-prefix-backup-attempt-20260726.md` - failed authorized
  Phase-1 attempt, USB reset evidence, source reference hash, and safe pause.
- `notes/oncard-backup-payload-refresh-result-20260726.md` - completed
  fixed-target payload refresh and exact offline verification.
- `notes/pod3-oncard-backup-physical-runbook-20260726.md` - draft second-boot
  media, button, timing, observation, shutdown, and success-evidence gates.
- `notes/j10-physical-access-20260714.md` - baseline J10 audit, coordinates,
  voltage measurements, and Wi-Fi alternative.
- `notes/hardware-bringup-and-j10-findings-20260722.md` - current fixture map,
  power troubleshooting, receive-only capture matrix, and confirmed Frozen link.
- `notes/j10-corrected-receive-sweep-results-20260725.md` - calibrated sweep
  result, evidence limits, safe end state, and next-path decision.
- `notes/j7-variscite-jtag-identification-20260726.md` - conclusive SoM J7
  identification and the board-revision distinction from Free Sleep.
- `notes/j10-measurement-procedure-review-20260725.md` - post-review evidence
  gates, photo findings, retired powered work, and console-versus-Wi-Fi decision.
- `notes/unpowered-dmm-characterization-worksheet-20260725.md` - bounded
  no-power resistance worksheet for J10 and the console-candidate footprints.
- `docs/eight-sleep-pod3-local-control-plan.md` - full plan and reasoning.
- `notes/pod3-forensics-findings-20260701.md` - redacted local forensics findings.
- `PUSH_SCOPE.md` - what may and may not be committed.

## Files Not In This Repo

Do not expect the full forensics report, SD/eMMC images, SSH keys, Wi-Fi credentials, WireGuard configs, NetworkManager profiles, or provisioning archives to be present. They are intentionally excluded.

## Optional Offline Copy

GitHub is the durable digital copy, but it is still an online dependency. For extra resilience, copy this whole sanitized handoff repo to an offline USB drive after cloning or before shutting down the live session.

The future `POD3BACKUP` drive is a good place for this sanitized repo copy, as long as the full forensics report, eMMC images, SSH keys, Wi-Fi credentials, WireGuard configs, and provisioning material remain excluded.
