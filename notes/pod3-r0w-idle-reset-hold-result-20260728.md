# Pod 3 R0-W Idle Reset-Hold Result — 2026-07-28

## Disposition

**COMPLETE — INDEPENDENT RESULT REVIEW PASSED. MECHANICAL, IN-BAND HALT,
KERNEL-COUNTER, AND PHYSICAL ACCEPTANCE PASSED. FROZEN REMAINS HELD IN
RESET.**

Exactly one separately authorized R-0 invocation completed, followed
immediately by the mandatory unchanged 180-second A-0 receive-only capture.
No R-1 release, Ping, firmware transition, prime, target, pump, TEC, service
start, or Pod power action followed.

The R0-W authorization is consumed. This result authorizes no later step.

## Physical Envelope And Result

Immediately before R0-W, the owner reported:

- approximately `7 W`;
- the same PSU/control-board LED state;
- low bottom fan on and rear fan off;
- no pump sound or water movement;
- no leak, heat, smell, clicking, or other abnormality;
- hydraulics connected and the loop still unprimed; and
- the same continuously attended session with smart-plug cutoff available.

Immediately after reset and at the end of the three-minute capture:

- wall draw was approximately `6 W`;
- PSU LED remained on;
- one of four control-board LEDs remained on, green;
- the low bottom fan stopped;
- the rear fan remained off;
- no pump or water movement occurred; and
- there was no leak, heat, smell, clicking, sound, or other abnormality.

Fan outcome classification:

```text
stops
```

This is a healthy and informative result. It establishes the observed
idle-reset behavior of this bottom-fan output on this Pod. It does not
generalize to a pump, TEC bridge, valve, or latching load. The unchanged
one-green-LED state is retained as a non-gating physical observation.

## Exact Source And Preflight

Execution used clean synchronized commit:

```text
7335a2d1e002f618225089a55aae1d2a42c26b28
```

The repository manifest verified. Exact unchanged pins:

```text
41a07294ccb2114ff09a77d94b7843ba6a469d42db118007d3f78e3a65c4a7dd
  scripts/hold_pod3_frozen_reset_once.py
e804142609f2b1dcf85993e85a9ac96d14d768fcdac4f823d390b029d09e1cd2
  scripts/check_pod3_frozen_reset_hold.py
1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py
f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py
9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py
```

Strict saved-host-key SSH and passwordless root passed. Immediately before
R-0, the same Linux boot remained active and the Frozen UART counter was
exactly `tx:28 rx:14479`, matching R0-P's final value. No intervening UART
byte or unaccounted owner appeared.

## One Exact Reset-Hold Operation

The R-0 helper and laptop checker both exited `0`. Exact observed states:

```text
pre:          fd 7f fd 77
latch-only:   fc 7f fd 77
held reset:   fc 7f fc 77
```

The helper performed exactly the reviewed two register-data writes:

```text
[0x02, 0xfc]
[0x06, 0xfc]
```

The first parked P0_0's latch low while reset remained high-impedance. The
second made only P0_0 output-low, asserting and holding reset. P0_1
communications remained enabled, and Port 1 was unchanged.

Mechanical metadata included:

```text
R0_STATUS=success
R0_FIXED_WRITE_PAYLOADS=02fc,06fc
R0_DATA_WRITE_TRANSACTIONS=2
R0_DATA_WRITE_TOTAL_BYTES=4
R0_REGISTER_DATA_WRITE_BYTES=2
R0_PORT1_REGISTER_DATA_WRITE_BYTES=0
R0_UNEXPECTED_OWNER_OBSERVED=no
R0_KERNEL_DRIVER_BOUND=no
R0_RESET_FINAL=output-low-held
R0_COMM_FINAL=output-low-enabled
```

Raw 12-byte evidence SHA-256:

```text
2938740cd7268a020d64453b428f435d958f33c36f0d51cf11441573fd9c027f
```

## Immediate And Three-Minute In-Band Halt Evidence

The independent kernel counter was captured before R-0, immediately after
R-0 and before A-0, and after A-0:

```text
before R-0:            tx:28 rx:14479
post R-0 / pre A-0:    tx:28 rx:14479
after 180-second A-0:  tx:28 rx:14479
```

No byte arrived in the short reset-to-capture boundary and no byte arrived
during the full capture. No framing, parity, break, or overrun field
appeared in any snapshot.

The fixed A-0 helper and checker both exited `0`:

```text
A0_STATUS=success
A0_STOP_REASON=timeout
A0_DURATION_REQUESTED_SECONDS=180
A0_ELAPSED_MS=180052
A0_BYTES=0
A0_SHA256=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
A0_DURING_OWNER_CHECKS=716
A0_UNEXPECTED_OWNER_OBSERVED=no
A0_UART_OPEN_MODE=O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC
A0_UART_TRANSMIT_PATH=absent
A0_TERMIOS_RESTORED=yes
A0_ACCEPTANCE_STATUS=mechanical-pass
A0_PROTOCOL_OUTCOME=negative-no-bytes
A0_VALID_FRAME_COUNT=0
```

R0-P immediately beforehand had produced `5,970` bytes and 169 valid
frames with the same deterministic opcode histogram seen in original A-0.
The complete immediate-plus-three-minute silence after exact reset assertion
therefore establishes that Frozen halted, rather than merely that an
arbitrary GPIO changed.

## Boot Continuity

Linux boot ID remained:

```text
f88f4d62-8431-4563-bb1e-44d830a4baf6
```

Uptime advanced monotonically:

```text
before R-0:           56894.67
post R-0 / pre A-0:   56895.82
after A-0:            57076.89
```

Linux remained running and owner SSH remained available while only Frozen
was halted.

The full snapshots also show Sensor UART `ttymxc0` at `tx:0 rx:0`
throughout. Sensor was untouched. This is whole-device scope evidence that
the live protocol work remained confined to Frozen.

## Current Held State

Frozen is intentionally still held in reset:

```text
PCAL state: fc 7f fc 77
```

There is no time pressure in this state. Do not automatically execute R-1.
Independent result review passed with no blocking correction; see
`notes/claude-review-24bc8fc-r0w-disposition-20260728.md`. R-1 still
requires a fresh physical report and a separate explicit authorization.
R-1 will release Frozen into bootloader, not application firmware; later
Ping and firmware transition remain separate gates.

## Protected Evidence

The complete result is in:

```text
/run/user/1000/pod3-r0w-live.mqL0KJ2M
```

The directory is mode `0700`; all 33 evidence files are mode `0600`.
`evidence-hashes.txt` covers the other 32 files and verifies with zero
failures. Raw/evidence material remains outside Git because it may contain
device identity. The complete tree now has byte-identical,
permission-preserving second-device custody on `POD3BACKUP`; see
`notes/pod3-r0p-r0w-second-copy-result-20260728.md`.

## Independent Review Questions

1. Do the exact three PCAL states and fixed write metadata establish the
   reviewed reset assertion with only P0_0 changed?
2. Does unchanged `tx:28 rx:14479` immediately after reset and after the
   full 180-second capture conclusively establish the in-band MCU halt?
3. Does the zero-byte checker result satisfy the precommitted R0-W
   interpretation without a boundary-fragment ambiguity?
4. Is the stopped bottom fan correctly treated as positive evidence for
   that output only, without generalizing to pump or TEC behavior?
5. Are the unchanged LED and `6 W` result correctly non-gating?
6. Is any blocking correction required before evidence custody and a later
   separately authorized R-1 release?

Nothing in this result authorizes R-1, another R-0/A-0 run, Ping, firmware
transition, prime, pump, target, TEC, service start, power change, or Home
Assistant control.
