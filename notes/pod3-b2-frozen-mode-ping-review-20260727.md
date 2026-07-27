# Pod 3 B-2 Frozen Mode Ping — Review Packet — 2026-07-27

## Disposition Requested

Review the exact offline source and the proposed one-shot procedure only.

No SSH session, UART open, transmission, `JumpToFirmware`, service change,
firmware operation, physical actuation, or Home Assistant action is
authorized by this packet.

## Question

Can one exact Ping copied from this Pod's retained stock exchange establish
both the current Frozen execution mode and the end-to-end return path?

The complete proposed transmission is:

```text
payload:     01
CRC:         dc bd
full frame:  7e 01 01 dc bd
SHA-256:     8fa6d1904b6929debc7332124e65feb42f4bd63d953fab95c2a8e62a963770c5
```

The helper contains no jump, target, pump, TEC, fan, valve, prime, firmware,
erase, write-memory, arbitrary-opcode, frame-builder, parameter, or retry
path.

## Why This Experiment Is Informative

The retained CRC-valid stock J10 capture contains this exact request and the
two mode responses:

```text
request:              7e 01 01 dc bd
bootloader response:  7e 03 81 00 42 75 e0
firmware response:    7e 03 81 00 46 35 64
```

The response mode bytes are mnemonic:

```text
0x42 = ASCII "B" = Bootloader
0x46 = ASCII "F" = Firmware
```

That interpretation is independently shared by two artifacts:

1. OpenSleep's pinned parser maps `0x42` to false/not-in-firmware and `0x46`
   to true/in-firmware.
2. This Pod's exact application image loads literal `0x46` in its `0x01`
   handler before constructing its Pong.

This convergence on a meaningful magic byte is a high-confidence protocol
anchor. The local capture further observes `0x42` before the stock jump and
`0x46` afterward.

One run discriminates:

| Result | Bounded conclusion |
|---|---|
| one CRC-valid `81 00 42` | Frozen is in bootloader mode and MCU TX through SoC RX reaches `/dev/ttymxc2` |
| one CRC-valid `81 00 46` | Frozen is already in application firmware and MCU TX through SoC RX reaches `/dev/ttymxc2` |
| zero response bytes | no response reached the Linux reader during the fixed window; electrical idle-high/disconnection, MCU non-response, or expired bootloader command mode remain unresolved |
| malformed, CRC-invalid, unexpected, or multiple frames | protocol-invalid; stop without interpretation or retry |

The Ping does not create a session. Exact application tracing shows the
`0x01` handler returns the mode byte without setting a long-lived controller
flag, and `0x41` reaches the same already-enabled application dispatcher
without a Ping gate. B-1 was silent because the application-only query was
almost certainly sent to the bootloader.

## Pinned Evidence

Local retained evidence:

```text
2f6702fb91d56cb46e0c228163d5d85bf14f99ebaf5877a6329b4589b19dbcdd
  terminal5-normal-38400.raw

1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd
  firmware-frozen.bbin

7e712d8d745cf1526eac5cdd5a71236d76a638b1e32adffa4e21589e45a2d104
  firmware-frozen.raw
```

The application `0x01` handler at `0x0800f434..0x0800f44b` hashes to:

```text
379825c60d8596551f516b459896873dae8b28738ec56c6764f23066c1edda17
```

Pinned primary public implementation:

```text
LiamSnow/opensleep
commit 29ea3f8f51d208a02b5d2691720157c7ce96c292
```

At that commit:

- `src/frozen/command.rs` maps Ping to `0x01`,
  `JumpToFirmware` to `0x10`, and `GetTemperatures` to `0x41`;
- `src/frozen/manager.rs` sends Ping followed by a fixed 200 ms delay; its
  wake attempts then send `JumpToFirmware` without waiting for a Pong, so it
  provides no evidence for or against single-Ping response reliability; and
- `src/frozen/packet.rs` maps Pong byte `0x42` to bootloader and `0x46` to
  firmware.

References:

```text
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/command.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/manager.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/packet.rs
```

## Accepted Bootloader Knowledge Boundary

The bundled `.bbin` contains the application image, not the lower-address
bootloader. The bootloader has not been disassembled. Its complete opcode
set is therefore unknown and necessarily includes some update capability.
This packet does **not** claim that arbitrary one-byte frames, arbitrary
opcodes, or arbitrary bootloader interactions are safe.

The accepted risk basis for this one experiment is narrower:

1. the complete five-byte frame is copied byte-for-byte from this exact
   board's retained stock exchange;
2. that exchange produced the expected bootloader Pong;
3. the frame has a valid protocol CRC;
4. the helper contains only that literal and no encoder or opcode argument;
5. there is exactly one syntactic write call;
6. a short write or write exception is never retried; and
7. any ambiguity stops the experiment.

This is reviewed code discipline, not a bootloader-wide proof. The
descriptor must be `O_RDWR`; unlike B-0, the kernel does not enforce a
no-transmit boundary.

## Exact Source Under Review

```text
scripts/ping_pod3_frozen_mode_once.py
scripts/check_pod3_frozen_mode_ping.py
tests/test_ping_pod3_frozen_mode_once.py
tests/test_check_pod3_frozen_mode_ping.py
```

Exact hashes:

```text
d1a43d52e9923183f554ebd3328c037328f2f81122ffbc6924fb1842d9b9f1be  scripts/ping_pod3_frozen_mode_once.py
c8a814c96830c763e19eb07ce2072242712c5589c260dfeb74541d1ae8cbf481  scripts/check_pod3_frozen_mode_ping.py
1cc6533149316554022800e0d6a5ad6a8ecbac1331101955f542ac71eef898fa  tests/test_ping_pod3_frozen_mode_once.py
38ad22d8413ddd8985bf546d5603d12b55a37be271036c0a414a6dfba8df40bf  tests/test_check_pod3_frozen_mode_ping.py
```

