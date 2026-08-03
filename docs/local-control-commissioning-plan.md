# Local-Control Commissioning Plan

> **Status: historical design record.** This document captures the design,
> evidence, and reasoning as of its date. Release 1 is now deployed and in
> routine use; any statement here about what is or is not deployed, or about
> the next step, is superseded. Current state is in `START_HERE.md` and
> procedure is in `docs/operations-runbook.md`.

> **Superseded commissioning plan.** Its evidence remains useful, but its
> architecture and next steps are not current. Resume from `START_HERE.md`
> and `docs/frank-local-control-plan.md`.

## Status

Gate F proved private owner SSH and root access on normal eMMC slot A. The Pod
is currently isolated and stable at approximately `6 W`. The complete
hydraulic path is reconnected, the reservoir is filled, and an unpowered
five-minute gravity leak check passed, but the deliberately drained loop has
not been primed or pressure-tested. Frozen communications are enabled and
application firmware `1.4.122` / `d5b41de*` is running. Frank, DAC, Capybara,
Defibrillator, MCU updates, Bluetooth, and vendor/cloud services remain
masked. A-0 has now proven an autonomous CRC-valid application stream with
18 plausible nonzero temperature updates and zero UART transmission.

No owner Home Assistant controller or thermal actuation path exists yet.

This plan defines the next phase. It does not authorize an eMMC modification,
service unmask, UART open, MCU command, thermal actuation, or unattended use.

The accepted T-1c transition, A-0 passive capture, and present physical state
are recorded in `notes/pod3-t1c-firmware-transition-result-20260728.md` and
`notes/pod3-a0-passive-application-capture-result-20260728.md`. Hydraulic
commissioning remains governed by
`notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.
The later checkpoint-bound transition result, independent review, and
second-copy custody are recorded in
`notes/pod3-reviewed-firmware-transition-result-20260728.md`,
`notes/claude-review-7e072f7-firmware-transition-result-disposition-20260728.md`,
and
`notes/pod3-reviewed-firmware-transition-second-copy-result-20260728.md`.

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

Before any TEC or temperature-target command, the complete hydraulic loop
must be primed, bled, pressure-observed, leak-checked, and instrumented for
independent temperature and flow/pump-current observation. Reconnection,
reservoir fill, and the gravity check are complete; they are not substitutes
for priming or a pressure test. The first bounded prime has its own narrower
gate and cannot require pre-existing flow that only priming can create. A
disabled argument does not make an actuator-family opcode a telemetry step.

The smart plug is an emergency stop. It should not automatically hard-cut the
Pod for every brief broker, Wi-Fi, Home Assistant, or bridge outage. Repeated
hard power loss can damage filesystems. Normal fail-safe behavior should first
send the applicable bounded local stop command; power removal is the
independent last layer for a sustained hazard or failed local shutdown.

There is no universal Frozen “off.” Thermal-side disable is the two exact
`0x40 enabled=0` frames, whereas prime cancellation is exact `0x52 0x01`.
Holding P0_0 low is an abrupt MCU interruption, not a graceful command.
Each capability needs its own evidence and acceptance gate.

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

That exclusion applies to Stage 1/Stage 2 telemetry and remains correct. It
does not prohibit the later Tier-3 safety primitive: the first owner-authored
`0x40` source will contain only the exact two-side disabled literals, with no
enabled form or builder, and must prove off before any owner on/target source
exists.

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

C-0 then read exact state `ff 7f ff 77`. It established that P0_0 reset was
input/high-Z and P0_1 communications was input/high-Z and disabled. The two
non-default Port-1 values were separately attributed to U-Boot LED setup;
no Linux expander driver was bound.

Separately reviewed and authorized C-1 changed only P0_1, latch first:

```text
ff 7f ff 77 -> fd 7f ff 77 -> fd 7f fd 77
```

Reset stayed released, Port 1 stayed unchanged, and the communications gate
became output-low/enabled. C-2 then observed 60.033 seconds of passive
silence. Separately authorized C-3 bracketed one exact Ping with identical
`fd 7f fd 77` PCAL states and an unchanged boot ID. The reply
`7e 03 81 00 42 75 e0` was one CRC-valid Pong reporting bootloader mode.
UART counters independently changed by exactly `tx:+5 rx:+7`.

The complete causal chain is now proven: masking Capybara omitted the P0_1
communications enable, causing B-0/B-1/B-2 silence; C-1 restored that gate;
C-3 then proved both UART directions and Frozen bootloader health.

Offline follow-up decoded the retained J10 `0x84` response as status `0x00`
plus the exact 128-byte header of the bundled application update. That
header carries the application size, matching CRC32 metadata, version
`1.4.122`, and build `d5b41de*`; it does not report bootloader version
`1.0.0`. A fresh `0x04` query is intentionally omitted because it would
re-read self-reported metadata without proving the current application body.

C-1 state is volatile. A full power removal restores the communications gate
to disabled. Do not preserve the current state by reconnecting hydraulics
while powered. Before the next powered commissioning session, the startup
design must deliberately reapply the proven latch-before-direction sequence,
verify bootloader mode, and keep firmware transition and telemetry as
separately reviewed stages.

That offline design is now implemented for review. The next attended boot
is decomposed into exact cold-state proof, fixed communications enable,
bootloader Ping, and a one-shot `7e 01 10 de ad` transition. The transition
source has one literal write, no frame builder or retry, and a ten-second
receive-only startup window. No persistent owner startup unit is appropriate
yet: P0_1 is a cold-start interlock, not a runtime deadman, and runtime
command-duration/off behavior remains unmeasured.

Independent review of exact commit `26641f6` passes without a blocking
correction. The operator must expect that the ten-second transition helper
can finish roughly two seconds before the known quiet bottom-fan startup.
Before later actuation, design a normal fixed off/disable operation and a
separate P0_0 emergency reset/hold fallback. Do not call the latter
“graceful” until active-output behavior under reset is measured.

Both the cover and base were deliberately drained. Hydraulic commissioning
must plan for the first reservoir fill to be consumed while filling the
empty loop. Each bounded prime interval ends in a positive pump-off
checkpoint, leak/level inspection, and an owner refill opportunity; no
interval restarts automatically. TECs remain prohibited until full-loop
flow is stable and air/leak checks pass. See
`notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.

