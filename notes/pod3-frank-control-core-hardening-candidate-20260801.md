# Pod 3 Frank Control-Core Hardening Candidate

Date: 2026-08-01

Status: offline Change A candidate; Pod off; no actuation or live authority

## Scope

This is the pure-Python half of the control-and-safety work:

1. reduce the maximum accepted thermal lease from 7200 seconds to 900
   seconds; and
2. require both `set_side_level()` recovery branches to confirm a zero
   remaining duration through a fresh command-14 status before treating their
   fallback stop as successful.

The separate root I2C e-stop unit, bridge/Frank failure topology, explicit
systemd start limits, and smart-plug escalation are Change B. This commit does
not add or alter those mechanisms.

## Lease Boundary And Unproven Assumption

The 900-second ceiling is deliberate: it is the selected worst-case duration
of an accepted thermal command after total loss of the local controller.
Every request validator and control-plan builder now rejects 901 seconds.

Frank command 14 reports a decreasing `heatTimeL`/`heatTimeR` value. The
retained repository does not prove that Frozen autonomously stops actuation
when that countdown reaches zero rather than merely reporting an advisory
timer. Status reporting is not enforcement evidence.

Before release-1 control is eligible, the first attended actuation test must:

1. use a narrowly reviewed nonzero level and a short finite lease;
2. confirm the lease is active through command 14;
3. terminate the lease-renewal client without sending a normal stop while a
   separately bounded read-only observer retains only command-14 authority;
4. use that observer to see the countdown reach zero and report the side
   inactive;
5. use the independent I2C e-stop on any ambiguity; and
6. require immediate smart-plug power removal if the e-stop cannot be
   positively confirmed.

Until that test passes, 900 seconds is an enforced request bound, not a proven
autonomous hardware failsafe.

## Confirmed Recovery Stop

Previously both `set_side_level()` failure branches sent one duration-zero
request and then immediately re-raised. A lost acknowledgement, unavailable
replacement connection, or status that remained active could not change that
fire-and-forget disposition.

Both branches now call the existing `stop_side()` path. That path:

- sends the side's exact duration-zero request;
- tolerates a lost acknowledgement only by obtaining status through the
  provider's current connection;
- requires the resulting side duration to equal zero; and
- raises `FrankControlError` when stop remains active or cannot be confirmed.

If recovery stop is confirmed, an original operation error is still
re-raised, or a failed lease confirmation is reported explicitly with
`stop was confirmed`. If recovery is not confirmed, the new fixed messages
state that fact so Change B can route the failure to the independent e-stop.

## Discriminating Coverage

The focused tests cover:

- 900 accepted and 901 rejected at request and plan boundaries;
- a lost stop acknowledgement accepted only after a replacement connection
  reports zero;
- an original control transport failure re-raised only after a replacement
  connection confirms stop;
- the same failure escalated when replacement status stays active;
- a mismatched lease confirmation followed by a confirmed stop; and
- a mismatched lease confirmation followed by an unconfirmed stop.

Five of the six new boundary/recovery cases fail against the preceding core.
The lost-acknowledgement `stop_side()` case passes both versions because it
proves the already-safe confirmation primitive that the repaired branches
now reuse.

## Pinned Artifacts

| Artifact | SHA-256 |
|---|---|
| `scripts/pod3_frank_local_control.py` | `b488404033a0a802c95bfa1aa8cbd392758da8eb3a692c4cc511b497eec05285` |
| `scripts/run_pod3_frank_read_only_service.py` | `59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155` |
| `scripts/run_pod3_frank_installed_command14_once.sh` | `0efc541babc942b376cd93d1fc7b74f1a00ddf7608e95662bc99f5881846d2c6` |
| `scripts/run_pod3_frank_installed_command14_once.py` | `291fd0d0c822cfb4c1c9944ea0a98222b6fdd233dda4728ead79b9167c482346` |

## Local Verification

- three-module focused suite: 63 tests, PASS;
- six new boundary/recovery cases against the preceding core: five fail or
  error as intended; the existing safe lost-ack pattern passes;
- full suite: 632 tests, PASS;
- generic systemd-247 verifier: PASS;
- target shell syntax and Python 3.9 parse guards: PASS;
- manifest: 393/393 PASS; diff whitespace: PASS.

## Boundary

- No Pod, SSH, service, UART, I2C, broker, Home Assistant, or smart-plug
  action occurred.
- The read-only service remains command-14-only.
- Prime remains gated and is not part of release-1 climate control.
- This candidate grants no live test or actuation authority.
- Change B and its independent review remain mandatory before any nonzero
  control command is considered.
