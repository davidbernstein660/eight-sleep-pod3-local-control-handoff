# Pod 3 Frank Command-14 First Live Result

Date: 2026-08-01

Disposition: **FAILED CLOSED at `first-status`; cleanup passed; the owner
confirmed the Pod fully powered off; no retry authority**

## Reviewed And Authorized Object

The branch was fast-forwarded into `main` at
`b2ce1aec98b4197a14088b9b8753b9e1b2b47130`. The command-14 implementation
was independently reviewed at `6b81c56`; the later commit changed only
documentation and its independent review also returned PASS.

Before execution:

- all three local artifact hashes, the 382-entry manifest, the owner key and
  agent identity, and passwordless host sudo passed;
- the live Pod presented the exact previously pinned three-key SSH
  serialization;
- a separately bounded read-only SSH preflight found the four exact installed
  custom units static and inactive, the fifth namespace-probe unit absent,
  no candidate-name collision or external enablement symlink, both stock
  control units masked and inactive, and no stale transaction path or marker;
- the owner reconfirmed the Firewalla WAN/vendor block, restricted TCP 8822
  access, and an independently operable upstream smart plug; and
- the owner completed the cold power cycle and authorized one execution.

The exact host invocation was:

```text
sudo -n env SSH_AUTH_SOCK=<existing-agent-socket> python3 -B \
  scripts/run_pod3_frank_installed_command14_once.py \
  --execute-one-reviewed-installed-command14
```

The socket value and all private identity material remain outside Git.

## Exact Allowlisted Result

The single invocation returned status 1 after approximately 36 seconds:

```text
FRANK_COMMAND14_STATUS=failed
FRANK_COMMAND14_LAST_STAGE=first-status
FRANK_COMMAND14_FAILURE=no-fresh-inactive-command14-status
FRANK_COMMAND14_STOP=pass
FRANK_COMMAND14_EVIDENCE=retained-bounded
FRANK_COMMAND14_OBSERVED_INACTIVE=no
FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=unknown
FRANK_HOLD_HELPER_INVOKED=no
FRANK_COMMAND14_RECOVERY=power-off-required
FRANK_COMMAND14_CLEANUP=pass
FRANK_COMMAND14_STAGE_CLEANUP=pass
FRANK_COMMAND14_HOST_STATUS=failed
FRANK_COMMAND14_HOST_REASON=remote-transaction-failed
FRANK_COMMAND14_HOST_RECOVERY=power-off-required
```

No retry ran. The owner used the smart plug and confirmed every Pod LED dark.

## What This Proves

Reaching `first-status` proves every earlier transaction gate passed:

- the target root and p3-unmounted checks;
- staging, metadata, installed-state, stock-input, and candidate hash gates;
- atomic installation of the reviewed core and bridge;
- marker creation and the fixed PCAL initializer;
- runtime `active/exited`, hardware `active/exited`, bridge
  `active/running`, and Frank `active/running`; and
- a positive live bridge main-PID check after systemd readiness.

This is the first successful Frank start under the custom stack. It is not a
successful command-14 observation.

The 30-second loop did not see a status document satisfying all of its
requirements: direct root-owned mode-0600 regular file, exact schema 2,
`available=true`, sequence at least 2, same-run freshness, `priming=false`,
and both durations zero. The terminal result deliberately does not
distinguish an absent/unavailable document, a protocol or transport failure,
bad metadata/schema, a stale/unsequenced document, or a live non-inactive
status. Do not select among those causes without the retained evidence.

The runtime-boundary stage was not reached. Therefore this run did not prove
Frank's `/dev/i2c-1` descriptor count, owner-state invisibility, or a live
inactive command-14 result.

## Containment And Persistent State

The transaction reported successful stop, marker removal, transaction
cleanup, staging cleanup, and bounded evidence retention. It never invoked
the reset-hold helper. The final smart-plug power-off restores the required
cold hardware boundary independently of service state.

The transaction intentionally does not roll back the atomically installed
reviewed core and bridge. The next target preflight must therefore expect
their reviewed hashes. Protected evidence remains at:

```text
/etc/eight-local/private/command14-evidence/latest-journal.log
```

That raw file may contain private runtime detail. Do not paste it into an AI,
print it to an ordinary terminal, or commit it.

## Next Boundary

Keep the Pod powered off. The consumed authorization grants no retry,
diagnostic boot, SSH session, service action, or evidence retrieval.

Result recording commit `f741194` received independent review PASS. The next
work remains offline: independently review the fixed-output classifier
described in
`notes/pod3-frank-command14-evidence-classifier-review-20260801.md`.

The run's status document lived only in `/run` and was not retained, so the
classifier must report its shape as `not-retained`. It reports bounded counts
of only already-allowlisted bridge failure tokens and permits
`indeterminate`. Classifier commit `3df372f` received independent review PASS.
Only its validated fixed output may cross a later separately authorized SSH
boundary; the raw evidence file may not. An indeterminate result proves no
alternative cause. A retry remains blocked until the failure is established
and any correction independently passes review.
