# Frank Local-Control Plan

## Status

This is the current technical design as of 2026-07-31. It is subordinate
only to `START_HERE.md`.

The conclusions below were checked directly against retained artifacts. No
Pod, Home Assistant, broker, service, UART, I2C, or repository-external
configuration was contacted or changed during this sweep.

## Decision

Use the stock Frank binary as the sole long-running owner of the Frozen and
Sensor UARTs:

```text
Frozen + Sensor
      ^
      | stock UART protocols
      v
stock Frank --connects--> /run/eight-local/dac.sock
                              ^
                              | bridge binds/listens
                              v
                     small owner bridge
                              |
                              | MQTT
                              v
             Mosquitto <-> Home Assistant discovery
```

The first release includes left/right temperature control and prime/cancel.
It does not use the parked custom Home Assistant component or the
multi-process direct-UART telemetry stack.

The direct-UART prime stack is retired after it rejected valid HDLC byte
stuffing that stock Frank already handles. Direct Frozen UART remains only a
bounded bootloader/application recovery tool when Frank cannot yet own the
MCU; it is not a refill, telemetry, or permanent control path.

## Independently Authenticated Inputs

The proprietary artifacts remain outside this repository.

| Artifact | SHA-256 |
|---|---|
| retained `frankenfirmware` | `0cc60d12bdf18d2b278952a505459f2af8aa88695f1093f11c27959b6f331b15` |
| retained `frank.service` | `72f297c5c4a0a6a22809bded714f3e650b6bc4ffabd02d3641621bae8ba7a367` |
| retained `firmware-frozen.bbin` | `1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd` |
| retained `firmware-sensor.bbin` | `a377d1be27d868c65fa4c90a34f70e9d3d45580236f67905ec56fe84cc595ba2` |
| retained `Eight.Capybara` | `87592776b97079f9c59a9b32c28c2488420c25fb1dd8ef447ebb14d51f179018` |

Frank is a stripped AArch64 PIE. Independent AArch64 disassembly, string and
relocation inspection, BBIN header inspection, retained raw UART evidence,
and decompilation of the exact embedded Capybara managed assemblies produced
the findings below. The socket direction and protocol were also checked
against the retained, clean Free Sleep source checkout at commit
`dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1`.

## Frank Facts Now Resolved

The resolved Frank architecture belongs here rather than in the resume guide.
The findings below are the detailed authority for the compact state in
`START_HERE.md`.

### Finding 1: Frank Connects To An Environment-Controlled Socket

Frank contains `DAC_SOCKET` at file offset `0x2312a8`. At virtual addresses
`0x4ddcc` through `0x4de04`, it loads that name, calls `getenv`, constructs a
string from the result, and passes it into the DAC local-stream setup.

Frank is the client, not the listener. Its ASIO socket path reaches
`connect()` at `0x631b4`, and the nearby Frank log text reports connection
attempts and retries. The retained Free Sleep implementation independently
matches this direction: `UnixSocketServer` removes a stale pathname,
binds/listens, and waits for Frank to connect.

The binary also imports `bind`, `listen`, and `accept`, but the previously
cited calls at `0x17ebe0`, `0x17eecc`, and `0x17f01c` are generic OpenSSL BIO
server code linked into the binary. They do not establish Frank's DAC socket
role.

Neither `/persistent/deviceinfo/dac.sock` nor `/deviceinfo/dac.sock` is
hard-coded in Frank.

The persistent path comes from the stock unit:

```ini
After=persistent-manager.service
Wants=persistent-manager.service
Type=notify
WorkingDirectory=/persistent
Environment=DAC_SOCKET=/persistent/deviceinfo/dac.sock
ExecStart=/opt/eight/bin/frankenfirmware
```

`Type=notify` is not inferred from the new bridge. Both independently
retained copies of the exact stock unit are byte-identical and hash to the
authenticated value above. The exact retained Frank binary also:

