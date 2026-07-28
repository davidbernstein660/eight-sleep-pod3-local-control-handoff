# Pod 3 C-2 Passive Post-Enable Result — 2026-07-28

## Disposition

**COMPLETE — MECHANICAL AND PHYSICAL PASS. PROTOCOL OBSERVATION
`PASSIVE-SILENCE`. NO FOLLOW-ON ACTION AUTHORIZED.**

Exactly one separately authorized C-2 invocation listened to the Frozen UART
for 60 seconds after C-1 enabled the communications gate.

```text
elapsed:         60033 ms
received bytes:  0
stop reason:     timeout
transmit path:   absent
```

This is the exact outcome pre-declared as inconclusive. A quiet bootloader
may emit nothing without a host request. The result is not a capture failure,
not evidence that C-1 failed, and not proof of a broken UART.

## Authorization And Physical Gate

Immediately before C-2, the owner reported:

- physical state all clean;
- hydraulics disconnected; and
- explicit authorization for exactly one C-2 run.

The authorization was consumed by the single fixed 60-second helper
invocation. No retry, UART transmission, Ping, reset pulse, service start,
power cycle, firmware transition, or actuator action followed.

Immediately after C-2, the owner reported:

- approximately `5 W`; and
- LEDs and all other observed physical conditions remained normal.

The receive-only capture produced no observable power, LED, sound,
hydraulic, or thermal change. C-2 is physically and mechanically closed.

## Exact Reviewed Source And Preflight

Execution began from clean, synchronized commit:

```text
743f8c86d02ad1f89555848403e0e3510b695a54
```

The already-reviewed B-0 helper was reused byte-identically under the new
C-2 experiment identity:

```text
d90b7e3ebb8306c0c74d53446faf014a4d281468e04c5867ca23f851b9d19a95
  scripts/capture_pod3_frozen_passive.py

ec0df946e7b51913d92a97c4544a00a1d9164014db29eb916ce662b08096d855
  tests/test_capture_pod3_frozen_passive.py
```

All eleven focused tests and Python byte-compilation passed immediately
before execution.

Strict SSH used the previously pinned Pod host-key set and the single
agent-held owner identity. Key-only authentication and passwordless `sudo`
passed. The exact Frozen counter line was retained before any UART open.

The helper then revalidated:

- exact slot-A root;
- exact Frank mask;
- exact slot-A `machine.json` hash and Frozen mapping;
- direct `/dev/ttymxc2` character-device identity `207:18`;
- exact `30880000.serial` sysfs identity and `imx-uart` driver; and
- exclusive UART ownership before, during, and after capture.

The exact source was streamed to:

```text
sudo -n /usr/bin/python3 -B -
```

It was not installed on the Pod and created no Pod-side result file.

## Mechanical Record

The unchanged helper retains its historical `B0_` metadata prefix. The
laptop orchestration and this note assign the invocation to C-2.

```text
B0_STATUS=success
B0_DEVICE=/dev/ttymxc2
B0_BAUD=38400
B0_DURATION_REQUESTED_SECONDS=60
B0_ELAPSED_MS=60033
B0_STOP_REASON=timeout
B0_BYTES=0
B0_MAX_BYTES=1048576
B0_DURING_OWNER_CHECKS=258
B0_OWNER_SCAN_MAX_INTERVAL_MS=200
B0_UNEXPECTED_OWNER_OBSERVED=no
B0_UART_OPEN_MODE=O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC
B0_UART_TRANSMIT_PATH=absent
B0_TERMIOS_RESTORED=yes
```

The before/after termios digests were identical:

```text
af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

The empty raw result has SHA-256:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

A laptop-side mechanical acceptance pass independently checked the complete
metadata key set, fixed values, file length and hash, 60–61 second elapsed
window, at least 250 ownership scans, and identical termios digests:

```text
C2_ACCEPTANCE=pass
C2_PROTOCOL_OBSERVATION=passive-silence
C2_BYTES=0
C2_SHA256=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
C2_ELAPSED_MS=60033
C2_TRANSMIT_PATH=absent
```

## Frozen UART Counters

The read-only driver lines were identical:

```text
before: 2: uart:IMX mmio:0x30880000 irq:32 tx:10 rx:0 DSR|CD
after:  2: uart:IMX mmio:0x30880000 irq:32 tx:10 rx:0 DSR|CD
```

No `fe`, `pe`, `brk`, or `oe` field appeared. No received byte or UART error
event reached the Linux driver during C-2.

The unchanged counters agree with the empty capture. They do not prove that
the end-to-end receive path is functional; a quiet bootloader and an
electrically idle path produce the same observation.

## Bounded Conclusion

C-2 establishes:

- the fixed receive-only helper completed for the full window;
- no process competed for the Frozen UART;
- no byte was received during that window;
- no UART error counter changed;
- termios restored exactly; and
- the helper had no transmit capability.

C-2 does **not** establish:

- whether Frozen is in bootloader or application mode;
- whether Frozen receives Linux-to-MCU bytes;
- whether MCU-to-Linux traffic works end to end;
- whether a valid Ping would receive a Pong; or
- permission for any firmware transition or actuator command.

## Independent Result Review

Independent review accepted the C-2 mechanics and silent interpretation.
It identified one downstream evidence gap: C-2 did not reread the volatile
PCAL state, so C-3 must prove communications is still enabled immediately
before and after Ping.

That correction is adopted in:

```text
notes/claude-review-f739be2-c2-result-disposition-20260728.md
notes/pod3-c3-bracketed-post-enable-ping-procedure-20260728.md
```

C-2 itself remains complete. The review authorizes nothing.

## Hard Stop

C-2 is complete and must not be repeated automatically.

C-3, one exact post-enable Ping using the unchanged reviewed B-2 helper,
remains the decisive communications test. It requires a fresh physical
report and separate authorization. C-2 does not authorize it.

Do not power-cycle as an experiment, start Capybara or Frank, pulse reset,
issue `JumpToFirmware`, send another opcode, or command any actuator.
Hydraulics remain disconnected.

## Evidence Custody

The complete transient evidence directory is:

```text
/run/user/1000/pod3-c2-live.YuqUAvaT
```

It is mode `0700`; its files are mode `0600`. It contains no private key or
Wi-Fi secret.

Sanitized evidence hashes:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  c2.raw
20d7b1cb11da53510ed3d635d626860a4a1c3e01887e7cde2aa4e5b5a6fc4401  c2.meta
ffe509365fc74f6af2c46209c322a6a930ec3c778326bc02ce75dd3af390fc8d  c2.acceptance
d7e90ce5262762382551b028fce9955f7cc19c8df512768fae421d364fd61793  frozen-counter-before.txt
d7e90ce5262762382551b028fce9955f7cc19c8df512768fae421d364fd61793  frozen-counter-after.txt
```
