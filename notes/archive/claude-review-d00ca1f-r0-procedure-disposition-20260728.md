# Claude Review — `d00ca1f` R-0 Procedure — 2026-07-28

## Disposition

Claude independently reviewed exact commit:

```text
d00ca1f5b1bb95cb1862cd2247991bc42359a642
```

Disposition: **PASS**. No blocking correction remains before the separately
authorized R0-P and R0-W gates defined in
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md`.

This review authorizes no C-0 read, A-0 capture, R-0 write, R-1 release, UART
or I2C access, power change, Ping, firmware transition, prime, pump, TEC, or
Home Assistant action.

## Mechanical Verification

Claude independently confirmed:

- all eight exact A-0, C-0, R-0, and R-1 source/checker hashes match;
- `git diff 8476d61..HEAD -- scripts/` is empty, so no reviewed executable
  source drifted;
- retaining A-0's fixed 180-second, no-argument boundary is preferable to
  creating a shorter helper; and
- the R0-P pre-bracket, separately authorized R0-W reset hold, exact PCAL
  evidence, post-reset UART evidence, wattage tripwire, and held-state
  recovery boundary are sound.

## Accepted Corrections

The review accepted two corrections to the original suggestion:

1. A-0's `CAPTURE_SECONDS = 180.0` is a source constant and the helper
   rejects every argument. A 15-second run is not a procedure parameter.
   Keeping the unchanged three-minute helper preserves its reviewed
   boundary and strengthens a zero-byte result to approximately 18 absent
   telemetry sets.
2. A-0 reports a trailing partial only after establishing a two-frame lock.
   A fragment observed after reset on an already-held line can instead
   produce no lock and a protocol-invalid result. Therefore every nonzero
   post-reset result remains stop-and-review.

## Fan And LED Outcome Classification

The review identified an important separation between MCU halt and external
driver behavior.

Exact reset PCAL state plus three minutes of zero UART traffic, reconciled
driver counters, unchanged Linux boot, and clean termios restoration can
establish that Frozen halted. The bottom fan must instead be recorded as a
primary experimental output:

```text
stops
unchanged
faster
other
```

A faster fan would directly show that at least one actuator driver does not
default off when the MCU output becomes undriven. An unchanged or otherwise
non-stopping fan may reveal latching or independent control. These outcomes
do not erase valid MCU-halt evidence, but they block claiming R-0 is a
proven loaded-actuator stop. A stopping fan is supporting evidence only for
that fan and does not generalize to pumps, TEC bridges, valves, or latching
loads.

The control-board LED state is also to be recorded as a free physical
observable, never as an acceptance gate.

## Held-State Boundary

There is no time pressure while Frozen remains held in reset. The result is
to be reviewed before any separately authorized R-1 release. No later
authorization is inferred from R0-P or R0-W.

## Closed Review Gate

The procedure-review gate is closed. The next possible live step is:

```text
fresh physical-state report
-> separate explicit authorization for R0-P only
-> one unchanged C-0 state read
-> one unchanged 180-second A-0 receive-only capture
-> stop for result interpretation
```

R0-W remains a later gate with another fresh report and its own explicit
authorization.

## Post-Publication Continuity Note

Claude independently reverified the published documentation-only delta:

- no changes under `scripts/` or `tests/`;
- 178 tests pass; and
- all 191 manifest entries verify.

Claude also identified the temporal-proximity condition behind the
pre-bracket: R0-P and R0-W must run in the same continuously attended
session. A meaningful delay, Pod disturbance or power event, or loss of the
laptop link expires the baseline and requires a fresh R0-P rather than
carrying an aging stream proof into R0-W. That condition is now explicit in
the authoritative procedure and current runbook.
