# Hydraulic Restoration and First-Prime Requirements — 2026-07-28

## Status

**PLANNING ONLY. NO PUMP, PRIME, POWER, OR HYDRAULIC ACTION IS
AUTHORIZED.**

The owner has clarified that both hydraulic volumes were deliberately
drained:

- the bed cover loop; and
- the main Pod/base station.

Residual water may remain, but commissioning must treat the complete loop as
substantially empty and air-filled.

## Consequence

The first prime can draw most or all of the first reservoir fill into the
empty base and cover. A large initial level drop is expected and is not, by
itself, evidence of a leak.

The procedure must deliberately provide time to:

1. stop the prime;
2. positively confirm the pump is off;
3. inspect the entire loop for leaks;
4. check the reservoir level;
5. refill the reservoir when needed; and
6. repeat only through another bounded, attended prime step.

No procedure may assume one reservoir fill is enough. The required normal
fill fluid/additive and sufficient extra supply must be available before the
first pump command. This note does not infer or change the manufacturer
fluid chemistry.

## Required Sequence

Before the first prime:

1. power the Pod fully down and prove PSU/control-board LEDs dark;
2. reconnect and positively latch the complete cover/base hydraulic path;
3. protect electronics from drips and retain physical containment;
4. install and fill the reservoir to its normal commissioning level;
5. perform an unpowered static leak inspection;
6. confirm no hose is kinked, open-ended, pinched, or routed onto
   electronics;
7. keep the bed empty and retain the upstream smart-plug stop;
8. boot through the separately reviewed owner startup sequence;
9. establish application telemetry before commanding the pump when
   practical; and
10. stop at an explicit **operator pump hold** so the owner can bring an
    observer to the bench before the first intentional water movement; and
11. obtain a fresh physical report and separate authorization for the
    bounded prime procedure only after the owner reports that everyone is
    ready.

No firmware-transition, telemetry, or earlier hydraulic authorization
inherits across the operator pump hold. The first pump start must be
announced plainly before the command is sent.

Valid cap-water or flow telemetry is not a precondition for the first
bounded prime. In a deliberately drained loop, priming is the operation that
fills the cover and creates flow, so requiring those observations first
would be circular. Their absence or `sensor unavailable` status must be
recorded honestly, while the initial prime is instead bounded by a fixed
short interval, a reviewed stop/reset path, continuous reservoir and leak
observation, and no automatic restart.

Valid temperature telemetry remains a hard prerequisite for every TEC or
temperature-target command. The prime exception does not weaken that gate.

A-0 has now observed 18 autonomous nonzero left/right/heatsink temperature
updates and a firmware diagnostic of `0 reads failed out of 1200`. That
closes basic temperature availability but not the exact safety meaning of
the update's metadata byte, which remained `9`. Initial priming remains
permissible to design without TECs; every TEC or target remains blocked until
that metadata and the post-prime temperature/flow interlocks are reviewed.

“Off” must be subsystem-specific. The exact normal thermal-side disable is
the two-side `0x40 enabled=0` operation. It does not cancel the prime
routine. Exact local firmware analysis identifies a separate prime-cancel
shape, `0x52 0x01`, and periodic `0x53` byte 1 as the prime-active bit.
Both paths must be independently reviewed and first exercised as no-ops
while the system is already idle/inactive before any prime start exists.

The P0_0 hardware fallback is also separate. Holding reset low abruptly
halts Frozen; a pulse releases it into the bootloader. Neither is a normal
off command, and neither may be called graceful until physical output
behavior has been observed. See
`notes/stop-before-first-actuation-design-20260728.md`.

For the first bounded prime, exact prime cancel remains the normal stop.
R-0 reset hold is the pre-authorized emergency subsystem abort, and whole-Pod
smart-plug power removal remains the physical-hazard backstop. Do not replace
the normal cancel endpoint with reset merely to test reset under load.

After a successful prime, positively confirmed cancel, first pressure leak
inspection, and any needed reservoir refill, schedule a separate attended
pump-active R-0 characterization. It must establish whether reset actually
stops a driven pump before any TEC use or unattended Home Assistant control.
That distinct test uses R-0 as its planned endpoint and pre-authorizes
smart-plug power removal if the pump does not stop. This is necessary because
idle/cold-boot evidence supports default-off behavior but does not prove the
behavior of an already-driven or latching external load. A pass establishes
pump behavior only; it does not establish that an enabled TEC bridge or
another latching load drops safe under reset.

During each prime interval:

- continuously watch reservoir level and every visible fitting;
- stop before the pump inlet can ingest air;
- treat cavitation/dry-pump sound, no return flow, an unexpectedly rapid
  level loss, a leak, abnormal current, heat, smell, or smoke as stop
  conditions;
- do not remove or refill the reservoir while the pump is running; and
- send no TEC, target-temperature, valve, or unrelated actuator command.

Between intervals:

- positively establish that the pump is off;
- allow the owner time to refill the tank;
- inspect the cover, base, fittings, bench, and electronics for leaks;
- observe whether trapped air is still returning;
- record reservoir level and available flow/current telemetry; and
- do not automatically restart priming.

Whether reservoir handling requires full Pod power removal will be decided
from the physical refill method before the live procedure. At minimum, pump
off is mandatory. Convenience or preservation of the volatile communications
gate must not override water/electrical safety.

## Prime Completion Gate

Priming is not complete merely because a timer expires. Before any TEC or
temperature-target experiment, require:

- continuous water circulation through the full cover/base loop;
- no dry-pump or cavitation behavior;
- trapped air reduced to an accepted steady condition;
- reservoir level stable after the final refill;
- no visible leak during an attended observation period;
- plausible pump/flow/current and water-temperature telemetry; and
- a separately reviewed and accepted thermal-side disable action.

The first prime has its own stop gate: separately reviewed prime cancel,
positive inactive/pump-off confirmation, and the independently reviewed P0_0
hold fallback. A successful thermal-side disable does not satisfy the prime
stop gate.

Until all of those pass, every TEC and thermal-target command remains
prohibited.

## Software Boundary

Offline analysis identifies Frozen opcode `0x52` as the prime command
family. Correct-base revalidation further identifies exact single-opcode
start and `0x52 0x01` cancel forms, but no owner prime helper or bounded
prime procedure exists yet.
Future source must:

- contain no arbitrary opcode or payload builder;
- use fixed, conservative prime/start and stop operations;
- define a short maximum interval;
- provide a positive pump-off checkpoint before refill;
- never automatically chain another prime interval;
- preserve raw telemetry and command evidence; and
- receive independent review and separate live authorization.

Before that combined source exists, a cancel-only helper must prove the exact
cancel form is non-starting while `0x53` already reports inactive. The later
bounded helper must attempt cancel exactly once on every path after a start
write is attempted, including an ambiguous start outcome, when fresh
application-mode evidence remains present because a complete start may have
reached the MCU. If application mode is no longer evidenced, it must use the
separate reset-hold/whole-power fallback rather than send the
application-only cancel shape into the unenumerated bootloader command set.

The firmware-transition and passive-telemetry milestones are complete.
Thermal-disable and reset-hold/release sources now exist but remain behind
independent source review and separate live gates; prime-cancel and bounded
prime source remain absent. This requirement does not authorize the first
pump command. Independent review, fresh physical reports, the operator pump
hold, pressure/refill checkpoints, and separate authorizations remain
required.
