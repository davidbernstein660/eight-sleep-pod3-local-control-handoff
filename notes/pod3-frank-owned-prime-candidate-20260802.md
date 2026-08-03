# Pod 3 Owned-Prime Feature And Update Transaction — Candidate

Date: 2026-08-02

Status: offline candidate; Pod off; no live authority

## Purpose

The loop was drained at project start and only partially primed (about
seven minutes) by an early Frozen-direct session, so thermal control must
not run until a proper purge completes.  Prime was deliberately excluded
from release 1: the privileged service refused any priming state as
unowned and the commissioning left native commands 13 (prime start) and 18
(stop prime) unproven live.  This candidate adds prime as an owned,
renewal-leased operation with the same layered failsafes as thermal
control, plus the bounded update transaction needed to deploy it to the
already-commissioned Pod.

## Design

Prime has no MCU-side auto-expiry (command 13 takes no duration), so the
lease lives at the service boundary: each accepted `prime` request
confirms the priming flag from fresh status and extends a fixed
`PRIME_LIVENESS_SECONDS` (25 s) deadline recorded in the armed watchdog
state.  Plain status requests never renew it.  If renewals stop for any
reason the next confirmation fails closed toward the watchdog/e-stop.
Prime and thermal control are mutually exclusive: a `set` during owned
prime answers the fixed rejection `prime-active`, a `prime` during an
owned thermal lease answers `thermal-active`, with no native exchange and
no state change.  Stop-all (which already leads with command 18) ends
prime; its confirmation now tolerates the known status-cache lag through
the same bounded settle used by the thermal confirm.  The uncertain
watchdog deadline rises from 20 s to 25 s to bound the prime envelope
(~24.1 s worst case), still under the 30-second MCU lease; the budget
ordering remains test-enforced.

Home Assistant gains one `switch` entity ("Prime water loop").  While on,
the unprivileged adapter renews the prime lease every 10 seconds; off (or
any adapter disconnect or exit) issues confirmed stop-all.  Thermal
targets arriving while priming are dropped.  Busy/rate rejections are
soft: they drop only the offending intent and never mark control
unavailable.  A `priming` state topic feeds the switch; the per-side
fault sensor reports `unexpected-prime` only when priming appears without
adapter intent.  The ACL manifest gains exactly three topics (one
command read, one state write, one retained discovery write; now 5 reads
and 25 writes) — the HA-side broker ACL must be extended to match before
the switch can operate.

## Deployment And First Live Use

The commissioning transaction is deliberately one-shot, so a separate
bounded update pair deploys this feature:

- `scripts/update_pod3_frank_control_once.py` — target-side: preflight
  (commissioned state required: markers, boot link, stock services still
  masked), confirmed stop of the running stack, baseline-checked atomic
  install of the exact ten-artifact set, restart, one attended owned-prime
  probe, final confirmed stop, bounded journal evidence.  Boot enablement
  and markers are never touched.
- `scripts/run_pod3_frank_control_update_once.py` — host wrapper: reuses
  the pinned command-14 SSH boundary, pins the transaction and artifact
  hashes, stages under /run, accepts only the fixed identity-free output
  allowlist derived from the pinned transaction module.  No broker
  credential is read or staged.
- `scripts/probe_pod3_frank_prime_once.py` — the attended exercise and
  the first live use of commands 13/18: fully-inactive precondition, one
  prime start with confirmed priming flag, exactly two renewals at the
  10-second cadence (a bounded ~20-second pump window), then stop-all
  with a fully-inactive confirmation.  Failures report one fixed reason
  (`start-native-prime-start-timeout`, `renew-not-confirmed`, …) plus the
  recovery-stop result.  If command 18 is unsupported by this firmware,
  the recovery stop reports unconfirmed and the watchdog/e-stop ends the
  session fail-closed — the exact backstop this project built.

After a passing update transaction, completing the actual purge is an HA
operation: the owner turns the prime switch on attended, watches/listens,
and turns it off (or lets the failsafes stop it); repeated bounded
sessions until the loop is purged, then normal thermal use.

## Verification

- full suite: 821 tests PASS (33 added across control core, service,
  contract, adapter, ACL manifest/probe, prime probe, update pair);
