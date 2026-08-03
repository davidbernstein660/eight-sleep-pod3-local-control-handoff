# Progress Ledger

Current phase: release-1 control COMPLETE — thermal, owned prime, and
supervised recovery all deployed and field-validated; Pod off; no Pod
authority.
Next completion target: owner-paced loop purging from HA, then routine
use; independent review of the post-commissioning commit series remains
available on request.

The two status lines above are updated in place. Entries below are
append-only and record completed gates or phases; they reference the owner
documents rather than copying requirements. Each entry must name the date,
gate or phase, commit, verification command and result, and independent
review disposition. The recorded hash is the reviewed work commit, not the
later ledger-entry commit. Keep this file under roughly 60 lines.

## Completed

- 2026-07-31 — pre-gate documentation reconciliation review completed —
  commit `51fe57e` — `sha256sum --check --quiet MANIFEST.sha256` and
  `git diff --check origin/main...HEAD` — 308/308 manifest entries and clean
  diff — independent review PASS (Claude).
- 2026-07-31 — `NEXT_PHYSICAL_STEPS.md` offline exit gate 1 completed —
  commit `5c64c2a` — 50 consecutive focused-suite runs, five consecutive
  `python3 -B -m unittest discover -s tests -p 'test_*.py'` runs, and
  `sha256sum --check --quiet MANIFEST.sha256` — 577 tests per full run and
  310/310 manifest entries; independent review repeated both gates, added a
  loaded 50-run check, and returned PASS (Claude).
- 2026-07-31 — gate-1 follow-up and generic systemd-247 verifier completed —
  commit `6d94bea` — `tests/verify_pod3_frank_systemd.sh`, 60 focused tests,
  `python3 -B -m unittest discover -s tests -p 'test_*.py'`, and
  `sha256sum --check --quiet MANIFEST.sha256` — verifier PASS, missing
  fixture status 2, 583 tests, and 379/379 manifest entries; independent
  loaded capture repetition, fixture inspection, fault injection, and review
  returned PASS (Claude).
- 2026-08-01 — `NEXT_PHYSICAL_STEPS.md` offline exit gates 2–10 and 13
  completed — commit `6b81c56` — 51 focused tests,
  `python3 -B -m unittest discover -s tests -p 'test_*.py'`,
  `tests/verify_pod3_frank_systemd.sh`, and
  `sha256sum --check --quiet MANIFEST.sha256` — 603 tests, verifier PASS,
  and 382/382 manifest entries; independent review reproduced the gates and
  fault-injected all six direct-PID/process-group signal cases with exact
  129/130/143 exits, complete cleanup, and no survivors, then returned PASS
  (Claude). Together with the prior entries, all 13 offline exit gates are
  satisfied; this records readiness only and grants no live authority.
- 2026-08-01 — fixed-output command-14 evidence classifier completed —
  commit `3df372f` — 21 focused tests,
  `python3 -B -m unittest discover -s tests -p 'test_*.py'`, and
  `sha256sum --check --quiet MANIFEST.sha256` — 624 tests and 388/388
  manifest entries; independent metadata/path review and fourteen adversarial
  output-parser cases returned PASS (Claude). Raw evidence remains on the
  powered-off Pod, and this review grants no retrieval authority.
- 2026-08-01 — command-14 protocol rejection diagnostic completed — commit
  `d6aa709` — 72 focused tests, 623 full-suite tests, systemd and shell
  verification, and 390/390 manifest entries; initial review returned PASS at
  `fffa3cc`, then targeted review mutation-tested the reason-set and both
  Python 3.9 guards across seven cases and returned PASS (Claude). The Pod
  remains off, and this review grants no live authority.
- 2026-08-01 — first accepted live command-14 baseline completed — commit
  `2a81312` records the transaction from merged `99b2843` — exact 12-line
  remote success multiset plus two host lines, fresh inactive status, zero
  Frank I2C descriptors at the reviewed boundary, complete teardown, and
  owner-confirmed power-off; 392/392 manifest and clean diff independently
  reproduced, result claims traced to the merged success gate, and review
  returned PASS (Claude). No actuation or further live authority is granted.
