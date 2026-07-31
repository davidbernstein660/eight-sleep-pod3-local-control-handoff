# Pod 3 B-1 Single Temperature Query Result — 2026-07-27

## Disposition

**COMPLETE — mechanically accepted, protocol outcome
`negative-no-bytes`.**

Exactly one authorized Frozen query frame was transmitted:

```text
7e 01 41 94 79
```

There was no retry. B-1 is closed against automatic or same-session
repetition.

## Authorization And Physical State

After independent review passed exact source commit `50093d6`, the owner
reported:

- Pod open on the workbench;
- hydraulics disconnected;
- reservoir removed from the base;
- approximately 5 W draw;
- stable LEDs;
- no sound, water movement, heat, smell, or other abnormality; and
- external debug fixtures absent.

The owner then explicitly authorized exactly one B-1 temperature query.

Immediately afterward, the owner reported the same state:

- approximately 5 W;
- PSU indicator on;
- all four control-board LEDs on and stable; and
- no other physical change.

## Frozen Source And Preflight

The live operation used source unchanged from the reviewed commit:

```text
96028408c098f5b8f814a8d583496a899a5dfafbc734ff9d677b2891294e187b  scripts/query_pod3_frozen_temperatures_once.py
58cd520a7e497193baac019493ab0db2cdaa035ec107ae6d591393d53ee6a29c  scripts/check_pod3_frozen_temperature_query.py
8b5768e8b8e09f490f8302a087c9abea224dab883eeef017f9f8bdef60e0c2f8  tests/test_query_pod3_frozen_temperatures_once.py
a314c9cdb0e0f16f1fff371479bc173b20d51bfc9a82c4c856557787d5a21629  tests/test_check_pod3_frozen_temperature_query.py
```

Execution began from documentation-only successor commit
`64d0964c300bb879f6e227f985f3bb5b8ef7a139`, with local `HEAD`,
`origin/main`, a clean worktree, and all four hashes matching. The
120-entry manifest verified, all 25 B-1 tests passed, and both Python files
compiled.

One initial **local-only** preflight invocation stopped at its first
assertion because a short Git hash had been manually expanded incorrectly.
It occurred before SSH and before any UART access. The actual full local and
remote-tracking commit ID was then read rather than inferred, and the
offline preflight passed. This did not consume the query authorization.

Strict saved-host-key SSH preflight then confirmed:

- passwordless root;
- normal eMMC slot A (`/dev/mmcblk2p1`);
- `frank.service` still masked; and
- the exact Frozen IMX-UART counter line was available.

No subsystem UART was opened during those preflights.

## Single Invocation

The exact reviewed helper was streamed once over strict SSH to:

```text
sudo -n /usr/bin/python3 -B -
```

Laptop-side evidence was captured under a fresh mode-0700 tmpfs directory:

```text
/run/user/1000/pod3-b1-live.3CmOcj
```

This directory is ephemeral and excluded from Git.

Observed execution:

```text
query invocations:       1
SSH exit:                0
B1_STATUS:               success
B1_QUERY_TRANSMIT_STATE: one-complete-write
B1_QUERY_WRITE_CALLS:    1
B1_QUERY_WRITE_BYTES:    5
B1_ELAPSED_MS:           3626
B1_STOP_REASON:          timeout
B1_RESPONSE_BYTES:       0
B1_DURING_OWNER_CHECKS:  46
B1_UNEXPECTED_OWNER_OBSERVED: no
B1_TERMIOS_RESTORED:     yes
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
e45d8ceefe841ba4c87324a50239c2a519286eb7cea66f9188a0218364bccb31  metadata.txt
24516ad42aa4a71ddc204d6907db9a20c0f0f9041f972c43fa3b7b9c64b31022  acceptance.txt
61fca669c40c9a0cebc7c7040d98f5ddff490fd2aa4ed232c3961291f837365e  frozen-counter-before.txt
19d26e3f892e9b873557f4e2741d7ca4f3d0256ee72d622289841c32ead511e2  frozen-counter-after.txt
```

The exact laptop-side checker returned exit `0`:

```text
B1_ACCEPTANCE_STATUS=mechanical-pass
B1_PROTOCOL_OUTCOME=negative-no-bytes
B1_VALID_FRAME_COUNT=0
B1_VALID_C1_COUNT=0
B1_TEMPERATURES_CENTIDEG_C=not-applicable
B1_TEMPERATURES_PLAUSIBLE=not-applicable
```

## Driver Counters

Read-only Frozen driver lines immediately before and after were:

```text
before: tx:0 rx:0
after:  tx:5 rx:0
```

No framing, parity, break, or overrun field was printed in either line.
Linux `serial_core` prints those four fields only when their counters are
nonzero, so their absence establishes zero framing errors, zero parity
errors, zero breaks, and zero overruns during the observed counter window.

The exact `tx` delta corroborates the helper's one-call/five-byte result at
the SoC UART-driver level. It does not independently prove the electrical
waveform at the MCU pin or MCU receipt. The unchanged `rx:0` agrees with the
zero-byte response file. Together with the absent error counters it
establishes that no reply or receive-error event reached the driver. It still
does not distinguish a connected idle line from an unavailable input held at
idle-high.

## Bounded Conclusion

This run establishes:

1. the reviewed helper completed its exact one-write path;
2. the IMX-UART driver counted exactly five transmitted bytes;
3. no byte was delivered through the Frozen receive path during the fixed
   three-second response window;
4. cleanup, owner checks, SSH transport, and laptop acceptance all passed;
   and
5. the Pod remained physically unchanged.

It does **not** establish:

- that the MCU electrically received the frame;
- that the MCU supports the command in its current runtime state;
- that prior wake/initialization traffic is required;
- that the MCU transmitted no electrical response;
- that the MCU-to-SoC RX path is connected or functional; or
- that a longer window or different command would respond.

## Hard Stop

Do not repeat `0x41` automatically. Do not infer authorization for Ping,
wake, initialization, `0x40`, another opcode, external simultaneous probing,
Frank, Sensor access, or any actuator.

The next work is offline interpretation and independent result review. Any
new live experiment must begin with a new hypothesis, exact source/procedure,
independent review, fresh physical state, and separate owner authorization.

## Post-Result Offline Resolution

Subsequent offline review found the missing mode distinction in the already
retained, CRC-valid J10 boot capture:

```text
BL: Auto-jump to FW (DISABLED)
81 00 42
90 00
BL: Jumping to FW
FW: Firmware initialized v1.4.122
81 00 46
```

Frank normally performs the bootloader-to-application transition. Frank was
masked for Gate F/B-0/B-1, no competing UART owner existed, and the
pre-B-1 Frozen counter was `tx:0`. Frozen was therefore almost certainly
still in its bootloader when the application-only `0x41` query was sent.
That provides a strong expected explanation for the zero-byte result.

Exact application-image tracing also establishes that `0x01` is a mode
query/Ping, not a session opener: its application handler returns literal
`0x46`, mutates no persistent state, and reaches the same already-enabled
dispatcher path as `0x41`.

This does not reopen B-1 or authorize Ping. The complete evidence and the
strictly staged next decision are recorded in:

```text
notes/post-b1-frozen-mode-and-uart-analysis-20260727.md
```
