# Current Open-Bench / No-Hydraulics State — 2026-07-27

## Owner-Reported Physical State

The Pod is currently:

- open on a workbench;
- not connected to the bed cover;
- not connected to any water tubes or hoses;
- without water intentionally connected to the hydraulic system;
- running the accepted hardened access-only normal boot at approximately
  5 W, with the PSU LED green and all four control-board LEDs on; and
- free of observed abnormal heat, odor, sound, pump/water movement, or LED
  cycling.

External debug fixtures remain disconnected.

The system was drained earlier. Even though no water is intentionally
connected now, assume inaccessible internal residual moisture may remain
until physical inspection proves otherwise.

## Hard Current Constraint

**No actuator command is permitted in this physical configuration.**

This includes:

- pump commands;
- TEC heating or cooling;
- target-temperature enable commands;
- solenoid or valve commands;
- fan commands;
- vibration-motor commands;
- stock Frank/DAC unmasking that could cause any of the above;
- arbitrary Frozen or Sensor transmission; and
- MCU firmware or bootloader operations.

The restriction is broader than “do not sleep on it.” A pump can be damaged
by dry running, and a TEC can create a concentrated thermal hazard without
verified liquid flow and heat rejection. An opcode thought to be fan-only
must not be treated as safe until its complete coupled behavior is proven.

## Work Still Allowed

The current physical state permits:

- offline source, backup, and protocol analysis;
- ordinary accepted owner SSH administration;
- read-only operating-state inspection;
- host-only tests and PTY fixtures; and
- separately reviewed, explicitly authorized, non-actuating diagnostics only.

B-0, B-1, and B-2 are complete and closed against automatic retry. Their
accepted non-actuating scope did not relax this constraint. No further UART
transmission is presently authorized. Post-B-2 analysis identified a
Capybara-owned I2C subsystem reset/communications prerequisite. Exact vendor
decompilation maps P0_0/P0_1 and establishes output-before-direction
ordering, but that does not authorize a write. OpenSleep's public sequence
must not be replayed. C-0, the proposed fixed read of only PCAL Output and
Configuration pairs, passed independent source review but remains
unexecuted: no I2C read or write, service start, or subsystem transition is
presently authorized. Its leading predicted state is `ff ff ff ff`, meaning
reset released/high-Z and communications disabled/high-Z.

In particular, `SetTargetTemperature` opcode `0x40` remains prohibited even
when its payload carries an `enabled=0` or “disabled” flag. It is an
actuator-family command and is not an admissible dry-bench query.

## Physical Gate Before Any Tier-3 Test

Before the first command that could actuate hardware:

1. perform an orderly Linux shutdown when practical, then remove upstream
   power;
2. reconnect the complete intended hydraulic loop, with every tube positively
   seated and mechanically secured;
3. fill, prime, and bleed the loop using an independently reviewed procedure;
4. inspect for leakage and keep electronics dry;
5. establish independent water/assembly temperature measurement;
6. establish a positive flow or pump-current acceptance criterion before TEC
   operation;
7. keep the bed empty and a human awake and present;
8. retain the smart-plug emergency cutoff;
9. validate the exact bounded off/disable command before any on command; and
10. review the watchdog/deadman behavior and maximum duration.

The empirical deadman test necessarily uses an enabled command. It therefore
cannot run before this entire physical gate passes.

The first energized experiment must begin at a modest bound. “Fast cool,”
overshoot control, pump tuning, or other performance experiments come only
after basic circulation, shutdown, and fault behavior pass.

## State-Change Rule

Do not infer that this constraint has been cleared from network access,
software state, or elapsed time. It changes only after the owner explicitly
reports that the hydraulic/physical prerequisites are complete and a new
review records the accepted configuration.
