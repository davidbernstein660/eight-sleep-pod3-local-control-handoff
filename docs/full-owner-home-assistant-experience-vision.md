# Full-Owner Home Assistant Experience Vision

> **Long-term product ideas only.** The former claim that this file or the
> telemetry-only boundary is canonical is superseded. First-release scope
> and architecture are owned by `START_HERE.md` and
> `docs/frank-local-control-plan.md`.

## Status And Purpose

```text
status: durable owner product direction
scope: future Home Assistant experience, observability, and control
current implementation authority: none
current live-action authority: none
```

This document preserves the owner's intended destination across agent changes,
context compaction, and implementation phases. It is canonical for product
direction: what the completed local experience should strive to expose and how
it should feel.

It is not a wire-protocol contract, actuator authorization, safety case,
deployment instruction, or claim that every desired capability has already
been proven. Exact schemas and commands remain owned by separately reviewed
contracts. The accepted `telemetry_only` boundary remains unchanged until a
future control phase explicitly replaces it.

## Owner Intent

The goal is not a minimally functional replacement for the vendor app. The
goal is a polished, completely local owner experience that is at least as
clear and pleasant as the OEM interface while providing substantially more
observability, diagnostics, and legitimate owner control.

The default discovery posture is:

> If the hardware or software can meaningfully observe or control something,
> investigate it, document it, and offer it to the owner when it can be done
> accurately and safely. Start with the complete proven capability set; let
> the owner hide or prune excess presentation later.

No feature should be withheld merely to reproduce an artificial vendor
restriction. Conversely, no control should be invented from an unverified
field, unsafe assumption, or ambiguous diagnostic.

## Anti-Drift Principles

Future work must preserve these principles:

1. Full local ownership means transparent capability, behavior, limits, and
   evidence—not bypassing hardware protection blindly.
2. Everyday operation and advanced operation are two presentations of the
   same truthful state, not separate hidden implementations.
3. Requested state and confirmed physical/device state are always distinct.
4. Stale, malformed, inferred, and unknown data never appear as current fact.
5. Presentation animations never become control logic or safety evidence.
6. Every manual mode has visible scope, status, cancellation, timeout, and
   recovery behavior.
7. The owner can see why a command is refused or limited; interlocks are
   documented rather than opaque.
8. Secrets, hardware identity, and unfiltered diagnostics do not enter Git or
   broad MQTT telemetry merely in the name of openness.
9. No dormant command path is added to a telemetry-only phase “for later.”
10. Control arrives through a separately reviewed command and safety
    architecture after observation is trustworthy.

## Experience Structure

### Everyday Bed Page

Home Assistant should provide a dedicated sidebar page designed around the
physical bed rather than a generic entity list. The page should be responsive
and useful on wall tablets, desktop browsers, and phones.

The target presentation includes:

- a clear left/right bed representation;
- current, requested, and trend temperatures per side;
- simple setpoint controls using integer degrees in the owner's selected
  Fahrenheit or Celsius presentation;
- heating, cooling, idle, settling, unavailable, and fault indication;
- per-side presence when a reliable source is proven;
- pump, fan, flow, and thermal-system activity when proven;
- water, reservoir, link, freshness, and sensor-quality status;
- a concise maintenance/fault banner with an explanation and next action; and
- subtle state-driven animation, such as fan rotation, pump/flow motion, or a
  restrained thermal color transition.

Animations should make operation easier to understand. They must remain calm,
optional where practical, and never obscure exact numeric or fault state.

### Advanced Owner Console

A second view, reachable from the everyday page, should expose the complete
reviewed capability set:

- every validated sensor and status field;
- per-field source, unit, quality, and freshness;
- requested versus acknowledged versus observed state;
- bridge, MQTT, UART/parser, controller, and application health;
- counters, session/connection identity, and last-receipt information that do
  not reveal hardware identity;
- diagnostic-event history and dropped-event counters;
- manual actuator controls that have passed their own safety review;
- maintenance workflows, progress, cancellation, and evidence;
- current interlocks and the exact reason each one is active; and
- an exportable, sanitized troubleshooting bundle.

The console should favor completeness and precise naming. The owner may later
hide entities or reduce dashboard density without deleting the underlying
capability.

The ordinary Home Assistant device page should also remain useful for entity
inspection and diagnostics. The custom sidebar experience supplements it
rather than making the standard device representation misleading or empty.

## Desired Capability Inventory

The following list is a discovery and design target, not a claim of present
support.

| Capability | Desired presentation/control | Evidence status |
|---|---|---|
| Left/right temperature | current, target, trend, quality, integer °F/°C control | temperature observation proven; control pending |
| Thermal mode | heating, cooling, idle, settling, unavailable, fault | semantics require validation |
| Presence per side | clear occupied/unoccupied/unknown state and history | source and reliability unproven |
| Pump | state, speed/command, fault, manual timed control | protocol and safe bounds unproven |
| Fan | state, speed/command, fault, manual timed control | protocol and safe bounds unproven |
| TEC/thermal hardware | per-side activity, lockout/interlock, fault | partial diagnostic evidence only |
| Valves/solenoids/flow | state and meaningful control where hardware permits | inventory and protocol unproven |
| Front LEDs | state, brightness/color/mode if supported, manual control | hardware path unproven |
| Reservoir/water system | level/quality/flow/fault without false “safe” claims | semantics unproven |
| FDC1004/cap-water | raw reviewed meaning, quality, explicit unknown/fault | observed fault; interpretation unresolved |
| Firmware/application | version, build, session-safe status | observation partly proven |
| Network/bridge | MQTT, UART, freshness, parser, drops, reconnects | contract defined |
| Maintenance | prime, cancel, drain/purge/test workflows as proven | design pending |

