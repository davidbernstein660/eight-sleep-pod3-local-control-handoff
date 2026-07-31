# Pod 3 C-3 Bracketed Post-Enable Ping Procedure — 2026-07-28

## Status

**COMPLETED ONCE. BRACKET, PROTOCOL, AND PHYSICAL ACCEPTANCE PASSED.
DO NOT REPEAT.**

C-3 is one composite, fail-closed experiment:

1. prove the current boot instance and PCAL communications-enabled state;
2. transmit exactly one already-reviewed Ping;
3. prove the same boot instance and PCAL state afterward; and
4. stop.

No step automatically retries. No later operation is chained to C-3.

## Fresh Physical Report

The owner currently reports:

- PSU LED green;
- all four control-board LEDs on;
- nothing abnormal; and
- hydraulics disconnected.

This physical report was followed by separate explicit C-3 authorization.
The completed run then retained approximately 5 W, normal LEDs, no sounds,
and nothing abnormal.

## Exact Existing Sources

### Read-Only PCAL State Reader

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py
```

Each invocation performs two combined I2C read transactions:

- one fixed selector byte `0x02`, then two Output-register bytes; and
- one fixed selector byte `0x06`, then two Configuration-register bytes.

It sends zero register-data bytes and emits raw evidence only after
descriptor cleanup.

### One Exact Ping

```text
d1a43d52e9923183f554ebd3328c037328f2f81122ffbc6924fb1842d9b9f1be
  scripts/ping_pod3_frozen_mode_once.py

c8a814c96830c763e19eb07ce2072242712c5589c260dfeb74541d1ae8cbf481
  scripts/check_pod3_frozen_mode_ping.py

1cc6533149316554022800e0d6a5ad6a8ecbac1331101955f542ac71eef898fa
  tests/test_ping_pod3_frozen_mode_once.py

38ad22d8413ddd8985bf546d5603d12b55a37be271036c0a414a6dfba8df40bf
  tests/test_check_pod3_frozen_mode_ping.py
```

The only transmittable frame is:

```text
7e 01 01 dc bd
```

There is one write call, no retry, and a fixed three-second response window.

## Exact Composite Sequence

After strict saved-host-key SSH and source/test verification:

1. Read and retain `/proc/sys/kernel/random/boot_id` and `/proc/uptime`.
2. Stream the exact PCAL reader once.
3. Run its unchanged laptop checker.
4. Require the raw state to equal exactly:

   ```text
   fd 7f fd 77
   ```

5. Retain the exact Frozen `/proc/tty/driver/IMX-uart` line.
6. Mark the single Ping invocation as started.
7. Stream the exact Ping helper once.
8. Run its unchanged laptop checker against raw response and metadata.
9. Retain the exact Frozen driver line again.
10. Stream the exact PCAL reader a second time.
11. Run its unchanged laptop checker.
12. Require the second raw state to equal exactly `fd 7f fd 77`.
13. Read boot ID and uptime again.
14. Require:
    - boot ID byte-identical before and after;
    - uptime monotonic; and
    - both PCAL raw files byte-identical.
15. Stop.

The post-Ping state read should still be attempted after a mechanically
negative or silent Ping so the precondition remains bracketed. It is not a
Ping retry and sends no UART byte.

If the pre-Ping state is not exact, stop before the UART opens. Do not
rewrite the expander automatically.

If the Ping write outcome is ambiguous, do not retry it. Preserve evidence,
perform only the planned read-only post-state checks if reachable, and stop.

If the post-state or boot-instance proof fails, preserve the Ping evidence
but do not treat its protocol interpretation as fully bracketed.

## Pre-Committed Interpretation

| Ping result | Interpretation when both state gates and boot identity pass |
|---|---|
| `81 00 42` | end-to-end link proven; Frozen reports bootloader mode |
| `81 00 46` | end-to-end link proven; Frozen reports application mode |
| zero bytes | strong negative with communications proven enabled; stop |
| other/malformed bytes | retain and interpret offline; do not retry |

The driver TX delta should be exactly `+5` after one complete Ping write.
RX/error counters supplement but do not replace raw response evidence.

## Hard Boundary

The consumed one-C-3 authorization covered only:

- two read-only PCAL state captures;
- boot ID, uptime, and UART-counter reads;
- one exact five-byte Ping; and
- laptop-side validation/evidence capture.

It does not cover:

- a second Ping;
- a reset pulse;
- a power cycle;
- Capybara or Frank;
- `JumpToFirmware`;
- GetTemperatures; or
- any thermal, hydraulic, fan, vibration, or other actuator command.

Hydraulics remain disconnected.

## Result

C-3 completed exactly once. PCAL state was `fd 7f fd 77` before and after,
the boot ID was unchanged, uptime increased monotonically, and the UART
counters changed by exactly `tx:+5 rx:+7`. The response was:

```text
7e 03 81 00 42 75 e0
```

It is one CRC-valid Pong reporting mode byte `0x42` (`'B'`), bootloader.
See `notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md`.
