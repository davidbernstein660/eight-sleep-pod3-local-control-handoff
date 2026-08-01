Done for release 1 = Home Assistant can set and confirm independent left/right
level-derived effective temperatures through stock Frank over local MQTT, with
availability and renewable finite leases no longer than 900 seconds.

Done for release 2 = Home Assistant replaces those level-derived values with
independently measured left/right temperatures. Command 14 does not provide
that measurement.

# Start Here

## Current State — 2026-08-01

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
  verification and fault injection. The then-current five candidate units
  have no
  `[Install]` section and all explicit dependencies
  stay in their closed `eight-local-frank-*` subgraph. This generic check does
  not prove absence of a Pod-specific unit-name collision or external live
  enablement link; check those read-only during a later authorized live
  preflight.
- The reviewed command-14 path replaces nine static installed-runner assertions
  with an executable transaction/staging harness and adds fresh sequence/time
  status fields plus bounded identity-free bridge failure classes.
  Independent review passed gates 2 and 4–10 at `0504892` and identified a
  gate-3 signal defect. Follow-up `6b81c56` gives the staging layer explicit
  129/130/143 outcomes and terminates and reaps its owned transaction group.
  Targeted independent fault injection passed all three signals by direct-PID
  and process-group delivery with complete cleanup and no survivors. Gates
  2–10 and 13 therefore passed review at `6b81c56`; together with the earlier
  reviewed work, all 13 offline exit gates are satisfied.
- The first authorized command-14 transaction ran once from merged
  `b2ce1ae`. The read-only live preflight excluded candidate unit-name
  collisions and external enablement links, and the cold power-cycle was
  completed. The transaction reached `first-status`, proving all four custom
  units passed their required readiness gates and Frank started under the
  custom stack. It then failed closed because no fresh inactive command-14
  status passed the 30-second acceptance loop. Stop, marker/stage cleanup,
  and protected bounded evidence retention all passed; the runtime-boundary
  `/dev/i2c-1` check was not reached. No retry ran, and the owner confirmed
  the Pod fully powered off.
- Result recording commit `f741194` received independent review PASS. The
  reviewer correctly noted that a four-key unavailable status is one possible
  rejected document shape. That run's actual status file was volatile `/run`
  state and was not retained, so its shape cannot be recovered honestly. The
  new offline classifier candidate reports `status-shape=not-retained`, fixed
  counts of only the bridge's six reviewed failure tokens, and an explicit
  `indeterminate` when none occur. Its host wrapper permits only the ten-line
  validated classifier result to cross SSH; raw evidence never leaves the
  Pod.
- The classifier and host owner at `3df372f` received independent review
  PASS. The reviewer reproduced 21 focused tests, the 624-test full suite,
  the 388-entry manifest, and the systemd verifier, then rejected fourteen
  adversarial summaries. The six counts form an accepted bounded outward
  channel. `indeterminate` means only that no recognized token survived in
  the retained bounded file; it neither proves another cause nor authorizes
  raw retrieval or retry.
- The owner authorized exactly one powered classifier execution from merged
  `8a1e1a6`. SSH and the classifier both succeeded. The validated result was
  `protocol`: one retained
  `FrankProtocolError:command14-protocol-invalid` poll token and zero counts
  in the other five categories. No raw evidence crossed SSH, no retry ran,
  and the owner powered the Pod off. This localizes the failed transaction
  to strict command-14 response validation but does not identify the failed
  check or justify relaxing it.
- The offline diagnostic candidate now preserves every strict parser
  decision while mapping each rejection to one of eighteen fixed,
  identity-free reasons. A fresh unavailable status may carry only one
  protocol reason or `transport-failed`; the transaction accepts only that
  closed set and emits one same-run `RESPONSE_DIAGNOSTIC`. Success requires
  `none`. The retired monolithic commissioning runner's unreachable
  implementation was also removed after its stale pins broke the full suite.
  Independent review returned PASS at `fffa3cc` and recommended two cheap
  regression guards. Follow-up `d6aa709` ties the shell reason literal to the
  core reason set and enforces Python 3.9 grammar plus deferred annotations
  for both target-executed Python sources. Targeted review mutation-tested
  all six adverse cases and returned PASS. No live authority is granted.
