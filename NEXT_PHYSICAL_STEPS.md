# Next Physical Steps

## Current Boundary — 2026-08-01

**There is no authorized physical or Pod-side next step.**

All 13 offline exit gates are satisfied. Gates 2–10 and 13 passed independent
review at `6b81c56`; the earlier reviewed commits shown below cover gates 1,
11, and 12. This is readiness evidence, not live authority. Frank has not
successfully started and command 14 has not returned live status.

Until the owner grants fresh authority for the exact reviewed transaction, do
not power-cycle for commissioning, SSH to stage it, create its marker, start
any custom unit, mount a backup drive, attach J10, or execute the runner.

## Offline Exit Gate

Physical work remains blocked until all of these are true:

**Completed:** all 13 conditions below are satisfied by the reviewed commits
and verification recorded in `PROGRESS_LEDGER.md`. The list remains the
acceptance mapping for the reviewed transaction, not standing permission to
run it.

1. **Completed and independently reviewed at `5c64c2a`:** both passive Frozen
   capture tools verify descriptor identity/access, set
   raw mode, and flush input before the expensive post-open ownership scan,
   then start timing and hashing only after that flush; deterministic tests
   prove that scan sees raw mode with `ECHO` disabled, pre-raw CRLF input is
   excluded, post-flush CRLF bytes remain exact without echo, the clock starts
   after the flush, and a flush failure restores termios; all six former
   `time.sleep(0.05)` writer synchronizers in the two focused test modules
   have been replaced with test-controlled post-flush synchronization rather
   than retained as probabilistic exact-payload tests; metadata discloses
   post-raw `TCIFLUSH` without a discard count, the A-0 checker enforces it,
   and the accepted lack of a B-0 external checker is documented;
   `tests.test_capture_pod3_frozen_passive` and
   `tests.test_capture_pod3_frozen_application_passive` then pass together 50
   consecutive times, followed by five consecutive full-suite passes using
   `python3 -B -m unittest discover -s tests -p 'test_*.py'`;
2. the runner cleans up before evidence output and bounds stop/journal work;
3. signal and marker handling fail closed;
4. the core is installed by verified atomic rename and all stock/custom/staged
   artifacts are pinned;
5. Frank is proved alive immediately before and after a non-vacuous
   character-device descriptor scan;
6. the first status is fresh, sequenced, fully inactive, and produced while
   the correct unit substates remain ready;
7. bridge failures produce bounded identity-free reasons;
8. raw journals are retained only as protected bounded evidence and terminal
   output is allowlisted/redacted;
9. success and failure both have tested cleanup and teardown;
10. executable tests cover success, each failure stage, signals, missing/dead
   processes, stale status, blocked evidence output, and cleanup failure,
   replacing the current
   `test_success_is_explicit_and_leaves_services_active` assertion;
11. **Completed and independently reviewed at `6d94bea`:** the checked-in
    fixture contains only the pinned generic target set from
    Debian's systemd 247 package, with package provenance and license; the
    verifier returns a distinct nonzero failure when that fixture is absent;
    executable tests enforce that all five candidate units lack `[Install]`
    sections and that their explicit dependencies form a closed
    `eight-local-frank-*` subgraph;
12. **Completed and independently reviewed at `6d94bea`:** the systemd
    verifier reports `PASS`, not `SKIP`, against that generic graph; this is
    offline syntax/order lint and does not claim to detect Pod-specific name
    collisions or external live enablement links; and
13. **Completed and independently reviewed at `6b81c56`:** the exact code
    and procedure received PASS, including targeted fault injection of direct
    and process-group HUP, INT, and TERM delivery.

Gate 1 repaired offline capture correctness and removed the long known
kernel-echo window. It does not certify either helper as physically
receive-only or authorize its live reuse. The other six manual-termios paths
listed in `docs/frank-local-control-plan.md` remain quarantined by a
self-maintaining repository policy test and require separate repair and
review before any future execution or integration.

## Future Command-14 Commissioning Sequence

After the offline exit gate, and only with fresh owner authority:

1. verify the reviewed Git commit and staged artifact hashes, then read-only
   list the live `eight-local-frank-*` unit files to exclude a name collision
   or unexpected enablement link that the generic offline fixture cannot
   detect;
2. reconfirm the Firewalla WAN block and independently switchable upstream
   smart plug;
3. power the Pod off and then on to restore the exact cold PCAL preimage;
4. run one attended command-14-only transaction;
5. require a fresh status with `priming=false` and both durations zero;
6. require Frank alive and ready with no `/dev/i2c-1` character-device
   descriptor before and after the scan;
7. retain protected raw evidence and a separately safe redacted summary;
8. stop all four custom units, remove the marker, and prove the stopped state
   even after a successful observation; and
9. power the Pod off after teardown because stopping services does not restore
   PCAL hardware state.

Any failed gate stops the transaction, performs the same cleanup, and requires
power-off before diagnosis or retry. Evidence collection must never delay
cleanup. The smart plug is the final stop when software state is uncertain.

The transaction is command-14-only, not physically read-only. It may update
the installed core, write the marker and PCAL, start Frank, and use both UARTs,
but it must issue no prime, level, duration, command-18, or other actuator
request.

## Work After Command 14

1. Implement positively confirmed side stop, a separate root I2C e-stop unit,
   smart-plug escalation, corrected Frank/bridge restart behavior, and
   liveness-renewed thermal leases no longer than 900 seconds.
2. Add a separate unprivileged MQTT adapter and native Home Assistant climate
   discovery. Release-1 `current_temperature` is explicitly the
   level-derived effective value, not a measurement; publish the native level
   separately.
3. Validate command 18 in a bounded attended test with independent reset and
   smart-plug fallback before exposing prime. Prime is not required for the
   initial climate entities.
4. Pursue measured display-only temperatures after the Frank baseline is
   stable. Inspect protected Frank evidence first. Then separately choose and
   review either a local raw-stream sink or an external RX-only J10 tap.

## J10 Boundary

The retained evidence identifies terminal 5 / pad B1 as Frozen-to-Linux
38400 8N1 traffic and terminal 9 / pad A4 as ground. The A-0 SoC-side capture
proved autonomous opcode-`0x41` left/right/heatsink measurements. This makes
J10 a strong receive-only candidate, not current authority.

Earlier J10 captures did not test a parallel receiver while Frank depended on
the line. Any later tap procedure must attach with Pod power off, omit the TX
wire, verify Frank and command 14 before capture, and stop immediately if the
SoC receive path changes. Do this only after an untapped command-14 baseline.

Do not revive the retired direct-UART actuation or prime path.
