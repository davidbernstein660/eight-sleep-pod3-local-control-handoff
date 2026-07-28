# Claude Review — `27bbe6a` Time-Limited Agent Identity — 2026-07-28

## Disposition

**PASS — NO BLOCKING CORRECTION.**

This was a focused review of the offline authentication delta. It authorizes
no Ping, SSH, Pod contact, UART/I2C operation, firmware transition, reset,
prime, pump, target, or other live action.

## Independently Verified

Claude ran the code and verified:

- all 195 Python tests pass;
- all 212 manifest entries verify;
- the old identifying fingerprint is absent from the current tree;
- the regression test prevents its silent return;
- no OpenSSH private-key marker or real Ed25519 public-key material exists in
  Git;
- the protected local directory is mode `0700`, the private key is `0600`,
  and the `.pub` file is `0644`;
- SSH changed from `IdentitiesOnly=no` with no identity file to
  `IdentitiesOnly=yes` with the fixed external `.pub` identity file;
- `ssh-add -T` performs an actual signature challenge against the current
  agent rather than merely listing identities;
- the path gate rejects non-absolute, missing, non-regular, symlinked,
  wrongly owned, and wrong-mode public-key paths, including symlinked parent
  components; and
- an isolated local execution of the agent gate produced only:

```text
agent_key_test=pass
public_key_mode=0644
public_key_uid=1000
public_key_gid=1000
```

No key bytes or fingerprint entered evidence.

## Precise Identity Boundary

The wrapper no longer stores a version-controlled identity pin. It proves
that the current agent can sign for whichever public key exists at the
protected fixed `.pub` path, and restricts SSH to offering that identity.

The Pod's installed `authorized_keys` remains the authoritative identity
gate. Replacing the local `.pub` file and loading its matching private key
would satisfy the local liveness check, but the Pod would reject that key.
This is not a system weakness; it is the correct division of responsibility:

- protected local filesystem path plus `ssh-add -T`: current-session key
  selection and liveness;
- agent lifetime: bounded local signing availability; and
- Pod `authorized_keys`: remote authentication identity.

Do not later describe the local `.pub` check as a cryptographic identity pin.

## Git-History Decision

Claude accepted not force-rewriting the private repository. Rewriting would
break commit hashes cited throughout the audit chain to remove a
non-authenticating value. The current tree excludes it; owner-key rotation is
the correct revocation mechanism if historical invalidation is ever needed.

## Operational Rule

At the beginning of an attended work session, run:

```bash
ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519
```

Do not rely on a window opened hours earlier. A later multi-step operation
must have enough agent lifetime to complete its planned observation and
cleanup; otherwise renew before starting it. The Ping wrapper is short
enough that its point-in-time preflight is sufficient.

Nothing in this PASS authorizes execution or device contact.
