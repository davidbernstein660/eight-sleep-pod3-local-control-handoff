# Session Pause Status - 2026-07-01

This repo preserves the sanitized state before any physical Pod recovery boot.

For a fresh agent or fresh Linux session, read `START_HERE.md` first. It contains the resume procedure and the commands to re-identify the clone and regenerate volatile artifacts.

## GitHub Remote

- Repository: `davidbernstein660/eight-sleep-pod3-local-control-handoff`
- URL: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
- Visibility: private
- Default branch: `main`
- Fresh sessions must authenticate to GitHub before cloning this private repo.

## Current Project State

- Original Eight Sleep SD card is not to be touched.
- Working clone has sentinel and partition-A recovery modifications.
- Internal pod eMMC remains stock and has not been imaged or modified yet.
- Physical recovery boot has not been attempted.
- User does not yet have the required 3.3 V UART adapter, so the project is paused before hardware testing.

## What Survives A Live-Session Loss

- Original SD card: physical golden master, stored away.
- Modified clone: physical working media with sentinel `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- On-clone manifest: `/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt`.
- This private GitHub repository: sanitized docs and scripts.
- Optional extra insurance: an offline USB copy of this sanitized repo, excluding reports/images/secrets.

## What Is Regenerable

- Full forensics report: regenerate with `scripts/inspect_pod3_clone.sh` after mounting the clone read-only.
- GitHub CLI auth: rerun `gh auth login` in a future live session if needed.
- Local working copies under `/home/ubuntu`: reclone this repo if needed.

## Prepared Clone Summary

Partition A changes already written to the working clone:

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

## Next Required Physical Items

- 3.3 V USB-UART adapter, not 5 V. User has an Adafruit CP2102N Friend.
- Jumper leads for GND/TX/RX. Do not connect VCC/5 V.
- External USB backup media is prepared: `/dev/sdc1` was formatted ext4 with label `POD3BACKUP`, UUID `426feb3a-3556-4579-875c-9604ca35f604`, and marker file `POD3_BACKUP_TARGET_OK`.
- The backup USB also contains an offline sanitized handoff copy under `handoff-copy/eight-sleep-pod3-local-control-handoff/`; `sha256sum -c MANIFEST.sha256` passed in that copy.
- Enough free space remains for the compressed eMMC image and cage tar.

## Hard Stop

Do not boot the modified recovery SD until UART and the `POD3BACKUP` drive are ready.
Do not mount eMMC read-write until the first recovery backup completes and hashes verify.

## Quick Resume Order

1. Clone this repo.
2. If cloning from a fresh machine, authenticate first with `gh auth login`, a PAT, or an authorized SSH key.
3. Read `START_HERE.md`.
4. Attach only the working clone, not the original.
5. Mount `A`, `B`, and `cage` read-only.
6. Confirm sentinel `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
7. Regenerate forensics if needed.
8. Follow `NEXT_PHYSICAL_STEPS.md` only after UART and `POD3BACKUP` are ready.
