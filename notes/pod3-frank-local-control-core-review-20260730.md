# Pod 3 Frank Local-Control Core — Offline Review Packet

> **Core review evidence, not current deployment guidance.** Subsequent
> retained-artifact inspection resolved the Frank startup boundary. Use
> `START_HERE.md` and `docs/frank-local-control-plan.md` for current
> architecture and work order.

## Scope

This is a deliberately small, non-deployable control-core slice. It encodes
and parses the already documented local Unix-socket protocol between the
cloud-facing DAC process and stock Frank.

It does not start Frank, bind the production socket, contact the Pod, publish
or subscribe to MQTT, import Home Assistant, open a UART, control a service,
or contain any firmware/update path.

## Evidence used

Local stock-image inspection established:

- Frank connects to `/persistent/deviceinfo/dac.sock`;
- messages end in two newline bytes;
- commands `9`/`10` set finite left/right duration;
- commands `11`/`12` set left/right temperature level;
- command `13` starts prime;
- command `14` requests state; and
- command `18` stops prime.

The vendor tester used a finite duration of `7200` seconds. The reviewed
Free Sleep implementation independently confirms the request framing, the
command map, the ten-field state response, and the `-100..100` level mapping
to `55..110 °F` at commit
`dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1`.

This worktree is based on firmware-handoff commit
`665a275663b694d6fb7153b6769f9c8c4b1da57c`.

## Implemented boundary

`scripts/pod3_frank_local_control.py` provides:

- exact request functions for only commands `9`, `10`, `11`, `12`, `13`,
  `14`, and `18`;
- strict bounded parsing of the ten-field state response;
- deliberate suppression of `sensorLabel` contents;
- Decimal-based conversion between integer °F/°C and Frank levels;
- finite side-control plans ordered as off -> target -> finite lease;
- exact side/all-stop plans;
- a bounded prime start/stop plan and `try/finally` helper;
- sequential exchanges over an already connected AF_UNIX socket; and
- a transport-side exact allowlist that rejects arbitrary or generic command
  bytes even if a caller bypasses the public request helpers; and
- no public raw-response method: command `14` can leave the session only as a
  parsed, identity-suppressed `FrankStatus`;
- a reconnect-capable session-provider boundary, so an ambiguous control
  write can use Frank's replacement connection for a negative command; and
- post-command state confirmation for side control and stopping.

There is no public generic command builder. Command `1` (`SET_TEMP`) is
excluded because its argument semantics have not been established. Alarm,
settings/LED, vibration, pump, fan, valve, arbitrary opcode, and firmware
commands are also excluded from this slice.

## Deployment boundary resolved after this core review

This core still contains no launcher and does not unmask or execute Frank.
Later inspection proved that Frozen and Sensor both update on version
inequality and both start existing firmware when their bundle cannot be
loaded. The selected custom unit therefore hides the complete subsystem
update directory, drops `CAP_SYS_ADMIN`, and gives Frank a private
`/run`-backed persistent/deviceinfo view. Live Sensor-version discovery is
not required. See `docs/frank-local-control-plan.md`.

## Acceptance

- all protocol and parser tests pass without a Pod;
- exact message bytes are pinned;
- malformed, oversized, duplicate-key, identity-bearing, and non-canonical
  states fail closed;
- the side plan cannot arm an unbounded duration;
- prime stop is attempted even when the bounded wait is interrupted;
- only AF_UNIX is accepted; and
- static tests prove absence of MQTT, IP networking, UART, process control,
  firmware paths, and generic command construction.

No commit, push, service change, Pod contact, Home Assistant change, or live
action is authorized by this packet.

## Offline result

- focused tests: `23/23` passed;
- complete repository suite: `402/402` passed;
- strict-status parser fuzz: `50,000` random payloads without an uncaught
  parser failure;
- request allowlist: every command number `0..255` and every integer argument
  `-150..7250` swept; only the documented bounded forms were accepted; and
- focused counterexample re-review: `PASS`.

The review initially found two concrete issues: ambiguous loss of the
prime-start response did not reach cancellation, and the public session API
could return raw identity-bearing status. The correction now obtains a
replacement session before sending exactly one cancel, and exposes command
`14` only through the privacy-filtering status parser.

The three files originated uncommitted in isolated worktree
`/tmp/pod3-frank-bridge-core.BwplfX` on branch
`agent/frank-local-bridge-core-2026-07-30`. They were copied byte-for-byte
into the current repository working tree before further work; no commit or
push was performed by that preservation step.
