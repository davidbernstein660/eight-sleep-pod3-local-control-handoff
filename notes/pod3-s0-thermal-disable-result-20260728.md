# Pod 3 S-0 Two-Side Thermal Disable Result — 2026-07-28

## Disposition

**COMPLETE — MECHANICAL, PROTOCOL, COUNTER, AND PHYSICAL ACCEPTANCE
PASSED.**

Exactly one separately authorized S-0 invocation transmitted the reviewed
18-byte pair:

```text
7e 05 40 00 00 0a 8c 5f 69
7e 05 40 01 00 0a 8c 29 dd
```

The helper observed one exact disabled acknowledgement for each side. It did
not transmit a prime, pump, target-enable, reset, firmware, valve, fan, or
generic command. There was no retry and no follow-on UART or I2C action.

S-0 is closed. This result does not authorize another S-0, R-0, R-1, prime
cancel, prime start, TEC control, Pod power change, persistence, or Home
Assistant actuation.

## Authorization And Physical State

Before the run, the owner reported:

- approximately `6 W`;
- PSU LED on;
- one of four control-board LEDs on, green;
- bottom fan on and rear/top fan off;
- no pump or water movement;
- no leak, abnormal heat, smell, clicking, or other abnormal sound; and
- hydraulics connected with the reservoir installed.

The owner explicitly authorized exactly one S-0 run. The owner also
reiterated that the base and cover had been deliberately drained and that
future priming must stop for reservoir refill rather than run the pump dry.
S-0 contains no prime or pump opcode and did not move water.

Immediately after the run, the owner reported:

- approximately `7 W`;
- the same PSU and one-green-control-LED state;
- bottom fan on and rear/top fan off;
- no pump or water movement; and
- nothing abnormal.

The one-watt meter change remains within the observed idle range and is
corroborated by the unchanged fan/LED state and absence of pump, water
movement, heat, leak, smell, or abnormal sound. The first S-0 run is
physically accepted as the expected idle-state no-op.

## Exact Reviewed Source And Preflight

Execution began from clean, synchronized documentation checkpoint:

```text
e0a0d2e93d2230db0c2051c55b0e502e06cf8781
```

The S-0 source was unchanged from the independently passed implementation
commit. Exact pins:

```text
3f3b00e995892adf39ec69b685c6c54c7933a344ae68e353c40d547dd8fd33b4
  scripts/disable_pod3_thermal_both_once.py

857f0c02f87d55c8fb4a96e97da46a0d9af63bf643c236356c0c49cdbcd93fdf
  scripts/check_pod3_thermal_disable_both.py

ecb3bb410813504f9141c62a0b49b9fb4af53ca62ef80f1699fed64ee29a624d
  tests/test_disable_pod3_thermal_both_once.py
```

Immediately before live use:

- local `HEAD` and `origin/main` matched;
- the worktree was clean;
- all 186 manifest entries verified;
- the exact pins matched;
- the owner key was the single identity in the four-hour SSH agent;
- strict saved-host-key SSH passed;
- passwordless root passed;
- `/` was normal eMMC slot A, `/dev/mmcblk2p1`;
- `frank.service` and `capybara.service` remained masked; and
- no subsystem UART was opened by preflight.

## Single Invocation

The exact helper was streamed once through strict SSH to:

```text
sudo -n /usr/bin/python3 -B -
```

Invocation interval:

```text
start:   2026-07-28T17:27:39Z
return:  2026-07-28T17:28:10Z
```

Mechanical metadata:

```text
S0_STATUS=success
S0_DISABLE_TRANSMIT_STATE=one-complete-write
S0_DISABLE_WRITE_CALLS=1
S0_DISABLE_WRITE_BYTES=18
S0_ELAPSED_MS=29298
S0_STOP_REASON=timeout
S0_DURING_OWNER_CHECKS=305
S0_UNEXPECTED_OWNER_OBSERVED=no
S0_TERMIOS_RESTORED=yes
S0_RAW_BYTES=1111
S0_WRITE_BOUNDARY_OFFSET=933
S0_PRE_BYTES=933
S0_POST_BYTES=178
```

The before/after termios digests were identical:

```text
af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

The helper exit status was `0`. The laptop checker also exited `0`.

## Active-Stream And Protocol Result

The two-stage application gate and last-moment reparse all passed:

```text
baseline complete frames:       13
freshness complete frames:      25
freshness frame delta:          12
immediate pre-write frames:     26
pre-write complete 0xc0 frames: 0
initial fragment bytes:         0
pre-write trailing bytes:       0
```

Laptop-side acceptance:

```text
S0_ACCEPTANCE_STATUS=pass
S0_PROTOCOL_OUTCOME=two-side-disable-acknowledged
S0_LEFT_DISABLE_ACK_COUNT=1
S0_RIGHT_DISABLE_ACK_COUNT=1
S0_OTHER_C0_COUNT=0
S0_BOUNDARY_STRADDLING_FRAME_COUNT=0
S0_VALID_FRAME_COUNT=32
S0_PRE_FRAME_COUNT=26
S0_POST_FRAME_COUNT=6
S0_TARGET_PARKED_CENTIDEGREES=2700
```

Accepted opcode counts:

```text
07:18,41:3,53:3,54:3,55:3,c0:2
```

The periodic application stream continued normally around the command.
Exactly two `0xc0` responses occurred, both after the write boundary and
matching the reviewed left/right disabled acknowledgements.

## Independent Kernel-Counter Reconciliation

Read-only bracket state:

```text
boot ID before/after: unchanged
uptime before:        51321.85 seconds
uptime after:         51383.80 seconds

before: tx:10 rx:7398
after:  tx:28 rx:8509
delta:  tx:+18 rx:+1111
```

The transmit delta equals the exact reviewed write length. The receive delta
equals the raw evidence length exactly. No framing, parity, break, or
overrun field appeared before or after, which means all four counters were
zero.

## Protected Evidence

Raw application traffic may contain device identity and remains outside Git
and cloud storage. Current volatile laptop evidence:

```text
/run/user/1000/pod3-s0-live.v52BfIkq
```

The directory is mode `0700`, and every contained file is now mode `0600`.
Files were initially created mode `0664` because `umask 077` had been set in
an earlier shell invocation rather than the same shell that created them.
The `0700` parent prevented access by other users; modes were corrected
immediately. Future evidence commands must set `umask 077` in every shell
that creates redirected files rather than assuming shell state persists.

Evidence hashes:

```text
1a639762fd72957c6a6c48d7309372289bf3a4916a99a927848bd9c8b321c708  s0.raw
17b2970fa3d8c710d88d908a742fd09693378d1abf936cf6b922a80856c8e20a  s0.meta
e20bd2b33915b6d6d58646e1ab2aaf40cb8e7345db79cc0cbe5de7250dab1609  s0.acceptance
1a27c7674eb52edd0f63f456fcadee5048d21951fea92c6c90b90c103af8fdd8  system-before.txt
005fe1dcbccc465df819986b373f8ddc1468271d2f78ef9693ffcd076ac3c4ec  system-after.txt
aff597398b606f17ad0295f27d561b2e4bc1587b8911de7b05a542749d6cb055  preflight.txt
```

The complete 15-file/3,587-byte protected evidence tree subsequently gained
byte-identical, permission-preserving second-device custody on unmounted,
kernel-read-only `POD3BACKUP`, including a post-unmount read-only reread.
See `notes/pod3-s0-second-copy-result-20260728.md`.

## Independent Result Review

Claude independently parsed all `1,111` protected raw bytes with a separate
parser. All 32 frames were CRC-valid and fully consumed, both exact `0xc0`
acknowledgements were strictly post-boundary, and every metadata, hash,
counter, timing, permission, and physical conclusion reconciled.

The review additionally established:

- A-0's final `tx:10 rx:7398` counter is exactly S-0's initial counter, so
  there was no unaccounted Frozen UART traffic between the runs;
- both commands in the single 18-byte write were parsed and acknowledged,
  closing the tested back-to-back-frame concern;
- the final opcode-`0x41` byte stayed `152` while decoded temperatures
  changed, so it is not a usable per-update freshness counter; and
- left temperature zero-variance reproduced within the short capture, but
  the channel changed from `25.81 C` in A-0 to `24.50 C` in S-0 and is
  therefore not frozen over longer timescales.

Disposition: **PASS — S-0 accepted.** See
`notes/claude-review-s0-result-20260728.md`.

Later R0-P evidence corrects two interpretations without changing S-0's
acceptance. Left varied in R0-P while right and heatsink remained constant,
retiring the channel-specific zero-variance concern as quantization
happenstance. The final opcode-`0x41` byte later took values `158` and `164`;
it is slow-moving rather than proven constant, remains undecoded, and still
cannot serve as a per-update freshness counter. See
`notes/claude-review-5d5a927-r0p-disposition-20260728.md`.

## Next Gate

S-0 evidence custody is closed. The next possible live action is the
already-reviewed idle R-0 reset hold, but only after:

```text
fresh physical-state report
-> separate explicit authorization for exactly one R-0 run
```

R-0 is expected to stop Frozen application telemetry and may stop the low
bottom fan. It remains abrupt subsystem reset, not a normal off command.
