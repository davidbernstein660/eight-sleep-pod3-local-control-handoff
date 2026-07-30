# Start Here

## Current Source Of Truth — 2026-07-30

This file replaces the former 963-line rolling chronology. The older
chronology remains recoverable from Git and the evidence notes, but it is
not a resume guide.

No Pod, Home Assistant, broker, UART, I2C, service, or live configuration
was contacted or changed during the latest sweep.

## Goal

First:

1. refill the deliberately drained Pod;
2. perform an attended flush/prime with a reliable automatic stop; and
3. leave the Pod stopped and observable.

Then ship a small first local release with:

- left and right current temperature;
- constrained left and right setpoint/on-off control;
- availability and fault state; and
- bounded prime plus cancel.

## Last Recorded State

Treat these as checkpoint facts to verify before live work:

- Pod power is off.
- The hydraulic loop is drained/unprimed.
- Owner SSH was previously established on hardened normal eMMC slot A.
- p3 is intended to remain unmounted.
- The stock `frank.service`, DAC, Capybara, and vendor thermal/cloud units
  are masked and inactive. The permanent design later starts a new isolated
  Frank unit, never the stock unit.
- Frozen application `1.4.122` / `d5b41de*` was previously proven live.
- The independent PCAL P0_0 Frozen reset path was proven to halt the MCU
  without sending UART bytes.
- Home Assistant has an enabled Mosquitto/MQTT setup with default discovery
  prefix `homeassistant`.
- The parked `custom_components/eight_sleep_pod3` source is inactive: no
  setup hook, config entry, device, or entity.

This read-only sweep did not revalidate live state.

## Correct Prime Incident Record

Two attended direct-UART primes completed normally:

- 20 seconds: one start write, one cancel write, active then inactive
  confirmed, `STATUS=success`;
- 120 seconds: the same successful sequence.

The later 600-second-source run did not stop normally. The helper:

1. transmitted the prime-start frame;
2. lost application framing;
3. entered its cancellation function;
4. refused to transmit cancel because healthy post-start application
   evidence was absent; and
5. exited with the pump still running.

The retained result states:

```text
P0B_START_WRITE_CALLS=1
P0B_CANCEL_WRITE_CALLS=0
P0B_CANCEL_REQUIRED=yes
P0B_CANCEL_CONFIRMED=no
P0B_ERROR=non-frame byte after application synchronization;
          cancellation path also failed;
          CANCEL NOT POSITIVELY CONFIRMED--REMOVE POD POWER
```

The owner removed Pod power. This was a software fail-safe defect, not an
operator-timing or shared-context problem. Reaching a cancellation function
is not equivalent to transmitting or confirming stop.

The current direct-prime helper is therefore not authorized for another
prime.

## Immediate Safety Delta — Offline Candidate; Review Pending

After prime start may have been transmitted:

1. retain normal UART cancel when the application channel is healthy;
2. require positive inactive-state confirmation;
3. if UART cancel cannot be sent or confirmed, automatically assert Frozen
   reset through PCAL P0_0 over I2C;
4. confirm reset hold by PCAL readback without depending on UART;
5. if both paths fail, report stop unconfirmed and require immediate Pod
   power removal; and
6. replace the source-frozen 600-second interval and every matching handoff
   literal with repeated invocations of at most 120 seconds each.

The working-tree candidate now implements all six items. Its host tests
reproduce the observed framing-loss case and prove one reset assertion occurs
when zero cancel frames are written. Reset stays held until a later explicit
release. Focused independent review returned PASS on 2026-07-30. That review
is not live authorization.

The next gate is separate, explicit owner authorization for one attended
refill/flush prime. Use bounded intervals, top up the reservoir, observe
return flow, inspect for leaks, and accept stop only as confirmed UART
inactive or confirmed reset hold.

## Permanent Architecture

```text
stock Frank --connects--> /run/eight-local/dac.sock <--listens-- owner bridge
                                                               |
                                                               v
                                    Mosquitto <-> Home Assistant discovery
```

Prime/cancel is included in the first release.

Do not continue the parked direct-UART telemetry runtime, HA PR #2/custom
component, or its large telemetry/lifecycle contract for this release.
Direct UART remains useful for the immediate refill and later recovery.

The detailed evidence and implementation gates are in
`docs/frank-local-control-plan.md`.

## Frank Facts Now Resolved

The exact retained Frank and Capybara artifacts were independently checked.

### Volatile Socket: Pass

Frank reads `DAC_SOCKET` with `getenv`. The persistent socket path comes
from the stock service, not the binary, so a custom service can use
`/run/eight-local/dac.sock`.

Frank is the client. The owner bridge must remove only a verified stale
socket and bind/listen before Frank starts. The old claim that Frank itself
binds/listens was wrong; those binary calls belong to linked OpenSSL BIO
code.

The stock `frank.service` must not be reused: it depends on
`persistent-manager.service`, works in `/persistent`, and sets a persistent
socket path.

### Volatile Persistent View: Required

Frank also directly constructs `/persistent/deviceinfo` and
`/opt/eight/config`, reads `device-id`, `device-label`, and `machine.json`,
and has settings/configuration paths below `/persistent`.