### T-1c And A-0 Complete — Passive Telemetry Proven

The separately reviewed and authorized T-1c transition completed once.
Frozen accepted exact literal frame `7e 01 10 de ad`, returned 1,410 bytes
across 39 CRC-valid frames, and self-identified as application
`1.4.122` / `d5b41de*`. PCAL state and the Linux boot instance were unchanged,
UART counters corroborated exact transmit/receive byte counts, and the
five-minute attended watch remained at `6 W` with only the expected low
bottom fan. Pumps, hydraulic motion, TECs, valves, leaks, heat, smell, and
other abnormalities were not observed.

Early application output carried an all-zero opcode-`0x41` temperature update
and `sensor unavailable` cap-water/flow diagnostics. Those are observations,
not positive measurements of dry/zero flow. A later independently parsed
transition stream exposed the preceding diagnostic
`FW: [fdc1004] failed to write config`, followed by cap-water unavailable.
Cap-water unavailability therefore cannot be attributed solely to the
drained cover, and priming cannot be assumed to repair it. Its cause and
persistence remain unresolved. Valid temperature telemetry remains mandatory
before a TEC command. Initial priming cannot require flow before the pump
has filled the deliberately drained cover, but the first-prime design must
disposition the FDC1004 failure and must not depend on cap-water as a success
signal unless it is first proven functional.

A-0 subsequently completed one fixed three-minute receive-only application
capture. It opened Frozen `O_RDONLY`, transmitted nothing, captured `5,981`
bytes across `169` CRC-valid frames, and reconciled exactly with driver
counters at `tx:+0 rx:+5981`. Eighteen autonomous temperature updates
carried plausible nonzero left/right/heatsink values, and the application
reported `0 reads failed out of 1200`. The physical state remained unchanged.

This proves that the first Home Assistant component can be telemetry-only
and structurally incapable of actuation. The exact meanings of the
temperature metadata and most fields in recurring opcodes
`0x53`/`0x54`/`0x55` remain offline decoding work. Correct-base static
follow-up now identifies `0x53` byte 1 as prime-active (`0` inactive,
`1` active); that decode still requires independent review before becoming a
control interlock. No query, prime, target, reset, or service start follows
from A-0. See
`notes/pod3-a0-passive-application-capture-review-20260728.md` and
`notes/pod3-a0-passive-application-capture-result-20260728.md`, followed by
`notes/stop-before-first-actuation-design-20260728.md`.

