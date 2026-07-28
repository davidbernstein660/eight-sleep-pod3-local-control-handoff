# Pre-Actuation Stop Controls — Source Review Packet — 2026-07-28

## Status And Scope

**SOURCE REVIEW ONLY. NOTHING IN THIS PACKET AUTHORIZES A LIVE UART OR I2C
OPEN, A TRANSMISSION, RESET HOLD OR RELEASE, PUMP, PRIME, TEC, POD POWER
CHANGE, PERSISTENT POD CHANGE, OR HOME ASSISTANT ACTUATION.**

Review the exact commit containing this packet. The implementation scope is
deliberately limited to:

1. S-0: one fixed two-side normal thermal-target disable;
2. R-0: one fixed P0_0 reset assert-and-hold; and
3. R-1: one separate fixed reset release-and-fail-safe-park.

No prime-cancel, prime-start, target-enable, pump, fan, valve, arbitrary
opcode, arbitrary I2C value, persistent service, or Home Assistant command
source is included.

The reviewed design basis is:

```text
notes/stop-before-first-actuation-design-20260728.md
notes/claude-review-dfe96d4-pre-actuation-design-disposition-20260728.md
```

## Exact Sources

```text
3f3b00e995892adf39ec69b685c6c54c7933a344ae68e353c40d547dd8fd33b4
  scripts/disable_pod3_thermal_both_once.py

857f0c02f87d55c8fb4a96e97da46a0d9af63bf643c236356c0c49cdbcd93fdf
  scripts/check_pod3_thermal_disable_both.py

41a07294ccb2114ff09a77d94b7843ba6a469d42db118007d3f78e3a65c4a7dd
  scripts/hold_pod3_frozen_reset_once.py

e804142609f2b1dcf85993e85a9ac96d14d768fcdac4f823d390b029d09e1cd2
  scripts/check_pod3_frozen_reset_hold.py

e277fcf4a107f6371dc5834f648b762245dc8fc18d4eae406a17f5d380a81240
  scripts/release_pod3_frozen_reset_once.py

69ddd9373593353fce14d5a3f163e2f83b59f0b25a28bb9c712472051973e6ec
  scripts/check_pod3_frozen_reset_release.py

ecb3bb410813504f9141c62a0b49b9fb4af53ca62ef80f1699fed64ee29a624d
  tests/test_disable_pod3_thermal_both_once.py

97878fdaa0c99a961cf03f48d4ccc363ae19f820b2fa74fb46de53e298d990cf
  tests/test_pod3_frozen_reset_controls.py
```

The source files use only target imports already proven in the earlier live
dependency probe. S-0 implements received-frame CRC in pure Python rather
than adding an unproven target module.

Claude performed a first-principles review of exact commit `26bddf7` and
returned **PASS**. The non-blocking findings and their adopted disposition
are recorded in:

```text
notes/claude-review-26bddf7-pre-actuation-stop-controls-disposition-20260728.md
```

This packet now includes the resulting offline hardening. Exact commit
`8476d6147661a6861134848e6421e9929d5de2b9` received **PASS** on the narrow
delta review; see:

```text
notes/claude-review-8476d61-pre-actuation-delta-disposition-20260728.md
```

The source-review gate is closed. The review authorizes no live step; S-0
still requires a fresh physical-state report and separate explicit
authorization.

## S-0 Capability Boundary

The only UART write call is:

```python
os.write(descriptor, DISABLE_FRAMES)
```

`DISABLE_FRAMES` is the literal 18-byte concatenation:

```text
7e 05 40 00 00 0a 8c 5f 69
7e 05 40 01 00 0a 8c 29 dd
```

Its SHA-256 is:

```text
9e6c69bb74eed11514a0834315ad4eeea64d814dcd95292f35099e115514d751
```

There is no caller-controlled device, opcode, side, enabled flag, target,
payload, timing, retry, outbound frame builder, I2C path, reset,
service-control path, or second `os.write`.

