# Session Pause Status - 2026-07-01

This repo preserves the sanitized state before any physical Pod recovery boot.

## GitHub Remote

- Repository: `davidbernstein660/eight-sleep-pod3-local-control-handoff`
- URL: https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
- Visibility: private
- Default branch: `main`

## Current Project State

- Original Eight Sleep SD card is not to be touched.
- Working clone has sentinel and partition-A recovery modifications.
- Internal pod eMMC remains stock and has not been imaged or modified yet.
- Physical recovery boot has not been attempted.
- User does not yet have the required 3.3 V UART adapter, so the project is paused before hardware testing.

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

- 3.3 V USB-UART adapter, not 5 V.
- Jumper leads for GND/TX/RX. Do not connect VCC/5 V.
- External USB backup media with an ext4 partition labeled `POD3BACKUP`.
- Marker file on that partition: `POD3_BACKUP_TARGET_OK`.
- Enough free space for the compressed eMMC image and cage tar.

## Hard Stop

Do not boot the modified recovery SD until UART and the `POD3BACKUP` drive are ready.
Do not mount eMMC read-write until the first recovery backup completes and hashes verify.