- declares `libsystemd.so.0` in `DT_NEEDED`;
- imports `sd_notify@LIBSYSTEMD_209`;
- has an `R_AARCH64_JUMP_SLOT` relocation for `sd_notify`; and
- contains the literal `READY=1`.

The stock unit omits `NotifyAccess=`, for which a `Type=notify` service gets
the implicit `main` setting. The custom unit makes that same access explicit.
Changing it to `Type=exec` would discard the vendor's evidenced readiness
contract.

Therefore:

- Frank can connect to `/run/eight-local/dac.sock`;
- the owner bridge must create the parent, remove only a verified stale
  socket, and bind/listen before Frank starts;
- `RuntimeDirectory=eight-local` is supported by the target's systemd 247;
- the stock unit must not be reused unchanged because it explicitly pulls
  in persistent storage and uses `/persistent`; and
- the custom unit must not depend on `persistent-manager.service`.

### Finding 2: Frank Still Has Direct Persistent-State Dependencies

Changing `DAC_SOCKET` and `WorkingDirectory` does not make Frank independent
of p3. Frank constructs these paths during startup:

```text
/persistent
/persistent/deviceinfo
/opt/eight/config
```

Its `DeviceInfo` implementation reads `device-id`, `device-label`, and
`machine.json`. The device label supplies the hardware revision used to
select the correct `machine.json` section and UART mapping. Frank also
contains direct settings/configuration paths below `/persistent`, including
`AdjustableBaseConfiguration.json`, `B12Configuration.json`, and
`settings/settings.cbr`.

The simple safe design is one private volatile compatibility tree:

```text
/run/eight-local/persistent/
└── deviceinfo/
    ├── device-id
    ├── device-label
    └── capybara.run_info
```

At installation, copy the exact target `device-id` and `device-label` into a
root-only source outside Git. At each boot, the owner initializer copies
them into this `/run` tree and generates `capybara.run_info`. Frank's private
mount namespace then presents the volatile tree at `/persistent` and the
same `deviceinfo` directory at `/deviceinfo`.

The offline runtime-preparation candidate now implements this exact file
boundary. It accepts no production arguments, validates a direct
root-owned `0600` source with the retained exact sizes, copies both values
without decoding or emitting their hashes, writes atomic `0400` volatile
files, and generates the exact run-info bytes. A separate root-only
one-shot owns the source access; the long-running bridge, hardware
initializer, and Frank units make all of `/etc/eight-local` inaccessible.
This also hides the unrelated preserved `owner-access-state`; the runtime
one-shot alone retains its exact identity-source view.

This identity gate closed on 2026-07-31. The attached `POD3BACKUP` matched
its recorded geometry, label, UUID, filesystem, and marker. Both preserved
archives passed their recorded SHA-256 checks. The exact `device-id` and
`device-label` were found in the cage archive, their archived owner/mode,
size, and content hashes were checked without printing either value, and
exact copies were placed in a root-only source outside Git. The backup was
then unmounted with both block layers locked read-only.

Do not record the identifier contents in this repository. The authorized
2026-07-31 read-only capture proved that p3 was unmounted,
`/persistent/deviceinfo` was absent, and `/deviceinfo` was a real
root-owned `1777` tmpfs mount point rather than a symlink. The second
read-only bind is therefore required. The sanitized evidence is
`notes/pod3-frank-target-topology-read-only-result-20260731.md`.

Keep the accepted slot-A `/opt/eight/config/machine.json` visible read-only;
its retained accepted SHA-256 is
`e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470`.
All Frank writes below `/persistent` must land in `/run`, never on p3 or the
underlying root filesystem.

Before launch, prove in Frank's exact namespace that:

1. p3 is unmounted;
2. `/persistent` resolves to the `/run` compatibility tree;
3. `/deviceinfo` resolves to that tree's `deviceinfo`;
4. the two identity files match their protected source hashes without
   printing their contents; and
