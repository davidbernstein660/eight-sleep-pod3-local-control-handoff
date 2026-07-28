# Capybara PCAL6416A Vendor Map And C-0 Read Design — 2026-07-28

## Disposition

**EXACT VENDOR MAP RECOVERED OFFLINE. C-0 PASSED SOURCE REVIEW.**

Claude's warning about the public OpenSleep register ordering is correct.
The exact vendor assemblies now resolve the anonymous pins and show the
ordering Eight Sleep uses.

Independent review of exact commit
`72395a5437ec7f4bdc884cc916169d977e3427f0` returned **PASS with no blocking
correction**. That PASS covers source and procedure only; C-0 has not been
executed or authorized.

No live I2C transaction, UART operation, service start, power change, GPIO
change, MCU transition, or actuator command occurred during this work.

## Exact Artifact Chain

The exact stock single-file bundle was copied read-only from the accepted
slot-A normal boot into laptop tmpfs during the preceding analysis:

```text
87592776b97079f9c59a9b32c28c2488420c25fb1dd8ef447ebb14d51f179018
  /opt/eight/bin/Eight.Capybara
```

The .NET 6 bundle header reports 380 embedded entries. Two exact,
uncompressed managed assemblies were extracted in tmpfs:

```text
c1c69538f39f7230e219884b67f6257d3035b967ce9a278516ceb2987d298128
  Eight.Capybara.Pod3Hardware.dll

7892341f09c1e2c590043ae8b6af0d52743801af570deff8c282217f671ca2c2
  Eight.Capybara.dll
```

Both assemblies report version `1.0.0.0`. ILSpyCmd `9.1.0.7988` running on
the official .NET `8.0.26` runtime produced the reviewed C# representation.
The proprietary bundle, extracted assemblies, and decompiled source remain
in volatile tmpfs only and are not part of the repository. This note records
only the bounded hardware findings.

## PCAL6416A Semantics

The official NXP PCAL6416A data sheet, Rev. 7.1, establishes:

- registers `0x02/0x03` are the Output Port 0/1 latches;
- registers `0x06/0x07` are Configuration Port 0/1;
- output and configuration registers power up as `0xff`;
- a configuration bit of `1` is input/high-impedance;
- a configuration bit of `0` is output; and
- the driven level of an output comes from its output latch.

Therefore output latches must be set deliberately before changing a pin from
input to output.

Primary source:

```text
https://www.nxp.com/docs/en/data-sheet/PCAL6416A.pdf
```

## Exact Vendor Initialization

`Pod3Hardware.Init()` creates I2C bus `1` and expects devices at addresses
`0x20`, `0x53`, `0x56`, and `0x57`. It then calls
`PodGpio.Create(bus)`.

`PodGpio.Create()` creates the PCAL6416A at fixed address `0x20` and
immediately calls `ConfigHardware()`.

`ConfigHardware()` performs two register-pair read-modify-writes in this
order:

1. set Output Port 0/1 to `fc 3f`;
2. set Configuration Port 0/1 to `fd 31`.

This is the safe output-latch-first ordering.

The resulting pin states are:

| Pin | Exact vendor meaning | Latch | Direction after config | Active convention |
|---|---|---:|---:|---|
| P0_0 | Frozen reset | low | input/high-Z | output-low asserts reset; input releases |
| P0_1 | Frozen communications | low | output | active low |
| P0_3 | factory-reset button | high | input | active-low input |
| P0_4 | pairing button | high | input | active-low input |
| P1_1 | Sensor power | high | output | active high |
| P1_2 | EEPROM write protect | high | output | active high |
| P1_3 | RGB LED enable | high | output | active high |
| P1_4 | I/O board control latch | high | input | `SetIOBoard` writes active high |
| P1_6 | blue debug LED | low | output | active low |
| P1_7 | green debug LED | low | output | active low |

This retires the earlier fear that the five outputs selected by
Configuration Port 1 value `0x31` are unknown pump, TEC, valve, solenoid, or
fan enables. They map to Sensor power, EEPROM write protect, RGB LED enable,
and the two debug LEDs.

It does **not** make the public OpenSleep ordering acceptable. That code
still changes directions before deliberately setting both output latches.

## Exact Vendor Startup Call Path

