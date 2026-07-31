# Pod 3 Time-Limited Agent Identity Delta Review — 2026-07-28

## Disposition Requested

Focused offline source review. No Pod, UART, I2C, power, pump, prime, reset,
or firmware action is authorized by this packet.

This delta supersedes only the agent-identity portion of the independently
passed fixed Ping wrapper at `710bd4d`. The remote-command allowlist,
destination-position checks, fixed eight-step bracket, one-Ping/no-retry
rule, pinned helpers, strict host-key gate, and evidence capture are
unchanged.

## Owner Decision

The literal owner-key fingerprint should not remain in the current Git tree.
Normal laptop access should instead be enabled with one command:

```bash
ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519
```

The private key is locally confirmed passphrase-protected. The passphrase is
entered only into `ssh-add` and is never recorded.

## Exact Changed Sources

```text
7341523856f265d3b243092d94bf830c7e7f04644c31d119089cacefee997daf  scripts/run_pod3_bracketed_bootloader_ping_once.py
fa785d43715b503d4fc0cf0cfd06222f41f8d529f8fa43cc4bbb0ab77868877e  tests/test_run_pod3_bracketed_bootloader_ping_once.py
```

These pins predate the documentation/manifest refresh. Review the committed
tree and require the actual hashes to equal them.

## New Boundary

The wrapper no longer embeds or compares a literal fingerprint.

It instead:

1. pins the exact protected local public-key path;
2. rejects a missing, non-regular, symlinked, wrongly owned, or
   non-`0644` public-key file;
3. runs `ssh-add -T` against that exact public key and stops locally if the
   current agent cannot sign for it;
4. configures SSH with `IdentitiesOnly=yes` and that `.pub` file as the only
   `IdentityFile`; and
5. records only a pass classification and public-file mode/ownership—not
   agent output, key bytes, or a fingerprint.

Using a public `IdentityFile` makes the agent the signing path: the wrapper
does not hand SSH a private-key file. When the four-hour agent lifetime
expires, `ssh-add -T` fails before any SSH connection. The user reruns the
same command to grant another bounded window.

The agent interface does not report remaining lifetime. Therefore the
wrapper proves current availability, while the lifetime is established by
the operator using the exact `ssh-add -t 4h` command. Loading the key without
`-t` is outside the documented procedure.

## Git Result And Limit

The current tree contains no identifying owner-key fingerprint. Actual key
material remains outside Git.

The earlier fingerprint remains in already-pushed private Git history.
History rewriting is deliberately not part of this delta: it is destructive,
would require a force-push, can disrupt clones, and is not credential
revocation. The fingerprint is non-authenticating. A later owner-key
rotation—not a history rewrite—is the correct invalidation mechanism if
ever required.

## Verification Performed

- target files compile under the laptop interpreter;
- all 17 focused wrapper tests pass;
- a live local `ssh-add -T` against the protected `.pub` file passes after
  the owner ran the four-hour command;
- `ssh -G` resolves `IdentitiesOnly yes` and the exact `.pub` identity file
  without contacting the Pod; and
- the current tree carries no literal identifying fingerprint value.
- all 195 Python tests pass;
- ten non-root shell safety/invariant suites pass;
- the two unavailable mounted-systemd checks skip explicitly; and
- all 212 entries in the refreshed `MANIFEST.sha256` verify.

The clone-backed installer dry run and extracted-stock-root integration test
retain their documented root/device fixture prerequisites and were not
rerun for this host-only identity delta.

## Review Questions

1. Does `.pub`-only `IdentityFile` selection plus `ssh-add -T` make agent
   signing a genuine precondition rather than a documentation claim?
2. Does expiry or absence of the matching agent identity stop locally before
   SSH?
3. Can an unrelated agent key, user SSH configuration, certificate,
   proxy/jump, or dynamically built destination bypass the fixed identity?
4. Does any evidence path record agent output, key bytes, or a literal
   fingerprint?
5. Do the new tests cover passing and expired/absent-key paths without
   weakening the previously passed one-Ping bracket?
6. Is leaving the non-authenticating fingerprint in private historical
   commits, while removing it from the current tree and planning key
   rotation if invalidation is ever needed, a correctly bounded Git
   decision?

Nothing in this packet authorizes wrapper execution or device contact.