5. the selected machine configuration maps Frozen to `/dev/ttymxc2` and
   Sensor to `/dev/ttymxc0`.

The exact read-only `lstat`, `readlink`, and `findmnt` result for
`/deviceinfo` decided that the second bind mount is needed. It did not
change the architecture.

### Finding 3: Firmware Updates Are Equality-Gated

Frank does not implement a newer-than comparison for either MCU. It compares
the packed on-board semantic version with the packed bundled semantic
version. Equality skips programming; any inequality enters the updater. A
valid older bundle can therefore cause a downgrade.

For Frozen:

- bundle path: `/opt/eight/lib/subsystem_updates/firmware-frozen.bbin`;
- compare: `0xf4718` through `0xf4728`;
- unequal update path: `0xf474c` through `0xf4768`;
- equal jump/start path: `0xf4880`;
- missing or invalid bundle path: `0xf4844` through `0xf4878`.

For Sensor:

- hardware code below `0x700` selects
  `firmware-sensor-legacy.bbin`;
- `0x700` through `0x7ff` selects `firmware-sensor.bbin`;
- above `0x7ff` selects `firmware-sensor-g0.bbin`;
- compare: `0xbdf68` through `0xbdf78`;
- unequal update path: `0xbdf9c` through `0xbdfb8`;
- equal jump/start path: `0xbe0b4`;
- missing or invalid bundle path: `0xbe078` through `0xbe0ac`.

If current MCU version parsing fails but a valid bundle loads, Frank also
enters the update path. Build strings are not part of the load-bearing
comparison.

The retained BBIN headers contain:

| MCU | Bundled semantic version | Four-byte build field |
|---|---:|---|
| Frozen | `1.4.122` | `d5 b4 1d e9` |
| Sensor | `3.3.1` | `df 92 f4 cd` |

Retained live Frozen evidence reports `1.4.122` / `d5b41de*`. No retained
live Sensor version was found.

#### Required Write Barrier

Sensor-version discovery is not a prerequisite. Both MCU state machines
explicitly log “no firmware update, starting fw anyway” and invoke the
existing-firmware start path when their selected bundle cannot be loaded.

The custom Frank service must make the entire directory below inaccessible
inside Frank's mount namespace:

```ini
InaccessiblePaths=/opt/eight/lib/subsystem_updates
CapabilityBoundingSet=~CAP_SYS_ADMIN
```

Hiding the directory covers Frozen, all three possible Sensor bundle names,
and the other subsystem payload paths in the same directory. Dropping
`CAP_SYS_ADMIN` prevents a privileged Frank process from undoing the
namespace barrier. The target's upstream systemd v247
documentation explicitly supports `InaccessiblePaths=` and describes it as
making the named hierarchy inaccessible inside the service namespace:

```text
https://github.com/systemd/systemd/blob/v247/man/systemd.exec.xml
```

Before installation, the final unit must pass an offline systemd-247 syntax
check and a namespace probe proving that:

1. the exact Frank execution context cannot open any file in the update
   directory;
2. Frank can still open both UARTs and its required configuration;
3. the runtime socket, volatile persistent tree, and run-info file remain
   visible; and
4. no `CAP_SYS_ADMIN` capability remains; and
5. the target still reports `-SECCOMP`, with no acceptance claim crediting
   `RestrictAddressFamilies=`, `LockPersonality=`, or
   `RestrictSUIDSGID=` as enforced.

This is simpler and stronger than a UART proxy. No proxy is selected.

The present custom-unit candidate contains the directory barrier, removes
`CAP_SYS_ADMIN`, permits only the two known UART device nodes, and performs
negative pre-start checks for all four selected Frozen/Sensor bundle names.
Host `systemd-analyze verify` passes against a disposable copy of the
retained Pod unit graph. That is not a substitute for the still-required
target-systemd and exact-namespace proof.

The command-14-only failure posture is intentionally conservative:

- `BindsTo=eight-local-frank-bridge.service` deactivates Frank when the
  bridge fails;
- `Restart=on-failure` may bring the bridge back by itself, but it does not
  pull Frank back in, so the stable post-fault state is bridge up/status
  unavailable and Frank down until explicit operator restart;
- never restart `eight-local-frank-runtime.service` alone under a live
  bridge/Frank, because stopping that unit removes its
  `RuntimeDirectory=eight-local`; stop/restart the complete reviewed
  transaction instead; and
- the target's systemd 247 reports `-SECCOMP`. Consequently
  `RestrictAddressFamilies=AF_UNIX`, `LockPersonality=yes`, and
  `RestrictSUIDSGID=yes` are inert on this build and remain in the units
  only for portability. Absence of `EAFNOSUPPORT` is not isolation
  evidence. Network isolation rests on the previously validated Firewalla
  permanent-MAC policy, which must be reconfirmed before commissioning.

The capability setting is scoped to preventing accidental namespace
teardown; it is not hostile-root containment. The private identity source is
inaccessible, but the volatile `/persistent/deviceinfo` copy sits below a
writable bind and must not be described as protected from Frank by `0400`
alone while Frank retains `CAP_DAC_OVERRIDE`. The captured topology confirms
that `/deviceinfo` is a separate tmpfs mount target. Its read-only bind does
not by itself make the same files read-only through
`/persistent/deviceinfo`; the exact namespace probe must record that
property explicitly.

### Finding 4: Frank Needs Capybara's File, Not Its Process

The stock unit waits for a nonempty:

```text
/deviceinfo/capybara.run_info
```

Frank independently opens that hard-coded path at `0xf6204` through
`0xf6214`, parses `mode` and `metaData`, and uses the result in its Frozen
runtime. A runtime caller at `0xf67d8` can reread it and construct a
four-byte Cavia configuration message at `0xf6848` through `0xf687c`.

No Frank-to-Capybara socket, pipe, or other direct ongoing IPC was found.
The continuing dependency is on the file and its content.

The exact Capybara assemblies define:

```csharp
record CapybaraRunInfo(
    LaunchType Mode,
    IReadOnlyDictionary<string, string> MetaData);
```

The writer uses camel-case JSON, camel-case enum strings, and UTF-8 with a
byte-order mark. Normal startup without a factory loopback selects
`LaunchType.Capybara`. Metadata update calls occur only in the separate
Cavia factory-test service; the normal Capybara service does not add
metadata.

The source-derived normal file is therefore 36 bytes:

```text
ef bb bf + {"mode":"capybara","metaData":{}}
```

Its expected SHA-256 is:

```text
5bf79c816d536c6ca6abddab38c3341ccbb72ea8b6bf46a1ac5b8aec21db34f8
```

This byte sequence is derived from the exact serializer implementation, not
from a retained live copy. The replacement helper must generate it in a
host test, check the exact bytes/hash, and keep it visible at Frank's
hard-coded path for Frank's full lifetime.

The owner initializer should write this file to
`/run/eight-local/persistent/deviceinfo/capybara.run_info`, verify its exact
bytes and hash, and make the shared volatile `deviceinfo` view visible for
Frank's full lifetime.

The offline candidate does so with exact 36-byte output, mode `0400`, and
atomic replacement. Its focused host tests recompute the fixed hash and
verify byte equality.

### Finding 5: Do Not Run Capybara

Capybara is not a small Frank prerequisite. Before and after writing
`run_info`, its normal startup:

- initializes the broad Pod hardware abstraction;
- writes PCAL6416A output and direction pairs;
- enables the main LED and attempts I/O-board control;
- runs a loopback test;
- pulses Frozen reset;
- enables Frozen communications and Sensor power;
- writes device configuration under `/persistent`;
- requires NetworkManager and BlueZ and power-cycles Bluetooth; and
- runs a heartbeat monitor that can reset Frozen again.

