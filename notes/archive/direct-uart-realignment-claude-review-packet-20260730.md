# Direct-UART Realignment — Claude Review Packet

Date: 2026-07-30 UTC

## Authority

Read-only architecture review. No edit, commit, push, merge, service change,
Pod power-up/contact, UART/I2C access, prime, setpoint, MQTT, broker, or Home
Assistant action is authorized.

Canonical decision:

```text
docs/local-control-architecture-realignment-20260730.md
```

Superseding live-preflight finding: p3's kernel read-only flag is
boot-volatile and was observed as `0` while p3 remained unmounted. For fixed
UART-only D-1, the load-bearing gate is that p3 remains unmounted; `RO` is
recorded as evidence but is not an operation gate. Any older wording below
that requires kernel `RO=1` for D-1 is superseded.

Review the immutable published artifact only. The commit and SHA-256 will be
supplied after owner authorization to publish this documentation.

## Review Questions

### C-1 — Direction

Does the evidence support deferring Frank and finishing direct UART as the
shortest sound path to local attended operation and the later polished HA
product?

Challenge the stated cost comparison. Distinguish the one-shot first
setpoint helper from the still-required permanent single-UART-owner control
service.

### C-2 — p3 and prior hardening

Confirm that the decision correctly preserves:

- masked `persistent-manager.service` and `persistent.mount`;
- unmounted p3, with its boot-local kernel read-only value recorded;
- masked Frank/DAC/Capybara/NATS/cloud/update services;
- Sensor isolation; and
- symmetric hardened A/B slots.

Identify any hidden direct-path dependency on `/persistent`.

### C-3 — Physical sequence

Review D-1 and D-2 against current physical evidence:

- Pod powered off;
- two short primes stopped cleanly;
- later longer prime interrupted by smart-plug power at about four minutes;
- no leak after shutdown; and
- apparent one-side-only circulation remains unresolved.

Should any step precede another before a first fixed near-ambient setpoint?
Block only with a concrete missing stop, mode, hydraulic, or observation
condition.

### C-4 — First setpoint helper

Confirm or challenge adapting the proven exact two-side-disable helper into
one fixed-side, fixed-temperature, literal-only first setpoint helper with:

- fresh application-mode evidence;
- no generic builder or parameter;
- exact `0xc0` acknowledgement;
- fixed observation interval;
- mandatory two-side disable cleanup;
- physical/wattage/temperature observation; and
- smart-plug fallback.

Identify the exact additional wire evidence required before source work.

### C-5 — Permanent architecture

Does the proposed sole-UART-owner driver plus separate read-only telemetry
publisher and command bridge preserve the privacy/capability properties
without recreating the rejected Frank proxy complexity?

Name any completed runtime component that can be reused and any real refactor
the document understates.

### C-6 — Frank deferral

Are the eight listed future Frank questions sufficient to prevent an
accidental p3 mount, Sensor activation, update path, expander conflict, or
A/B asymmetry?

## Disposition

Return `PASS` or `BLOCK`. A block must include a concrete violating sequence,
unsupported platform claim, missing physical gate, or prohibited capability
path. Do not manufacture future-polish coverage requests.

No implementation or live action is authorized.
