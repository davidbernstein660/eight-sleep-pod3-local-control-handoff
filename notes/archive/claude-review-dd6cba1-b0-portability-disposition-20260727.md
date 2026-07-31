# Claude Review Of `dd6cba1` / B-0 Portability Fix — 2026-07-27

## Disposition

**PASS. No blocking correction.**

The owner relayed an independent delta review of commit `dd6cba1`. The review
did not authorize a UART retry.

## Mechanically Confirmed Source Delta

Relative to the previously accepted B-0 source, the production-code change is
confined to two hunks:

1. remove `from dataclasses import dataclass`; and
2. replace `@dataclass(frozen=True)` plus five field annotations with a plain
   `CaptureResult` class using `__slots__` and an explicit initializer for
   those same five fields.

The static test additionally forbids `dataclasses` from returning.

No device, identity, descriptor, termios, timing, byte-bound, ownership,
signal, cleanup, or output-ordering code changed.

## Safety Invariants Reverified

The reviewer mechanically confirmed:

| Property | Corrected source |
|---|---|
| Target open mode | `O_RDONLY` present |
| Descriptor write | absent |
| `TIOCM*`, break, `tcflow`, generic ioctl | absent |
| Fixed target | literal `/dev/ttymxc2` |
| Character-device identity | major 207, minor 18 |
| Duration | fixed 60 seconds |
| Byte limit | fixed 1 MiB |
| Exact termios restoration check | present |
| Raw stdout ordering | only after restoration and close |
| Runtime arguments | all rejected |

The exact corrected hashes matched the incident note:

```text
d90b7e3ebb8306c0c74d53446faf014a4d281468e04c5867ca23f851b9d19a95  scripts/capture_pod3_frozen_passive.py
ec0df946e7b51913d92a97c4544a00a1d9164014db29eb916ce662b08096d855  tests/test_capture_pod3_frozen_passive.py
```

The eleven tests pass, `py_compile` passes, and `MANIFEST.sha256` verifies.

## Semantic Difference Recorded

The old `@dataclass(frozen=True)` prevented reassignment after construction.
The replacement object permits reassignment to its five declared slots.
`__slots__` still prevents adding an unexpected attribute.

This is not semantic identity, and it must not be described as such. It is
accepted because:

- no code mutates a `CaptureResult` after construction;
- the object never crosses an untrusted interface;
- it carries already-captured bytes and metadata only after UART cleanup; and
- none of the load-bearing controls depends on object immutability.

The safety boundary remains the read-only descriptor, structural absence of a
transmit path, fixed identity/limits, exact termios restoration, and
post-close-only stdout.

## Target-Environment Finding

The reviewer accepted the broader import inventory rather than treating the
first missing module as an isolated fix. The live target successfully imported
every remaining dependency, including `json`, `hashlib`, and `typing`, which
can be separate components in a minimal Yocto image.

The corrected exact source also completed a target-side import-only probe and
reached the deliberate argument rejection before any platform or UART access.

Standing rule for future Pod-side Python:

> The presence of `/usr/bin/python3` does not establish that the complete
> standard library is installed. Probe every import on the target before a
> live capability is authorized.

## Empty-Capture Policy

An empty retry remains a mechanically successful result:

```text
no Frozen bytes observed during the fixed 60-second window
```

It does not prove permanent silence or an electrical fault. The historical
first-byte delay included power-up and stock-service startup; later observed
inter-chunk gaps were much shorter. The project will not pre-authorize a
second run. After an empty result, a longer passive observation or B-1 design
requires a new recorded decision.

## Boundary

This PASS closes the corrected-source review gate. It does not authorize:

- the 60-second UART retry;
- a longer or second observation;
- Sensor access;
- any UART transmission;
- a query or actuator frame;
- Frank unmasking;
- Home Assistant/MQTT control; or
- any physical actuation.

The owner must freshly authorize the one fixed B-0 retry. The separate
open-bench/no-hydraulics prohibition remains in force.
