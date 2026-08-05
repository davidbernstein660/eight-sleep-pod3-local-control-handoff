# Operations Runbook

This file owns **how to run anything against the Pod**. It exists so a
session that has lost all prior context can operate safely from the
repository alone. It grants no authority: every powered action still needs
fresh owner authorization.

Read `START_HERE.md` first for current state; this file assumes it.

## Roles

- **The owner** physically powers the Pod on and off, authorizes each
  powered action, and observes physical behavior (pumps, fans, water level,
  noise). An agent never assumes power state and never infers authorization.
- **This repository's agent** prepares offline work, runs the fixed host
  wrappers, and reports fixed identity-free output.
- **A separate Home Assistant agent** owns the broker, its ACL, and the HA
  configuration. It must never modify this repository, and this repository's
  agent must never modify the Home Assistant one.

## Host preconditions

Verify these **before** asking the owner to power the Pod on. A missing key
wastes a power cycle.

```sh
ssh-add -l                                             # the owner key must be loaded
ssh-add -T /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519.pub
sudo -n true                                           # passwordless sudo must work
```

If the agent has no identities, the owner must load the key themselves,
because it may prompt for a passphrase:

```sh
ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519
```

The grant is deliberately time-limited, so it lapses during long sessions.
Both `sudo` and `-E` matter for every wrapper: without `-E` the agent's
environment (including `SSH_AUTH_SOCK`) is dropped and the run fails locally
before reaching the Pod.

### Owner-held material that is not in this repository

Two things Pod access depends on live outside Git by design, and an agent
should never try to read, print, reconstruct, or back them up:

| Material | Working location | Owner's durable copy |
|---|---|---|
| Owner SSH private key | `/home/ubuntu/Downloads/pod3-key/` | Physical offline backup |
| Broker config and credentials | `/home/ubuntu/Downloads/pod3-mqtt-control/` | Owner's password manager |

Both are confirmed backed up by the owner. If either working copy is missing
— for example on a fresh machine or after a live session ends — say so and
ask the owner to restore it from their own backup. The repository pins only
hashes and paths, never contents. Losing the working copies costs Pod access
until they are restored; it does not cost any repository state.

### Offline archive on POD3BACKUP

The owner keeps an offline archive volume labelled `POD3BACKUP`, normally
unmounted.  It holds the irreplaceable device state — the eMMC clone, a
verified second compressed copy, the hardware region captures, and the dated
hardware bring-up evidence — plus a full-history bundle of this repository.

**After any deployment, write a fresh dated bundle.**  The existing one is a
point-in-time snapshot named for its date, so it goes stale the moment the
deployed commit changes:

```sh
sudo mount -o rw /dev/disk/by-label/POD3BACKUP /mnt/pod3backup
cd /path/to/eight-sleep-pod3-local-control-handoff
git bundle create /mnt/pod3backup/handoff-YYYYMMDD.bundle --all
git bundle verify /mnt/pod3backup/handoff-YYYYMMDD.bundle
sync && sudo umount /mnt/pod3backup
```

Rules for that volume:

- Mount read-only for inspection; mount read-write only to write an archive,
  and unmount immediately afterwards.  Unmounted is its documented custody
  posture.
- Verify a bundle by cloning it somewhere scratch and checking that
  `sha256sum --check MANIFEST.sha256` passes in the clone.  A written file is
  not evidence of a restorable one.
- **Never place the SSH private key or broker credentials there.**  The
  volume is unencrypted and already contains credentials and host keys
  recovered inside the eMMC image; the owner keeps those two secrets in a
  physical offline backup and a password manager respectively.
- Recovery story: the clone restores the Pod to stock, the bundle restores
  this repository with full history, and the repository's transactions
  rebuild the stack.  Keep all three current enough to hold that together.

## The update transaction — the normal way to deploy

This is the only routine powered procedure. It is **non-actuating**: it
stops the stack, installs the pinned artifact set over known baselines,
restarts, verifies one confirmed idle round-trip, stops again, and retains
bounded evidence. No pumps run.

```sh
sudo -n -E /usr/bin/python3 -B \
  scripts/run_pod3_frank_control_update_once.py \
  --execute-one-reviewed-frank-control-update
```

Sequence:

1. Confirm with the owner that the Pod is **cold powered off** and that they
   authorize one run.
2. Verify the host preconditions above.
3. Arm a launcher that waits for the Pod's SSH port, settles about sixty
   seconds after it appears (the stack needs to finish booting), then runs
   the wrapper. Launching before the settle produces a local failure that
   costs another power cycle.
4. Tell the owner to power on.
5. Report the exact allowlisted output.

A successful run ends `FRANK_CONTROL_UPDATE_STATUS=pass` with
`FAILURE=none`. Every run ends `RECOVERY=power-off-required`: the
transaction stops the stack, so the owner power-cycles afterwards to return
to normal operation.

**Expect a two-minute Home Assistant unavailability window after every
deployment.** The stack is stopped and stays down until the owner powers the
Pod back on. This looks identical to an outage in recorder data and has been
mistaken for one; tell the Home Assistant side when a deployment runs.

