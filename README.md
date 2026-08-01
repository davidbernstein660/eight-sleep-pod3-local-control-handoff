# Eight Sleep Pod 3 Local Control

This private repository is the sanitized handoff for a local-control project
on an Eight Sleep Pod 3.

## Read These Files

1. `START_HERE.md` — current source of truth, safety record, and exact next
   sequence.
2. `PROGRESS_LEDGER.md` — current sequence position and hash-stamped
   completion history.
3. `docs/frank-local-control-plan.md` — independently verified Frank design
   and implementation gates.
4. `NEXT_PHYSICAL_STEPS.md` — short live-work boundary.

`SESSION_PAUSE_STATUS.md` is a compact compatibility handoff. Other files
under `docs/` and `notes/` are retained evidence or superseded design
history unless one of the current files links to them. Do not infer the
current plan from an old review packet.

Document ownership is deliberate: `START_HERE.md` owns volatile repository
state and the single next action; `PROGRESS_LEDGER.md` owns sequence position
and completion history; `NEXT_PHYSICAL_STEPS.md` owns offline and live gates;
`docs/frank-local-control-plan.md` owns evidence and design; this README owns
navigation; and `SESSION_PAUSE_STATUS.md` owns compact resume context. A
volatile fact should appear only in its owner.

## Current Direction

The permanent hybrid runtime keeps stock Frank as the only MCU/UART owner.
An owner bridge binds/listens on a private `/run` socket, Frank connects to
it, and a separate unprivileged process carries confirmed state and bounded
commands over the existing Mosquitto broker to Home Assistant's native MQTT
entities.

The direct-UART prime path is retired after it lost application framing. Its
root cause is unresolved: the retained helper had both incomplete HDLC
handling and a now-proven pre-raw termios window, and no raw failure stream
was retained. The same window can let the kernel line discipline echo received
bytes even through an `O_RDONLY` descriptor; an input flush fixes the capture
boundary but cannot retract an echo already transmitted. Earlier accepted
captures nevertheless proved normal cancel and inactive prime state, and the
bracketed A-0 run's unchanged driver TX counter proves that run transmitted
zero bytes. It does not prove the source lacked the echo hazard. Future
actuation uses Frank only. A physically receive-only J10 tap remains a
release-2 measured-telemetry candidate and does not share UART ownership.

The exact target identity files are privately preserved outside Git. The
Frank hardware initializer, matching one-write reset helpers, AF_UNIX
listener, privacy-filtered command-14 service, and isolated custom Frank
unit passed focused independent review on 2026-07-31 and were later
installed. The units remain installation-disabled and marker-gated. The
bridge contains no MQTT, prime, stop-prime, or temperature-control adapter.
The target topology and stock-hash gate passed on 2026-07-31.
The non-actuating target systemd-247 namespace probe subsequently passed
all 19 checks and cleaned up exactly. A first real start prepared runtime
and hardware, but the bridge failed before readiness and Frank never
started. A later bridge-only diagnostic exposed the exact cause: target
Python lacks `dataclasses`. Commit `be40028` replaces those records with
immutable `__slots__` classes and removes `decimal`. Its checkpoint passed
558 tests.
A read-only live probe then proved the remaining `enum` and `threading`
imports. Subsequent reviewed transactions installed later pinned cores; the
current target and validation state is maintained in `START_HERE.md`.

The monolithic installer and bridge diagnostic are retired; the monolithic
runner now rejects even its historical execution token before platform
access. The replacement staging owner, installed-system command-14
transaction, sequenced/fresh status format, protected evidence path, and
executable failure harness passed offline review. A later bounded-extension
repair allowed one authorized live transaction to accept a fresh inactive
command-14 status and confirm zero Frank I2C descriptors at the reviewed
boundary before complete teardown. No MQTT or actuator control is installed.
The repository now contains an undeployed, independently reviewed,
installation-disabled privileged control/watchdog Block 1 and an undeployed,
independently reviewed unprivileged MQTT/Home Assistant Block 2. The narrow
real-broker retained-command visibility repair is also independently
reviewed and merged. The combined one-boot deployment and
safety-qualification transaction passed independent offline review at
`324d987`; its final commissioning and HA handoff was merged at `f1bcd5e`
but remains undeployed. None describes the currently installed Pod bridge
or grants deployment/actuation authority.

The current verification state is maintained only in `START_HERE.md`.

Command 14 exposes current/effective and target *levels*, not measured side
temperatures. Release 1 will expose the documented level-derived value in
Home Assistant with explicit labeling and a native-level sensor. Release 2
will substitute measured display-only temperatures after a separately
reviewed telemetry path is proven.

No further target action or deployment is authorized by these documents.
This session does not verify the Pod's power state. A cold power cycle remains
mandatory before any later authorized commissioning transaction to restore
the fixed hardware initializer's PCAL preimage. The earlier roughly 40-second
prime was incomplete, so do not infer that the water loop is fully drained or
fully primed.

## Repository Integrity

`MANIFEST.sha256` covers the retained handoff files. Run:

```bash
sha256sum --check --quiet MANIFEST.sha256
```

The proprietary stock binaries and captured device artifacts used in the
forensic sweep are not committed here.
