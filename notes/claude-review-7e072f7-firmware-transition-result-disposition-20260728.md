# Claude Review — `7e072f7` Firmware-Transition Result — 2026-07-28

## Disposition

**PASS — RESULT ACCEPTED.**

Claude independently parsed the protected raw response rather than relying
on the result note. This review authorizes no custody write, repeat Ping,
transition, UART/I2C action, reset, prime, pump, target, TEC, service start,
or power change.

## Independent Raw Reconstruction

The response is `1,309` bytes with SHA-256:

```text
96d85c7a3e5a38b56449396ee14f7fcf583c2296c28ff9958dc3f96876829873
```

An independent parser consumed all bytes as 37 complete CRC-valid frames
with no trailing partial:

```text
opcode 0x90: 1
opcode 0x07: 32
opcode 0x41: 1
opcode 0x53: 1
opcode 0x54: 1
opcode 0x55: 1
```

The stream contains exactly one accepted Jump response, one
`BL: Jumping to FW` diagnostic, one application-version line for
`1.4.122`, and one build identifier `d5b41de*`.

Kernel accounting reconciles exactly:

```text
before  tx:33 rx:14486
after   tx:38 rx:15795
delta   tx:+5 rx:+1309
helper response bytes: 1309
RX bracket excess:     0
```

PCAL remained `fd 7f fd 77`, the Linux boot ID was unchanged, all eleven
invocation exit codes were zero, and every checkpoint pin matched. The
running application self-identifies as the same version/build represented
by both the decoded bundled-image header and the original retained J10
capture. This closes the application-build match by execution-time
self-identification, while remaining distinct from a cryptographic MCU
flash readback.

## Startup State

The startup stream reported:

- both pumps off at zero commanded voltage;
- both fans initially at zero RPM;
- solenoid off/closed;
- priming inactive;
- TECs locked; and
- only microamp-scale valve-current diagnostics.

The attended physical watch then observed only the known low bottom fan,
stable approximately `6 W` draw, no pump or water motion, and no leak,
heat, smell, clicking, or other abnormality.

## FDC1004 And Cap-Water Finding

The raw startup stream contains one each of:

```text
FW: [fdc1004] failed to write config
FW: [capwater] sensor unavailable
```

Codex separately confirmed both exact diagnostics in the protected raw
file without displaying the hardware-identity line.

This is stronger and different evidence than “the drained cover contains no
water.” The application reported a configuration-write failure for the
FDC1004 capacitance-to-digital converter and then reported the cap-water
sensor unavailable. Priming cannot be assumed to make that signal available.

The evidence does **not** yet establish:

- the failing physical bus, connector, or component;
- whether the condition is permanent or startup-specific;
- whether the earlier T-1c raw contained the same line;
- whether the sensor is on the cover or base side; or
- whether a carefully bounded first prime can safely proceed without that
  signal.

Before P-0b prime authorization, the P-0a/offline design must disposition
this finding. At minimum, it must compare any available earlier retained
evidence, map the sensor and its expected role, and avoid treating cap-water
availability as a required prime-success signal unless it has first been
shown functional. If the condition remains unresolved, the first-prime
procedure must either remain blocked or explicitly substitute independent
operator-observed reservoir level, pump stop, pressure-leak, and flow
evidence under a separately reviewed safety argument.

This finding does not block receive-only telemetry development.

## Pump Interlock Finding

The raw stream also contains:

```text
FW: tec[right] locked (pump)
```

Codex separately confirmed this exact diagnostic. It is direct evidence
that, in this application startup state, firmware withheld the right-side
TEC path while its pump condition was unsatisfied. That is a valuable
controller-level safety layer below the future Linux bridge.

The evidence is intentionally not generalized to the left TEC, every
firmware mode, actual hydraulic flow rather than pump state, or every fault
path. It remains defense in depth, not a replacement for bridge-side
command leases, valid-temperature and flow gates, bounded targets, local
off behavior, loaded-stop tests, and the independent smart-plug backstop.

## Other Bounded Findings

The first opcode-`0x41` frame carried all-zero temperatures and zero
metadata before sensor settling. This is compatible with startup evolution
and reinforces that the slowly advancing final byte is not a per-update
freshness field. Stage 2 freshness must continue to use receipt time and
CRC-valid frame cadence.

One hardware-information diagnostic contains device identity. The raw
capture therefore remains outside Git in protected storage; this review
does not reproduce that content.

## Current Boundary

The transition result is independently accepted. Frozen application
`1.4.122` / `d5b41de` remains running with autonomous telemetry, the
communications gate enabled, and no hydraulic or thermal actuation.

Second-copy custody of the protected transition evidence remains the sole
durability gate. After separately authorized custody, receive-only
Home Assistant telemetry work may proceed without priming. Prime remains a
later, separately reviewed path and now carries the FDC1004 finding as an
explicit design input.
