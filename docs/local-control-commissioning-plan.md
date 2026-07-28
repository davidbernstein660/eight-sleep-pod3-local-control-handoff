# Local-Control Commissioning Plan

## Status

Gate F proved private owner SSH and root access on normal eMMC slot A. The Pod
is currently an isolated, stable, approximately 5 W access-only system. Frank,
DAC, thermal control, MCU updates, telemetry, Bluetooth, and vendor services
remain masked.

No Home Assistant controller or thermal command path exists yet.

This plan defines the next phase. It does not authorize an eMMC modification,
service unmask, UART open, MCU command, thermal actuation, or unattended use.

The current Pod is open on a workbench with no water or tubes connected.
Accordingly, no actuator command of any kind is permitted in the present
configuration. See
`notes/current-open-bench-no-hydraulics-state-20260727.md`.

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

Before any Tier-3 command, the complete hydraulic loop must be reconnected,
filled, primed, bled, leak-checked, and instrumented for independent
temperature and flow/pump-current observation. The present open/no-hose state
is suitable only for structurally non-actuating work. A disabled argument
does not make an actuator-family opcode suitable for the dry bench.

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

## Stage 1 — Selected Telemetry Path

The first controller exposes telemetry only. Independent Gate F review
selected the capability-minimized custom UART path, beginning with a passive
listener that cannot transmit.

### Parked Alternative A — Retain Stock Frank

Keep the intended long-term architecture: Frank owns Frozen/Sensor and a
small local component replaces cloud DAC over
`/persistent/deviceinfo/dac.sock`.

The blocker is Frank's version-dependent local MCU-update behavior. Before
unmasking it, prove a deterministic way to prevent a firmware write while
retaining state queries. Missing or renamed `.bbin` files are not sufficient
without proving how Frank behaves if an update is needed. Merely possessing
the bundled payloads is not a verified recovery path. Frank remains masked;
this is not the first telemetry path.

### B-0 — Passive Frozen Listener

Keep Frank masked and listen first without transmitting a protocol byte. The
initial scope is only:

```text
Frozen  /dev/ttymxc2 at 38400 baud
```

The UART descriptor must be opened `O_RDONLY | O_NOCTTY`; no UART write,
generic ioctl, opcode, break, firmware-update, target-temperature, or
arbitrary serial endpoint may exist. Test exact descriptor handling,
termios restoration, timeout/byte limits, signal cleanup, and raw capture
against PTY fixtures before opening the real port.

The earlier J10 capture contained response frames and human-readable `FW:`
diagnostics while Frank was polling. B-0 determines which, if any, are
autonomous. Silence is an admissible result.

### B-1 — Exact Query Allowlist, Only If Needed

If B-0 does not provide adequate telemetry, separately design a minimal
query-only writer. Every exact frame/opcode and argument shape must be
established from public source plus the project's recorded captures. No
opcode may be inferred from wire appearance. Actuating opcode `0x40` and
every firmware/bootloader path remain structurally absent. Opcode `0x40`
remains excluded even with an `enabled=0`/disabled payload: it is an
actuator-family command, not a status query.

A strictly non-actuating B-1 is Tier 2 and receives its own review and
authorization. Any actuator-family transmission is outside B-1, belongs to
Tier 3, and cannot occur in the current physical state. B-0 does not
authorize either.

### Modem-Control Prerequisite — Closed

The captured active DTS and live device tree agree:

- Sensor `serial0`/`ttymxc0` uses `serial@30860000` and a two-pin
  `uart1grp`;
- Frozen `serial2`/`ttymxc2` uses `serial@30880000` and a two-pin
  `uart3grp`;
- neither target has `uart-has-rtscts`, RTS/CTS GPIOs, DTR/DSR GPIOs,
  reset GPIOs, or BOOT0 GPIOs; and
- the DTS port with hardware flow control is a different serial node.

This closes the device-tree-exposed reset/boot/modem-line concern. B-0 still
requires Tier-2 review and owner authorization because it changes live UART
termios and opens the device.

