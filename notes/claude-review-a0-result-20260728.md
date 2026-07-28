# Independent Review — A-0 Result — 2026-07-28

## Disposition

**RESULT ACCEPTED. NOTHING FURTHER AUTHORIZED.**

The independent reviewer accepted the mechanical, UART-counter, protocol,
and physical evidence in
`notes/pod3-a0-passive-application-capture-result-20260728.md`.

## Accepted Evidence

- the kernel UART counter recorded `tx:+0`;
- `rx:+5981` exactly equaled the helper's `A0_BYTES=5981`;
- the opening and closing fragment counts were both zero;
- all `169` frames were complete and CRC-valid;
- there were no diagnostic or opcode-`0x41` shape errors;
- the communications gate and Linux boot identity remained unchanged; and
- the attended physical state remained approximately `6 W`, with only the
  expected low bottom fan and no hydraulic motion, leak, or abnormality.

This independently accepts A-0 as one completed receive-only experiment. It
does not authorize a repeat, query, prime, target, reset, service start, or
other command.

## Physical Corroboration Of Temperature Decode

The decoded ranges were:

```text
left:      25.81 C
right:     25.56 .. 25.62 C
heatsink:  25.87 .. 25.93 C
```

All three channels were within `0.37 C` across their complete observed
ranges. That is the expected signature of three sensors near mutual thermal
equilibrium with ambient on an idle, open-bench hub whose TECs were off.
Together with the firmware diagnostic `0 reads failed out of 1200`, this is
strong physical corroboration of the offsets, big-endian centidegree decode,
and current sensor operation.

It is not treated as mathematical proof of every field semantic. Independent
channels can share references or processing, and the remaining metadata
bytes are still unresolved.

## Constant Left Channel

All 18 left values were exactly `2581`. Right and heatsink each occupied two
values separated by six centidegrees; right changed three times and heatsink
once.

This is a follow-up signal, not a fault declaration. A stable thermistor can
remain in one quantization bin, and zero variance by itself must not mark a
channel unavailable. Before closed-loop thermal control:

- re-examine the channel during a longer observation or a separately safe,
  naturally changing thermal condition;
- use receipt time of new CRC-valid frames as the primary freshness signal;
- add plausible-range, rate-of-change, and cross-channel checks;
- do not use the unresolved final byte as a sequence counter until its
  behavior is decoded; and
- distinguish “new frames with an unchanged reading” from “no new frames.”

Persistent nonresponse to an expected benign thermal change would be
meaningful. Eighteen identical ambient readings alone are not.

## Cadence And Periodic Bundle

Offline inspection of the retained raw capture found this exact binary
opcode order repeated 18 times:

```text
0x41 -> 0x54 -> 0x55 -> 0x53
```

Across the 180-second window, this supports a nominal ten-second telemetry
set cadence. The capture did not timestamp each frame, so it does not prove
exact inter-frame timing or jitter bounds.

Sanitized variability inventory:

```text
opcode  count  length  distinct payloads
0x41       18       9                  9
0x53       18       9                  1
0x54       18      22                  1
0x55       18      46                 10
```

Only `0x55` varied among the three unresolved families, at payload positions
22, 23, 24, 25, and 45. That makes it a leading dynamic-status candidate,
not a decoded state packet.

Pinned OpenSleep source names `0x53` a heartbeat but expects a three-byte
payload. This exact application emitted nine-byte `0x53` payloads. The local
firmware trace establishes only that `0x53` is constructed MCU-to-host at
roughly ten-second cadence. Third-party field names and shapes therefore
remain hypotheses for this firmware build:

<https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/packet.rs>

## TEC Visibility Boundary

Human-readable TEC diagnostics appeared once, while pump and fan diagnostics
appeared in each periodic set. This does not yet establish that passive
telemetry cannot observe TEC state:

- the text may be startup- or event-driven;
- one of the periodic binary families may carry TEC state; and
- no accepted observation exists with a TEC active.

Resolve the binary families offline as far as the exact firmware supports.
Later compare passive state against a separately authorized, safely
instrumented actuation only after prime, flow, off/reset, and temperature
interlocks are accepted. Do not add a query merely to fill this gap.

## Raw-Evidence Custody

The raw A-0 directory initially held the only copy of the material needed to
develop and test the Stage 2 parser. The separately authorized copy is now
complete: all 33 files have byte-identical, permission-preserving custody on
unmounted, kernel-read-only `POD3BACKUP`, including a post-unmount read-only
reread. The raw bytes remain excluded from Git and cloud storage. See
`notes/pod3-a0-second-copy-result-20260728.md`.