- 2026-08-01 — control-core Change A completed — commit `fa939bb` — 63
  focused tests, 632 full-suite tests, systemd/shell/Python-3.9 checks, and
  393/393 manifest entries; independent boundary probes, four recovery-stop
  fault cases, and old-core discrimination returned PASS with no findings
  (Claude). The 900-second request ceiling is established; autonomous MCU
  expiry remains an attended-test requirement, not an established failsafe.
- 2026-08-01 — independent e-stop and bounded failure-topology Change B
  completed — commit `58c0635` — 27 PCAL/systemd/verifier tests, 17 retained
  command-14 runner tests, 636 full-suite tests, generic systemd verification,
  and 396/396 manifest entries; independent unit, helper, graph, and restart-
  semantics review returned PASS with no findings (Claude). The topology is
  not installed, and offline review did not execute target restart behavior.
- 2026-08-01 — privileged finite-lease control/watchdog Block 1 completed —
  commit `95d4bf4` — 663 full-suite tests, 17 retained command-14 transaction
  tests, generic systemd verification, Python-3.9 checks, and 408/408
  manifest entries; independent review traced all ten renewal/watchdog
  properties and returned PASS with no blocking findings (Claude). The
  reviewer noted that new marker-gated units make the prior read-only runner
  unavailable after deployment; the later session therefore runs its final
  non-actuating command-14 preflight before replacement. Nothing is deployed
  and no live authority is granted.
- 2026-08-01 — unprivileged MQTT/Home Assistant Block 2 completed — commit
  `14db575` — 694 full-suite tests, generic systemd verification, Python-3.9
  checks on five target sources, and 420/420 manifest entries; independent
  peer-boundary, renewal/failure, discovery, and containment review returned
  PASS with no findings (Claude). The real-broker limitation then exposed a
  retained-command visibility defect in an offline Mosquitto run; its narrow
  follow-up remains pending review. Nothing is deployed and no live authority
  is granted.
- 2026-08-01 — real-broker retained-command correction completed — commit
  `376dae3` — 29 focused tests, 694 full-suite tests, generic systemd
  verification, and 422/422 manifest entries; independent MQTT-option
  decoding, packet-test discrimination, pin, and integration-harness review
  returned PASS with no findings (Claude). The reviewer could not repeat the
  reported Mosquitto run on its host, but independently established the
  one-byte Retain-As-Published repair. Nothing is deployed and no live
  authority is granted.
- 2026-08-01 — combined control commissioning offline gate completed —
  commit `324d987` — 723 full-suite tests, 27 reviewer-selected commissioning
  tests, generic systemd verification, Python-3.9 checks, clean diff, and
  433/433 manifest entries; independent review traced the eight requested
  cold-handoff, ownership, e-stop, restart, expiry, credential, enablement,
  and signal boundaries and returned PASS with no findings (Claude). Nothing
  is deployed; target-systemd/I2C gates remain live requirements, and this
  record grants no live authority.
- 2026-08-01 — canonical HA broker handoff and read-only cutover preflight
  completed — commit `f1bcd5e` — 3 manifest tests, 726 full-suite tests,
  generic systemd verification, clean diff, and 436/436 manifest entries;
  independent production-topic derivation, secret scan, ACL/delivery-plan,
  supersession, and boundary review returned PASS with no findings (Claude).
  The reviewed branch was then fast-forwarded to `main`. This entry records
  readiness only; later HA-side cutover authority grants no Pod action.
- 2026-08-02 — full control commissioning transaction completed — commit
  `6591483` — one owner-authorized run returned the exact success
  multiset: all lifecycle/e-stop/restart/watchdog gates pass,
  `EXPIRY=pass` (autonomous 30-second MCU lease expiry proven live,
  non-increasing countdown, no renewal), `MQTT_START=pass`,
  `BOOT_ENABLE=pass`, `FAILURE=none`, bounded evidence retained, complete
  cleanup, owner-confirmed power-off. The prior identical
  `expiry-set-ipc-failed-stop-unconfirmed` failures were root-caused
  offline to three set-path defects (repaired at `83d77e6`) hiding a
  status-cache confirmation lag (settled at `6591483`); analysis and both
  live results are in
  `notes/pod3-frank-control-set-path-timeout-repair-20260802.md`.
  Recorded by the implementing session (Claude); independent review of
  the two repair commits remains available on request.
