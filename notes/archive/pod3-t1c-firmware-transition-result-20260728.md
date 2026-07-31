# Pod 3 T-1c Frozen Firmware Transition Result — 2026-07-28

## Disposition

**COMPLETE — MECHANICAL, PROTOCOL, BRACKET, AND FIVE-MINUTE PHYSICAL
ACCEPTANCE PASSED. NO FOLLOW-ON COMMAND AUTHORIZED.**

Exactly one separately authorized fixed `JumpToFirmware` packet transitioned
Frozen from its bootloader into the expected application build. The
communications gate and Linux boot instance remained unchanged.

No Ping retry, temperature query, target, prime, pump, TEC, valve, reset,
service start, or other command followed.

## Physical Gate

Before T-1c:

- the complete base/cover hydraulic path was connected;
- the reservoir was filled;
- a five-minute unpowered gravity leak check had passed;
- the Pod remained unprimed and not pressure-tested;
- displayed power was approximately `6 W`;
- all control-board LEDs were green/on;
- no fan, pump, water movement, leak, heat, smell, or abnormality was
  reported;
- the smart-plug wattmeter and cutoff were immediately available; and
- the owner and observer were present for the complete attended window.

The owner pre-authorized immediate smart-plug cutoff at `20 W` or on pump
sound, water movement, leak, abnormal heat, smell, smoke, dry-pump sound, or
unexpectedly aggressive fan behavior.

## Exact Reviewed Sources

Execution used clean synchronized commit:

```text
147999c67476f2079c5ee0d023975e573ce207b4
```

Exact source/test pins:

```text
54c386bdfd3e98562cac25a0f590a2cd3f99ae12edfa3a163b1e99f49ad1ffc8
  scripts/jump_pod3_frozen_to_firmware_once.py

97a2844c4252856c94aa507231810a125d7583f1dfdb087875dec34bbdfc713a
  scripts/check_pod3_frozen_firmware_transition.py

1026f8d8666a0650d9a5563647ba934db69db99509837137f37cc41f051d5285
  tests/test_jump_pod3_frozen_to_firmware_once.py

b6a5678e8ae4fc2c455a64ecbe05e02171e61f7698dd66c3c009b914e90de34d
  tests/test_check_pod3_frozen_firmware_transition.py
```

The exact hashes had an independent source-review PASS, all 30 focused tests
passed, and the full manifest verified immediately before execution.

## Exact Transition

One five-byte packet was written:

```text
7e 01 10 de ad
```

Mechanical evidence:

```text
T1_STATUS=success
T1_ACCEPTANCE_STATUS=mechanical-pass
T1_TRANSITION_TRANSMIT_STATE=one-complete-write
T1_TRANSITION_WRITE_CALLS=1
T1_TRANSITION_WRITE_BYTES=5
T1_RESPONSE_BYTES=1410
T1_ELAPSED_MS=10696
T1_STOP_REASON=timeout
T1_DURING_OWNER_CHECKS=115
T1_UNEXPECTED_OWNER_OBSERVED=no
T1_TERMIOS_RESTORED=yes
```

The helper started at `2026-07-28T03:40:40Z` and returned at
`2026-07-28T03:40:51Z`.

## Protocol Result

The laptop checker accepted:

```text
T1_PROTOCOL_OUTCOME=positive-expected-application-startup
T1_JUMP_ACCEPT_COUNT=1
T1_BL_JUMP_DIAGNOSTIC_COUNT=1
T1_EXPECTED_FW_VERSION_COUNT=1
T1_EXPECTED_FW_BUILD_COUNT=1
T1_UNEXPECTED_FW_VERSION_COUNT=0
T1_VALID_FRAME_COUNT=39
T1_TRAILING_PARTIAL_BYTES=0
```

The 1,410-byte raw capture SHA-256 was:

```text
921d60e8a2c28e412cb836634b9b1fa597d49b4865f58e590358af3d1261829a
```

The application self-identified at execution time as:

```text
Firmware initialized v1.4.122
d5b41de
```

That matches the retained stock transition and bundled application-header
analysis. It is strong execution-time corroboration, not a cryptographic
readback of all live MCU flash.

## Bracket And Driver Evidence

PCAL state was byte-identical before and after:

```text
fd 7f fd 77
```

Both state files hashed to:

```text
3dbe6cf5dabf609b1c4e71a969a9710684b5ff0572134f7ac6bb6d25ea90858d
```

