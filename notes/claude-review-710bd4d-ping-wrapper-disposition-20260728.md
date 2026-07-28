# Claude Review — `710bd4d` Fixed Ping Wrapper — 2026-07-28

> Superseded identity boundary, 2026-07-28: the owner subsequently chose to
> remove the literal owner-key fingerprint from the current Git tree and make
> a time-limited `ssh-agent` identity the required authentication path. The
> wrapper's argument, command, evidence, and one-Ping findings below remain
> historical PASS evidence for `710bd4d`; the “Agent And Evidence
> Boundaries” and “Public-Key Fingerprint Decision” sections do not describe
> the new delta. See
> `notes/pod3-time-limited-agent-identity-delta-review-20260728.md` and its
> PASS in
> `notes/claude-review-27bbe6a-time-limited-agent-disposition-20260728.md`.

## Disposition

**PASS — BOTH BL-0 WRAPPER FINDINGS ARE CLOSED.**

Claude reviewed the actual wrapper source rather than relying on the review
packet. The review authorizes no execution or Pod contact.

## Independently Verified

Claude loaded the module and recomputed all seven reused-source pins. Every
hash matches the real helper, checker, and test file, including the
previously reviewed fixed Ping source.

`build_ssh_argv()` closes the original argument defect through four
independent invariants:

- the command ID must be in one literal four-entry allowlist;
- the destination cannot occur inside the remote command;
- the destination must occur exactly once in argv; and
- it must be exactly `len(argv) - 2`, followed by a non-destination command.

There is no dynamically constructed remote command and no local
`shell=True`, `os.system`, or `Popen` path.

Every root-executed input is bounded:

- `python-helper` receives only bytes returned by `_read_pinned_file()`,
  which checks both its allowlist and its SHA-256 again at use time; and
- `snapshot` receives only a fixed module-level byte string with no
  interpolation.

The exact composite contains eight labeled remote steps, one literal
`05-ping`, C-0 at `03/07`, UART counters at `04/06`, and snapshots at
`02/08`. Authorization is marked consumed before the Ping call, so an
interruption during transport cannot make the authorization appear
unspent. No retry loop exists.

SSH is fixed and hardened with:

- `-F /dev/null`;
- batch/public-key-only authentication;
- strict hash-pinned known-host checking;
- known-host updates disabled;
- proxy command and proxy jump disabled;
- local commands disabled;
- disk identity and certificate files disabled; and
- fixed connection timeout.

The exact execution-token gate rejects every other argument shape.

All 14 focused wrapper tests pass. Their coverage directly exercises
destination position/cardinality, command containment, nonzero exit
recording, timeout recording, use-time source hashing, SSH configuration
isolation, and exact one-Ping sequence.

## Agent And Evidence Boundaries

Although `IdentitiesOnly=no` permits an agent identity, local preflight
requires exactly one `ssh-add -l` line matching the pinned fingerprint.
Known-host content is independently held outside Git, hash-pinned, required
to be a regular non-symlink mode-`0600` file, and owner-checked.

Evidence creation also closes the earlier shell-umask defect class:

```text
O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC
mode 0600
```

This is independent of inherited shell umask, and `O_EXCL` prevents a prior
record from being overwritten.

## Public-Key Fingerprint Decision

Claude noted that the expected agent SHA-256 fingerprint is inline while the
actual public key and known-hosts content remain outside Git.

The project explicitly accepts that distinction:

- a SHA-256 public-key fingerprint is a non-authenticating identity pin;
- it cannot authenticate, reconstruct, or substitute for the owner key;
- the private repository already contains this pushed fingerprint in
  `710bd4d`, so moving it to another volatile file would not remove it from
  history without a disproportionate force-rewrite;
- keeping it inline makes the exact agent precondition directly reviewable;
  and
- the known-hosts file contains actual host public-key material plus its host
  association, so retaining that content outside Git remains appropriate.

`PUSH_SCOPE.md` now states this rule explicitly: non-authenticating
SHA-256 public-key fingerprints used as exact pins are allowed; actual
private or public key material remains excluded.

This is a documentation clarification only. The independently passed wrapper
source and tests remain byte-unchanged.

## Boundary And Next Gate

The wrapper is a substantive improvement over the ad hoc path: every remote
invocation records argv, stdin hash, stdout, stderr, result classification,
and exit status when available.

BL-0 evidence custody is separately complete. Before one later Ping:

1. physically detach `POD3BACKUP`;
2. provide a fresh, concise physical-state report;
3. let the fixed preflight confirm repository, host key, agent, media, and
   Pod state; and
4. separately authorize exactly one wrapper execution.

Indicators remain non-gating. A Ping does not chain into firmware transition.

Nothing here authorizes SSH, I2C/UART access, Ping, firmware transition,
reset, power change, prime, pump, target, TEC, service start, or Home
Assistant action.
