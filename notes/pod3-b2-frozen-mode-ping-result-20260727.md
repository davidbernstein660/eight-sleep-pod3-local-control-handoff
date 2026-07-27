# Pod 3 B-2 Frozen Mode Ping Result — 2026-07-27

## Disposition

**COMPLETE — mechanically accepted, protocol outcome
`negative-no-bytes`, Frozen mode unobserved.**

Exactly one authorized Frozen Ping frame was transmitted:

```text
7e 01 01 dc bd
```

There was no retry. B-2 is closed against automatic or same-session
repetition.

## Authorization And Physical State

After independent review passed exact source commit `802bfde`, the owner
reported:

- approximately 5 W draw;
- PSU LED green;
- all four control-board LEDs on and stable;
- hydraulics disconnected;
- no sound or abnormal physical condition; and
- external debug fixtures disconnected.

The owner explicitly authorized exactly one B-2 Ping and repeated the fresh
physical state before execution.

Immediately afterward, the owner reported:

- approximately 5 W draw;
- PSU LED green;
- all four control-board LEDs on;
- no sound; and
- nothing abnormal.

No pump, water movement, thermal actuation, leak, smell, or other physical
change was observed.

## Frozen Source And Preflight

The live operation used source unchanged from the independently reviewed
commit:

```text
d1a43d52e9923183f554ebd3328c037328f2f81122ffbc6924fb1842d9b9f1be  scripts/ping_pod3_frozen_mode_once.py
c8a814c96830c763e19eb07ce2072242712c5589c260dfeb74541d1ae8cbf481  scripts/check_pod3_frozen_mode_ping.py
1cc6533149316554022800e0d6a5ad6a8ecbac1331101955f542ac71eef898fa  tests/test_ping_pod3_frozen_mode_once.py
38ad22d8413ddd8985bf546d5603d12b55a37be271036c0a414a6dfba8df40bf  tests/test_check_pod3_frozen_mode_ping.py
```

Execution began from documentation-only successor commit
`4a4db216e7a91c015382ece0220fe0566bd7c8dd`, with local `HEAD`,
`origin/main`, a clean worktree, and all four hashes matching. The
129-entry manifest verified, all 25 B-2 tests passed, and both Python files
compiled.

Three non-UART preflights occurred:

1. strict SSH with `IdentitiesOnly=yes` rejected the agent-held key before
   any remote command;
2. authenticated SSH reached `sudo`, but the proposed no-op path
   `/usr/bin/true` did not exist on the target; and
3. corrected strict SSH using `/bin/true` passed.

Neither stopped attempt launched Python or opened a subsystem UART. The SSH
configuration was then fixed to use the one-key agent with
`IdentitiesOnly=no`.

The exact helper was next imported on the target with the prohibited
argument `--unexpected`. It exited `64` with:

```text
B2_STATUS=failed
B2_PING_TRANSMIT_STATE=not-sent
B2_PING_WRITE_CALLS=0
B2_PING_WRITE_BYTES=0
B2_ERROR=production helper accepts no arguments
```

Stdout was empty. This established target import compatibility while stopping
before platform validation, UART open, or transmission. None of these
preflights consumed the one-run authorization.

## Single Invocation

The exact reviewed helper was streamed once over strict saved-host-key SSH
to:

```text
sudo -n /usr/bin/python3 -B -
```

Laptop-side evidence was captured under a fresh mode-0700 tmpfs directory:

```text
/run/user/1000/pod3-b2-live.zz4avoxm
```

This directory is ephemeral and excluded from Git.

Observed execution:

```text
Ping invocations:          1
SSH/helper exit:           0
B2_STATUS:                 success
B2_PING_TRANSMIT_STATE:    one-complete-write
B2_PING_WRITE_CALLS:       1
B2_PING_WRITE_BYTES:       5
B2_ELAPSED_MS:             3628
B2_STOP_REASON:            timeout
B2_RESPONSE_BYTES:         0
B2_DURING_OWNER_CHECKS:    46
B2_UNEXPECTED_OWNER_OBSERVED: no
B2_TERMIOS_RESTORED:       yes
```