The owner initializer must build a private
`/run/eight-local/persistent/deviceinfo` tree from protected exact copies of
the target identity files, add `capybara.run_info`, and present the volatile
tree to Frank at `/persistent` and `/deviceinfo`. p3 remains unmounted and
all Frank writes below `/persistent` land only in `/run`.

The retained working artifacts contain neither identity file, its
metadata/hash, nor an earlier `/deviceinfo` topology capture. Do not infer or
synthesize them. Prefer acquiring the exact files offline from the protected
stock eMMC/cage backup. If they are absent there, a separate read-only target
acquisition must be designed and authorized.

### MCU Write Barrier: Pass With Required Isolation

Frozen and Sensor update on semantic-version inequality, including
downgrade. Invalid current-version data plus a valid bundle also updates.

Both state machines explicitly start the existing firmware without
programming when the selected bundle cannot be loaded. The custom Frank
service must therefore make the entire
`/opt/eight/lib/subsystem_updates` directory inaccessible in Frank's mount
namespace and drop `CAP_SYS_ADMIN`.

This covers Frozen plus every Sensor bundle variant. The unknown live Sensor
version is no longer a blocker. Do not build a UART proxy.

### Capybara: Replace, Do Not Run

Frank reads the hard-coded file `/deviceinfo/capybara.run_info` at runtime
but no direct ongoing IPC with the Capybara process was found.

Normal Capybara produces a small, stable camel-case JSON record for mode
`capybara` with empty metadata. A narrow owner initializer can create that
file in the volatile `deviceinfo` tree, safely prepare only Frozen
communications/reset and Sensor power, and keep the file visible to Frank.

Do not run full Capybara. It performs broad GPIO, persistent configuration,
network, Bluetooth, LED, loopback, and heartbeat-reset work that is outside
the local runtime.

### Frank Protocol: Resolved

The retained source confirms that the bridge listens, Frank connects,
messages end in two newlines, and the narrow command surface is:

```text
9/10  left/right finite duration
11/12 left/right temperature level
13    prime
14    status
18    stop prime
```

Status exposes current and target side levels, remaining durations,
water-level state, and prime state. The known required field names and
conversion are recorded in `docs/frank-local-control-plan.md`. They still
receive a read-only live semantic check before any bridge actuation.

The tested protocol core and its 23-test suite are now preserved in this
repository working tree. It is not yet deployable because it lacks the
listener, service/MQTT adapters, and independent I2C reset fallback.

## Exact Work Order

1. Completed offline candidate: reset fallback, host fault tests, at-most
   120-second invocations, matching helper pin, and active
   `RESET_FALLBACK_PRIME_HELPER_SHA256` interlock.
2. Completed focused independent review: PASS on 2026-07-30. No live
   contact occurred and the review granted no live authority.
3. Next: obtain explicit owner authorization for one attended refill/flush
   prime.
4. Acquire the two identity files from the protected backup and capture the
   raw `/deviceinfo` topology without printing identifier contents.
5. Build the small owner initializer, volatile persistent tree, and exact
   `run_info` generator offline.
6. Extend the preserved protocol core with the AF_UNIX listener.
7. Build a new Frank-local unit using the private persistent view, with
   p3-independent dependencies and the update directory inaccessible.
8. Validate the unit against target systemd 247 and prove the namespace
   barrier before Frank starts.
9. Start the bridge listener first, then commission Frank read-only; verify
   connection direction and status.
10. Add the smallest MQTT adapter and publish native discovery for two
   climate entities, status/fault
   sensors, and bounded prime/cancel controls.
11. Validate prime/cancel plus reset fallback through the bridge.
12. Enable constrained temperature commands only after finite lease/off
    behavior passes.

No architecture review is needed between these steps. Stop only for a failed
acceptance gate or a genuinely new fact.

## Remaining Implementation Gates

These are implementation facts, not architecture questions:

- Acquire exact `device-id` and `device-label` from the protected backup,
  recording metadata/hashes but not contents. They were not retained in the
  working artifacts.
- Capture raw `lstat`, `readlink`, and `findmnt` results for `/deviceinfo`
  while p3 is unmounted. No prior result was retained.
- Do the known status fields confirm their expected semantics during the
  read-only pass?
- Does command 18 confirm stop-prime behavior during a negative-only or
  reset-protected attended check?
- What stable broker address and dedicated MQTT account should the Pod use?
- What final temperature range and command lease does the owner want?

None blocks the separately authorized attended refill/flush or the following
offline implementation steps.

## Document Map

Current:

- `START_HERE.md`
- `docs/frank-local-control-plan.md`
- `NEXT_PHYSICAL_STEPS.md`
- `SESSION_PAUSE_STATUS.md`
- `notes/pod3-prime-reset-fallback-offline-review-20260730.md`

Load-bearing historical evidence:

- `notes/pod3-d1-bounded-prime-offline-review-20260730.md`
- `notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`
- `notes/pod3-r0w-idle-reset-hold-result-20260728.md`
- `notes/pod3-forensics-findings-20260701.md`

Everything else is background unless a current file links it.

## Authority Boundary

This reviewed candidate authorizes no Pod power, SSH, UART, I2C, service,
broker, Home Assistant, installation, enablement, merge, or deployment
action. Live commissioning still requires a separate, explicit owner
authorization.
