# Pod 3 Frank systemd-247 Namespace Probe — Review Packet

Date: 2026-07-31

Status: final target probe `PASS`; namespace gate closed; no installation
or Frank-start authority

Live authority: none

Installation/start authority: none

The unchanged reviewed candidate subsequently passed all 19 target checks,
reported `FNSP_LAST_STAGE=complete` and exact cleanup `pass`. The full
result is retained in
`notes/pod3-frank-systemd247-namespace-probe-first-run-failure-20260731.md`.

## Purpose

Close one gate only: prove the reviewed Frank namespace directives on the
target's exact systemd 247 build without installing the production units or
starting Frank.

This is not Frank commissioning. The probe starts one temporary Python
oneshot whose code never opens UART, I2C, GPIO, or a block device and never
issues an actuator command. It inspects mount, capability, and devices-
cgroup metadata. All staged files and output are below `/run` and disappear
on reboot.

The owner later authorized the attended transaction and powered the Pod on.
Only its read-only preflight ran: p3 was unmounted, Frank and Capybara were
masked/inactive with zero matching processes, all retained hashes matched,
and every staging path was absent. Execution stopped before the first target
write because the reviewed packet had not yet contained a fixed upload/run
executor. No staging path was created and no service-manager mutation ran.
The owner subsequently confirmed the Pod powered off.

## Candidate Artifacts

| Artifact | Role |
|---|---|
| `scripts/run_pod3_frank_namespace_probe_once.py` | One fixed host invocation that pins, archives, uploads, runs, and checks the transaction |
| `scripts/pod3_frank_namespace_transaction.sh` | Hash-pinned remote transaction with exact preflight and cleanup |
| `scripts/check_pod3_frank_namespace_once.py` | Read-only checker executed inside the transient namespace |
| `systemd/eight-local-frank-namespace-probe.service` | Installation-disabled temporary oneshot carrying the load-bearing Frank restrictions |
| `tests/test_pod3_frank_namespace_probe.py` | Host safety, parser, cgroup, seccomp, and unit-boundary tests |
| `tests/test_run_pod3_frank_namespace_probe_once.py` | Host upload ownership, pin, archive, SSH, evidence, and cleanup tests |
| `tests/verify_pod3_frank_systemd.sh` | Disposable-root syntax/graph verification, extended to include the probe |

`MANIFEST.sha256` is the hash authority after this packet is finalized.

## Exact Probe Boundary

The transient unit mirrors these production Frank settings byte-for-byte:

```text
WorkingDirectory=/persistent
Environment=DAC_SOCKET=/run/eight-local/dac.sock
NoNewPrivileges=yes
CapabilityBoundingSet=~CAP_SYS_ADMIN
PrivateTmp=yes
ProtectHome=yes
ProtectSystem=strict
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
LockPersonality=yes
RestrictAddressFamilies=AF_UNIX
DevicePolicy=closed
DeviceAllow=/dev/ttymxc0 rw
DeviceAllow=/dev/ttymxc2 rw
BindPaths=/run/eight-local/persistent:/persistent
BindReadOnlyPaths=/run/eight-local/persistent/deviceinfo:/deviceinfo
InaccessiblePaths=/opt/eight/lib/subsystem_updates
ReadWritePaths=/persistent
```

It also repeats Frank's four negative firmware-bundle prechecks.

The production service's `/etc/eight-local` inaccessibility rule is not part
of this pre-provisioning probe because the protected target tree is not
provisioned by this gate. The later commissioning candidate broadens the
original private-subdirectory rule to the whole parent so it also hides
`owner-access-state`. Its runtime check belongs to that separately reviewed
provisioning/commissioning transaction.

The probe also adds:

```text
ReadWritePaths=/run/eight-local-namespace-probe
```

This probe-only exception makes systemd's fixed stdout/stderr capture
independent of whether `StandardOutput=file:` is opened before or after the
private mount namespace is applied. It is restricted to the temporary probe
tree and does not weaken or alter the production Frank namespace.

The transient unit adds no dependency on the runtime, bridge, hardware, or
Frank units. It has no `[Install]`, restart, `ExecStop`, Frank executable,
I2C allowance, or production enable marker. Its sole marker exists below
the temporary probe directory in `/run`.

## Synthetic Inputs

The later authorized runner prepares only non-sensitive, temporary inputs:

- fixed 40-byte and 23-byte placeholder files with the production `0400`
  metadata; their contents are not the Pod identities;
- the already reviewed fixed 36-byte `capybara.run_info`;
- a closed/stale AF_UNIX socket node at the production runtime path, used
  only to prove socket-path visibility; and
- the reviewed checker, unit, and one temporary authorization marker.

The real identity contents are neither needed nor read. The checker uses
`lstat` only for the two placeholders and opens only the non-sensitive
run-info file.

## Read-Only Acceptance Checks

The checker fails closed unless all of these hold:

1. it runs as root on the reviewed AArch64 target;
2. p3 is unmounted and `/dev/mmcblk2p1` remains the active root;
3. `/persistent` is the exact volatile bind source and is read-write;
4. `/deviceinfo` is the exact deviceinfo source and is read-only;
5. `/persistent/deviceinfo` is the same source but remains read-write,
   preserving the already documented mount-specific distinction;
6. `DAC_SOCKET`, socket type, identity-placeholder metadata, and exact
   run-info bytes are correct;
7. accepted `machine.json` remains visible with SHA-256
   `e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470`;
8. all four known MCU bundle paths are absent and the update directory is
   either empty or access-denied inside the namespace;
