# Pod 3 Frank Read-Only Commissioning Runner — Focused Review

Date: 2026-07-31

Status: diagnostic delta reviewed `PASS`; runner retired for recovery after
its retry preflight rejected the installation preserved by its own cleanup

Live action while creating/reviewing the diagnostic delta: none. A later
authorized invocation reached only the preflight recorded below.

The original commissioning packet covered two requested changes:

1. hide all of `/etc/eight-local` from the bridge, hardware, and Frank
   service namespaces while leaving the runtime preparer's private identity
   access unchanged; and
2. replace the uncommitted commissioning orchestration with one repository
   runner whose inputs are hash-pinned and whose own bytes are covered by
   `MANIFEST.sha256`.

The original packet received `PASS` and its one attended authorization was
consumed. Commit `29bf4e3` then received `PASS` for the diagnostic-only
delta. Neither review grants new execution authority.

## Superseding Lifecycle Finding

One later authorized invocation of commit `29bf4e3` contacted the target and
returned:

```text
FRANK_COMMISSION_STAGE=preflight
```

with remote status 1 and empty stderr. It did not reach stage upload, marker
creation, hardware initialization, service start, Frank start, UART/I2C
access, or any command.

The cause is established from the runner and retained prior result. Its
failed-start cleanup intentionally stops the units and removes the marker
without uninstalling `/opt/eight-local`, the four unit files, or the private
identity tree. Its next preflight nevertheless requires the custom units to
be `not-found`, `/opt/eight-local` to be absent, and `/etc/eight-local` to
contain only `owner-access-state`. The runner therefore cannot retry the
state it creates.

The retry stopped before staging, so it also did not install the reviewed
diagnostic bridge. The target retains the earlier bridge hash
`598b3e00a328b002062feda3c7fe154b06ee3a865af62bd7c3cec64002c1d5dc`;
the repository candidate is
`887f5dae536cdfbd5d7640e7266e396c6cbd3063e79872312137caf889a523a9`.

Do not repair this by adding fresh/retry branches. The runner is retained
only as the historical one-time installation transaction. Installation and
repeatable operation are now separate:

1. the reviewed persistent installation already exists;
2. the next separately authorized action reads the bridge journal for the
   previous and current boot without writing or starting anything;
3. only if those journals are insufficient, a small separately reviewed
   bridge-only transaction may update the bridge script and start
   bridge/runtime; and
4. hardware/Frank startup remains a later, separately authorized action.

## Why The First Commissioning Attempt Stopped

The first commissioning attempt reached only its outer read-only preflight.
It found the expected root and p3-unmounted state, both stock control units
masked/inactive, no custom unit installed, `/opt/eight-local` absent, and
an existing root-owned `/etc/eight-local/owner-access-state`.

The uncommitted preflight incorrectly required the entire parent directory
to be absent. It exited before any write, upload, marker, hardware
initialization, service start, Frank process, UART/I2C access, or actuator
command. The existing owner-access file was not read.

## First Start Result

The corrected runner then reached the real start transaction:

- volatile runtime preparation: success;
- fixed PCAL hardware initialization: success;
- command-14 bridge: exit status 1 before readiness;
- Frank: never started; dependency failure only;
- all custom-unit stop and marker removal: pass;
- stage cleanup: pass;
- `owner-access-state` read: no;
- actuator commands: none; and
- final owner action: Pod powered off.

The retained evidence did not identify the bridge exception. The bridge
caught four exception classes but emitted only
`FRANK_READ_ONLY_ERROR=service failed closed`, discarding the already
specific message. The runner's `full_journal()` selected only Frank, which
could record only its downstream dependency failure.

The current delta makes no bridge-gate change. It only:

1. emits `FRANK_READ_ONLY_ERROR=<exception type>: <existing message>`; and
2. selects runtime, hardware, bridge, and Frank in both journal paths.

## Candidate Artifacts

| Artifact | SHA-256 |
|---|---|
| `scripts/run_pod3_frank_read_only_service.py` | `887f5dae536cdfbd5d7640e7266e396c6cbd3063e79872312137caf889a523a9` |
| `scripts/run_pod3_frank_read_only_commission_once.py` | `49c76659c01ea533548788c4c00a3ac758f968ac497b127736bf8798d3ca17bf` |
| `tests/test_run_pod3_frank_read_only_service.py` | `5a4cc8343342c041025c9638fa9133bd95e04937819a59773a78308196d2492b` |
| `tests/test_run_pod3_frank_read_only_commission_once.py` | `b28f9580f566f3de3f296e5e37cb444f67ba3e7ab2f66fc2e4447e348e85f47b` |
| `tests/test_pod3_frank_systemd.py` | `ce734a3bf0ed527ad5010d38046b470a15556cd48074a12de751bc2889dde90a` |
| `systemd/eight-local-frank-runtime.service` | `1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228` |
| `systemd/eight-local-frank-hardware.service` | `e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38` |
| `systemd/eight-local-frank-bridge.service` | `fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4` |
| `systemd/eight-local-frank.service` | `14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17` |

