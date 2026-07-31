# Claude Review — `a527fcc` Transition RX Ceiling — 2026-07-28

## Disposition

**PASS — NO FURTHER CORRECTION.**

Claude independently re-ran and inspected the final bounded
RX-reconciliation delta. This review authorized no execution token, SSH, Pod
contact, UART/I2C operation, firmware transition, reset, prime, pump,
target, TEC, or other live action.

## Independently Verified

- all 212 Python tests passed;
- the manifest verified without a mismatch;
- the focused transition-wrapper suite contains 17 passing tests;
- the inherited base-wrapper hash remained exact;
- all four transition source pins remained exact; and
- checkpoint constants remained `tx=33`, `rx=14486`, boot
  `f88f4d62-8431-4563-bb1e-44d830a4baf6`, matching the accepted Ping
  evidence.

The implemented ceiling was recomputed:

```text
MAX_RX_BRACKET_EXCESS_BYTES = 4 * 259 = 1,036
```

One maximum protocol frame is one SOF byte, one length byte, up to 255
payload bytes, and two CRC bytes. Four maximum frames therefore provide a
protocol-derived tolerance rather than a round guessed number.

Claude also cross-checked the scale against the configured `50 ms` poll and
the `38,400`-baud 8N1 line rate, which yields about `192` wire bytes per
nominal poll interval. That is supporting scale evidence, not a hard
real-time scheduling bound. The source correctly describes `1,036` as an
anomaly ceiling rather than a claimed hardware-buffer capacity.

## Failure Evidence And Tests

The wrapper records before checking the ceiling:

```text
uart_rx_before
uart_rx_after
uart_rx_delta
uart_rx_bracket_excess
uart_rx_bracket_excess_max
```

An excessive value therefore remains in `STATUS_FAILED`; the failure does
not destroy its own diagnostic input.

The boundary is tested in both directions:

- exactly `1,036` bytes is accepted because the comparison is `>`;
- `1,037` bytes fails with return code one;
- the excessive value and failure reason remain in `STATUS_FAILED`;
- authorization remains consumed; and
- `05-transition` is called exactly once, proving the rejection cannot
  become a retry.

The deficit path remains separately tested and fail-closed.

## Final Source State

The transition wrapper now rejects both contradictory deficit and gross
excess while tolerating and recording the bounded close artifact. The Ping
sequence remains unreachable, the Jump source remains independently
allowlisted and hash-enforced, and a post-transition wrapper failure still
does not imply no state change.

Nothing in this PASS authorizes execution or device contact.