That is unnecessary authority and conflicts with the local design.

A small owner initializer will replace only the required preparation. It
must use the already-proven PCAL output-before-direction ordering and fixed
device/address/register identities. Its maximum required pin scope is:

- P0_0 Frozen reset: pre-load its output latch low, normally leave direction
  input/high-Z, pulse output-low for 100 ms only when starting/resetting, and
  retain output-low as the independent emergency stop;
- P0_1 Frozen communications: output-low/enabled; and
- P1_1 Sensor power: output-high/enabled so stock Frank can own both MCUs.

It must preserve every unrelated PCAL bit. It must not reproduce Capybara's
LED, EEPROM, I/O-board, Bluetooth, Wi-Fi, persistent-config, or heartbeat
work.

The exact pin map and safe ordering are retained in
`notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`.

### Finding 6: The Minimal Frank Protocol Is Already Known

The retained Free Sleep source establishes the wire framing and status
surface:

- the bridge listens and Frank connects;
- requests and responses end with two newline bytes;
- commands `9` and `10` set finite left/right duration;
- commands `11` and `12` set left/right temperature level;
- command `13` starts prime;
- command `14` requests status; and
- the retained command map records command `18` as stop-prime; confirm it
  with a negative-only or reset-protected attended check before relying on
  it.

Command `14` returns these required fields:

```text
tgHeatLevelR  tgHeatLevelL
heatTimeL     heatLevelL
heatTimeR     heatLevelR
sensorLabel   waterLevel
priming       settings
```

`heatLevelL/R` are the current side levels, `tgHeatLevelL/R` are the target
levels, `heatTimeL/R` are remaining finite durations, and `priming` reports
prime state. The known level conversion is linear from `-100` to `100`,
corresponding to 55–110 °F around 82.5 °F at level zero. `waterLevel` is a
health input. `sensorLabel` is identity-bearing and must be validated but
not published.

The preserved repository bridge core already implements the exact
allowlist, bounded parser, finite thermal leases, bounded prime, and identity
suppression:

| Repository artifact | SHA-256 |
|---|---|
| `scripts/pod3_frank_local_control.py` | `ad16e33bbae71f959bafd4230d484e01edb3822b3321b1dd8ae7d3bc0e343df7` |
| `tests/test_pod3_frank_local_control.py` | `580ef44c4c861ef980c97d67afd94d5b409b307fb0e0a5731b654816243c0dba` |

It originated in branch `agent/frank-local-bridge-core-2026-07-30`; the
three reviewed artifacts are now preserved in this repository working tree.
Its 22 focused tests pass. It is not a deployable service: it has no
listener, startup adapter, MQTT layer, or service isolation. A matching
listener/status adapter and a Frank-state I2C reset candidate now exist
separately. The reviewed packet assembled the listener into an
installation-disabled, command-14-only service, isolated stock Frank behind
separate runtime/hardware units, and was later installed. The target
topology and final 19-check systemd-247 namespace gates passed on
2026-07-31; the probe
then cleaned up exactly and is closed. The first commissioning attempt
stopped in outer preflight before any write because
`/etc/eight-local/owner-access-state` already existed. The corrected runner
then prepared runtime and hardware successfully, but the bridge exited
before readiness and Frank never started. Cleanup passed and the Pod was
powered off. Commit `29bf4e3` retained the bridge exception and all four
custom-unit journals and passed review.

The next authorized runner invocation stopped in remote preflight without
changing a project file, marker, service, hardware state, or command. The
runner had preserved the installed files after its failed start but required
those files and units to be absent/not-found on retry. That lifecycle
contradiction retires the monolithic runner for recovery. The persistent
installation is already complete; repeatable operation uses the installed
units directly. A later bridge-only diagnostic installed the reviewed
reason-preserving bridge and reported the exact failure: target Python lacks
`dataclasses`. It cleaned up without starting hardware or Frank. Commit
`be40028` replaces the two frozen dataclasses with immutable `__slots__`
records, removes `decimal`, and narrows the protocol boundary to Frank's
native integer level. Its 558-test suite passed. A read-only target probe
then returned exactly `ok` for `enum` and `threading`, completing the known
deployed import surface without a file write or unit start. The target still
has the preceding core until the next reviewed commissioning transaction.

