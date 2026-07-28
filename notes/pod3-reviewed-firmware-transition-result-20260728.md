# Pod 3 Reviewed Firmware-Transition Result — 2026-07-28

## Disposition

**FULL RESULT ACCEPTANCE AND SECOND-COPY CUSTODY PASSED.**

Exactly one separately authorized, checkpoint-bound firmware transition ran.
No repeat Ping, reset, prime, pump, water command, thermal target, TEC
command, service start, power cycle, or follow-on UART/I2C action ran.

Independent evidence review passed after a separate parser consumed all
`1,309` bytes and reconciled every frame and counter. See
`notes/claude-review-7e072f7-firmware-transition-result-disposition-20260728.md`.
Verified second-copy custody subsequently passed; see
`notes/pod3-reviewed-firmware-transition-second-copy-result-20260728.md`.
The volatile laptop tree is no longer the sole copy.

## Authorized Preconditions

Immediately before authorization, the owner reported:

- `POD3BACKUP` physically removed;
- hydraulics connected and secure;
- reservoir installed and filled;
- the deliberately drained loop still unprimed;
- approximately `6 W`;
- fans and indicators steady;
- no pump or water motion, leak, heat, smell, abnormal sound, or other
  abnormality;
- smart-plug cutoff ready;
- no Pod power cycle or reset since the accepted Ping;
- no intervening UART action; and
- a freshly renewed four-hour owner-key agent window.

The local preflight independently recorded no removable `POD3BACKUP` block
device, a live signature from the protected local public-key path, a
hash-pinned known-hosts file, clean `HEAD == origin/main`, and a passing
repository manifest.

## Exact Invocation

Repository checkpoint:

```text
1a8070fbe156af66363ad9adb405d66cdb63ae0e
```

Exact command:

```text
python3 scripts/run_pod3_bracketed_firmware_transition_once.py \
  --execute-one-reviewed-firmware-transition
```

Protected evidence:

```text
/run/user/1000/pod3-transition-live.0gznk2j0
directory mode/owner: 0700 / 1000:1000
regular files:        66
regular-file bytes:   31,017
all file modes/owner: 0600 / 1000:1000
```

Exactly one `pod3-transition-live.*` directory exists. Its 65-entry embedded
manifest verifies every other file.

Anchors:

```text
5da24f78bf7b46e79dd50887b7c3b6674fb0c3aa54299d9d6e85a6f87f9c4f17  STATUS_SUCCESS
489ff4c1fed156c110779624849524f0c65af184d7931fa05e3705801aef165e  evidence-hashes.txt
96d85c7a3e5a38b56449396ee14f7fcf583c2296c28ff9958dc3f96876829873  05-transition.stdout
3c63d8c7b1655a2207bfb60622f2017b9a517bcae284e10e2f25818e57018044  05-transition.stderr
dca8dff16c65e153bbe923f030b69289ced0e627404331917b2689f86ca41f2d  05-transition-checker.stdout
```

All eight fixed remote invocations and all three local checker invocations
exited zero. Each remote argv record contains the SSH destination exactly
once; local checker records contain none. No stray command occurred.

## One Transition

The helper made exactly one write call containing exactly five bytes:

```text
T1_TRANSITION_TRANSMIT_STATE=one-complete-write
T1_TRANSITION_WRITE_CALLS=1
T1_TRANSITION_WRITE_BYTES=5
```

The kernel counters independently reconcile:

```text
before  tx:33 rx:14486
after   tx:38 rx:15795
delta   tx:+5 rx:+1309
raw response bytes: 1309
RX bracket excess:  0
reviewed ceiling:   1036
```

No framing, parity, break, or overrun fields appeared. Termios restored
byte-for-byte:

```text
before af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
after  af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

There was no retry.

## Independent Raw Reconstruction

A separate local parser consumed all `1,309` raw bytes as exactly 37
complete CRC-valid frames:

```text
valid frames:            37
trailing bytes:          0
accepted 0x90 response:  1
BL jump diagnostic:      1
expected version:        1
expected build:          1
unexpected version:      0
```

The application self-identified at execution time as:

```text
version 1.4.122
build   d5b41de
```

That is not a cryptographic MCU flash readback. It does match the previously
decoded bundled header, the earlier J10 capture, and T-1c.

## State Bracket

PCAL was byte-identical before and after:

```text
fd 7f fd 77
```

The communications gate remained output-low/enabled; Frozen reset remained
input/high-impedance/released. Port 1 was not changed.

Linux state was also stable:

```text
boot ID before/after:
  f88f4d62-8431-4563-bb1e-44d830a4baf6
uptime:
  71745.03 -> 71760.60
unexpected UART owner:
  0 -> 0
```

Frank, DAC, Capybara, and Defibrillator remained masked. The machine mapping
hash stayed exact. The Sensor MCU UART remained untouched at `tx:0 rx:0`.

## Physical Acceptance

The wrapper finished with `STATUS_SUCCESS`. The owner then observed the
bench continuously through five minutes:

| Time | Power | Fans | Hydraulics | Other |
| --- | --- | --- | --- | --- |
| immediate | `6 W` | bottom fan on | no pump/water motion | no abnormality |
| 1 minute | `6 W` | unchanged | unchanged | no abnormality |
| 5 minutes | `6 W` | unchanged | unchanged | no abnormality |

The indicators changed from four steady lights in bootloader to one large
green indicator in application mode. This is retained as a non-gating
observation, not protocol proof.

The `20 W` tripwire never fired. There was no pump sound, water motion, leak,
heat, smell, smoke, clicking, or other abnormal physical behavior.

## Independently Surfaced Diagnostics

Independent raw review found, and a separate filtered local check confirmed,
one each of:

```text
FW: [fdc1004] failed to write config
FW: [capwater] sensor unavailable
FW: tec[right] locked (pump)
```

The FDC1004 line means cap-water unavailability cannot be attributed solely
to the deliberately drained cover. Its cause, persistence, physical
location, and consequence for first-prime safety remain unresolved. It must
be dispositioned in the P-0a design before any P-0b prime authorization.
Receive-only telemetry is not blocked.

The right-TEC diagnostic directly demonstrates one firmware-level pump
interlock in this startup state. It is useful defense in depth, but it does
not prove equivalent coverage for the left TEC, actual flow, every mode, or
every fault path and therefore does not replace the remaining bridge and
deadman gates.

## Current State And Next Boundary

Frozen application `1.4.122` / `d5b41de` is now running behind the enabled
communications gate. The low bottom fan is on. Pumps, water, and TECs remain
inactive. The hydraulic loop remains deliberately unprimed and has not yet
been pressure-tested.

This is the desired state for receive-only Home Assistant telemetry
development. A bridge can be designed from retained A-0/T-1c evidence and
later validated without priming or actuation.

The complete 66-file/31,017-byte protected evidence tree now has
byte-identical, permission-preserving second-copy custody on unmounted,
kernel-read-only `POD3BACKUP`, including an unmounted filesystem check and
a fresh read-only media reread.

Do not prime yet. FDC1004/cap-water disposition, prime cancel/start source,
the first bounded prime procedure, pressure-leak/refill checkpoints, loaded
R-0 validation, and runtime deadman work remain later gates.

Nothing in this result authorizes another transition, Ping, UART/I2C write,
reset, prime, pump, target, TEC, Home Assistant command path, or power
change.
