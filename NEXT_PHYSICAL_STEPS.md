# Next Physical Steps

## Current Boundary — 2026-07-31

The final minimum three-file namespace probe passed all 19 checks and
cleaned up exactly. Frank, Capybara, custom production units, hardware
initialization, and actuators did not run. The namespace gate is closed.
The corrected commissioning runner reached startup: runtime preparation and
hardware initialization succeeded, the bridge exited before readiness, and
Frank never started. Cleanup passed, stopped all four units, removed the
marker, and retained the reviewed installation.

Commit `29bf4e3` corrected the missing bridge/journal diagnostics and passed
focused review. Its authorized retry reached only remote preflight and made
no project file, marker, service, hardware-state, or command change because
the runner required the installation preserved by its own cleanup to be
absent. The commissioning runner is retired for recovery. No further target
action is authorized, and current Pod power state is not confirmed.

## Direct Prime Is Retired

Do not run D-1 or repair its HDLC parser. The latest capture was 57/57
CRC-valid after correct byte de-stuffing, and it positively proved normal
cancel and inactive prime state. Stock Frank already implements that
transport correctly and is the selected hardware owner.

## Exact Next Sequence

1. Documentation-only review: confirm the commissioning runner is retained
   only as historical installation evidence and is not used for recovery.
2. After separate owner authorization, read only:
   - `journalctl -u eight-local-frank-bridge.service --no-pager -b -1`
   - `journalctl -u eight-local-frank-bridge.service --no-pager -b`
3. If those retained journals identify the bridge failure, correct only that
   cause offline and review it.
4. If they do not, build and review one small bridge-only recovery
   transaction. It must:
   - verify the existing installed hashes;
   - replace only the bridge script;
   - recreate the enable marker;
   - start only `eight-local-frank-bridge.service` (which pulls runtime);
   - require bridge `ActiveState=active` and `SubState=running`;
   - reject a condition-skipped start and capture the bridge journal; and
   - stop bridge/runtime and remove the marker.
5. Hardware initialization and `eight-local-frank.service` are explicitly
   outside that bridge-only action and require separate owner authorization.

The bridge-only transaction should remain roughly 50 lines and below 100
lines. If it needs a provisioning state machine, retry mode, or another
general commissioning framework, stop: the abstraction is wrong.

During read-only commissioning:

- a bridge fault stops Frank, but the bridge may restart alone while Frank
  remains down; restart the reviewed Frank transaction explicitly;
- never restart `eight-local-frank-runtime.service` alone while the bridge
  or Frank is live; and
- reconfirm the Firewalla permanent-MAC isolation policy. Target systemd
  reports `-SECCOMP`, so `RestrictAddressFamilies=`, `LockPersonality=`,
  and `RestrictSUIDSGID=` are portability-only and provide no enforcement
  or expected `EAFNOSUPPORT` symptom on this build.

The first Frank session is read-only. It must:

1. start the bridge listener before Frank;
2. issue only command 14;
3. confirm expected status semantics without retaining `sensorLabel`;
4. measure Sensor readiness instead of using a guessed delay;
5. prove Frank holds no `/dev/i2c-1` descriptor; and
6. perform no reset pulse, prime, temperature, duration, or command 18.

Do not carry this service-stop behavior into prime control. Stopping the
bridge or `frankenfirmware` does not stop a pump already commanded by the
MCU; command 18, inactive status, and the independent reset fallback must be
wired before command 13 is exposed.

If the PCAL initializer aborts after any write, do not hand-write recovery
registers or run another helper. Keep Frank stopped and power-cycle the Pod
to restore the exact cold state.

## Later Authorized Refill/Flush Through Frank

Only after the read-only gate passes, command 18 and already-held reset
handling are reviewed, and the owner grants separate authorization:

1. fill and keep the reservoir topped up;
2. use Frank command 13 with a bridge-enforced interval of at most 120
   seconds;
3. stop with command 18 and require inactive command-14 state;
4. if normal stop is unconfirmed, read PCAL and assert or confirm the exact
   reset-held state;
5. stop immediately for leak, dry running, abnormal sound/smell/heat, or
   reservoir depletion; and
6. use the smart plug if neither normal stop nor reset hold is confirmed.

No temperature command is part of the refill/flush gate.
