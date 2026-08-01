# Pod 3 Frank Privileged Control Watchdog Candidate

Date: 2026-08-01

Status: offline Block-1 candidate; Pod off; independent review pending

## Scope

This change replaces the repository's command-14-only service candidate with
a still-installation-disabled privileged control service and a separate
liveness watchdog. It adds no MQTT, Home Assistant, broker connection,
deployment runner, live authority, prime command, or caller-selected
duration.

The Pod still carries the earlier command-14 unit files. Nothing in this
candidate is installed.

## Finite Renewal

The root-only local IPC accepts exactly four canonical operations:

- `status`;
- `set` with one exact side and a native level from -100 through 100;
- `stop` with one exact side; and
- `stop-all`.

Every accepted `set` uses a fixed 30-second MCU lease. The caller cannot
select or extend that duration. A new set is rate-limited to no more than one
every five seconds and must traverse the complete typed Frank plan plus a
fresh command-14 confirmation.

There is no timer or background renewal in the control process. Only a new
validated and confirmed `set` moves the watchdog liveness deadline. Status
polling, status requests, and stop requests never renew another side.

The separate deadline is 40 seconds. It is deliberately ten seconds longer
than the MCU lease: after renewal ceases, Frozen gets one bounded opportunity
to expire autonomously, while the independent e-stop remains the backstop if
confirmed inactive state does not arrive. Normal software must renew well
before the 30-second lease; the 900-second core constant remains only the
absolute accepted ceiling, not this service's runtime duration.

## Arm-Before-Control State

`pod3_frank_watchdog_state.py` owns one canonical root-only 0600 document
inside the existing root-only 0700 runtime directory. The service writes:

- `uncertain` before any control, stop, or other operation that may change
  actuation;
- `armed` only after a finite lease and command-14 state are confirmed; and
- `idle` only after command 14 positively reports no prime and zero remaining
  time on both sides.

Before Frank can connect, startup writes `unarmed`: it means only that the
new control process has issued no actuation and does not fabricate an
inactive MCU observation. Both `unarmed` and confirmed `idle` carry a zero
deadline.

Writes use a same-directory exclusive temporary file, exact metadata checks,
`fsync`, atomic replacement, and exact readback. A restarted control service
refuses to overwrite an existing `armed` or `uncertain` record with idle.

The local control response contains only typed levels, durations, booleans,
and fixed schema/result fields. It excludes `sensorLabel`, settings, Frank's
opaque control responses, arbitrary exception text, and extension fields.
The client socket is root-only in this phase. The later unprivileged MQTT
adapter requires a separately reviewed peer-identity and filesystem-
permission boundary.

## Independent Failure Path

`run_pod3_frank_control_watchdog.py` is a distinct process and unit. It has no
Frank session, command encoder, control socket, service-control call, I2C,
UART, MQTT, or network capability. It only reads the exact watchdog record.
It exits nonzero on:

- deadline expiry;
- corrupt or unsafe state;
- sequence regression; or
- disappearance after an armed state was observed.

Its unit has `OnFailure=eight-local-frank-estop.service`. Thus systemd—not
the renewal process or a shared watchdog thread—dispatches the independent
root-I2C reset hold. An unexpected watchdog-process failure takes the same
unit failure path. The bridge is bound to the watchdog, so watchdog loss also
stops the bridge/Frank pair.

The bridge and Frank do not have unconditional e-stop failure edges: those
would hold reset after an idle crash and defeat the reviewed bounded restart
pair. Their failure leaves the independently monitored state intact. Exact
`unarmed` or confirmed `idle` state permits paired recovery; `armed` or
`uncertain` state remains subject to its existing bounded watchdog deadline.

Frank's fixed `ExecStop` helper reads that state. Exact `unarmed` or confirmed
`idle` requires no socket operation, permitting non-actuating restart-pair
tests. Any armed or uncertain state requires a fixed `stop-all` request and a
typed, fully inactive response. A failed stop cannot erase or extend the
watchdog deadline.

