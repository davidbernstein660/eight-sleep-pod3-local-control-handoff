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
The non-actuating target systemd-247 checker/unit remains the next live
gate. The reviewed three-file executor reached the real checker after its
exact outer root/p3 preflight passed. The checker failed closed on a
duplicate assumption about how the transformed private namespace renders
the active root. Cleanup passed. The current offline candidate removes only
that duplicate representation check, retains exact outer root and inner p3
checks, and passed focused independent review. That review grants no retry
authority.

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
