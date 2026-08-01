# Pod 3 Frank Command-14 Successful Validation

Date: 2026-08-01

Status: first accepted live command-14 inactive status; Pod off; no actuation
or further live authority

## Authority And Execution

The bounded-extension repair received independent review PASS at
`09f601e`. The owner authorized its merge and one validation transaction,
reported the Pod powered on, and later confirmed the final power-off.

The reviewed branch was merged and pushed as
`99b284351e480f1a490f4cdf7519cac1ecd29c5d`. The transaction ran exactly once
with the preserved SSH agent socket. It atomically installed the pinned core,
started the marker-gated four-unit read-only stack, requested command 14,
checked the same-run status and Frank process boundaries, retained only
protected bounded evidence, stopped the units, removed the marker and staged
inputs, and returned the fixed allowlisted result below.

## Exact Allowlisted Result

```text
FRANK_COMMAND14_STATUS=pass
FRANK_COMMAND14_LAST_STAGE=pass
FRANK_COMMAND14_FAILURE=none
FRANK_COMMAND14_STOP=pass
FRANK_COMMAND14_EVIDENCE=retained-bounded
FRANK_COMMAND14_OBSERVED_INACTIVE=yes
FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=0
FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none
FRANK_HOLD_HELPER_INVOKED=no
FRANK_COMMAND14_RECOVERY=power-off-required
FRANK_COMMAND14_CLEANUP=pass
FRANK_COMMAND14_STAGE_CLEANUP=pass
FRANK_COMMAND14_HOST_STATUS=pass
FRANK_COMMAND14_HOST_RECOVERY=power-off-required
```

## Established Result

This is the first accepted command-14 observation from stock Frank under the
custom local stack:

- all four custom units passed their reviewed readiness gates;
- one fresh, sequenced, schema-2 status passed the exact same-run validator;
- both sides were inactive and not priming;
- Frank was alive before and after the non-vacuous descriptor scans;
- Frank held zero descriptors for the `/dev/i2c-1` character-device identity
  at the reviewed boundary;
- the bounded parser returned no protocol or transport diagnostic;
- the Frozen-reset hold helper was not invoked;
- stop, evidence retention, marker removal, staging cleanup, and host
  validation all passed; and
- the owner confirmed the Pod fully powered off after the transaction.

The earlier repeated `response-line-count` result, the frame-reader deduction,
and this success together establish that the bounded-extension repair crossed
the actual compatibility boundary. They do not reveal or retain any extension
name or value.

## Limits

- This proves the read-only command-14 baseline, not a heating/cooling
  command, stop command, renewable lease, MQTT path, Home Assistant entity,
  or independent emergency stop.
- The zero I2C descriptor count is the reviewed observation at that
  transaction boundary. It is not standing proof about another process or
  later run.
- Protected bounded evidence remains on the powered-off Pod and must not be
  printed, committed, or supplied to an AI.
- The installed bounded core is not rolled back. Any later reviewed
  transaction must expect its pinned hash.
- The consumed authority grants no additional boot, SSH, service, UART, I2C,
  control, broker, Home Assistant, or deployment action.

## Next Offline Phase

Command 14 is no longer the blocker. The next work is the offline control and
safety layer: positively confirmed side stop, an independent I2C e-stop,
bounded renewable leases no longer than 900 seconds, and reviewed service
restart/failure behavior. MQTT and Home Assistant remain downstream of that
safety boundary.