The e-stop retains its separate
`ENABLE_REVIEWED_FRANK_ESTOP` marker. All other candidate runtime units now
use `ENABLE_REVIEWED_FRANK_CONTROL`; the old read-only marker cannot start
them. A later deployment must install both markers before claiming automatic
e-stop dispatch is available.

## Single Attended Session Order

The later live runner must encode this order and abort after any failed
phase:

1. atomically install and pin all six runtime/control/e-stop units and their
   exact sources, create no marker until all preflight checks pass, and start
   nothing during installation;
2. with zero actuation, exercise ordinary start/stop, one paired restart, and
   repeated-failure/start-limit visibility;
3. still with zero actuation, invoke and verify the e-stop once with the
   bridge and Frank running, then once with both dead, using only an
   independently reviewed exact reset-release/recovery transition between
   tests;
4. only after both e-stop cases pass, issue the smallest useful native level
   with the fixed 30-second lease, cease renewal without sending stop,
   observe the countdown reach zero, and require confirmed inactive state
   before the 40-second watchdog boundary; and
5. perform confirmed stop/cleanup and owner power-off.

Any failed topology transition, missing marker/hash/identity gate,
unconfirmed PCAL hold or release, unexpected active status, missing
countdown, failure to reach confirmed idle, or lost safety process ends the
session. It never authorizes an improvised retry. An unconfirmed e-stop
requires immediate smart-plug power removal.

This is a sequencing design, not a live runner or live authority.

## Pinned Candidate Artifacts

| Artifact | SHA-256 |
|---|---|
| `pod3_frank_control_ipc.py` | `0d939845bbe464e7fa75d0ce15929b14fa0f6784826e5fd556be960b346e3077` |
| `pod3_frank_control_runtime.py` | `49774c4d36556af7b1b2064f8d3c5841501f2a6d89c8dc9a8111ea46ebbe5f52` |
| `pod3_frank_watchdog_state.py` | `4689b1d007d3d9dba64cad170cb31840415baf13b251ec257f8ff771eece30a8` |
| `run_pod3_frank_control_service.py` | `9c58e020e40ba26da9844fc32c7a61f535b1ab752680ca5285f7024d9c59069e` |
| `run_pod3_frank_control_watchdog.py` | `c1f537f673357b751376dc2e74df0b701f46beee03db17fc2012b636010c528c` |
| `stop_pod3_frank_control_once.py` | `c92ac4a954fa132c63384dab122a5877cd2d234d6847c0f82c0e4b19aca4611e` |
| runtime unit | `5a090ff29d98aeaed745e9270b8e397c81b7073ca832be30ce4fc9889b6750d2` |
| hardware unit | `38cda95bc777aa190c1f8a0eb06b1dd8764c838b22db02af429bd1c011e774c2` |
| bridge unit | `35e4e4a18f4bb0f6ea363eb59c9561e9b90f98090d6f53c94dcc20de72f90d41` |
| watchdog unit | `63413907d70717533897470bcdc642105fd892ddbb4221d3bdf8662a2d67beb4` |
| Frank unit | `572f02c423e3eb3c7cc3f8db801894f79955492bf14e99c22aab189c53770a83` |
| unchanged e-stop unit | `cd330cf6c8f4c43894d4564b64659208f3500fd7206fa6ebf227c6eaeecea3b2` |

## Verification

- 42 new/affected watchdog, IPC, control, stop-helper, systemd, and verifier
  tests, PASS;
- the 17 retained command-14 transaction tests, PASS;
- 663 full-suite tests, PASS;
- generic systemd-247 verification, PASS;
- Python 3.9 grammar and deferred-annotation checks on all six new
  target-executed Python sources, PASS;
- 408/408 manifest entries, PASS;
- `git diff --check`, PASS; and
- independent review pending.

## Boundary

- The Pod remained off.
- No SSH, service, UART, I2C, marker, broker, Home Assistant, deployment,
  smart-plug, power-cycle, or backup-drive operation occurred.
- A green offline test for `OnFailure=` is not proof that target systemd
  dispatched or completed the e-stop.
- No actuation or live authority is granted.
