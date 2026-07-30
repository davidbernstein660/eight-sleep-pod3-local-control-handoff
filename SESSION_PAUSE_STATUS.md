# Session Pause Status

## Checkpoint — 2026-07-30

The read-only reset sweep is complete. No Pod or Home Assistant contact
occurred.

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

The 600-second-source prime incident is now recorded correctly: start was
sent, framing failed, cancellation code ran but sent zero cancel frames, and
the owner removed power. An offline candidate now adds the automatic PCAL
P0_0 reset fallback, fault tests, and a 120-second maximum invocation. It
passed focused independent review on 2026-07-30. No new prime is authorized
without a separate, explicit owner authorization.

Independent Frank findings:

- `DAC_SOCKET` supports a socket below `/run`; Frank connects and the bridge
  must bind/listen first;
- stock `frank.service` must not be reused because it pulls in
  `/persistent`;
- Frank has other hard-coded `/persistent` dependencies, so it needs a
  private `/run`-backed persistent/deviceinfo view with protected copies of
  the target identity files;
- those target identity files, their hashes/modes, and the p3-unmounted
  `/deviceinfo` topology were not retained; acquire them from the protected
  backup before building the Frank service;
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
  state instead of running Capybara.

The Frank framing, commands, and status fields are already known from the
retained source. The preserved 23-test protocol core becomes deployable
after adding the listener, service/MQTT adapters, and independent reset
fallback.

Last recorded physical state is Pod power off with the loop
drained/unprimed. This checkpoint authorizes no live action.
