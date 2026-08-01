# Pod 3 Frank Command-14 Offline Hardening Review

Date: 2026-07-31

Review base: `90ceebf`

Status: gates 2–10 and 13 independently passed at `6b81c56`; no live authority

## Independent Review — 2026-08-01

Claude independently resolved `90ceebf..0504892`, reproduced the 50 focused
tests, 602-test full suite, systemd-247 verifier, 382-entry manifest, and clean
range diff, and returned PASS for gates 2 and 4–10.

Fault injection found one gate-3 defect in the generated staging bootstrap:
HUP, INT, or TERM delivered only to the outer shell PID could reach
`stage_cleanup` with status zero. With a genuinely blocking transaction,
independent local reproduction also showed that the outer shell and child
could remain alive.

The narrow follow-up:

- gives the outer layer separate HUP, INT, and TERM handlers returning 129,
  130, and 143;
- runs the remote timeout as an explicitly owned background process group;
- terminates and reaps that group before signal exit and from ordinary EXIT
  cleanup if it remains owned; and
- exercises all three signals under both direct-PID and outer-process-group
  delivery, requiring the exact nonzero result, complete stage/fixed-input
  removal, and no surviving transaction shell or worker.

The reviewer also recorded three non-blocking follow-ups that are deliberately
not mixed into the targeted gate-3 repair: removal/relocation of the retired
monolithic implementation's unreachable body, reconciliation of historical
key-derived hashes with `PUSH_SCOPE.md` wording, and clarification or
tightening of the pattern-based remote-output allowlist.

### Targeted Gate-3 Re-review

Claude independently reviewed `0504892..6b81c56` and fault-injected HUP, INT,
and TERM against both the outer bootstrap PID and its process group. All six
cases returned the exact 129/130/143 status in about 0.01 seconds, removed all
staged and fixed artifacts, and left no transaction or worker survivor.

The reviewer also checked the background-wait change outside the signal
cases: a clean transaction still returned zero, an ordinary status 7 still
propagated, and a TERM-ignoring child was killed after the configured
escalation interval and cleaned up. The staging module passed 13 tests, the
focused set passed 51, the full suite passed 603, the systemd verifier
reported PASS, and all 382 manifest entries verified. Gate 3 and the exact
procedure review in gate 13 therefore passed. No live authority follows from
this offline disposition.

## Scope

This change addresses `NEXT_PHYSICAL_STEPS.md` gates 2–10. It does not
contact the Pod, stage a live file, create the enable marker, operate a
service, touch UART/I2C, mount a drive, power-cycle hardware, or issue an
actuator request.

The selected chain is:

1. `scripts/run_pod3_frank_installed_command14_once.py` reads three direct
   repository files through no-follow descriptors, verifies their reviewed
   hashes, builds a deterministic three-file USTAR archive, and owns a fixed
   SSH command and remote deadline.
2. Its generated bootstrap creates a fresh root-only directory under `/run`,
   extracts only the three regular files, verifies stage metadata and hashes,
   installs the two candidates plus transaction at fixed paths, verifies them
   again, invokes the shell transaction, and removes both stage and fixed
   inputs on every exit.
3. `scripts/run_pod3_frank_installed_command14_once.sh` owns all marker,
   service, observation, evidence, and teardown behavior.
4. `scripts/run_pod3_frank_read_only_service.py` remains command-14-only. Its
   status schema now includes a sequence and same-boot monotonic generation
   time, and its failure logs expose only fixed exception classes/reasons.

The historical monolithic installer is not reused. Its exact execution token
now returns a retirement result before any platform access.

## Acceptance Mapping

1. Cleanup and evidence ordering: the exit owner stops all four custom units
   and removes the marker before bounded journal collection. Stop, unit-show,
   journal, remote transaction, and SSH work all have external deadlines.
2. Signals and marker: cleanup is armed before marker creation. HUP, INT, and
   TERM have explicit 129, 130, and 143 outcomes and use the same teardown.
3. Atomic install: both candidates are copied and verified in the destination
   filesystem before verified `mv` replacement and post-install hash checks.
4. Pins: the transaction verifies the known historical or reviewed installed
   core/bridge, four retained helpers, four custom units, three stock inputs,
   and both candidates. The host staging owner pins the transaction and both
   candidates, verifies them before upload and again after remote staging,
   and is itself covered by the repository commit and manifest.
5. Process/descriptor proof: Frank must have one exact live `MainPID`, the
   stock executable, an accessible `/proc/$pid/root`, an existing fd
   directory, at least one readable descriptor, and zero descriptors with the
   `/dev/i2c-1` character-device identity. PID, liveness, executable, and unit
   state are rechecked after the descriptor and bridge checks.
6. Fresh inactive status: all four units must have exact active substates.
   The bridge PID is fixed across the status observation. The status file is
   opened no-follow, must be root-owned mode 0600, must use the exact schema,
   must have sequence at least two, must be generated after this transaction
   started and no more than 15 seconds ago, and must report `priming=false`
   with both durations zero.
7. Bridge diagnostics: protocol, transport, service-boundary, and operating
   system errors map to fixed identity-free reasons. Exception text and
   status values are not logged by the new paths.
8. Evidence: the exact root-only evidence parent/directory/file metadata is
   checked before activation. Raw journal output is capped by line count,
   file size, and time, written mode 0600 below a mode-0700 directory, and
   never copied to terminal output. Terminal output accepts only fixed
   `FRANK_*` key/value lines.
9. Teardown: success and failure both stop all four units, remove the marker,
   verify `inactive/dead`, remove staged inputs, and require a power-off after
   any activation because software teardown does not restore PCAL state.
10. Executable tests: the host harness executes rendered transactions against
    synthetic systemd/process/device fixtures. It covers success, staged
    tamper, historical and reviewed retry states, preflight/hash/copy/start/
    status/process/descriptor/evidence/cleanup failures, all three signals,
    and successful teardown. The staging bootstrap is also executed locally
    for success and tamper cleanup.

## Deliberate Boundaries

- The accepted installed-state hashes are exactly the historical target
  hashes or this reviewed candidate's hashes. This permits a cold retry after
  a prior attempt completed installation but later failed. Every accepted
  state is replaced and reverified before activation.
- A successful command-14 observation still requires power-off. `systemctl
  stop` cannot restore the hardware initializer's PCAL preimage.
- Protected raw evidence may contain private runtime detail. It must not be
  pasted into an AI or committed.
- The generic systemd-247 verifier remains offline syntax/order lint.
  Pod-specific unit-name collisions and external enablement links remain a
  later read-only live preflight item.
- The runner does not expose MQTT, Home Assistant, prime, level, duration,
  command 18, generic command, direct UART, or direct I2C control.

## Verification Required Before Review

Run:

```bash
python3 -B -m unittest \
  tests.test_run_pod3_frank_read_only_service \
  tests.test_run_pod3_frank_installed_command14_staging \
  tests.test_run_pod3_frank_installed_command14_once \
  tests.test_run_pod3_frank_read_only_commission_once
tests/verify_pod3_frank_systemd.sh
python3 -B -m unittest discover -s tests -p 'test_*.py'
sha256sum --check --quiet MANIFEST.sha256
git diff --check 90ceebf..HEAD
```

A local pass is necessary but does not complete the offline exit gate.
Independent review must resolve the exact commit range, rerun the executable
fault paths, and return PASS before `PROGRESS_LEDGER.md` may record gates
2–10 or 13 as complete.
