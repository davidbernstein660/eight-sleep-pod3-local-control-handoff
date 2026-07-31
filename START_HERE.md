# Start Here

## Current Source Of Truth — 2026-07-31

This file replaces the former 963-line rolling chronology. The older
chronology remains recoverable from Git and the evidence notes, but it is
not a resume guide.

The final minimum three-file namespace probe passed all 19 checks on target
systemd 247. It confirmed p3 unmounted, exact volatile binds, read-only
`/deviceinfo`, the firmware-update directory empty/inaccessible, no
`CAP_SYS_ADMIN`, UART-only device access, I2C denial, no hardware
descriptors, and the expected external-only network-isolation posture. It
reported `FNSP_LAST_STAGE=complete`,
`FNSP_TRANSACTION_CLEANUP=pass`, and `FNSP_RUNNER_STATUS=pass`. Frank,
hardware initialization, production services, and actuators did not run.
The namespace gate is closed.

The first commissioning attempt stopped in its outer preflight before any
write because `/etc/eight-local` already contained the preserved
`owner-access-state`. The corrected runner then passed focused review and
was used once. Runtime preparation and hardware initialization succeeded,
but the bridge exited with status 1 before readiness; Frank remained
inactive on a dependency failure. Cleanup stopped all custom units, removed
the marker, and passed. No actuator command ran, `owner-access-state` was
not read, and the owner powered the Pod off.

The retained output could not name the bridge cause because the service
discarded its caught exception and the runner journaled only Frank. Commit
`29bf4e3` fixed only those two diagnostic defects and independently passed
focused review.

One later authorized invocation of that reviewed runner reached only
`FRANK_COMMISSION_STAGE=preflight` and returned status 1 with empty stderr.
It performed no stage upload, marker creation, hardware initialization,
service start, Frank start, UART/I2C access, or command. Static review then
proved the runner was internally non-repeatable: its failed-start cleanup
deliberately preserved the installed files, while its next preflight
required those same files and units to be absent/not-found.

The monolithic commissioning runner is therefore retired for recovery. Keep
it only as the historical one-time installer record; do not add fresh/retry
state modes. Installation is already complete. Repeatable operation must use
the installed systemd units directly.

Because the retry stopped before staging, the target still has the
previously installed generic-error bridge
`598b3e00a328b002062feda3c7fe154b06ee3a865af62bd7c3cec64002c1d5dc`.
The reviewed diagnostic bridge
`887f5dae536cdfbd5d7640e7266e396c6cbd3063e79872312137caf889a523a9`
exists in Git but was not installed.

## Goal

First:

1. start stock Frank only through the reviewed private runtime;
2. validate command-14 status read-only and the independent I2C stop path;
3. refill/flush through Frank with a bounded attended prime; and
4. leave the Pod stopped and observable.

Then finish the small first local release with:

- left and right current temperature;
- constrained left and right setpoint/on-off control;
- availability and fault state; and
- bounded prime plus cancel.

## Last Recorded State

Treat these as checkpoint facts to verify before live work:

- The owner powered the Pod off after the failed-closed bridge start, later
  powered it on for the preflight-only retry, and has not subsequently
  confirmed power state in the retained transcript. Treat power state as
  unknown and reconfirm it before any target contact. No live action is
  authorized.
- The latest direct prime ran for about 40 seconds before stopping normally;
  the refill/flush is incomplete, so do not infer that the loop is either
  fully drained or fully primed.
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

This read-only capture revalidated only the facts explicitly listed above.

## Direct-UART Incident Record And Retirement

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

The later authorized 120-second D-1 attempt stopped at about 39.97 seconds
because the custom parser treated a valid HDLC escape pair as corruption.
Independent reconstruction with byte de-stuffing consumed all 1992 bytes as
57/57 CRC-valid frames. The normal cancel was sent and the raw stream
positively reported cancel acknowledgement, both pumps off, and final prime
state inactive. The owner then powered the Pod off.

This is the decisive architectural result: the direct stack failed on a
transport feature stock Frank already implements. Do not repair or run the
D-1 prime stack again. Retain its reset helper and evidence for history, but
all future refill, prime, temperature, and status work goes through Frank.

## Frank Hardware Safety Delta — Reviewed Offline

The local-Frank PCAL state family is now explicit:

```text
cold              ff7fff77
Frank ready       fc7ffd75
Frozen reset held fc7ffc75
```

The reviewed initializer performs only `02 fc`, `06 fd`, `07 75`, in that
order, with exact readback after each write. It enables Frozen
communications and Sensor power, preloads the reset latch low, leaves reset
released, performs no reset pulse, and never writes Output Port 1.

