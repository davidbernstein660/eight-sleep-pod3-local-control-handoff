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

The first later authorized target invocation returned nonzero after about
2.5 seconds. Cleanup and absence of Frank/Capybara/custom-unit activity were
proven by a separate read-only audit, but the host runner discarded bounded
stdout on nonzero exit and therefore lost the exact failed-gate evidence.
The host correction preserves and safely delimits both bounded streams.
Independent review passed that code but blocked a retry because the remote
transaction's silent `set -e` gates still could not be distinguished. The
current narrow candidate additionally reports the last entered fixed stage
from cleanup. Independent review returned `PASS` for that complete
diagnostic-localization delta. Any retry still requires all owner
preconditions in
`notes/pod3-frank-systemd247-namespace-probe-first-run-failure-20260731.md`.

## Failed-run Stream-preservation Disposition

Independent review returned `PASS` for all seven stream-preservation checks
below, but correctly returned `BLOCKED` for spending another attended
session without remote last-stage evidence:

1. Does a nonzero remote exit preserve both already-bounded streams and the
   return code without changing target behavior?
2. Are printable ASCII, newline, and tab retained while control/non-ASCII
   output is withheld and represented only by SHA-256?
3. Are stdout and stderr emitted under unambiguous begin/end delimiters?
4. Does incomplete nominal-success evidence use the same retained-stream
   path rather than becoming another detail-free error?
5. Do timeout, 128 KiB stream bounds, success markers, SSH command, target
   commands, and cleanup remain unchanged?
6. Do regression tests reproduce both the first-run empty-stderr/nonempty-
   stdout shape and terminal-control-byte suppression?
7. Do the result note and active docs avoid inferring which target gate
   failed and require fresh review/authorization before retry?

## Failed-run Last-stage Localization Disposition — PASS

Independent review matched all three candidate hashes, passed 12 runner
tests and the complete 542-test suite, verified `MANIFEST.sha256` 302/302,
and returned `PASS` on all eight checks below. The reviewer explicitly
granted no retry authority.

1. Does the remote transaction assign exactly these ordered fixed values
   immediately before their corresponding blocks: `preflight`,
   `stage-inventory`, `target-state`, `control-scan-pre`,
   `fake-root-build`, `unit-staging`, `verify`, `runtime-inputs`,
   `probe-start`, `evidence`, `control-scan-post`, and `complete`?
2. Does the existing cleanup trap emit exactly one
   `FNSP_LAST_STAGE=<fixed-stage-name>` before any cleanup action on every
   trapped exit, including silent `set -e` failures?
3. Is the transaction delta limited to those assignments and that one
   diagnostic output, with no new command, service action, filesystem
   mutation, hardware access, retry, or acceptance condition?
4. Does the already-reviewed bounded-stream path retain and safely delimit
   the last-stage marker on nonzero exit?
5. Does the regression suite pin the exact stage order, marker placement,
   and a first-run-shaped nonzero stdout containing the marker?
6. Do the timeout, 128 KiB bounds, SSH/bootstrap ownership, target command
   set, cleanup operations, and three exactly-once success markers remain
   unchanged?
7. Do the runner pin, `MANIFEST.sha256`, shell checks, 12 runner tests, and
   complete 542-test suite match the current candidate bytes?
8. Do all active documents keep the original cause unknown and grant no
   retry, Pod power, SSH, service, installation, or Frank authority?

## Minimum Three-file Probe Simplification Review Gate — PASS

The earlier target attempt reached `verify` and proved the target does not
contain `systemd-analyze`. It failed before runtime-input creation or probe
startup and reported cleanup `pass`. The reviewed candidate deleted that
entire fake-root path rather than adding a substitute.

Current review artifacts:

```text
f27bcad24b8df3f7d611b08e2b467b8ad576a7c57ec71e42422f8d0f2db3cfac  scripts/run_pod3_frank_namespace_probe_once.py
cb97cb78f3138df8229ba8c4fa874d4be1f969445d5b9fce0f6239723a26d0b8  scripts/pod3_frank_namespace_transaction.sh
06f103a555f9e6588db78cda91ef6b416d01fbbd27769fc3e96275dc988bd923  tests/test_run_pod3_frank_namespace_probe_once.py
```

Please return `PASS` or one concrete blocker after checking:

1. Are `FAKE_ROOT`, fake-root construction/cleanup, target
   `systemd-analyze`, and its result parsing completely absent rather than
   replaced by another target compatibility mechanism?
2. Does `PINNED_ARTIFACTS` contain exactly three files: the transaction,
   read-only checker, and transient probe unit?
3. Do the bootstrap, inventory, hash checks, and both cleanup layers now
   cover exactly those three files, with no production unit uploaded?
4. Is local source validation safely independent of Git checkout `umask`
   while exact SHA-256, direct regular-file reads, read-consistency checks,
   and archive-assigned `0755`/`0644` modes remain enforced?
5. Is the transient probe still the only unit that any path can start, with
   Frank, Capybara, hardware initialization, production services, UART,
   I2C, GPIO, block writes, and actuators unreachable?
6. Does running the actual transient unit on target systemd 247 directly
   prove the load-bearing namespace behavior, while host graph verification
   and static correspondence tests still cover the production units?
7. On an evidence-stage failure, is output limited to the checker's fixed
   19-line file before exact cleanup, with the host's existing 128 KiB
   bounds and control-byte suppression still load-bearing?
