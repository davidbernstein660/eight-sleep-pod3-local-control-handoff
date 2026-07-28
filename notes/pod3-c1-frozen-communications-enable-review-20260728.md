# Pod 3 C-1 Frozen Communications Enable Review — 2026-07-28

## Status

**INDEPENDENT SOURCE REVIEW PASS AT COMMIT `9af6bf8`; LIVE C-1 LATER
COMPLETED. THIS REVIEW ITSELF AUTHORIZED NOTHING.**

Independent review reproduced the state arithmetic, verified both literal
write constructors and every gate, ran the focused tests, and found no
blocking correction. The reviewer explicitly authorized nothing; a fresh
physical report and separate owner authorization remain mandatory.

Those later gates were satisfied and one live C-1 invocation completed
mechanically and physically. See
`notes/pod3-c1-frozen-communications-enable-result-20260728.md`. The
source-review boundary and all later-stage prohibitions remain unchanged.

C-0 completed mechanically and returned:

```text
Output Port 0/1:         ff 7f
Configuration Port 0/1: ff 77
```

This directly shows:

- P0_0 Frozen reset is input/high-impedance and released;
- P0_1 active-low Frozen communications is input/high-impedance and
  disabled;
- the P0_0 and P0_1 output latches are both high; and
- P1_3 RGB enable is output-high while P1_7 green debug LED is output-low.

C-1 is a fixed proposal to change only P0_1 from input/high-impedance to
output-low. It does not pulse reset, touch Port 1, access a UART, start a
service, transition firmware, or command an actuator.

## Port-1 Attribution Is Closed

Read-only live inspection after C-0 found the exact source of the non-default
Port-1 state in the saved U-Boot environment:

```text
led_breath_white=
  i2c mw 0x20 0x03 0x7F 1;
  i2c mw 0x20 0x07 0x77 1;
  ... RGB-controller writes ...

reset_i2c_inputs=
  i2c mw 0x20 0x06 0xff 1;
```

Those commands explain the observed `ff 7f ff 77` byte for byte:

- U-Boot writes Output Port 1 `0x7f`;
- U-Boot writes Configuration Port 1 `0x77`;
- U-Boot restores Configuration Port 0 to all-inputs `0xff`; and
- Output Port 0 retains its power-on latch value `0xff`.

The earlier decision not to infer the Port-1 writer from C-0 alone was
correct. It is now attributed by exact live environment content rather than
LED placement or timing.

## Kernel Ownership Gate

A separate read-only live check established:

- `/sys/bus/i2c/devices/1-0020` is absent;
- no `*-0020` link exists under any kernel I2C driver;
- the only registered gpiochips are the five native i.MX
  `gpio-mxc` controllers;
- no `pca953x`/`pcal6416` gpiochip or module is registered;
- the four legacy exported GPIOs `38`, `39`, `42`, and `52` all resolve to
  the native `30210000.gpio` SoC bank;
- neither Capybara nor Frank has a boot journal entry; and
- both services remain masked and inactive.

Therefore there is no Linux gpiochip shadow state that can later overwrite a
direct `i2c-dev` change. The C-1 runtime makes this a fail-closed live gate:
`1-0020` must remain uninstantiated and no pca953x-family gpiochip label may
appear before or during the transaction sequence.

## Exact Source Pins

```text
8b865f44f86908d0b90afd968e2f425d9f3d1013a4c303434fc4bd3719d60677
  scripts/enable_pod3_frozen_comm_once.py

6398aab4df3f0d48416ca56925b50c4bee170e1d6743d9f75c9fe4742b024e7e
  scripts/check_pod3_frozen_comm_enable.py

e23b5b20fbb1db38091235e002fc67c35ee64c8868ebee0e4117b43b729040ee
  tests/test_enable_pod3_frozen_comm_once.py
```

Production execution accepts no arguments. The helper pins:

- exact root `/dev/mmcblk2p1`;
- exact `/dev/i2c-1` character device `89:1`;
- exact `30a30000.i2c` sysfs identity;
- address `0x20`;
- exact Capybara and Frank masks;
- absence of both vendor hardware processes;
- absence of any other `/dev/i2c-1` owner;
- absence of a kernel device or gpiochip binding for the expander; and
- exact C-0/U-Boot preimage `ff 7f ff 77`.

