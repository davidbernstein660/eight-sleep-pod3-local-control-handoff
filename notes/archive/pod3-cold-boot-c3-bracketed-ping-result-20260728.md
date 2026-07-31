# Pod 3 Cold-Boot C-3 Bracketed Ping Result — 2026-07-28

## Disposition

**PASS.** One separately authorized, fixed Ping returned one exact
CRC-valid bootloader Pong between byte-identical proofs that Frozen
communications remained enabled:

```text
PCAL before: fd 7f fd 77
request:     7e 01 01 dc bd
response:    7e 03 81 00 42 75 e0
PCAL after:  fd 7f fd 77
```

The run stopped after the post-state and boot-instance checks. No retry,
firmware transition, temperature query, service start, fan command, pump
command, or other actuator action followed.

## Physical And Hydraulic Context

This was the first cold-start sequence after the complete base/cover
hydraulic path was reconnected and the reservoir filled. An unpowered
five-minute gravity leak check passed before boot.

Immediately before C-3 the owner reported approximately 5 W, all LEDs
green, no sounds, and no leaks. Immediately afterward the report was
approximately 6 W, all LEDs green, no sounds, and no leaks.

The explicit operator fan hold and pump hold remained in force throughout.

## Exact Sources

Execution used clean synchronized commit:

```text
29bf32a6e635d9d64a1200d2f2eee6e165249b6d
```

PCAL brackets:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py
```

One Ping:

```text
d1a43d52e9923183f554ebd3328c037328f2f81122ffbc6924fb1842d9b9f1be
  scripts/ping_pod3_frozen_mode_once.py

c8a814c96830c763e19eb07ce2072242712c5589c260dfeb74541d1ae8cbf481
  scripts/check_pod3_frozen_mode_ping.py
```

The unchanged Ping suites passed 25 focused tests before authorization.

## Mechanical And Protocol Result

```text
B2_STATUS=success
B2_ACCEPTANCE_STATUS=mechanical-pass
B2_PING_TRANSMIT_STATE=one-complete-write
B2_PING_WRITE_CALLS=1
B2_PING_WRITE_BYTES=5
B2_RESPONSE_BYTES=7
B2_ELAPSED_MS=3624
B2_STOP_REASON=timeout
B2_DURING_OWNER_CHECKS=47
B2_UNEXPECTED_OWNER_OBSERVED=no
B2_TERMIOS_RESTORED=yes
B2_PROTOCOL_OUTCOME=positive-bootloader-pong
B2_FROZEN_MODE=bootloader
B2_PONG_MODE_BYTE_HEX=42
B2_PONG_MODE_ASCII=B
B2_VALID_FRAME_COUNT=1
B2_VALID_PONG_COUNT=1
```

Raw response SHA-256:

```text
de6dc53bed570a896bf8fc7c29da0323e8f8d25c46ec02696c37624a3c7a79ed
```

The i.MX UART driver independently recorded:

```text
before: tx:0 rx:0
after:  tx:5 rx:7
delta:  tx:+5 rx:+7
```

No nonzero framing, parity, break, or overrun counter appeared.

## Bracket And Boot Proof

Before and after raw PCAL state was byte-identical:

```text
fd 7f fd 77
```

Both state files therefore hashed to:

```text
3dbe6cf5dabf609b1c4e71a969a9710684b5ff0572134f7ac6bb6d25ea90858d
```

Boot ID remained:

```text
f88f4d62-8431-4563-bb1e-44d830a4baf6
```

Uptime advanced monotonically from `1180.68` to `1186.06` seconds.

This establishes that the same live bootloader instance answered the fixed
Ping while the communications gate remained enabled.

## Boundary And Next Gate

C-3 authorization is consumed. The Pod remains in Frozen bootloader mode.
The next state-changing step is T-1c, one separately reviewed
`JumpToFirmware` transition.

T-1c remains behind the explicit operator fan hold because the application
is expected to start the low bottom fan roughly twelve seconds after the
jump. No pump start belongs to T-1c; the first intentional pump action
remains behind its own later operator hold and independently reviewed
bounded-prime procedure.

