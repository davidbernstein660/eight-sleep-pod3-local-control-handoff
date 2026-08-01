# Pod 3 Command-14 Evidence Classifier — First Live Result

Date: 2026-08-01

Status: classifier completed; Pod powered off; no retry or live authority

## Authority And Scope

The owner separately authorized one powered execution of the fixed-output
classifier reviewed at `3df372f` and merged at `8a1e1a6`. The authorized
action was limited to:

- booting the Pod behind the confirmed Firewalla block;
- connecting through the existing owner SSH path on TCP 8822;
- streaming the hash-pinned classifier source to target Python;
- receiving only its validated fixed output; and
- making no target-side file, service, marker, UART, I2C, or evidence change.

The authorization did not include raw evidence retrieval, command 14, service
operation, deployment, or a second classifier invocation.

## Preflight And Execution

The host preflight confirmed the merged repository commit, manifest,
presented host-key pin, uniquely loaded owner key, and classifier source pin.
SSH succeeded. Exactly one invocation of the reviewed host owner ran:

```text
sudo -n env SSH_AUTH_SOCK="$SSH_AUTH_SOCK" python3 -B \
  scripts/run_pod3_frank_command14_evidence_classifier_once.py \
  --run-reviewed-command14-evidence-classifier
```

It completed successfully and returned only:

```text
FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA=1
FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS=pass
FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE=not-retained
FRANK_COMMAND14_EVIDENCE_POLL_PROTOCOL_COUNT=1
FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT=0
FRANK_COMMAND14_EVIDENCE_FATAL_PROTOCOL_COUNT=0
FRANK_COMMAND14_EVIDENCE_FATAL_TRANSPORT_COUNT=0
FRANK_COMMAND14_EVIDENCE_FATAL_SERVICE_BOUNDARY_COUNT=0
FRANK_COMMAND14_EVIDENCE_FATAL_OPERATING_SYSTEM_COUNT=0
FRANK_COMMAND14_EVIDENCE_CLASSIFICATION=protocol
FRANK_COMMAND14_EVIDENCE_HOST_STATUS=pass
FRANK_COMMAND14_EVIDENCE_HOST_RECOVERY=no-target-change
```

The owner then powered the Pod off. No retry ran.

## Proven Result

The retained bounded journal contained exactly one occurrence of the reviewed
poll token:

```text
FRANK_READ_ONLY_POLL_FAILURE=FrankProtocolError:command14-protocol-invalid
```

None of the other five reviewed failure tokens occurred. This proves that one
command-14 exchange reached the local protocol layer and was rejected as a
protocol response. It also excludes the classifier-recognized transport and
fatal categories from the retained bounded evidence.

It does **not** identify which strict response check rejected the payload.
The broad token covers framing size, encoding, line/key shape, required or
unknown keys, and value validation. It does not reveal the lost volatile
status-document shape, raw response, field values, or hardware state.

## Offline Comparison

The repository parser and the pinned Free Sleep reference agree on:

- `14\n\n` as the request;
- two newline bytes as the message boundary; and
- the ten required status field names.

The repository parser intentionally adds stricter checks that the public
reference does not establish as wire invariants, including exact unknown-key
rejection, canonical integers, bounded levels and durations, and bounded
hexadecimal settings. A second public implementation contains a ten-field
example matching the repository fixture. These facts narrow the problem to
the response validator but do not select the failed check.

Do not relax a safety or privacy check based only on this comparison. The
next candidate must expose a fixed, identity-free rejection category from
the already bounded parser while continuing to discard the response itself.

## Boundary

- Raw evidence remains protected on the powered-off Pod.
- No raw response, journal line beyond the already allowlisted token,
  identity, timestamp, hostname, field value, or target path crossed SSH.
- This result authorizes no power, SSH, command-14 retry, service operation,
  deployment, UART/I2C action, backup access, or Home Assistant change.
- A later retry requires an offline-reviewed diagnostic change and fresh
  owner authority.
