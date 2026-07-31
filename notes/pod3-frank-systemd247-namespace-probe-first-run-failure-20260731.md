# Pod 3 Frank systemd-247 Namespace Probe — First Run Failure

Date: 2026-07-31

Status: failed closed; diagnostic-localization review `PASS`; retry requires
fresh owner authorization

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

Current review candidates:

```text
e60296ad6196bb328656f59f0b1656ea9225fac5841a5f5242eb48b5390fad21  scripts/run_pod3_frank_namespace_probe_once.py
8036183e8402aa87ec3634e6716f6b1a268f6b449952523659c52f44f36ad97e  scripts/pod3_frank_namespace_transaction.sh
dd2e8842a67c0703fb2d6e46b29675d832c95f357d59033aeb31e9e05c3fb30b  tests/test_run_pod3_frank_namespace_probe_once.py
```

The probe checker/unit, target command set, timeout, output bounds, cleanup
operations, and three exactly-once success acceptance markers are
unchanged.

## Retry Boundary

Focused independent review of the complete diagnostic-localization delta
returned `PASS`. Do not retry from this result without the remaining
preconditions:

1. owner confirmation that the Firewalla policy remains current;
2. fresh owner authorization;
3. owner-confirmed Pod power-on; and
4. exactly one invocation, with no attempt to infer or bypass a failed gate.

This note grants no Pod power, SSH, service, installation, Frank, hardware,
MQTT, Home Assistant, commit, or deployment authority.