The reviewed Frank reset helper changes `fc7ffd75` to `fc7ffc75` with one
`06 fc` write. Its matching release helper uses one `06 fd` write. Both
retain the stock Frank mask and Capybara/I2C-owner gates while intentionally
allowing the custom local Frank process to be running. Focused independent
review returned PASS on 2026-07-31. This grants no live authority.

Carry these rules into commissioning and the bridge:

1. if initialization aborts after any write, do not hand-write recovery
   registers or rerun another helper; power-cycle the stopped Pod to restore
   the cold PCAL state;
2. before trusting reset fallback, prove read-only that Frank holds no
   `/dev/i2c-1` descriptor; and
3. reset assertion is idempotent at the bridge level: read PCAL first and
   treat the exact already-held state as confirmed safe instead of reporting
   a false stop failure.

## Permanent Architecture

```text
stock Frank --connects--> /run/eight-local/dac.sock <--listens-- owner bridge
                                                               |
                                                               v
                                    Mosquitto <-> Home Assistant discovery
```

Prime/cancel is included in the first release.

Do not continue the direct-UART prime/telemetry runtime, HA PR #2/custom
component, or its large telemetry/lifecycle contract for this release.
Direct UART remains only a bounded recovery tool for bootloader/application
transition when Frank cannot yet own Frozen.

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

The same hash-pinned stock unit explicitly uses `Type=notify`. The retained
Frank binary links `libsystemd.so.0`, imports `sd_notify`, has an AArch64
jump-slot relocation for that symbol, and contains `READY=1`. The custom
unit therefore preserves `Type=notify`; explicit `NotifyAccess=main` matches
the stock unit's implicit systemd default.

### Volatile Persistent View: Required

Frank also directly constructs `/persistent/deviceinfo` and
`/opt/eight/config`, reads `device-id`, `device-label`, and `machine.json`,
and has settings/configuration paths below `/persistent`.

The owner initializer must build a private
`/run/eight-local/persistent/deviceinfo` tree from protected exact copies of
the target identity files, add `capybara.run_info`, and present the volatile
tree to Frank at `/persistent` and `/deviceinfo`. p3 remains unmounted and
all Frank writes below `/persistent` land only in `/run`.

An offline candidate now performs that exact copy without decoding, printing,
or emitting hashes of either identity. It requires direct root-owned source
files of the retained exact sizes, writes atomic root-only volatile copies,
and generates the fixed 36-byte `capybara.run_info`. Runtime preparation is
a separate one-shot so neither the long-running bridge nor Frank can read
the protected source directory.

The exact identity files were acquired from the checksum-verified protected
stock cage backup on 2026-07-31 without printing their contents. Their
archive metadata and content hashes were verified, and exact copies now live
in a root-only source outside Git. The backup was then unmounted and
kernel-locked read-only. A separate authorized target capture on 2026-07-31
proved p3 unmounted, `/persistent/deviceinfo` absent, and `/deviceinfo` an
independent tmpfs mount rather than a symlink. The reviewed second bind is
therefore required.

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

The custom Frank unit candidate implements both barriers, permits only
`/dev/ttymxc0` and `/dev/ttymxc2`, and runs four pre-start negative checks
for the known Frozen/Sensor bundle paths. Its exact mount namespace still
requires target validation before Frank may start.

### Capybara: Replace, Do Not Run

Frank reads the hard-coded file `/deviceinfo/capybara.run_info` at runtime
but no direct ongoing IPC with the Capybara process was found.

Normal Capybara produces a small, stable camel-case JSON record for mode
`capybara` with empty metadata. A narrow owner initializer can create that
file in the volatile `deviceinfo` tree, safely prepare only Frozen
communications/reset and Sensor power, and keep the file visible to Frank.

The volatile-runtime candidate generates the exact source-derived bytes and
verifies SHA-256
`5bf79c816d536c6ca6abddab38c3341ccbb72ea8b6bf46a1ac5b8aec21db34f8`
without running Capybara.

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

The tested protocol core and its 23-test suite are preserved in this
repository working tree. The independent Frank-state I2C reset fallback now
exists as a reviewed offline candidate. The listener now exists as a
separately reviewed offline adapter. The reviewed command-14-only service
binds that listener, announces readiness before Frank starts,
polls only privacy-filtered status, and writes an identity-free volatile
status document. The MQTT, prime/stop, and thermal adapters remain.

The read-only service failure posture is deliberate:

1. bridge failure deactivates Frank through `BindsTo=`;
2. the bridge may restart by itself, but Frank remains down until an
   operator explicitly restarts the reviewed Frank transaction;
3. never restart the runtime one-shot alone under a live bridge/Frank,
   because systemd removes and recreates `/run/eight-local`; and
