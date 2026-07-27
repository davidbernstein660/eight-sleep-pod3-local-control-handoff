# Pod 3 Owner-Access Actual-Input Dry-Run Result — 2026-07-27

## Result

The owner explicitly authorized the actual-input Gate B dry run only. The
reviewed installer was invoked **without** `--execute` and returned:

```text
[prepare-owner-access] exact clone state: initial-ready
[prepare-owner-access] dry-run PASS; no files were written
[prepare-owner-access] validated clone state: initial-ready
[prepare-owner-access] would install a sealed payload without printing credential values
[prepare-owner-access] would disable the completed Stage A wants link
[prepare-owner-access] would mask recovery network, SSH, and Bluetooth entry points
[prepare-owner-access] would arm mode=initial and create the owner wants link last
```

Exit code was zero.

No clone installation, owner-service arm, Pod power, or eMMC action was
authorized or performed.

## Exact reviewed source

The working tree began clean at documentation checkpoint:

```text
efa5dfe  Record owner-access delta review pass
```

The installer remained byte-identical to the source independently passed at
commit `5495568`:

```text
69c69aaf5fcd6009d6afe87ba426854f3ffdf422982a08b8645a5f7235b48379  scripts/prepare_pod3_owner_access.sh
```

See `notes/claude-review-5495568-disposition-20260727.md`.

## Private-input boundary

Three real inputs were used locally and outside the repository:

- one syntactically valid ED25519 owner public key;
- the single saved WPA-PSK profile streamed from the verified cage backup;
  and
- one numeric RFC1918 local-gateway address that had answered a direct NTP
  query.

The actual key, key fingerprint, SSID, PSK, NTP address, device MAC, and
generated payload hashes are intentionally absent from this note.

The private SSH key:

- was not passed to the builder or installer;
- was not opened by the dry-run wrapper; and
- retained the same size and timestamp metadata before and after.

The owner reported that the passphrase-protected key pair had already been
copied to separate desktop custody before this run.

The installer log was checked before display against the actual SSID, PSK,
NTP address, and public-key blob. None appeared. Only the fixed allowlisted
lines above were displayed. The volatile log was then unlinked.

## Exact pre-state

The target was the known 64 GB clone, resolved in this session as `/dev/sdc`:

```text
disk bytes: 63864569856
sector-0 SHA-256:
  43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02
fstab SHA-256:
  9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8
```

Before invocation:

- whole disk and p1-p4 reported kernel `RO=1`;
- p1, p3, and p4 were mounted `ro,norecovery`;
- p2 was unmounted;
- the owner-access tree was absent;
- the owner-access wants link was absent;
- the completed Stage A wants link was present; and
- the old backup wants link was absent.

## Post-state

Every no-write acceptance check passed:

```text
installer_exit_code=0
secret_leak_detected=0
sector0_unchanged=yes
fstab_unchanged=yes
owner_payload_installed=no
owner_service_armed=no
clone_all_regions_read_only=yes
clone_mount_state_unchanged=yes
sealed_temp_dirs_remaining=0
```

The owner tree and arm remain absent. The Stage A and backup wants-link states
remain unchanged. No disposable sealed-payload directory survived cleanup.

## Harmless wrapper retry

The first wrapper invocation did not start the installer: shell redirection
could not open a deliberately root-owned log file. Its immediate post-check
showed unchanged sector 0, fstab, owner/arm state, and read-only flags.

The wrapper was corrected to use a mode-`0600` volatile log owned by the
invoking live user. The authorized dry run above then completed. This was a
wrapper-only correction; reviewed project source did not change.

## Documentation correction

Earlier summary wording said “no DHCP/public DNS.” The reviewed builder has
always and intentionally emitted:

```text
ipv4.method=auto
ipv4.ignore-auto-dns=true
ipv6.method=disabled
```

The correct boundary is: IPv4 address and gateway come from DHCP, DHCP-provided
DNS is ignored, and IPv6 is disabled. The owner’s existing Firewalla DHCP
reservation supplies the deterministic Pod address. Local NTP uses a numeric
private address and therefore needs no DNS.

## Next gate

Gate B is complete. The next possible action is Gate C: install and arm the
reviewed payload on clone p1 with `--execute`.

That is a real clone write and remains unauthorized. It requires a new
explicit owner authorization. Pod power, eMMC A/B convergence, first normal
boot, and SSH remain separate later gates.
