# Eight Sleep Pod 3 Local Control

This private repository is the sanitized handoff for a local-control project
on an Eight Sleep Pod 3.

## Read These Files

1. `START_HERE.md` — current source of truth, safety record, and exact next
   sequence.
2. `docs/frank-local-control-plan.md` — independently verified Frank design
   and implementation gates.
3. `NEXT_PHYSICAL_STEPS.md` — short live-work boundary.

`SESSION_PAUSE_STATUS.md` is a compact compatibility handoff. Other files
under `docs/` and `notes/` are retained evidence or superseded design
history unless one of the current files links to them. Do not infer the
current plan from an old review packet.

## Current Direction

The permanent hybrid runtime keeps stock Frank as the only MCU/UART owner.
An owner bridge binds/listens on a private `/run` socket, Frank connects to
it, and a separate unprivileged process carries confirmed state and bounded
commands over the existing Mosquitto broker to Home Assistant's native MQTT
entities.

The direct-UART prime path is retired after its parser rejected valid HDLC
byte stuffing. The raw capture nevertheless proved normal cancel and inactive
prime state. Future actuation uses Frank only. A physically receive-only J10
tap remains a release-2 measured-telemetry candidate and does not share UART
ownership.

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
imports. The target still needs the new core installed.

The monolithic installer and bridge diagnostic are retired. The next
candidate had been one installed-system command-14 transaction, but
independent review found blocking cleanup, evidence, freshness, process, I2C
proof, and test defects. It must be hardened and re-reviewed offline before
any live authority is considered. No MQTT or actuator control is installed.

At current HEAD `c2a250d`, 567 named tests pass and `MANIFEST.sha256` covers
308 entries. Only 74 tests cover the active Frank path; the runner's nine are
static assertions. `tests/verify_pod3_frank_systemd.sh` currently exits zero
with `SKIP` because its retained stock-root fixture is absent, so it is not a
passing unit-graph result.

Command 14 exposes current/effective and target *levels*, not measured side
temperatures. Release 1 will expose the documented level-derived value in
Home Assistant with explicit labeling and a native-level sensor. Release 2
will substitute measured display-only temperatures after a separately
reviewed telemetry path is proven.

No further target action or deployment is authorized by these documents.
The Pod is powered on but must be power-cycled before commissioning to
restore the fixed hardware initializer's cold PCAL preimage. The earlier
roughly 40-second prime was incomplete, so do not infer that the water loop
is fully drained or fully primed.

The current live Linux root is a non-persistent `/cow` overlay. Preserve new
work in small reviewed commits and push promptly, or move the working tree to
persistent storage before a larger change.

## Repository Integrity

`MANIFEST.sha256` covers the retained handoff files. Run:

```bash
sha256sum --check --quiet MANIFEST.sha256
```

The proprietary stock binaries and captured device artifacts used in the
forensic sweep are not committed here.