The exact fixed-purpose source, eleven passing host-only tests, capability
audit, and attended procedure were frozen in
`notes/pod3-b0-passive-frozen-capture-review-20260727.md`. Independent review
passed without a blocking correction; see
`notes/claude-review-76975c7-b0-disposition-20260727.md`. At that review
checkpoint, no live UART open had occurred.

The first authorized invocation stopped during top-level import because the
target's minimal Python lacks `dataclasses`. Python had not yet defined or
invoked the UART-open function, and raw output is empty. A dependency-free
result record now passes all eleven host tests and a live target import-only
probe that deliberately exits at the no-argument gate before platform or UART
access. See `notes/pod3-b0-first-attempt-import-failure-20260727.md`.
Independent delta review passed without a blocking correction; see
`notes/claude-review-dd6cba1-b0-portability-disposition-20260727.md`. Fresh
owner authorization was then provided for one retry.

That retry completed successfully:

```text
duration:               60.033 seconds
received:               0 bytes
stop:                   timeout
during-owner checks:    258
unexpected owner:       none
termios before/after:   identical
physical state:         unchanged at approximately 5 W
UART transmit path:     absent
```

B-0 is therefore complete. See
`notes/pod3-b0-passive-frozen-capture-result-20260727.md`. The bounded
conclusion is no autonomous Frozen bytes during the accepted steady-state
window with Frank masked. There is no automatic longer run.

### Post-B-0 Counter Boundary

Read-only follow-up showed Frozen's IMX-UART line at `0x30880000` with
`tx:0 rx:0` and no nonzero framing, parity, break, or overrun indication
printed. This is consistent with clean silence and corroborates that B-0
transmitted nothing. It does not establish end-to-end MCU-to-SoC receive
delivery. A later proven non-actuating query/response may exercise that path;
an unanswered query would still be ambiguous.

See `notes/post-b0-link-and-uart-counter-findings-20260727.md`.

### B-1 — One Fixed Temperature Query

Offline B-1 design has selected one candidate only:

```text
Frozen opcode:  0x41
exact frame:    7e 01 41 94 79
purpose:        GetTemperatures
```

The evidence is stronger than the public protocol name alone. Read-only
inspection of this Pod's exact bundled
`/opt/eight/lib/subsystem_updates/firmware-frozen.bbin` found a unique
`0x41` dispatcher branch. Its handler reads four temperature fields,
multiplies each by `100.0`, serializes marker/value pairs `1` through `4`,
and builds a response. It does not consume a command payload or enter the
separate `0x40` setter branch. The retained live J10 boot capture reports
Frozen version `1.4.122` and build identifier `d5b41de*`; the bundled image
contains the same version and identifier. This strongly connects the static
handler to the running build, while honestly stopping short of claiming a
cryptographic MCU readback.

The proposed helper contains one literal five-byte write and no opcode/frame
builder, retry, parameter, firmware path, or actuator-family command. It has
two pre-write quiet gates and conservative failure metadata that
distinguishes `not-sent`, unknown write outcome, short write, and one complete
write. A separate laptop-side checker validates the complete mechanical
record, exact framing/CRC/response layout, and unsigned temperature values.
Twenty-five host-only tests pass. An ambiguous result never authorizes a
retry.

Exact source, vendor-image evidence, safety boundary, test method, and review
questions are in:

```text
notes/pod3-b1-single-temperature-query-review-20260727.md
```

Exact commit `50093d6` passed independent review without a blocking
correction. The owner subsequently authorized exactly one execution. It
completed mechanically with one five-byte write, zero response bytes, exact
termios restoration, Frozen counters `tx:0 -> tx:5` and `rx:0 -> rx:0`, and
no physical change. B-1 is complete and closed against retries. See
`notes/claude-review-50093d6-b1-disposition-20260727.md` and
`notes/pod3-b1-single-temperature-query-result-20260727.md`.

### Post-B-1 Mode Resolution

The retained CRC-valid J10 boot capture resolves why the valid application
query received nothing:

```text
BL: Auto-jump to FW (DISABLED)
81 00 42                  bootloader Pong
90 00
BL: Jumping to FW
FW: Firmware initialized v1.4.122
81 00 46                  firmware Pong
```

