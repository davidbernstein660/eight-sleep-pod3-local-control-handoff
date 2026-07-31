# Post-C-1 Communications-Enabled Decision Tree — 2026-07-28

## Current Proven State

C-1 is complete and independently accepted.

```text
PCAL state:       fd 7f fd 77
P0_0 reset:       input/high-impedance; latch high; released
P0_1 Frozen comm: output-low; enabled
Port 1:           unchanged
physical state:   approximately 5 W; LEDs normal; silent; nothing abnormal
hydraulics:       disconnected
```

The Pod has not been power-cycled since C-1. Full removal of expander power
would restore `ff 7f ff 77` and invalidate the communications-enabled
precondition. If power is lost or the Pod reboots unexpectedly, stop and
re-establish state before either experiment below.

## Existing Reviewed Sources

### C-2 Passive Post-Enable Observation

The exact B-0 production helper and test remain unchanged:

```text
d90b7e3ebb8306c0c74d53446faf014a4d281468e04c5867ca23f851b9d19a95
  scripts/capture_pod3_frozen_passive.py

ec0df946e7b51913d92a97c4544a00a1d9164014db29eb916ce662b08096d855
  tests/test_capture_pod3_frozen_passive.py
```

The helper opens only `/dev/ttymxc2` read-only, transmits nothing, captures
for a fixed 60 seconds, restores termios, closes, and only then emits raw
bytes to the laptop.

Pre-committed interpretation:

| Result | Meaning |
|---|---|
| no bytes | inconclusive; an idle bootloader may be silent |
| complete valid frame(s) | useful post-enable traffic; analyze offline |
| isolated invalid byte or UART error | not protocol evidence; retain as possible enable/transient evidence |

C-2 later received a separate physical report and authorization. It
completed for `60033 ms` with zero bytes, exact cleanup, unchanged
`tx:10 rx:0` counters, and unchanged approximately 5 W physical state. The
pre-declared passive-silence interpretation applies. C-2 is complete and
must not be repeated.

See:

```text
notes/pod3-c2-passive-post-enable-result-20260728.md
```

### C-3 Post-Enable Ping

The exact B-2 helper, checker, and tests remain unchanged:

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

It can transmit only the exact observed vendor Ping:

```text
7e 01 01 dc bd
```

Prospective interpretation:

| Result | Meaning |
|---|---|
| `81 00 42` | end-to-end link proven; Frozen is in bootloader mode |
| `81 00 46` | end-to-end link proven; Frozen is in application mode |
| no bytes | stronger negative than B-2 because communications is now enabled; do not retry |
| other or malformed data | preserve raw evidence and interpret offline; do not retry automatically |

C-3 completed exactly once after a fresh physical report and separate
authorization. It returned one CRC-valid bootloader Pong:

```text
7e 03 81 00 42 75 e0
```

The unchanged read-only PCAL helper proved exact state `fd 7f fd 77` before
and after. The boot ID was unchanged, uptime increased monotonically, and
the UART counters changed by exactly `tx:+5 rx:+7`, independently matching
the five-byte request and seven-byte response. Physical state remained
approximately 5 W with normal LEDs, no sounds, and nothing abnormal.

This closes the complete causal chain: B-0, B-1, and B-2 were silent while
Frozen communications were gated off; after C-1 enabled that gate, the same
reviewed Ping received the expected response. Frozen is alive in bootloader
mode. See
`notes/pod3-c3-bracketed-post-enable-ping-procedure-20260728.md` and
`notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md`.

## Gate Sequence

Completed gate sequence:

1. C-2 fresh physical report and separate authorization — complete.
2. C-2 execution and physical/result closure — complete, passive silence.
3. C-3 fresh physical report and separate authorization — complete.
4. C-3 execution and physical/result closure — complete, bootloader Pong.

No outcome automatically authorizes the next step.

The next problem is firmware-state handling. The positive C-3 result does
not authorize `JumpToFirmware`, `GetTemperatures`, Frank, or any actuator.
The prospective silent-result/reset-pulse branch is retired; C-3 was
positive and must not be repeated.

Offline follow-up decoded the historical `0x84` response as the exact
128-byte application header from the bundled Frozen update payload. Because
a fresh GetFirmware response would re-read self-reported metadata without
proving the current application body, it is omitted from the critical path.
C-1 state is volatile, so the next design must cover deliberate
post-power-cycle communications enable before firmware transition. See
`notes/post-c3-getfirmware-offline-analysis-20260728.md`.

## Dry-Bench Boundary

Hydraulics remain disconnected. C-2 and C-3 are non-actuating and may be
considered on the dry bench. The following remain prohibited:

- `JumpToFirmware`;
- SetTargetTemperature in every form;
- pump, TEC, prime, solenoid, valve, or fan commands;
- Capybara or Frank service start; and
- every Home Assistant actuation path.
