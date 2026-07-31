# Pod 3 C-0 PCAL6416A State-Read Result — 2026-07-28

## Disposition

**MECHANICAL PASS. LIVE REGISTER STATE OBSERVED. NO FOLLOW-ON ACTION
AUTHORIZED.**

One separately authorized C-0 run completed against the isolated normal-boot
Pod. It read the fixed Output and Configuration register pairs from the
PCAL6416A at `/dev/i2c-1`, address `0x20`.

The four returned bytes were:

```text
ff 7f ff 77
```

This is not the all-power-on-default prediction `ff ff ff ff`, and it is not
the complete vendor `ConfigHardware()` state `fc 3f fd 31`. The load-bearing
Port-0 result is nevertheless exact:

- P0_0, Frozen reset, is input/high-impedance and therefore released;
- P0_1, Frozen communications enable, is input/high-impedance and is not
  driven active-low; and
- both Port-0 output latches remain high.

This directly confirms that the vendor communications-enable state was
missing during B-0, B-1, and B-2. It strongly supports the disabled
communications path as the common cause of the three silent UART
observations. It does not yet prove that enabling P0_1 will produce UART
traffic.

## Physical And Authorization Gate

Immediately before authorization, the owner reported:

- approximately `5 W`;
- steady green PSU LED;
- all four observed control-board LEDs on;
- no sound or other abnormal physical condition;
- hydraulics disconnected and reservoir removed; and
- external debug fixture disconnected.

The owner then authorized exactly one C-0 run. The authorization was consumed
by the two completed I2C transactions. No retry, I2C state write, reset pulse,
UART action, service start, power cycle, firmware transition, or actuator
action followed.

Immediately after the result was accepted, the owner reported the same
physical state:

- approximately `5 W`;
- steady green PSU LED;
- all four observed control-board LEDs on;
- no sound; and
- no physical abnormality.

The fixed register read therefore produced no observable power, LED, sound,
hydraulic, or thermal change.

## Source And Target Preflight

Execution used clean, synchronized commit:

```text
8fb2b2c9988707e22440cb3c84cfdc004df67793
```

Reviewed source pins:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py
```

Before opening the I2C device:

- SSH used the previously pinned Pod host-key set and the installed owner
  key;
- the live root was exactly `/dev/mmcblk2p1`;
- `capybara.service` and `frank.service` were exactly masked;
- neither `Eight.Capybara` nor `frankenfirmware` was running;
- `/dev/i2c-1` was the direct character device `89:1`;
- its sysfs path and adapter name matched the reviewed
  `30a30000.i2c` identity; and
- the target import/argument-rejection probe exited `64`, emitted no stdout,
  and reported only the expected rejection.

Those preflights did not open `/dev/i2c-1`.

## Mechanical Record

The live helper and laptop checker both exited `0`.

```text
C0_STATUS=success
C0_ATTEMPTED_TRANSACTIONS=2
C0_COMPLETED_TRANSACTIONS=2
C0_MASTER_WRITE_MESSAGES=2
C0_MASTER_WRITE_BYTES=2
C0_REGISTER_DATA_WRITE_BYTES=0
C0_READ_MESSAGES=2
C0_READ_BYTES=4
C0_INPUT_REGISTERS_READ=no
C0_OWNER_CHECKS=5
C0_UNEXPECTED_OWNER_OBSERVED=no
C0_DESCRIPTOR_ACCESS=O_RDONLY
```

The two master-write bytes were only the fixed register selectors `0x02` and
`0x06`. Each selector was followed by one fixed two-byte read in a combined
I2C transaction. No register-data byte was sent.

Result hashes:

```text
raw:
e66ebecf50f73af0c3c54762e1eb6824f4eeebd8d981b7a9901f78b3d663de7a

Output pair ff 7f:
8f96c15501bef61baf5bd943201979595736b66b6a7e3b35c353729ab8d9a561

Configuration pair ff 77:
92ace8800b621ec220da524ca68893e99558abc88f63a3079f50ed497c9706d6
```

The four-byte raw result was released to the laptop only after descriptor
cleanup. No result file was created on the Pod by the helper.

## Bit-Level Interpretation

| Register | Value | Meaning |
|---|---:|---|
| Output Port 0 | `0xff` | every Port-0 output latch high |
| Output Port 1 | `0x7f` | P1_7 latch low; all other Port-1 latches high |
| Configuration Port 0 | `0xff` | every Port-0 pin input/high-impedance |
| Configuration Port 1 | `0x77` | P1_3 and P1_7 outputs; all other Port-1 pins inputs |

Relevant pin states:

| Pin | Recovered function | Observed state |
|---|---|---|
| P0_0 | Frozen reset | input/high-impedance; released |
| P0_1 | Frozen communications, active low | input/high-impedance; disabled |
| P1_3 | RGB LED enable, active high | output-high; enabled |
| P1_7 | green debug LED, active low | output-low; enabled |

The two non-default Port-1 outputs are known LED controls, not pump, TEC,
valve, solenoid, or fan controls. They are also consistent with the owner's
observation that board LEDs were illuminated. C-0 does not establish which
earlier boot component configured those two LED pins, and no source is
inferred here.

## Consequence For The Next Design

C-0 is complete and must not be repeated automatically.

If a C-1 design is pursued, the evidence supports a smaller operation than
full vendor initialization:

- preserve all unrelated bits through read-modify-write;
- change only P0_1;
- program its output latch low before changing its direction to output;
- leave P0_0 reset high-impedance;
- do not touch either Port-1 register; and
- verify the exact result before any later passive UART observation.

That is only a design boundary. No C-1 helper, I2C state write, passive UART
retry, Ping, reset pulse, or firmware transition is authorized by this
result. The current no-hydraulics state continues to prohibit every actuator
command.

## Evidence Custody

The complete transient evidence directory is:

```text
/run/user/1000/pod3-c0-live.vefrUdJ1
```

It is mode `0700`; its files are mode `0600`. This note preserves the
durable, sanitized mechanical record. The transient directory remains
live-session state and contains no private key or Wi-Fi secret.
