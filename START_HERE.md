Done = Home Assistant displays both side temperatures and can set them, through stock Frank over MQTT.

# Start Here

## Current State — 2026-07-31

- The permanent path is settled: stock Frank connects to the owner bridge at
  `/run/eight-local/dac.sock`; the bridge later connects to MQTT and Home Assistant. The direct-UART control runtime is retired.
- The 19-check target namespace probe passed. The four local units are installed
  but stopped, and their enable marker was removed.
- During the first real commissioning start, runtime and hardware preparation
  succeeded. The command-14-only bridge exited before readiness, so Frank never started. Cleanup passed and no actuator command ran.
- Commit `29bf4e3` preserves the bridge exception and all four unit journals.
  It exists in Git, but the target retains the generic-error bridge because the later retry stopped before staging.
- The monolithic commissioning runner is retired for recovery. Installation is
  complete; repeatable operation uses the installed units directly.
- Pod power is unknown; the refill/flush is incomplete. Confirm power before
  target contact. No live action is currently authorized.

## Single Next Action

After separate owner authorization and power confirmation, read the retained bridge journal for both boots:

```sh
journalctl -u eight-local-frank-bridge.service --no-pager -b -1
journalctl -u eight-local-frank-bridge.service --no-pager -b
```

This action is read-only. Do not update a file, create the enable marker, or start a service. Diagnose only from the retained journal.

## Remaining Work Order

Steps 1–11 complete; detail in `docs/frank-local-control-plan.md`.

12. Read both bridge journals as the single next action above.
13. Only if they are insufficient, review one small bridge-only recovery:
    verify hashes, replace only the bridge script, create the marker, start and verify only the bridge, capture its journal, then stop it and remove the marker. Do not start hardware or Frank.
14. Separately commission stock Frank read-only through command 14; confirm Sensor readiness and that Frank holds no `/dev/i2c-1` descriptor.
15. Add the Frank control adapter: bounded setpoints and finite leases,
    command-18 stop with inactive confirmation, bounded prime, and independent
    reset fallback.
16. Add bidirectional MQTT and native Home Assistant discovery for two climate entities plus availability/status sensors.

## Authority And Safety Boundaries

- This repository grants no Pod power, SSH, service, hardware, broker, Home Assistant, installation, or deployment authority.
- Do not revive the direct-UART runtime or the monolithic commissioning runner.
- A bridge-only recovery must not start the hardware initializer or Frank.
- Before command 13 can exist, command 18, positive inactive-state confirmation,
  and independent PCAL reset fallback must precede teardown. A bridge or Frank stop is not an actuator stop.
- If stop cannot be confirmed in software, the smart plug is the final fallback.

Detailed evidence and completed work are in `docs/frank-local-control-plan.md`.
The operator checklist is `NEXT_PHYSICAL_STEPS.md`; the pause record is `SESSION_PAUSE_STATUS.md`.