Unlike the earlier one-frame helpers, S-0 contains a working pure-Python CRC
implementation because it must validate the active receive stream. Its
source-level capability boundary is therefore wider: safety rests on exactly
one `os.write(descriptor, DISABLE_FRAMES)` of the hash-pinned literal, not on
the total absence of CRC-capable code. No received or computed value reaches
the write call.

Application mode is not inferred from silence. Before writing, S-0:

1. observes for 12 seconds and requires two-frame CRC synchronization;
2. observes for another 12 seconds and requires at least one newly completed
   valid application frame;
3. permits only `0x41`, `0x53`, `0x54`, `0x55`, and well-shaped `0x07`
   diagnostics whose text begins exactly `FW:`;
4. therefore rejects the bootloader's shared `0x07` diagnostic framing;
5. scans every byte offset—including bytes skipped before the selected
   two-frame synchronization point—and rejects every complete pre-write
   `0xc0` or non-application frame;
6. drains pending bytes, re-parses the complete pre-write stream, and records
   the exact write-boundary offset; and
7. retains one continuous receive stream so a periodic frame may cross that
   boundary without being discarded or misattributed.

The laptop checker uses an independent CRC implementation. It accepts
periodic application frames before, across, and after the write, but requires
exactly one post-boundary response payload for each side:

```text
c0 00 00 00 0a 8c
c0 00 01 00 0a 8c
```

Any stale, boundary-straddling, malformed, duplicate, or other `0xc0`
prevents acceptance.

The runtime uses one write call and never retries after a full, short,
failed, interrupted, or ambiguous result. Raw output remains in memory until
termios is restored byte-for-byte and the descriptor is closed.

A short returned write is not equivalent to “nothing happened.” A complete
frame in the written prefix may already have executed. CRC prevents an
incomplete trailing frame from becoming a valid command, but the MCU parser
state is conservatively treated as unknown. Do not retry. Recovery is a
separately authorized R-0 hold, R-1 release, bootloader Ping, reviewed
firmware transition, and fresh application-stream proof before any new S-0
attempt.

At the current checkpoint, the first S-0 live use is expected to be a
physical no-op because neither side has ever been enabled. Its purpose is to
prove the fixed command path, active-stream gate, response attribution, and
unchanged physical idle state. This is state-specific: the same operation is
intended to disable an enabled side later.

The active application-stream precondition also proves that the volatile
P0_1 communications gate is open. A gated link cannot satisfy the required
fresh application-frame observations, so S-0 fails before writing.

## R-0 And R-1 Capability Boundaries

Both helpers retain the executed C-1 platform, UAPI, exact-device,
no-kernel-binding, owner-scan, mask, readback, close-before-output, and
conservative write-attribution pattern.

R-0 accepts only:

```text
pre:          fd 7f fd 77
write 02 fc:  fc 7f fd 77
write 06 fc:  fc 7f fc 77
```

The first write changes a latch behind an input and is electrically inert.
The second makes only P0_0 output-low and leaves reset held. R-0 contains no
release cleanup.

R-1 is a distinct source and accepts only:

```text
pre:          fc 7f fc 77
write 06 fd:  fc 7f fd 77
write 02 fd:  fd 7f fd 77
```

The first write releases reset to high impedance. The second parks the reset
latch high. R-1 does not Ping, jump, or send any UART byte.

Every register-data transaction in both helpers is a literal two-byte
message. The two fixed constructors in each helper take only a descriptor;
Port-1 selectors/data, arbitrary registers/values, three-byte
auto-incrementing writes, retry, `I2C_SLAVE`, and a generic ioctl surface are
absent.

## Tests

The two focused files contain 24 tests covering:

- exact disable frame bytes, CRCs, and SHA-256;
- deterministic differential equivalence between the hand-rolled CRC and
  `binascii.crc_hqx` over edge cases and 20,000 seeded payloads;
- exactly one fixed UART write and argument rejection;
- exactly two `\x40` literals in the S-0 source;
- target-side application synchronization and CRC rejection;
- explicit `BL:` diagnostic rejection despite shared opcode `0x07`;
- a required second-cadence freshness advance;
- active-stream interleaving and a periodic frame crossing the write
  boundary;
