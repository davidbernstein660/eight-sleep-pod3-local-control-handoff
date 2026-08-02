# Pod 3 Frank Control Set-Path Timeout And Failure-Attribution Repair

Date: 2026-08-02

Status: commissioning COMPLETE — second authorized run from `6591483`
passed every stage; Pod off; no live authority

## Commissioning Success 2026-08-02

One authorized transaction from `6591483` returned the exact success
multiset: every lifecycle gate passed, `EXPIRY=pass`, `MQTT_START=pass`,
`BOOT_ENABLE=pass`, `FAILURE=none`, `STATUS=pass`, `HOST_STATUS=pass`,
with bounded evidence retained and complete stage cleanup.  The
confirmation-settle hypothesis is confirmed: Frank's status document lags
the accepted control state briefly, and the bounded two-poll settle window
absorbed it.  The autonomous 30-second MCU lease expiry — the design's
last unproven failsafe — is now proven live: the countdown armed, was
non-increasing, and reached a fully inactive status without renewal or a
stop request, inside the watchdog margin.  The reviewed control target is
enabled for boot.  The owner then powered the Pod off per the fixed
recovery statement.

Remaining final step: one watched normal boot (the enabled
`eight-local-frank-control.target` starting unattended) with Home
Assistant entity and bounded control validation.

## Live Result 2026-08-02

One authorized transaction ran from the repaired head.  Every lifecycle
gate passed again (read-only preflight resumed-pass, install with the new
baselines, account, broker probe, both e-stop exercises, restart pair,
start limit, watchdog dispatch), and the expiry stage failed with exactly
one bounded token and a clean ending:

```text
FRANK_CONTROL_COMMISSION_FAILURE=expiry-set-native-confirm-mismatch
FRANK_CONTROL_COMMISSION_STOP=pass
FRANK_CONTROL_COMMISSION_CLEANUP=pass
FRANK_CONTROL_COMMISSION_EVIDENCE=retained-bounded
```

This proves: Frank answered all four native exchanges inside the fixed
per-exchange deadline (no timeout, no close, no protocol failure); the
status read immediately after the sequence did not reflect the armed
lease; the service's internal recovery stop was positively confirmed; the
service stayed alive and answered the probe; no watchdog trip or e-stop
cascade occurred.  The aggregate-timeout hypothesis is refuted as the root
cause, and the two earlier `expiry-set-ipc-failed-stop-unconfirmed`
results are retroactively explained as this same confirmation mismatch
hidden by defects 2 and 3.

The remaining hypothesis is that Frank's status document is a cache
refreshed from the Frozen MCU asynchronously, so an immediate read-back
lags the accepted state; the pinned reference client never read-back
confirms synchronously, so it would not observe this.  The follow-up
below makes the next run decisive between that and a level/duration
semantics difference, still without exposing any response bytes.

## Follow-Up: Bounded Confirmation Settle And Mismatch Attribution

- `set_side_level` now re-reads the confirmation status up to
  `CONFIRM_SETTLE_ATTEMPTS` (2) times at `CONFIRM_SETTLE_WAIT_SECONDS`
  (0.5 s) spacing before failing toward off.  The confirmation predicate
  is unchanged; only a bounded settle window is added, and the enforced
  budget ordering still holds (worst-case set envelope ≈19.1 s < 20 s
  uncertain deadline < 25 s client deadline).
- A persistent mismatch now names its fixed field:
  `native-confirm-mismatch-level`, `-duration`, or `-both`, carried
  through the probe (`set-native-confirm-mismatch-*`), transaction, and
  host allowlists.  `level` would indicate Frank normalized or rejected
  the +1 target level; `duration` would indicate the lease countdown is
  what lags or never arms; `both` would indicate wholesale staleness.

## Problem

Two authorized commissioning transactions failed identically at the
autonomous-expiry probe with the single bounded token
`expiry-set-ipc-failed-stop-unconfirmed`.  The token collapsed at least five
distinct failure classes into one observable, so the prior session attempted
a speculative pacing change (`584ec58`) that could not have addressed any of
them.  Offline code inspection at that head establishes three defects that
are provable without response bytes, retained evidence, or a powered run.

## Defect 1: IPC timeout inversion

The client boundary (`pod3_frank_mqtt_platform.control_request`) gave every
operation one flat 2.0-second deadline.  The privileged service handles a
`set` synchronously with four sequential Frank exchanges — duration-zero,
level, lease, confirmation status — each with its own 2.0-second exchange
deadline, plus durable watchdog-state and status-document writes, before it
can answer.  Any single native exchange slower than roughly the client
deadline therefore reported `set-ipc-failed` while the service was still
legitimately working.  A `status` request performs one exchange and fits the
old deadline, which exactly matches the observed pass/fail split between the
probe's initial status and its set.

Repair: fixed per-operation client deadlines
(`CONTROL_OPERATION_TIMEOUT_SECONDS`: status 6 s, stop/stop-all 12 s,
set 25 s), each above the corresponding worst-case service envelope.  The
root stop helper's deadline rises from 3 s to 12 s for the same reason.