The before/after termios digests were identical:

```text
af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

Raw response evidence:

```text
size:      0 bytes
SHA-256:   e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Sanitized evidence hashes:

```text
ce07fc2962b0becf36b021ea9d8b83bd2d6e5c015f3188322c870b139b670c72  metadata.txt
6d14b61fae84d66a782e6c0333b6125b12f45cbc8e6d845e75f8542f025b35c4  acceptance.txt
19d26e3f892e9b873557f4e2741d7ca4f3d0256ee72d622289841c32ead511e2  frozen-counter-before.txt
d7e90ce5262762382551b028fce9955f7cc19c8df512768fae421d364fd61793  frozen-counter-after.txt
```

The exact laptop-side checker returned exit `0`:

```text
B2_ACCEPTANCE_STATUS=mechanical-pass
B2_FROZEN_MODE=unobserved
B2_PONG_MODE_ASCII=not-applicable
B2_PONG_MODE_BYTE_HEX=not-applicable
B2_PROTOCOL_OUTCOME=negative-no-bytes
B2_VALID_FRAME_COUNT=0
B2_VALID_PONG_COUNT=0
```

## Driver Counters

Read-only Frozen driver lines immediately before and after were:

```text
before: 2: uart:IMX mmio:0x30880000 irq:32 tx:5  rx:0 DSR|CD
after:  2: uart:IMX mmio:0x30880000 irq:32 tx:10 rx:0 DSR|CD
```

The exact `tx:+5` delta independently corroborates the helper's
one-call/five-byte result at the SoC UART-driver level. It does not prove the
electrical waveform at the MCU pin or MCU receipt.

No `fe`, `pe`, `brk`, or `oe` field appeared in either line. Linux
`serial_core` prints those fields only when their counters are nonzero, so
the observed counter window had zero framing errors, parity errors, breaks,
and overruns. The unchanged `rx:0` agrees with the empty response file.

## Bounded Conclusion

This run establishes:

1. the reviewed helper completed exactly one five-byte write;
2. the IMX-UART driver counted exactly five transmitted bytes;
3. no byte or receive-error event reached the Frozen Linux reader during the
   fixed three-second response window;
4. the strict acceptance checker, cleanup, ownership scans, SSH transport,
   termios restoration, and physical checks all passed; and
5. no actuator or abnormal physical behavior was observed.

This run did **not** observe a Pong and therefore did not identify Frozen as
bootloader or application firmware.

It does **not** establish:

- that the MCU electrically received the Ping;
- that the MCU-to-SoC receive conductor is connected;
- that the MCU would answer while freshly in bootloader command mode;
- that the long-running bootloader remains in the command mode observed
  during the retained stock startup;
- that a longer window or newly powered session would respond; or
- that the MCU or UART is faulty.

The clean zero-error counters rule out a reply reaching Linux as garbled
bytes during the observed window. They do not exclude a disconnected receive
input held idle-high.

Bootloader command-mode timeout remains a concrete alternative hypothesis:
the retained startup says `BL: Switched to command mode`, but the present Pod
had remained powered for a long time before this Ping. That hypothesis is
not established and does not authorize a power cycle or retry.

## Hard Stop

Do not repeat Ping automatically. Do not infer authorization for a
fresh-boot Ping, `JumpToFirmware`, `GetTemperatures`, another opcode, Frank,
Sensor access, firmware update, simultaneous external probing, or any
actuator.

The next work is offline interpretation and independent result review. Any
new live experiment must have a new exact hypothesis and packet, independent
review, fresh physical state, and separate owner authorization.

The Pod remains open on a dry bench with hydraulics and reservoir
disconnected. Pump, TEC, target-temperature, solenoid, prime, vibration, and
other actuator commands remain prohibited.
