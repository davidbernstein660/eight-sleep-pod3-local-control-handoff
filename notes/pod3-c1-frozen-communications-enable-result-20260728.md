# Pod 3 C-1 Frozen Communications Enable Result — 2026-07-28

## Disposition

**COMPLETE — MECHANICAL AND PHYSICAL PASS. P0_1 COMMUNICATIONS ENABLED.
NO FOLLOW-ON ACTION AUTHORIZED.**

Exactly one separately authorized C-1 invocation completed against the
normal-boot Pod. The fixed state sequence was:

```text
preimage:    ff 7f ff 77
latch-only:  fd 7f ff 77
final:       fd 7f fd 77
```

This establishes that:

- the exact C-0 preimage was present before either data write;
- only the P0_1 output latch changed in the first write;
- P0_0 reset and P0_1 communications remained inputs after that first write;
- only P0_1 changed to output-low in the second write;
- P0_0 reset remained input/high-impedance with its latch high;
- both Port-1 registers remained byte-identical; and
- the fixed active-low Frozen communications gate is now enabled.

The live helper and independent laptop-side checker both exited `0`.

## Authorization And Physical Gate

Immediately before execution, the owner reported:

- approximately `5 W`;
- LEDs in their accepted normal state;
- no sound;
- no abnormal physical condition; and
- hydraulics disconnected.

The independently reviewed source at exact commit `9af6bf8` had no source
drift. The documentation-only successor commit was clean and synchronized.
The owner stated that, if no further Claude review was needed, execution
should proceed. Because the exact source had already received an independent
PASS with no blocking correction, that statement authorized exactly one C-1
run.

The authorization was consumed by the single helper invocation. No retry,
UART open, passive capture, Ping, reset pulse, service start, power cycle,
firmware transition, or actuator action followed.

Immediately after execution, the owner reported:

- approximately `5 W`;
- LEDs remained in their accepted normal state;
- no sound; and
- no abnormal physical condition.

The two fixed I2C writes therefore produced no observable power, LED, sound,
hydraulic, or thermal change. The physical and mechanical gates are closed.

## Exact Source And Preflight

Execution began from clean, synchronized commit:

```text
4df11444633031fc136af97e036924a53e9a470e
```

The exact reviewed source pins were unchanged:

```text
8b865f44f86908d0b90afd968e2f425d9f3d1013a4c303434fc4bd3719d60677
  scripts/enable_pod3_frozen_comm_once.py

6398aab4df3f0d48416ca56925b50c4bee170e1d6743d9f75c9fe4742b024e7e
  scripts/check_pod3_frozen_comm_enable.py

e23b5b20fbb1db38091235e002fc67c35ee64c8868ebee0e4117b43b729040ee
  tests/test_enable_pod3_frozen_comm_once.py
```

Before the authorized helper invocation:

- strict SSH used the previously pinned Pod host-key set;
- the agent contained exactly one owner identity;
- key-only SSH succeeded;
- passwordless `sudo` succeeded; and
- the exact Frozen driver-counter line was captured without opening its
  UART.

The helper itself then revalidated the exact slot-A root, exact Capybara and
Frank masks, absence of either vendor hardware process, direct `/dev/i2c-1`
character-device and sysfs identity, absence of a kernel device or
pca953x-family gpiochip at address `0x20`, and exclusive I2C ownership.

The exact source was streamed to:

```text
sudo -n /usr/bin/python3 -B -
```

It was not installed on the Pod and created no Pod-side result file.

## Mechanical Record

The helper reported:

```text
C1_STATUS=success
C1_DESCRIPTOR_ACCESS=O_RDWR
C1_READ_SELECTORS=0x02,0x06
C1_FIXED_WRITE_PAYLOADS=02fd,06fd
C1_READ_TRANSACTIONS=6
C1_READ_SELECTOR_WRITE_MESSAGES=6
C1_READ_SELECTOR_WRITE_BYTES=6
C1_READ_MESSAGES=6
C1_READ_BYTES=12
C1_DATA_WRITE_TRANSACTIONS=2
C1_DATA_WRITE_MESSAGES=2
C1_DATA_WRITE_TOTAL_BYTES=4
C1_REGISTER_DATA_WRITE_BYTES=2
C1_PORT1_REGISTER_DATA_WRITE_BYTES=0
C1_TOTAL_I2C_TRANSACTIONS=8
C1_OWNER_CHECKS=11
C1_BINDING_CHECKS=11
C1_UNEXPECTED_OWNER_OBSERVED=no
C1_KERNEL_DRIVER_BOUND=no
C1_RESET_DIRECTION_CHANGED=no
C1_RESET_LATCH_FINAL=high
C1_COMM_FINAL=output-low-enabled
```

