# Pod 3 A-0 Passive Application Capture Result — 2026-07-28

## Disposition

**COMPLETE — MECHANICAL, PROTOCOL, BRACKET, AND PHYSICAL ACCEPTANCE
PASSED. NO FOLLOW-ON COMMAND IS AUTHORIZED.**

One separately authorized fixed three-minute capture observed the running
Frozen application through an `O_RDONLY` UART descriptor. It transmitted no
UART byte and issued no query, prime, target, reset, service start, or
actuator command.

The result establishes that useful Frozen temperature and hardware-status
telemetry is emitted autonomously. It supports a receive-only Home Assistant
telemetry component; it does not authorize an actuation component.

## Physical Acceptance

Immediately before A-0, the owner reported:

- approximately `6 W`;
- expected LEDs;
- no pump or water movement;
- no leak, abnormal heat, smell, or clicking; and
- the complete hydraulic path connected with the reservoir filled.

Immediately after A-0, the owner reported:

- `6 W`;
- PSU LED on;
- one green control-board LED on;
- low bottom fan on and rear/top fan off;
- no pump or water movement; and
- no leak, abnormal heat, smell, clicking, or other abnormality.

The loop remains deliberately unprimed and not pressure-tested.

## Exact Reviewed Sources

Execution used clean synchronized commit:

```text
ba0d3728276fd46542691bea2c1dbaf47c1e71a1
```

Exact source/test pins:

```text
1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py

f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py

5aea4001374f8ec0bd77dac9405b551c76d72a0fb7c422ccf87578814ccebd7d
  tests/test_capture_pod3_frozen_application_passive.py

0ac0c3927c421460731499cf8b8bb9ef99e4fa5a41c898940c1058f63e063b90
  tests/test_check_pod3_frozen_application_passive.py
```

Independent source and hardening-delta review passed. Immediately before
execution:

- the repository manifest verified;
- the worktree and `origin/main` were synchronized;
- all four pins matched;
- `12/12` helper tests and `14/14` checker tests passed; and
- the strict saved-host-key SSH and passwordless-root preflight passed.

## Mechanical Result

The fixed helper ran once from `2026-07-28T04:35:20Z` through
`2026-07-28T04:38:21Z`:

```text
A0_STATUS=success
A0_STOP_REASON=timeout
A0_DURATION_REQUESTED_SECONDS=180
A0_ELAPSED_MS=180052
A0_BYTES=5981
A0_DURING_OWNER_CHECKS=772
A0_UNEXPECTED_OWNER_OBSERVED=no
A0_UART_OPEN_MODE=O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC
A0_UART_TRANSMIT_PATH=absent
A0_TERMIOS_RESTORED=yes
```

The before/after termios digests were byte-identical. The helper restored
termios and closed the descriptor before emitting evidence to the laptop.
The raw capture never landed on the Pod.

Raw SHA-256:

```text
176f980457c505ca315217249d954d560fd5ca04a059c3a6f55214a0a3319762
```

The raw file remains mode `0600` inside a mode-`0700` volatile laptop
directory and is excluded from Git because diagnostic text may contain
device identity. Only count/range summaries are recorded here.

The separately authorized custody copy is now complete. All 33 files have
byte-identical, permission-preserving nonvolatile custody on
`POD3BACKUP`, including a successful post-unmount read-only reread. The
volatile source remains intact for the current session. Do not put either
copy in Git or a cloud service. See
`notes/pod3-a0-second-copy-result-20260728.md`.

## Bracket Result

PCAL communications state was exact before and after:

```text
fd 7f fd 77
```

The Linux boot ID remained:

```text
f88f4d62-8431-4563-bb1e-44d830a4baf6
```

Uptime advanced from `4969.83` to `5189.28` seconds. Frozen UART driver
counters were:

```text
before: tx:10 rx:1417
after:  tx:10 rx:7398
delta:  tx:+0  rx:+5981
```

