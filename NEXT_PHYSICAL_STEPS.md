# Next Physical Steps

## Current Boundary — 2026-07-30

No live step is presently authorized. Resume from `START_HERE.md`; this file
is only the short physical-work checklist.

Last recorded state: Pod power off, loop drained/unprimed. Verify both
locally before proceeding.

## Before Power Or Prime

The direct-prime working-tree candidate now contains the narrow correction:

- normal UART cancel remains the first stop;
- absent/unconfirmed UART cancel automatically asserts PCAL P0_0 Frozen
  reset over I2C;
- the source-frozen 600-second duration and every matching authorization/
  stopwatch literal are replaced by at most 120 seconds per invocation;
- longer flushing uses separately observed, separately stopped invocations,
  with reservoir top-up between them;
- reset confirmation uses PCAL readback, not UART;
- the observed framing-loss fixture proves zero cancel writes still cause
  exactly one reset assertion;
- the helper pin and `RESET_FALLBACK_PRIME_HELPER_SHA256` interlock are set
  to the same reviewed reset-capable helper hash; and
- failure of both stop paths clearly requires immediate Pod power removal.

Focused independent review returned PASS on 2026-07-30. Do not prime until
the owner separately and explicitly authorizes one attended invocation.

## First Authorized Refill/Flush

The correction, host tests, and focused review are complete. For the first
authorized physical step:

1. obtain explicit owner authorization for one attended run;
2. fill and keep the reservoir topped up;
3. use bounded prime intervals rather than one long unattended interval;
4. observe return flow and inspect every connection for leakage;
5. stop immediately for unexpected sound, smell, heat, leak, dry running,
   or reservoir depletion; and
6. accept stop only after confirmed UART inactive state or confirmed P0_0
   reset hold.

The smart plug remains the last physical stop if software cannot confirm
either path.

No temperature command is part of this refill/flush step.

## After Hydraulics

Return to `docs/frank-local-control-plan.md` for the offline Frank-local
implementation. Do not start stock `frank.service` or full Capybara.
