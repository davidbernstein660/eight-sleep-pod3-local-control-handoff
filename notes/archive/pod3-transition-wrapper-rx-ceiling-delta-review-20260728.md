# Pod 3 Transition RX-Excess Ceiling Delta Review — 2026-07-28

> Reviewed: Claude passed the exact `a527fcc` sources in this packet with no
> further correction. See
> `notes/claude-review-a527fcc-transition-rx-ceiling-disposition-20260728.md`.
> This PASS does not authorize execution.

## Disposition Requested

Focused offline review of a sanity ceiling requested as a non-blocking
refinement in Claude's PASS on `0e12b4f`.

No execution token, SSH, Pod contact, UART/I2C operation, firmware
transition, reset, prime, pump, target, TEC, or other live action is
authorized by this packet.

## Exact Corrected Sources

```text
f6ed2faeed0c88ee84ee7a3f121fef17342750454199cde2e4a69fb6ff827107  scripts/run_pod3_bracketed_firmware_transition_once.py
8793b24976c148c0bfcbd0daed2104786e9056fc77aa4bbf7277c92311d53d83  tests/test_run_pod3_bracketed_firmware_transition_once.py
```

The completed Ping wrapper, Jump helper, transition checker, and every
UART/I2C helper are unchanged.

## First-Principles Boundary

The target's own evidence establishes that RX counters do not continue
advancing merely because the application transmits while the UART is
closed. S-0 ended at `tx:28 rx:8509`; the later R0-P pre-bracket began at
the exact same counters after the application had continued emitting its
periodic stream. That is direct target evidence, not a generic driver
assumption.

Upstream Linux 5.4 is corroborating rather than load-bearing evidence:

- serial core stops RX at final TTY shutdown and then calls the driver's
  shutdown operation; and
- the i.MX UART shutdown disables RX/interrupt/DMA paths and the UART clock.

References:

- <https://github.com/torvalds/linux/blob/v5.4/drivers/tty/serial/serial_core.c>
- <https://github.com/torvalds/linux/blob/v5.4/drivers/tty/serial/imx.c>

Therefore a positive bracket excess is bytes the driver already counted but
the helper had not consumed when its descriptor closed. It is not an
unbounded interval of post-close application traffic.

## Why `1,036` Bytes

The Frozen framing grammar has a one-byte payload length. A complete maximum
frame is:

```text
1 SOF + 1 length + 255 payload + 2 CRC = 259 bytes
```

The new ceiling is four complete maximum frames:

```text
MAX_RX_BRACKET_EXCESS_BYTES = 4 * 259 = 1,036
```

This is deliberately described in source as an anomaly ceiling, not a claim
about hardware or kernel buffer capacity.

It is conservative relative to all observed behavior:

- all five earlier comparable brackets had excess `0`;
- the helper polls every `50 ms`;
- at `38,400` baud with 8N1 framing, one nominal poll interval can carry at
  most about `192` bytes;
- the T-1c application stream delivered `1,410` bytes in ten seconds, so
  `1,036` bytes is more than seven seconds at the observed aggregate rate;
  and
- four maximum frames allow a substantial burst or scheduling delay without
  treating a small close-boundary backlog as a failed transition.

An excess above that level is not proven physically impossible. It is
operationally anomalous enough that automatic stop-and-review is preferable
to accepting it silently.

## Exact Behavior

The final rule is:

| RX reconciliation | Result |
| --- | --- |
| deficit (`delta < captured`) | fail as contradictory |
| excess `0..1,036` bytes | accept and record exact value |
| excess above `1,036` bytes | fail as reviewed-ceiling violation |

Before either failure check, the wrapper records:

```text
uart_rx_before
uart_rx_after
uart_rx_delta
uart_rx_bracket_excess
uart_rx_bracket_excess_max=1036
```

Those values therefore survive in `STATUS_FAILED` as well as
`STATUS_SUCCESS`.

The ceiling changes no UART operation, protocol parser, source pin, SSH
argument, device gate, checkpoint, transition write, or retry behavior. A
ceiling failure occurs after the only transition attempt; authorization
remains consumed and no retry occurs.

## Tests

The focused suite now has 17 passing tests:

- exact reconciliation succeeds with excess `0`;
- a two-byte excess succeeds and is recorded;
- exactly `1,036` bytes succeeds;
- `1,037` bytes fails, records the actual value, consumes authorization,
  and does not retry; and
- a one-byte deficit still fails after one attempt.

`py_compile` passes. The complete Python suite passes:

```text
Ran 212 tests
OK
```

After documentation and manifest refresh, all 223 manifest entries must
verify before commit.

## Review Questions

1. Does direct counter continuity across a closed, chatty application UART
   adequately support treating excess as close-boundary backlog?
2. Is four maximum protocol frames a conservative but useful anomaly
   ceiling rather than an unjustified claim about buffer capacity?
3. Are the inclusive boundary (`1,036` passes) and first excluded value
   (`1,037` fails) tested clearly enough?
4. Does recording the full reconciliation before either failure make a
   post-transition stop diagnosable without weakening no-retry semantics?
5. Are all previously passed transition, checkpoint, protocol, and physical
   gates unchanged?
6. Does anything else block source approval before a later fresh physical
   report and separate live authorization?

Nothing in this packet authorizes execution.