The `rx` delta equals the raw byte count exactly: bracket excess was zero.
No framing, parity, break, or overrun counter appeared before or after.

Therefore the kernel independently corroborates both central capability
claims:

- no UART byte was transmitted; and
- every driver-counted received byte in the bracket is present in the raw
  capture.

## Protocol Result

The two-frame synchronization checker accepted:

```text
A0_ACCEPTANCE_STATUS=mechanical-pass
A0_PROTOCOL_OUTCOME=positive-framed-application-stream
A0_VALID_FRAME_COUNT=169
A0_INITIAL_FRAGMENT_BYTES=0
A0_TRAILING_PARTIAL_BYTES=0
A0_DIAGNOSTIC_FRAME_COUNT=97
A0_DIAGNOSTIC_SHAPE_ERROR_COUNT=0
A0_OPCODE_COUNTS=07:97,41:18,53:18,54:18,55:18
```

There was no opening fragment to interpret and no closing fragment. All
`169` frames were complete and CRC-valid, so the two-frame lock's bounded
pre-synchronization under-reporting trade did not arise in this run.

Sanitized payload-shape inventory:

```text
opcode 0x41: 18 payloads, length 9
opcode 0x53: 18 payloads, length 9
opcode 0x54: 18 payloads, length 22
opcode 0x55: 18 payloads, length 46
```

The `0x53`/`0x54`/`0x55` payload meanings are not inferred here. Their fixed
cadence and shapes are useful inputs to the later offline telemetry parser.

## Temperature Evidence

All 18 exact-shape opcode-`0x41` updates carried nonzero temperature fields:

```text
left:      2581 .. 2581 centidegrees Celsius
right:     2556 .. 2562 centidegrees Celsius
heatsink:  2587 .. 2593 centidegrees Celsius
```

The one sanitized `[temps]` diagnostic reported:

```text
0 reads failed out of 1200
```

This materially changes the earlier startup observation. Temperature
sampling is active, stable, and producing plausible nonzero values without
any host query.

Every update carried byte 7 value `9`. Pinned OpenSleep source calls this
field `error in deg celcius`, includes normal-looking fixture updates with
values `9` and `10`, and publishes the temperatures without rejecting a
nonzero field. The live firmware diagnostic simultaneously reports zero
failed reads. Therefore value `9` is not treated as proof of a sensor
failure.

Its exact control/safety meaning is nevertheless unresolved. The A-0
pre-committed rule remains in force: do not use this result to authorize a
TEC or temperature target until the field's semantics and vendor handling
are reviewed.

The final byte is described by pinned OpenSleep as a wrapping measurement
count. Its observed progression was not a simple increment, so no cadence,
freshness, or loss conclusion is derived from it.

## Diagnostic Inventory

Count-only results:

```text
FW diagnostics:             97
left-pump diagnostics:      18
right-pump diagnostics:     18
top-fan diagnostics:        18
bottom-fan diagnostics:     18
solenoid diagnostics:        9
float-valve diagnostics:     9
left-TEC diagnostics:        1
right-TEC diagnostics:       1
fault-token diagnostics:     0
failed-token diagnostics:    1
unavailable-token frames:    0
cap-water diagnostics:       0
flow-rate diagnostics:       0
priming diagnostics:         0
```

The sole `failed` token is the benign `0 reads failed out of 1200`
temperature summary. Diagnostic values are not inferred from counts alone;
the independent physical report remains the authority that pumps and water
did not move during A-0.

The absence of cap-water and flow-rate diagnostics does not establish either
availability or failure. The startup-only `sensor unavailable` lines did not
repeat in this three-minute steady-state window. Initial priming still
cannot require pre-existing flow from a deliberately drained cover.

## What A-0 Establishes

- The application emits a stable CRC-valid stream with no host polling.
- A receive-only parser can obtain left, right, and heatsink temperatures.
- The same stream exposes recurring pump, fan, valve, and other status
  families for later offline decoding.
- A telemetry process can be structurally incapable of actuation: no UART
  write path or query opcode is required for these observations.
