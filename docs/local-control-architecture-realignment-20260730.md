# Local-Control Architecture Realignment

> **Status: historical design record.** This document captures the design,
> evidence, and reasoning as of its date. Release 1 is now deployed and in
> routine use; any statement here about what is or is not deployed, or about
> the next step, is superseded. Current state is in `START_HERE.md` and
> procedure is in `docs/operations-runbook.md`.

Date: 2026-07-30 UTC

## Status And Authority

```text
status: superseded historical analysis
current source of truth: START_HERE.md
live Pod authority: none
Home Assistant authority: none
merge/deployment authority: none
```

The owner has since selected stock Frank plus one minimal MQTT bridge and
Home Assistant built-in MQTT discovery as the permanent product path.
Independent retained-artifact inspection resolved the former Frank socket,
firmware-update, and Capybara questions; the current technical result is in
`docs/frank-local-control-plan.md`. The direct-UART bounded-prime work
remains the immediate refill/flush path only after an automatic PCAL P0_0
reset fallback is added. The direct permanent architecture argued below is
no longer the active decision.

This document does not authorize Pod power-up, SSH, UART or I2C access,
priming, setpoints, filesystem changes, service changes, MQTT, Home
Assistant changes, installation, merge, or deployment.

The Pod is powered off. Two attended direct-UART primes completed and stopped
cleanly. In a later 600-second-source run, the helper sent one start frame,
lost application framing, and sent zero cancel frames. The owner removed Pod
power after the helper reported that cancel was not positively confirmed.
That was a software fail-safe defect; the unexpired nominal deadline did not
protect the running pump. The owner's apparent one-side-flow observation is
now considered consistent with interpreting supply/return behavior while
the cover was empty, subject to ordinary refill, return-flow, and leak
observation.

## Superseded Decision

Finish the direct-UART path already implemented and proven on this Pod.

Frank, DAC, Capybara, NATS, vendor upload/update services, and Sensor remain
masked. eMMC partition p3 remains unmounted. Its kernel read-only flag is
boot-volatile and is recorded rather than treated as a UART-operation gate. Direct UART
remains the ordinary thermal-control foundation until a later Frank study
proves a materially better result without reversing those boundaries.

This is not a decision to build a crude permanent controller. It separates:

1. the shortest safe path to attended bed operation;
2. deployment of the already-built telemetry path;
3. a maintainable single-UART-owner control service; and
4. the polished Home Assistant product experience.

## Why The Frank Pivot Is Deferred

### 1. Its socket path conflicts with accepted p3 hardening

The stock DAC interface is documented at:

```text
/persistent/deviceinfo/dac.sock
```

`/persistent` is eMMC p3. The accepted owner policy deliberately masks both
`persistent-manager.service` and `persistent.mount` and leaves p3 unmounted.
The boot-local kernel read-only flag remains useful evidence and separate
hardening, but it is not required for a UART-only operation. The stock manager can fsck and, on an
unaccepted result, reformat that partition.

The prior Frank draft required `dac.sock` but failed to reconcile this
boundary. Mounting p3 read-write merely to recover a local socket would
reverse an accepted privacy and recovery decision. That is not authorized.

A future Frank study may test whether the exact binary can use a rootfs,
`/run`, or private-tmpfs socket and which other p3 state it requires. It may
not assume p3 is available or mount it as a convenience.

### 2. The proposed no-flash proxy inverted the reason for using Frank

Frank was reconsidered because it already implements framing, MCU state,
prime, setpoints, and duration handling. The proposed architecture then
required a new process to own the real UART, emulate it to Frank, recognize
allowed application and bootloader traffic, and block every update
transition.

That proxy is security-critical protocol code. It must understand more of
Frank's possible output than a direct controller, which only transmits
commands deliberately implemented by the owner. Adding the proxy, a policy
gateway, Sensor isolation, Frank sandboxing, and a telemetry rewrite is not
the shortest path to local control.

### 3. The direct foundation already exists

Merged direct-path work includes:

- the proven communications-gate operation;
- exact bootloader Ping and literal Jump-to-Firmware;
- application-mode parsing and telemetry;
- exact two-side thermal disable;
- a bounded, publish-only MQTT transport;
- the eight-topic telemetry contract and golden fixtures; and
- the direct-UART telemetry runtime.

Exact prime-start/cancel semantics and literals are independently reviewed
and have been exercised live. The retained ten-minute helper, read-only UART
guard, success/failure checkers, and host tests are now imported into the
offline D-1 candidate. The contained hardening adds an operator-visible
pre-start timing handoff, a causal deadline-bound laptop ACK, and one fixed
cold-start-to-prime wrapper; it does not change the start/cancel literals.
See
`notes/pod3-d1-bounded-prime-offline-review-20260730.md`. This remains
uncommitted, unreviewed live code and grants no execution authority.

The direct runtime is intentionally nondeployable today: its service
identity and deployment approval are unset, temperature validity remains
source-disabled, and no marker, broker account, or ACL has been installed.
Those are deployment tasks, not evidence that the architecture is missing.

### 4. A Frank switch would invalidate completed work

Frank and the merged telemetry runtime both require exclusive Frozen UART
ownership. Switching now would require replacing the runtime's source of
truth and re-proving session, cutoff, freshness, and restart behavior.

It would also introduce unresolved startup and ownership questions:

- Frozen is presently expected to start cold in bootloader mode after whole
  Pod power removal, while the prior live session had already jumped it to
  application firmware;
- owner code currently controls the volatile P0_1 communications gate,
  whereas vendor Capybara's `ConfigHardware()` writes the same expander;
- Sensor power/open behavior would have to be separated from Frank startup;
  and
- any unmasking or rootfs change must remain symmetric across hardened A/B
  slots.

These are valid Frank-research questions. They are not prerequisites for
finishing direct control.

## Preserved Privacy And Recovery Boundary

The immediate path preserves:

- no Eight Sleep cloud dependency;
- Firewalla WAN/vendor blocking as an independent network layer;
- Frank, DAC, Capybara, NATS, uploaders, remote access, and automatic update
  services masked;
- Sensor MCU unpowered/unopened by owner thermal software;
- p3 unmounted, with its boot-local kernel read-only value recorded;
- symmetric hardened A/B slots;
- no vendor binary in the actuation path;
- no firmware-update opcode or general bootloader builder in owner thermal
  control; and
- the smart plug as the attended physical stop.

The inability to read back a byte-exact STM32 application image is recorded
but is not a blocker for literal application-mode commands. The bundled
Frozen image's version/build evidence matches the running application's
self-report. No flash operation is part of the direct completion path.

## Immediate Functional Path

### D-1 — Close hydraulics before temperature actuation

The next actuation milestone, only after a separate reviewed packet and
owner authorization, is another bounded direct-UART prime/stop cycle—not a
Frank experiment. Because the Pod is powered off, non-actuating cold-start
and state-verification operations necessarily precede it.

It must:

- begin with a fresh reservoir, leak, power, and physical baseline;
- power up and re-prove the exact owner identity, service masks, p3 state,
  Sensor inactivity, and absence of conflicting UART owners;
- use the already-proven, separately bounded cold-start sequence: read PCAL
  state, enable only P0_1, close/release that helper, send exact bootloader
  Ping and receive the expected Pong, send the literal Jump-to-Firmware
  once, and establish fresh application lock plus expected version/build
  before the prime helper owns UART;
- use the corrected source-frozen prime duration and a clearly displayed
  monotonic deadline;
- state the exact authorized duration and expected cancel time to the owner
  before transmission, with the owner's independent stopwatch as a
  cross-check;
- require continuous reservoir observation and an explicit instruction to
  remove Pod power immediately if the level approaches the pump inlet, then
  top up before any further prime;
- require the laptop to acknowledge that exact displayed deadline before
  transmission, then re-prove signal, ownership, mode, inactive state, and
  UART writability;
- arm cancellation before the start write;
- require fresh CRC-valid application-mode evidence;
- send the exact raw MCU cancel once on normal completion, handled signal,
  or exception;