## Why The Target Is `0xfd`, Not Vendor `0xfc`

Vendor `ConfigHardware()` writes Output Port 0 `0xfc`, which pre-arms both
P0_0 reset and P0_1 communications with low latches. A later direction change
can then assert reset.

C-1 deliberately does not copy that value. Its target is `0xfd`:

```text
bit 0, Frozen reset latch: high
bit 1, Frozen comm latch:  low
bits 2-7:                  high and unchanged
```

The final Configuration Port 0 value is also `0xfd`:

```text
bit 0, Frozen reset direction: input/high-impedance
bit 1, Frozen comm direction:  output
bits 2-7:                       inputs and unchanged
```

Thus P0_0 remains released in both dimensions: its direction stays input and
its latch stays high. Even an unrelated future direction mistake would drive
reset high rather than assert it low.

## Structural Port-1 Exclusion

PCAL6416A command-pointer auto-increment makes transaction length
load-bearing. A write beginning at `0x02` or `0x06` with two data bytes would
continue into the corresponding Port-1 register.

C-1 contains exactly two register-data write constructors:

```text
[0x02, 0xfd]
[0x06, 0xfd]
```

Each:

- constructs a literal `ctypes.c_uint8 * 2`;
- sets message length to literal `2`;
- accepts only the descriptor as a function argument;
- uses one I2C message;
- requires exactly one transferred message; and
- has no retry.

There is no generic write payload, caller value, caller selector, encoder,
hex parser, bytearray, SMBus API, `i2cset`, subprocess, or third byte.
Selectors `0x03` and `0x07` are not constructible write targets. The two
write transactions send four master-write bytes total: two selectors and
two register-data bytes. Port-1 register-data write bytes are exactly zero.

`O_RDWR` is not presented as a safety barrier. The descriptor is
write-capable by design. Safety rests on the two literal constructors,
preimage/readback gates, ownership and binding checks, and the absence of any
other write path.

## Fixed Transaction Sequence

| Step | Transaction | Required state after step |
|---:|---|---|
| 1 | selector `0x02`, read two bytes | collect Output `ff 7f` |
| 2 | selector `0x06`, read two bytes | require complete preimage `ff 7f ff 77` |
| 3 | write exactly `02 fd` | latch change only; all Port-0 pins still inputs |
| 4 | selector `0x02`, read two bytes | collect Output `fd 7f` |
| 5 | selector `0x06`, read two bytes | require intermediate `fd 7f ff 77` |
| 6 | write exactly `06 fd` | P0_1 becomes output-low |
| 7 | selector `0x02`, read two bytes | collect Output `fd 7f` |
| 8 | selector `0x06`, read two bytes | require final `fd 7f fd 77` |

The intermediate gate proves all of the following before direction changes:

- the P0_1 latch is low;
- the P0_0 reset latch remains high;
- every Port-0 direction remains input; and
- both Port-1 registers remain byte-identical.

The final gate proves only P0_1 changed across the complete operation.

## Failure And Evidence Behavior

The helper has no automatic retry and no rollback write.

- A preimage mismatch stops before either register-data write.
- A failed or incomplete first write is classified
  `last-fixed-data-write-outcome-unknown`; the direction write is not
  attempted.
- A successful latch write followed by a readback failure leaves only a
  dormant low P0_1 latch while P0_1 remains an input. Both Frozen pins are
  still high-impedance, so this intermediate state is electrically identical
  at the board pins to the C-0 preimage. The changed latch is internal and
  invisible until a direction bit changes.
- A failed or incomplete direction write is reported as ambiguous and is not
  retried.
- A final readback mismatch causes failure without another write.
- Any close, post-close ownership, or kernel-binding failure suppresses
  stdout.

On success, exactly twelve bytes are emitted only after descriptor close:

```text
preimage (4) | latch-only state (4) | final state (4)
```

The laptop checker independently requires:

```text
ff7fff77 | fd7fff77 | fd7ffd77
```

and verifies all snapshot hashes, transaction counts, binding/ownership
checks, unchanged Port 1, safe reset, and enabled communications.

### Volatile Revert

The PCAL6416A state is volatile. A **full Pod power removal and subsequent
ordinary boot** restores the exact C-0 state:

- PCAL power-on restores Output Port 0 to `0xff`;
- U-Boot writes Output Port 1 `0x7f`;
- U-Boot writes Configuration Port 1 `0x77`; and
- U-Boot's `reset_i2c_inputs` writes Configuration Port 0 `0xff`.

The resulting state is again `ff 7f ff 77`. A warm Linux reboot is not
claimed to reset the Port-0 output latch, so only full removal of expander
power is the documented revert. No revert is expected to be necessary:
communications enabled is the desired state, and the latch-only abort state
is electrically inert.

## Pre-Committed Interpretation And Later Gates

C-1 success means only that the physical communications gate reached the
vendor enabled state with the exact intended readback.

The Frozen MCU may have been running quietly behind that gate since power-on.
Its boot banner is therefore probably already gone. A separately authorized
passive UART listen after C-1 may return zero bytes even when C-1 worked
perfectly. That silence is pre-committed as **uninformative**, not a C-1
failure and not proof of a broken receive path.

Enabling a gated UART buffer or level shifter can itself create a brief edge
on the SoC RX line. The laptop-side procedure will capture the exact Frozen
line from `/proc/tty/driver/IMX-uart` immediately before and after C-1,
without opening the UART. A changed `rx`, framing, break, parity, or overrun
counter would be useful evidence that the physical path became live. No
counter change is equally compatible with success because a closed port may
not count the transient.

For the later passive capture, a lone byte or isolated UART error is
pre-committed as an enable transient, not Frozen protocol traffic. Only a
complete frame with valid structure and CRC can count as protocol evidence.
For the later Ping stage, only a valid Pong frame—expected `81 00 42` in
bootloader mode—can establish the end-to-end chain.

The staged causal test is:

1. **C-1:** enable only P0_1 and verify `fd 7f fd 77`.
2. **Passive listen:** read-only and separately authorized; useful if bytes
   appear, but silence proves nothing.
3. **Ping:** separately authorized replay of the already reviewed literal
   `7e 01 01 dc bd`; expected successful response is bootloader Pong
   `81 00 42`.

Each stage requires its own authorization. No stage is automatically chained
to the preceding one. A Pong after C-1 would close the masked-Capybara causal
chain end to end. It would not authorize `JumpToFirmware`.

The Pod remains open on a dry bench with hydraulics disconnected. This does
not block P0_1 communications enable, passive listening, or mode Ping, all of
which are non-actuating. It continues to prohibit `JumpToFirmware`, pump,
TEC, solenoid, valve, prime, and every thermal command until hydraulics are
restored and separately accepted.

## Validation

Current source-only validation:

```text
19/19 focused C-1 tests pass
98/98 complete Python tests pass
Python byte-compilation passes
diff whitespace checks pass
```

The exact helper was also streamed to the real target with an extra argument.
Target Python imported every dependency, returned the fixed exit `64`,
emitted no stdout, and stopped before platform validation or I2C open:

```text
C1_STATUS=failed
C1_ERROR=production helper accepts no arguments
```

No live C-1 data write, I2C open by this helper, UART open, Ping, reset pulse,
service start, power cycle, or actuation occurred during preparation.

## Review Questions

1. Does the exact U-Boot environment content explain C-0's
   `ff 7f ff 77` without inference?
2. Is absence of `1-0020`, a bound driver link, and any pca953x-family
   gpiochip sufficient to exclude a kernel shadow-state overwrite?
3. Are the only register-data writes structurally limited to literal
   two-byte payloads `02 fd` and `06 fd`?
4. Does literal length two prevent command-pointer auto-increment from
   carrying data into Port 1?
5. Is `0xfd` the correct fail-safe latch/config value, preserving both reset
   direction=input and reset latch=high?
6. Do the preimage, intermediate, and final states prove only P0_1 changed?
7. Can any failure path retry, roll back, or issue an additional data write?
8. Is ambiguous-write attribution conservative enough?
9. Can raw evidence reach stdout before close and post-close gates?
10. Are all UART, service, reset, firmware, and actuator paths absent?
11. Is passive silence after C-1 correctly pre-committed as uninformative?
12. Is any blocking correction required before a separate owner
    authorization could be requested?
