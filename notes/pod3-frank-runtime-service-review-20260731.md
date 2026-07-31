# Pod 3 Frank Runtime And Read-Only Service Review

## Status

`PASS` — focused independent review completed on 2026-07-31 for the
snapshot below.

The current three-unit isolation delta broadens
`InaccessiblePaths=/etc/eight-local/private` to
`InaccessiblePaths=/etc/eight-local`. That later delta is intentionally
reviewed separately in
`notes/pod3-frank-read-only-commission-runner-review-20260731.md`; this
historical `PASS` does not pre-approve it.

The first review returned `BLOCKED` solely because it found no retained
evidence for Frank's `Type=notify`. That absence claim was incorrect: the
hash-pinned stock unit and binary evidence below directly establish the
readiness contract. The unit remains unchanged; the test now pins it, and
the valid operational observations from that review are documented.

The re-review confirmed that challenge, verified the updated artifact
hashes, all 519 tests, and all 293 manifest entries, and returned `PASS`.
No live, installation, commit, push, or merge authority follows.

No Pod, backup device, Home Assistant, broker, UART, I2C, GPIO, service
manager, network endpoint, or live configuration was contacted. No file was
installed, no unit was enabled or started, and no enable marker was created.
This packet grants no live, installation, commit, push, or merge authority.

## Purpose

This is the smallest service assembly needed before first local-Frank
commissioning:

```text
private identity source
        |
        v
volatile /run tree ----> command-14-only bridge (binds/listens)
        |                                  ^
        v                                  |
isolated stock Frank (connects) -----------+
        |
        +--> /dev/ttymxc0 and /dev/ttymxc2 only
```

It does not implement MQTT, command 13, command 18, temperature commands,
duration commands, reset fallback orchestration, or Home Assistant
discovery. The first live session remains read-only.

## Reviewed Snapshot Artifacts

| Artifact | SHA-256 |
|---|---|
| `scripts/prepare_pod3_frank_runtime_once.py` | `c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff` |
| `scripts/run_pod3_frank_read_only_service.py` | `598b3e00a328b002062feda3c7fe154b06ee3a865af62bd7c3cec64002c1d5dc` |
| `systemd/eight-local-frank-runtime.service` | `1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228` |
| `systemd/eight-local-frank-bridge.service` | `ff0742f69fd5200e04ef4d72ed8cb2399f5efbeadf22d4c1b1a8607b9d73c2e8` |
| `systemd/eight-local-frank-hardware.service` | `9e6d41aaf627a9942d6821f630332459bef7cbe3e5a5bbd7079ffbe44097d8ee` |
| `systemd/eight-local-frank.service` | `9946c84b7a290af5f2425daadd0120b4f64866997ff7157305acf022e73de20a` |
| `tests/test_prepare_pod3_frank_runtime_once.py` | `20662fc010e8f009133b199c80c6062a06e16326311a9e880af6edbc0a45a870` |
| `tests/test_run_pod3_frank_read_only_service.py` | `9961f14e3acf960d2b8b85786ef95bb35bcbd3dfefe0ed22ed696719d4bdcdc9` |
| `tests/test_pod3_frank_systemd.py` | `508ffd26d7943c2d8969ebafe56c748e7d79bf3b5801e22466357c1d654ae8d0` |
| `tests/verify_pod3_frank_systemd.sh` | `b0566c41eb38e4946f2ac3adbda6b76ef6acdfc22d907d12b1250cebf8c2066b` |

`MANIFEST.sha256` is the repository-wide hash authority after this packet is
finalized.

## Fixed Runtime File Boundary

Production preparation accepts no arguments and reads only:

```text
/etc/eight-local/private/deviceinfo/device-id
/etc/eight-local/private/deviceinfo/device-label
```

The source chain must be direct, root-owned, and not group/world writable;
the last two source directories must be exactly `0700`. Both source files
must be direct root-owned `0600` regular files of the retained exact sizes:
40 and 23 bytes. Values are copied as opaque bytes. The helper never decodes,
prints, or emits a hash of either value.

The output is:

```text
/run/eight-local/persistent/deviceinfo/device-id
/run/eight-local/persistent/deviceinfo/device-label
/run/eight-local/persistent/deviceinfo/capybara.run_info
```

Directories are `0700`, files are `0400`, and each file is replaced through
a same-directory exclusive temporary file, `fsync`, and atomic rename.
Symlink/non-regular destinations and unexpected `deviceinfo` entries fail
closed and are not removed.

The exact run-info value is 36 bytes:

```text
ef bb bf + {"mode":"capybara","metaData":{}}
```

Its independently established SHA-256 is
`5bf79c816d536c6ca6abddab38c3341ccbb72ea8b6bf46a1ac5b8aec21db34f8`.

## Read-Only Bridge Boundary

