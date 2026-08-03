# Frank Control Commissioning Candidate — 2026-08-01

## Boundary

The Pod is off. This is an offline candidate for one later, separately
authorized attended session. It grants no authority to power the Pod, open
SSH, install files, create markers, operate services, touch UART/I2C, send a
control, contact the production broker, or change Home Assistant.

The purpose is to avoid the prior one-bit-per-boot diagnostic loop. One
fixed transaction performs the final read-only baseline, deployment,
non-actuating topology qualification, independent e-stop qualification,
one minimal expiry observation, broker/service checks, and complete teardown.
Only a full exact PASS creates the boot activation link.

## Fixed Host Inputs

The host wrapper accepts only
`--execute-one-reviewed-frank-control-commission`. It source-pins and reuses
the prior reviewed command-14 SSH/key/known-hosts boundary, then pins the
target transaction and its exact 31-artifact inventory.

Two deployment files must be prepared outside Git at:

```text
/home/ubuntu/Downloads/pod3-mqtt-control/config.json
/home/ubuntu/Downloads/pod3-mqtt-control/credentials.json
```

The directory must be UID/GID 1000 mode `0700`; both files must be UID/GID
1000 mode `0600` and canonical JSON ending in one newline. Their exact
schemas are:

```json
{"broker_host":"<stable RFC1918 IPv4>","broker_port":1883}
```

```json
{"password":"<20-to-128-character private value>","username":"eight-local-pod3"}
```

The password remains only in the protected local file, the encrypted SSH
stdin archive, transient root-only target staging, and the installed
root:`eight-local-mqtt` mode-`0640` credential file. It is never printed,
committed, placed in argv, or converted to a hash in the remote bootstrap.
The Home Assistant-side account and exact ACL must be prepared separately;
no HA change is part of this transaction.

The sanitized broker ACL source of truth is
`docs/frank-mqtt-ha-acl-manifest-v1.json`. It defines access from the
`eight-local-pod3` broker account's perspective: four exact read/subscribe
topics and twenty-three exact write/publish topics, with no wildcards. A
repository test derives all 27 topics from the reviewed production contract
and checks direction, QoS, retain, discovery, and subscription semantics.
The artifact SHA-256 is
`9b1827553663e001f71a7f235cc751f37d1645a1ac417f401f9eb88ee8ca404f`.
The broker account is distinct from the target Linux service account
`eight-local-mqtt`.

The host wrapper is the only consumer of the two source files above. During
an authorized transaction it installs them on the Pod as
`/etc/eight-local/mqtt-control/config.json` and
`/etc/eight-local/mqtt-control/credentials.json`. The target directory is
root:`eight-local-mqtt` mode `0750`; both files are
root:`eight-local-mqtt` mode `0640`. The unprivileged
`run_pod3_frank_mqtt_service.py` process running as Linux account
`eight-local-mqtt` consumes them. Neither JSON object carries an embedded
schema key: its exact key set is the versioned schema, duplicate or unknown
keys fail closed, and the host and target independently validate it.

The two agents do not need a shared filesystem, but the same secret must
reach the broker account and the host-side `credentials.json` through an
owner-approved secret channel. Acceptable mechanisms are an existing
authenticated encrypted file transfer or an owner-mediated password manager.
Chat, Git, issue text, command-line arguments, and ordinary terminal output
are forbidden. Do not generate the production secret until that channel and
the stable broker address are confirmed.

Those prerequisites are now owner-confirmed, and the HA agent's read-only
cutover preflight reported PASS. The sanitized disposition is
`notes/pod3-ha-mosquitto-cutover-preflight-20260801.md`. It does not grant
broker provisioning authority. The broker cutover remains a separate,
owner-authorized operation before this Pod transaction may be considered.

## One-Boot Sequence And Abort Rules

Every phase is fixed. A failure stops the sequence; there is no automatic
retry.

1. **Platform preflight:** require slot-A root, unmounted P3, masked/inactive
   stock services, no vendor hardware owner, inactive custom units, and no
   activation marker or link. Failure occurs before custom activation.
2. **Final read-only baseline:** pin the currently installed command-14
   stack, create only its old marker, start its four units, accept one fresh
   sequenced fully inactive status, prove Frank alive across a non-vacuous
   descriptor scan with zero `/dev/i2c-1` descriptors, then stop only Frank
   and the bridge. Failure stops all units and removes the marker.
3. **Cold-state handoff:** retain the proven active runtime/hardware
   one-shots, atomically install the reviewed control stack, create the exact
   `eight-local-mqtt` sysusers identity and protected broker files, switch to
   distinct control/e-stop markers, daemon-reload, and adopt the still-active
   cold preparation. The hardware initializer is not run twice. A partial
   install remains marker-disabled and requires power-off plus review.
4. **Non-actuating lifecycle:** start watchdog/bridge/Frank, kill the bridge
   once and require both Frank peers to recover with new PIDs, then force
   repeated failure and require a visible bounded start-limit result before
   resetting and recovering the pair. Any mismatch stops the session.
5. **Independent e-stop:** require the reset-hold helper to succeed first
   while Frank is alive, again with bridge and Frank dead, and finally by
   killing the watchdog and observing its `OnFailure=` dispatch with both
   peer units down. Each safe hold is readback-confirmed and explicitly
   released only by the separate fixed release helper before continuing.
6. **Broker probe:** as the exact unprivileged service identity, authenticate,
   require MQTT `PINGRESP`, and disconnect. It publishes and subscribes to
   nothing. Failure occurs before actuation.
