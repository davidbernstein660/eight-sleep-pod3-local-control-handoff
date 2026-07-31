# Session Pause Status

## Checkpoint — 2026-07-31

The read-only reset sweep and target topology/provenance capture are
complete. The first later authorized integrated namespace transaction
failed closed after about 2.5 seconds and was not retried. Its host wrapper
discarded bounded stdout on nonzero exit, so the exact gate is unknown. A
read-only post-failure audit proved complete cleanup, p3 unmounted, no
custom units installed or active, and zero Frank/Capybara processes.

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
retained source. The offline AF_UNIX listener/session manager passed focused
review. The volatile runtime and service packet now also passed focused
independent review. It prepares the exact volatile
identity/run-info tree and assembles it with a command-14-only bridge and an
isolated custom Frank unit. All four units are installation-disabled and
marker-gated; no service was installed or started. Before reset fallback is
trusted live, commissioning must prove Frank has no `/dev/i2c-1` descriptor.
The `/run`-only, non-actuating systemd-247 checker/unit and integrated
executor passed construction review. The narrow diagnostic-localization
correction, which preserves both bounded streams and reports the last
entered fixed transaction stage, also passed independent review. A retry
still requires fresh owner authorization.
The retained stock unit and binary independently prove Frank's
`Type=notify`/`sd_notify` readiness contract; do not replace it with
`Type=exec`.

Last recorded physical state is Pod power off, owner-confirmed after the
failed-closed namespace transaction and cleanup audit. The approximately
40-second prime remains incomplete. This checkpoint authorizes no further
live action.