9. `CAP_SYS_ADMIN` is absent from effective and bounding sets;
10. `NoNewPrivileges` is active;
11. the current devices-cgroup rules grant read/write to `/dev/ttymxc0`
    and `/dev/ttymxc2` but no read or write to `/dev/i2c-1`;
12. the checker has no UART or I2C file descriptor open;
13. systemd is exactly 247 and reports `-SECCOMP`; and
14. one AF_INET stream socket can be created and immediately closed without
    bind, connect, listen, send, or receive.

Item 14 is deliberately a positive observation. It proves that
`RestrictAddressFamilies=AF_UNIX` is inert on this build. The result records
`FNSP_NETWORK_ISOLATION_CREDIT=external-firewalla-only`; it never treats
socket creation as a network-isolation pass.

The checker performs no filesystem write. During an eventual authorized
run, systemd writes its fixed stdout/stderr to the temporary `/run` staging
directory.

## Integrated Target Transaction Candidate

The earlier owner authorization reached only the read-only preflight and is
not carried forward to this revised executor. After focused delta review and
fresh owner authorization, one fixed attended SSH invocation will:

1. require owner confirmation that the permanent MAC still maps to the
   intended Firewalla group and DHCP reservation and that WAN/vendor flows
   remain blocked;
2. recheck p3 unmounted, the stock services masked/inactive, no Frank or
   Capybara process, and all fixed staging paths absent;
3. build an in-memory archive containing exactly three reviewed artifacts,
   create a root-owned `0700` staging tree below `/run`, extract the archive,
   and verify every artifact before running it;
4. keep upload and execution under one SSH/bootstrap cleanup trap, so a
   partial upload has no unowned interval;
5. stage the synthetic inputs, checker, and probe unit;
6. place only the probe unit in `/run/systemd/system`, run
   `systemctl daemon-reload`, and start that one oneshot;
7. capture its fixed result and service result without reading journal
   history or identity files;
8. verify every acceptance field exactly and prove zero Frank/Capybara
    processes both before and after the probe; and
9. remove only the known temporary files, reset the temporary unit state,
   reload systemd, and leave both staging trees absent.

No production unit is uploaded at all. No production file is copied to
`/etc` or `/opt`, no production enable marker is created, and no production
unit or Frank process is started.

If the transaction encounters an unexpected pre-existing staging path or
entry, partial upload, hash mismatch, unexpected process, failed cleanup,
namespace mismatch, or checker failure, it stops. Frank remains stopped.
Cleanup uses only exact `unlink` and `rmdir`; an unexpected entry prevents
widening deletion and requires a Pod power cycle. All staged state is below
`/run`.

The bootstrap trap is deliberately armed before the absent-stage check. If
the fixed stage path unexpectedly pre-exists, execution aborts but cleanup
may remove only the three fixed artifact names and their now-empty fixed
directories. It cannot remove any other entry or widen deletion; an
unexpected leftover instead makes `rmdir` fail and requires a power cycle.

## Host Evidence

The 12 focused probe tests and 13 integrated-runner tests currently pass.
The complete host suite is 544/544. Together they prove:

- Python-3.9 parsing;
- absence of file-write, mount, ioctl, UART/I2C-open, socket-connect, and
  service-control APIs;
- exact production/probe directive correspondence;
- transient marker gating and absence of Frank/I2C surfaces;
- capability, devices-cgroup, target-version, and `-SECCOMP` gates;
- unconnected AF_INET create-and-close behavior;
- fixed identity-free success output; and
- argument rejection before platform access.

The runner tests additionally prove:

- all three source files are direct and content-pinned without depending on
  checkout `umask`, while the archive assigns their exact target modes;
- the archive contains no symlink, directory, or extra member;
- one SSH command owns upload and execution;
- its bootstrap trap is armed before extraction and verifies hashes before
  invoking the remote transaction;
- invalid CLI input performs no platform access;
- success requires transaction, probe, and cleanup evidence; and
- timeout or incomplete evidence fails closed.

The offline host—not the target—continues to run `systemd-analyze verify`
for the four production units plus the probe against the retained Pod unit
graph. Its only message is the already known unrelated retained
`swupdate.socket` warning.

## Review Disposition

Focused independent review returned `PASS` for the checker, unit, and
transaction design. The reviewer proposed the single `ReadWritePaths=`
addition above; that exact hardening was applied.

The first executor review then confirmed the temporary remote script's
non-actuating and cleanup properties but found that upload and execution
were still separate, leaving an unowned partial-upload interval and an
unmanifested executor. The integrated candidate closes that finding with
one manifest-covered host wrapper, a separately hash-pinned remote
transaction, exact clean-stage checks, pre/post process checks, and
missing-dependency rejection.

Focused delta re-review returned `PASS`. It independently matched the host
runner and remote executor hashes, passed all 20 focused tests, verified
MANIFEST 301/301, and confirmed all eight integrated-executor gates below.
The two-layer cleanup, exact inventory, pre/post process checks, one-unit
start surface, output bounds, and unique evidence markers are accepted.
This PASS grants no target execution, installation, or Frank-startup
authority.

Later target attempts exposed only probe-scaffolding defects: discarded
nonzero output, an unavailable target `systemd-analyze`, and a host-root
rendering assertion made from inside the transformed namespace. Each defect
was removed or localized without adding target authority. The final
three-file probe then passed all 19 checks on target systemd 247 and cleaned
up exactly. Frank, Capybara, hardware initialization, production services,
UART, I2C, and actuators did not run. The namespace gate is closed.

The complete attempt history and final PASS are retained in
`notes/pod3-frank-systemd247-namespace-probe-first-run-failure-20260731.md`.
No probe review or retry gate remains live.
