# Pod 3 Command-14 Protocol Diagnostic — Offline Review Candidate

Date: 2026-08-01

Status: offline candidate; independent review required; Pod off; no live authority

## Trigger

The reviewed fixed-output classifier ran once from merged `8a1e1a6` and found
one retained command-14 protocol-invalid poll token with zero counts in the
other five recognized categories. The result is recorded in
`notes/pod3-frank-command14-evidence-classifier-live-result-20260801.md`.

That token proves that one reply reached the protocol layer and was rejected,
but the bridge intentionally collapsed every parser rejection to the same
identity-free reason. It cannot distinguish response framing, key shape, or
value validation.

The public reference used by the original core agrees on request framing,
message termination, and the ten required field names. It is less strict than
the repository parser in several ways. That comparison makes strict-validator
incompatibility plausible but does not identify a failed check and does not
justify accepting any additional response.

## Candidate

The candidate preserves every existing parser acceptance and rejection
decision. It changes only how a rejection is represented after the response
has already failed closed.

`scripts/pod3_frank_local_control.py` gives every `FrankProtocolError` exactly
one fixed reason from this closed set:

```text
boolean-format
integer-format
integer-range
optional-value-size
response-bom
response-forbidden-byte
response-frame-size
response-line-count
response-size
response-utf8
sensor-label-shape
settings-hex
settings-shape
status-key-duplicate
status-key-missing
status-key-shape
status-key-unknown
status-line-delimiter
```

The exception contains no key name, field value, payload excerpt, byte count,
or identity. Constructing it with any other reason fails locally.

`scripts/run_pod3_frank_read_only_service.py` maps a rejected response to
`protocol-<fixed-reason>` and transport loss to `transport-failed`. It writes
that value only into the existing root-owned mode-0600 volatile status
document. Available status cannot carry a failure reason, and the broad
identity-free journal token remains unchanged.

`scripts/run_pod3_frank_installed_command14_once.sh` accepts only the exact
nineteen values above from an exact five-key unavailable status document with
the existing owner, mode, size, sequence, monotonic-time, and freshness gates.
It emits one additional allowlisted result:

```text
FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=<fixed-reason-or-none>
```

A protocol reason stops the transaction immediately and follows the existing
teardown, protected evidence, and power-off-required path. A transport reason
remains retryable through the existing 30-second window. Success requires an
exact available inactive status and
`FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none`; the host independently includes
that line in its exact-success set.

An unknown field is still rejected. No range, canonical-value, delimiter,
encoding, settings, identity, framing, inactivity, freshness, or process gate
is relaxed.

## Retired Runner Cleanup

The full suite exposed the maintenance defect previously identified during
independent review: the retired monolithic commissioning runner contained
roughly 900 unreachable implementation lines whose artifact pins still
tracked the live core and bridge.

The unreachable implementation and its historical implementation tests are
removed. Git history retains them. The path now contains only:

- the historical exact-token gate;
- fixed usage output for other arguments;
- the fixed retirement status for the old token; and
- no filesystem, identity, SSH, service, hardware, archive, or subprocess
  implementation.

Five replacement tests prove Python 3.9 parsing, exact usage and retirement
results, nonzero subprocess behavior, and the absence of retained live
functions/imports. This does not change the active installed-command14 path.

## Deliberate Limits

- This candidate does not diagnose the already completed run retrospectively.
- It does not retain or emit a command-14 response.
- It does not add a raw evidence path or expand the broad journal classifier.
- A fixed reason identifies the validator stage, not the raw cause or a safe
  correction.
- Review or merge grants no power, SSH, staging, service, command-14, UART,
  I2C, deployment, backup, broker, or Home Assistant authority.
- Any later live transaction requires a separately named reviewed commit and
  fresh owner authority.

## Local Verification

Candidate artifact hashes:

| Artifact | SHA-256 |
|---|---|
| `scripts/pod3_frank_local_control.py` | `255c291f9400301b9aecf6c201d19e89e47a276a5893270ad35c3f2949c4b1ba` |
| `scripts/run_pod3_frank_read_only_service.py` | `59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155` |
| `scripts/run_pod3_frank_installed_command14_once.sh` | `14b723097be44d4eb9c8eeca9a12362e8e8fedc6cd6741085d4a4787341a918d` |
| `scripts/run_pod3_frank_installed_command14_once.py` | `ae4b9040666c0f1ac037d79a5f42cd7013aa282fcdc5ac4b4c111112ade76552` |

Local results before independent review:

- five-module focused suite: 69 tests, PASS;
- complete suite: 620 tests, PASS;
- generic systemd-247 verifier: PASS;
- manifest: 390/390, PASS;
- target modules parse with the Python 3.9 grammar;
- shell syntax: PASS; and
- diff whitespace check: PASS.

## Required Review

Independent review should:

1. prove each existing parser rejection still rejects and maps to exactly one
   fixed identity-free reason;
2. verify arbitrary reason text cannot enter the status document or terminal
   output;
3. verify available status cannot carry a failure reason;
4. fault the transaction with protocol, transport, and arbitrary reasons and
   confirm same-run output, retry semantics, cleanup, and no raw disclosure;
5. verify success requires the new diagnostic to be `none`;
6. verify candidate and installed hashes are exact and retry baselines accept
   only the currently installed reviewed pair or this candidate pair;
7. verify the retired runner cannot reach any former implementation surface;
8. parse target Python with the Python 3.9 grammar; and
9. reproduce the focused suite, full suite, systemd verifier, manifest, and
   clean diff.

Suggested commands:

```text
python3 -B -m unittest \
  tests.test_pod3_frank_local_control \
  tests.test_run_pod3_frank_read_only_service \
  tests.test_run_pod3_frank_installed_command14_once \
  tests.test_run_pod3_frank_installed_command14_staging \
  tests.test_run_pod3_frank_read_only_commission_once
python3 -B -m unittest discover -s tests -p 'test_*.py'
tests/verify_pod3_frank_systemd.sh
sha256sum --check --quiet MANIFEST.sha256
git diff --check b668f96..HEAD
```
