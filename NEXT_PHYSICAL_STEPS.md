# Next Physical Steps

## Current Boundary — 2026-08-01

**There is no authorized physical or Pod-side next step.**

All 13 offline exit gates are satisfied. Gates 2–10 and 13 passed independent
review at `6b81c56`; the earlier reviewed commits shown below cover gates 1,
11, and 12. The first authorized transaction subsequently reached
`first-status` and failed because no fresh inactive command-14 status passed
the acceptance loop. Cleanup and evidence retention passed, no retry ran, and
the owner confirmed the final power-off.

The later classifier and exact-diagnostic authorities were also consumed.
After the resulting bounded-extension repair passed review at `09f601e` and
was merged at `99b2843`, one separately authorized validation transaction
passed: fresh inactive status accepted, response diagnostic `none`, checked
Frank `/dev/i2c-1` descriptor count zero, and complete teardown. The owner
confirmed final power-off. The Pod is off. No consumed authority grants
another boot or retry. Do not power the Pod, SSH to it, create a marker,
start any custom unit, mount a backup drive, attach J10, or execute the
runner.

The control/watchdog, e-stop topology, MQTT/Home Assistant adapter, and
Retain-As-Published correction are now complete offline and independently
reviewed. A single combined commissioning transaction exists only as an
offline reviewed candidate at `324d987`; independent review returned PASS
with no findings. The branch is not merged, the broker inputs are not
resolved here, and no live authority exists. Its presence does not modify
this boundary.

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
    executable tests enforce that the then-current five candidate units lack
    `[Install]` sections and that their explicit dependencies form a closed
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

## First Command-14 Commissioning Result

The reviewed sequence was executed once from merged `b2ce1ae`:

1. local hashes and the exact pinned host-key set passed;
2. the live unit-name collision and external enablement checks passed;
3. the owner reconfirmed Firewalla and smart-plug readiness and completed the
   cold power cycle;
4. all four custom units reached their required ready state;
5. no fresh inactive command-14 status passed within 30 seconds;
6. the later Frank `/dev/i2c-1` descriptor scan was not reached;
7. bounded protected evidence was retained;
8. all four units stopped and the marker and staged inputs were removed; and
9. the owner powered the Pod off and confirmed every LED dark.

The exact allowlisted result and its limits are in
`notes/pod3-frank-command14-first-live-result-20260801.md`. The terminal
failure class does not distinguish unavailable transport, protocol-invalid
traffic, or rejection of a present status document. Raw protected evidence
must not be pasted into an AI or committed.

Next, define and independently review an identity-safe, fixed-output
classifier for that retained evidence. **Completed and independently reviewed
at `3df372f`:** it reports exact reviewed failure-token counts, permits
`indeterminate`, and reports the lost volatile status shape only as
`not-retained`. The six counts are an accepted bounded outward channel.

The separately authorized classifier run completed from merged `8a1e1a6`.
SSH succeeded and the result contained one protocol-invalid poll token, zero
other recognized tokens, and classification `protocol`. The exact fixed
output and its limits are recorded in
`notes/pod3-frank-command14-evidence-classifier-live-result-20260801.md`.
No raw evidence crossed SSH, no retry ran, and the owner powered the Pod off.

The broad token does not identify which response validation check failed.
An offline candidate now adds fixed, identity-independent parser rejection
categories and a bounded same-run result path without changing parser
acceptance. Independent review returned PASS at `fffa3cc`; a narrow offline
follow-up adds the reviewer's reason-set drift invariant and Python 3.9
guards. Targeted review of `d6aa709` mutation-tested both guards and returned
PASS. The reviewed diagnostic is not live authority; its disposition record
must be reviewed and merged before the owner separately decides whether to
authorize another transaction. Do not use the broad classification as
authority to accept an unknown field or malformed value.