Stock Frank normally performs that mode transition. During Gate F/B-0/B-1 it
was masked, no competing UART owner existed, and the Frozen Linux TX counter
remained zero until B-1. Frozen was therefore almost certainly still in the
bootloader when the firmware-only `0x41` request arrived.

Exact application-image tracing also rejects the idea that Ping unlocks the
dispatcher. The application `0x01` branch returns literal `0x46`, mutates no
persistent state, and uses the same parse-success callback path as `0x41`.
The application USART1/38400 receive path is initialized before its main
loop. Ping is useful because its response reports the current mode, not
because it creates a session.

The next stage was therefore one fixed Ping `7e 01 01 dc bd`, on its own, to
distinguish bootloader response `81 00 42` from firmware response
`81 00 46` and exercise both UART directions. A fixed literal-only helper,
laptop-side checker, and 25 host tests passed independent review at exact
commit `802bfde` without a blocking correction. The owner then authorized
exactly one live run. It passed mechanically with one five-byte write, exact
termios restoration, `tx:5 -> tx:10`, `rx:0 -> rx:0`, no UART error
counters, zero response bytes, and no physical change. Frozen mode remained
unobserved. B-2 is complete and must not be retried automatically.

The lower-address bootloader is not present in the bundled application image
and has not been disassembled. Its full update-capable command set remains
unknown. The B-2 safety basis is limited to replaying the exact locally
observed CRC-valid Ping through source with one literal, one write call, no
builder, no parameter, and no retry. It is not a general bootloader safety
claim.

Targeted application analysis now finds prime start only behind received
opcode `0x52`, identifies `0x53` as an outbound MCU status heartbeat, and
corroborates against the retained stock transition: both pumps and TECs,
the top fan, and both valve outputs stayed off before the first host target
command; a low bottom-fan state appeared later. This narrows the dry-bench
risk of a future jump but does not authorize it. Any later
`JumpToFirmware` is a separate literal-only controller-mode transition with
its own review and authorization.

See `notes/post-b1-frozen-mode-and-uart-analysis-20260727.md`,
`notes/pod3-b2-frozen-mode-ping-review-20260727.md`, and
`notes/claude-review-802bfde-b2-disposition-20260727.md`, plus
`notes/frozen-application-jump-safety-analysis-20260727.md`. No live action
is authorized by this analysis.

### Post-B-2 — Missing Capybara Enable Prerequisite

The accepted B-2 result did not establish Frozen mode because the exact Ping
received no response. Cross-experiment review identified the important
correlation: every working Frozen-link observation came from stock startup,
while B-0/B-1/B-2 all ran with Capybara and Frank masked.

Read-only follow-up found the concrete mechanism:

- exact live `Eight.Capybara` contains the embedded Pod 3 I/O-expander
  implementation;
- `frank.service` waits for Capybara readiness before starting Frank; and
- pinned OpenSleep source identifies a PCAL6416A I2C GPIO expander on
  `/dev/i2c-1` address `0x20`.

This makes the omitted Capybara reset/enable sequence the leading explanation
for B-0/B-1/B-2 silence. The conclusion is deliberately bounded: no live I2C
read occurred, so the current register values and physical line state remain
unmeasured.

Exact offline extraction and decompilation of this Pod's embedded vendor
assemblies then established:

- P0_0 = Frozen reset;
- P0_1 = separate active-low Frozen communications enable;
- output latches `fc 3f`;
- directions `fd 31`;
- output registers programmed before direction registers; and
- a 100 ms P0_0 output-low reset pulse followed by return to input/high-Z.

The five port-1 outputs are Sensor power, EEPROM write protect, RGB LED
enable, and blue/green debug LEDs. They are not anonymous pump, TEC, valve,
solenoid, or fan controls.

Pinned OpenSleep remains useful corroboration, but its write order is not an
accepted implementation. It configures directions before deliberate output
latches and never explicitly programs Output Port 1. It must not be replayed.