- 2026-08-02 — owned prime, wire-framing correction, and supervised
  recovery completed — commits `31905e0..91237a6`, final deployment
  transaction from `91237a6` returned the exact success multiset
  (preflight/stop/install/restart/verify/final-stop/evidence all pass,
  `FAILURE=none`). Native command 13 works in the reference `empty`
  framing at normal uptime (field-validated from Home Assistant through
  the renewal-leased prime switch, including a confirmed stop); the
  restart-adjacent probe context that masked this is retired in favor of
  a non-actuating idle verification. The fail-closed restart trap is
  repaired with a supervised recovering mode. Analysis, live results,
  and boundaries are in
  `notes/pod3-frank-owned-prime-candidate-20260802.md` and
  `notes/pod3-frank-control-set-path-timeout-repair-20260802.md`.
  Recorded by the implementing session (Claude); independent review of
  the commit series remains available on request.
- 2026-08-02 — steady-state thermal repair deployed — commit `9ed6bc7`,
  deployment transaction full pass (`FAILURE=none`, idle verify
  confirmed). Renewals no longer interrupt firmware regulation and the
  production lease geometry is 120 s renewed every 30 s; owner wattage
  verification of TEC ramp-up is the field acceptance check. Recorded by
  the implementing session (Claude).
- 2026-08-02 — continuous-operation stability sweep deployed — commit
  `a415d6f`, deployment transaction full pass (`FAILURE=none`, idle
  verify confirmed, systemd unit files installed and reloaded).
  Recovery outlasts the residual lease, cannot self-destruct, and is
  paced; the bridge pair has restart headroom; the adapter holds owner
  intent through control transients while broker loss still stops.
  Recorded by the implementing session (Claude).
- 2026-08-03 — Home Assistant surface corrections deployed — commit
  `4bab621`, deployment transaction full pass (`FAILURE=none`, idle
  verify confirmed). Climate publishes off/auto, prime sessions carry a
  non-renewable 60-minute cap, water level is a first-class device-wide
  binary sensor, and stock-scale level-step number entities exist. The
  broker ACL manifest is seven reads and thirty-one writes; the
  Home Assistant-side ACL extension remains an owner-coordinated change
  before the new entities operate. Recorded by the implementing session
  (Claude).
- 2026-08-03 — slider projection correction deployed — commit `a847cc2`,
  deployment transaction full pass (`FAILURE=none`, idle verify
  confirmed). An actively leased side can no longer project onto the
  stock-scale slider's off position. No topic, entity, or ACL change.
  Recorded by the implementing session (Claude).
- 2026-08-03 — native-zero normalization deployed — commit `f24f8f6`,
  deployment transaction full pass (`FAILURE=none`, idle verify
  confirmed). Coarse level zero and any temperature quantized to native
  zero route through `stop_side()` before the prime thermal-command
  guard; an externally observed active-zero lease is still reported
  honestly. No topic, discovery, ACL, entity-ID, conversion, IPC-schema,
  or `hvac_action` change, so no ACL manifest delta. Recorded by the
  implementing session (Claude).
- 2026-08-03 — command-path session-teardown repair deployed — commit
  `6129d1c`, deployment transaction full pass (`FAILURE=none`, idle
  verify confirmed). Level-step accepts Home Assistant's float
  formatting; unparseable payloads, contract rejections, and
  privileged-boundary failures each drop only their own message instead
  of ending the MQTT session; real-path tests cover every command topic.
  No topic, discovery, ACL, or entity change. Recorded by the
  implementing session (Claude).
- 2026-08-03 — off-path teardown repair deployed — commit `d61e218`,
  deployment transaction full pass (`FAILURE=none`, idle verify
  confirmed). `stop_side` now performs the bounded confirmation settle
  every other control operation already did; a late-confirmed stop
  reports `native-stop-confirmed` and continues; any unconfirmed failure
  enters supervised recovery in place rather than exiting the process.
  No topic, discovery, ACL, or entity change. Recorded by the
  implementing session (Claude).
