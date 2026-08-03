# Frank Local-Control Plan

> **Status: historical design record.** This document captures the design,
> evidence, and reasoning as of its date. Release 1 is now deployed and in
> routine use; any statement here about what is or is not deployed, or about
> the next step, is superseded. Current state is in `START_HERE.md` and
> procedure is in `docs/operations-runbook.md`.

## Status

This is the current technical design as of 2026-07-31 after reconciliation of
the independent command-14 review and the gate-1 reproducibility PASS. It is
subordinate only to `START_HERE.md`.

The conclusions below were checked against retained artifacts and the pinned
public upstream sources. No Pod, Home Assistant, broker, service, UART, I2C,
backup filesystem, or local network policy was contacted or changed during
this sweep. This reconciliation changed documentation only.

## Review Disposition

The Frank-hybrid architecture and gate-1 passive-capture repair passed
independent first-principles review. The new command-14 runner did not. It
must not be staged or executed until an offline hardening change and its
executable failure-path tests receive a new independent review.

Verified repository facts at the `c2a250d` baseline:

- `main`, `origin/main`, and HEAD matched with a clean tree before this
  documentation update;
- `MANIFEST.sha256` covered 308 entries;
- the repository discovered 567 named tests and one run passed, but later
  repetition proved that result was not reproducible;
- only 74 named tests cover the active Frank path;
- the nine runner tests are static source assertions; and
- the then-current `tests/verify_pod3_frank_systemd.sh` exited zero with
  `SKIP` while its temporary fixture was absent. A skip is not a pass.

The intermittent failure is
`PassiveCaptureTests.test_outer_path_opens_captures_closes_and_reports_fixed_metadata`.
Independent repetition observed it in 14 of 100 focused-module runs and two
of nine full-suite runs; a separate check reproduced it immediately and once
in 30 further focused runs. The received `\r\n` became `\n\n`, consistent
with inherited `ICRNL` processing. Both passive termios capture tools open the
tty before applying raw settings, do work during that interval, use
`TCSANOW`, and omit an input flush. Bytes queued in that window can therefore
be transformed before the capture and its SHA-256 boundary.

Independent PTY reproduction also proved that inherited `ECHO` can transmit
those received bytes from the kernel even though the descriptor is
`O_RDONLY` and the source contains no write primitive. A later input flush
cannot retract that output. This is a source capability defect, not evidence
that a historical run transmitted: the bracketed A-0 capture recorded
`tx:+0`, which proves zero transmission in that run. Its sparse average input
and the single clean run do not disprove the window.

Gate 1 changed both tools to verify the opened
descriptor, set raw mode, immediately call `tcflush(..., TCIFLUSH)`, and begin
timing and hashing only after the flush, all before the expensive post-open
`/proc` ownership scan. That order deliberately accepts that a process racing
the already-passed pre-open owner gate is detected after the short raw-setting
operation; retaining the slow scan first leaves the tty in an inherited
echoing line discipline for the scan's full duration. Restoration remains
mandatory if the post-open scan detects a race.

The trade includes input as well as termios. `TCIFLUSH` can irreversibly
discard unread bytes from a racing owner's shared tty queue before the first
post-raw ownership callback detects that owner. Exact termios restoration
cannot restore those bytes. Such concurrent ownership already violates the
sole-owner architecture; the accepted narrow data-loss race removes the much
longer interval in which the inherited line discipline can echo to Frozen.

Metadata must disclose the post-raw flush without claiming a discarded-byte
count and must distinguish absence of a userspace write primitive from a
physically receive-only path. Deterministic tests must prove the post-open
scan observes raw mode with `ECHO` disabled, preload CRLF-bearing input,
exclude it at the flush boundary, synchronize exact post-flush CRLF input
without echo, prove clock ordering, and exercise restoration on flush
failure. They must also replace all six former `time.sleep(0.05)` writer
synchronizers in the two focused modules with test-controlled post-flush
synchronization. The A-0 outer payload must remain CR-bearing so it cannot
become blind to canonical translation.

