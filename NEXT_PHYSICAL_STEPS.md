# Next Physical Steps

## Current Boundary — 2026-08-03

**Routine owner use is unrestricted.**  The owner may operate the Pod from
Home Assistant at will: set temperatures, use the level sliders, run prime,
and power the Pod on and off.  That is the point of the project and needs no
authorization from anyone.

**Every agent-driven powered action still requires fresh owner
authorization**, exactly as before.  Authorization is single-use and does not
carry to the next run.

## What an agent may do without asking

- Offline work in this repository: code, tests, manifest, documentation.
- Anything that never contacts the Pod.

## What requires fresh owner authorization

1. **The update transaction** — the normal deployment path.  Requires a
   confirmed cold power-off first, then the owner powers on.  Non-actuating:
   it stops the stack, installs, restarts, verifies idle, stops, and retains
   bounded evidence.  Exact procedure in `docs/operations-runbook.md`.
2. **The read-only evidence classifier** — no actuation and no staging, but
   it still contacts the Pod.
3. **Anything actuating** — there is no agent-driven actuation path in
   normal operation, and adding one would need its own reviewed design.

## What no longer applies

The thirteen offline exit gates, the command-14 baseline sequence, and the
one-shot commissioning transaction are all satisfied and consumed.  Their
records remain for provenance in `PROGRESS_LEDGER.md` and under `notes/`.
Do not re-run the commissioning or read-only command-14 runners against the
current Pod; the stack they expect has been replaced.

## Hardware boundaries that remain

- A tripped e-stop has no unattended release: recovery is a power cycle or an
  authorized transaction.  This is deliberate.
- Stopping Frank or the bridge does not stop an MCU lease or prime.  The MCU
  lease expires on its own within 120 seconds; prime is bounded by the
  service-side lease, its sixty-minute session cap, and the watchdog.
- The upstream smart plug is the final fallback whenever software state is
  uncertain.
- Do not attach the J10 tap while Frank is running until its electrical
  loading procedure passes review.  That work is release 2.
- Physical modifications the owner is considering (fan replacement, front
  LED disconnection) are theirs to make.  The repository cannot verify board
  current capacity or connector pinouts; the LED connector in particular
  shares an I2C bus with the PCAL6416A the e-stop drives, so unplugging it
  blind risks the safety path.
