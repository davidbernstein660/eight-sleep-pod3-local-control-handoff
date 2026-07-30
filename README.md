# Eight Sleep Pod 3 Local Control

This private repository is the sanitized handoff for a local-control project
on an Eight Sleep Pod 3.

## Read These Files

1. `START_HERE.md` — current source of truth, safety record, and exact next
   sequence.
2. `docs/frank-local-control-plan.md` — independently verified Frank design
   and implementation gates.
3. `NEXT_PHYSICAL_STEPS.md` — short live-work boundary.

`SESSION_PAUSE_STATUS.md` is a compact compatibility handoff. Other files
under `docs/` and `notes/` are retained evidence or superseded design
history unless one of the current files links to them. Do not infer the
current plan from an old review packet.

## Current Direction

The permanent runtime is stock Frank as the only MCU/UART owner, one small
local socket-to-MQTT bridge, the existing Mosquitto broker, and Home
Assistant's native MQTT discovery. The bridge binds/listens on a private
`/run` socket and Frank connects to it. Prime/cancel is included in the
first release.

The immediate commissioning candidate now makes loss of UART stop evidence
assert the independently proven Frozen reset through PCAL P0_0 and limits
each invocation to 120 seconds. It passed focused independent review on
2026-07-30 and now awaits separate owner authorization for one attended
refill/flush prime.

No live action or deployment is authorized by these documents. The last
recorded state is Pod power off with the water loop drained/unprimed; verify
that locally before any physical step.

## Repository Integrity

`MANIFEST.sha256` covers the retained handoff files. Run:

```bash
sha256sum --check --quiet MANIFEST.sha256
```

The proprietary stock binaries and captured device artifacts used in the
forensic sweep are not committed here.
