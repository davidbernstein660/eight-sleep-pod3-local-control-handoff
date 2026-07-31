# Next Physical Steps

## Current Boundary — 2026-07-31

The first authorized integrated namespace transaction failed closed after
about 2.5 seconds and was not retried. Its host wrapper discarded bounded
remote stdout on nonzero exit, so the exact failed gate is unknown. The
read-only post-failure audit proved p3 unmounted, complete staging/unit
cleanup, stock Frank/Capybara masked and inactive, all custom units
uninstalled/inactive, and zero matching processes. No further live step is
presently authorized. Resume from `START_HERE.md`; this file is only the
short physical-work checklist.

Last recorded state: the owner confirmed the Pod powered off after the
failed-closed transaction and cleanup audit. No Frank, Capybara, custom
production unit, or hardware control process ran. The earlier roughly
40-second prime remains incomplete; do not infer that the loop is fully
drained or fully primed.

## Direct Prime Is Retired

Do not run D-1 or repair its HDLC parser. The latest capture was 57/57
CRC-valid after correct byte de-stuffing, and it positively proved normal
cancel and inactive prime state. Stock Frank already implements that
transport correctly and is the selected hardware owner.

## Before First Frank Commissioning

Complete and independently review all offline items first:

1. completed/PASS: AF_UNIX listener/session manager and privacy-filtered
   command 14;
2. completed/PASS: volatile persistent/deviceinfo tree, exact
   `capybara.run_info`, and command-14-only service;
3. completed/PASS: installation-disabled custom Frank units with
   the MCU update directory inaccessible;
4. passed on the host: syntax and retained-unit-graph validation;
5. completed read-only on target: p3 unmounted, `/deviceinfo` confirmed as
   an independent tmpfs mount requiring the reviewed second bind, target
   systemd 247 confirmed, and stock Frank hashes matched; and
6. completed offline and independently reviewed PASS: exact target
   systemd-247 namespace checker/unit without starting Frank; and
7. retry blocked: the first target invocation failed closed and its
   nonzero-exit path discarded bounded stdout. A narrow correction now
   preserves both bounded streams and reports the last entered fixed
   transaction stage; independent review returned `PASS`.

Do not copy files, create the enable marker, install units, or start a
service until the namespace gate is closed and the owner separately
authorizes installation.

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
