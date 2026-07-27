# Local-Control Commissioning Plan

## Status

Gate F proved private owner SSH and root access on normal eMMC slot A. The Pod
is currently an isolated, stable, approximately 5 W access-only system. Frank,
DAC, thermal control, MCU updates, telemetry, Bluetooth, and vendor services
remain masked.

No Home Assistant controller or thermal command path exists yet.

This plan defines the next phase. It does not authorize an eMMC modification,
service unmask, UART open, MCU command, thermal actuation, or unattended use.

## Safety Model

The remaining primary risk is physical behavior, not loss of the vendor
filesystem. Device-replacement tolerance does not relax safeguards for an
occupied bed, water near electronics, condensation, stalled flow, or an
unattended heat/cool command.

Until commissioning is complete:

- keep the bed empty during every actuation experiment;
- keep a human awake and present;
- use an independent thermometer;
- retain the upstream smart-plug kill path;
- begin with the drained/contained bench-safe setup when practical;
- never infer safety from an MQTT, Home Assistant, or process state alone;
- never test a new behavior during sleep; and
- treat MCU flashing and bootloader entry as separate explicitly authorized
  experiments.

The smart plug is an emergency stop. It should not automatically hard-cut the
Pod for every brief broker, Wi-Fi, Home Assistant, or bridge outage. Repeated
hard power loss can damage filesystems. Normal fail-safe behavior should first
send a bounded local off/disable command; power removal is the independent
last layer for a sustained hazard or failed local shutdown.

## Risk Tiers

- **Tier 0:** read-only analysis of backups or live files that does not open a
  subsystem UART. No independent review required.
- **Tier 1:** host-side bridge development and simulated/PTY fixtures. Local
  self-review and tests.
- **Tier 2:** persistent Pod changes, service unmasking, or opening a live
  subsystem UART without actuation. Independent review and explicit owner
  authorization.
- **Tier 3:** any thermal, pump, valve, fan, vibration, bootloader, or MCU
  firmware command. Independent review, explicit owner authorization, an
  attended physical runbook, and an emergency-stop path.

## Stage 1 — Choose A Telemetry Path

The first controller must expose telemetry only. Two candidate paths require
comparison before either is enabled.

### Candidate A — Retain Stock Frank

Keep the intended long-term architecture: Frank owns Frozen/Sensor and a
small local component replaces cloud DAC over
`/persistent/deviceinfo/dac.sock`.

The blocker is Frank's version-dependent local MCU-update behavior. Before
unmasking it, prove a deterministic way to prevent a firmware write while
retaining state queries. Missing or renamed `.bbin` files are not sufficient
without proving how Frank behaves if an update is needed. Merely possessing
the bundled payloads is not a verified recovery path.

### Candidate B — Strict Query-Only UART Reader

Keep Frank masked and use a minimal process that can emit only independently
reviewed, non-actuating state-query frames to the confirmed ports:

```text
Frozen  /dev/ttymxc2
Sensor  /dev/ttymxc0
```

The implementation must have no generic opcode argument, firmware-update
mode, target-temperature command, or arbitrary serial-write endpoint. Test it
against PTY fixtures and recorded captures before it can open a real UART.

### Decision Gate

Choose the path with the smaller proven write surface, not the path requiring
the least code. Do not start Frank merely because it is stock, and do not
take UART ownership merely because a public project documents the protocol.

## Stage 2 — Telemetry-Only Commissioning

The first live component may publish only observed state:

- water and board temperatures;
- pump, fan, and solenoid state/current/voltage where available;
- tank/reservoir and reed-switch state;
- subsystem firmware versions;
- fault/status flags; and
- later, Sensor-side occupancy and vibration-capable state.

Acceptance requires:

- no thermal or firmware opcode exists in the built artifact;
- every accepted input frame is length/CRC validated;
- corrupt, incomplete, implausible, or stale values become unavailable rather
  than being reused;
- no vendor destination, DNS name, telemetry SDK, update checker, or release
  poll exists;
- local logs are bounded and omit secrets/raw occupancy history by default;
- process crash and restart cause no command replay;
- the UART ownership and reconnect behavior are deterministic; and
- observed telemetry is compared with independent physical measurements.

