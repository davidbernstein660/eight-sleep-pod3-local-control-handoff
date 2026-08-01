# Pod 3 Command-14 Protocol Diagnostic — Offline Review Record

Date: 2026-08-01

Status: independent review PASS through `d6aa709`; Pod off; no live authority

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

Current candidate artifact hashes:

| Artifact | SHA-256 |
|---|---|
| `scripts/pod3_frank_local_control.py` | `255c291f9400301b9aecf6c201d19e89e47a276a5893270ad35c3f2949c4b1ba` |
| `scripts/run_pod3_frank_read_only_service.py` | `59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155` |
| `scripts/run_pod3_frank_installed_command14_once.sh` | `bbe88d0ef2952585e010374cf27c212e7973542d6eb7da5494d853ae5344aa8e` |
| `scripts/run_pod3_frank_installed_command14_once.py` | `3f0669f187b7713d6d2fbcea09316e8270c4e3d36ca9af9bc05150963caf140c` |

Local results before independent review:

- five-module focused suite: 69 tests, PASS;
- complete suite: 620 tests, PASS;
- generic systemd-247 verifier: PASS;
- manifest: 390/390, PASS;
- target modules parse with the Python 3.9 grammar;
- shell syntax: PASS; and
- diff whitespace check: PASS.

## Independent Review

Independent review of `8a1e1a6..fffa3cc` returned PASS. The reviewer
reproduced 69 focused tests, the 620-test full suite, the 390-entry manifest,
the systemd verifier, and the clean diff. The review independently verified
the closed reason mappings, status shapes, retry semantics, same-run
freshness, exact artifact pins, success condition, and retired-runner
boundary.

The result identifies a protocol-layer rejection. It does not directly retain
the volatile status document and therefore does not prove that a particular
four- or five-key document was present at the instant of transaction
inspection.

The reviewer identified two non-blocking regression gaps:

1. the transaction's literal nineteen-reason set was not tied mechanically to
   the core's eighteen protocol reasons; and
2. the two target-executed Python sources lacked explicit Python 3.9 grammar
   and deferred-annotation guards.

The narrow offline follow-up adds those three tests. It does not alter the
core parser, bridge, accepted response shapes, retry decisions, control
surface, or live procedure. The two source guards require both Python 3.9
grammar compatibility and `from __future__ import annotations`. The
transaction test derives the expected nineteen values from
`PROTOCOL_ERROR_REASONS` and compares them with the exact embedded shell
literal.

Follow-up local results:

- five-module focused suite: 72 tests, PASS;
- complete suite: 623 tests, PASS;
- generic systemd-247 verifier: PASS;
- manifest: 390/390, PASS;
- shell syntax and diff whitespace checks: PASS.

## Targeted Follow-Up Review

Independent review of `fffa3cc..d6aa709` returned PASS with no new findings.
The reviewer reproduced the 72 focused tests, 623-test full suite, 390-entry
manifest, systemd verifier, shell syntax check, and clean diff. The remote
branch head matched the reviewed commit exactly.

The reviewer then mutation-tested the guards rather than relying on their
green baseline:

- adding a core reason without changing the shell failed;
- removing a shell reason failed;
- removing deferred annotations from either target source failed; and
- adding a Python 3.10-only match statement to either target source failed.

Together with the unmodified baseline, all seven cases behaved correctly.
The reviewer also recomputed the changed shell pin and confirmed that the
only production-source change was two inert test-anchor comments plus that
pin update. Both previously identified gaps are closed. Review and merge
still grant no live authority.