The separately authorized exact-diagnostic run from merged `45dd6ab` returned
`protocol-response-line-count`. The exact allowlisted output and boundary are
recorded in
`notes/pod3-frank-command14-response-line-count-result-20260801.md`.
The narrow offline candidate accepts exactly one leading LF as inter-frame
residue, keeps the sixteen-line and exact-key gates, and has deterministic
two-response coverage that fails on the old parser. Review passed and the fix
was merged at `2e7ceea`, but its one authorized validation returned the same
broad category. Cleanup passed and the owner powered off.

The four-way line-shape partition received independent review PASS at
`f740a25`, including a 337-payload differential corpus with zero acceptance
mismatches. A further powered shape run is unnecessary: the frame reader
returns only bytes before the first `\n\n`, so after the merged one-leading-LF
normalization it cannot deliver a leading, trailing, or interior empty line.
The repeated live broad rejection therefore crossed the sixteen-line ceiling.

The bounded-extension candidate accepts at most 64 lines within the unchanged
4-KiB response bound. It continues to require and strictly parse every known
safety/status field, rejects duplicate or malformed extension keys, caps each
unknown extension value at 512 bytes, and neither retains nor exposes unknown
extension names or values. Independent review returned PASS at `09f601e`.

## Successful Command-14 Validation

The reviewed repair was merged and pushed at `99b2843`. One authorized
transaction then returned full host and remote PASS:

- one fresh, sequenced, schema-2 inactive status passed;
- `FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none`;
- `FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=0`;
- Frank remained alive across the descriptor boundary;
- the reset-hold helper was not invoked;
- stop, protected evidence retention, marker removal, staging cleanup, and
  host validation passed; and
- the owner confirmed the final power-off.

The exact allowlisted result and its limits are in
`notes/pod3-frank-command14-success-result-20260801.md`. This completes the
read-only command-14 baseline. It does not authorize actuation, positive
stop, an I2C e-stop, a renewable lease, MQTT, or Home Assistant deployment.

## Work After Command 14

Control-core Change A passed independent review and was merged at `fa939bb`:
the 900-second ceiling is enforced, and both failed-control recovery branches
require a fresh zero-duration command-14 confirmation. The MCU reports a
countdown, but the repository does not prove that expiry autonomously stops
actuation. Treat that as the first attended actuation-test requirement, not
as an established failsafe.

1. **Completed and independently reviewed at `58c0635`:** Change B adds a
   separately marker-gated root-only direct-I2C e-stop with no bridge/Frank
   dependency and mutual bounded bridge/Frank restart behavior. Review
   reproduced 27 PCAL/systemd/verifier tests, 17 retained command-14 runner
   tests, the 636-test full suite, and the 396-entry manifest, then returned
   PASS with no findings. These unit files remain undeployed; offline
   verification did not execute restart propagation on target systemd.
2. **Completed and independently reviewed at `95d4bf4`:** Block 1 adds
   arm-before-control state, a fixed 30-second MCU lease renewed only by a
   fresh confirmed client request, and a separate 40-second watchdog whose
   systemd failure edge invokes the e-stop. The later single attended
   procedure must first install and validate the independent e-stop and
   paired topology, exercise restart and start-limit behavior without
   actuation, prove the e-stop with the stack alive and dead, and only then
   test autonomous lease expiry at the smallest useful level. Review
   reproduced the 663-test suite, 17 retained transaction tests, 408-entry
   manifest, Python-3.9 gates, and systemd verifier and returned PASS. The
   implementation remains undeployed.
3. **Completed and independently reviewed at `14db575`:** Block 2 adds a
   separate exact-account,
   unprivileged MQTT adapter and native Home Assistant climate discovery.
   Release-1 `current_temperature` is explicitly the level-derived effective
   value, not a measurement; native levels, lease remaining, and fixed-slug
   faults are separate sensors. Broker loss clears renewal and attempts
   stop-all. A subsequent ephemeral real-Mosquitto run found that the
   subscription needed MQTT 5 Retain As Published to keep a newly published
   retained command recognizable on its first live delivery. The narrow
   one-byte option repair was merged at `376dae3`; independent review
   reproduced 29 focused tests, the 694-test suite, the 422-entry manifest
   and verifier, decoded the exact option bits, and returned PASS with no
   findings. Everything remains undeployed and grants no live authority.
