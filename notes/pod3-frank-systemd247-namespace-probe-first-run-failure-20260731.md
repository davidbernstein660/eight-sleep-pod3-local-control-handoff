# Pod 3 Frank systemd-247 Namespace Probe — First Run Failure

Date: 2026-07-31

Status: final retry `PASS`; namespace gate closed; no installation or Frank
startup authority

## Authority And Preconditions

The owner reconfirmed the Firewalla permanent-MAC policy and authorized one
attended, non-actuating, `/run`-only namespace validation using the reviewed
integrated executor. The owner then confirmed the Pod powered on.

The exact host invocation was:

```text
python3 -B scripts/run_pod3_frank_namespace_probe_once.py --execute-one-reviewed-frank-namespace-probe
```

At execution, the manifest-covered host runner was `fae4a039...` and its
hash-pinned remote transaction was `7645cc39...`.

## Result

The SSH transaction returned nonzero after approximately 2.5 seconds:

```text
FNSP_RUNNER_STATUS=failed
FNSP_RUNNER_ERROR=the target namespace transaction failed without detail
```

No retry ran.

The remote transaction had bounded stdout and stderr, but the host runner's
nonzero-exit branch inspected only stderr. Stderr was empty, and bounded
stdout was discarded. Consequently, the retained evidence cannot identify
which exact transaction gate returned nonzero. Do not infer a namespace,
syntax, service-start, checker, or cleanup-stage cause from elapsed time.

This was a diagnostic defect, not an accepted ambiguous result: the wrapper
returned failure and granted no pass.

## Immediate Read-only Post-failure Audit

A separate read-only SSH audit ran before power-off. It reported:

```text
POSTFAIL_P3_MOUNT_COUNT=0
POSTFAIL_PATH_ABSENT=/run/eight-local
POSTFAIL_PATH_ABSENT=/run/eight-local-namespace-probe
POSTFAIL_PATH_ABSENT=/run/systemd/system/eight-local-frank-namespace-probe.service
POSTFAIL_UNIT_frank_service=masked,inactive,masked,
POSTFAIL_UNIT_capybara_service=masked,inactive,masked,
POSTFAIL_UNIT_eight_local_frank_namespace_probe_service=not-found,inactive,,
POSTFAIL_UNIT_eight_local_frank_runtime_service=not-found,inactive,,
POSTFAIL_UNIT_eight_local_frank_hardware_service=not-found,inactive,,
POSTFAIL_UNIT_eight_local_frank_bridge_service=not-found,inactive,,
POSTFAIL_UNIT_eight_local_frank_service=not-found,inactive,,
POSTFAIL_FRANK_PROCESS_COUNT=0
POSTFAIL_CAPYBARA_PROCESS_COUNT=0
```

This proves:

- p3 remained unmounted;
- both fixed staging trees and the temporary unit file were absent;
- stock Frank and Capybara remained masked and inactive;
- all custom production units remained uninstalled/not-found and inactive;
- zero Frank or Capybara processes remained; and
- cleanup completed without requiring a power-cycle recovery.

The executor design cannot issue an actuator command and no production or
hardware unit was startable through it. Because the failed stdout was not
retained, this result does not claim whether the temporary probe oneshot
itself reached `ExecStart`; only its post-failure absence is proven.

The owner subsequently confirmed the Pod powered off.

## Narrow Offline Diagnostic Corrections

The first correction changed only the host-side evidence path:

- nonzero remote exit now raises a typed error carrying both already-bounded
  streams;
- the CLI emits return code plus delimited stdout/stderr evidence;
- printable ASCII, newline, and tab are retained verbatim;
- control or non-ASCII streams are withheld and represented by SHA-256; and
- two regression tests prove preservation and terminal-safe emission.

Independent review confirmed that correction is correct, but blocked a
retry because the unchanged remote transaction has many silent `set -e`
gates. Preserved stdout could therefore still contain only the cleanup
marker and fail to identify the gate.

The second correction adds only fixed shell-stage assignments and one
cleanup diagnostic:

```text
FNSP_LAST_STAGE=<fixed-stage-name>
```

The marker is emitted before cleanup actions on every trapped exit. The
ordered values are `preflight`, `stage-inventory`, `target-state`,
`control-scan-pre`, `fake-root-build`, `unit-staging`, `verify`,
`runtime-inputs`, `probe-start`, `evidence`, `control-scan-post`, and
`complete`. It adds no target command, service operation, hardware access,
path mutation, retry, or acceptance marker.

Reviewed diagnostic-localization artifacts at that stage:

```text
e60296ad6196bb328656f59f0b1656ea9225fac5841a5f5242eb48b5390fad21  scripts/run_pod3_frank_namespace_probe_once.py
8036183e8402aa87ec3634e6716f6b1a268f6b449952523659c52f44f36ad97e  scripts/pod3_frank_namespace_transaction.sh
dd2e8842a67c0703fb2d6e46b29675d832c95f357d59033aeb31e9e05c3fb30b  tests/test_run_pod3_frank_namespace_probe_once.py
```