- stale, duplicate, and ambiguous `0xc0` rejection;
- rejection of a lone valid `0xc0` hidden before the selected two-frame lock;
- PTY proof of one exact 18-byte write, response capture, termios
  restoration, short-write no-retry, failed-write ambiguity, and precondition
  failure before write;
- ARM64 I2C UAPI sizes and offsets;
- exact R-0 and R-1 transaction bytes and order;
- exact pre/intermediate/final snapshots and laptop checker agreement;
- wrong-preimage and intermediate-mismatch prevention of the next write;
- ambiguous first-write no-retry behavior; and
- structural exclusion of Port-1 and longer register-data payloads.

The complete host Python suite passes 178 tests. The two focused files pass
24 tests.

## Review Questions

1. Is S-0 structurally limited to one exact 18-byte two-side
   `enabled=0` write with no enable or generic-command surface?
2. Do the two consecutive 12-second observations, new-complete-frame
   requirement, `FW:` diagnostic constraint, and last-moment reparse
   adequately prove current application context without a quiet gate?
3. Does the continuous raw stream plus exact write-boundary offset correctly
   handle a periodic frame that crosses the write?
4. Does the checker tolerate legitimate application interleaving while
   requiring exactly one attributable left and right disabled response?
5. Are stale, duplicate, malformed, and boundary-ambiguous `0xc0` responses
   rejected fail-closed?
6. Are UART write attribution, no-retry behavior, termios restoration,
   descriptor close, owner scans, and output ordering preserved?
7. Are the R-0 exact preimage, latch-first order, inert first state, held
   final state, and absence of automatic release correct?
8. Are the R-1 exact held preimage, direction-first release, later high-latch
   park, and absence of Ping/jump correct?
9. Can either I2C source construct a Port-1 data byte, arbitrary selector or
   value, more than two bytes in a data write, or a retry?
10. Is any blocking correction required before any separate live
    authorization is considered?

## Stop Point

Even a PASS on this packet authorizes no live action. The next possible live
steps remain separately gated and ordered:

```text
fresh physical report
-> separate S-0 authorization and idle no-op observation
-> new review of that result
-> separate R-0 authorization and held-state observation
-> new review
-> separate R-1 authorization
-> separate mode proof / already-reviewed transition if later needed
```

Prime cancel and bounded prime are not part of this source checkpoint.

If a future S-0 returns a short write, this normal sequence is superseded by
the explicit R-0/R-1 plus mode/application recovery above. It must not be
retried directly.

## Post-Review Live Addendum

Exactly one later S-0 invocation received separate authorization and passed
mechanical, protocol, kernel-counter, and physical acceptance. It must not be
repeated. Read:

```text
notes/pod3-s0-thermal-disable-result-20260728.md
```

Independent result review later passed; see
`notes/claude-review-s0-result-20260728.md`. Verified second-device evidence
custody subsequently completed; see
`notes/pod3-s0-second-copy-result-20260728.md`. The next possible live gate
is now defined in
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md`. Independent
procedure review passed; see
`notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`. It
preserves the fixed A-0 and R-0 sources and requires separate R0-P and R0-W
authorization gates. Exactly one R0-P subsequently passed and stopped; see
`notes/pod3-r0p-prebracket-result-20260728.md`. Independent R0-P result
review passed; see
`notes/claude-review-5d5a927-r0p-disposition-20260728.md`. Exactly one
separately authorized R0-W later passed and left Frozen held in reset; see
`notes/pod3-r0w-idle-reset-hold-result-20260728.md`. Independent R0-W
result review passed; see
`notes/claude-review-24bc8fc-r0w-disposition-20260728.md`. R0-P/R0-W
evidence custody subsequently passed, followed by exactly one separately
authorized R-1 release-and-park PASS. See
`notes/pod3-r0p-r0w-second-copy-result-20260728.md` and
`notes/pod3-r1-reset-release-result-20260728.md`. The completed S-0, R0-P,
R0-W, and R-1 authorizations carry into no later step.
