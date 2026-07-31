# Frozen Application Jump Safety Analysis — 2026-07-27

## Disposition

Offline evidence now materially narrows the dry-bench risk of a future
`JumpToFirmware`, but this note does not authorize one.

The strongest bounded conclusion is:

> In the retained stock transition on this exact board, Frozen application
> startup did not start either pump, either TEC, the top fan, the solenoid,
> or the float valve. Priming remained inactive. The bottom fan later settled
> at a low `0.20` command near 312 RPM. Static tracing finds prime start only
> behind received opcode `0x52`, and finds the `0x53` heartbeat constructed
> outbound by the MCU rather than accepted as a host keepalive.

This is strong support for treating one later jump as an attended
controller-mode transition rather than thermal actuation. It is not a
complete proof of all behavior in a stripped binary, and it is not permission
to jump, query, command, prime, or energize hardware.

## Evidence Boundary

Exact local artifacts:

```text
2f6702fb91d56cb46e0c228163d5d85bf14f99ebaf5877a6329b4589b19dbcdd
  retained terminal5-normal-38400.raw
  6,405 bytes; 215/215 frames CRC-valid

1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd
  firmware-frozen.bbin

7e712d8d745cf1526eac5cdd5a71236d76a638b1e32adffa4e21589e45a2d104
  72,500-byte application image at 0x0800a080

09fdd2d86e396db74e8673ad381f7d49751489a6ef4c8a6db767c07471dba5ba
  fixed-address Thumb disassembly used for call tracing
```

The retained raw capture and firmware payload are secret-bearing or
proprietary working artifacts outside Git. This note contains only bounded
protocol, timing, and code-range facts.

The application image does not contain the lower-address bootloader. No
bootloader implementation or complete command set is claimed here.

## Dynamic Startup Evidence

Capture timestamps are receipt times for chunks, not instruction-level event
times. Several complete frames can share one chunk timestamp. Within that
limit, the exact sequence is:

| Capture time | CRC-valid return content | Interpretation |
|---:|---|---|
| 53.553562 s | `81 00 42` plus hardware/firmware information | bootloader mode |
| 53.653961 s | `90 00`, then `BL: Jumping to FW` | stock jump accepted |
| 53.653961–53.955045 s | firmware initialization diagnostics | application startup |
| 53.854745 s | `[solenoid] off - closed`; `[priming] done`; solenoid off again | safe initial state |
| 54.857839–55.660716 s | both TECs locked; both pumps report off and zero current | no thermal circulation |
| 55.761111–55.961811 s | top fan 0; bottom fan 0 | both fans initially stopped |
| 56.563683–56.764164 s | solenoid about 0.000771 A; float valve 0.000000 A | no meaningful valve drive observed |
| 58.569829 s | firmware Pong, then both sides logged disabled at 2700 | first captured host target commands |
| 65.992268 s onward | bottom fan `0.20` near 312 RPM; top fan remains 0 | low autonomous/background fan behavior |
| through 178.618307 s | pumps remain off; recurring low bottom fan; valve currents near zero | approximately 125 seconds of application observation |

The important startup window is almost five seconds from the jump diagnostic
to the first captured host target-command response. In that interval the
firmware itself reports safe pump, TEC, fan, solenoid, and prime states.

The later host commands were explicitly **disabled** target commands. Thus
the longer observation corroborates continued idle behavior, but it is not a
pure no-host-command experiment. No claim is made that the historical
hydraulic state exactly matches the present dry bench.

The observed exception is the bottom fan: it changes from zero to a low
`0.20` command around 12.3 seconds after the jump. A future dry-bench jump
must therefore allow for quiet low-speed fan movement. That is not equivalent
to pump, TEC, solenoid, or prime actuation.

## Main Loop

Reset initialization reaches the application main loop at `0x0800fa24`.
Its exact range:

```text
0x0800fa24..0x0800fa49
38 bytes
8b086a205523096e0610f7380008797572aae94957f9ee351d8203d8bcd96192
```

The loop:

1. services a subsystem object at offset `0x0a98`;
2. invokes the UART frame processor at `0x08012e28` with dispatcher callback
   `0x0800f185`;
3. services a scheduler object through `0x0800d19c`; and
4. calls the main controller tick at `0x0800e980`.

The controller tick updates sensors and controller state and can eventually
drive hardware. Static review does not reduce that whole routine to a formal
proof of “no possible autonomous output.” The dynamic startup record above is
the stronger evidence for its actual initial behavior on this build.

## Prime Is Command-Gated

The dispatcher selects opcode `0x52` at:

```text
0x0800f1aa..0x0800f1b3
10 bytes
a7d74a5f6f2842ec10f00e7e621ae24953fdd8d036bf52461c4c87a7612a89d5
```

Its prime handler is:

```text
0x0800f3e0..0x0800f3ff
32 bytes
56741b52f1a334fc1caf4c09702307d9d5cf41ea9dc3a5af5f7a39738c96a79d
```

Depending on the command payload/state, that handler calls either the cancel
wrapper or start wrapper:

```text
start wrapper:
  0x0800eb64..0x0800eb87
  3b05578a4fdc052f81aa7359961a8ba4cda452af6581144da7d374f8c8a73c3e

cancel wrapper:
  0x0800eb88..0x0800eb97
  1e21e887dac11a72fa334e7a37584a76d416665adf283d4557566c7c2466c029
```

Direct-call search across the complete fixed-address disassembly found:

```text
0x0800eb64 called only at 0x0800f3f4
0x0800eb88 called only at 0x0800f3ee
0x08010af4 called only by start wrapper at 0x0800eb82
0x08010bbc called only by cancel wrapper at 0x0800eb92
```

The prime object ranges are:

```text
constructor       0x08010aa0..0x08010af3  9f78ee21a1b2b4b18ad23cabbb610904c2d52dde6be5f4ed5bc7e0d4adf90206
start             0x08010af4..0x08010bbb  fea89b85638fa58026a972dc9ea67018fd0b22fadf279c9e7f58755f2b6311ab
cancel            0x08010bbc..0x08010bd7  ec4a66a5c9176065339744c0a39f18a1a5ae79e4fbbfa686b29884a525ed87f7
tick              0x08010bd8..0x08010bdf  83899904bab0c92fd1a7badacb64c633974961be1ee7ee7755755e4f8dd7ef63
active getter     0x08010be0..0x08010be3  c843b76925fc8fed8fcbf51b7ebc6af5fadae984fa371885fc3a22c8a988ed7b
```

The constructor initializes prime state inactive and emits the observed
`[priming] done` diagnostic. The ordinary main tick invokes the object's tick
method, but direct entry into its actuator-start routine is reached only
through the `0x52` command handler in this image.

Bounded conclusion:

> No auto-prime path was found. Prime start is command-gated by received
> opcode `0x52`, and the local startup record reports prime done/inactive.

This is a targeted static call-graph conclusion, not a proof against
corrupted control flow or unreviewed firmware.

## Heartbeat Direction

The controller tick constructs a nine-byte response payload beginning with
literal `0x53` in this exact range:

```text
0x0800eaa8..0x0800eb03
92 bytes
227eb2408715101267cce1119f3d9b77d791c209f539f88606c55610cae3ce20
```

The dispatcher accepts the locally traced command set around `0x01`, `0x40`,
`0x41`, `0x44`, `0x50`, `0x51`, `0x52`, and `0x54`; it has no received
`0x53` branch. The retained Frozen-to-Linux capture contains recurring
`0x53` payloads at roughly ten-second cadence.

Bounded conclusion:

> In this application, `0x53` is an MCU-to-host status heartbeat. No
> host-to-MCU heartbeat whose absence starts a pump, prime, or fail-on state
> was found.

This does not claim that every timing/fault behavior in the application has
been exhaustively decompiled. It answers the specific concern that the
observed `0x53` might be a required host keepalive with an actuating timeout.

## Dry-Bench Decision

The present Pod state is:

- open on a workbench;
- hoses disconnected;
- reservoir removed;
- no intended water in the loop; and
- stable near 5 W with no pump, motion, heat, smell, or abnormal sound.

Therefore:

- one exact diagnostic Ping can be reviewed independently and does not need
  hydraulics;
- no pump, prime, TEC, target-temperature, valve, or other actuator command
  is allowed;
- a future `JumpToFirmware` must remain a separate literal-only,
  one-shot/no-retry review and owner authorization;
- the attended jump plan must expect a possible low bottom fan;
- wattage, sound, movement, heat, smell, LEDs, and any unexpected actuator
  behavior remain stop conditions; and
- hydraulics must be restored, filled, bled, and leak-checked before any
  thermal command or deadman experiment.

On the combined static and dynamic evidence, reconnecting hydraulics is not
yet established as a prerequisite for the **mode jump alone**. It remains an
absolute prerequisite for thermal control. Independent review should decide
whether the residual stripped-binary uncertainty is acceptable when a
separate literal-only dry-bench jump packet exists.

## Later Commissioning Decision

The project subsequently chose the more conservative operating sequence:
restore the hydraulics while fully unpowered before the first attended
firmware transition. This does not invalidate the analysis above. It removes
the remaining dry-loop uncertainty at little schedule cost because useful
telemetry, priming, and thermal work require the hydraulic path anyway.

The later design also distinguishes the volatile P0_1 communications gate
from a runtime deadman. Full power loss resets the gate, but once owner
software enables it, a bridge crash does not close it. See
`notes/post-c3-cold-boot-firmware-transition-design-20260728.md`.

## Independent Review Result

Exact commit `802bfdef7089c4619fb680a7aed3ad62d2ca1d21` received
**PASS — no blocking correction**. The reviewer accepted the combined static
call tracing and approximately 125 seconds of dynamic local evidence,
including the explicit low bottom-fan exception.

The PASS materially de-risks later design work. It does not authorize
`JumpToFirmware`, and it does not relax the hydraulic prerequisite for any
thermal command. See:

```text
notes/claude-review-802bfde-b2-disposition-20260727.md
```

## Explicit Non-Authorization

This analysis authorizes none of the following:

```text
Ping execution
JumpToFirmware
UART open
Frank unmask/start
pump or prime
TEC or target temperature
fan or solenoid command
Sensor command
MCU update, erase, or write
hydraulic commissioning
Home Assistant control
```