4. target systemd reports `-SECCOMP`, so `RestrictAddressFamilies=`,
   `LockPersonality=`, and `RestrictSUIDSGID=` are portability-only rather
   than enforced isolation. Reconfirm the Firewalla permanent-MAC policy
   before commissioning; do not expect `EAFNOSUPPORT` from the unit.

These rules are safe only for command-14 commissioning. Once command 13
exists, stopping Frank or the bridge is not an actuator stop: normal
command-18/inactive confirmation and independent reset fallback must run
before service teardown can be treated as safe.

## Exact Work Order

1. Completed: retire the direct-UART prime path after the HDLC de-stuffing
   reconstruction proved the latest capture valid and normal cancel
   confirmed.
2. Completed: acquire and privately preserve exact `device-id` and
   `device-label` from the protected backup without exposing contents.
3. Completed offline and independently reviewed PASS: fixed Frank hardware
   initializer plus matching one-write reset hold/release helpers.
4. Completed offline and independently reviewed PASS: AF_UNIX
   listener/session manager and privacy-filtered command-14 path.
5. Completed offline and independently reviewed PASS: exact volatile
   identity/run-info preparation plus the command-14-only service.
6. Completed offline and independently reviewed PASS: four
   installation-disabled, marker-gated units that separate runtime
   preparation, hardware initialization, bridge ownership, and isolated
   stock Frank.
7. Completed read-only: captured the raw p3-unmounted `/deviceinfo`
   topology, confirmed target systemd 247, and reauthenticated the stock
   Frank unit/binary hashes.
8. Completed offline and independently reviewed PASS: a temporary
   `/run`-only checker/unit validates the exact mount namespace and
   directives on target systemd 247 without starting Frank.
9. Completed live PASS: the final three-file transient probe passed all 19
   namespace checks and cleaned up exactly. No more probe work remains.
10. Completed offline and independently reviewed PASS: commit `29bf4e3`
    retains the bridge exception type/message and journals all four custom
    units.
11. Completed live/no-change result: the reviewed runner's retry stopped in
    preflight because it required the installation preserved by its own
    prior cleanup to be absent. Retire that runner for recovery; do not add a
    two-state retry mode.
12. Next target action, only after separate owner authorization: read the
    bridge journal for the previous and current boot before writing or
    starting anything:
    `journalctl -u eight-local-frank-bridge.service --no-pager -b -1` and
    the same command with `-b`.
13. Only if retained journals do not answer the failure: build and review
    one small bridge-only recovery transaction. It must verify the installed
    hashes, replace only the bridge script, recreate the enable marker,
    start only the bridge unit, require `ActiveState=active` and
    `SubState=running`, reject a condition-skipped start, capture the bridge
    journal, stop bridge/runtime, and remove the marker. It must not start
    hardware or Frank.
14. Separately authorize the first Frank command-14 start only after the
    bridge is proven. Start `eight-local-frank.service` and let systemd pull
    its reviewed dependencies; then validate status, Sensor readiness, and
    zero Frank `/dev/i2c-1` descriptors.
15. Build the explicit Frank control adapter on the reviewed protocol core:
    bounded setpoints and finite leases, bounded prime, command 18, inactive
    status confirmation, and independent reset fallback.
16. Build bidirectional MQTT with a dedicated account/ACL, command
    subscriptions, ordinary state/availability, and native discovery for
    two climate entities plus status and maintenance entities.

Do not reopen the Frank architecture or revive direct UART. Stop at the
explicit review and authorization boundaries above.

## Remaining Implementation Gates

These are implementation facts, not architecture questions:

- During read-only Frank commissioning, prove it holds no `/dev/i2c-1`
  descriptor before reset fallback is trusted.
- Measure Sensor readiness rather than embedding a guessed startup delay.
- Do the known status fields confirm their expected semantics during the
  read-only pass?
- Does command 18 confirm stop-prime behavior during a negative-only or
  reset-protected attended check?
- What stable broker address and dedicated MQTT account should the Pod use?
- What final temperature range and command lease does the owner want?

These facts do not block further offline implementation. The read-only Frank
gate and command-18/reset-protected stop validation must pass before any
later refill/flush through Frank.

## Document Map

Current:

- `START_HERE.md`
- `docs/frank-local-control-plan.md`
- `NEXT_PHYSICAL_STEPS.md`
- `SESSION_PAUSE_STATUS.md`
- `notes/pod3-prime-reset-fallback-offline-review-20260730.md`
- `notes/pod3-frank-runtime-service-review-20260731.md`
- `notes/pod3-frank-target-topology-read-only-result-20260731.md`
- `notes/pod3-frank-systemd247-namespace-probe-review-20260731.md`
- `notes/pod3-frank-systemd247-namespace-probe-first-run-failure-20260731.md`
- `notes/pod3-frank-read-only-commission-runner-review-20260731.md`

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