See
`notes/claude-review-dc59d3a-b2-result-disposition-20260727.md` and
`notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, then
`notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
`notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
`notes/claude-review-72395a5-c0-disposition-20260728.md`, followed by
`notes/pod3-c0-pcal6416a-state-read-result-20260728.md`,
`notes/pod3-c1-frozen-communications-enable-review-20260728.md`,
`notes/pod3-c1-frozen-communications-enable-result-20260728.md`,
`notes/post-c1-communications-enabled-decision-tree-20260728.md`,
`notes/pod3-c2-passive-post-enable-result-20260728.md`,
`notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md`, and
`notes/post-c3-getfirmware-offline-analysis-20260728.md`, followed by
`notes/post-c3-cold-boot-firmware-transition-design-20260728.md`.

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

Home Assistant calls this same rollout “Phase 1.” Its canonical mode name is
`telemetry_only`. The accepted cross-repository wire contract is
`docs/home-assistant-mqtt-contract.md`; its independently accepted tenth
draft was merged at `4745783`. Contract acceptance authorizes neither
implementation deployment nor live device contact. The contract removes
Pod-owned MQTT Discovery, limits the Pod to eight publish-only topics, and
uses a tracked HA-owned read-only integration for current-generation
freshness, strict raw-byte/schema validation, non-restoring entities,
process-session high-water/terminal-state handling, MQTT config-entry reload
ownership (including controlled-restart handling for non-recoverable
`FAILED_UNLOAD` and separate global-listener/topic-subscription detach
failures), retained-positive filtering, a load-bearing temperature-quality
gate, valid startup/fault-state handling with exact
`starting`/`synchronizing` reconnect ordering, diagnostic sequence
accounting, negative-latch composition with nonempty retirement
preservation, fully primed offline/deadline new-process startup with complete
old-session clearing, diagnostic-event deduplication/rejection state
preservation, a bounded fail-closed retired-session set, and transactional
setup. Shared strict
executable golden fixtures now exercise declared HA effects for retained,
live-availability, malformed, negative, sequence-error, and diagnostic-event
inputs;
those fixtures and retained-negative availability gates supersede broader
examples in this commissioning-plan section.

The accepted first Pod producer foundation was merged at `32e75d8`. The
current offline review slice adds its bounded UART-reader/MQTT-publisher
runtime and an inert service-unit candidate. It remains nondeployable:
runtime and temperature-validity source approvals are false, service
UID/GID values are unset, no unit or enable marker is installed, and target,
installer/rollback, broker/ACL, HA-consumer, and attended commissioning gates
remain open. The first runtime review's three concrete counterexamples were
addressed by atomic cutoff capture, single-in-flight heartbeat publication,
and abort-only incomplete shutdown. Its review left one precise link-cadence
edge; the current narrow delta adds a bounded socket handoff and two-stage
admission covering the remaining and following publish windows. Independent
delta review remains open.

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
- freshness is based first on receipt of new CRC-valid frames and monotonic
  host time, not on sensor-value variance alone;
- newly received identical readings remain distinguishable from a stopped
  stream, with plausible-range, rate-of-change, and cross-channel checks
  reported separately;
- no vendor destination, DNS name, telemetry SDK, update checker, or release
  poll exists;
- the initial plain transport accepts only canonical RFC1918 numeric IPv4 and
  exact port `1883`; any later TLS/hostname path is a separate reviewed
  implementation with no fallback;
- no production call site overrides the source-level temperature-validity
  gate;
- the local unknown-diagnostic drop counter is sampled throughout the
  attended soak; a recurring or increasing value is stop-and-review evidence,
  not a reason to publish the raw diagnostic;
- local logs are bounded and omit secrets/raw occupancy history by default;
- process crash and restart cause no command replay;
- the UART ownership and reconnect behavior are deterministic; and
- observed telemetry is compared with independent physical measurements.

Home Assistant should initially receive sensor entities only. No climate,
switch, button, or service capable of actuation should exist during this
stage.

A-0 supports a nominal ten-second update rate: the binary bundle
`0x41 -> 0x54 -> 0x55 -> 0x53` repeated 18 times in 180 seconds. Use that as
the initial publication cadence, with an explicit expiry longer than one
expected set but short enough to expose a stopped stream. Derive the exact
timeout from later measured jitter rather than assuming perfect ten-second
spacing.

S-0 observed the final opcode-`0x41` byte remain `152` across three frames,
while R0-P later observed `158` and `164` across 18 frames. It advances much
more slowly than the ten-second telemetry cadence and is not a usable
per-update measurement counter for this firmware. Keep it semantically
unknown and exclude it from freshness, loss, sequence, and replay decisions.

The earlier left-channel zero-variance concern is retired. Left was constant
within A-0 and S-0 while the other channels moved, but left varied in R0-P
while right and heatsink remained in one quantization bin. The changing
zero-variance channel is consistent with quantization happenstance, not a
stuck sensor. Do not derive a per-channel fault from variance alone.

TEC diagnostics were human-readable only once in A-0. Do not conclude that
passive TEC visibility is absent until the recurring binary `0x54`/`0x55`
families are decoded or compared against a later safely instrumented state.
No query should be added merely to resolve that question.

The reviewed transition stream also reported
`FW: tec[right] locked (pump)`. This directly demonstrates a right-side
firmware pump-condition interlock in that startup state. Treat it as defense
in depth only: it does not establish left-side coverage, actual hydraulic
flow, all modes, or every failure path, and it does not remove any
bridge-side flow, temperature, lease, off, deadman, or smart-plug gate.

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

## Stage 5A — Persistent Pod-Local Egress Allowlist

This stage follows successful HA telemetry and bounded-control commissioning,
when the exact local endpoints and ports are known. It precedes unattended
use and final privacy acceptance.

The change is conceptually small but operationally sensitive: an incorrect
rule can lock out SSH, block DHCP/NTP/MQTT, or break the controller's
safe-off path. Treat it as a persistent Tier-2 change with independent
review, explicit owner authorization, complete rollback, and symmetric A/B
installation.

Keep Firewalla enforced. Add a Pod-local default-deny outbound policy that
allows only:

- loopback and established/related replies;
- required DHCP;
- the exact authenticated HA/MQTT broker address and port;
- the exact local NTP source;
- optional exact local DNS only if required; and
- separately reviewed local diagnostics.

Do not allow all private address space. Stage activation with a timed
automatic rollback unless strict SSH, broker publication, telemetry expiry,
and local safe-off checks pass. Then test reboot, Wi-Fi reconnect, broker
loss, direct public-IP denial, public-DNS denial, and A/B fallback.

The detailed privacy requirements and acceptance boundary are in
`docs/privacy-and-update-policy.md`.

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

## Immediate Offline Work

With T-1c and A-0 closed, the next safe work is:

1. preserve B-0 through B-2, C-0 through C-3, T-1c, and A-0 as completed
   experiments; do not repeat them to reconfirm known facts;
2. preserve the accepted independent A-0 and S-0 result reviews and their
   completed second-copy custody;
3. keep the raw evidence outside Git and cloud storage;
4. review and freeze the current receive-only producer runtime, then close
   target import/identity, installer/rollback, broker/ACL, and HA read-only
   consumer work as separate offline gates with no transmit path;
5. independently review the now-implemented exact two-side thermal disable
   and independent P0_0 reset-hold/release primitives, then separately
   implement/review the prime-cancel no-op before any pump command;
6. test those stop paths while every actuator is already idle, with separate
   authorizations and no automatic chaining;
7. only then design the first prime as a fixed short start/cancel interval
   with positive pump-off, pressure-leak, refill, and no-auto-restart
   checkpoints;
8. after a successful normal cancel and pressure/refill checkpoint,
   separately characterize R-0 while the pump is active; do not treat reset
   as the first prime's nominal endpoint;
9. keep every target, prime, pump, TEC, valve, generic opcode, arbitrary
   payload, and MCU-update path absent from the telemetry component;
10. design—not yet persist—the symmetric Wi-Fi power-save correction and
    owner-controlled cold-start unit; and
11. defer every Home Assistant actuation surface until telemetry, stop,
    hydraulic, and deadman gates pass; and
12. after HA telemetry and bounded control establish the exact network
    endpoints, design and review the persistent Pod-local egress allowlist
    before unattended use or final privacy acceptance.
