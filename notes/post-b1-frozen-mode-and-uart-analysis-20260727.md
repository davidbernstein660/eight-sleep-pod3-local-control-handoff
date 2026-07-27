# Pod 3 Post-B-1 Frozen Mode And UART Analysis — 2026-07-27

## Disposition

B-1 remains mechanically accepted and closed against repetition:

```text
frame written once:       7e 01 41 94 79
IMX-UART TX delta:        0 -> 5
IMX-UART RX delta:        0 -> 0
response bytes:           0
termios restored:         yes
physical change:          none
```

The zero-byte protocol result now has a strong offline explanation. Frozen
starts in its bootloader, the bootloader reports that automatic transition to
the application is disabled, and stock Frank normally performs that
transition. Frank was deliberately masked for Gate F and B-0/B-1. The
pre-B-1 Frozen driver counter was `tx:0`, so Linux had sent no byte on that
UART during the current kernel boot before B-1.

The fixed B-1 `0x41` request was therefore almost certainly delivered while
Frozen was still in its bootloader, not while the reviewed `0x41`
application-firmware handler was active. A silent application-only query is
expected in that state. This materially improves the interpretation of B-1:
the negative result is not evidence that `0x41` is semantically wrong, and it
is not evidence that the SoC receive path is faulty.

This is offline analysis only. It authorizes no Ping, jump, retry, UART open,
service change, firmware operation, or physical actuation.

## Evidence Boundary

The analysis uses:

```text
2f6702fb91d56cb46e0c228163d5d85bf14f99ebaf5877a6329b4589b19dbcdd
  retained corrected J10 Frozen-to-Linux boot capture

1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd
  exact bundled firmware-frozen.bbin

7e712d8d745cf1526eac5cdd5a71236d76a638b1e32adffa4e21589e45a2d104
  72,500-byte application image stripped from that container
```

The J10 raw capture remains outside Git because it contains device-specific
material. Only bounded, non-secret-bearing protocol facts are recorded here.
The bundled image is also not tracked.

The application image begins at vector address `0x0800a080`; it does not
contain the lower-address Frozen bootloader. Application behavior is
established by exact-image disassembly. Bootloader behavior is established
from the CRC-valid output captured from this exact board, not from a
bootloader disassembly.

## UART Counter Correction

The pre/post Linux IMX-UART lines omitted `fe`, `pe`, `brk`, and `oe`.
Linux `serial_core` prints each of those fields only when its associated
counter is nonzero. Their absence therefore establishes:

```text
framing errors:   0
parity errors:    0
breaks:           0
overruns:         0
```

This is positive driver-level evidence: Linux received no character and
recorded no receive error event during B-1.

It is not proof that the electrical return conductor is connected or that
every possible baud, mux, or electrical failure is excluded. A disconnected
or otherwise unavailable input held at idle-high can also produce zero RX
characters and zero error counters. The bounded conclusion is:

> No reply or receive-error event reached the IMX-UART driver during B-1.

Primary-source reference:

```text
https://github.com/torvalds/linux/blob/v5.4/drivers/tty/serial/serial_core.c#L1743-L1754
```

## Exact Captured Frozen Boot Sequence

The retained terminal-5 capture parses completely as CRC-valid Frozen
frames. Its opening sequence is:

| Order | Return payload or diagnostic | Meaning |
|---:|---|---|
| 1–4 | `BL: Calibration...`, `BL: Switched to command mode`, `BL: Auto-jump to FW (DISABLED)`, `BL: Bootloader initialized v1.0.0` | Bootloader startup |
| 5–8 | The same four bootloader diagnostics | A second observed initialization sequence; its cause is not inferred |
| 9 | `81 00 42` | Pong reporting bootloader state |
| 10 | `82 ...` | Hardware-information response; identifying content intentionally omitted |
| 11 | `84 ...` | Firmware-information response |
| 12 | `90 00` | Accepted jump-to-firmware response |
| 13 | `BL: Jumping to FW` | Explicit bootloader transition |
| 14 onward | `FW: Calibration...`, initialization diagnostics, version `1.4.122`, build `d5b41de*` | Application firmware running |
| later | `81 00 46` | Pong reporting firmware state |

The same capture later shows pumps off, TECs locked while temperatures were
invalid, fans at zero during early initialization, the solenoid off, and
then ordinary application diagnostics. Those historical observations do not
authorize recreating the transition on the present dry bench.

Public protocol source at pinned OpenSleep commit
`29ea3f8f51d208a02b5d2691720157c7ce96c292` independently maps:

```text
0x01 request -> Ping
0x81 reply   -> Pong(bool in_firmware)
0x10 request -> JumpToFirmware
0x90 reply   -> JumpingToFirmware
```

It sends Ping and, when Frozen does not report firmware state, sends
`JumpToFirmware`. This agrees with the locally captured transition.

Pinned public-source references:

```text
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/command.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/packet.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/manager.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/state.rs
```

## Why Frozen Was In The Bootloader During B-1

The evidence chain is:

1. On this board, a power-on J10 capture explicitly reports
   `Auto-jump to FW (DISABLED)`.
2. That capture shows the transition only after the bootloader emits the
   `0x90 00` response and `BL: Jumping to FW`.
3. Gate F verified Frank masked and inactive; B-0/B-1 ownership scans found
   no other process holding either subsystem UART.
4. Immediately before B-1, the Frozen Linux UART counter was `tx:0`.
5. B-1 itself supplied the first five Linux-transmitted bytes, and those
   bytes were the application query `0x41`, not `JumpToFirmware`.

Taken together, Frozen was almost certainly still in bootloader command mode
when B-1 ran. This is a high-confidence state inference rather than a
current-mode response captured during B-1.