- generic systemd-247 verifier: PASS;
- target shell syntax and `git diff --check`: clean;
- manifest regenerated; every changed artifact pin advanced with the
  previously installed hashes retained as safe-overwrite baselines in
  both the commissioning and update transactions.

## Boundary

This note records offline work only.  It grants no power, SSH, service,
UART, I2C, broker, or Home Assistant authority.  The update transaction
requires fresh owner authorization from a confirmed cold power-off, and
the HA-side ACL extension is a separate owner-approved broker change.

## Live Result 2026-08-02: First Update Attempt And Prime-Lag Repair

The first authorized update run failed in its staging bootstrap in about
two seconds: the wrapper's archive omitted the explicit payload directory
member, so tar auto-created it with umask permissions and the exact 0700
metadata gate failed closed before the transaction ran.  Repaired at
`faabf7f` (explicit root-owned 0700 payload member, USTAR format, and a
host-side remote-exit line for future discrimination).

The second authorized run executed fully and returned exactly:
`FRANK_CONTROL_UPDATE_FAILURE=prime-start-native-prime-confirm-mismatch`
with install/restart/final-stop/evidence all pass and the recovery stop
confirmed.  Decoded: Frank accepted native command 13 inside the exchange
deadline, but the `priming` flag never appeared in status within the
~1-second confirmation settle; the service stopped everything and stayed
healthy.  The ten updated artifacts are therefore now installed on the
Pod; only the prime validation failed.

Repair: prime confirmation (and the prime-clearing side of stop-all) now
uses a prime-specific bounded settle of ten one-second polls, covering a
full internal Frank/Frozen status refresh cycle.  Prime operations carry
their own uncertain watchdog deadline (`PRIME_OPERATION_DEADLINE_SECONDS`
= 90) so the extended envelope, including a worst-case internal recovery,
never trips the e-stop mid-recovery; thermal deadlines are unchanged and
the full ordering remains test-enforced.  Client deadlines: prime 95 s,
stop-all 45 s (stop helper matching).  If the next attempt still reports
`prime-start-native-prime-confirm-mismatch`, the lag hypothesis is
refuted and command 13 must be considered gated or differently
implemented in this firmware — a research question, not a retry.

## Live Result 2026-08-02: Lag Hypothesis Refuted; Reference Framing Root Cause

The third authorized run, with the ten-second prime confirmation window,
returned exactly the same token
(`prime-start-native-prime-confirm-mismatch`, recovery confirmed, all
other stages pass).  The lag hypothesis is therefore refuted: the priming
flag never appears after our command 13.

Re-examination of the pinned Free Sleep reference
(`server/src/8sleep/deviceApi.ts` and `frankenServer.ts` at
`dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1`) established the actual wire
contract: `executeFunction(command, arg = 'empty')` sends *every* command
with an argument line, using the literal placeholder `empty` when there
is no value.  The reference prime start is therefore `13\nempty\n\n`,
not the bare `13\n\n` this repository derived for no-argument commands.
Command 14 demonstrably tolerates the bare form (every live status
exchange used it), but command 13 sent bare is silently ineffective.
`STOP_PRIME: "18"` exists in the reference only as a commented-out
constant — it remains live-unproven for everyone.  The reference response
timeout is also 10 seconds against our 2-second exchange deadline; no
live exchange has needed more than 2 seconds, so that difference is
recorded but not adopted.

Repair: `prime_start_request` and `prime_stop_request` now encode the
reference form (`13\nempty\n\n`, `18\nempty\n\n`); the exact wire
allowlist accepts precisely those byte strings and now rejects the bare
prime forms; status keeps its live-proven bare form.  Nothing else
changes.  The next attempt is decisive for command 13; the first
prime-stop (command 18) remains the known open risk, with the
watchdog/e-stop as the designed backstop should it be ignored.

## Live Result 2026-08-02: Reference Framing Also Refuted

