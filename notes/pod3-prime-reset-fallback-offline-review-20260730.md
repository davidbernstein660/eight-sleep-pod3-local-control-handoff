# Pod 3 Prime Reset-Fallback Offline Review

Date: 2026-07-30 UTC

## Status And Authority

```text
status: focused independent review PASS; owner authorization pending
Pod power/contact authority: none
SSH/UART/I2C authority: none
prime authority: none
commit/push/merge authority: none
Home Assistant authority: none
```

This is the narrow safety delta required before an attended refill/flush
prime. It does not authorize live execution. The last recorded state remains
Pod power off with the hydraulic loop drained/unprimed.

## Independent Review Result

Fresh independent review returned `PASS` on 2026-07-30. The reviewer
confirmed all seven gates below through static inspection, dynamic host
probes below the prime adapter, and offline tests. The report recorded 25
offline suites / 497 test executions passing and all 276 manifest entries
verifying. No Pod, Home Assistant, broker, UART, I2C, or network contact
occurred, and `hold_pod3_frozen_reset_once.py` remained unmodified.

The reviewer directly observed:

- normal confirmed UART stop caused zero calls to the I2C entry point;
- zero-cancel, altered-readback, invalid-metadata, and I2C-error shapes each
  made one fallback call before UART restoration;
- only exact reset evidence suppressed the power-removal instruction; and
- fallback refusal on PCAL preimage drift and an external `SIGKILL` remain
  cases where the smart plug is the final stop.

This PASS closes only the focused review gate. It grants no live authority.

## Exact Behavior

The prime helper still has only two UART write sites: one fixed start and one
fixed cancel. Normal UART cancel remains first and must be followed by a
confirmed inactive report.

If the start call was entered and UART cancel cannot be sent or positively
confirmed, the helper:

1. invokes the unchanged fixed R-0 helper exactly once before UART cleanup;
2. restores the UART termios state afterward;
3. allows only its fixed `02 fc` and `06 fc` PCAL Port-0 transactions;
4. requires the exact readback sequence
   `fd7ffd77 -> fc7ffd77 -> fc7ffc77`;
5. records that readback in the failed-run evidence; and
6. leaves P0_0 output-low with Frozen held in reset.

Normal cancel confirmation causes zero reset-helper calls. If reset readback
is exact, the prime attempt remains a reported failure but stop is confirmed
without a power-removal instruction. If UART stop and reset hold are both
unconfirmed, the evidence requires immediate Pod power removal.

The reset helper itself is unchanged. The D-1 stage now includes and
hash-verifies it beside the UART guard and prime helper.

## Fixed Interval

The production interval, pre-start authorization, owner-stopwatch text,
success/failure checkers, D-1 authorization record, and outer process budget
now agree on at most 120 seconds per invocation. Longer flushing requires
separate observed invocations with reservoir top-up between them.

## Evidence Contract

Failed-run evidence version 2 adds:

```text
P0B_RESET_REQUIRED
P0B_RESET_FALLBACK_CALLS
P0B_RESET_CONFIRMED
P0B_RESET_EVIDENCE_HEX
P0B_RESET_EVIDENCE_SHA256
P0B_STOP_CONFIRMED
```

The independent failure checker verifies the reset obligation, exactly one
fallback call, the complete held-reset state sequence and its hash, the
combined stop result, and consistency of the physical power instruction.
It intentionally accepts only the current version-2/120-second schema;
historical version-1 evidence remains tied to its recorded source revision
and is not silently reinterpreted by this checker.

The D-1 wrapper distinguishes a verified reset-held failure from an
unconfirmed stop. It records the run as failed in either case, but suppresses
the power-removal alert only when the independent reset hold is confirmed.
Normal post-prime bracket failures retain their existing conservative
power-removal behavior.

## Host Fault Coverage

The focused host tests cover:

- the observed framing-loss shape with one start, zero cancel writes, and
  exactly one confirmed reset fallback;
- the same failure with reset failure and required power removal;
- a full cancel write without a later inactive report;
- an ambiguous cancel write with no retry;
- exact R-0 readback/metadata validation and altered-readback rejection;
- independent failure-evidence acceptance and tamper rejection;
- zero reset calls on a normal confirmed UART cancel;
- both activated reset-helper hash-interlock failure branches;
- ephemeral staging and cleanup of all three helper sources; and
- D-1 handling of a verified reset-held failure without a false power alert.

All current hashes are authoritative only in `MANIFEST.sha256`; this note
does not duplicate evolving candidate hashes.

## Focused Review Gate — PASS

Before any live authorization, independently confirm:

1. every post-start path with unconfirmed UART stop reaches exactly one R-0
   invocation;
2. reset success requires exact non-UART PCAL readback and leaves reset held;
3. dual failure still requires immediate Pod power removal;
4. normal UART success never touches I2C;
5. all production duration and handoff literals are 120 seconds;
6. the staged reset helper and every checker/test pin are exact; and
7. no document or interlock itself grants live authority.

All seven were independently confirmed on 2026-07-30.