Offline validation:

```text
helper tests:   14/14 PASS
checker tests:  11/11 PASS
total:          25/25 PASS
py_compile:     PASS
```

The production helper:

1. accepts no arguments;
2. pins slot A, root device, Frank mask, exact `machine.json`, direct
   character-device identity, sysfs parent, driver, major/minor, baud, and
   `/dev/ttymxc2`;
3. rejects competing and duplicate UART owners before and during the run;
4. opens one `O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC` descriptor;
5. configures raw 38400 8N1 with `CLOCAL`, without hardware flow control,
   `HUPCL`, or a modem-control ioctl;
6. requires a 500 ms quiet window and an immediate second pending-input check;
7. performs one `os.write()` with only the literal five-byte Ping;
8. never retries a short or ambiguous write;
9. receives for three seconds or 64 KiB;
10. restores termios byte-for-byte and closes the descriptor;
11. performs a final owner scan; and
12. only then emits metadata on stderr and raw response bytes on stdout.

The static tests additionally reject `\x10`, `JumpToFirmware`,
`jump_to_firmware`, `argparse`, `subprocess`, generic ioctl, break/flow
controls, frame encoders, CRC builders, and hex decoders in the production
source.

The laptop-side checker independently verifies the complete metadata key
set, frame hash, one call/five bytes, fixed timing and cap, termios equality,
owner gates, response byte count/hash, framing, CRC, exact Pong shape, and
mode byte.

## Failure And Retry Boundary

Every handled failure conservatively reports:

```text
not-sent
write-outcome-unknown
short-write-returned
one-complete-write
```

No state authorizes an automatic or same-session retry. A write exception is
treated as possibly delivered. A cleanup, close, SSH-output, or laptop-output
failure after a completed write remains `one-complete-write`.

Zero response bytes are a mechanically successful negative observation, not
a helper failure. Driver counters should be retained before and after. If RX
remains unchanged and `fe`, `pe`, `brk`, and `oe` remain absent, the driver
observed a clean idle line; a disconnected input held high is still not
excluded. A fourth alternative is bootloader command-mode timeout: the
retained startup says `BL: Switched to command mode`, but nothing establishes
that the mode persists indefinitely during the present long-running power
session. A negative B-2 must not be interpreted as MCU failure or used to
justify an immediate power cycle/retry.

The checker intentionally requires exactly one Pong and treats any additional
frame as protocol-invalid. That strict automated verdict does not erase a
mechanically accepted one-shot run. The raw bytes remain authoritative and
must be inspected manually for a valid Pong if extra data appears. Regardless
of that inspection, the one transmission consumes the authorization and
must not be repeated automatically.

## Proposed Attended Procedure

Only after independent source review and separate owner authorization:

1. verify local `HEAD == origin/main`, the exact reviewed commit, manifest,
   hashes, and all 25 tests;
2. obtain a fresh owner report of power, LEDs, wattage, hydraulics, and any
   sound, movement, heat, smell, or leak;
3. run an import-only prohibited-argument probe over strict saved-host-key
   SSH, proving target compatibility while structurally stopping before
   platform validation or UART open;
4. retain the exact pre-run Frozen line from
   `/proc/tty/driver/IMX-uart`;
5. stream the exact helper once to target Python and retain stdout/stderr only
   in a fresh laptop tmpfs directory;
6. run the exact laptop-side checker;
7. retain the post-run Frozen driver line;
8. obtain the immediate physical report; and
9. stop. Do not send another frame.

No helper is installed on the Pod. No result authorizes
`JumpToFirmware`, another opcode, a retry, or an actuator command.

## Independent Review Result

Exact commit `802bfdef7089c4619fb680a7aed3ad62d2ca1d21` received
**PASS — no blocking correction**. The reviewer independently recomputed the
frame and hashes, verified the local replay basis, inspected the capability
boundary, ran all 25 tests, and accepted the jump-safety analysis.

The two interpretation clarifications above—possible bootloader command-mode
timeout after a silent result, and manual raw-byte review if the strict
checker sees extra frames—were added without changing any reviewed source.
See:

```text
notes/claude-review-802bfde-b2-disposition-20260727.md
```

The PASS does not authorize execution.

## Current Physical Boundary

The last owner report remains:

- Pod open on a workbench;
- hoses disconnected;
- reservoir removed;
- no intended water in the hydraulic loop;
- steady approximately 5 W;
- four control-board LEDs stable;
- no pump, water movement, sound, heat, smell, or abnormal physical change;
  and
- external debug fixtures disconnected.

One literal Ping is proposed as a non-actuating diagnostic. Any later
`JumpToFirmware` remains a distinct question. No pump, TEC, target,
solenoid, prime, vibration, or Sensor command is permitted in this physical
state.

## Review Questions

1. Is the exact local stock frame plus the two independent mode-byte
   interpretations sufficient for one fixed diagnostic Ping?
2. Is the unknown bootloader command set honestly bounded as an accepted
   trade rather than incorrectly treated as analyzed?
3. Can the production source transmit anything other than
   `7e 01 01 dc bd`?
4. Can any code path write more than once or retry?
5. Do both quiet gates prevent transmission if bytes are observed?
6. Are device identity, ownership, termios restoration, descriptor close,
   and post-close output ordering fail-closed?
7. Does the checker correctly distinguish bootloader Pong, firmware Pong,
   zero-byte negative, and protocol-invalid output?
8. Are the three-second and 64-KiB receive bounds adequate?
9. Are transmit-state failure classifications conservative enough to bar an
   ambiguous retry?
10. Is any additional dry-bench prerequisite required for the Ping itself?
11. Is there any blocking correction before a separately authorized live
    run?
