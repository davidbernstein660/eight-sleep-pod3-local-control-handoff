# Pod 3 Command-14 Response-Line-Count Result

Date: 2026-08-01

Status: two failed live results recorded; bounded-extension repair later
reviewed and validated; Pod off; no live authority

## Authority And Execution

The owner authorized one attended transaction from merged `45dd6ab`, confirmed
the Firewalla vendor/WAN block, restricted TCP 8822 path, and smart-plug
readiness, then powered the Pod on.

The first host invocation omitted the existing SSH agent socket from the
root environment. It failed locally before SSH with
`local-preflight-failed` and `not-required-preactivation`. It performed no
Pod staging, marker, service, UART, or I2C action. The still-unused authorized
transaction then ran with the previously reviewed invocation that explicitly
passes the existing `SSH_AUTH_SOCK`.

## Exact Allowlisted Result

```text
FRANK_COMMAND14_HOST_STATUS=failed
FRANK_COMMAND14_HOST_REASON=remote-transaction-failed
FRANK_COMMAND14_HOST_RECOVERY=power-off-required
FRANK_COMMAND14_STATUS=failed
FRANK_COMMAND14_LAST_STAGE=first-status
FRANK_COMMAND14_FAILURE=no-fresh-inactive-command14-status
FRANK_COMMAND14_STOP=pass
FRANK_COMMAND14_EVIDENCE=retained-bounded
FRANK_COMMAND14_OBSERVED_INACTIVE=no
FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=unknown
FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=protocol-response-line-count
FRANK_HOLD_HELPER_INVOKED=no
FRANK_COMMAND14_RECOVERY=power-off-required
FRANK_COMMAND14_CLEANUP=pass
FRANK_COMMAND14_STAGE_CLEANUP=pass
```

The transaction reached the same `first-status` boundary, but the new fixed
diagnostic localized rejection to the parser's line-count/empty-line gate.
No status was accepted. The later Frank `/dev/i2c-1` descriptor boundary was
not reached. Stop, protected evidence retention, marker cleanup, and staging
cleanup passed. No retry ran. The owner powered the Pod off.

## Narrow Compatibility Finding

The current parser accepts at most sixteen nonempty lines. Its AF_UNIX frame
reader removes the first `\n\n` separator and retains later bytes for the next
response.

The pinned Free Sleep reference uses the same `\n\n` separator and splits
status text on single newlines. A plausible and now deterministically
reproduced sequence is:

1. Frank newline-terminates the last status line and also appends the
   two-newline message separator;
2. the first read consumes two of those three newline bytes and parses;
3. one newline remains buffered; and
4. the next status payload begins with that framing residue and fails the
   repository's `any(not line)` gate.

This sequence fits the exact live category and the polling lifecycle, but it
is an inference because no response bytes or volatile status document were
retained.

The candidate accepts exactly one leading LF as framing residue, then applies
the unchanged response-size, sixteen-line, nonempty-line, delimiter, exact
known-key, duplicate-key, type, range, settings, identity, and privacy gates.
A second leading LF still fails with `response-line-count`. It does not
accept an unknown field or malformed value.

A deterministic two-response socket test sends each body with one final
newline before the normal `\n\n` separator. The old code accepts the first
response and rejects the second; the candidate accepts both. Separate parser
coverage proves exactly one leading LF is accepted and two are rejected.

## Validation Result

After independent review PASS and merge at `2e7ceea`, the owner authorized
one validation transaction and powered the Pod on. The exact allowlisted
result matched the block above, including:

```text
FRANK_COMMAND14_LAST_STAGE=first-status
FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=protocol-response-line-count
FRANK_COMMAND14_STOP=pass
FRANK_COMMAND14_CLEANUP=pass
FRANK_COMMAND14_STAGE_CLEANUP=pass
```

The one-leading-LF compatibility change was therefore insufficient for this
Pod. That does not establish whether the remaining condition is a second
leading blank, a trailing blank, an interior blank, or more than sixteen
lines. No status was accepted, the I2C boundary was not reached, no retry ran,
and the owner powered the Pod off.