## `0x01` Is A Mode Probe, Not A Session Opener

The pinned public source calls `0x01` Ping and interprets the returned byte as
bootloader versus firmware state.

The two mode bytes are also mnemonic ASCII: `0x42` is `B` for Bootloader and
`0x46` is `F` for Firmware. OpenSleep's parser and this Pod's exact
application handler independently converge on that mapping, while the local
capture observes both sides of the transition. This is a high-confidence
protocol anchor rather than an inferred naming coincidence.

Exact bundled-application disassembly agrees. The `0x01` application handler
at `0x0800f434..0x0800f44b`:

1. places literal byte `0x46` in a local response buffer;
2. appends success through `0x08013088`;
3. appends the one-byte response through `0x08013054`; and
4. returns through the common dispatcher epilogue.

It does not write the long-lived controller object or set an initialization
flag. Its exact 24-byte range hashes to:

```text
379825c60d8596551f516b459896873dae8b28738ec56c6764f23066c1edda17
```

The `0x41` handler ends through the same two response-queue functions. There
is no Ping-dependent check between successful frame parsing and either
opcode branch.

The parser jump table at `0x0801b1c4` maps low opcode/event value `1`
directly to the same parse-success callback block used by values above `6`,
including `0x41`:

```text
08013002 08013002 08012fc8 08012f72
08012f44 08012ef8 08012ec0
```

The table hashes to:

```text
dac9801f9a45173d64ed48142f21bc2a76761da86539afc074a5de11e9a6239c
```

The common callback block `0x08013002..0x08013019` passes parse status zero,
the opcode, payload pointer, and payload length directly to dispatcher
`0x0800f184`. Its exact bytes hash to:

```text
6280fb8450c88b803b32d8d8c5c6ddcd36dbca6efc65ccd7b7f30dde3782a311
```

Therefore Ping does not unlock the application `0x40`/`0x41` dispatcher.
Its useful role is state discovery: its response distinguishes bootloader
from firmware.

## Application Receive Initialization

The bundled application configures its Linux-facing receive path before
entering the main service loop:

1. reset startup calls the peripheral wrapper at `0x08012a48`;
2. that wrapper unconditionally calls UART initialization at
   `0x08012ce8`;
3. the exact configuration at `0x0801b17c` names peripheral
   `0x40013800`, interrupt number `27`, and baud `38400`;
4. the STM32F030xC vector-table entry for interrupt 27 points to
   `0x08012d19`;
5. that handler calls the receive/transmit ring-buffer IRQ routine at
   `0x08014cc0`;
6. `0x08012dec` binds the UART byte-read/write callbacks into the protocol
   transport; and
7. the main loop at `0x0800fa24` invokes the frame processor with dispatcher
   callback `0x0800f185` on every iteration.

The official STM32F030xC definitions identify interrupt 27 and peripheral
base `0x40013800` as USART1. The application config record's exact 36 bytes
hash to:

```text
4c188091c1a5b80373d68ce64a6a6c4e9ca7a3716b2fd86f08277e55b6d6f0e4
```

This establishes that the application UART receiver and command dispatcher
do not wait for Ping to be enabled. It does not describe the lower-address
bootloader's implementation.

## Correct Next Decision

Do not repeat `0x41`. Do not combine multiple commands into a guessed wake
sequence.

If another live UART experiment is proposed, the smallest informative next
stage is one separately reviewed, fixed Ping frame:

```text
7e 01 01 dc bd
```

Its purpose would be only to ask which mode Frozen is in. The expected
bootloader response from the local capture is `81 00 42`; the expected
application response is `81 00 46`. A valid response would establish the
currently missing end-to-end bidirectional UART fact while remaining
separate from any mode transition.

The fixed literal-only helper and laptop-side checker now exist offline in:

```text
scripts/ping_pod3_frozen_mode_once.py
scripts/check_pod3_frozen_mode_ping.py
```

They have not opened the Pod UART and do not authorize a live run. Before use
they require:

1. independent review of the literal-frame/no-parameter/no-retry helper;
2. confirmation of the exact-device, owner, quiet-line, termios, cleanup, and
   laptop-side evidence gates used for B-1;
3. a fresh physical-state report; and
4. separate owner authorization.

The bootloader itself has not been disassembled. Its full command set is
unknown and necessarily includes update capability. The Ping proposal is not
based on a claim that arbitrary bootloader opcodes are safe. Its accepted
trade is narrower: the one CRC-valid frame is copied byte-for-byte from this
board's retained stock exchange, the source contains only that literal,
there is no frame builder or runtime opcode, and no ambiguous write is
retried. See:

```text
notes/pod3-b2-frozen-mode-ping-review-20260727.md
```

Exact commit `802bfdef7089c4619fb680a7aed3ad62d2ca1d21` subsequently
received **PASS — no blocking correction** for the B-2 source, procedure, and
the jump-safety analysis. The PASS authorizes no live action. See
`notes/claude-review-802bfde-b2-disposition-20260727.md`.

Only after a bootloader Pong is observed should `JumpToFirmware` be evaluated
as its own later stage. It is a controller mode transition and must not be
folded into Ping. Its local stock behavior is well evidenced, but its
present dry-bench use and exact failure handling still require a dedicated
review. Targeted offline tracing now finds prime start only behind received
opcode `0x52`, identifies `0x53` as an outbound MCU status heartbeat, and the
retained stock transition shows pumps, TECs, and valves remaining off while
only a low bottom-fan state appears later. These results narrow but do not
authorize the jump. See:

```text
notes/frozen-application-jump-safety-analysis-20260727.md
```

No pump, TEC, target, fan command, solenoid, prime, vibration, Sensor, MCU
update, or bootloader-write operation is permitted.