The probe checker/unit, target command set, timeout, output bounds, cleanup
operations, and three exactly-once success acceptance markers are
unchanged.

## Local Checkout Metadata Stop

After the Frank packet was merged to `main`, the live-session `umask 0002`
caused a fresh checkout to recreate the two executable artifacts as `0775`
and five unit files as `0664`. The runner rejected those modes before SSH.
All seven hashes matched; the Pod was not contacted. The exact local modes
were restored to `0755` and `0644`, the 12 focused tests passed, and the Git
working tree remained clean.

The minimum-probe candidate removes this checkout-only failure mode. Local
source bytes must still match their exact SHA-256 values and must be direct
regular files, while the in-memory archive independently assigns the
reviewed target modes. A regression test reads exact pinned bytes from a
`0775` source and confirms the archive still carries `0755`/`0644`.

## Second Authorized Target Attempt

The later separately authorized target attempt returned:

```text
FNSP_RUNNER_STATUS=failed
FNSP_RUNNER_ERROR=the target namespace transaction failed; bounded diagnostics follow
FNSP_RUNNER_REMOTE_RETURN_CODE=1
FNSP_RUNNER_REMOTE_STDOUT_BEGIN
FNSP_TARGET_VERIFY_RC=127
/run/eight-local-namespace-probe/scripts/pod3_frank_namespace_transaction.sh: line 303: systemd-analyze: command not found
FNSP_LAST_STAGE=verify
FNSP_TRANSACTION_CLEANUP=pass
FNSP_RUNNER_REMOTE_STDOUT_END
FNSP_RUNNER_REMOTE_STDERR_BEGIN
<empty>
FNSP_RUNNER_REMOTE_STDERR_END
```

This is exact evidence: the target does not contain `systemd-analyze`. The
transaction stopped before `runtime-inputs` and `probe-start`. Frank,
Capybara, hardware initialization, production services, and actuators did
not run. Cleanup passed. Do not describe this as a namespace or Frank
failure.

Pod power state was not explicitly reconfirmed after this attempt and must
be confirmed before any later live work.

## Minimum-probe Replacement

The reviewed correction removed the invalid assumption instead of adding
another compatibility path:

- delete all fake-root construction and cleanup;
- delete target `systemd-analyze` execution;
- stop uploading the four production units;
- archive only the transaction, read-only checker, and transient probe
  unit;
- make local source validation independent of checkout `umask` while
  retaining exact content hashes, direct-file checks, and fixed archive
  modes;
- retain the already reviewed bounded diagnostics and last-stage marker;
  and
- on an evidence-stage failure, emit at most the checker's fixed 19-line
  stdout before exact cleanup.

The real transient unit is the target-systemd parser and behavior test. The
host continues to verify all production units against the retained Pod unit
graph, while the existing static tests require the probe and production
Frank units to carry the same load-bearing sandbox directives.

Reviewed artifacts:

```text
f27bcad24b8df3f7d611b08e2b467b8ad576a7c57ec71e42422f8d0f2db3cfac  scripts/run_pod3_frank_namespace_probe_once.py
cb97cb78f3138df8229ba8c4fa874d4be1f969445d5b9fce0f6239723a26d0b8  scripts/pod3_frank_namespace_transaction.sh
06f103a555f9e6588db78cda91ef6b416d01fbbd27769fc3e96275dc988bd923  tests/test_run_pod3_frank_namespace_probe_once.py
```

Focused independent review returned `PASS` for all ten requested checks.
The approved candidate was committed directly to `main` as
`232e17f33035c6734827a6b0659b5a3535bd3e39` before the next live attempt.

## Third Authorized Target Attempt

After the owner confirmed the Pod powered on, Firewalla remained confirmed,
and authorized exactly one attended non-actuating probe, the approved
runner returned:

```text
FNSP_RUNNER_STATUS=failed
FNSP_RUNNER_ERROR=the target namespace transaction failed; bounded diagnostics follow
FNSP_RUNNER_REMOTE_RETURN_CODE=1
FNSP_RUNNER_REMOTE_STDOUT_BEGIN
FNSP_LAST_STAGE=probe-start
FNSP_TRANSACTION_CLEANUP=pass
FNSP_RUNNER_REMOTE_STDOUT_END
FNSP_RUNNER_REMOTE_STDERR_BEGIN
Job for eight-local-frank-namespace-probe.service failed because the control process exited with error code.
See "systemctl status eight-local-frank-namespace-probe.service" and "journalctl -xe" for details.
FNSP_STATUS=failed
FNSP_ERROR=active root source is not exact
FNSP_RUNNER_REMOTE_STDERR_END
```

