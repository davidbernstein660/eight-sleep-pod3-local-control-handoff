# Session Pause Status

## Checkpoint — 2026-08-03

Release 1 is complete, deployed, and in routine daily use.  The architecture
shipped as designed:

```text
stock Frank --connects--> owner AF_UNIX bridge (privileged control service)
                                  |
                                  v
                    unprivileged MQTT adapter
                                  |
                                  v
                       Home Assistant discovery
```

Stock Frank remains the only long-running owner of the Frozen and Sensor
UARTs.  Firewalla is the accepted external network boundary.  No open Frank
replacement is part of release 1.

Deployed code is commit `d61e218`; its ledger record is `c908bde`.  At that
head the full suite is 869 tests, the manifest is 450 entries, and the
generic systemd-247 verifier passes.

## Resume Context

If this session is lost, the repository is sufficient:

- `START_HERE.md` — current state, entities, timing contract, open items,
  standing boundaries.
- `docs/operations-runbook.md` — how to run anything against the Pod: host
  preconditions, the update transaction, the read-only evidence classifier,
  the artifact pin cascade, verification commands, the fixed failure
  vocabulary, Home Assistant coordination, and the lessons that cost live
  sessions.
- `PROGRESS_LEDGER.md` — hash-stamped completion history.
- `NEXT_PHYSICAL_STEPS.md` — the live-work boundary.

Nothing outside the repository is required to resume.  Any operational fact
that is not written down here should be treated as unknown rather than
recalled.

## What Changed Since Commissioning

The commissioning transaction succeeded once and is consumed.  All later
work deployed through the bounded update transaction, which is now the
normal deployment path and also ships unit files.  In order: the set-path
timeout and failure-attribution repair; owned prime with its wire-framing
correction; supervised recovery replacing the power-cycle trap; the
steady-state renewal repair that let the thermoelectric system reach full
power; the Home Assistant surface corrections (off/auto modes, prime session
cap, first-class water sensor, stock-scale level control); native-zero
normalization; command-path containment after a live session-teardown
incident; and the stop-path settle with in-place recovery.

## Release Scope

Command 14 supplies native current/effective and target levels, not physical
temperature measurements, so Home Assistant shows a level-derived display
that is explicitly labelled as such.  Measured temperatures remain release 2
by way of a passive receive-only tap or the local firmware stream; one open
observation suggests the effective level may carry more thermal information
than assumed, which is recorded in `START_HERE.md` as an investigation
rather than a conclusion.
