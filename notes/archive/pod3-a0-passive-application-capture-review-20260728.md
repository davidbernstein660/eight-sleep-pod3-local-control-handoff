# Pod 3 A-0 Passive Application Capture — Review Packet — 2026-07-28

## Status

**OFFLINE SOURCE REVIEW ONLY. NO UART OPEN, POD CONTACT, QUERY, PRIME,
TARGET, PUMP, TEC, RESET, SERVICE START, OR OTHER LIVE ACTION IS
AUTHORIZED.**

T-1c is complete and independently accepted. Frozen is running application
firmware `1.4.122` / `d5b41de`, communications are enabled at PCAL state
`fd 7f fd 77`, the hydraulics are connected and filled but not primed, and
the attended physical baseline is approximately `6 W` with only the low
bottom fan running.

A-0 asks one narrower question:

> What CRC-valid temperature and hardware-status evidence does the running
> Frozen application emit autonomously during a fixed three-minute window,
> with no host transmission capability?

This is the next information step only. It is not a commissioning action.

## Why This Capture

T-1c received `1,410` unsolicited UART bytes in ten seconds. Its 39 valid
frames included:

- `FW:` diagnostics for temperatures, cap-water, flow, pumps, fans,
  solenoids, priming, TEC locks, and statistics;
- one nine-byte opcode-`0x41` temperature update;
- opcodes `0x53`, `0x54`, and `0x55`; and
- no UART framing, parity, break, or overrun error.

That establishes that a receive-only Home Assistant telemetry component may
be possible. A three-minute sample is long enough to observe repeated update
cycles and distinguish a startup-only line from a persistent state. At the
observed rate it should produce only tens of kilobytes. The hard cap remains
`1 MiB`.

## Exact Proposed Sources

```text
1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py

f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py

5aea4001374f8ec0bd77dac9405b551c76d72a0fb7c422ccf87578814ccebd7d
  tests/test_capture_pod3_frozen_application_passive.py

0ac0c3927c421460731499cf8b8bb9ef99e4fa5a41c898940c1058f63e063b90
  tests/test_check_pod3_frozen_application_passive.py
```

The capture helper is deliberately derived from the already reviewed and
successfully executed B-0 receive-only helper. Its substantive changes are:

- fixed duration `60 → 180` seconds;
- metadata prefix `B0_ → A0_`;
- an exact `capybara.service` mask gate in addition to the Frank mask;
- repeated process-name rejection for both `Eight.Capybara` and
  `frankenfirmware`; and
- application-specific wording.

Its descriptor, termios, ownership, signal, cleanup, and output-ordering
logic are otherwise the proven B-0 shape.

## Capture Capability Boundary

Production invocation accepts no arguments. All relevant values are source
literals:

```text
device:       /dev/ttymxc2
identity:     character device 207:18
sysfs:        .../30880000.serial
driver:       imx-uart
baud:         38400
duration:     180 seconds
byte cap:     1,048,576
root slot:    /dev/mmcblk2p1
```

The helper:

- opens the UART only as
  `O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC`;
- re-verifies the descriptor access mode as `O_RDONLY`;
- contains no `os.write`, `ioctl`, break, flow-control, subprocess, packet
  builder, opcode, I2C, GPIO, `systemctl`/unit-state mutation, or firmware
  path;
- confirms `frank.service` and `capybara.service` are exact `/dev/null`
  masks;
- rejects a running `frankenfirmware` or `Eight.Capybara` executable;
- rejects any other process or unexpected self-descriptor holding the
  Frozen character device before open, after open, during every poll, and
  after close;
- restores termios byte-for-byte on normal, error, and signal paths;
- treats restoration or close failure as failure; and
- retains bytes in memory until termios restoration and descriptor close
  have both completed, then emits raw bytes on stdout.

For A-0, unlike every transmit-capable helper, the kernel access mode and
source-code absence independently exclude UART transmission.

Prior DTS evidence remains applicable: Frozen's UART node exposes RX and TX
only, with no RTS/CTS, DTR/DSR, reset, or BOOT0 mux. Opening the descriptor
cannot toggle an MCU reset or boot-select line.

## Already-Active Stream Boundary

Unlike T-1c, A-0 begins while application diagnostics are already flowing.
The first byte may therefore be in the middle of a frame.

The checker uses this fixed rule:

1. allow at most `258` unverified opening bytes, the maximum remainder after
   opening one byte into a `255 + 4` byte frame;
2. synchronize only where a candidate frame and the immediately following
   frame are both complete and CRC-valid, choosing the earliest such pair;
3. require every complete frame after synchronization to begin with `0x7e`,
   have a consistent one-byte payload length, and pass
   CRC-CCITT with initial value `0x1d0f`;
4. never re-synchronize past a post-lock non-frame byte or bad CRC;
5. require at least two complete valid frames; and
6. allow one final incomplete `0x7e` frame as a closing-window artifact.

The opening fragment is explicitly not claimed as valid traffic. A damaged
first frame could be absorbed into that boundary, because it is
indistinguishable from opening mid-frame. Everything after synchronization
is strict.

The two-frame lock deliberately favors under-reporting over accepting a
random CRC coincidence as telemetry. At result review,
`A0_INITIAL_FRAGMENT_BYTES` must also receive a sanity check against the
complete frame lengths observed later in the same capture. If it is large
enough to plausibly contain one or more complete frames, inspect that raw
prefix manually in protected volatile storage and do not call the inventory
exhaustive. The checker never validates or inventories those opening bytes.