- The owner authorized one transaction from merged `45dd6ab`. A first local
  invocation omitted the SSH agent socket and failed before SSH or activation;
  the reviewed invocation then ran once. It again reached `first-status` and
  failed closed, now with the exact diagnostic
  `protocol-response-line-count`. Stop, evidence retention, marker/staging
  cleanup, and final owner power-off passed; no I2C check or retry ran. The
  narrow offline candidate accepts exactly one leading framing LF and leaves
  all field, key, range, line-count, and privacy gates intact. Deterministic
  consecutive-response coverage reproduces the old failure and passes the
  candidate. Independent review passed and it was merged at `2e7ceea`.
  The authorized validation transaction still returned
  `protocol-response-line-count`; teardown passed and the owner powered off.
  The next candidate divided that one broad reason into high line count,
  leading blank, trailing blank, or interior blank without changing parser
  acceptance. Independent review at `f740a25` differential-tested 337
  payloads with zero acceptance mismatches and returned PASS. Source-level
  frame-reader analysis then ruled out all three empty-line categories for a
  returned live payload after the merged one-LF normalization, establishing
  that the repeated live rejection crossed the sixteen-line ceiling. The
  bounded-extension candidate raises that ceiling to 64, requires and
  strictly validates every known safety field, validates all key shapes and
  duplicates, caps an unknown extension value at 512 bytes, and discards
  extension names and values instead of retaining or exposing them.
  Independent review passed at `09f601e`. It was merged and pushed at
  `99b2843`, and the owner's one authorized validation transaction returned
  full PASS: a fresh inactive status was accepted, the checked Frank
  `/dev/i2c-1` descriptor count was zero, the diagnostic was `none`, and
  stop, evidence, marker, staging, and host cleanup all passed. The owner
  confirmed the final power-off.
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
- Stock Frank has now produced an accepted inactive command-14 status under
  the custom stack, and the same transaction observed zero Frank
  `/dev/i2c-1` descriptors at its reviewed boundary. No actuator command,
  positive stop, lease, MQTT path, or Home Assistant entity has been tested.
- Control-core Change A passed independent review and was merged at
  `fa939bb`. It reduces the accepted
  thermal lease ceiling from 7200 to 900 seconds and replaces both
  `set_side_level()` fire-and-forget recovery writes with the existing
  positively confirmed `stop_side()` path. The focused fault matrix covers
  lost acknowledgements, replacement connections, confirmed recovery, and
  active/unconfirmed recovery. The reported MCU countdown is not yet proof
  that Frozen autonomously expires actuation; the first attended actuation
  test must establish that before release 1.
- Change B passed independent review and was merged at `58c0635`. Its sixth
  repository unit is a
  separately marker-gated direct-I2C e-stop with no dependency on the bridge
  or Frank. The bridge and Frank are mutually bound, both restart on failure,
  and both stop retrying after three starts in 60 seconds. Independent review
  reproduced 27 PCAL/systemd/verifier tests, 17 retained command-14 runner
  tests, the 636-test full suite, and the 396-entry manifest, and returned
  PASS with no findings. These are repository properties only: the new unit
  files are not installed on the Pod, target restart propagation has not run,
  and watchdog dispatch and autonomous MCU expiry remain unproved.
- Privileged control/watchdog Block 1 passed independent review and was
  merged at `95d4bf4`. It
  uses a fixed 30-second MCU lease and a separate 40-second liveness deadline;
  only a new validated, rate-limited, command-14-confirmed set request renews
  liveness. A distinct no-control watchdog process fails on stale, corrupt,
  regressed, or missing-after-arm state, and its systemd `OnFailure=` edge
  dispatches the independent e-stop. The service arms state before control
  and disarms only after confirmed zero-duration/non-prime status. Forty-two
  affected tests, 17 retained runner tests, the 663-test full suite, and the
  generic systemd verifier passed. The reviewer returned PASS with no
  blocking findings. The reviewed version remains undeployed.
- Unprivileged MQTT/Home Assistant Block 2 passed independent review and was
  merged at `14db575`. It adds an exact `eight-local-mqtt` peer boundary without
  exposing the root-only watchdog/identity tree, a separate bidirectional
  MQTT 5 codec and adapter, eight retained native-discovery documents,
  non-retained confirmed state, latest-only command debounce, ten-second
  confirmed renewal, cross-side anti-starvation, retained/duplicate command
  suppression, and broker-loss stop/non-renewal. The candidate has no
  hardware, service-control, prime, or lease-duration authority. Fifty-nine
  affected tests, the 694-test full suite, and generic systemd verification
  passed, and independent review returned PASS with no findings. A later
  ephemeral real-Mosquitto run exposed one broker-semantic defect: the
  subscription did not request Retain As Published, so a newly published
  retained command was not recognizable as retained on its first live
  delivery. The one-byte repair was merged at `376dae3`; independent review
  decoded the exact MQTT option bits, reproduced 29 focused and 694 full-suite
  tests plus the 422-entry manifest and systemd verifier, and returned PASS
  with no findings. Block 2 is now complete offline and remains undeployed.
