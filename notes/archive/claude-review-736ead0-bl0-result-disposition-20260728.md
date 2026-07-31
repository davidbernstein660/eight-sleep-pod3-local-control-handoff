# Claude Review — `736ead0` BL-0 Result — 2026-07-28

## Disposition

**PASS — BL-0 RESULT ACCEPTED.**

Claude independently parsed the protected evidence rather than relying on
the result note.

## Independent Verification

```text
a0.raw:             0 bytes
A0_SHA256:          e3b0c442...b855
A0_ELAPSED_MS:      180048
A0_STOP_REASON:     timeout
c0-before.raw:      fd 7f fd 77
c0-after.raw:       fd 7f fd 77
UART before:        tx:28 rx:14479
UART after:         tx:28 rx:14479
boot ID:            unchanged
termios before/after: af75bbe6... / af75bbe6...
owner checks:       717
unexpected owner:   none
all recorded exits: 0
directory mode:     0700
non-0600 files:     zero
```

The kernel RX counter did not increment once during the fixed 180-second
open descriptor. This independently corroborates the empty raw capture.

## Stopped Preflight

The separate
`/run/user/1000/pod3-bl0-live.LcOtUpVX` directory contains only preflight
files and `PREFLIGHT_STOPPED`:

```text
reason=evidence-shell-umask-not-explicit
authorization_consumed=no
```

It has no A-0 or C-0 file. No PCAL read or UART capture occurred. The stop is
accepted as the evidence-permission control working before the authorized
operation.

## Extra SSH Request

The unintended request is bounded by independent chronology:

```text
20:43:19.913  uart-after.txt
20:43:20.663  c0-after.raw
~2.15-second window containing the request
20:43:22.813  post-state.txt
```

The literal remote command resolved to an unprivileged command-not-found.
The post-state snapshot—not merely the earlier UART-after file—shows the
same `tx:28 rx:14479` and zero unexpected owners. Every BL-0 device
measurement was complete before the request. The accepted result is
unaffected.

## Required Wrapper Correction Before Ping

The harmless instance revealed a real class defect:

- an SSH destination could land in remote-command position; and
- the request's exit status was not recorded.

Before Ping, replace the ad hoc construction with a reviewed wrapper that:

1. makes it structurally impossible to append a second destination as a
   remote command; and
2. records the exit status of every remote invocation, including commands
   whose stdout or stderr would otherwise be suppressed.

The existing Ping helper's no-argument gate is defense in depth, not a
substitute for correcting the host wrapper.

## Result Meaning

BL-0 establishes:

```text
zero unsolicited UART bytes from the aged, communications-enabled
bootloader across 180 seconds
```

It does not establish general bootloader inertness. Together with C-2 and
C-3, it supports continued use of the existing Ping helper's quiet-input
precondition without redesign.

## Boundary

Evidence custody and the wrapper fix precede Ping. This review authorizes no
removable-drive write, wrapper execution, PCAL/UART access, Ping, firmware
transition, reset, power change, prime, pump, target, TEC, service start, or
Home Assistant action.