This exact result proves:

- every earlier `target-state` check passed, including exact
  `findmnt -n -o SOURCE,TARGET /` output `/dev/mmcblk2p1 /` and p3 absent
  from the outer mount table;
- the real transient unit and checker started;
- the checker's separate p3-mounted condition did not fire;
- the later duplicate condition requiring the transformed private
  namespace's `/proc/self/mountinfo` to render `/dev/mmcblk2p1` exactly did
  fire; and
- cleanup passed.

Frank, Capybara, hardware initialization, production services, UART, I2C,
GPIO, block writes, and actuators remained unreachable.

## Private-root Rendering Correction Candidate

The offline correction removes only `EXPECTED_ROOT_SOURCE` and the
private-namespace root-line rendering requirement from
`_require_p3_unmounted()`. It retains:

- the exact outer `/dev/mmcblk2p1 /` preflight;
- the outer p3-unmounted mount-table check;
- the inner checker's independent `/dev/mmcblk2p3` rejection; and
- every namespace, capability, device-cgroup, firmware-directory, runtime,
  process, evidence, and cleanup check.

One checker test proves that a transformed private root such as `/dev/root`
is accepted while any `/dev/mmcblk2p3` mount remains rejected. One runner
test pins the exact outer root preflight.

Current review artifacts:

```text
8f16289aa3b5be05f0e83c54c30e383ab200ad1c48adc755f29ab68bb3ddb25a  scripts/check_pod3_frank_namespace_once.py
e6e153101c737eb98bd0c0f83bde698b01bcf5ca3eabd4d06db662b2f8a8d44b  scripts/pod3_frank_namespace_transaction.sh
50b6d0f1413a771c4e26476e20814acc9bf7d69110f6ae55e59017f0de97da3c  scripts/run_pod3_frank_namespace_probe_once.py
539bbd1aba732ae4b532beb1c1bdf2d24075e5afac5af8b9556ffc794f9484ca  tests/test_pod3_frank_namespace_probe.py
afe4d980bfc5f256d3efe96bbefb714646b909e15e3abbda29c6509c69e1cc2f  tests/test_run_pod3_frank_namespace_probe_once.py
```

## Retry Boundary

Focused independent review returned `PASS` for the private-root rendering
correction. A later attempt still requires:

1. explicit Pod power-state confirmation;
2. owner confirmation that the Firewalla policy remains current;
3. fresh owner authorization;
4. owner-confirmed Pod power-on; and
5. exactly one invocation, with no attempt to infer or bypass a failed gate.

This is the final probe attempt. If it fails on probe scaffolding rather
than a real production-unit property, do not add another probe mechanism;
stop probe work and require separate owner authority before any production
installation or Frank start.

## Final Authorized Retry — PASS

The first host invocation after review timed out before TCP/SSH connected.
Its safely withheld stderr hash exactly matched:

```text
ssh: connect to host 192.168.37.49 port 8822: Connection timed out\r\n
```

No remote command or staging ran. After the owner confirmed the Pod remained
on and ready and authorized one retry of the unchanged committed probe, it
returned:

```text
FNSP_TRANSACTION_STATUS=pass
FNSP_SCHEMA=1
FNSP_STATUS=pass
FNSP_P3_UNMOUNTED=yes
FNSP_PERSISTENT_BIND_EXACT=yes
FNSP_DEVICEINFO_BIND_EXACT=yes
FNSP_DEVICEINFO_READ_ONLY=yes
FNSP_PERSISTENT_DEVICEINFO_READ_WRITE=yes
FNSP_RUNTIME_INPUTS_EXACT=yes
FNSP_MACHINE_CONFIG_EXACT=yes
FNSP_UPDATE_DIRECTORY=empty
FNSP_CAP_SYS_ADMIN=absent
FNSP_NO_NEW_PRIVILEGES=yes
FNSP_UART_DEVICE_CGROUP=read-write
FNSP_I2C_DEVICE_CGROUP=denied
FNSP_HARDWARE_DESCRIPTORS_OPENED=0
FNSP_SYSTEMD_VERSION=247
FNSP_SYSTEMD_SECCOMP_BUILD=-SECCOMP
FNSP_AF_INET_SOCKET_CREATE=allowed-unconnected
FNSP_NETWORK_ISOLATION_CREDIT=external-firewalla-only
FNSP_LAST_STAGE=complete
FNSP_TRANSACTION_CLEANUP=pass
FNSP_RUNNER_STATUS=pass
```

The namespace gate is closed. This result grants no production-file
installation, marker creation, PCAL initialization, Frank startup, MQTT,
Home Assistant, or actuator authority.

This note grants no Pod power, SSH, service, installation, Frank, hardware,
MQTT, Home Assistant, commit, or deployment authority.
