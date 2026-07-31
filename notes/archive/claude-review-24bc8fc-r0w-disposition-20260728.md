# Claude Review — `24bc8fc` R0-W Result — 2026-07-28

## Disposition

Claude independently parsed the protected R0-W evidence and returned:

```text
PASS — no blocking correction.
```

This review authorizes no R-1, power cycle, Ping, firmware transition,
prime, pump, target, TEC, service start, UART/I2C access, or Home Assistant
action.

## Independent Reconstruction

Claude independently verified:

```text
a0-post.raw:   0 bytes
A0_SHA256:     e3b0c442...b855, independently confirmed as empty SHA-256
r0.raw:        fd7ffd77 fc7ffd77 fc7ffc77
UART counters: tx:28 rx:14479 at all three snapshots
boot ID:       identical at all three snapshots
uptime:        56894.67 -> 56895.82 -> 57076.89
exit codes:    all eight zero
```

The decisive contrast is the matched experiment:

```text
immediately before reset:  5,970 bytes / 169 frames / 180 seconds
immediately after reset:       0 bytes /   0 frames / 180 seconds
```

The same helper, link, duration, boot, and attended session were used.

## Accepted Conclusions

The review independently accepted:

- exact latch-before-direction state progression with no reset glitch;
- exactly two two-byte data-write transactions;
- zero Port-1 register-data bytes;
- only P0_0 changing;
- no received byte, framing error, parity error, break, or overrun after
  reset;
- no fragment or parser ambiguity because the retained raw file is
  literally empty;
- the stopped fan as direct evidence for that output's idle-reset behavior,
  without generalizing it to pumps or TEC bridges;
- the unchanged LED as a non-gating observation, plausibly independent of
  Frozen; and
- the unchanged approximately `6 W` reading as expected because the bottom
  fan was already below meter resolution.

This establishes the reference signature for the later separately gated
pump-active reset characterization:

```text
Frozen rx counter frozen
zero UART bytes for the complete observation window
fan output de-energized
```

It makes the later loaded test interpretable without claiming that the idle
test already proves loaded pump or TEC behavior.

## Whole-UART Scope Confirmation

The full system snapshots also establish:

- Sensor UART `ttymxc0` / `0x30860000` remained `tx:0 rx:0`; and
- console UART `ttymxc3` / `0x30A60000` remained consistent with the
  previously identified RTS/CTS-capable console node.

Sensor was untouched throughout this experiment. Combined with the prior
counter chain, this independently confirms that live protocol work remained
confined to Frozen.

## State At Review And Subsequent Gate Closure

At this review checkpoint, Frozen remained held in reset, the most inert
powered state available. There was no time pressure. Protected-evidence
custody subsequently completed; see
`notes/pod3-r0p-r0w-second-copy-result-20260728.md`. R-1 remains a separate
source-reviewed gate requiring:

```text
accepted R0-W review
-> verified evidence custody (complete)
-> fresh physical-state report
-> separate explicit R-1 authorization
```

Those R-1 gates subsequently passed. Exactly one R-1 release-and-park
completed and stopped in bootloader; see
`notes/pod3-r1-reset-release-result-20260728.md`. This historical review
authorizes no Ping or firmware transition.
