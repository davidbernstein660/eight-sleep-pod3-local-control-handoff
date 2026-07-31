# Claude Review — S-0 Result — 2026-07-28

## Disposition

Claude independently read and parsed the protected S-0 evidence rather than
trusting the repository checker.

Disposition: **PASS — S-0 accepted.**

This review authorizes no R-0, R-1, UART or I2C open, prime, pump, TEC, Pod
power change, persistent Pod change, or Home Assistant actuation.

## Independent Raw Reconstruction

Claude's independent parser consumed all `1,111` bytes:

```text
complete CRC-valid frames: 32
bytes consumed:            1111 of 1111
initial fragment:          0
trailing partial:          0
pre-boundary frames:       26
post-boundary frames:      6
straddling frames:         0
opcodes:                   07:18,41:3,53:3,54:3,55:3,c0:2
```

The only two `0xc0` frames were:

```text
c0 00 00 00 0a 8c   start 980    boundary 933    post
c0 00 01 00 0a 8c   start 1038   boundary 933    post
```

No `0xc0` occurred before or across the boundary. The raw SHA-256 and the
independent SHA-256 values for the 933-byte pre-boundary and 178-byte
post-boundary split all matched the helper metadata.

## Invocation, Counter, And Physical Reconciliation

Claude independently accepted:

- one invocation from `17:27:39Z` to `17:28:10Z`;
- `29,298 ms` helper elapsed time plus expected SSH overhead;
- preflight, helper, and checker exit status `0`;
- `tx:10 -> 28`, exactly the reviewed 18-byte write;
- `rx:7398 -> 8509`, exactly the 1,111-byte raw stream;
- zero bracket excess;
- no framing, parity, break, or overrun counters;
- unchanged boot ID and monotonic uptime; and
- the state-specific physical no-op conclusion.

The evidence-permission correction was also accepted. The mode-`0700`
parent prevented non-root traversal while the files briefly carried mode
`0664`; every evidence file is now mode `0600`. The durable rule is that
every shell invocation creating evidence must set its own `umask 077`.

## Cross-Experiment Continuity

A-0's final Frozen counter was byte-identical to S-0's initial counter:

```text
A-0 after:  tx:10 rx:7398
S-0 before: tx:10 rx:7398
```

This proves no unaccounted UART traffic occurred between the two bracketed
experiments on the same unchanged Linux boot. Together, the accepted counter
chain is:

```text
A-0: tx:+0  rx:+5981
gap:  tx:+0  rx:+0
S-0: tx:+18 rx:+1111
```

## Back-To-Back Frame Handling

The two exact acknowledgements began 58 receive-byte positions apart, which
represents at least approximately 15 ms of serial wire time at 38,400 baud.
The raw capture carries byte order, not per-byte timestamps. Both fixed
commands were nevertheless parsed and acknowledged during the single
18-byte write. The earlier concern that this firmware might drop the second
back-to-back frame is closed for this tested state by direct observation.

This does not convert S-0 into a generic multi-command primitive. It only
accepts the exact reviewed two-frame pair.

## Temperature Follow-Up

The three S-0 temperature payloads were:

```text
41 09 92 09 7f 09 a4 09 98
41 09 92 09 85 09 ab 09 98
41 09 92 09 85 09 ab 09 98
```

Decoded centidegrees:

```text
left:      24.50, 24.50, 24.50
right:     24.31, 24.37, 24.37
heatsink:  24.68, 24.75, 24.75
final byte: 152, 152, 152
```

### Final-byte conclusion

The final byte remained `152` while right and heatsink temperatures changed.
It is therefore not a usable per-update measurement counter for this
firmware and must not participate in Stage 2 freshness or loss detection.
This does not prove that it is no counter of any kind; it could still be a
slower counter, status, or unrelated value. Its semantics remain unknown.

Freshness must use arrival of new CRC-valid frames plus monotonic host time.

### Left-channel conclusion

The left channel again showed zero within-capture variance while the other
two channels moved. This reproduces A-0's pattern. It is not a frozen sensor:
the left value changed from `25.81 C` in A-0 to `24.50 C` in S-0, and all
three channels moved together by approximately `1.1–1.3 C` over the longer
interval.

The bounded conclusion is that the left channel may have different
filtering, quantization, or thermal placement. Do not declare it stale merely
because consecutive valid frames carry an unchanged value. Before any TEC
control, require it to respond plausibly during the safe thermal change
created by post-prime water circulation or another separately reviewed
non-TEC observation.

## Closed Gate And Next Stop

S-0's owner command path, active-stream precondition, two-frame handling,
response attribution, and physical idle-state behavior are proven.

Before R-0:

1. copy the protected S-0 evidence to `POD3BACKUP` and verify it;
2. retain the drained-loop refill and no-dry-prime rule; and
3. obtain a fresh physical-state report and separate explicit authorization.

No authorization from S-0 or this review carries forward.

## Subsequent Custody Closure

Under separate laptop-only authorization, the complete protected S-0 tree
was copied, byte- and metadata-verified, and reread from unmounted,
kernel-read-only `POD3BACKUP`. See
`notes/pod3-s0-second-copy-result-20260728.md`.

This closes item 1 above. Items 2 and 3 remain in force, and no live
authorization carries forward.