The next diagnostic candidate made no acceptance change. It replaced the
broad `response-line-count` reason with four fixed, identity-free categories:

```text
response-line-count-high
response-line-empty-leading
response-line-empty-trailing
response-line-empty-interior
```

The existing core-to-shell reason-set invariant covers the expanded set.
Each category has a deterministic parser test.

## Offline Deduction And Repair

Independent review of the four-way diagnostic at `f740a25` differential-tested
337 systematic and randomized payloads and found zero acceptance mismatches.
All 67 changed outcomes were reason refinements of the old broad rejection;
the reviewer returned PASS.

A further powered shape run is unnecessary. The reviewed source establishes
the remaining category without inspecting response content:

1. `_read_response()` returns the bytes before the first `\n\n`;
2. a returned nonempty payload therefore cannot begin with `\n\n` or contain
   an interior `\n\n`;
3. a payload cannot end in LF because that LF and the first separator LF
   would form an earlier `\n\n` boundary; and
4. after the merged parser removes exactly one leading framing LF, the three
   empty-line categories are therefore unreachable for a live frame.

The repeated live `response-line-count` rejection consequently crossed the
sixteen-line ceiling. More than sixteen nonempty lines also cannot fit the
ten required plus three known optional keys without either duplicates or
extension fields. Merely raising the line ceiling would therefore expose the
same response to the next exact-unknown-key rejection rather than repair the
compatibility boundary.

The current candidate makes that boundary extension-safe and bounded:

- the unchanged total response bound is 4096 bytes;
- the line ceiling is 64;
- all ten required fields remain mandatory and strictly parsed;
- all three known optional fields retain their existing validation;
- every key must retain the existing ASCII shape and be unique, including
  discarded extension keys;
- each unknown extension value is capped at 512 UTF-8 bytes; and
- unknown extension names and values are not stored in `FrankStatus`, emitted
  as diagnostics, or published in the bridge status document.

The candidate does not weaken booleans, integer formats or ranges, settings,
sensor-label privacy, framing, delimiters, duplicate detection, freshness,
sequence, or inactive-state acceptance. An oversized extension produces the
new fixed identity-free reason `extension-value-size`; the core-to-shell
reason-set invariant covers that replacement.

Pinned public references:

- Free Sleep message framing:
  `server/src/8sleep/frankenServer.ts` and
  `server/src/8sleep/messageStream.ts` at
  `dc0c710f2800a7b6c0e3356abd5c5c166e0a36e1`;
- Free Sleep status parsing:
  `server/src/8sleep/loadDeviceStatus.ts` at the same commit; and
- ninesleep ten-field example:
  `src/main.rs` at `f0348cfd02669da0dd8bf871f67879ce61f1b6f0`.

## Candidate Verification

| Artifact | SHA-256 |
|---|---|
| `scripts/pod3_frank_local_control.py` | `aac38f63ea932989edda576715cf8f878566973a0d76f1cc066e809bbf149da8` |
| `scripts/run_pod3_frank_read_only_service.py` | `59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155` |
| `scripts/run_pod3_frank_installed_command14_once.sh` | `2e99cb5a05dc8cef1606687b7650841b0533a7b3bc41961d83e496fa3486a8aa` |
| `scripts/run_pod3_frank_installed_command14_once.py` | `5106b0a0450fd6a6f2c8ab32b68d94a037177d9b3373b95a6a9e33e1d9ffc5fd` |

Local verification:

- five-module focused suite: 75 tests, PASS;
- full suite: 626 tests, PASS;
- generic systemd-247 verifier: PASS;
- target shell syntax: PASS; and
- diff whitespace check: PASS.

## Boundary

- Raw response bytes and protected evidence remain inaccessible.
- The candidate intentionally accepts only bounded, structurally valid
  extension fields; it never retains or emits their names or values.
- Known fields, values, ranges, privacy filtering, inactive-state acceptance,
  and control commands remain strict and unchanged.
- Review grants no power, SSH, service, command-14, UART, I2C, or Home
  Assistant authority.
- Independent review later returned PASS at `09f601e`; the merged validation
  result is recorded separately in
  `notes/pod3-frank-command14-success-result-20260801.md`.
