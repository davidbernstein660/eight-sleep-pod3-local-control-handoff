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
  custom units, five helpers, and preceding protocol core are installed; the
  units are stopped and the enable marker is absent. Reconfirm this only as
  part of a separately reviewed live transaction.
- The bridge-only diagnostic proved target Python lacks `dataclasses`.
  Commit `be40028` removed that dependency and `decimal`; its historical
  checkpoint was 558 tests and a 306-entry manifest. A later no-change target
  probe proved `enum` and `threading` import.
- Offline capture-reproducibility gate 1 passed independent review at
  `5c64c2a`. The reviewer repeated 50 focused runs both idle and under load,
  five 577-test full-suite runs, the 310-entry manifest check, and proved the
  deterministic tests fail symmetrically against the old scripts. Follow-up
  `af16c5e` records the racing-owner input-discard trade, corrects owner-gate
  metadata, and makes the six-path manual-termios quarantine self-maintaining.
- The reviewed systemd verifier at `6d94bea` defaults to a checked-in, non-Pod
  fixture containing the generic target set from Debian systemd 247. It
  fails with status 2 if that fixture is absent and passed independent
  verification and fault injection. The five candidate units have no
  `[Install]` section and all explicit dependencies
  stay in their closed `eight-local-frank-*` subgraph. This generic check does
  not prove absence of a Pod-specific unit-name collision or external live
  enablement link; check those read-only during a later authorized live
  preflight.
- The current branch replaces the nine static installed-runner assertions
  with an executable transaction/staging harness and adds fresh sequence/time
  status fields plus bounded identity-free bridge failure classes. Independent
  review passed gates 2 and 4–10 at `0504892` but demonstrated that a signal
  sent only to the outer staging-shell PID could return zero and leave a
  blocking child alive. The narrow follow-up gives the staging layer explicit
  129/130/143 outcomes, terminates and reaps its owned transaction group, and
  tests all three signals by direct-PID and process-group delivery. It remains
  offline-only pending targeted review of that follow-up.
- The retired prime test module has at least three load-sensitive tests. One
  ordinary full-suite run exposed
  `test_signal_during_final_prestart_parse_prevents_start`; independent review
  then observed two different failures in 120 loaded module runs:
  `test_bootloader_evidence_after_corruption_blocks_cancel` and
  `test_each_known_malformed_frame_relocks_then_cancels`. Neither the retired
  source nor its tests changed anywhere in the gate-1 work. Keep the path
  quarantined and the full suite blocking for now: a red run remains red and
  must be recorded, not repaired, excluded, or counted as a pass without a
  separate reviewed decision.
- Frank has not successfully started under the custom stack. No live command
  14, inactive-state result, or Frank `/dev/i2c-1` ownership result exists.
- Independent review found the preceding command-14 runner unsafe to execute.
  The replacement has a partial offline PASS as described above but no live
  authority.
- This live Linux root is a non-persistent `/cow` overlay. Keep new work in
  small reviewed commits and push promptly, or move the working tree to
  persistent storage before larger implementation work.
- Before any later authorized backup inspection, re-resolve the drive by its
  recorded identity, check the whole-disk and partition read-only state at
  time of use, restore whole-disk kernel read-only protection, and follow a
  separately reviewed read-only mount procedure. Never rely on a prior
  session's `/dev/sdX` name or read-only setting.

## Single Next Action — Finish Offline Verification And Review Only

Finish local verification and targeted independent review of the staging
signal follow-up. The complete reviewed change must:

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

The generic systemd verifier remains required offline syntax/order lint.
Pod-specific name collisions and unexpected live enablement links must be
checked read-only in the later authorized commissioning preflight; that
higher-fidelity check does not require or justify touching the backup drive.
Then run the focused and full suites and obtain independent review of the
exact diff.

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