The current bridge has no MQTT, prime/stop, or thermal adapter. Existing
repository MQTT code is publish-only telemetry infrastructure: it has no
Frank command subscription or Home Assistant discovery publication. The
accompanying core review evidence is
`notes/pod3-frank-local-control-core-review-20260730.md`.

## Independent Stop Requirement

The observed 600-second-source prime incident proves that UART cancel cannot
be the only stop path. Once a prime start may have been sent:

1. use Frank's/direct UART's normal cancel while its application channel is
   healthy;
2. require positive inactive-state confirmation within a short fixed grace
   period;
3. if cancel cannot be sent or confirmed, assert P0_0 Frozen reset through
   the independent I2C expander path;
4. confirm reset hold by PCAL readback, without consulting UART; and
5. if I2C reset also fails, declare stop unconfirmed and direct immediate
   Pod power removal.

Success means either confirmed normal cancel or confirmed reset hold. Merely
calling a cancellation function is not success.

The direct-UART prime path is retired. The permanent bridge must use the
reviewed Frank-state helpers:

```text
initialize ff7fff77 -> fc7ffd75
hold       fc7ffd75 -> fc7ffc75  (one 06 fc write)
release    fc7ffc75 -> fc7ffd75  (one 06 fd write)
```

Focused independent review passed on 2026-07-31. The initializer performs no
reset pulse and never writes Output Port 1. The hold/release helpers allow
the custom `frankenfirmware` process while retaining the stock Frank mask,
Capybara absence, kernel-binding, and exclusive-I2C-owner gates.

Three operational requirements remain load-bearing:

1. a partial initializer is not rerunnable; with Frank still stopped,
   power-cycle back to the exact cold state rather than hand-writing repair
   registers;
2. first read-only commissioning must prove Frank holds no `/dev/i2c-1`
   descriptor; and
3. the bridge must read PCAL before fallback and treat exact
   `fc7ffc75` as already-confirmed reset hold rather than a failed second
   assertion.

The smart plug remains the final physical fallback. Review did not grant
live authority.

The read-only unit lifecycle is not an actuator stop. Stopping the bridge or
Frank leaves the MCU running. Before command 13 is exposed, the permanent
bridge must send command 18, confirm inactive command-14 state, and assert or
confirm independent reset on any unconfirmed stop. A systemd stop alone
must never discharge that obligation.

## Minimal First Release

The bridge is deliberately narrow:

- one AF_UNIX listener and one accepted Frank connection;
- one state poll/decoder;
- two climate entities, left and right;
- current-temperature and fault/availability sensors;
- fixed-range temperature commands with a local finite lease;
- one bounded prime action and one cancel action;
- a local watchdog that cancels or asserts reset when the socket/state path
  fails; and
- retained Home Assistant MQTT discovery plus ordinary non-retained state.

Home Assistant already has an enabled MQTT integration, MQTT v5 broker
connection on port 1883, and default discovery prefix `homeassistant`.
The parked custom component has no config entry, device, or entity and
should remain inactive.

The Pod bridge should use a dedicated MQTT account. The only Home Assistant
facts still needed later are a stable broker address (DHCP reservation or
local DNS) and the dedicated credentials/ACL. They do not block the Pod-side
offline implementation.

## Implementation Order

1. Completed: retire the direct-UART prime path after correct HDLC
   de-stuffing proved the latest capture valid and normally cancelled.
2. Completed: acquire and privately preserve exact target identity files
   from the checksum-verified backup without exposing contents.
