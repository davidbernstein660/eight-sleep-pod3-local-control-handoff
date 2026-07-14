# Session Pause Status - Updated 2026-07-14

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
- User has an Adafruit CP2102N Friend. J10 is not yet identified as the recovery console and no UART connection has been made.
- J10 ground coordinate A4 and powered idle voltages are documented in `notes/j10-physical-access-20260714.md`; no pad has been assigned TX or RX.
- TC2050-IDC probe, IDC breakout, and resistor assortment are ordered. The project is paused for an unpowered fit/continuity test or, alternatively, a reviewed isolated-Wi-Fi SSH modifier.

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

- Perform a no-force fit test with the ordered `TC2050-IDC` and continuity-map all ten paths through the `ST-HDR-2-5-FT` breakout before any powered connection.
- Initial serial characterization is receive-only: CP2102N `TX`, `3V`, and `5V` remain physically unwired; candidate signal reaches RX only through a measured 4.7 kOhm resistor.
- Alternatively, build and independently review a dry-run-first isolated-Wi-Fi SSH modifier; the current recovery image is not network-ready by itself.
- External USB backup media is prepared: `/dev/sdc1` was formatted ext4 with label `POD3BACKUP`, UUID `426feb3a-3556-4579-875c-9604ca35f604`, and marker file `POD3_BACKUP_TARGET_OK`.
- The backup USB also contains an offline sanitized handoff copy under `handoff-copy/eight-sleep-pod3-local-control-handoff/`; `sha256sum -c MANIFEST.sha256` passed in that copy.
- Enough free space remains for the compressed eMMC image and cage tar.

## Hard Stop

Do not boot the modified recovery SD until one root-capable post-backup access path is physically proven or separately scripted and reviewed, and the `POD3BACKUP` drive is ready.
Do not infer that J10 carries `ttymxc3` from the recovery image's logical console configuration.
Do not mount eMMC read-write until the first recovery backup completes and hashes verify.

## Quick Resume Order

1. Clone this repo.
2. If cloning from a fresh machine, authenticate first with `gh auth login`, a PAT, or an authorized SSH key.
3. Read `START_HERE.md`.
4. Attach only the working clone, not the original.
5. Mount `A`, `B`, and `cage` read-only.
6. Confirm sentinel `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
7. Regenerate forensics if needed.
8. Read `notes/j10-physical-access-20260714.md` and choose the proven-serial or reviewed-Wi-Fi access gate.
9. Follow `NEXT_PHYSICAL_STEPS.md` only after that access gate and `POD3BACKUP` are ready.