Linux boot ID remained:

```text
f88f4d62-8431-4563-bb1e-44d830a4baf6
```

Uptime advanced from `1714.43` to `1726.76` seconds. The Frozen UART driver
recorded:

```text
before: tx:5  rx:7
after:  tx:10 rx:1417
delta:  tx:+5 rx:+1410
```

No nonzero framing, parity, break, or overrun counter appeared.

## Captured Startup State

The first ten seconds of application output included:

```text
BL: Jumping to FW
FW: [solenoid] off - closed
FW: [priming] done
FW: Firmware initialized v1.4.122
FW: d5b41de
FW: [thermostat-left] fast tec ramp disabled
FW: [thermostat-right] fast tec ramp disabled
FW: tec[left] locked (temp_invalid)
FW: pump[left] off @ 0.000000V 0.000000A
FW: pump[right] off @ 0.000000V 0.000000A
FW: tec[right] locked (pump)
FW: [top-fan] 0.00 @ 0 rpm
FW: [bottom-fan] 0.00 @ 0 rpm
FW: [solenoid] solenoid_current @ 0.000798A
FW: [float_valve] solenoid_current @ 0.000000A
```

It also reported during this early window:

```text
FW: [capwater] sensor unavailable
FW: [flowrate] sensor unavailable
FW: [temps] 0 reads failed out of 0
```

Those lines may reflect early initialization or the absence of later host
queries; they do not establish a persistent sensor fault. They do establish
that valid temperature/flow telemetry was not yet available.

The safety consequences are deliberately separated:

- a TEC or temperature target remains prohibited until valid temperature
  telemetry and its failure behavior are established; but
- the first bounded prime cannot require pre-existing cap-water or flow
  telemetry, because filling the drained cover and creating flow are the
  purpose of that operation.

The strings `sensor unavailable` are also not equivalent to a positive
measurement of “dry” or “zero flow.” They may represent an unprimed state,
an optional-hardware state, or incomplete initialization. A longer passive
capture is the next discriminator. Initial priming, when eventually
reviewed, must instead rely on its fixed short interval, proven stop/reset
path, reservoir observation, physical flow/leak checks, and no automatic
restart.

## Five-Minute Physical Acceptance

The transition helper's ten-second return was not treated as completion.
No command was sent during the following five-minute watch.

| Observation | Power | Air-side state | Hydraulic state | LEDs / other |
|---|---:|---|---|---|
| approximately 30 s | `6 W` | bottom fan on | no pump, water movement, or leak | PSU green; one green control-board LED |
| approximately 1 min | `6 W` | bottom fan on; back/top fan off | no pump, water movement, or leak | one green control-board LED |
| approximately 5 min | `6 W` | unchanged | unchanged | stable green state; no adverse item reported |

The power tripwire never fired. No smart-plug cutoff was needed.

## Established And Not Established

Established:

- Frozen bootloader accepted the exact transition once;
- expected application firmware started and self-identified;
- communications remained enabled;
- application startup left pumps, TECs, solenoid, float valve, and priming
  inactive in the captured window;
- the low bottom fan later entered its expected steady state; and
- five minutes of attended operation remained at the filled-loop `6 W`
  baseline without hydraulic motion or a leak.

The unchanged wall-power reading also bounds the wattmeter: it is useful as
a high-power pump/TEC tripwire, but the low bottom fan is below its visible
resolution and must be observed by sound/airflow or MCU telemetry.

Not established:

- persistent or query-driven temperature, flow, tank, or cap-water
  telemetry;
- pressure-tight hydraulic operation;
- priming behavior or positive pump-off control;
- an owner-controlled normal off/disable command;
- an MCU-side command lease or deadman;
- safe TEC or temperature-target operation;
- a persistent owner startup service; or
- Home Assistant control.

## Current Per-Boot State And Next Gate

Frozen is now running application firmware. P0_1 communications enable and
the disabled Wi-Fi power-save setting remain volatile and will be lost or
reapplied differently after a power cycle.

Before any actuation:

1. obtain independent result review;
2. prefer passive application telemetry capture before a new query;
3. resolve whether the early sensor-unavailable lines persist;
4. design and review bounded normal-off plus reset/hold fallback behavior;
5. design and review a bounded prime with explicit pump-off and refill
   checkpoints; and
6. retain the separate operator pump hold.
