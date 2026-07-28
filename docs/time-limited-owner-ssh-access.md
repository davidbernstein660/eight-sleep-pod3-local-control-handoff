# Time-Limited Owner SSH Access

This is the normal way to make the Pod owner identity available from this
Linux laptop:

```bash
ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519
```

Enter the key passphrase locally when prompted. Never paste it into a chat,
command argument, repository file, or evidence record.

The successful command loads the encrypted owner key into the current
`ssh-agent` for at most four hours. An agent restart or logout can end access
earlier. It does not renew itself. After expiry, rerun the same command and
enter the passphrase again.

The bracketed Ping wrapper uses
`/home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519.pub` as its only allowed
SSH identity and requires:

- the public-key file to be an exact regular, non-symlink, owner-controlled
  mode-`0644` file;
- `ssh-add -T` to prove that the current agent can sign for that exact public
  key; and
- `IdentitiesOnly=yes`, so SSH does not offer unrelated agent identities.

The private-key bytes are not read into the wrapper, written to evidence, or
placed in Git. SSH asks the local agent to sign; the private key remains in
the agent. The evidence records only `agent_key_test=pass` and non-secret
file mode/ownership facts. It records no public key, private key, or literal
owner-key fingerprint.

Optional local checks:

```bash
ssh-add -T /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519.pub
ssh-add -l
```

The first command exits successfully only while the matching identity is
usable. To revoke it before the four-hour limit:

```bash
ssh-add -d /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519.pub
```

The wrapper proves only that the matching key is currently usable; OpenSSH
does not expose the remaining lifetime through this interface. The
time-limit guarantee therefore depends on loading it with the exact `-t 4h`
command above rather than adding it without a lifetime.

The protected `.pub` path is a current-session selection and liveness gate,
not a version-controlled identity pin. The Pod's installed
`authorized_keys` is the authoritative remote identity check. If a different
key were substituted locally and loaded into the agent, the local test could
pass but the Pod would reject authentication.

## Git Boundary

The current source policy excludes actual SSH keys and literal owner-key
fingerprints. The current wrapper and tests contain neither.

An earlier private-repository commit contains the old non-authenticating
fingerprint. Removing it from the current tree does not erase published Git
history. Rewriting and force-pushing that history is intentionally deferred:
it is destructive, may disrupt collaborators and mirrors, and provides
little security benefit because a fingerprint cannot authenticate or reveal
the private key. If historical invalidation is ever required, rotate the
owner key in both hardened A/B slots after stable local control, then revoke
the old key; do not treat a history rewrite alone as key revocation.