The service constructs the already-reviewed `FrankUnixListener` before
notifying systemd readiness. It writes an unavailable status document first,
then sends:

```text
READY=1
STATUS=Waiting for local Frank command-14 status
```

The loop's only Frank operation is `manager.read_status()`, which emits exact
`14\n\n` through the reviewed privacy-filtering core. The volatile status
document contains only bounded numeric/boolean state and
`sensor_label_present`; it omits the raw label and `settings`.

Transport/protocol failure publishes only `{"available":false,"schema":1}`
and retries after five seconds. Status-file failure exits the bridge, and
Frank's `BindsTo=` relation stops Frank with it. The bridge may then restart
alone, but Frank stays down and status remains unavailable until an operator
explicitly restarts the reviewed Frank transaction. This is intentional for
attended command-14-only commissioning.

## Frank Readiness Contract — Directly Evidenced

Two independently retained copies of the exact stock `frank.service` are
byte-identical and hash to the already authenticated:

```text
72f297c5c4a0a6a22809bded714f3e650b6bc4ffabd02d3641621bae8ba7a367
```

The load-bearing stock lines are:

```ini
[Service]
SyslogIdentifier=frank
Type=notify
WorkingDirectory=/persistent
Environment=DAC_SOCKET=/persistent/deviceinfo/dac.sock
ExecStart=/opt/eight/bin/frankenfirmware
```

The exact retained binary
`0cc60d12bdf18d2b278952a505459f2af8aa88695f1093f11c27959b6f331b15`
independently corroborates that unit:

```text
DT_NEEDED             libsystemd.so.0
dynamic symbol        sd_notify@LIBSYSTEMD_209
AArch64 relocation    R_AARCH64_JUMP_SLOT ... sd_notify@LIBSYSTEMD_209
binary string         READY=1
```

The stock unit omits `NotifyAccess=`, which systemd implicitly sets to
`main` for `Type=notify`. The custom unit states `NotifyAccess=main`
explicitly and therefore preserves, rather than invents, the stock
readiness contract. `Type=exec` would be a regression.

## Unit Ordering And Isolation

All four units:

- have no `[Install]` section;
- require the absent-by-default
  `/etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY` marker; and
- contain no MQTT, IP-network, vendor persistent-manager, Capybara, or DAC
  dependency.

The intended start transaction is:

1. `eight-local-frank-runtime.service` creates `/run/eight-local` and copies
   the private files, then stays active;
2. `eight-local-frank-hardware.service` runs the already-reviewed fixed PCAL
   initializer once and stays active;
3. `eight-local-frank-bridge.service` starts after runtime preparation,
   binds/listens, and notifies readiness; and
4. `eight-local-frank.service` starts only after hardware and bridge
   readiness.

Only the runtime one-shot can read the protected identity source. The
bridge, hardware initializer, and Frank units make
all of `/etc/eight-local` inaccessible in the current candidate. The
reviewed snapshot used the narrower private-subdirectory boundary; the
separate commissioning-runner packet reviews the broadening.

The Frank unit:

- uses `DAC_SOCKET=/run/eight-local/dac.sock`;
- binds the volatile tree at `/persistent` and its `deviceinfo` at
  `/deviceinfo`;
- makes `/opt/eight/lib/subsystem_updates` inaccessible;
- checks that all four known Frozen/Sensor bundle paths are absent before
  `ExecStart`;
- removes `CAP_SYS_ADMIN`;
- uses `DevicePolicy=closed`;
- permits only `/dev/ttymxc0 rw` and `/dev/ttymxc2 rw`; and
- has no `/dev/i2c-1` allowance.

This is an accidental-update barrier, not containment of a hostile root
process: Frank retains capabilities other than `CAP_SYS_ADMIN`. Likewise,
`/persistent` is writable, so its volatile `deviceinfo` copy is not
protected from Frank merely by file mode while Frank retains
`CAP_DAC_OVERRIDE`. The protected source remains inaccessible and the
volatile copy is regenerated. The subsequent topology capture proved
`/deviceinfo` is a separate tmpfs mount target; its read-only bind does not
by itself make `/persistent/deviceinfo` read-only. The exact namespace gate
must record that property.

The PCAL initializer remains a separate oneshot with only
`/dev/i2c-1 rw`. This avoids granting I2C to the Frank process and preserves
the independent reset helper's exclusive-owner premise.

Three commissioning lifecycle rules are explicit:

1. never restart `eight-local-frank-runtime.service` alone while the bridge
   or Frank is live; stopping it removes `/run/eight-local`, so restart the
   complete reviewed transaction instead;
2. the target's later-captured `-SECCOMP` build makes
   `RestrictAddressFamilies=`, `LockPersonality=`, and
   `RestrictSUIDSGID=` inert there. They remain portability settings only;
   network isolation rests on the validated Firewalla permanent-MAC policy,
   not on an expected `EAFNOSUPPORT` symptom; and