The A-0 acceptance checker uses an exact metadata key set and must enforce the
new flush field. No B-0 external checker was retained; focused outer-path
metadata enforcement is accepted only because the tool has no live reuse
authority. A future bracket's `rx_delta - A0_BYTES` is ambiguous after a
flush: it can include bytes outside the helper interval and flushed input, so
it is neither a fault by itself nor a defensible discarded-byte count.
The accepted gate passed 50 consecutive combined focused-module runs and five
consecutive 577-test full-suite runs. Independent review repeated those
checks, including a loaded 50-run pass, and proved the new deterministic
tests fail against the old production scripts. The repeated runs are
stability evidence; those discriminating boundary tests establish the repair.

The review confirmed the previously identified marker, signal, journal,
atomic-install, stock-hash, staging-chain, and descriptor-identity issues. It
also found three blocking gaps:

1. the `/proc/$pid/fd/*` glob produces a zero count if the process or
   directory is absent, so the I2C ownership proof can pass vacuously;
2. failure evidence is printed before cleanup, so blocked output can prevent
   service stop and marker removal; and
3. the command-14 loop suppresses protocol and transport reasons, making a
   live failure needlessly opaque.

The review also correctly identified missing status freshness/sequence,
success teardown, service-restart safety for future actuation, and executable
runner tests. It correctly refined three severities: the units have no
`[Install]` section, so a leftover marker cannot autostart them; the
post-install hash makes a truncated core detectable and retry-repairable; and
`active` represents real readiness for the two `Type=notify` services.

One telemetry conclusion from the review is rejected. Current ninesleep commit
`f0348cfd02669da0dd8bf871f67879ce61f1b6f0` binds a plain TCP listener on
port 1337, implements Frank's session/batch acknowledgements, and parses
`frzTemp` and `bedTemp`. Its README says to block
`raw-api-upload.8slp.net`; it does not establish that a local sink requires
HTTPS interception. A raw sink remains unselected because it handles
identity-bearing biometric data and its behavior with this exact Frank build
has not been proven. The external J10 receive-only path remains a separate
candidate.

One live-environment statement from the review is also rejected. During the
2026-07-31 sweep, `POD3BACKUP` was present and unmounted as `/dev/sdb1`, while
sysfs reported both the disk and partition writable. The earlier reviewer had
mistaken a historical custody note for a persistent property. A device name
and kernel read-only setting can change on replug, so both must be resolved
and checked again at time of use. That sweep did not mount the drive or
change either setting.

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
                              | private local IPC
                              v
                 unprivileged MQTT adapter
                              |
                              v
             Mosquitto <-> Home Assistant discovery
