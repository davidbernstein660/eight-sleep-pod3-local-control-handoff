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
- a separately reviewed off/disable action.

Until all of those pass, every TEC and thermal-target command remains
prohibited.

## Software Boundary

Offline analysis identifies Frozen opcode `0x52` as the prime command
family, but no owner prime helper or bounded prime procedure exists yet.
Future source must:

- contain no arbitrary opcode or payload builder;
- use fixed, conservative prime/start and stop operations;
- define a short maximum interval;
- provide a positive pump-off checkpoint before refill;
- never automatically chain another prime interval;
- preserve raw telemetry and command evidence; and
- receive independent review and separate live authorization.

The firmware-transition and passive-telemetry milestones are now complete.
This requirement does not authorize the first pump command; an exact
off/reset design, bounded-prime source, independent review, fresh physical
report, operator pump hold, and separate authorization remain required.