3. Completed offline and reviewed PASS: fixed hardware initializer and
   matching one-write Frank reset hold/release helpers.
4. Completed offline and reviewed PASS: the small AF_UNIX listener/session
   manager and privacy-filtered command-14 path.
5. Completed offline and reviewed PASS: exact volatile identity/run-info
   preparation and command-14-only service.
6. Completed offline and reviewed PASS: separate
   installation-disabled runtime, hardware, bridge, and isolated Frank
   units. The stock unit remains untouched and masked.
7. Completed read-only: p3 was unmounted, `/deviceinfo` was confirmed as an
   independent tmpfs mount requiring the second bind, target systemd was
   confirmed as 247, and the stock Frank unit/binary hashes matched.
8. Completed offline and independently reviewed PASS: the checker/unit
   validates the candidate directives on target systemd 247 and proves the
   update directory inaccessible in the exact service namespace without
   starting Frank.
9. Completed live PASS: the final three-file transient namespace probe
   passed all 19 checks and cleaned up exactly. No more probe work remains.
10. Completed offline and independently reviewed PASS: commit `29bf4e3`
    retains the bridge exception type/message and all four custom-unit
    journals.
11. Completed live/no-change result: the retry stopped in preflight because
    the monolithic runner rejected the installation its own prior cleanup
    preserved. Retire it for recovery rather than adding a two-state mode.
12. Completed read-only: neither retained boot journal contained the bridge
    failure because the target journal is volatile.
13. Completed diagnostic: the small bridge-only transaction installed the
    reason-preserving bridge, exposed missing `dataclasses`, and cleaned up.
    Commit `be40028` removed both unavailable imports; a subsequent target
    probe proved the remaining `enum` and `threading` imports.
14. Candidate ready; review and separately authorize
    `scripts/run_pod3_frank_installed_command14_once.sh`. After a fresh power
    cycle it verifies the installed hashes, updates only the core, starts the
    four reviewed units, requires fully inactive command-14 state, and proves
    Frank holds no `/dev/i2c-1` descriptor.
15. Build and validate the Frank control adapter: finite thermal leases,
    bounded prime, command 18, inactive confirmation, already-held reset
    handling, and independent reset fallback.
16. Build bidirectional MQTT: dedicated credentials/ACL, command
    subscriptions, state/availability publishing, and native discovery for
    two climate entities plus status and maintenance entities.

There is no need to learn the live Sensor firmware version, build a Frank
UART emulator, revive the custom Home Assistant integration, or reopen the
old telemetry-contract review chain.

## Unretained Inputs And Remaining Bounded Facts

Only these factual checks remain before the custom unit is finalized:

- read-only live confirmation of the known status-field semantics;
- measured Sensor readiness and confirmation that Frank does not hold
  `/dev/i2c-1`;
- negative-only or reset-protected attended confirmation of stop-prime
  command 18 before bridge prime;
- final temperature range and lease chosen by the owner; and
- stable broker address plus a dedicated MQTT account.

None requires another architecture review.

## Live Evidence Index

These 11 notes remain live because an active document relies on them. All
other notes are archived under `notes/archive/`.

- `notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`
- `notes/pod3-d1-bounded-prime-offline-review-20260730.md`
- `notes/pod3-forensics-findings-20260701.md`
- `notes/pod3-frank-local-control-core-review-20260730.md`
- `notes/pod3-frank-read-only-commission-runner-review-20260731.md`
- `notes/pod3-frank-runtime-service-review-20260731.md`
- `notes/pod3-frank-systemd247-namespace-probe-first-run-failure-20260731.md`
- `notes/pod3-frank-systemd247-namespace-probe-review-20260731.md`
- `notes/pod3-frank-target-topology-read-only-result-20260731.md`
- `notes/pod3-prime-reset-fallback-offline-review-20260730.md`
- `notes/pod3-r0w-idle-reset-hold-result-20260728.md`