`MANIFEST.sha256` is the repository-wide authority once this packet is
finalized. No device identity content or identity hash appears in Git.

## Exact Isolation Delta

These three units now contain:

```ini
InaccessiblePaths=/etc/eight-local
```

- `eight-local-frank-bridge.service`
- `eight-local-frank-hardware.service`
- `eight-local-frank.service`

The runtime unit is byte-identical to the previously reviewed artifact and
still contains only:

```ini
ReadOnlyPaths=/etc/eight-local/private/deviceinfo
```

PID 1 evaluates the enable-marker condition before constructing each
service namespace. Once started, bridge, hardware, and Frank cannot traverse
the parent containing either the enable marker or `owner-access-state`.
Only the short runtime preparer can read the fixed private identity source;
its reviewed code opens only the two exact identity paths.

The runner later checks through `/proc/<pid>/root` that
`owner-access-state` is absent from both the live Frank and bridge
namespaces.

## Runner Boundary — Historical

The runner accepts one exact execution token and one fixed SSH destination.
It requires:

- the two external SSH trust inputs to match their retained hashes;
- exactly one reviewed owner key fingerprint in the agent;
- ten public repository artifacts to match embedded SHA-256 pins;
- the two private identity files to remain direct root-owned `0600` files
  of the retained exact sizes below direct root-owned `0700` directories;
  and
- the existing target `/etc/eight-local` inventory to be exactly one
  direct root-owned `0600` regular file named `owner-access-state`.

The runner never reads or hashes `owner-access-state`. Its only interactions
with that file are name inventory, `lstat`/`stat`-equivalent metadata
checks, and post-start namespace-absence checks. It never copies,
overwrites, renames, chmods, unlinks, or opens the file.

The in-memory archive contains exactly:

- six reviewed scripts;
- four reviewed installation-disabled units; and
- two private identity files, which are streamed directly to the target and
  never printed or hashed.

The runner installs the reviewed Frozen-reset hold helper before startup but
does not invoke it. No unit references it. The long-running bridge can send
only privacy-filtered command 14. The transaction contains no command 13,
18, temperature, duration, MQTT, prime, or other actuator call.

## One Commissioning Transaction — Historical

After verifying all staged and installed public hashes, the transaction:

1. preserves `owner-access-state`;
2. creates the enable marker last;
3. starts runtime, hardware, bridge, and Frank under their reviewed
   dependency ordering;
4. waits for the first privacy-filtered `available:true` command-14 status;
5. proves Frank holds zero `/dev/i2c-1` descriptors;
6. proves Frank and bridge cannot see `owner-access-state`;
7. emits the first filtered status and the combined runtime, hardware,
   bridge, and Frank journal from this attempt; and
8. leaves the command-14-only services running only after every check
   passes.

Any normal post-activation failure stops all four custom units, removes the
marker, verifies the units inactive, reports that power-off is required
before recovery, and exits. A signal or unexpected shell exit before the
success flag follows the same stop path. Stage cleanup uses fixed
`unlink`/`rmdir` targets and never recursively deletes.

If output contains either private identity byte string, the host replaces
the whole occurrence before display. Other non-printable bytes are escaped.
Both output streams and the SSH duration are bounded.

## Documentation Correction Review Gate

The diagnostic code already passed. Return `PASS` or `BLOCKED` on only the
current documentation correction:

1. Does it accurately record that the latest target transaction stopped in
   preflight and changed no project file, marker, service, hardware state,
   or command?
2. Does it retire the commissioning runner for recovery without erasing its
   historical installation evidence?
3. Is the next target action strictly read-only previous/current-boot
   bridge-journal retrieval?
4. If journals are insufficient, is the proposed bridge-only transaction
   bounded to installed-hash verification, one bridge-file replacement,
   marker creation, one bridge start with active/running and condition-skip
   checks, journal capture, and cleanup—with no hardware or Frank?
5. Does the roadmap now name both remaining post-status deliverables:
   the safe Frank control adapter and bidirectional MQTT/HA discovery?

No script, unit, service, protocol, or target action is part of this review.