The fifth authorized run validated the hardened restart path
(`RESTART=pass`) and reached the prime probe with the exact reference
framing (`13\nempty\n\n`).  It returned the same token again
(`prime-start-native-prime-confirm-mismatch`, recovery confirmed, clean
teardown), and the owner heard no pump at any point across all runs.
Further source inspection confirmed the pinned reference invokes prime as
`executeFunction('PRIME')` with the default `empty` argument and no
HELLO or other handshake — byte-identical to what this stack now sends.

Conclusion: native command 13 does not act on this Pod's firmware in
either framing.  The remaining hypotheses are a firmware-version
difference in the command surface or a device-state gate, and the
highest-value untouched evidence is stock Frank's own journal lines from
the five retained transaction windows (Frank logs firmware messages such
as pump interlocks; a bounded identity-free classifier over the retained
update evidence is the reviewed-path way to read them).  No further
prime attempts are justified until that evidence is classified.

## Field Validation And Recovery Repair 2026-08-02

Owner field observations rewrote the prime conclusion: with the
reference-framing artifacts installed (run #5) and the stack at normal
uptime, the Home Assistant prime switch started a genuine prime (audibly
identical to the historical Frozen-direct prime), sustained it through
renewal leases for several minutes, and ended cleanly — including a
confirmed stop path.  Native command 13 therefore works with the
reference framing; the five probe failures were an artifact of testing
seconds after a forced stack restart, a window in which Frank does not
act on prime.  The transaction probe context, not the command, was wrong.

The owner also reproduced the real field defect twice: during active
thermal control a transient failure caused the fail-closed service exit,
entities went unavailable, the MCU lease expired (~30 s), and the stack
could not restart because the persisted watchdog state was non-safe —
recovery required a power cycle.

Repair (this candidate):

- `WatchdogStateWriter` gains an explicit `accept_active_state` opt-in;
  every other caller still refuses non-safe state.
- The control service, on inheriting a non-safe record, re-arms one
  bounded uncertain window and enters a recovering mode: requests answer
  the fixed rejection `recovering`, and the loop performs one supervised
  stop-all reconciliation once Frank reconnects; only a confirmed
  inactive status resumes service.  Unconfirmable recovery still fails
  closed toward the unchanged watchdog/e-stop.
- The adapter treats every native failure class that the service reports
  after a confirmed recovery stop, plus `recovering`, as a soft
  rejection dropping only the offending intent; only
  `native-recovery-failed` and `native-failed` (actuator state unknown)
  still present as control unavailability.
- The update transaction's prime probe stage is retired as
  field-obsolete: it is replaced by a non-actuating idle verification
  (the watchdog record reaching `idle` proves one full confirmed native
  round-trip).  The attended prime probe script remains installed as an
  owner tool.

Deployment of this candidate requires one authorized update transaction;
until then the installed stack retains the power-cycle recovery gap.

## Steady-State Operation Repair 2026-08-02 (Owner Field Sweep)

Owner observations during first routine thermal use exposed that the
commissioning-grade set sequence had been reused unmodified as the
steady-state renewal: every 30-second lease renewal re-ran the full
fail-toward-off plan, whose leading duration-zero stopped the side before
re-arming it.  The thermal plant was therefore interrupted every ten
seconds — pumps audibly cycling in bursts, the TEC pinned at the bottom
of its ramp (~20 W total draw versus the historical 200–300 W at high
demand), and the load-following rear fan never engaging.

Repairs:

- Renewals of an already-confirmed identical target now send only the
  duration command (`side_renew_plan` / `renew_side_level`), so firmware
  regulation runs uninterrupted; any confirmation drift falls back to
  the full fail-toward-off fresh-set sequence, and a mismatched renewal
  still performs the confirmed recovery stop.
- The commissioning-sized 30-second lease with 10-second renewals leaves
  routine use one blip away from a cold bed; production now uses a
  120-second lease renewed every 30 seconds
  (`FIXED_LEASE_SECONDS`/`CLIENT_LIVENESS_SECONDS` 120/130, adapter
  renewal 30 s), inside the reviewed 900-second release-1 ceiling.  The
  120-second autonomous expiry uses the same proven countdown mechanism
  as the validated 30-second expiry; the expiry probe tracks the lease
  constant and its watchdog-margin line is renamed
  `before-liveness-deadline` in lockstep with the commissioning
  transaction's expected multiset.

Expected field effect after deployment: continuous pump operation at a
held setpoint, TEC power ramping to demand (hundreds of watts at high
delta), rear fan engaging under load, and survival of renewal gaps up to
ninety seconds.

## Field Acceptance 2026-08-02: Steady-State Thermal Confirmed

Owner acceptance test after the `9ed6bc7` deployment, max-demand
setpoint: power ramped smoothly from ~65 W through ~200 W with no
sawtooth, settling at 247 W; pump operation continuous; rear fan engaged
and fan speeds ramped with load; heat exhausting normally.  All three
original field observations (single low-RPM fan, burst-cycling pumps,
~20 W ceiling) are resolved by the uninterrupted-renewal repair.  The
observed multi-minute ramp confirms the firmware's TEC soft-start whose
interaction with the old 10-second renewal interruption produced the
original symptoms.

## Continuous-Operation Stability Sweep 2026-08-02

Field use produced a hard lockout: HA entities blinked unavailable, then
every control (thermal and prime) stopped responding, with the prime
switch visibly reverting.  A first-principles sweep of the always-on
paths found one pattern and several instances of it: every layer was
designed for one-shot attended transactions, where "fail closed and
stop" is a complete answer.  Continuous residential use also needs a
*return path*, and its absence is the common root of every incident so
far.

Findings and repairs:

1. **Recovery window shorter than the lease it must outlast.**  Raising
   the production lease to 120 s left the inherited-state recovery window
   at the 25-second thermal operation deadline, so a restart mid-lease
   could never confirm a stop before the watchdog trip.  Recovery now
   arms `RECOVERY_DEADLINE_SECONDS` (180) once, never extends it, and a
   budget test enforces that it exceeds both the MCU lease and the prime
   liveness.
2. **Recovery could kill the service.**  Only transport/protocol errors
   were caught, so an ambiguous stop-all — the expected result while a
   residual lease is still counting down — propagated and exited the
   process.  `recover()` now returns ``None`` for every expected
   not-yet-confirmed condition (including a still-counting lease) and
   only unexpected errors propagate.
3. **Crash loop became a permanent lockout.**  With `StartLimitBurst=3`
   in 60 s, three quick recovery attempts disabled the bridge pair
   permanently, and `BindsTo` took Frank down with it.  The pair now
   allows ten restarts in 300 s with `RestartSec=10`, and the
   commissioning start-limit exercise was widened to still observe the
   bounded failure.
4. **Recovery hammered Frank** at the accept-loop rate; retries are now
   paced by `RECOVERY_RETRY_SECONDS` (5).
5. **The adapter discarded the owner's intent on any transient.**  A
   control-socket blip or a `recovering` rejection cleared the setpoint,
   so even a successful recovery left the bed off until the owner
   re-set it manually.  Control-transient handling now retains intent and
   re-applies it; `rate-limited` and `recovering` are retryable while
   genuine conflicts (`prime-active`, `thermal-active`) still drop the
   offending intent.  Broker loss — the actual loss of owner oversight —
   still clears every intent and attempts a confirmed stop-all, unchanged.

Also recorded, deliberately unchanged: a tripped e-stop has no
unattended release (power cycle or an authorized transaction only), and
the watchdog remains `Restart=no` with the bridge bound to it.  Both are
one-way safety doors by design; the repairs above are what make reaching
them rare.  The update transaction now also ships the two unit files so
systemd changes are deployable.

## Home Assistant Surface Corrections 2026-08-03

Four owner-directed changes, bundled into one deployable candidate:

1. **Honest climate mode surface.**  The device takes one signed setpoint
   that drives both directions, so `heat`/`cool` were commanded but
   non-actuating — a misleading HA surface.  Discovery now publishes
   `modes: ["off", "auto"]`; the action topic still reports heating,
   cooling, or idle, and `auto` remains non-actuating (a temperature or
   level command starts a lease, `off` stops one).
2. **Non-renewable prime session cap.**  The 25-second service lease and
   its 10-second dead-man renewal are unchanged; a separate
   `PRIME_SESSION_MAX_SECONDS` (3600) bounds one continuously renewed
   session.  Reaching it performs a confirmed stop-all, lands the
   watchdog record idle, and rejects further prime requests with the
   fixed token `prime-session-limit` for `PRIME_COOLDOWN_SECONDS` (60) —
   long enough to outlast any renewal already in flight, so restarting
   requires a fresh owner action.  The adapter treats that token as
   terminal and publishes the switch off.  Frank's own prime routine may
   finish sooner and has been observed to do so, but it exposes no
   documented deterministic maximum; this cap is the only bound this
   stack can guarantee.
3. **First-class water level.**  A device-wide `binary_sensor`
   (`device_class: problem`, `low`/`ok`) on its own state topic, so water
   status no longer depends on parsing the per-side fault field and can
   never be masked by `unexpected-prime`.  The fault sensors keep their
   existing vocabulary.
4. **Stock-scale level control.**  Two `number` entities (-10..10, step
   1) mapping one step to ten native levels, matching the scale the stock
   application exposed; zero stops the side.  The climate entities keep
   the finer-grained surface.

Owner decision recorded: Home Assistant must **not** auto-restore thermal
targets after adapter restart, broker outage, Pod OS reboot, or power
loss.  Only the existing privileged-service transient recovery preserves
and re-applies a target; every other event requires a fresh owner action.

The ACL manifest grew by eight topics (two command reads, three state
writes, three retained discovery writes) to seven reads and thirty-one
writes, still with no wildcards.

## Slider Projection Correction 2026-08-03

The stock-scale number entity published its position by truncating the
fine native target toward zero, so any active target between native -9
and +9 displayed as zero — and zero on that control means stop.  An
actively leased side could therefore show an "off" slider, the exact
class of misleading state this project removes elsewhere.

The projection now reserves zero for a genuinely idle side and, while a
lease is active, rounds to the nearest step with a floor of unit
magnitude, so a running side never displays zero.  Rounding is
nearest-step rather than truncating, so the slider tracks the climate
entity more closely.  The projection remains coarse by construction —
twenty-one slider positions over two hundred and one native levels — and
the climate entity remains the exact surface.  No topic, entity,
identity, or ACL change is involved.

## Native-Zero Normalization 2026-08-03

Authorized disposition from the Home Assistant side, implemented exactly
as specified.  An active native-zero lease is not functionally equivalent
to stopped: it creates and renews a real 120-second MCU lease, arms the
privileged watchdog as active, blocks prime with `thermal-active`, and
publishes `auto`/`idle` while commanding no direction — and neither
command 14 nor any available telemetry proves whether circulation
continues, so no pump claim may be made in either direction.

`AdapterCoordinator.admit_command` now routes both coarse level zero and
any precise temperature that quantizes to native zero (approximately
82.37–82.63 °F) through `stop_side()`, placed **before** the prime
thermal-command guard so a stop is honored exactly as `mode: off` is —
which also repairs the prior inconsistency where a slider zero was
silently dropped during prime while `mode: off` was not.  Nonzero
commands are unchanged.  No MQTT topic, discovery, ACL, entity ID,
temperature conversion, IPC schema, or `hvac_action` change is involved,
so there is no ACL manifest delta.

Defensive handling of an *externally observed* active-zero lease is
retained deliberately: it still publishes `auto`, `idle`, a positive
lease, and slider zero, so the surface stays honest about an anomalous
transitional state rather than mislabelling it as off.  Home Assistant
presents that case as a "Neutral lease".

All ten required firmware tests were added and pass, covering: 82.5 °F
parsing to native zero; zero from idle stopping without a set or renewal
intent; pending nonzero superseded; active nonzero cleared; per-side
isolation; adjacent ±1/±5/±9 targets still setting with signed
projections; injected active-zero status reported honestly; retained and
duplicate zero commands not replaying; a failed stop never resurrecting
the previous target; and zero during prime neither leasing nor
disturbing prime.

## Live Incident 2026-08-02 22:46 PT: Command-Path Session Teardown

During Home Assistant's 82.5 °F normalization test the adapter dropped
off MQTT for about thirteen seconds and both sides ended stopped.  The
native-zero logic was not at fault.  Root cause: **one unacceptable
command payload tore down the whole MQTT session.**

Home Assistant number entities publish float-formatted values
(`-3.0`), which the level-step pattern rejected.  `parse_command`
therefore raised `FrankMqttContractError` inside `_handle_packet`, which
— unlike the polling path — was not protected in the connected loop.
The exception reached `_run_service`, which correctly treats a session
failure by running `_safe_stop_all`, publishing offline, disconnecting,
and reconnecting after backoff.  That explains the outage duration and
why both sides ended stopped: the safety path did exactly what it should
after the session died.  The ten normalization tests missed this because
they drive `admit_command` with constructed `Command` objects and a fake
control that always succeeds; nothing exercised real payload bytes
through the packet handler.

Repairs:

1. The level-step pattern accepts an integral decimal part and
   normalizes it, so `-3.0`, `3.00`, and `-0.0` are valid while a
   genuine fraction is still refused.
2. `_handle_packet` contains three failure classes: an unparseable
   application payload (including the zero-length publication used to
   clear a retained command topic — the same teardown hazard), a
   contract rejection, and a privileged-boundary failure.  Each drops
   only that message; a boundary failure additionally marks control
   unavailable and publishes offline honestly while retaining the
   owner's intent.  Rejected commands are still acknowledged first, so
   the broker does not redeliver them.
3. Real-path coverage now drives genuine MQTT PUBLISH bytes through
   every command topic — temperature, level-step, mode, and prime —
   including Home Assistant's float formatting, zero and off payloads,
   ten malformed payloads, retained and duplicate suppression per topic,
   an empty retained-clear per topic, and a privileged-boundary failure
   mid-command.

Owner evidence on the separate `-100` readback is recorded for later:
recently stopped sides read -12..-14 decaying toward zero before the
incident, while a fresh post-restart read shows a constant -100 on both
sides with the bed not actuating.  That is consistent with a raw
commanded-off representation rather than a decaying effective drive, but
it is not yet proven; the stabilize-and-return confirmation runs after
this deployment.  Until then the level-derived current temperature
renders -100 as 55 °F, which is misleading while a side is idle and must
not be presented as a measurement.

## Off-Path Teardown Repair 2026-08-03

The owner reported that turning a side off reliably blanked every entity
for ten to fifteen seconds.  Home Assistant recorder evidence confirmed
the signature at least six times: a command, then full unavailability
with the resulting off state never publishing first, then recovery
restoring everything off.

Cause: `stop_side` was the only control operation without the bounded
confirmation settle that `set_side_level`, `renew_side_level`,
`stop_all`, and `begin_prime` all perform.  It read status once, and this
firmware's status document lags an accepted command, so a stop that had
in fact succeeded raised a control error.  That error class was fatal in
the request loop, so the privileged service exited, the control socket
disappeared, every entity went unavailable, and systemd restarted the
bridge ten seconds later into supervised recovery.

`stop_side` is also the recovery primitive inside `set_side_level` and
`renew_side_level`, so the same missing settle could convert an
otherwise recoverable set failure into an unconfirmed recovery — which
explains an outage observed seconds after an ordinary arm with no stop
involved.

Repairs:

1. `stop_side` performs the same bounded settle as every other control
   operation.
2. A failed stop is now judged by re-reading the actuator state.  If the
   side is confirmed stopped the client receives the fixed token
   `native-stop-confirmed` and the service continues normally; the
   watchdog record lands idle.
3. An unconfirmed failure — from any operation, and from the status poll
   discovering an active state this process cannot account for — now
   enters supervised recovery **in place** instead of exiting.  The
   process keeps its socket, requests answer `recovering`, the loop
   retries a confirmed stop-all on its fixed backoff, and the same
   bounded recovery deadline still hands the session to the independent
   watchdog if reconciliation never succeeds.  Failing closed no longer
   requires losing the process.

Timeline correction for the Home Assistant side: the two long windows
reported as stacked crash-restart cycles (about 138 s and 107 s) align
exactly with two authorized update transactions completing on this host,
which stop the custom stack and wait for the owner to power-cycle.  They
were deployments, not consecutive crashes.  The unexplained
restart-shaped fingerprint recorded shortly afterwards is the same
event's stack return.
