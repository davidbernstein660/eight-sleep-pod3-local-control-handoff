# Pod 3 Cold-Boot C-0 State Result — 2026-07-28

## Disposition

**PASS.** One reviewed C-0 observation-only run returned the exact documented
post-U-Boot cold state:

```text
ff 7f ff 77
```

No configuration data, UART byte, firmware-transition packet, or actuator
command was sent.

## Physical And Boot Context

Before this boot the Pod had been hard-powered off only after SSH had been
unreachable for approximately 57 minutes while wall draw remained near
5 W. The next normal boot:

- used no factory-reset button;
- recovered the active-slot ext4 journal successfully;
- mounted `/dev/mmcblk2p1` as the active root;
- retained the Frank, DAC, Capybara, Defibrillator, update, Bluetooth, and
  persistent-manager masks;
- had no matching vendor thermal process running; and
- failed only the non-functional `psplash-start.service`.

Wi-Fi power saving was observed enabled and was disabled with
`iw dev wlan0 set power_save off` for this boot only. Readback was exactly
`Power save: off`; no persistent network file was changed.

Immediately before C-0 the owner reported approximately 5 W, all expected
control-board LEDs on, and no pump, fan, water movement, leak, heat, smell,
or clicking. Immediately afterward the report was approximately 6 W, LEDs
green, no sound, and no leak.

## Reviewed Source Pins

Execution used clean synchronized commit:

```text
d58cc02d1acf704bf35b0f55ad0b9f40da4856c5
```

Exact reviewed sources:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py
```

All 12 focused tests and the full handoff manifest passed before the run.

## Preflight-Wrapper Stop

The first laptop wrapper invocation stopped after the deliberate
argument-rejection probe. The helper correctly exited `64`, produced no
stdout, and emitted:

```text
C0_STATUS=failed
C0_ERROR=production helper accepts no arguments
```

The wrapper incorrectly required a later-path
`C0_TRANSACTION_OUTCOME=no-device-open` field that the helper does not emit
from this early argument rejection. No `c0.raw` or `c0.meta` file existed,
and `main()` returned before `_read_fixed_state()`, so `/dev/i2c-1` had not
been opened and the live authorization remained unconsumed.

The wrapper expectation alone was corrected. A fresh preflight passed, and
then exactly one authorized C-0 hardware read was performed. There was no
automatic hardware retry.

## Mechanical Result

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
C0_OWNER_CHECKS=5
C0_UNEXPECTED_OWNER_OBSERVED=no
C0_DESCRIPTOR_ACCESS=O_RDONLY
C0_ACCEPTANCE=pass
```

The only two master-write bytes were the fixed read selectors `0x02` and
`0x06`. No output/configuration register data was written.

Raw result:

```text
ff 7f ff 77
```

Raw SHA-256:

```text
e66ebecf50f73af0c3c54762e1eb6824f4eeebd8d981b7a9901f78b3d663de7a
```

The boot ID remained:

```text
f88f4d62-8431-4563-bb1e-44d830a4baf6
```

## Interpretation

| Register | Value | Interpretation |
|---|---:|---|
| Output Port 0 | `0xff` | reset and communications latches high |
| Output Port 1 | `0x7f` | documented U-Boot LED latch state |
| Configuration Port 0 | `0xff` | reset and communications pins are inputs/high-impedance |
| Configuration Port 1 | `0x77` | documented U-Boot LED direction state |

Therefore:

- P0_0 Frozen reset is released/high-impedance;
- P0_1 Frozen communications is disabled/high-impedance; and
- the prior C-1 communications enable did revert across full power loss.

`C0_MATCHES_PCAL_POWER_ON_DEFAULTS=no` is expected because U-Boot configures
the two known Port-1 LED outputs. It is not a failure of the cold-state
prediction.

## Boundary And Next Gate

C-0 changed no control state. C-1 remains a separate authorization. The
explicit operator fan hold remains before T-1c firmware transition, and the
explicit operator pump hold remains before the first bounded prime.