The main `Eight.Capybara` assembly calls `Pod3Hardware.Init()` before
creating its run-info file or host services. Its later
`InitializeHardware()` path calls:

1. main LED enable;
2. I/O board enable;
3. loopback test;
4. `RebootFrozen()`;
5. `SetDeviceEnable(FrozenComm, true)`;
6. `SetDeviceEnable(SensorPower, true)`; and
7. blue debug LED enable.

`RebootFrozen()` is exactly:

```text
assert FrozenReset
wait 100 ms
release FrozenReset
```

At the expander level:

- assertion changes P0_0 direction from input to output; its latch was
  already set low;
- release changes P0_0 direction back to input/high-impedance; and
- `FrozenComm=true` drives the already-output P0_1 low.

The initial `ConfigHardware()` already leaves Frozen communications enabled
and reset released. The later calls explicitly pulse reset and reassert the
communications state.

The Capybara background worker also checks Frank's
`/var/volatile/tmp/frozen.heartbeat` every 60 seconds. An unchanged heartbeat
causes another `RebootFrozen()` pulse. This reinforces that Capybara, not
Frank, owns the physical reset.

## Corrected Frozen-Only Write Boundary

No write is yet designed or authorized. The exact map does establish its
future maximum scope. It also sharpens the likely cause:

- P0_0 reset is input/high-Z in both PCAL power-on state and vendor steady
  state;
- P0_1 communications is input/high-Z at power-on but output-low in vendor
  steady state; and
- therefore the likely missing operation is P0_1 communications enable, not
  release from a continuously asserted reset.

The STM32F030xC data sheet independently specifies a weak internal pull-up on
NRST (`25–55 kΩ`, typical `40 kΩ`). Together with the exact vendor use of
input/high-Z as the release state, this makes reset release well supported
without an Input Port read.

Primary source:

```text
https://www.st.com/resource/en/datasheet/stm32f030c8.pdf
```

If C-0 confirms PCAL power-on defaults, a first Frozen-only
communications-enable operation can be smaller than the full vendor
initialization:

- a Frozen-only operation needs only Output Port 0 and Configuration Port 0;
- it need not touch Output Port 1 or Configuration Port 1;
- it must preserve every unrelated bit through read-modify-write;
- it must clear only P0_1 in Output Port 0 first;
- it must then clear only P0_1 in Configuration Port 0, making it output-low;
- it must leave P0_0 direction as input/high-Z;
- it must not expose arbitrary bus, address, register, value, duration, or
  retry inputs.

No reset pulse belongs in that first enable. Passive UART listening comes
next. A 100 ms P0_0 reset pulse remains a later, separately designed
discriminator if communications enable alone produces silence; the retained
stock evidence predicts a fresh `BL:` banner after such a pulse.

This boundary remains design evidence only. Current register state must be
observed before any write packet is proposed.

## Why C-0 Reads Only Four Bytes

The first live stage is named C-0 and is observation-only at the GPIO-state
level. Its source is:

```text
scripts/read_pod3_pcal6416a_state_once.py
scripts/check_pod3_pcal6416a_state_read.py
tests/test_read_pod3_pcal6416a_state_once.py
```

The live helper is fixed to:

- `/dev/i2c-1`;
- character-device identity `89:1`;
- the reviewed i.MX adapter path for bus 1;
- address `0x20`;
- Output Port pair selector `0x02`; and
- Configuration Port pair selector `0x06`.

