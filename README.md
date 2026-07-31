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

The exact target identity files are now privately preserved outside Git.
The fixed Frank hardware initializer and matching one-write reset
hold/release helpers passed focused independent review on 2026-07-31. An
offline AF_UNIX listener/session manager with a privacy-filtered,
command-14-only public surface also passed focused independent review. The
reviewed offline packet now adds the exact volatile identity/run-info tree,
an installation-disabled command-14-only service, and an isolated custom
Frank unit. It contains no MQTT, prime, stop-prime, or temperature-control
adapter. The target topology and stock-hash gate passed on 2026-07-31.
The non-actuating target systemd-247 namespace probe subsequently passed
all 19 checks and cleaned up exactly. The next live milestone remains an
attended command-14-only Frank commissioning retry, but it is not currently
authorized. Runtime and hardware initialization succeeded, but the bridge
failed before readiness and Frank never started. Cleanup passed and the Pod
was powered off. A two-change diagnostic delta now preserves the bridge
exception and journals all four custom units; it awaits focused review. No
MQTT or actuator control is installed yet.

No further live action or deployment is authorized by these documents.
Pod power state must be explicitly reconfirmed before later live work. The
earlier roughly 40-second prime was incomplete, so do not infer that the
water loop is fully drained or fully primed.

## Repository Integrity

`MANIFEST.sha256` covers the retained handoff files. Run:

```bash
sha256sum --check --quiet MANIFEST.sha256
```

The proprietary stock binaries and captured device artifacts used in the
forensic sweep are not committed here.