4. Validate command 18 in a bounded attended test with independent reset and
   smart-plug fallback before exposing prime. Prime is not required for the
   initial climate entities.
5. Pursue measured display-only temperatures after the Frank baseline is
   stable. Inspect protected Frank evidence first. Then separately choose and
   review either a local raw-stream sink or an external RX-only J10 tap.

## Reviewed Combined Commissioning Candidate

The exact candidate at `324d987` received independent PASS. The reviewed
record is `notes/pod3-frank-control-commissioning-candidate-20260801.md`.
Only after the branch and disposition are merged and the protected broker
inputs are resolved may the owner separately decide whether to authorize one
combined powered session. That session is fixed to this order:

1. final read-only command-14 and zero-I2C-descriptor preflight using the
   currently installed stack;
2. same-boot cold-state handoff and atomic deployment;
3. non-actuating restart recovery and visible start-limit qualification;
4. e-stop proof with Frank alive, with bridge/Frank dead, and through
   watchdog failure;
5. authenticated no-publish MQTT broker probe;
6. exactly one left-side native `+1`, fixed 30-second lease with status-only
   polling to autonomous zero before the 40-second watchdog;
7. brief MQTT service start followed by positively confirmed stop;
8. boot-link creation only after all prior gates; then complete teardown,
   bounded evidence retention, staging removal, owner power-off, and result
   review.

Each phase has a prewritten abort. There is no automatic retry. Any
actuation ambiguity dispatches the independent e-stop before ordinary
teardown; any remaining uncertainty requires the smart-plug power-off. The
old read-only runner is deliberately unavailable after unit replacement, so
its final check occurs first. Production broker address, dedicated
credentials, and ACL must be supplied through the reviewed protected-file
contract before any authorization decision.

The canonical sanitized ACL artifact is
`docs/frank-mqtt-ha-acl-manifest-v1.json`. It is machine-checked against the
runtime and defines four exact read topics and twenty-three exact write
topics from the `eight-local-pod3` broker account's perspective, with no
wildcards. The target accepts only a stable numeric RFC1918 broker address;
the owner has now confirmed its Firewalla reservation. The owner also
confirmed KeePass as the encrypted handoff between the broker and protected
host input. The read-only HA cutover preflight reported PASS with
current-client preservation, exact ACL rendering, rollback, and
delivery-based positive/negative checks. It is recorded in
`notes/pod3-ha-mosquitto-cutover-preflight-20260801.md`.

The owner later authorized only that HA-side cutover. Its first invocation
failed hidden-input validation before broker contact. A separately
authorized invocation completed CONNECT/CONNACK, then returned `timeout`
while the independent observer returned only `delivery`. The HA agent
restored the exact prior options, disabled custom ACL activation, removed
the dedicated account, proved preserved-client recovery, and retained no
probe or Eight Sleep HA object. The Pod was not contacted.

The broad observer result did not retain enough bounded state to
differentiate an ACL fault from an expectation fault. Offline inspection
also found that the original protocol lacked a positive write-side batch
boundary after its denied-write attempts. The repaired
`scripts/probe_ha_mqtt_acl_delivery_once.py` sends one allowed availability
barrier after those attempts and refines its fixed failure reasons. A
matching HA observer must implement the barrier and persist bounded
identity-free phase/counter evidence. Both sides require offline review
before any new broker authority is considered.

The cutover stores only the locally derived password hash in add-on options
with `password_pre_hashed: true`; every ACL probe is non-retained, and
SUBACK/PUBACK alone is not acceptance evidence. Chat, Git, argv, and ordinary
terminal output remain forbidden for the plaintext credential. This HA-side
authority grants no Pod action.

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