- The current communications gate, application, Linux boot, and physical
  state remained stable for the complete capture.

This is the first direct live evidence that the Home Assistant telemetry
half of the local-control design is technically viable on this exact Pod.

## Independent Result Review

Independent result review accepted A-0 without a blocking correction. The
review also identified stronger physical corroboration: all three decoded
temperature channels were within `0.37 C` of one another at ambient on an
idle open-bench hub. That agreement, plus `0 reads failed out of 1200`,
supports both the centidegree decode and current sensor operation.

The left channel remained exactly `25.81 C` for all 18 updates while right
and heatsink each changed by six centidegrees. This is recorded for
follow-up, not labeled a stuck sensor. A healthy stable sensor can remain in
one quantization bin. Stage 2 must distinguish newly received frames carrying
an unchanged reading from stale/no frames; zero variance alone cannot make a
channel unavailable.

Offline structural follow-up found the binary bundle
`0x41 -> 0x54 -> 0x55 -> 0x53` repeated 18 times. `0x53` and `0x54` were
constant during this idle run; `0x55` had ten distinct payloads. These are
architecture clues, not field semantics. One-time human-readable TEC
diagnostics also do not prove that TEC state is absent from the periodic
binary stream.

See `notes/claude-review-a0-result-20260728.md`.

## Post-S-0 Temperature Addendum

S-0 later captured three additional exact-shape opcode-`0x41` frames. The
final byte stayed `152` across all three while right and heatsink
temperatures changed. It is therefore not usable as a per-update measurement
counter or Stage 2 freshness signal on this firmware. It remains
semantically unknown.

The left channel again had zero within-capture variance at `24.50 C`, but it
had changed from A-0's `25.81 C`. All three channels moved together over the
longer interval. The left sensor is therefore not frozen, but its different
short-term filtering/quantization behavior must be characterized during
post-prime circulation or another safe non-TEC thermal change before
closed-loop TEC control.

See `notes/claude-review-s0-result-20260728.md`.

## Post-R0-P Correction

R0-P later observed left vary from `24.75 C` to `24.81 C` while right and
heatsink remained constant—the inverse of A-0 and S-0. The channel-specific
zero-variance concern is retired as quantization-bin happenstance. Generic
arrival-time freshness and sensor plausibility remain required, but no
per-channel variance/staleness fault follows from these captures.

R0-P also observed the final byte take values `158` and `164`. The earlier
`152` observation did not prove it was constant. It advances much more
slowly than the telemetry cadence, remains undecoded, and is still excluded
from per-update freshness and sequence decisions. See
`notes/claude-review-5d5a927-r0p-disposition-20260728.md`.

## Not Established

- exact semantics of the opcode-`0x41` `error` and count bytes;
- meanings and field layouts of opcodes `0x53`, `0x54`, and `0x55`;
- periodic cap-water or flow-rate telemetry;
- pressure-tight circulation, priming, pump-current behavior, or flow;
- a reviewed normal off/disable command or P0_0 reset/hold fallback;
- an MCU-side duration lease or deadman;
- safe TEC/temperature-target operation;
- persistent cold-start orchestration;
- a durable Wi-Fi power-save correction; or
- an installed MQTT/Home Assistant bridge.

## Next Gate

Stop after A-0. Do not query, prime, target, reset, start a vendor service,
or repeat the capture automatically.

The next work is offline:

1. preserve the accepted independent review in
   `notes/claude-review-a0-result-20260728.md`;
2. preserve the completed protected second-copy custody;
3. decode the observed temperature metadata and recurring status families
   from retained captures and pinned firmware/source;
4. design the receive-only telemetry parser/bridge with no transmit surface;
5. design and review a P0_0 reset/hold fallback plus a fixed normal
   off/disable operation before any pump command; and
6. design the first prime as separately authorized short intervals with
   pump-off, reservoir refill, leak, and no-auto-restart checkpoints.

Hydraulic commissioning remains governed by
`notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.