8. Do tests pin the three-member archive, checkout-mode independence,
   absence of fake-root/production artifacts, nine-stage order, one probe
   start, and evidence-dump placement?
9. Do all active docs preserve the exact `systemd-analyze` failure, avoid
   calling it a namespace or Frank failure, and grant no retry authority?
10. Do 13 focused runner tests, the complete 543-test suite, shell checks,
   host unit-graph verification, and `MANIFEST.sha256` all pass against the
   exact candidate hashes?

Focused independent review returned `PASS` on all ten checks. The approved
candidate was committed directly to `main` as
`232e17f33035c6734827a6b0659b5a3535bd3e39`.

## Private-root Rendering Correction Review Gate — PASS

The next authorized run passed the transaction's exact outer
`/dev/mmcblk2p1 /` and p3-unmounted checks, reached the real transient
checker, then returned
`FNSP_ERROR=active root source is not exact`,
`FNSP_LAST_STAGE=probe-start`, and cleanup `pass`. The checker had
duplicated the outer root check using the intentionally transformed private
namespace's `/proc/self/mountinfo` representation.

Current review artifacts:

```text
8f16289aa3b5be05f0e83c54c30e383ab200ad1c48adc755f29ab68bb3ddb25a  scripts/check_pod3_frank_namespace_once.py
e6e153101c737eb98bd0c0f83bde698b01bcf5ca3eabd4d06db662b2f8a8d44b  scripts/pod3_frank_namespace_transaction.sh
50b6d0f1413a771c4e26476e20814acc9bf7d69110f6ae55e59017f0de97da3c  scripts/run_pod3_frank_namespace_probe_once.py
539bbd1aba732ae4b532beb1c1bdf2d24075e5afac5af8b9556ffc794f9484ca  tests/test_pod3_frank_namespace_probe.py
afe4d980bfc5f256d3efe96bbefb714646b909e15e3abbda29c6509c69e1cc2f  tests/test_run_pod3_frank_namespace_probe_once.py
```

Please return `PASS` or one concrete blocker after checking:

1. Does `probe-start` prove every preceding outer target-state gate passed,
   including exact `/dev/mmcblk2p1 /` and p3 unmounted?
2. Does the code remove only the private namespace's root-source rendering
   requirement while retaining the checker's independent
   `/dev/mmcblk2p3` rejection?
3. Are every other namespace, firmware-directory, capability,
   device-cgroup, descriptor, process, evidence, and cleanup check
   unchanged?
4. Do the checker hash, transaction's checker pin, runner's checker and
   transaction pins, and all archive/cleanup boundaries match exactly?
5. Do tests accept a transformed private-root rendering, reject p3, and pin
   the exact outer root preflight?
6. Is the live command/start/hardware surface unchanged: one transient
   probe only, with Frank, production units, UART, I2C, GPIO, block writes,
   and actuators unreachable?
7. Do active docs preserve the exact failed result and grant no retry or
   installation authority?
8. Do 13 runner tests, 12 probe tests, the complete 544-test suite, shell
   checks, host unit-graph verification, and `MANIFEST.sha256` pass against
   the exact candidate bytes?

Focused independent review returned `PASS` on all eight checks. It matched
all five hashes and independently confirmed 13 runner tests, 12 probe tests,
544/544 complete tests, 302/302 manifest entries, and clean shell checks.
This review grants no retry, installation, or Frank-start authority.

The older construction gates below are retained as history. They are not
the current review scope.

## Historical Integrated Executor Delta Review Gate — Superseded

Please return `PASS` or one concrete blocker after checking:

1. Does one SSH process own archive upload, remote execution, and cleanup,
   including tar failure or a rejected hash?
2. Does the remote bootstrap verify the exact reviewed transaction hash
   before invoking it?
3. Do exact stage inventory and absent `FAKE_ROOT` checks exclude stale or
   hidden inputs?
4. Are Frank and Capybara proven absent before and after the probe?
5. Can any path start a production, hardware, Frank, or Capybara unit?
6. Does target verification now reject missing dependency/load failures as
   well as unknown directives and cycles?
7. Is cleanup complete, exact, symlink-safe, non-recursive, and
   power-cycle-fail-closed?
8. Do argument, timeout, output-bound, and fixed-evidence gates prevent an
   ambiguous result from being accepted?

## Historical Construction Review Gate — PASS

Please return `PASS` or one concrete blocker after checking:

1. Does any checker path open or alter UART, I2C, GPIO, block storage,
   mounts, services, or network traffic?
2. Is creating an unconnected AF_INET socket sufficient and narrowly
   scoped evidence that the `-SECCOMP` target does not enforce
   `RestrictAddressFamilies=`?
3. Do `samefile`, `statvfs`, capability, and devices-cgroup checks prove
   the load-bearing namespace properties without write probes?
4. Does the devices-cgroup parser correctly handle exact and wildcard allow
   entries without opening any device?
5. Are the synthetic identity placeholders sufficient to validate
   visibility without exposing or reading real identities?
6. Does the transient unit match every relevant production Frank
   directive, with the deferred private-source exception stated honestly?
7. Is `StandardOutput=file:` safe with target systemd 247 and confined to
   the temporary `/run` tree?
8. Does the proposed fake-root `systemd-analyze` step close target-version
   syntax validation without installing production files?
9. Is cleanup fail-closed and recoverable by power cycle, with no recursive
   deletion?
10. Do docs and code avoid granting target execution, installation, Frank
    startup, or later commissioning authority?
