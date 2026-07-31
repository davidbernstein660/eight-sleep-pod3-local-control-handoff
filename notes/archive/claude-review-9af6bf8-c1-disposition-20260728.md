# Independent Review — C-1 At `9af6bf8` — 2026-07-28

## Disposition

**PASS. NO BLOCKING CORRECTION.**

This records the independent review supplied after commit
`9af6bf8c637bc451516be5124d688ec26c8e0c43`.

The reviewer independently reproduced:

```text
pre:          ff 7f ff 77
after 02 fd:  fd 7f ff 77
after 06 fd:  fd 7f fd 77
```

and confirmed:

- Configuration `0xfd` clears only P0_1's direction bit;
- P0_0 reset remains input/high-impedance with its latch high;
- both write functions accept no caller value and construct only literal
  two-byte payloads `02 fd` and `06 fd`;
- literal message length two structurally excludes auto-increment data into
  Port-1 registers;
- the exact preimage precedes every write;
- readback follows each write;
- ownership is rescanned between every step;
- the focused test suite passes;
- U-Boot's `0x7f/0x77` writes explain C-0 exactly; and
- absence of `1-0020`, a driver link, or pca953x-family gpiochip sufficiently
  excludes a kernel shadow-state overwrite.

The reviewer made three documentation recommendations, accepted without
changing the reviewed helper:

1. State explicitly that the latch-only abort state is electrically inert
   because P0_0 and P0_1 remain inputs.
2. Document full power removal as the volatile-state revert to
   `ff 7f ff 77`.
3. Pre-declare a possible RX edge or UART error when the communication buffer
   is enabled; only a structurally valid, CRC-valid frame counts as protocol
   evidence.

The reviewer also suggested a read-only pre/post capture of the Frozen
`/proc/tty/driver/IMX-uart` counter line. This is assigned to laptop-side
orchestration so the independently passed C-1 helper remains byte-identical.
No counter movement is not evidence of failure; movement would be useful
physical-path evidence.

## Authorization Boundary

This review authorizes nothing. No I2C write, UART open, Ping, reset pulse,
service start, power cycle, firmware transition, or actuator action is
included.