7. **Only actuation:** with MQTT still stopped, send exactly one left-side
   native `+1` set through the privileged IPC service. The fixed lease is 30
   seconds. Send status requests only, require a non-increasing countdown and
   a fully inactive zero state within 36 seconds, before the independent
   40-second watchdog. Any ambiguity attempts confirmed stop and the outer
   transaction dispatches the e-stop before teardown.
8. **MQTT service check:** start the adapter for five seconds, then stop it
   and require the privileged stop-all helper to confirm idle. Retained
   commands are rejected with the reviewed Retain-As-Published repair. Any
   uncertainty dispatches the e-stop.
9. **Boot enable:** only after all earlier checks, create the single
   `multi-user.target.wants/eight-local-frank-control.target` link and prove
   systemd reports it enabled. The e-stop remains deliberately uninstalled
   from the boot graph.
10. **Final teardown:** stop all ordinary custom units, retain at most 300
    journal lines in a root-only bounded evidence file, remove all target
    staging including credentials, and require an exact 20-line remote PASS
    plus two fixed host PASS lines. The owner then powers the Pod off.

If an actuation-capable phase fails, the transaction attempts the independent
e-stop before ordinary teardown. If stop, evidence retention, activation
cleanup, staging cleanup, SSH, or exact output validation is uncertain, the
only disposition is `power-off-required`. The upstream smart plug remains
the final fallback whenever software state is uncertain.

## Deliberate One-Way Transition

Deployment replaces the four old marker-gated unit files. The prior
command-14 runner expects `ENABLE_REVIEWED_FRANK_READ_ONLY`, while the new
units require `ENABLE_REVIEWED_FRANK_CONTROL`; it is not a fallback after
replacement. This is deliberate. The transaction runs the final known-good
read-only check before replacement and enables normal boot only after all new
qualification phases pass.

## Offline Verification

The candidate adds:

- `scripts/commission_pod3_frank_control_once.py`;
- `scripts/run_pod3_frank_control_commission_once.py`;
- fixed autonomous-expiry and broker probes;
- the sole installable control target and exact sysusers declaration; and
- focused artifact, flow, output, deployment-input, signal, systemd, probe,
  and failure-path tests.

The staging harness passes all six HUP/INT/TERM cases delivered to either the
outer PID or its process group with exact 129/130/143 exits, staging removal,
and no surviving transaction. The first full-suite run correctly failed four
new expiry tests because a separately reloaded enum could violate the IPC
module's exact type identity; importing `Side` through that same validating
IPC module fixed the candidate. After adding the explicit preactivation
ownership regression and the signal-harness synchronization fix, the current
full suite is 723/723.

Independent review of the exact candidate diff, including fault injection,
is required before the owner can decide whether to authorize the session.

## Independent Review Result

Independent review of
`324d9872d969cc3d7d00e66202a1172ecd3cf090` against merged base `376dae3`
returned PASS with no blocking defects or findings. The reviewer reproduced:

- 723 full-suite tests;
- 27 tests in its selected commissioning modules;
- 433/433 manifest entries;
- the generic systemd-247 verifier and a clean diff; and
- Python 3.9 grammar plus deferred annotations on all three new
  target-executed Python sources.

The review traced all eight requested focus areas: exact old-state hashes and
the cold handoff; activation ownership before mutation but not before the
absence gate; e-stop-before-teardown failure ordering; restart recovery and
bounded visible failure; the 30/36/40-second lease/probe/watchdog ordering;
credential metadata and unprivileged readability; boot enablement last; and
the corrected signal-cleanup pattern.

The reviewer also confirmed that the procedure encodes three e-stop
exercises and both restart claims as live gates. Those target-systemd and
I2C behaviors remain requirements to be executed by the later transaction;
the offline review did not itself contact the Pod or operate target systemd.

The per-phase abort criteria are already written above. A successful run
will leave the boot target enabled, so the first later normal power-on is a
separate watched event, not part of the commissioning authority. This PASS
approves the candidate code only. It does not merge the branch, supply broker
inputs, or authorize a powered session.

## Addendum 2026-08-02: Owned-Prime ACL Extension

After successful commissioning, the reviewed owned-prime feature extended
`docs/frank-mqtt-ha-acl-manifest-v1.json` with exactly three topics: one
read/subscribe command topic (`.../prime/command`), one non-retained
state write (`.../prime/state/active`), and one retained discovery write
(the prime switch config). The manifest now defines five exact reads and
twenty-five exact writes, still with no wildcards. The updated artifact
SHA-256 is
`8ad499d632eddb0566b432fb265c104e34bf22f623876719fbfa0045cd74be3a`.
The Home Assistant-side broker ACL must be extended to match before the
prime switch can operate; that remains a separate HA-side change.

## Addendum 2026-08-03: Water, Level-Step, And Mode-Surface ACL Extension

The reviewed water sensor, stock-scale level-step control, and the honest
off/auto climate mode surface extended
`docs/frank-mqtt-ha-acl-manifest-v1.json` by eight topics: two
read/subscribe level-step command topics, three non-retained state writes
(device-wide water level and the two per-side level-step states), and
three retained discovery writes (the water binary sensor and the two
level-step number entities).  The manifest now defines seven exact reads
and thirty-one exact writes, still with no wildcards.  The updated
artifact SHA-256 is
`c10c00eb8f2e07ed74582fbc568742b0cd87a59c5951d0579a2966267181a470`.
The Home Assistant-side broker ACL must be extended to match before the
new entities can operate; that remains a separate HA-side change.