A nonempty capture with no bounded two-frame synchronization or any
post-lock framing/CRC error is protocol-invalid. An empty capture can be
mechanically valid but is reported as `negative-no-bytes`.

## Temperature And Diagnostic Inventory

The checker never prints diagnostic text. It reports counts, frame indices,
opcodes, and numeric ranges only.

For exact nine-byte opcode-`0x41` payloads it records the three unsigned
16-bit big-endian temperature fields, error byte, and wrapping counter using
the structure independently recorded from pinned opensleep source:

```text
41 LL LL RR RR HH HH EE CC
```

The checker calls those fields centidegrees because that is the documented
encoding, but does not turn them into a health verdict. It distinguishes:

- no temperature update;
- only all-zero temperature fields;
- nonzero temperature fields;
- mixed zero and nonzero updates; and
- a known-opcode shape anomaly.

It also counts, without interpreting values:

- `[temps]`, `[capwater]`, `[flowrate]`;
- left/right pump;
- top/bottom fan;
- solenoid and float valve;
- priming;
- left/right TEC and `temp_invalid`;
- heartbeat opcode `0x53`; and
- complete-word `fault`, `failed`, and `unavailable` diagnostics.

The raw capture remains the authority for later offline protocol work. It
may contain hardware identity such as a serial number, so it remains in
protected volatile laptop storage and outside Git. Only count-only
acceptance output may enter the repository.

## Pre-Committed Interpretation

No A-0 outcome authorizes a command.

- Nonzero temperature fields are promising telemetry evidence, not by
  themselves permission to energize a TEC.
- No update, only-zero updates, a nonzero error byte, or a shape anomaly
  keeps every TEC/target command blocked.
- Persistent cap-water or flow `unavailable` does not prove dry or zero
  flow, and does not create the impossible prerequisite that an unprimed
  loop must already show flow before its first bounded prime.
- A receive-only application stream carrying useful status supports a
  structurally non-actuating Home Assistant telemetry process.
- Actuation remains a separate component, process, review boundary, and
  commissioning stage.

The first prime still requires a reviewed normal off/disable path, a
reset/hold fallback, short fixed intervals, reservoir/refill checkpoints,
physical flow and leak observation, and no automatic restart. Temperature
telemetry remains mandatory before any TEC command.

## Proposed Live Procedure After Review

No part of this section is authorized yet.

1. Require the exact source hashes and a clean synchronized worktree.
2. Obtain a fresh physical report: approximately `6 W`, expected fan/LED
   state, no pump or water movement, no leak, no heat/smell/clicking, and
   hydraulics still connected.
3. Read the already-reviewed C-0 PCAL state before capture; require
   `fd 7f fd 77`.
4. Record boot ID, uptime, and the Frozen IMX-UART counter line.
5. Execute the fixed A-0 helper exactly once over SSH, with raw stdout and
   metadata stderr landing only on the laptop.
6. Do not transmit, query, prime, target, reset, or start a service.
7. Read C-0 state, boot ID, uptime, and UART counters again.
8. Require PCAL and boot ID unchanged, uptime monotonic, UART `tx` unchanged,
   and no new nonzero framing/parity/break/overrun counter. Compute and
   record the UART-driver `rx` delta, require it to be at least `A0_BYTES`,
   and report `rx_delta - A0_BYTES` as bracket excess.
9. Run the laptop checker and stop for interpretation and independent result
   review.

The driver-counter snapshots bracket more than the helper's exact
open-to-close interval: bytes may arrive between the first snapshot and
UART open, or between UART close and the second snapshot. Therefore a
positive bracket excess is not, by itself, proof that the helper dropped
bytes. It is a prompt to inspect timing and the strict parser result,
especially if the capture is otherwise ambiguous. Under the reviewed
single-owner, previously closed-UART precondition, `rx_delta < A0_BYTES`
would contradict the expected accounting and is a stop-and-review result.

Signal interruption is a handled failure that restores termios and closes
the descriptor. Any unexpected pump, water movement, leak, high power,
abnormal heat/smell/smoke, clicking, or aggressive fan behavior remains a
physical stop condition even though A-0 has no transmit path.

## Offline Verification Completed

- `python3 -m py_compile`: pass for both scripts and both tests;
- helper tests: `12/12` pass;
- checker tests: `14/14` pass;
- source scan: zero UART write, generic ioctl, subprocess, packet-builder,
  I2C, or runtime-argument path in the capture helper;
- prior T-1c raw regression: `39` frames, zero opening/trailing fragment,
  all CRC-valid, with the same all-zero opcode-`0x41` observation recorded
  in the accepted transition result; and
- `git diff --check`: pass.

## Review Questions

1. Does the helper remain structurally incapable of UART transmission?
2. Are the exact device, slot, mask, process, and ownership gates sufficient
   for a passive capture in the current live state?
3. Is the three-minute/one-MiB bound proportionate to the observed stream?
4. Is the `258`-byte opening-fragment bound arithmetically exact?
5. Does synchronization refuse to hide any error after the first accepted
   frame?
6. Does requiring two immediately consecutive complete CRC-valid frames
   materially harden synchronization without hiding a later error?
7. Is one incomplete final frame the right fixed-window boundary treatment?
8. Does the checker keep raw numeric temperature evidence separate from a
   health or actuation conclusion?
9. Does count-only output avoid leaking serial-bearing diagnostics into Git?
10. Are the cap-water/flow and initial-prime conclusions separated without
    weakening the TEC temperature gate?
11. Is any additional correction required before a separate physical-state
    report and single-run authorization?