## Read-only evidence classification

```sh
sudo -n -E /usr/bin/python3 -B \
  scripts/run_pod3_frank_update_evidence_classifier_once.py \
  --run-reviewed-update-evidence-classifier
```

Streams a hash-pinned classifier to the Pod and returns only fixed bucketed
counts of keywords found in journal lines that are not this project's own
tokens. It stages nothing, changes nothing, and can run while the stack is
up. Note the retained evidence file is **per transaction** and is overwritten
by each deployment, so it only ever answers questions about the most recent
transaction window.

## Consumed authorities

The commissioning transaction
(`scripts/run_pod3_frank_control_commission_once.py`) and the read-only
command-14 runner are **historical**. Commissioning is one-shot and already
succeeded; do not run either against the current Pod. They remain in the
repository as reviewed provenance and because their pinned hashes anchor the
artifact chain.

## Changing code: the pin cascade

Artifact hashes are pinned in several layers, and a change to one source
ripples outward. After editing any deployed source:

1. Update `ARTIFACTS` pins in `scripts/update_pod3_frank_control_once.py`
   and `scripts/commission_pod3_frank_control_once.py`, and append the
   previously installed hash to that artifact's `BASELINES` entry so the
   next transaction may safely overwrite what is currently on the Pod.
2. `scripts/pod3_frank_local_control.py` is additionally embedded in the
   command-14 chain: its hash appears four times in
   `run_pod3_frank_installed_command14_once.sh`, whose hash is pinned in
   `run_pod3_frank_installed_command14_once.py`, whose hash is the SSH
   boundary pin in all three host wrappers.
3. Refresh `TRANSACTION_SHA256` in the two transaction wrappers.
4. Regenerate `MANIFEST.sha256`.
5. Run the full suite, the systemd verifier, `bash -n` on the shell
   transaction, and `git diff --check`.

Unit files under `systemd/` are deployable through the update transaction;
they are part of its artifact set.

## Verification commands

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py'   # full suite
tests/verify_pod3_frank_systemd.sh                        # generic systemd-247 gate
sha256sum --check --quiet MANIFEST.sha256                 # artifact manifest
bash -n scripts/run_pod3_frank_installed_command14_once.sh
git diff --check
```

## Reading a failure

All target output is a fixed allowlisted vocabulary; raw detail never
crosses the boundary. The pattern is
`native-<stage>-<class>`, where stage names the exact native exchange
(`duration-zero`, `level`, `lease`, `confirm`, `prime-start`,
`prime-confirm`) and class names the failure (`timeout`, `closed`, `io`,
`protocol`, `mismatch`). Other fixed tokens:

| Token | Meaning |
|---|---|
| `rate-limited` | Arrived before the minimum interval; retry later |
| `recovering` | The service is reconciling inherited state; retry later |
| `prime-active` / `thermal-active` | The other mode owns the Pod |
| `prime-session-limit` | The sixty-minute cap ended the session; a new owner action is required |
| `native-stop-confirmed` | A stop succeeded but confirmed late |
| `native-recovery-failed` / `native-failed` | Actuator state unknown; the service fails closed |

## Coordinating with the Home Assistant side

When a change affects the wire contract, hand over exactly:

1. the deployed code commit and its ledger record commit, plus confirmation
   that no `scripts/` or `systemd/` file differs between them;
2. the ACL manifest SHA-256 and its read/write counts, with the topic delta;
3. any changed entity semantics, called out explicitly;
4. stable discovery identities if new entities appeared.

If a change adds or removes topics, the Home Assistant broker ACL must be
extended to match **before** the new entities can work. Changes that touch
no topic, discovery payload, entity ID, conversion, or schema need no ACL
delta — say so explicitly, because the other side will ask.

## Hard-won lessons

Each of these cost a powered session or a live incident.

- **Every control operation needs a bounded confirmation settle.** This
  firmware's status document lags accepted commands. `stop_side` was the one
  operation without a settle, and because it is also the recovery primitive
  inside `set`, a succeeded stop reported as a failure and took the service
  down on every Off.
- **Never let one message end the session.** A rejected payload, an
  unparseable publication, or a failed command must drop only itself. Home
  Assistant number entities publish float-formatted values (`-3.0`), and an
  empty publication is the standard way to clear a retained topic; both once
  tore down the whole MQTT session.
- **Fail closed without dying.** Exiting the process drops the control
  socket and blanks every entity. Supervised in-place recovery reconciles
  under the same watchdog bound while keeping the session.
- **Test the real path.** Coordinator-level tests that construct command
  objects against a fake that always succeeds missed a bug that crashed
  every slider movement. Drive genuine payload bytes through the packet
  handler.
- **Match the reference client's wire form exactly.** Prime commands need
  the literal `empty` argument line; the bare form is silently ignored.
- **Reconcile time budgets whenever a duration changes.** A recovery window
  shorter than the lease it must outlast can never succeed.
- **Watch the clock difference.** This host runs UTC while the owner and the
  Home Assistant recorder report Pacific. Two deployment windows were
  reported as crash-restart cycles before the offset was applied.
