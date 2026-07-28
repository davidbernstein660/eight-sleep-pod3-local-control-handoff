# Pod 3 BL-0 Aged-Idle LED Baseline Refinement — 2026-07-28

## Status

**OFFLINE DOCUMENTATION CORRECTION ONLY. NO LIVE ACTION IS AUTHORIZED.**

The independently reviewed BL-0 packet pinned the immediate post-R-1
physical observation:

```text
main green on
main blue on
two small green indicators off
```

Before BL-0 authorization, the owner reported a later stable state without
any known reboot or power cycle:

```text
approximately 5 W
PSU green
main green steady
main blue steady
both small green indicators steady
both fans off
no pump or water movement
no leak, heat, smell, clicking, or other abnormality
hydraulics connected; loop still unprimed
```

The state remained unchanged through a separate one-minute observation.
`POD3BACKUP` was physically detached.

## Historical Reconciliation

All four visible control-board indicators were repeatedly observed in the
same non-actuating bootloader-era physical state:

- B-0: all four on and unchanged;
- B-1: all four on and stable;
- B-2: all four on and stable;
- cold-boot C-0/C-1/C-3: all expected indicators on; and
- Gate-F hardened normal boot before Frozen application transition: all
  four on.

After T-1c entered Frozen application firmware, the stable state became one
green indicator plus the low bottom fan. During R-0 reset hold, that one
green remained. Immediately after R-1 release into bootloader, the main blue
indicator appeared while both small green indicators were still off.

The later transition to all four steady indicators therefore matches the
previous aged-idle bootloader observations. It is evidence that the
immediate R-1 two-light state was not yet the settled long-idle LED pattern.
The exact driver and timing semantics remain unresolved.

## Procedure Correction

BL-0 characterizes an aged, communications-enabled idle bootloader.
Immediately before its live authorization, the physical baseline is now:

```text
approximately 5 W
PSU green
all four control-board indicators steadily on:
  main blue
  main green
  two small green
both fans off
no pump/water motion
no leak or other physical abnormality
```

The LED pattern is recorded as an observable, not used as proof of MCU mode
or protocol correctness. Exact PCAL state, boot ID, UART counters, and raw
capture evidence remain the software acceptance gates.

Any LED cycling, power increase, fan/pump/water motion, leak, heat, smell,
clicking, reboot evidence, or other coupled anomaly stops BL-0. An isolated
steady LED change during the observation is preserved as result evidence
and blocks carrying assumptions into Ping, but it is not retroactively
called an actuator hazard without supporting physical evidence.

## Review Questions

1. Does the repeated historical all-four state support treating the present
   stable pattern as the aged-idle bootloader baseline?
2. Is it correct not to infer exact LED semantics from the correlation?
3. Does updating only the physical baseline leave BL-0's read-only
   executable, PCAL, UART, and interpretation boundaries unchanged?
4. Is any blocking correction required before a fresh authorization for
   exactly one BL-0 run?

Nothing here authorizes I2C/UART access, BL-0, Ping, firmware transition,
reset, power change, prime, pump, target, TEC, service start, or Home
Assistant control.