Additional capabilities discovered later belong in this inventory before
being added ad hoc to a dashboard or command channel.

## Units And Entity Semantics

Canonical transport values should use one reviewed unit per field. Temperature
should remain Celsius on the wire unless a later contract explicitly changes
that choice. Home Assistant may present and accept Fahrenheit or Celsius
according to the owner's unit preference.

The daily UI should permit simple integer-degree adjustment. Internal command
resolution may be finer when the device supports it, but conversion,
rounding, valid range, and acknowledged applied value must be explicit.

Stable entity identifiers must not derive from IP address, display name, MAC,
serial number, or other hardware identity. Renaming the device or changing
the dashboard must not break history or automations.

Every meaningful control should expose, where applicable:

- requested value;
- acknowledged/applied value;
- observed physical result;
- transition/in-progress state;
- command age and timeout;
- refusal/interlock reason; and
- unavailable/unknown behavior.

## Full Control Without Hidden Restrictions

The eventual control design should expose every actuator and mode that is
both technically real and sufficiently understood. “Advanced” must not mean
an arbitrary vendor-style feature wall.

Hardware-preservation rules remain legitimate. Examples include preventing a
TEC from operating without proven flow, avoiding pump dry-running, bounding
unsafe temperatures or speeds, and ensuring a maintenance operation can be
cancelled. Such rules must be:

- derived from evidence;
- visible to the owner;
- documented with their rationale;
- tested;
- reflected in UI state; and
- kept separate from convenience defaults.

Manual pump, fan, LED, valve, or thermal control should normally use an
explicit timed lease. Expiry returns the device to a reviewed safe automatic
or off state. The UI must show the remaining lease, offer immediate cancel,
and avoid leaving a forgotten manual override active indefinitely.

An expert owner view may expose additional reviewed ranges or modes, but it
does not silently disable irreversible hardware protections.

## Command Architecture Requirements

Control requires a new contract and a deliberate capability expansion. The
current Pod bridge has no MQTT subscription and Home Assistant publishes
nothing; those properties remain load-bearing for `telemetry_only`.

A future command design must specify at minimum:

- an exact allowlisted command set and payload schema;
- separate command authorization and least-privilege broker ACLs;
- no retained commands;
- command identifiers, expiry, deduplication, and replay protection;
- requested, accepted, rejected, completed, cancelled, and timed-out states;
- acknowledgements that do not confuse receipt with physical completion;
- actual-state feedback independent of command response;
- reconnect, restart, and partially completed-operation behavior;
- per-actuator safe bounds, interlocks, and fallback;
- an owner-visible audit trail without secrets or hardware identity;
- a universal stop/cancel behavior appropriate to each operation; and
- proof that telemetry failure cannot silently leave an unsafe manual mode.

Simple temperature control should be the first ordinary actuation feature.
More direct pump, fan, LED, valve, and maintenance controls follow only after
their individual semantics and recovery behavior are proven.

## Priming And Maintenance Experience

Priming and maintenance must be explicit guided workflows rather than opaque
buttons. A workflow should include:

1. a named purpose and affected hardware;
2. physical and sensor preconditions;
3. an owner confirmation summarizing expected motion, sound, duration, and
   abort conditions;
4. progress with live observed evidence;
5. a clear cancel action;
6. a bounded timeout;
7. failure classification and recovery guidance;
8. final verification; and
9. a sanitized local record of what occurred.

The FDC1004/cap-water finding must be resolved or explicitly accounted for
before any prime workflow treats missing fault data as proof of water,
dryness, occupancy, or safety.

## Privacy And Diagnostic Openness

Owner visibility does not require broadcasting sensitive material. The
dashboard and integration may expose sanitized diagnostic meaning and local
counters while raw identity-bearing UART text remains in protected,
short-lived evidence storage.

Unknown diagnostics should remain dropped from MQTT and counted. If deeper
inspection is needed, provide a deliberate local troubleshooting export with
reviewed redaction rather than weakening the normal telemetry allowlist.

No password, token, key, private address, MAC, serial, or raw biometric/
occupancy stream belongs in tracked files.

## Implementation Sequence

The intended sequence is:

1. finish and commission trustworthy telemetry;
2. inventory every observable field and potential actuator;
3. build the first polished read-only bed page from stable entities;
4. validate additional observations such as presence, pump/fan state, flow,
   water, LEDs, and interlocks;
5. design and review the command/acknowledgement and safety contract;
6. implement simple per-side temperature control;
7. add individually reviewed advanced actuator controls;
8. implement guided prime and maintenance workflows; and
9. iterate on presentation, animations, entity pruning, dashboards, and
   automations using live owner feedback.

UI prototyping may begin earlier with simulated or recorded sanitized state,
but it must not create a control path or label unproven fields as real.

## Completion Standard

The final experience should let the owner answer, at a glance:

- What is each side doing?
- What did I ask it to do?
- What has the device actually acknowledged and physically demonstrated?
- Is each value fresh and trustworthy?
- Why is something unavailable, limited, or refusing a command?
- How do I safely stop or cancel the current operation?
- Where can I inspect every advanced capability and diagnostic?

If those answers require SSH, log archaeology, or guessing during ordinary
operation, the Home Assistant experience is not yet complete.
