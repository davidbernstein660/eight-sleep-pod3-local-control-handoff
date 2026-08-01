# Frank Control Watchdog Block 1 Review — 2026-08-01

## Review Object

- Base: `c86bb95`.
- Reviewed head: `95d4bf401846c28e770c36d7841de98337d460db`.
- Branch: `agent/add-frank-control-watchdog`.
- Independent disposition: **PASS** (Claude).
- No Pod, broker, Home Assistant, service, UART, I2C, smart-plug, or backup
  operation formed part of the review.

## Independently Reproduced

- 663-test full suite: PASS.
- 17 retained command-14 transaction tests: PASS.
- `MANIFEST.sha256`: 408/408 PASS.
- generic systemd-247 verifier: PASS.
- `git diff --check`: PASS.
- Python 3.9 grammar and deferred annotations: PASS for all six new
  target-executed sources.

The reviewer independently traced the fixed 30-second MCU lease, the
40-second client-liveness deadline, arm-before-control ordering, confirmed-set
renewal, non-renewing status/stop/poll paths, startup `UNARMED` state,
confirmed-status-only `IDLE`, sequence/missing-state watchdog trips, the sole
watchdog `OnFailure=` e-stop edge, and the then-root-only control socket.

The reviewer concluded that failure means non-renewal structurally and that
the separate watchdog cannot write the state it judges. The ordering
`30-second lease < 40-second watchdog` means autonomous MCU expiry is no
longer the only stop mechanism: if expiry fails, the watchdog dispatches the
independent reset-hold e-stop at the later bound.

## Operational Finding Carried Forward

The reviewed control units use
`/etc/eight-local/ENABLE_REVIEWED_FRANK_CONTROL`; the earlier command-14
transaction uses `ENABLE_REVIEWED_FRANK_READ_ONLY`. Once the new unit files
replace the installed read-only files, the old command-14 runner cannot start
them. This is fail-safe and intentional, but it is a one-way deployment
boundary.

The later attended procedure must therefore run its last known-good,
non-actuating command-14 preflight before replacing unit files. After
replacement, an unexpected lifecycle result aborts and powers off; it does
not improvise a rollback to the old transaction.

This PASS reviews offline implementation only. It grants no deployment,
actuation, Pod power, SSH, or broker authority.