A fresh power cycle with Capybara still masked is expected to recreate the
same state. The next stage is C-0: review and separately authorize a fixed
read of only Output Port 0/1 and Configuration Port 0/1. Input registers are
excluded because reading them can clear interrupt state. The helper accepts
no runtime parameters and has no register-data write path. Each register read
does necessarily send a fixed one-byte pointer selector; this is disclosed
rather than called a zero-write bus operation.

Only after C-0 is accepted may a Frozen-only port-0 write be designed. No
I2C transaction, service start, power cycle, Ping retry, or
`JumpToFirmware` is currently authorized.

The exact map sharpens the cause. P0_0 reset is input/high-Z in both PCAL
power-on state and vendor steady state, while P0_1 communications changes
from input/high-Z at power-on to output-low under vendor initialization.
Therefore P0_1—not release from a continuously asserted reset—is the leading
missing operation. The STM32F030xC NRST input independently has a documented
weak internal pull-up, supporting the vendor's high-Z release design.

C-0 passed independent source review without a blocking correction. Its
falsifiable leading prediction is `ff ff ff ff`. If confirmed, the future
C-1 maximum shrinks to two port-0 read-modify-writes: clear P0_1 in the
Output latch first, then clear P0_1 in Configuration. It needs no port-1
access and no reset pulse. Passive UART listening must precede any further
action; a reset pulse remains a separate later discriminator.

See
`notes/claude-review-dc59d3a-b2-result-disposition-20260727.md` and
`notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, then
`notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
`notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
`notes/claude-review-72395a5-c0-disposition-20260728.md`.

## Network Reliability Prerequisite

The accepted Pod experienced one transient loss of ARP/SSH reachability that
self-recovered without a power cycle. A later read-only check showed:

```text
driver Wi-Fi power save: on
profile Wi-Fi powersave: default
```

That is a plausible contributor, not an established cause. Before a
long-running bridge is commissioned:

1. design a reviewed persistent profile change that explicitly disables
   Wi-Fi power saving on both A/B slots;
2. preserve the sole WPA-PSK profile, permanent MAC, WAN isolation, IPv6/DNS
   restrictions, local NTP, file modes, and rollback evidence;
3. validate against the installed NetworkManager 1.30 implementation;
4. run an attended reachability soak; and
5. treat future dropouts as measured reliability data rather than masking
   them by lengthening a safety timeout.

The safety architecture must not depend on Wi-Fi being perfect. The Pod-side
bridge must own a finite local command lease and local fail-off behavior.
Home Assistant or Wi-Fi loss may yield a bounded safe-off; it must never
leave stale actuation active indefinitely. The upstream smart plug remains a
separate emergency layer and should not hard-cut power for every brief
network interruption.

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

1. preserve the independently accepted Gate F result;
2. treat B-0 and its zero-byte result as complete;
3. preserve the exact vendor-Frozen `0x41` handler analysis and matching live
   version/build identifiers;
4. keep every actuator, firmware, bootloader, generic-opcode, and arbitrary
   payload path structurally absent, including every opcode `0x40` payload;
5. treat the published fixed B-1 helper, checker, fixtures, and one accepted
   negative execution as complete;
6. do not repeat B-0 or B-1;
7. treat B-1 as an application query sent while Frozen was almost certainly
   still in its bootloader, and treat the independently accepted literal-only
   B-2 one-shot Ping as complete with a mechanically accepted
   `negative-no-bytes` result and no retry authorization;
8. preserve the post-B-2 finding that the masked Capybara reset/enable path
   is the leading explanation for all three silent runs;
9. reject the public OpenSleep direction-before-output sequence;
10. preserve the independent C-0 source PASS, but do not execute the fixed
    Output and Configuration register-pair read without separate
    authorization;
11. do not design a port-0 Frozen write until C-0 is accepted;
12. preserve the targeted jump-safety analysis while keeping
   `JumpToFirmware` separately gated and unauthorized;
13. design—not yet apply—the symmetric Wi-Fi power-save policy correction;
14. preserve the open-bench/no-hydraulics actuation prohibition; and
15. defer every deadman/actuation experiment until the complete hydraulic
    gate passes.
