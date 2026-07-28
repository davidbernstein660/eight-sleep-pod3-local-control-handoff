# Pod 3 R-0 Idle Reset-Hold Procedure Review — 2026-07-28

## Disposition

**PASS — INDEPENDENT PROCEDURE REVIEW COMPLETE.**

This note changes no executable source and authorizes no UART open, I2C
transaction, reset, R-1 release, Ping, firmware transition, prime, pump, TEC,
or Pod power action.

The fixed R-0/R-1 implementation and source-review gates already passed.
S-0 execution, independent result review, and protected-evidence custody are
also complete. Independent review accepted this live acceptance envelope for
the first idle R-0 reset hold with no blocking correction. See
`notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`.

## Review Finding Adopted

PCAL final state:

```text
fc 7f fc 77
```

proves that P0_0 became output-low. It does not, by itself, prove that the
Frozen MCU stopped executing. The application currently emits an autonomous,
CRC-valid stream at about one telemetry set every ten seconds, so loss of
that stream is the direct in-band halt observation.

The low bottom fan is a separate physical observable. It started only after
Frozen entered application firmware and has remained on. Its behavior under
reset is not assumed. Record it as one of:

```text
stops
unchanged
faster
other
```

Any outcome is useful evidence about the external fan-driver default or
latching behavior. It is not, by itself, the acceptance gate for whether the
MCU halted. Wattage is not a confirmation signal for that fan because T-1c
showed it is below the wall meter's resolution.

Record the control-board LED state before reset, immediately after reset,
and at the end of the post-reset capture. The LED is another free physical
observable, but its behavior under reset is unknown and it is not an
acceptance criterion.

## Timing Correction

The suggestion to use the existing A-0 helper for a shorter approximately
15-second capture cannot be adopted literally:

```text
CAPTURE_SECONDS = 180.0
len(sys.argv) != 1 -> reject
```

The fixed duration and argument rejection are reviewed safety properties,
not procedure parameters. This packet does not alter them. It instead reuses
the exact unchanged 180-second A-0 helper and checker once before R-0 and
once afterward. The additional time is acceptable and avoids a new source
or review surface.

## Exact Unchanged Sources

```text
1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py
f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py
41a07294ccb2114ff09a77d94b7843ba6a469d42db118007d3f78e3a65c4a7dd
  scripts/hold_pod3_frozen_reset_once.py
e804142609f2b1dcf85993e85a9ac96d14d768fcdac4f823d390b029d09e1cd2
  scripts/check_pod3_frozen_reset_hold.py
```

Later recovery remains separate and unchanged:

```text
e277fcf4a107f6371dc5834f648b762245dc8fc18d4eae406a17f5d380a81240
  scripts/release_pod3_frozen_reset_once.py
69ddd9373593353fce14d5a3f163e2f83b59f0b25a28bb9c712472051973e6ec
  scripts/check_pod3_frozen_reset_release.py
```