- require a later fresh `0x53` prime-inactive report;
- retain smart-plug power removal for ambiguous supervision;
- record reservoir change, wattage, sound, leaks, and observed circulation;
  and
- stop before thermal testing if both-side flow remains unresolved.

Exact reviewed direct-MCU controls:

```text
prime start:
  7e 01 52 b6 2b
  SHA-256 8e3dddd9ef1b43cb78007ebe1f9da7f23a07dffbe53a02966b7fa166184e4019

prime cancel:
  7e 02 52 01 fc 3c
  SHA-256 ea92e18ded726c0ff065ef825b51a2dd67b81e8112046c59e55de586212e50c7
```

The owner may then perform the planned drain/refill flush manually, with
each fill followed by a bounded prime and inspection.

The offline D-1 candidate implements this as one source-pinned, globally
bounded operator action. It reuses the prior PCAL read/P0_1 enable,
bootloader Ping, literal Jump-to-Firmware, application-identity, and bounded
prime helpers without adding a generic command surface. The production
prime path cannot write start unless its complete timing handoff is
incrementally written to the evidence file and owner's terminal, then
causally acknowledged with the exact offered deadline. It refreshes the full
privacy/ownership snapshot after Jump and before consuming prime authority.
Raw UART evidence remains separate from operator text.

### D-2 — First bounded temperature setpoint

After both-side circulation, leak, reservoir, and temperature observations
pass, build one fixed-purpose first-setpoint helper by adapting the already
executed two-side-disable helper.

The first helper must:

- target exactly one reviewed side and one modest near-ambient temperature;
- use one hash-pinned literal `0x40` enabled frame;
- take no command-line side, temperature, duration, opcode, serial path, or
  payload argument;
- contain no generic frame builder and no firmware/bootloader command;
- require fresh application-mode evidence with no reset/banner/Pong;
- require the exact matching `0xc0` acknowledgement;
- have a source-frozen short observation interval;
- always attempt the already-proven exact two-side thermal disable before
  releasing UART;
- require observed temperature response without relying on Home Assistant;
- retain the smart-plug cutoff and an awake operator; and
- stop on unexpected pump, fan, power, temperature, leak, sound, or mode
  behavior.

This helper is the shortest path to attended thermal use. It is not the
permanent HA control architecture.

### D-3 — Deploy existing telemetry

After hydraulic commissioning is stable:

1. approve the physical temperature plausibility range from observed data
   and make separately reviewed changes enabling both producer
   `TEMPERATURE_ENVELOPE_APPROVED` and HA
   `TEMPERATURE_DISPLAY_APPROVED`; neither gate may be silently bypassed;
2. for the attended first run, use the proven cold-start helpers and release
   UART before starting telemetry;
3. before unattended reboot use, implement and review idempotent
   Frozen-only startup orchestration for P0_1, Ping, literal jump, and
   application proof, with no Sensor or update capability;
4. set reviewed non-root service UID/GID values;
5. prepare and review the Pod installer and rollback;
6. provision the exact MQTT publish-only identity and eight-topic ACL;
7. install the enable marker;
8. run attended producer commissioning;
9. complete review and merge of HA PR #2;
10. freeze the final non-secret `node_id` before first provisioning; changing
    it later changes the MQTT base, device identifier, and entity unique IDs
    and would create replacement registry objects;
11. add and review an explicit provisioning slice: PR #2's current config
    flow only registers the domain, exposes no user step, and its manifest
    does not advertise `config_flow`, so the current code cannot create its
    own deployment config entry;
12. synchronize the HA box, install the component, create its config entry
    through that reviewed path, and reload/restart only under separate
    authorization; and
13. verify all current entities become unavailable on every specified loss
    and recover only from fresh current-generation data.

This keeps the accepted telemetry contract and current HA work relevant.
The HA work is not a prerequisite for D-1 or D-2.

## Permanent Local-Control Architecture

The permanent direct design must have exactly one process own
`/dev/ttymxc2`:

```text
Frozen MCU
    ^
    | sole UART owner; no firmware-update capability
    v
local direct-UART hardware driver
    | mechanically read-only state         ^ allowlisted expiring command
    v                                      |
publish-only telemetry process     separate MQTT command bridge
    |                                      ^
    | MQTT publish                         | MQTT command
    v                                      |
Home Assistant / local broker -------------+
```

The current merged telemetry runtime already provides most receive/parser,
MQTT publish, reconnect, freshness, cutoff, and bounded-scheduler behavior.
Permanent control will require a contained refactor so the sole UART owner
can expose:

- one reviewed Frozen-only cold-start owner for P0_1 and the literal
  bootloader/application transition, never touching Sensor P1_1;
- a mechanically read-only state stream to the telemetry publisher; and
- a separate allowlisted, lease-bearing local command interface.

That refactor is real work; it must not be misrepresented as “only one
helper.” It is nevertheless smaller and more auditable than adding a
Frank-compatible no-flash UART proxy, Frank sandbox, p3 substitute, Sensor
workaround, policy gateway, and telemetry backend rewrite.

The command bridge and telemetry publisher retain distinct broker
credentials and capabilities. The telemetry process does not subscribe and
cannot actuate. Commands are non-retained, bounded, idempotency/lease tagged,
and expose requested, acknowledged, and observed states separately.

Until a Frozen-MCU-enforced target timeout/duration is proven or an
independent automatic external-power watchdog exists, every thermal command
lease on this path is host-enforced only. It cannot protect against a host
or kernel failure after `enabled=1` reaches the MCU. Unattended thermal
operation is therefore unavailable; the smart plug remains the only
sub-host failsafe during attended use.

The permanent-control addition preserves the existing `node_id`, telemetry
topic base, and `pod3.telemetry.v1` meanings. A UART-owner handoff forces a
fresh producer session rather than carrying readiness across processes.
Command entities and unique IDs stay distinct from telemetry entities, as do
their broker credentials. If both HA integrations should appear under one
device, they deliberately reuse the exact existing device-registry
identifier tuple—not merely the same identifier string—and test that either
integration can unload independently without removing or corrupting the
other's device or entities.

## Home Assistant Product Path

The destination remains
`docs/full-owner-home-assistant-experience-vision.md`:

- polished dedicated sidebar experience;
- simple integer Fahrenheit/Celsius temperature control;
- left/right presence and thermal state;
- pump, fan, valve, TEC, LED, and maintenance diagnostics where evidence
  supports them;
- explicit prime/flush/maintenance workflows;
- advanced manual controls only after their exact commands and interlocks
  are proven; and
- no cloud dependency.

HA PR #2 remains telemetry-only. Control requires a separate contract and
implementation slice; it must not be inserted into the telemetry component
opportunistically.

## Deferred Frank Research

Frank remains potentially valuable later for vendor maintenance behavior,
duration-bearing heat commands, and features not yet decoded directly.
Reconsider it only after the bed works locally and only if an offline packet
answers:

1. Can the exact Frank binary use a socket outside p3?
2. What exact p3 files, if any, are required for Frozen-only operation?
3. Can p3 remain unmounted?
4. Can Frank start safely against both bootloader and already-running
   application states?
5. Can one owner exclusively control P0_1 without Capybara?
6. Can Sensor remain powered off and unopened?
7. Can the embedded update path be removed without a UART protocol proxy?
8. Can A/B symmetry and rollback remain intact?

Until then, do not unmask Frank or mount p3.

## Review And Convergence

A blocker must provide one of:

- a concrete direct command that can enter firmware update or an unknown MCU
  mode despite the stated literal/mode gates;
- a physical reason D-1/D-2 cannot be attempted after their acceptance
  conditions;
- a contradiction showing the existing telemetry/runtime work cannot
  support the stated direct architecture;
- a privacy, p3, Sensor, or rollback regression; or
- a specific HA `2026.7.1` incompatibility.

Do not block immediate attended direct control on future dashboard polish or
advanced actuator decoding. Do not claim the permanent control daemon is
already implemented. A pass freezes only this architecture and authorizes
offline preparation of the next bounded direct-UART packet.