```

Release 1 includes left/right level-derived effective-temperature control,
confirmed state, availability, and renewable finite leases no longer than 900
seconds. It does not claim measured side temperature. Prime remains a
separately gated maintenance action and is not required to ship the initial
climate entities.

The direct-UART prime stack is retired after it lost application framing.
The retained helper has incomplete HDLC byte-stuffing handling and the same
pre-raw termios window now proven in the passive tools. Because the raw
failure stream was not retained, neither defect can be established as the
cause. Do not “fix” or revive that actuation path. Direct Frozen UART remains
only a bounded bootloader/application recovery tool when Frank cannot yet own
the MCU; it is not a refill or permanent actuation path. A future physically
receive-only external J10 tap is not UART ownership and remains eligible for
release-2 measured display telemetry.

## Manual-Termios Path Quarantine

A repository sweep found the same open-before-raw exposure in six additional
paths:

- `scripts/ping_pod3_frozen_mode_once.py` — retained bounded recovery helper;
- `scripts/jump_pod3_frozen_to_firmware_once.py` — retained bounded recovery
  helper;
- `scripts/disable_pod3_thermal_both_once.py` — historical direct-UART
  disable helper;
- `scripts/query_pod3_frozen_temperatures_once.py` — historical direct-UART
  query helper;
- `scripts/prime_pod3_frozen_bounded_once.py` — retired direct-UART prime
  helper; and
- `scripts/pod3_telemetry_platform.py` — source-disabled platform for the
  superseded direct-UART telemetry design, not part of the active Frank path.

They are outside gate 1 and must not be executed or integrated into the
active Frank architecture until each selected path receives its own repair
and review. Gate 1 must not modify the retired prime helper. The executable
repository policy in `tests/test_direct_uart_termios_quarantine.py` pins the
five direct helpers' source-level live refusals, the telemetry runtime's
disabled deployment/identity gates, exclusion of all six from active Frank
artifacts, and this canonical inventory. This is repository enforcement of
the selected architecture, not containment against a root user deliberately
invoking retained source. Its dynamic discovery currently relies on the
repository convention `import termios` plus the literal
`termios.tcsetattr(`; no alternate or aliased `tcsetattr` import exists, but
introducing one would require extending the policy test.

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
The six candidate unit files have no `[Install]` section, and every explicit
dependency edge stays inside their closed `eight-local-frank-*` subgraph. A
checked-in non-Pod fixture pins the 66 generic target files and aliases from
Debian's systemd 247 package. Host `systemd-analyze verify` passes against
that graph, and the verifier returns status 2 rather than `SKIP` when its
fixture is absent. This is useful syntax/order lint, not a substitute for the
already-completed target-systemd namespace proof. It cannot detect a
Pod-specific unit-name collision or an external live enablement link; those
facts belong in a read-only commissioning preflight. The Debian package is
not committed, so its SHA-256 is a provenance claim rather than a test-time
re-download verification; `MANIFEST.sha256` pins the reviewed extracted
target content.

The preceding command-14-only failure posture was intentionally
conservative, but unsuitable for actuation:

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

Change B makes the bridge and Frank a mutually bound restart pair. Both use
`Restart=on-failure`, a five-second delay, and an explicit three-starts-per-
60-seconds limit. A crash of either deactivates its peer; restarting either
pulls the pair back together; and repeated failure ends in a visible failed
state rather than an indefinite loop. The checked-in systemd-247 verifier
uses the pinned generic target fixture and accepts this graph without an
ordering cycle; it does not execute the Pod's systemd binary. Target failure
transitions therefore require a later attended non-actuating lifecycle test.

Change B also adds `eight-local-frank-estop.service`. It is a separately
marker-gated root-only oneshot with no bridge, Frank, runtime, MQTT, or UART
dependency. It invokes the strict fixed `06fc` PCAL reset-hold helper
directly, suppresses raw snapshot bytes, has no restart or release action,
and remains active only after the helper confirms exact `fc7ffc75`. Any
failure or ambiguous write requires upstream smart-plug power removal; it
does not authorize a retry. The future control watchdog must dispatch this
unit after an unconfirmed normal stop. Merely defining the unit does not
create its marker or authorize execution.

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
- the retained command map records command `18` as stop-prime, but current
  Free Sleep leaves that constant commented out and does not exercise it.
  Confirm it with a negative-only or reset-protected attended check before
  relying on it.

Command `14` returns these required fields:

```text
tgHeatLevelR  tgHeatLevelL
heatTimeL     heatLevelL
heatTimeR     heatLevelR
sensorLabel   waterLevel
priming       settings
```

`heatLevelL/R` are current/effective control levels, `tgHeatLevelL/R` are
target control levels, `heatTimeL/R` are remaining finite durations, and
`priming` reports prime state. **No command-14 field is an independently
measured water, mattress, or side temperature.** Current Free Sleep commit
`dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1` calculates its displayed
`currentTemperatureF` directly from `heatLevelL/R`; that is a level
conversion, not sensor evidence. The conversion is linear from `-100` to
`100`, corresponding to 55–110 °F around 82.5 °F at level zero.
`waterLevel` is a health input. `sensorLabel` is identity-bearing and must be
validated but not published.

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

The installed target status document still lacks a sequence and generation
time, and its service converts `FrankProtocolError` and
`FrankTransportError` into the same silent unavailable document. The current
offline candidate adds:

- log a bounded exception class and identity-free reason without payload
  values;
- publish a monotonically increasing sequence and same-boot monotonic
  generation time; and
- let the runner reject a stale status and recheck unit readiness and Frank's
  exact main PID around the descriptor scan.

## Command-14 Commissioning Acceptance

The current
`scripts/run_pod3_frank_installed_command14_once.sh` and its host-side staging
owner `scripts/run_pod3_frank_installed_command14_once.py` passed independent
offline review and were executed once under separate live authority. That
authority is consumed. The reviewed acceptance requirements were:

1. perform service stop and marker removal before any potentially blocking
   evidence output, with external time bounds;
2. arm cleanup before creating the marker and use explicit nonzero signal
   outcomes;
3. stage the core in the destination filesystem, verify it, atomically rename
   it, and verify the installed result;
4. pin the exact stock Frank binary, accepted `machine.json`, stock
   `frank.service`, all installed custom artifacts, the candidate core, and
   the transaction/staging chain;
5. require the exact Frank main PID and `/proc/$pid/fd` directory to exist,
   observe at least one descriptor, compare character-device identities
   rather than link text, and recheck PID/readiness after the scan;
6. require the expected `ActiveState` and `SubState` for all four units and a
   fresh sequenced fully inactive status;
7. retain raw journals only as bounded root-only evidence and emit only
   allowlisted/redacted terminal output;
8. use target-correct `findmnt` field comparisons rather than padded combined
   output;
9. cleanly stop all four units, remove the marker, and verify stopped state
   after both success and failure; and
10. require power-off after the observation because software teardown does
    not restore the PCAL hardware state.

The replacement executable harness covers normal success, staged tamper,
every transaction stage, all three handled signals, a missing or dead Frank
process, empty/unreadable descriptor state, stale/unsequenced/mis-mode status,
core-copy failure, blocked/bounded evidence commands, cleanup failure,
historical/new installed-state retry, and successful teardown. Independent
review proved these tests discriminate rather than merely pass. The
generic systemd graph check reports `PASS`; it must remain fail-closed rather
than ever treating a missing fixture as `SKIP`.

No backup-derived stock root is needed for offline graph lint. The pinned
generic systemd-247 target fixture contains no Pod material and is safe to
commit with its provenance and license. Keep the backup untouched. Before the
first transaction, the live `eight-local-frank-*` unit files were listed
read-only and the Pod-specific collision and external enablement checks
passed.

The first transaction's protected raw journal must initially be handled only
by a separately reviewed fixed-output classifier. It must not be pasted into
an AI, printed to an ordinary terminal, or committed.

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
2. first command-14-only commissioning must prove Frank holds no
   `/dev/i2c-1`
   descriptor; and
3. the bridge must read PCAL before fallback and treat exact
   `fc7ffc75` as already-confirmed reset hold rather than a failed second
   assertion.

The smart plug remains the final physical fallback. Review did not grant
live authority.

The existing hold helper deliberately accepts only the exact initialized
preimage `fc7ffd75`. It may therefore refuse after partial initialization or
unexpected PCAL drift. Do not weaken that gate casually: the smart plug is the
emergency stop when the strict helper cannot prove its preconditions. A
separate e-stop unit may invoke the strict helper, confirm reset hold, and
escalate clearly, but a relaxed P0_0-only writer requires its own hardware
review.

The command-14-only unit lifecycle is not an actuator stop. Stopping the
bridge or Frank leaves the MCU running. Before command 13 is exposed, the
permanent bridge must send command 18, confirm inactive command-14 state, and
assert or confirm independent reset on any unconfirmed stop. A systemd stop
alone must never discharge that obligation.

Reviewed control-core Change A at `fa939bb` routes both
`set_side_level()` failure branches through
`stop_side()`, which sends duration zero and requires a fresh zero-remaining
status before recovery is called confirmed. It also reduces every
accepted thermal-duration boundary to 900 seconds. Change B passed
independent review at `58c0635`; its repository unit topology is not yet
installed, and target restart propagation remains an attended-test
requirement. The control path is not production-ready until the later
watchdog dispatch is reviewed and deployed. The current Block-1 candidate
uses arm-before-control state, a fixed 30-second MCU lease, a separate
40-second watchdog deadline, and the watchdog unit's systemd failure edge to
the independent e-stop. Only a fresh validated and command-14-confirmed set request extends
liveness; status polling and stop requests cannot. The client IPC remains
root-only until Block 2 receives its separate unprivileged identity boundary.
`run_bounded_prime()` still has no independent fallback.
Coordinate any future prime through the external watchdog and root I2C
e-stop; an in-process `try/finally` is not sufficient.

## Release 1: Local Climate Control

The owner selected the level-derived display option for the first release.
The initial surface is deliberately narrow:

- one privileged AF_UNIX Frank session/allowlist process with no MQTT socket;
- one separate unprivileged, identity-blind MQTT process connected over fixed
  local IPC;
- two native Home Assistant climate entities, left and right;
- `current_temperature` derived from `heatLevelL/R` using the documented
  level-to-degree conversion, explicitly labeled as an effective value rather
  than a measurement;
- a separate native effective-level sensor for each side;
- confirmed target, remaining-lease, fault, and availability state;
- fixed-range commands using leases no longer than 900 seconds, renewed only
  while the local control path remains healthy;
- a watchdog that positively cancels or invokes the separate strict I2C
  e-stop on an unconfirmed state; and
- retained Home Assistant MQTT discovery plus ordinary non-retained state.

Prime is a separately gated maintenance action. It may be added only after
command 18, inactive confirmation, the e-stop unit, and smart-plug escalation
pass an attended review. It is not required for the first climate entities.

The current enforcement point is
`scripts/pod3_frank_local_control.py`,
`MAX_CONTROL_LEASE_SECONDS = 900`, shared by encoded-request validation,
duration construction, and control-plan construction. The 900-second value is
the selected worst-case accepted command duration after controller loss.
Command 14 proves that Frozen reports a countdown; it does not yet prove
autonomous actuation expiry. The first attended actuation test must cease
renewal without sending stop, observe the countdown reach zero, and confirm
inactive state, with the independent I2C e-stop and smart plug ready for any
ambiguity.

Home Assistant already has an enabled MQTT integration, MQTT v5 broker
connection on port 1883, and default discovery prefix `homeassistant`.
The parked custom component has no config entry, device, or entity and
should remain inactive.

The Pod bridge should use a dedicated MQTT account. The only Home Assistant
facts still needed later are a stable broker address (DHCP reservation or
local DNS) and the dedicated credentials/ACL. They do not block the Pod-side
offline implementation.

For the implemented release-1 client, the address must be a stable canonical
RFC1918 IPv4 literal; local DNS is not accepted by the fixed deployment
validator. The exact broker ACL is
`docs/frank-mqtt-ha-acl-manifest-v1.json`: four read topics and twenty-three
write topics from the `eight-local-pod3` account's perspective, with no
wildcards. Its test derives the inventory and QoS/retain semantics from the
reviewed runtime so an ACL based only on discovery documents cannot omit the
additional published state topics.

The later read-only HA-side cutover preflight reported PASS and is recorded
without deployment identities or secret values in
`notes/pod3-ha-mosquitto-cutover-preflight-20260801.md`. The owner confirmed
the stable-address reservation and KeePass handoff. The future cutover
preserves the current client set, excludes an obsolete historical identity,
stores only a locally derived password hash with
`password_pre_hashed: true`, and validates ACLs by observed delivery and
non-delivery with independent clients. QoS and retain semantics remain
runtime requirements rather than ACL claims. No broker change or restart is
authorized by that preflight.

The owner subsequently authorized the single HA-side cutover. The fixed
firmware-host half of its delivery check is
`scripts/probe_ha_mqtt_acl_delivery_once.py`, with the identity-free
two-client handshake documented in
`notes/pod3-ha-mosquitto-acl-delivery-probe-20260801.md`. It publishes all
twenty-three allowed writes and four reversed-direction writes non-retained,
then requires four actual allowed-read deliveries, zero deliveries from the
twenty-three reversed-direction subscriptions, and a nonce-bound independent
observer attestation. Broker contact remains blocked until review and the
HA agent's explicit post-restart confirmation. This does not grant Pod
authority.

Privileged control/watchdog Block 1 passed independent review at `95d4bf4`.
The unprivileged MQTT/Home Assistant Block 2 passed independent review at
`14db575` and implements the above surface with eight retained discovery
documents, ordinary non-retained confirmed state, an exact four-topic
subscription, ten-second renewal of the privileged fixed 30-second lease,
latest-only debounce, cross-side renewal fairness, retained/QoS-1 duplicate
rejection, and stop/non-renewal on broker loss. Its control socket is
separate from the root-only watchdog/identity tree and is mode 0660 for only
root and the exact `eight-local-mqtt` account, with `SO_PEERCRED` enforced at
both ends.

An offline ephemeral-Mosquitto run then established that the subscription
must request MQTT 5 Retain As Published as well as QoS 1 and No Local.
Without it, a broker may clear RETAIN on the first live forwarding of a
retained command, making only the later replay recognizable as retained. The
narrow follow-up changes the subscription option from `0x05` to `0x0d` and
adds a reproducible real-broker integration runner. Independent review at
`376dae3` decoded the option bits, reproduced the focused and full suites,
confirmed the packet test discriminates against the old byte, and returned
PASS with no findings. It grants no deployment authority.

The adapter cannot choose a lease duration, access hardware, control a
service, start prime, or write watchdog state. `heat`/`cool` mode messages
alone do not actuate; a fresh non-retained effective-temperature command in
the current clean MQTT session is required. A recovered broker session starts
without renewal intent. The public node ID is fixed to generic `pod3_local`
and is not deployment input, preventing a Pod serial or label from entering
topics or discovery through configuration.

The combined commissioning candidate is intentionally one transaction, not
another chain of diagnostic boots. It first reruns the accepted read-only
command-14 boundary with the currently installed units. It then stops only
Frank and the bridge, preserving the already-proven runtime and hardware
oneshots so the cold-only initializer is not invoked twice. After atomic
replacement and marker transition it exercises the bounded restart pair and
three independent e-stop conditions without actuation. Only then does it
authenticate to the broker without publishing and send one fixed left-side
native `+1` control with a 30-second lease. Status-only polling must observe
a non-increasing countdown and fully inactive zero before the separate
40-second watchdog. MQTT is checked only after that probe; boot activation is
created last, and all services are stopped before fixed output. The complete
input contract and per-phase abort criteria are in
`notes/pod3-frank-control-commissioning-candidate-20260801.md`. The candidate
received independent PASS at `324d987` with no findings. It still requires a
merged disposition, protected broker inputs, and fresh owner authority; it
has not run.

## Release 2: Measured Display Temperature

Retained live evidence already proves that physical measurements exist
outside command 14. The A-0 passive application capture on this Pod recorded
18 autonomous CRC-valid opcode-`0x41` frames in about three minutes:

```text
left:      2581 .. 2581 centidegrees Celsius
right:     2556 .. 2562 centidegrees Celsius
heatsink:  2587 .. 2593 centidegrees Celsius
```

The capture used `/dev/ttymxc2` read-only at 38400 8N1, transmitted zero
bytes, and reported no failed temperature reads. This path cannot coexist as
a second SoC tty reader while Frank owns the UART. Its accepted frames remain
valid evidence, but the tool must not be reused until its pre-raw termios
window is fixed and deterministically tested.

The J10 sweep independently established terminal 5 / pad B1 as the
Frozen-to-Linux 38400-baud direction and terminal 9 / pad A4 as ground. Its
protected receive-only chain captured 6,405 bytes with 215/215 CRC-valid
frames and no invalid or trailing data. This makes an external no-TX tap a
strong candidate, but earlier captures did not test the electrical load of a
parallel receiver while Frank depended on the line. Any future procedure must
attach with power off, establish an untapped command-14 baseline first, and
prove Frank remains ready before capture. The J10 capture tool used pyserial,
not the affected direct-termios implementation. Current pyserial 3.5's POSIX
`Serial.open()` configures the tty and then resets its input buffer with
`tcflush(..., TCIFLUSH)`, independently corroborating the required sequence;
`capture_uart_rx.py` also records the pyserial version in its metadata. This
race therefore does not invalidate the retained J10 corpus.

A second candidate is a local sink for Frank's raw upload. Current ninesleep
source at commit `f0348cfd02669da0dd8bf871f67879ce61f1b6f0` implements a
plain TCP port-1337 server, returns session/batch acknowledgements, and parses
`frzTemp` and `bedTemp`. This refutes the claim that TLS interception is
necessarily required, but it does not prove the exact target Frank routing or
payload behavior. The stream contains device identity and biometric data, so
any experiment must be local-only, protected, minimally decoded, and
separately reviewed.

The candidates expose different measurements. `frzTemp` carries ambient,
heatsink, left, and right Frozen temperatures, matching the useful shape of
opcode `0x41`. `bedTemp` additionally carries MCU, ambient, hub-unit, and
per-side `cen`/`in`/`out` fields that the opcode-`0x41` J10 stream does not.
Telemetry selection must compare both safety and the desired measurement
surface rather than assuming the candidates are equivalent.

Release-2 order is:

1. inspect protected, bounded Frank commissioning evidence for usable
   temperature records without making them a command-14 acceptance gate;
2. compare a local raw sink with the external J10 tap after the Frank baseline
   is stable;
3. select one path through a separate review; and
4. replace only the MQTT publisher feeding `current_temperature`, preserving
   topic and entity identities. Review automations because the value's
   semantics change from level-derived to measured.

Opcode-`0x41` temperatures remain display-only until byte 7's exact safety
semantics are resolved. They must not drive a new closed-loop TEC controller.

## Implementation Order

The historical architecture, identity custody, hardware initializer, reset
helpers, AF_UNIX runtime, four installation-disabled units, exact namespace
probe, and Python compatibility diagnosis are complete. The active sequence
from this checkpoint is:

1. **Offline reproducibility repair — complete at reviewed `5c64c2a`:**
   deterministically test the two passive-capture termios boundaries and meet
   the repeated-run gate in `NEXT_PHYSICAL_STEPS.md`.
2. **Offline transaction hardening and executable tests — complete at
   reviewed `6b81c56`:** gates 2–5 and 8–10 have fail-closed runner behavior,
   non-vacuous process/descriptor proof, protected evidence, success teardown,
   and executable failure-path tests.
3. **Offline bridge diagnosability and freshness — complete at reviewed
   `6b81c56`:** gates 6–7 give a failed run a bounded
   identity-free reason and stale or wrong-process status cannot pass.
4. **Offline generic systemd-247 fixture and verifier — complete at reviewed
   `6d94bea`:** gates 11–12 use the checked-in non-Pod target fixture and a
   fail-closed real verifier `PASS`. Pod-specific collision/enablement
   inspection remains in the read-only live preflight; do not touch the
   backup for this check.
5. **Offline verification and review — complete at reviewed `6b81c56`:**
   gate 13 passed the focused, repeated, full, manifest, unit-graph,
   fault-injection, and independent-review checks.
6. **First authorized live command-14 observation — failed closed:** merged
   `b2ce1ae` reached `first-status`, proving all four units ready, but no fresh
   inactive status passed in 30 seconds. Stop, cleanup, evidence retention,
   and final owner power-off passed. No retry ran.
7. **Protected-evidence diagnosis — complete at reviewed `3df372f`:** the
   fixed-output classifier counts only six reviewed bridge tokens, permits
   `indeterminate`, and states that the volatile status shape was not
   retained. Only its validated output may cross a later separately
   authorized SSH boundary; raw evidence may not. The separately authorized
   run from merged `8a1e1a6` returned one protocol-invalid poll count, zero
   other recognized counts, and classification `protocol`; SSH and the
   classifier succeeded, no raw evidence crossed, no retry ran, and the owner
   powered the Pod off.
8. **Protocol rejection diagnosis — reviewed candidate with follow-up:**
   independent review returned PASS at `fffa3cc`. Eighteen fixed
   identity-independent parser rejection categories feed an exact volatile
   unavailable-status shape and one bounded same-run transaction result.
   Parser acceptance is unchanged, arbitrary reasons fail closed, transport
   remains retryable, and success requires diagnostic `none`. A narrow
   offline follow-up at `d6aa709` ties the shell reason literal to the core
   reason set and enforces Python 3.9 grammar plus deferred annotations for
   both target sources. Targeted mutation testing returned PASS. This
   reviewed result is not fresh command-14 authority. The broad protocol
   count does not justify accepting unknown fields or malformed values.
9. **Response-line-count compatibility and bounded extensions:** the separately
   authorized run from merged `45dd6ab` returned
   `protocol-response-line-count`, then stopped and cleaned up before the
   owner powered off. A deterministic two-response reproducer shows how one
   final line newline plus the two-newline separator can leave one LF ahead
   of the next frame. The candidate accepts exactly one leading framing LF;
   a second LF and all existing line-count, exact-key, value, range, and
   privacy violations still fail. Independent review passed and the fix was
   merged at `2e7ceea`, but its validation returned the same broad category.
   A four-way high-count/leading/trailing/interior diagnostic then received
   independent review PASS at `f740a25` with zero acceptance mismatches across
   337 differential payloads. The frame reader's first-blank-line boundary
   rules out the three empty-line categories for a returned live payload
   after the one-LF normalization, so another diagnostic boot is unnecessary:
   the repeated rejection crossed the sixteen-line ceiling. The current
   bounded-extension candidate accepts at most 64 lines inside the unchanged
   4-KiB frame bound, retains strict parsing of every required and known
   optional field, rejects malformed or duplicate keys, caps each discarded
   extension value at 512 bytes, and exposes no extension name or value.
   Independent review returned PASS at `09f601e`. The merged `99b2843`
   transaction then accepted one fresh inactive status, observed zero Frank
   `/dev/i2c-1` descriptors at the reviewed boundary, returned diagnostic
   `none`, completed teardown, and was followed by owner-confirmed power-off.
10. **Control and safety layer:** Change A positively confirms recovery stops
   and caps accepted leases at 900 seconds. Change B's strict I2C e-stop and
   bounded Frank/bridge topology passed independent review at `58c0635` but
   remain undeployed. Block 1 implements offline arm-before-control state,
   fixed 30-second renewal, an independent 40-second watchdog, and
   systemd-to-e-stop failure dispatch and passed independent review at
   `95d4bf4`. Keep the MQTT-facing process unprivileged.
11. **Initial climate release:** Block 2 and its Retain-As-Published repair
   implement the bidirectional MQTT surface with dedicated credentials/ACL
   and native discovery for two climate entities, level-derived effective
   values, native-level sensors, lease state, availability, and faults.
   The combined deployment and attended qualification transaction passed
   independent offline review at `324d987` and remains unmerged and
   undeployed.
12. **Prime gate:** validate command 18 in an attended reset-protected test
   before exposing bounded prime as a maintenance action.
13. **Measured display telemetry:** follow the release-2 decision sequence
   after the untapped Frank baseline is stable.

These numbers are sequence positions, not equal effort estimates. Item 6
consumed its one Pod/hardware-changing authority and item 7's one-use
classifier authority is also consumed. The later exact-diagnostic authority
is consumed as recorded in item 9, as is the later validation authority.
The final command-14 validation authority is also consumed, but it passed.
The combined item-10/11 deployment and qualification candidate passed
independent offline review. Preserving that disposition and resolving
protected broker inputs are the next offline phase. Items 10–13 grant no
standing live or actuator authority.

There is no need to learn the live Sensor firmware version, build a Frank
UART emulator, revive the custom Home Assistant integration, or reopen the
old telemetry-contract review chain.

The retired monolithic commissioning runner now contains only its argument
gate and fixed nonzero retirement result; its unreachable implementation was
removed after stale artifact pins demonstrated the maintenance hazard. The
other retired installer/diagnostic artifacts remain historical and must not
be invoked.

## Remaining Decision Gates

These choices are intentionally deferred to their stated stages and do not
make the immediate offline runner work ambiguous:

- negative-only or reset-protected attended confirmation of stop-prime
  command 18 before prime;
- an owner-approved initial level/degree command range before actuation; the
  900-second operational lease ceiling is already selected;
- stable broker address plus dedicated MQTT credentials and ACL;
- attended confirmation of the reviewed Frank/bridge recovery semantics on
  target systemd 247; and
- local raw sink versus external J10 tap for release-2 measurement.

Each live or actuator-affecting decision receives its own review and authority.

## Live Evidence Index

These 13 notes remain live because an active document relies on them. Other
notes are archived history unless another current document links to them.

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
- `notes/archive/pod3-a0-passive-application-capture-result-20260728.md`
- `notes/archive/j10-corrected-receive-sweep-results-20260725.md`

Upstream source pins used by the current conclusions:

- Free Sleep `dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1`:
  `server/src/8sleep/loadDeviceStatus.ts`
- ninesleep `f0348cfd02669da0dd8bf871f67879ce61f1b6f0`:
  `src/main.rs`
- OpenSleep `29ea3f8f51d208a02b5d2691720157c7ce96c292`:
  `src/frozen/command.rs`