The read-only PCAL brackets use the unchanged C-0 sources:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py
9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py
```

No source is copied persistently onto the Pod. As in the accepted live runs,
the exact helper is supplied to target Python over owner SSH; raw stdout and
metadata stderr land only in a protected laptop directory created with
`umask 077` in that same shell.

## Authorization Boundary

There are two explicit pause points.

### R0-P — Fresh Receive-Only Pre-Bracket

R0-P requires its own fresh physical report and authorization for one
unchanged C-0 state read followed by one unchanged A-0 capture. It performs
no register-data write and no UART transmission. As previously reviewed,
C-0's combined I2C reads carry only one-byte register selectors and cannot
construct a register-data write.

Acceptance requires:

- the exact A-0 source and checker hashes above;
- the expected approximately `6–7 W` idle physical state;
- bottom fan on, no pump/water motion, no leak, heat, smell, or abnormal
  sound;
- hydraulics connected and reservoir installed, but the drained loop still
  unprimed and not pressure-tested;
- a clean, synchronized worktree and strict owner SSH;
- unchanged boot ID and monotonic uptime;
- PCAL state still `fd 7f fd 77`;
- A-0 mechanical acceptance and exact termios restoration;
- `A0_PROTOCOL_OUTCOME=positive-framed-application-stream`;
- at least two complete CRC-valid application frames, with fresh recurring
  application telemetry present;
- UART driver `tx` unchanged;
- driver `rx` delta at least equal to `A0_BYTES`, with any bracket excess
  recorded; and
- no new nonzero framing, parity, break, or overrun counter.

After R0-P, stop. Do not infer authorization for R-0 from a passing passive
capture.

R0-P is a temporally local precondition, not a reusable checkpoint. R0-P and
R0-W must occur in the same continuously attended session, with R0-W begun
promptly after the R0-P result is accepted. The R0-P baseline expires if:

- the Pod is power-cycled or reboots;
- the Pod, hydraulics, carrier, or control wiring is disturbed;
- owner SSH or the laptop-to-Pod link drops;
- the operator leaves the setup unattended; or
- a significant review delay prevents treating the two gates as one
  continuous attended session.

After any such event, do not carry the earlier stream proof forward. Obtain a
fresh physical report and separate authorization, then repeat R0-P before
considering R0-W.

### R0-W — One Reset-Hold Write Plus Mandatory Read-Only After-Bracket

Only after R0-P passes, obtain another fresh physical report and separate
explicit authorization for exactly one R-0 invocation. That authorization
includes the mandatory post-write read-only A-0 evidence capture, but no R-1
or other hardware write.

Immediately before R-0:

1. confirm the smart-plug cutoff is reachable;
2. confirm the same idle physical state and no hydraulic motion;
3. record boot ID, uptime, PCAL state, and Frozen UART counters;
4. reverify the exact A-0, R-0, and C-0 source hashes; and
5. require that no vendor hardware process owns I2C or the Frozen UART.

Execute `hold_pod3_frozen_reset_once.py` exactly once. It must:

```text
pre:          fd 7f fd 77
latch-only:   fc 7f fd 77
held reset:   fc 7f fc 77
```

The laptop checker must pass the exact 12-byte evidence and metadata. Never
retry after any failed, short, ambiguous, or interrupted I2C outcome.

Unless a physical hazard requires immediate power removal, run the unchanged
180-second A-0 capture after R-0 while reset remains held. Record fresh UART
counters around that capture and run the unchanged A-0 checker.

## Pre-Committed Result Interpretation

R-0 functional halt acceptance requires all of:

- exact R-0 checker pass and final PCAL state `fc 7f fc 77`;
- unchanged Linux boot ID and monotonic uptime;
- post-R-0 A-0 helper exit `0`;
- `A0_BYTES=0`;
- `A0_PROTOCOL_OUTCOME=negative-no-bytes`;
- post-capture UART `tx:+0 rx:+0`;
- no new UART error counter;
- restored termios and closed UART descriptor;
- no pump, water movement, TEC/high-power draw, valve action, leak, heat,
  smell, clicking, or other physical hazard. Fan and LED changes are
  classified separately below and are not hidden inside this criterion.

The zero-byte observation is meaningful because R0-P proves that the same
link was carrying a fresh autonomous application stream immediately before
the reset hold.

Any post-R-0 byte is a stop-and-review result, not an automatic failure and
not an automatic success:

- one or more complete application frames means the functional halt is not
  established;
- an incomplete or unparsable fragment may be a boundary/FIFO artifact, but
  a sequential post-reset capture cannot prove that attribution; and
- raw bytes, metadata, counters, and timing must be retained without
  re-running R-0.

This is deliberately stricter than assuming every partial frame was cut by
reset. The accepted A-0 checker reports a trailing partial only after it has
first established a two-frame lock. A fragment encountered after opening on
an already-held-reset line may instead produce no lock and a protocol-invalid
result.

Classify and record the fan result separately:

- `stops` supports—but does not by itself prove—a default-off fan output;
- `unchanged` may indicate a latched output or an independently controlled
  fan;
- `faster` is direct evidence that at least one external driver does not
  default off when its MCU control is undriven; and
- `other` requires the exact observed behavior to be retained.

A non-stopping fan does not turn otherwise conclusive PCAL plus UART evidence
into a failed MCU-halt run. It does block treating R-0 as a proven
loaded-actuator stop. Keep reset held, retain the fan and LED observations,
and stop for review. Even a stopping fan proves only that fan's observed
idle-reset behavior; it does not generalize to a pump, TEC bridge, valve, or
latching load. The separately gated pump-active R-0 characterization remains
required before TEC actuation or unattended control.

Wattage remains a hazard tripwire rather than a fan/reset confirmation. A
rise above the existing approximately `20 W` abort threshold, any pump or
water motion, unexpected heat, leak, smell, or other physical hazard means
cut smart-plug power immediately. Filesystem recovery is preferable to
hesitating during a physical hazard.

## Held-State And Recovery Boundary

R-0 intentionally leaves Frozen held in reset. Do not automatically execute
R-1.

After result review, R-1 requires its own authorization. It releases P0_0 to
input/high-impedance and parks the latch high, returning PCAL state to:

```text
fd 7f fd 77
```

Frozen then starts in bootloader mode because auto-jump is disabled. A dark
telemetry stream between R-1 and later mode proof/firmware transition is
expected. R-1 must not automatically Ping or jump; those remain separately
authorized uses of already-reviewed helpers.

If whole-Pod power is removed while reset is held, the volatile expander
returns to the documented cold state. That releases reset but disables the
communications gate. The cold-start enable, Ping, and firmware-transition
chain must then be re-established deliberately; no command is sent
automatically.

## Evidence And Custody

All new raw captures and reset evidence stay in a `0700` volatile laptop
directory with `0600` files. Raw application traffic remains outside Git
because it may carry device identity. After result acceptance, preserve the
complete bracketed evidence on `POD3BACKUP` under a separate laptop-only
authorization before deleting volatile source data.

## R0-P Live Result

Exactly one separately authorized R0-P invocation is complete and passed:

- C-0 returned exact state `fd 7f fd 77` with zero register-data write;
- A-0 captured `5,970` bytes across `169` CRC-valid frames;
- the checker classified a fresh positive application stream;
- the independent kernel bracket reconciled exactly at
  `tx:+0 rx:+5970`;
- boot ID remained unchanged, uptime advanced monotonically, and all UART
  error counters remained zero; and
- the immediate physical report remained stable at `6 W` with no
  abnormality.

Read `notes/pod3-r0p-prebracket-result-20260728.md`. R0-P is consumed and
independent result review passed; see
`notes/claude-review-5d5a927-r0p-disposition-20260728.md`. At that
checkpoint R0-W still required a fresh physical report and explicit
authorization. The temporal-continuity expiry rules above remained binding.

Exactly one later R0-W invocation passed its mechanical, zero-byte,
kernel-counter, and physical gates. At R0-W completion, Frozen remained held
in reset at `fc 7f fc 77`; the bottom fan stopped and no hydraulic or
physical abnormality occurred. Read
`notes/pod3-r0w-idle-reset-hold-result-20260728.md`. Independent result
review passed; see
`notes/claude-review-24bc8fc-r0w-disposition-20260728.md`. R0-P/R0-W
protected-evidence custody subsequently passed, followed by exactly one
separately authorized R-1 release-and-park PASS. See
`notes/pod3-r0p-r0w-second-copy-result-20260728.md` and
`notes/pod3-r1-reset-release-result-20260728.md`. No Ping or firmware
transition is inferred.

## Review Questions

1. Is preserving A-0's fixed 180-second/no-argument boundary preferable to a
   new short-duration helper?
2. Does R0-P prove a fresh application stream without carrying authorization
   into R0-W?
3. Do exact PCAL readback, zero post-reset UART bytes, and driver counters
   establish the MCU halt while fan/LED observations remain a separate
   external-output characterization?
4. Is treating every nonzero post-reset result as review-required the correct
   boundary for possible FIFO/truncated-frame artifacts?
5. Are wattage confirmation and wattage hazard-tripwire roles separated
   correctly?
6. Is leaving reset held and requiring separate R-1, Ping, and firmware
   transition authorization the correct recovery boundary?
7. Is any blocking correction required before R0-P or R0-W may receive a
   separate live authorization?

Nothing in this packet authorizes R0-P, R0-W, R-1, UART/I2C access, a power
change, prime, pump, target, TEC, or Home Assistant control.
