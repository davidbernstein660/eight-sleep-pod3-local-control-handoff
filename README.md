# Eight Sleep Pod 3 Local Control

This private repository is the sanitized handoff for a local-control project
on an Eight Sleep Pod 3.

## Read These Files

1. `START_HERE.md` — current state, deployed commit, Home Assistant
   entities, timing contract, open items, and standing boundaries.
2. `docs/operations-runbook.md` — how to run anything against the Pod:
   preconditions, the update transaction, verification, failure vocabulary,
   and the lessons that cost live sessions.
3. `PROGRESS_LEDGER.md` — sequence position and hash-stamped completion
   history.
4. `NEXT_PHYSICAL_STEPS.md` — the live-work boundary.
5. `docs/frank-local-control-plan.md` — design evidence and architecture.

`SESSION_PAUSE_STATUS.md` is a compact resume checkpoint. Everything else
under `docs/` and `notes/` is retained evidence or superseded design history
unless one of the files above links to it. **Do not infer current state from
an old review packet, plan, or result note** — several describe a
pre-deployment world that no longer exists.

Document ownership is deliberate: `START_HERE.md` owns volatile repository
state and the single next action; `docs/operations-runbook.md` owns
procedure; `PROGRESS_LEDGER.md` owns sequence position and completion
history; `NEXT_PHYSICAL_STEPS.md` owns the live boundary;
`docs/frank-local-control-plan.md` owns evidence and design; this README owns
navigation; and `SESSION_PAUSE_STATUS.md` owns compact resume context. A
volatile fact should appear only in its owner.

## Current Direction

Release 1 is complete and in daily use. The permanent hybrid runtime keeps
stock Frank as the only MCU/UART owner. A privileged control service binds a
private `/run` socket that Frank connects to, enforces finite MCU leases with
bounded confirmation, and couples every actuation to an independently
monitored watchdog state. A separate unprivileged process carries confirmed
state and bounded commands over the owner's Mosquitto broker to native Home
Assistant entities. An independent PCAL/I2C e-stop stands behind all of it.

Thermal control, owned prime, autonomous lease expiry, the watchdog, the
e-stop, and supervised recovery are all deployed and proven live.

The direct-UART prime path is retired: prime now runs through Frank's native
commands under the same lease discipline. A physically receive-only J10 tap
remains a release-2 measured-telemetry candidate and does not share UART
ownership.

The exact target identity files are privately preserved outside Git.

## Repository Integrity

`MANIFEST.sha256` covers the retained handoff files. Run:

```bash
sha256sum --check --quiet MANIFEST.sha256
```

The proprietary stock binaries and captured device artifacts used in the
forensic sweep are not committed here.
