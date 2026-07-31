Done for release 1 = Home Assistant can set and confirm independent left/right
level-derived effective temperatures through stock Frank over local MQTT, with
availability and renewable finite leases no longer than 900 seconds.

Done for release 2 = Home Assistant replaces those level-derived values with
independently measured left/right temperatures. Command 14 does not provide
that measurement.

# Start Here

## Current State — 2026-07-31

- The selected hybrid path is stock Frank connecting to the owner bridge at
  `/run/eight-local/dac.sock`, followed by a separate unprivileged MQTT
  process and native Home Assistant discovery. Stock Frank remains the sole
  long-running UART owner.
- The target namespace probe passed. Historical target evidence says the four
  custom units and six helpers are installed but stopped, the enable marker is
  absent, and the preceding protocol core remains installed. Reconfirm this
  only as part of a separately reviewed live transaction.
- The bridge-only diagnostic proved target Python lacks `dataclasses`.
  Commit `be40028` removed that dependency and `decimal`; its historical
  checkpoint was 558 tests and a 306-entry manifest. A later no-change target
  probe proved `enum` and `threading` import.
- At current HEAD `c2a250d`, the local suite passes 567 tests and the manifest
  covers 308 entries. Only 74 named tests cover the active Frank path, and the
  nine tests for the new commissioning runner are static source assertions.
  The systemd graph verifier currently exits zero with `SKIP` because its
  retained stock-root fixture was lost with the prior live session; do not
  count that as a pass.
- Frank has not successfully started under the custom stack. No live command
  14, inactive-state result, or Frank `/dev/i2c-1` ownership result exists.
- Independent review found the committed command-14 runner unsafe to execute
  unchanged. It has not received live authority.
- This live Linux root is a non-persistent `/cow` overlay. Keep new work in
  small reviewed commits and push promptly, or move the working tree to
  persistent storage before larger implementation work.
- `POD3BACKUP` is present as unmounted `/dev/sdb1`, but this session reports
  `/sys/block/sdb/ro=0` and `/sys/class/block/sdb1/ro=0`. Contrary to the
  reviewer addendum, it is not currently kernel-locked read-only. No mount or
  block setting was changed during this sweep. Before any later authorized
  inspection, re-resolve the drive by its recorded identity and restore
  whole-disk kernel read-only protection before a read-only mount.

## Single Next Action — Offline Code Only

Harden the command-14 commissioning path and its tests. The reviewed change
must:

1. make cleanup precede evidence output and bound service stop and journal
   collection;
2. arm cleanup before marker creation and give signals explicit failing exit
   status;
3. install the core by verified same-filesystem atomic rename;
4. verify the pinned stock Frank binary, machine configuration, stock unit,
   installed helpers, units, candidate core, and staged transaction;
5. replace the vacuous `/proc/$pid/fd/*` scan with a positive live-process
   gate and character-device identity comparison, rechecking Frank afterward;
6. require correct `ActiveState` and `SubState` and a fresh, sequenced status;
7. log bounded bridge failure reasons without status values or identity;
8. capture raw journals only into protected bounded evidence and print only an
   allowlisted/redacted summary;
9. define and test both failure cleanup and success teardown; and
10. replace the nine static runner assertions with executable success,
    failure, signal, stale-status, missing-process, and cleanup tests,
    explicitly replacing
    `test_success_is_explicit_and_leaves_services_active`, which enforces the
    retired leave-active behavior.

Rebuild the disposable stock-systemd fixture from a retained stock rootfs
outside the repository before counting the host unit-graph check. It is
temporary secret-bearing extracted material excluded by `PUSH_SCOPE.md`; never
commit it. Change `tests/verify_pod3_frank_systemd.sh` to fail or return a
distinct nonzero result when the fixture is absent, rather than exiting zero
after `SKIP`. Then run the focused and full suites and obtain independent
review of the exact diff.

No power cycle, SSH session, staging, service action, or command-14
commissioning belongs in this step.

## Later Live Gate

Only after the offline change passes review:

1. reconfirm Firewalla isolation and upstream smart-plug control;
2. power-cycle to restore the exact cold PCAL preimage;
3. obtain fresh authority for one attended command-14-only transaction; and
4. follow the success or failure disposition in `NEXT_PHYSICAL_STEPS.md`.

The transaction is command-14-only, not physically read-only. It changes the
installed core, marker, PCAL state, services, and UART activity, but must issue
no prime, level, duration, command-18, or other actuator request.

## Release Work After Command 14

1. Build the control and safety layer: positively confirmed stop, an
   independent I2C e-stop unit, smart-plug escalation, corrected service
   restart behavior, and liveness-renewed leases no longer than 900 seconds.
2. Put MQTT in a separate unprivileged, identity-blind process and publish two
   native climate entities. For release 1, `current_temperature` is the
   documented level-to-degree conversion used by Free Sleep, not a physical
   measurement; also publish each native effective level.
3. Validate command 18 in an attended reset-protected test before exposing
   prime. Prime is not required to ship the initial climate-control surface.
4. Add measured display-only temperatures for release 2. First inspect the
   protected commissioning evidence for already-emitted temperature records.
   If absent, separately review a local Frank raw-stream sink and the proven
   external J10 receive-only tap. Do not attach the tap while Frank is running
   until its electrical-loading procedure passes.

## Authority And Safety Boundaries

- This repository grants no Pod power, SSH, service, hardware, broker,
  Home Assistant, installation, drive-mount, or deployment authority.
- Firewalla is the accepted load-bearing network boundary for this hybrid
  milestone; Pod-local isolation remains defense in depth.
- Stopping Frank or the bridge does not stop an MCU lease or prime.
- If normal stop and independent reset cannot be positively confirmed, use
  the upstream smart plug.

Detailed evidence and the reconciled architecture are in
`docs/frank-local-control-plan.md`; the future live boundary is in
`NEXT_PHYSICAL_STEPS.md`.
