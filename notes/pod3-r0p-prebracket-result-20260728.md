# Pod 3 R0-P Pre-Bracket Result — 2026-07-28

## Disposition

**PASS — INDEPENDENT RESULT REVIEW COMPLETE. ONE C-0 STATE READ AND ONE
FIXED 180-SECOND A-0 RECEIVE-ONLY CAPTURE COMPLETED. STOPPED BEFORE R0-W.**

The R0-P authorization is consumed. No reset, R-1 release, Ping, firmware
transition, prime, target, pump, TEC, service start, or Pod power action
followed.

## Physical Envelope

Immediately before R0-P, the owner reported:

- approximately `6 W`;
- PSU LED green;
- one of four control-board LEDs on, green;
- low bottom fan on and rear fan off;
- no pump sound or water movement;
- no leak, heat, smell, clicking, or other abnormality;
- hydraulics connected and reservoir installed;
- the deliberately drained loop still unprimed; and
- no known power cycle, reboot, physical disturbance, or loss of the
  required safety setup.

Immediately after R0-P, the owner reported `6 W`, the same physical state,
and nothing abnormal.

## Exact Source And Preflight

Execution used clean synchronized commit:

```text
c2d2259bf53f24b6669cea7f8c6278c9d0c44820
```

All 191 manifest entries verified. Exact unchanged source pins:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py
9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py
1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py
f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py
```

Strict saved-host-key owner SSH and passwordless root passed. The preflight
observed boot ID `f88f4d62-8431-4563-bb1e-44d830a4baf6` and Frozen UART
counter `tx:28 rx:8509` with no nonzero error field. That exactly continues
the accepted S-0 after-counter; no unaccounted transmitter used the UART
between S-0 and R0-P.

## C-0 State Read

The helper and checker both exited `0`. Raw state:

```text
fd 7f fd 77
```

Interpretation:

- Frozen reset P0_0 remains input/high-impedance and released;
- Frozen communications P0_1 remains output-low and enabled;
- Port 1 remains unchanged; and
- exactly two one-byte register selectors were transmitted on I2C, with
  `C0_REGISTER_DATA_WRITE_BYTES=0`.

Raw SHA-256:

```text
3dbe6cf5dabf609b1c4e71a969a9710684b5ff0572134f7ac6bb6d25ea90858d
```

## A-0 Fresh Application Stream

The fixed helper ran once from `2026-07-28T18:39:45Z` through
`2026-07-28T18:42:46Z`. Helper and checker both exited `0`:

```text
A0_STATUS=success
A0_STOP_REASON=timeout
A0_DURATION_REQUESTED_SECONDS=180
A0_ELAPSED_MS=180052
A0_BYTES=5970
A0_DURING_OWNER_CHECKS=772
A0_UNEXPECTED_OWNER_OBSERVED=no
A0_UART_OPEN_MODE=O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC
A0_UART_TRANSMIT_PATH=absent
A0_TERMIOS_RESTORED=yes
A0_ACCEPTANCE_STATUS=mechanical-pass
A0_PROTOCOL_OUTCOME=positive-framed-application-stream
A0_VALID_FRAME_COUNT=169
A0_INITIAL_FRAGMENT_BYTES=0
A0_TRAILING_PARTIAL_BYTES=0
A0_DIAGNOSTIC_SHAPE_ERROR_COUNT=0
A0_OPCODE_COUNTS=07:97,41:18,53:18,54:18,55:18
```

The stream contained 18 fresh temperature updates and the same recurring
application telemetry families seen in the accepted A-0 and S-0 evidence.
No opening or trailing fragment was present.

Raw SHA-256:

```text
da6ceb88dd3f0a4175c9a89c7eafc7e96c25974ced9123091a01f072da1cb965
```

## Independent Kernel Bracket

The Linux boot ID was unchanged and uptime advanced monotonically:

```text
boot:   f88f4d62-8431-4563-bb1e-44d830a4baf6
uptime: 55660.15 -> 55841.24 seconds
```

Frozen UART counters:

```text
before: tx:28 rx:8509
after:  tx:28 rx:14479
delta:  tx:+0 rx:+5970
```

The `rx` delta equals `A0_BYTES` exactly. Bracket excess is zero. No framing,
parity, break, or overrun field appeared before or after, which means all
four counters were zero.

This independently corroborates:

- no UART byte was transmitted;
- no received byte was lost from the retained raw capture; and
- the same boot continued throughout R0-P.

## Protected Evidence

The complete result is in:

```text
/run/user/1000/pod3-r0p-live.kFLQV35S
```

The directory is mode `0700`; all 30 evidence files are mode `0600`.
`evidence-hashes.txt` covers the other 29 files and verifies with zero
failures. Raw UART traffic remains outside Git because it may contain device
identity. The complete tree now has byte-identical, permission-preserving
second-device custody on `POD3BACKUP`; see
`notes/pod3-r0p-r0w-second-copy-result-20260728.md`.

## Temporal Continuity Boundary

R0-P is not a permanent checkpoint. It remains usable as the precondition
for R0-W only while the same attended session remains continuous. A Pod
power/reboot, physical disturbance, owner-link loss, unattended interval,
or significant review delay expires it and requires a fresh physical report,
authorization, and R0-P rerun.

No R0-W authorization is inferred from this PASS.

Independent review parsed every protected raw byte and found no blocking
correction. See
`notes/claude-review-5d5a927-r0p-disposition-20260728.md`. R0-W remains a
separate fresh physical-report and authorization gate.

## Later Sensor Interpretation

R0-P retires the earlier left-channel zero-variance concern. Left varied
from `24.75 C` to `24.81 C` here while right and heatsink remained in one
quantization bin—the inverse of A-0 and S-0. That is consistent with
quantization happenstance, not a stuck channel. Generic arrival-time
freshness remains required; zero variance is not a per-channel fault signal.

The final opcode-`0x41` byte took values `158` and `164`. Combined with the
earlier observed `152`, it advances much more slowly than the ten-second
telemetry cadence. It remains semantically unknown and cannot be used as a
per-update freshness, sequence, loss, or replay signal.

## Independent Review Questions

1. Do exact C-0 state `fd 7f fd 77` and zero register-data write satisfy the
   reviewed R0-P PCAL gate?
2. Do 169 valid frames, the positive application classification, exact
   `tx:+0 rx:+5970`, and zero UART errors prove a fresh immediate pre-reset
   stream?
3. Does the exact S-0-after to R0-P-before counter continuity strengthen the
   single-owner/no-unaccounted-traffic conclusion?
4. Are the physical and temporal-continuity boundaries correctly applied?
5. Is any blocking correction required before a fresh physical report and
   separate R0-W authorization?

Nothing in this result authorizes R0-W, R-1, another C-0/A-0 run, prime,
pump, target enable, TEC actuation, service start, power change, or Home
Assistant control.
