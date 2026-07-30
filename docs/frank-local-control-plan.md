# Frank Local-Control Plan

## Status

This is the current technical design as of 2026-07-30. It is subordinate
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

Direct Frozen UART remains the shortest path for the immediate attended
refill/flush prime. The independent-reset candidate passed focused review on
2026-07-30 and now awaits separate owner authorization. Direct UART is a
recovery and commissioning tool, not the permanent multi-owner design.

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

## Finding 1: Frank Connects To An Environment-Controlled Socket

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
WorkingDirectory=/persistent
Environment=DAC_SOCKET=/persistent/deviceinfo/dac.sock
```

Therefore:

- Frank can connect to `/run/eight-local/dac.sock`;
- the owner bridge must create the parent, remove only a verified stale
  socket, and bind/listen before Frank starts;
- `RuntimeDirectory=eight-local` is supported by the target's systemd 247.6;
- the stock unit must not be reused unchanged because it explicitly pulls
  in persistent storage and uses `/persistent`; and
- the custom unit must not depend on `persistent-manager.service`.

## Finding 2: Frank Still Has Direct Persistent-State Dependencies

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
mount namespace then presents the volatile tree at `/persistent`. It also
presents the same `deviceinfo` directory at `/deviceinfo` unless the target's
existing `/deviceinfo` symlink already resolves through the private
`/persistent` view.

The retained working artifacts do not contain the target's identity files,
their metadata/hashes, or a prior `/deviceinfo` topology capture. That
absence was explicitly checked; no values should be reconstructed or
synthesized.

Acquire them later through one bounded gate:

1. first inspect the protected stock eMMC/cage backup offline, without
   printing file contents;
2. if the exact files are present, record only owner, mode, size, and
   SHA-256, then copy them to the root-only source outside Git; and
3. if the backup does not contain them, stop and design a separately
   authorized read-only target acquisition rather than improvising a p3
   mount.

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
`/deviceinfo` decides whether the second bind mount is needed. It does not
change the architecture.

## Finding 3: Firmware Updates Are Equality-Gated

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

### Required Write Barrier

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
4. no `CAP_SYS_ADMIN` capability remains.

This is simpler and stronger than a UART proxy. No proxy is selected.

## Finding 4: Frank Needs Capybara's File, Not Its Process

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

## Finding 5: Do Not Run Capybara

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

## Finding 6: The Minimal Frank Protocol Is Already Known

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
| `scripts/pod3_frank_local_control.py` | `aa0bf275a9ed64015fafadcde108f331e3fdc55d40bae4dd6f7d49c103839194` |
| `tests/test_pod3_frank_local_control.py` | `9c9575612840993c309cd7bb2d7bbf0fc6275757e0f65ea394fa5452880367d3` |

It originated in branch `agent/frank-local-bridge-core-2026-07-30`; the
three reviewed artifacts are now preserved in this repository working tree.
Its 23 focused tests pass. It is not a deployable service: it has no
listener, startup adapter, MQTT layer, service isolation, or I2C reset
fallback, and its prime failure path is still socket-only. The accompanying
review evidence is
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

The reset path must be available to both the direct refill helper and the
permanent bridge. The smart plug remains the final physical fallback.
The working-tree direct helper candidate passed focused review on
2026-07-30; the permanent bridge still lacks the reset path. The review did
not grant live authority.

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

1. Completed 2026-07-30: focused independent review passed for the
   direct-prime P0_0 reset fallback, host fault tests, at-most 120-second
   invocations, matching helper pin, and active
   `RESET_FALLBACK_PRIME_HELPER_SHA256` interlock.
2. Next: after explicit owner authorization, perform one attended
   refill/flush prime using bounded intervals and confirmed stop.
3. Acquire the two identity files from the protected backup and record a
   read-only `/deviceinfo` topology preflight; do not expose their contents.
4. Build the owner initializer, volatile persistent tree, and exact
   `run_info` generator offline.
5. Extend the preserved protocol core with the small AF_UNIX listener; it
   must bind before Frank starts.
6. Build a new Frank-local unit using the private persistent view; do not
   edit or enable the stock unit.
7. Prove the update directory is inaccessible in the exact service
   namespace and validate the unit against systemd 247.
8. Start the listener, then Frank, under attended commissioning with p3
   unmounted and Capybara/DAC/vendor thermal services stopped.
9. First validate the socket direction and command-14 state read-only.
10. Add MQTT state and native discovery.
11. Validate prime/cancel and independent reset through the bridge.
12. Enable constrained temperature control only after its lease/off/reset
    behavior passes.

There is no need to learn the live Sensor firmware version, build a Frank
UART emulator, revive the custom Home Assistant integration, or reopen the
old telemetry-contract review chain.

## Unretained Inputs And Remaining Bounded Facts

Only these factual checks remain before the custom unit is finalized:

- raw `/deviceinfo` `lstat`/`readlink`/`findmnt` topology while p3 is
  unmounted; no prior capture was retained;
- exact target `device-id` and `device-label`, preferably acquired from the
  protected backup with only metadata/hashes recorded; no working-artifact
  copies or hashes were retained;
- read-only live confirmation of the known status-field semantics;
- negative-only or reset-protected attended confirmation of stop-prime
  command 18 before bridge prime;
- final temperature range and lease chosen by the owner; and
- stable broker address plus a dedicated MQTT account.

None requires another architecture review.
