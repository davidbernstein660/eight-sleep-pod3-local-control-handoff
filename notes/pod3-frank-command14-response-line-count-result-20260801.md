# Pod 3 Command-14 Response-Line-Count Result

Date: 2026-08-01

Status: two live results recorded; bounded line-shape diagnostic candidate;
Pod off; no live authority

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

The next candidate makes no further acceptance change. It replaces the broad
`response-line-count` reason with four fixed, identity-free categories:

```text
response-line-count-high
response-line-empty-leading
response-line-empty-trailing
response-line-empty-interior
```

The existing core-to-shell reason-set invariant covers the expanded set.
Each category has a deterministic parser test. One later reviewed run can
therefore distinguish the structural cause without returning line counts,
keys, values, response bytes, or any other payload content.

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
| `scripts/pod3_frank_local_control.py` | `bcb158ef1bcdd8d04e22f99405d7be87d4bc224a85c901e9945c7db324969f5e` |
| `scripts/run_pod3_frank_read_only_service.py` | `59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155` |
| `scripts/run_pod3_frank_installed_command14_once.sh` | `5d4269ca465c4ea9e4e4d2c5e60056af4cc436c014a12626b01fb676b6334427` |
| `scripts/run_pod3_frank_installed_command14_once.py` | `7ebac428fbce620e97b7c58523678b8289c3b54b8e15db6adedcf9c2f2ef4098` |

Local verification:

- five-module focused suite: 74 tests, PASS;
- full suite: 625 tests, PASS;
- generic systemd-247 verifier: PASS;
- target shell syntax: PASS; and
- diff whitespace check: PASS.

## Boundary

- Raw response bytes and protected evidence remain inaccessible.
- The diagnostic candidate changes no parser acceptance decision, key, value,
  range, or control command.
- Review grants no power, SSH, service, command-14, UART, I2C, or Home
  Assistant authority.
- After one quick independent review and merge, the owner may separately
  authorize one bounded shape-diagnostic transaction.
