# Session Pause Status

## Checkpoint — 2026-07-31

The read-only reset sweep, topology/provenance capture, and final target
namespace probe are complete. The probe passed all 19 checks and cleaned up
exactly. A later commissioning start installed the reviewed persistent
files, prepared runtime, and initialized hardware successfully, but the
bridge exited before readiness and Frank never started. Cleanup stopped
every custom unit and removed the marker; it intentionally retained the
installation. No actuator command ran.

Commit `29bf4e3` then preserved the bridge error and all four journals and
passed focused review. Its authorized retry reached only remote preflight
and changed no project file, marker, service, hardware state, or command
because the runner incorrectly required its own retained installation to be
absent. The commissioning runner is retired for recovery; do not add
fresh/retry modes.

The current source of truth is `START_HERE.md`; detailed Frank evidence is
in `docs/frank-local-control-plan.md`.

The selected path is:

```text
stock Frank --connects--> private /run socket <--listens-- minimal bridge
                                                            |
                                                            v
                                 Mosquitto <-> Home Assistant discovery
```

Prime/cancel is in the first release. The custom Home Assistant component
and prior direct-UART telemetry architecture are parked.

The direct-UART path is retired. In the latest authorized attempt its parser
misclassified valid HDLC byte stuffing as corruption, while independent
de-stuffing proved 57/57 CRC-valid frames and a normal confirmed cancel. The
owner subsequently powered the Pod off. Do not repair or rerun D-1.

Independent Frank findings:

- `DAC_SOCKET` supports a socket below `/run`; Frank connects and the bridge
  must bind/listen first;
- stock `frank.service` must not be reused because it pulls in
  `/persistent`;
- Frank has other hard-coded `/persistent` dependencies, so it needs a
  private `/run`-backed persistent/deviceinfo view with protected copies of
  the target identity files;
- exact target identity files were acquired from the checksum-verified
  protected backup without printing contents and are now root-only outside
  Git;
- the 2026-07-31 target capture proved p3 unmounted,
  `/persistent/deviceinfo` absent, and `/deviceinfo` an independent tmpfs
  mount, so the reviewed second bind is required;
- any bundled/current semantic-version inequality can program or downgrade
  an MCU;
- when no bundle can be loaded, both MCU paths start existing firmware
  without programming;
- the custom service must make the entire update directory inaccessible and
  drop `CAP_SYS_ADMIN`;
- live Sensor version is therefore not a blocker;
- Frank consumes Capybara's `run_info` file at runtime but no direct ongoing
  process IPC was found; and
- a narrow initializer should synthesize the normal file and required GPIO
  state instead of running Capybara; and
- the reviewed PCAL candidate initializes `fc7ffd75`, holds reset at
  `fc7ffc75` with one write, and releases back to `fc7ffd75` with one write.

The Frank framing, commands, and status fields are already known from the
retained source. The reviewed persistent installation now contains the
runtime preparer, hardware initializer, command-14 bridge, isolated Frank
unit, private identity tree, and reset helper. The four units are
installation-disabled and marker-gated; they are stopped and the marker was
removed after the failed start. Before reset fallback is trusted live,
commissioning must prove Frank has no `/dev/i2c-1` descriptor.

The next target action is read-only journal retrieval for the bridge's
previous and current boot. If that does not identify the failure, review one
small bridge-only transaction before execution. It may update only the
bridge script and start bridge/runtime; hardware and Frank remain separate.
The prior authorization was consumed and no further target action is
authorized.
The retained stock unit and binary independently prove Frank's
`Type=notify`/`sd_notify` readiness contract; do not replace it with
`Type=exec`.

The last explicit power report before the latest preflight was powered on;
power-off was requested afterward but not confirmed in the retained
transcript. Treat power state as unknown. The approximately 40-second prime
remains incomplete. This document itself authorizes no target action.