Each data-write transaction was exactly two bytes:

```text
02 fd
06 fd
```

The first byte in each transaction was a Port-0 selector and the second was
the single register-data byte. No Port-1 register-data byte was expressible
or sent.

The twelve raw evidence bytes were:

```text
ff7fff77fd7fff77fd7ffd77
```

Their SHA-256 was:

```text
811f344612e82334498988cd90fcdf4f0022e0adb98dcd332b1fd8d916404c67
```

The exact laptop-side checker returned:

```text
C1_ACCEPTANCE=pass
C1_COMM_ENABLED=yes
C1_FINAL_STATE=fd7ffd77
C1_LATCH_STATE=fd7fff77
C1_ONLY_P0_1_CHANGED=yes
C1_PORT1_UNCHANGED=yes
C1_PRE_STATE=ff7fff77
C1_RESET_SAFE=yes
```

## Frozen UART Counter Observation

The read-only Frozen driver line was identical before and after C-1:

```text
before: 2: uart:IMX mmio:0x30880000 irq:32 tx:10 rx:0 DSR|CD
after:  2: uart:IMX mmio:0x30880000 irq:32 tx:10 rx:0 DSR|CD
```

No `fe`, `pe`, `brk`, or `oe` field appeared. There was no counted RX edge or
error transient while the I2C communications gate changed.

This exact outcome was pre-committed as **uninformative**, not a failure.
The UART remained closed, and a closed port need not count a buffer-enable
transient. The unchanged line neither proves nor disproves that the
electrical communications path is now carrying a valid idle signal.

## Bounded Conclusion

C-1 establishes the intended PCAL6416A control state and nothing beyond it:

- Frozen communications P0_1 is driven active-low;
- Frozen reset P0_0 remains safely released;
- unrelated Port-0 and every Port-1 bit remain unchanged; and
- the reviewed helper completed every cleanup, ownership, binding, and
  evidence gate.

C-1 does **not** establish:

- that the Frozen MCU will emit unsolicited bytes;
- that MCU-to-SoC UART traffic is functional end to end;
- that a later Ping will receive a Pong;
- whether Frozen is in bootloader or application mode; or
- permission to transition firmware or actuate any hardware.

The communications-enable state is volatile. A full Pod power removal and
ordinary boot is the documented revert to `ff 7f ff 77`; no such revert was
performed or requested.

## Independent Result Review

Independent review reproduced the complete state chain and accepted the
mechanical interpretation with no blocking correction. It specifically
accepted the zero Port-1 register-data byte invariant, the four total
data-write transaction bytes, and the pre-committed treatment of unchanged
UART counters as uninformative.

See:

```text
notes/claude-review-eaef9b1-c1-result-disposition-20260728.md
notes/post-c1-communications-enabled-decision-tree-20260728.md
```

That review authorizes no follow-on operation.

## Hard Stop

C-1 is complete and must not be retried automatically.

A later passive UART listen and a later literal Ping remain separate,
independently authorized stages. Passive silence is already pre-committed as
uninformative. Do not start Capybara or Frank, pulse reset, power-cycle as an
experiment, send Ping, issue `JumpToFirmware`, or send any actuator-family
command under this result.

Hydraulics remain disconnected. Pump, TEC, prime, solenoid, valve,
target-temperature, and every other hydraulic or thermal command remain
prohibited.

## Evidence Custody

The complete transient evidence directory is:

```text
/run/user/1000/pod3-c1-live.O2Balse9
```

It is mode `0700`; its files are mode `0600`. It contains the strict
host-key match, preflight results, exact source hashes, before/after driver
lines, raw result, metadata, checker output, and invocation timestamps. It
contains no private key or Wi-Fi secret.

Sanitized evidence hashes:

```text
811f344612e82334498988cd90fcdf4f0022e0adb98dcd332b1fd8d916404c67  c1.raw
3e521692899b2813a20faaea13925db7a784d8d9f9648662cbd09fca45820cf2  c1.meta
cb97dbef1c7c09a9de84e4d9e562ab1dd0c71848711c77a519fda70e7e7ec8dc  c1.acceptance
d7e90ce5262762382551b028fce9955f7cc19c8df512768fae421d364fd61793  frozen-counter-before.txt
d7e90ce5262762382551b028fce9955f7cc19c8df512768fae421d364fd61793  frozen-counter-after.txt
```