## Defect 2: service exit on a departed client

After handling a request the service answered with one
`connection.sendall`.  If the client had already timed out and closed, that
raise (`BrokenPipeError`, an `OSError`) was uncaught in
`_run_control_loop`, so the whole service exited fatally and the listener
unlinked the control socket.  Every recovery `stop-all` then failed with
"control socket is unavailable", manufacturing the `stop-unconfirmed`
half of the observed token even when the set had actually confirmed or
been stopped.  The watchdog-state writer refuses non-safe existing state at
startup, so the systemd restart also could not recover without the e-stop
path.

Repair: responses are sent through `_safe_send`, which logs the fixed line
`FRANK_CONTROL_CLIENT_GONE=<operation>` and continues.  A departed client
can no longer terminate the privileged service.

## Defect 3: uncertain deadline shorter than the recovery envelope

`set` wrote the watchdog UNCERTAIN record with a 5-second deadline before
its native sequence, but the sequence's own failure path — up to four
exchanges, one replacement-session accept, and two recovery exchanges, each
bounded by 2 seconds — can legitimately exceed 14 seconds.  The independent
watchdog could therefore trip the e-stop while the service was still
performing its reviewed fail-toward-off recovery.

Repair: `OPERATION_DEADLINE_SECONDS` rises from 5 to 20.  The ordering of
the layered failsafes is preserved and now test-enforced:
worst-case native envelope (≈14.1 s) < uncertain deadline (20 s) <
set client deadline (25 s), and uncertain deadline < fixed MCU lease
(30 s) < armed client-liveness deadline (40 s).

## Bounded failure attribution

The pause objective required the exact native stage and fixed failure class
without exposing raw response or evidence bytes.  That now exists end to
end, entirely as fixed allowlisted vocabulary:

- `FrankSession` classifies transport failures as `timeout`, `closed`, or
  `io`; `FrankController.set_side_level` reports each fixed stage
  (`duration-zero`, `level`, `lease`, `confirm`) to an observer and raises
  typed recovery outcomes (`FrankLeaseNotConfirmedError` after a confirmed
  stop, `FrankRecoveryUnconfirmedError` when actuator state is unknown).
- The service maps one failed set to one fixed IPC error token
  (`native-<stage>-<class>`, `native-confirm-mismatch`,
  `native-recovery-failed`, or `native-failed`), answers the client with it,
  and logs `FRANK_CONTROL_NATIVE_FAILURE=<token>` and
  `FRANK_CONTROL_NATIVE_RECOVERY=<confirmed|unconfirmed>` to the journal
  already retained as bounded evidence.  A set whose internal recovery was
  positively confirmed no longer kills the service; it settles the watchdog
  record with one ordinary poll and keeps serving, so a probe's recovery
  `stop-all` can now be answered.  Unconfirmed recovery and non-set native
  failures answer with a bounded token and then exit exactly as before —
  fail-closed toward the independent watchdog/e-stop boundary, which is
  unchanged.
- The expiry probe forwards the served token as `set-native-*`, classifies
  its own IPC failures as `set-ipc-timeout`/`set-ipc-closed`, and the
  commissioning transaction and host wrapper allowlists carry every
  combination, still with the `-stop-unconfirmed` suffix.

The next live failure, if any, therefore names its exact native stage and
fixed class in the allowlisted host output, and the retained journal
self-explains, without a separate diagnostic transaction.

## Retained-evidence question

The prior run's bounded journal evidence exists only root-only on the Pod
at `/etc/eight-local/private/control-commission-evidence/latest-journal.log`;
no host-side copy exists and the local clone predates the run.  It cannot
be classified offline from this host.  With this repair the next authorized
commissioning attempt is itself decisive, so no separate powered
evidence-classification run is required first.

## Inventory and compatibility

Changed sources: `pod3_frank_local_control.py`, `pod3_frank_control_ipc.py`,
`pod3_frank_control_runtime.py`, `run_pod3_frank_control_service.py`,
`pod3_frank_mqtt_platform.py`, `probe_pod3_frank_autonomous_expiry_once.py`,
`stop_pod3_frank_control_once.py`, `commission_pod3_frank_control_once.py`,
`run_pod3_frank_control_commission_once.py`, and the two command-14
boundary sources whose pins embed the control core.  The commissioning
`ARTIFACTS` pins were advanced and every previously installed hash from the
failed run was added to `BASELINES`, so the next transaction safely
overwrites the Pod's installed copies.  Frank protocol acceptance, the
privacy gates, the e-stop topology, unit files, and the MQTT/HA contract
are unchanged.

## Verification

- full suite: 787 tests PASS (20 added);
- focused control/service/platform/probe/runtime modules: 86 tests PASS;
- generic systemd-247 verifier: PASS;
- target shell syntax: PASS;
- `git diff --check`: clean;
- manifest: regenerated for the changed and added files.

## Boundary

This note records offline analysis and repair only.  It grants no power,
SSH, service, UART, I2C, or Home Assistant authority.  The next target
transaction still requires fresh owner authorization and a confirmed cold
powered-off starting state.