Home Assistant should initially receive sensor entities only. No climate,
switch, button, or service capable of actuation should exist during this
stage.

## Stage 3 — Bounded Manual Control

Only after telemetry remains stable should a separate build add one manual
command at a time. Every command path must enforce:

- hard minimum and maximum setpoints derived from hardware evidence;
- a finite lease/duration;
- startup and reconnect defaulting to disabled/off;
- explicit off on clean shutdown;
- no retained MQTT command or restored last command;
- monotonically identified commands so stale/replayed messages are rejected;
- rate limits and minimum transition intervals;
- sensor freshness and plausibility checks;
- pump/flow evidence before enabling TEC power;
- hot-side and water-temperature safety limits;
- dual-side independence;
- a local maximum runtime independent of Home Assistant; and
- a manual emergency-off command plus upstream power removal.

The first actuation is a modest, short, empty-bed run with independent
temperature observation. Heating and cooling are commissioned separately.

## Stage 4 — Deadman Characterization

"Kill the bridge" is not one experiment. The failure layers must be tested
separately so the enforcing component is known:

1. controller/HA connection loss while the local bridge and hardware owner
   remain alive;
2. bridge process death while Frank, if selected, remains alive;
3. Frank/hardware-owner death after a bounded command;
4. Wi-Fi and broker loss;
5. Linux reboot or graceful shutdown; and
6. emergency upstream power loss.

An MCU-only deadman cannot be inferred if Frank remains alive and enforces the
timeout. Conversely, a bridge timeout is not proof that the MCU will stop if
Linux freezes. Record the last command, observed telemetry, independent
temperature, and exact time-to-off for each layer.

Unattended use requires at least two independent stop layers, one of which
does not depend on Home Assistant or the broker.

## Stage 5 — Home Assistant Interface

The initial local interface should remain narrow and authenticated. MQTT is a
candidate, not a commitment.

If MQTT is selected:

- thermal command topics are never retained;
- availability may use a retained Last Will;
- state topics may be retained only when stale age is explicit;
- authentication is required even on the isolated network;
- Firewalla permits only the Pod, broker, and named administrator hosts;
- broker restart cannot replay an actuation;
- commands carry a short expiry/lease and unique identifier; and
- HA displays unavailable rather than stale-safe when telemetry expires.

A direct custom HA integration may provide a smaller replay surface than
MQTT and should be compared before committing to the broker architecture.

## Stage 6 — Feature Roadmap

Feature work follows safety acceptance, roughly in this order:

1. telemetry dashboard and local fault alerts;
2. explicit per-side off and conservative manual setpoint;
3. finite schedules and presets;
4. reservoir/tank and maintenance alerts;
5. presence-aware idle behavior;
6. vibration alarms and custom wake patterns;
7. bounded pre-chill/pull-down mode;
8. thermal curves comparable to subscription autopilot; and
9. optional offline biometrics research.

"Fast cool" does not mean commanding an arbitrarily low target. If the stock
controller already drives the TECs at full duty while far from target, a
lower target does not increase instantaneous cooling power. A useful boost
mode is instead an early, bounded full-duty pull-down followed by a transition
to the real target, gated by verified pump flow, heat rejection, sensor
freshness, condensation/dew-point constraints, and a short maximum duration.
Pre-chilling the loop may matter more than setpoint overshoot and must be
measured rather than assumed.

Presence and biometrics are research items until the live Sensor data and
existing on-device processing are inventoried. Do not promise subscription
parity before observing what this hardware and firmware actually expose.

## Immediate Read-Only Work

With Gate F closed, the next safe work is:

1. preserve the sanitized Gate F result;
2. inspect the exact Frank binary/configuration and public reference
   implementations offline;
3. enumerate the `dac.sock` request/response schema and recorded Frozen
   telemetry fields;
4. determine whether a query-only UART path or a no-flash Frank path has the
   smaller demonstrable write surface;
5. build PTY fixtures and replay recorded frames;
6. specify the telemetry schema and stale-data behavior; and
7. obtain independent review before any live UART or service change.
