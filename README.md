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

The permanent runtime is stock Frank as the only MCU/UART owner, one small
local socket-to-MQTT bridge, the existing Mosquitto broker, and Home
Assistant's native MQTT discovery. The bridge binds/listens on a private
`/run` socket and Frank connects to it. Prime/cancel is included in the
first release.

The direct-UART prime path is retired after its parser rejected valid HDLC
byte stuffing. The raw capture nevertheless proved normal cancel and inactive
prime state. Future control uses Frank only.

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
started. The diagnostic correction in commit `29bf4e3` passed review.

A later retry exposed that the monolithic commissioning runner was not
repeatable: it preserved the installed files after failure and then required
them to be absent on its next preflight. That runner is retired for recovery.
The one-time installation is already present; repeatable operation now uses
the installed units directly. The next target action is a separately
authorized, read-only previous/current-boot bridge-journal capture. No MQTT
or actuator control is installed yet.

No further target action or deployment is authorized by these documents.
Pod power state is not currently confirmed and must be explicitly
reconfirmed before later target contact. The earlier roughly 40-second prime
was incomplete, so do not infer that the water loop is fully drained or
fully primed.

## Repository Integrity

`MANIFEST.sha256` covers the retained handoff files. Run:

```bash
sha256sum --check --quiet MANIFEST.sha256
```

The proprietary stock binaries and captured device artifacts used in the
forensic sweep are not committed here.
