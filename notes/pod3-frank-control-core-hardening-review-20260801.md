# Pod 3 Frank Control-Core Change A Review

Date: 2026-08-01

Reviewed commit: `fa939bb02db0a1f725021c6f74c0f504973d18e4`

Base: `23dbdc851984a202ee0508663a077afc6c6b7f31`

Disposition: **PASS** (Claude)

## Independent Verification

The reviewer resolved the exact remote head and confirmed a one-commit,
12-file range with no `systemd/` change. Independent execution reproduced:

- 63 focused tests, PASS;
- 632 full-suite tests, PASS;
- 393/393 manifest entries, PASS;
- all three changed artifact pins recomputed and matching;
- generic systemd-247 verification, PASS;
- target shell and Python 3.9 guards, PASS; and
- `git diff --check`, PASS.

The reviewer directly probed the lease boundary: 900 seconds was accepted and
901 seconds was rejected at every shared enforcement point.

## Recovery-Stop Assessment

Both `set_side_level()` failure branches now call `stop_side()`. The reviewer
confirmed that this path always obtains fresh status even when the
duration-zero send raises, accepting a lost acknowledgement only when a
replacement/current connection reports zero remaining duration.

Independent fake-controller probes covered:

1. a recovery stop that confirms;
2. a recovery stop that remains at 300 seconds;
3. a lost acknowledgement followed by confirmed zero; and
4. a lost acknowledgement followed by an active status.

Every case that could still be actuating raises an explicit
`FrankControlError`; no such case returns normally.

## Discrimination And Expiry Boundary

The reviewer ran the new cases against the preceding core and observed eight
failures in the repaired behaviors. The tests therefore discriminate rather
than merely describe the candidate.

The review agreed with the recorded lease boundary:

> Command 14 proves that Frozen reports a countdown; it does not yet prove
> autonomous actuation expiry.

The first attended actuation test must stop renewal without sending a normal
stop, observe the countdown reach zero, and confirm inactive state. That test
must occur only after the independent I2C e-stop exists and with the upstream
smart plug ready.

## Boundary

- Review returned PASS with no blocking or non-blocking findings.
- Change A was fast-forwarded and pushed to `main` at `fa939bb`.
- Change B remains separate privileged systemd/I2C topology work.
- No Pod, SSH, service, UART, I2C, broker, Home Assistant, smart-plug, or
  backup-drive operation occurred.
- This review grants no live or actuation authority.
