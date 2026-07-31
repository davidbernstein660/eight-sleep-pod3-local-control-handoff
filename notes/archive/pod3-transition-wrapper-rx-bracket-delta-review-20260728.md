# Pod 3 Transition-Wrapper RX-Bracket Delta Review — 2026-07-28

> Historical packet: Claude passed the exact `0e12b4f` sources documented
> here. The current wrapper contains a later bounded-excess refinement and
> therefore no longer has the hashes below. Do not execute from this packet.
> Review
> `notes/claude-review-0e12b4f-transition-rx-delta-disposition-20260728.md`
> and
> `notes/pod3-transition-wrapper-rx-ceiling-delta-review-20260728.md`.

## Disposition Requested

Focused offline review of one evidence-reconciliation correction after
Claude's PASS on the original checkpoint-bound transition wrapper.

No execution token, SSH, Pod contact, UART/I2C operation, firmware
transition, reset, prime, pump, target, TEC, or other live action is
authorized by this packet.

## Why This Delta Exists

The original wrapper required the Frozen UART kernel RX-counter delta to
equal the number of raw bytes captured by the transition helper.

The kernel-counter bracket is wider than the helper capture:

```text
read counter before
open UART and capture transition
restore termios and close UART
read counter after
```

The application emits a continuing stream once the Jump succeeds. Bytes can
therefore arrive after helper close but before the post-counter snapshot.
The kernel may count those bytes even though the closed helper cannot include
them in its raw output.

Exact equality happened in the earlier T-1c transition and all five
comparison runs cited in the review. The issue is nevertheless a legitimate
timing race. A positive excess could manufacture a wrapper failure after a
successful state transition, consume the one-shot authorization, and force
an unnecessary stop/recovery analysis.

This is a commissioning-evidence reliability correction. It is not a change
to the Pod, Frozen protocol, firmware transition, or eventual runtime
architecture.

## Exact Corrected Sources

```text
f3ce3e8c91ea3b56162362daffae03c5cb8c3397a9d17a7fd17b51ff4160b56d  scripts/run_pod3_bracketed_firmware_transition_once.py
ccf6e0bbbef3563383ffb7e76c5d75aefc236c0942a338c7679b57180cf74412  tests/test_run_pod3_bracketed_firmware_transition_once.py
```

The original independently passed sources at `aa19135` remain preserved in
Git history. The completed Ping wrapper and every UART/I2C helper are
unchanged.

## Exact Behavioral Change

The wrapper now computes:

```text
rx_delta = rx_after - rx_before
rx_bracket_excess = rx_delta - len(helper_response)
```

It applies this rule:

| Observation | Result |
| --- | --- |
| `rx_delta < helper_response_bytes` | fail as contradictory |
| `rx_delta == helper_response_bytes` | pass with excess `0` |
| `rx_delta > helper_response_bytes` | retain exact excess and continue |

`uart_rx_bracket_excess` is written into `STATUS_SUCCESS`. The raw response,
its SHA-256, total response bytes, before/after counters, and total RX delta
remain recorded.

No arbitrary maximum is imposed on a positive excess. The application is
expected to become chatty, and the duration between helper close and the
post-counter read is host-scheduling dependent. An arbitrary cap would
recreate the same false-failure class under a different threshold.

Positive excess is not allowed to substitute for transition evidence.
Wrapper success still independently requires:

- one complete five-byte write in one call;
- exact kernel `tx:+5`;
- helper exit zero and checker exit zero;
- one accepted `0x90` Jump response;
- one `BL: Jumping to FW` diagnostic;
- exactly one expected firmware-version observation;
- exactly one expected firmware-build observation;
- no unexpected version observation;
- protocol outcome `positive-expected-application-startup`;
- restored termios;
- unchanged PCAL and Linux boot ID;
- advancing uptime;
- passing pre/post root, mask, service, and hardware-owner snapshots; and
- no unexpected UART owner.

UART framing, parity, break, or overrun evidence remains part of the fixed
bracket. A deficit still fails. No retry or second transmission was added.

## Single-Use Checkpoint Clarification

A source comment now states that the expected boot ID and UART counter pins
are deliberately single-use. A mismatch requires a newly evidenced state,
source change, and review. The wrapper must not loosen or dynamically
“repair” those constants to pass a drifted checkpoint.

This comment changes no behavior.

## Tests

The focused suite now has 15 passing tests. Two new cases prove:

1. a positive two-byte bracket excess succeeds, is recorded exactly, and
   still performs only one transition; and
2. a one-byte RX deficit fails after the single attempt, leaves
   authorization consumed, and never retries.

The exact-equality success test now requires
`uart_rx_bracket_excess=0`.

`py_compile` passes. The complete Python suite passes:

```text
Ran 210 tests
OK
```

After the documentation and manifest refresh, all 221 manifest entries must
verify before commit.

## Review Questions

1. Does treating only `rx_delta < captured_bytes` as contradictory preserve
   the intended kernel/helper reconciliation without manufacturing a
   boundary-race failure?
2. Is recording the exact positive excess preferable to an arbitrary upper
   bound once the application begins a continuous stream?
3. Do the unchanged transition checker, exact TX delta, write metadata,
   PCAL/boot/snapshot gates, and UART error evidence prevent positive excess
   from masking a failed or wrong transition?
4. Do the two new tests adequately lock the pass/excess/deficit behavior and
   preserve the one-attempt/no-retry boundary?
5. Is the checkpoint comment accurate and appropriately resistant to future
   pressure to loosen the one-shot pins?
6. Does anything else block source approval before a later fresh physical
   report and separate live authorization?

Nothing in this packet authorizes execution.