Exact review pins:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py
```

It accepts no arguments and emits exactly four bytes, in this order:

```text
Output Port 0
Output Port 1
Configuration Port 0
Configuration Port 1
```

It deliberately does not read Input Port 0/1. PCAL input-register reads can
clear interrupt state; those bytes are unnecessary for deciding reset,
communications, latch, and direction state.

An I2C register read is not literally bus-write-free. Each of the two
combined transactions sends a one-byte register selector before reading the
two-byte pair. This changes the chip's internal register pointer, but sends
no output/configuration data. Linux does not make `O_RDONLY` a sufficient
barrier for I2C ioctls. The actual boundary is:

- one fixed ioctl call site;
- exactly two messages per transaction;
- the write message is exactly one selector byte;
- allowed selectors are only `0x02` and `0x06`;
- the second message is exactly a two-byte read;
- no generic I2C/SMBus API, register builder, data input, subprocess, or
  retry; and
- no raw result release until descriptor close.

The helper additionally requires:

- exact slot-A root;
- exact Capybara and Frank masks;
- neither vendor executable running;
- no other `/dev/i2c-1` owner before or during the reads;
- exact device/sysfs identity; and
- result capture on the laptop rather than Pod persistent storage.

The exact controller sysfs pin is a fail-closed preflight assertion. If it
does not match the live target, execution stops before opening the I2C
device; it is not permission to weaken the pin at run time.

## C-0 Interpretation

Two complete reference states are known:

| Four bytes | Interpretation |
|---|---|
| `ff ff ff ff` | predicted current state: PCAL power-on latches and all-input directions; reset released, communications disabled |
| `fc 3f fd 31` | exact vendor `ConfigHardware()` state |

The leading C-0 prediction is therefore `ff ff ff ff`. It is falsifiable:
another result is still a mechanically valid capture, but the missing-P0_1
causal account must then be reconsidered rather than treated as confirmed.

Other values remain admissible observations. The raw four bytes must be
preserved and interpreted bit by bit. In particular:

- P0_0 config input means Frozen reset is released/high-impedance;
- P0_0 output with low latch means reset is asserted;
- P0_1 output with low latch means Frozen communications are enabled; and
- P0_1 input or output-high does not match the vendor enabled state.

### Why Input Port 0 Remains Excluded

Independent review offered Input Port 0 as an optional way to observe the
actual level on high-impedance P0_0. C-0 remains unchanged:

- STM32 NRST has an internal weak pull-up;
- vendor code deliberately releases reset through high-impedance;
- Output and Configuration pairs fully determine the expander control
  posture that C-0 is intended to test; and
- reading a PCAL Input Port can clear interrupt state.

If the four-byte result is unexpected or a later reset-specific question
requires actual pin level, Input Port 0 can receive its own explicit
side-effect analysis and authorization. It is not silently added after the
source PASS.

## Offline Validation

At this checkpoint:

```text
12/12 C-0 host-only tests pass
Python byte-compilation passes
no live I2C transaction occurred
```

The test suite verifies the 64-bit UAPI layout, two-message transaction
shape, exact selectors, selector rejection before ioctl, no retry after an
incomplete result, output only after close, ownership accounting, fixed
metadata, result hashes, and both known-state interpretations.

## Review And Authorization Gate

C-0 is not authorized by creating its source.

Before execution:

1. independently review the exact helper, checker, test, and this note;
2. confirm target Python imports needed modules without opening I2C;
3. confirm the Pod remains near 5 W, stable, dry, and non-actuating;
4. obtain a fresh, single-run owner authorization; and
5. run exactly once, preserving raw and metadata output laptop-side.

A mechanically failed or ambiguous C-0 run is not automatically retried.
No I2C state write, reset pulse, UART retry, service start, power cycle, Ping,
`JumpToFirmware`, or actuator action follows C-0 without another design,
review, physical gate, and authorization.

## Independent Review Questions

1. Do the exact vendor output/config bytes and per-pin map follow from the
   decompiled operations without an arithmetic or active-level error?
2. Does the main call path conclusively show output-before-direction,
   Frozen reset pulse, and separate communications enable?
3. Are the ARM64 `i2c_msg` and `i2c_rdwr_ioctl_data` layouts exact for the
   target Linux UAPI?
4. Can any production path transmit more than one selector byte, select a
   register other than `0x02` or `0x06`, change address/bus, or write
   register data?
5. Are Output and Configuration pair reads free of the Input-register
   interrupt-clear side effect?
6. Is the distinction between an I2C pointer write and a register-state write
   accurate and sufficiently prominent?
7. Do exact device, root, mask, forbidden-process, owner, close, and
   laptop-side result gates fail before or conservatively after a transaction?
8. Is any target import, sysfs identity, or kernel-ABI prerequisite still
   unverified offline and blocking before a live run?
9. Is any additional correction required before C-0 can receive a separate
   owner authorization?

Independent review answered all nine without a blocking defect. The
disposition is preserved in
`notes/claude-review-72395a5-c0-disposition-20260728.md`.
