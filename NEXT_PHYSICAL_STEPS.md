# Next Physical Steps

## Current Boundary — 2026-07-31

The namespace gate, persistent installation, bridge diagnosis, target import
surface, and offline compatibility fix are complete. The exact bridge failure
was the target's missing `dataclasses` module. Commit `be40028` removes that
dependency and `decimal`; a read-only live probe subsequently proved `enum`
and `threading` import successfully.

All custom units are stopped and the enable marker is absent. The target still
has the old protocol core. The Pod is powered on, but its PCAL state must be
returned to cold by a power cycle before the fixed initializer runs again.

## Exact Next Sequence

1. Obtain focused review PASS for
   `scripts/run_pod3_frank_installed_command14_once.sh` and its tests.
2. Reconfirm Firewalla isolation and smart-plug access.
3. Power the Pod off, then on, to restore the exact cold PCAL state.
4. Obtain fresh authority for one attended installed command-14 transaction.
5. Stage only the reviewed transaction and core beneath `/run`, verify their
   hashes, and execute exactly once.
6. On PASS, retain the first privacy-filtered status and keep the four
   read-only services active for the MQTT step.
7. On any failure, retain its bounded journal evidence, confirm cleanup,
   power the Pod off, and diagnose only the reported cause.

The transaction must issue no prime, temperature, duration, command-18, or
other actuator request. Its accepted first status has `priming=false` and
both remaining durations equal to zero. It must also prove Frank has no open
`/dev/i2c-1` descriptor.

## After Command 14 Passes

Implement only two deliverables:

1. A Frank control adapter using native levels `-100..100`, bounded thermal
   leases, command-18 stop with inactive confirmation, bounded prime, and the
   independent PCAL reset fallback.
2. Bidirectional MQTT plus native Home Assistant discovery for two climate
   entities and availability/status sensors. The HA adapter owns the documented
   linear conversion between levels and 55–110 °F around 82.5 °F at level zero.

Do not repair or rerun the retired direct-UART prime path.

## Later Refill/Flush Through Frank

Only after command 18 and reset fallback are wired and separately reviewed:

1. fill and keep the reservoir topped up;
2. start prime through Frank for at most 120 seconds;
3. send command 18 and require inactive command-14 state;
4. if normal stop is unconfirmed, assert or confirm the exact PCAL reset-held
   state; and
5. use the smart plug if neither normal stop nor reset hold is confirmed.