3. bridge/Frank service stop is not an actuator stop. Before command 13 is
   added, command 18, inactive status confirmation, and independent reset
   fallback must be wired ahead of teardown.

## Offline Evidence

```text
volatile preparation tests:       7 pass
read-only service tests:           7 pass
unit-boundary tests:               7 pass
listener tests:                   10 pass
Frank protocol core tests:        23 pass
Frank PCAL control tests:         11 pass
focused total:                    65 pass
full Python discovery:           519 pass
Python 3.9 AST parse:               pass
shell syntax + ShellCheck:          pass
git diff --check:                   pass
```

Host `systemd-analyze verify` also passes for the four candidate units
against a disposable copy of the retained Pod 3 unit graph. The host uses
systemd 255; this does not claim target systemd 247 execution or namespace
proof. The verifier reports the retained unrelated `swupdate.socket` missing
a listen directive but returns PASS for the candidate graph.

## Focused Review Gate

Please return `PASS` or `BLOCKED` and check these exact points:

1. Does the preparer preserve identity privacy and refuse every
   symlink/replacement/metadata path that could redirect a read or write?
2. Are the source-size assumptions (40/23), run-info bytes/hash, destination
   modes, atomic replacement, and idempotent behavior exact?
3. Can the long-running bridge issue anything except command 14, retain a
   raw `sensorLabel`, or notify readiness before bind/listen and initial
   unavailable state exist?
4. Is the initial `Type=notify` block fully cleared by the exact retained
   stock-unit hash/content plus Frank's `libsystemd`/`sd_notify`/`READY=1`
   evidence, and does explicit `NotifyAccess=main` preserve stock semantics?
5. Are the four unit roles, `RemainAfterExit` lifetimes, documented
   bridge-up/Frank-down fault state, and prohibition on restarting the
   runtime one-shot alone correct across start, failure, restart, stop, and
   reboot?
6. Do `BindPaths`, `BindReadOnlyPaths`, `ProtectSystem=strict`,
   `InaccessiblePaths`, and the bundle prechecks jointly prevent any MCU
   payload open while retaining the required volatile writes and socket?
7. Does `CapabilityBoundingSet=~CAP_SYS_ADMIN` prevent Frank from undoing
   the namespace barrier on systemd 247, and does `DevicePolicy=closed`
   truly deny `/dev/i2c-1` while allowing only the two UARTs?
8. Is unconditional
   `/run/eight-local/persistent/deviceinfo:/deviceinfo` safe whether the
   target `/deviceinfo` is a directory or a symlink through `/persistent`,
   or must the pending raw topology capture choose/remove that line?
9. Could a partial PCAL initializer outcome or service dependency failure
   start Frank when it should remain stopped?
10. Do any active docs overstate review, installation, target validation,
    namespace proof, live authority, or MQTT/control readiness?

## Review Disposition

All packet gates passed. At review time, the unconditional `/deviceinfo`
bind remained correctly deferred to the raw target topology capture; it was
an input to finalization rather than a defect in this offline packet.

The subsequent target gate recomputed the authenticated stock-unit and
`frankenfirmware` hashes. Exact binary hash equality authenticates the
retained ELF bytes from which the `sd_notify` dynamic symbol and relocation
were extracted, so a second extraction on target is unnecessary.

## Post-Review Target Gate — 2026-07-31

A separately authorized read-only capture subsequently proved:

- p3 mount count `0`;
- `/deviceinfo` is a real independent tmpfs mount point, not a symlink;
- `/persistent/deviceinfo` is absent with p3 unmounted;
- the target runs systemd 247; and
- the stock unit and binary exactly match the authenticated hashes in this
  packet.

The second `/deviceinfo` bind is therefore required and remains unchanged.
Exact binary hash equality also authenticates the retained ELF bytes from
which the `sd_notify` symbol and relocation were extracted; another target
extraction would add no identity evidence. The sanitized capture is
`notes/pod3-frank-target-topology-read-only-result-20260731.md`.

This post-review result does not validate the exact service namespace,
install anything, or grant live authority.

## Explicitly Deferred

Even after PASS, these remain separate gates:

1. completed after review: raw target `lstat`, `readlink`, and `findmnt` for
   `/deviceinfo` while p3 was unmounted;
2. exact target systemd-247 syntax/namespace validation;
3. provisioning the private source and candidate files onto the Pod;
4. creating the enable marker or starting any unit;
5. first attended command-14-only commissioning;
6. measuring Sensor readiness and proving Frank has no `/dev/i2c-1`
   descriptor;
7. MQTT credentials, ACL, broker address, adapter, and HA discovery;
8. command 18, prime, reset fallback orchestration, and temperature control;
9. treating any systemd/Frank shutdown as an actuator stop; and
10. commit, push, merge, or deployment authority.