- The combined commissioning candidate performs the last known-good
  read-only command-14 preflight before replacing the old marker-gated units,
  retains the proven cold runtime/hardware preparation, and completes
  deployment, non-actuating restart/start-limit checks, three independent
  e-stop exercises, an authenticated no-publish broker probe, one fixed
  left-side `+1` 30-second autonomous-expiry observation, a bounded MQTT
  service check, enablement, evidence retention, and teardown in one boot.
  The first full-suite run exposed and fixed an IPC enum-identity issue; the
  corrected candidate passes 723 tests and all six direct-PID/process-group
  staging signal cases. Independent review at `324d987` reproduced the
  723-test suite, 27 selected commissioning tests, 433-entry manifest,
  systemd verifier, diff and Python-3.9 checks, traced all eight requested
  safety focus areas, and returned PASS with no findings. The branch remains
  unmerged and grants no live authority.
- The preceding command-14 runner remains retired. Its reviewed replacement
  has a complete offline PASS but no live authority.
- This live Linux root is a non-persistent `/cow` overlay. Keep new work in
  small reviewed commits and push promptly, or move the working tree to
  persistent storage before larger implementation work.
- Before any later authorized backup inspection, re-resolve the drive by its
  recorded identity, check the whole-disk and partition read-only state at
  time of use, restore whole-disk kernel read-only protection, and follow a
  separately reviewed read-only mount procedure. Never rely on a prior
  session's `/dev/sdX` name or read-only setting.

## Single Next Action — Review The Deterministic HA ACL Probe Repair

Keep the Pod powered off. The first HA-side cutover attempt failed closed:
the firmware probe completed MQTT CONNECT/CONNACK and then timed out while
the independent observer returned a broad `delivery` class. The HA agent
restored the exact prior broker options, disabled custom ACL activation,
removed the dedicated account, confirmed preserved-client recovery, and
retained no probe or Eight Sleep HA object.

The retained observer result was too coarse to select an ACL fault or a
two-client expectation fault. Offline inspection found that the first
protocol sent all allowed writes before its denied-write attempts and gave
the observer no positive post-denial boundary. Review the candidate repair
in `scripts/probe_ha_mqtt_acl_delivery_once.py`: it sends twenty-two allowed
writes, four denied attempts, and one explicit allowed-write barrier, and it
uses fixed phase-specific failure reasons. The matching HA observer must
implement that barrier and retain bounded sanitized phase/counter evidence.
Do not reactivate Mosquitto or retry during this review.

Never paste the password, broker address, live ACL export, packet content, or
other secret deployment value into chat or Git. This HA-only authority grants
no Pod boot, SSH, service, UART/I2C, deployment, or actuation action.

Do not power-cycle, open an SSH session, operate a service, rerun command 14,
send a nonzero control, or touch the backup drive.

## Later Live Gate

The first command-14 authority was consumed by the failed-closed result in
`notes/pod3-frank-command14-first-live-result-20260801.md`. The later
classifier authority was consumed by
`notes/pod3-frank-command14-evidence-classifier-live-result-20260801.md`.
The later exact-diagnostic authority was consumed by
`notes/pod3-frank-command14-response-line-count-result-20260801.md`. A later
validation authority from merged `2e7ceea` was also consumed and is recorded
in that note. The successful authority from merged `99b2843` is consumed and
recorded in
`notes/pod3-frank-command14-success-result-20260801.md`. Command 14 is no
longer the blocker. Any later control/safety live step still requires its own
reviewed design and fresh owner authority.

## Release Work After Command 14

1. Changes A and B and privileged control/watchdog Block 1 are complete
   offline and independently reviewed. All remain undeployed.
2. Unprivileged MQTT/Home Assistant Block 2 is complete offline and
   independently reviewed at `14db575`; the later retained-command repair is
   independently reviewed and merged at `376dae3`. Its two native climate
   entities label `current_temperature` as the documented level-derived
   effective value, not a physical measurement, and expose native levels
   separately.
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
