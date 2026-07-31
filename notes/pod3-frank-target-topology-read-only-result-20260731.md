# Pod 3 Frank Target Topology — Read-Only Result

Date: 2026-07-31

Status: `PASS` for the p3, `/deviceinfo`, target-version, and stock-Frank
provenance gate. Exact service-namespace validation remains separate.

## Authority And Scope

The owner authorized one attended read-only SSH capture of:

- p3 mount state;
- `/deviceinfo` `lstat`, `readlink`, and `findmnt` topology;
- the target systemd version; and
- the stock Frank unit and binary hashes.

The capture did not read either device-identity file and did not access
UART, I2C, GPIO, MQTT, or Home Assistant. It issued no target file-write
command, installed or started no service, created no enable marker, and
changed no mount.
More precisely, the probe payload issued no mutation command; ordinary
SSH/sudo audit logging and filesystem read-atime behavior are outside that
payload.

The first fixed probe stopped after recording the topology because
`findmnt -T /persistent/deviceinfo` correctly returned nonzero for the
absent path under `set -e`. A narrower second read-only probe collected the
remaining authorized facts. This was a probe-control-flow issue only; no
mutation command ran.

## Captured Results

The connection endpoint and authentication material are intentionally not
recorded here. The relevant command output was:

```text
REMOTE_UID=0
ROOT_FINDMNT=/dev/mmcblk2p1 / ext4 rw,relatime
PERSISTENT_FINDMNT=/dev/mmcblk2p1 / ext4 rw,relatime
P3_BLOCK=mmcblk2p3 0 part 1000M
P3_MOUNT_COUNT=0
DEVICEINFO_LSTAT=type:directory mode:1777 uid:0 gid:0 dev:41 ino:6993
DEVICEINFO_READLINK=not-a-symlink
DEVICEINFO_RESOLVED=/deviceinfo
DEVICEINFO_TARGET_STAT=type:directory mode:1777 uid:0 gid:0 dev:41 ino:6993
PERSISTENT_DEVICEINFO_LSTAT=absent
DEVICEINFO_FINDMNT=tmpfs /deviceinfo tmpfs rw,nosuid,nodev,relatime,size=2048k
DEVICEINFO_MOUNTPOINT=yes
PERSISTENT_DEVICEINFO_MOUNTPOINT=no_or_absent
```

The p3 block-device `RO` field was `0`, but its mount count was exactly
zero. No attempt was made to mount or read it.

The target reports:

```text
systemd 247 (247)
+PAM -AUDIT -SELINUX +IMA -APPARMOR -SMACK +SYSVINIT +UTMP -LIBCRYPTSETUP -GCRYPT -GNUTLS +ACL +XZ -LZ4 -ZSTD -SECCOMP +BLKID -ELFUTILS +KMOD -IDN2 -IDN -PCRE2 default-hierarchy=hybrid
```

The stock artifacts are direct regular files:

| Artifact | Mode | Owner | Size | SHA-256 |
|---|---:|---:|---:|---|
| `/lib/systemd/system/frank.service` | `0644` | `0:0` | 476 | `72f297c5c4a0a6a22809bded714f3e650b6bc4ffabd02d3641621bae8ba7a367` |
| `/opt/eight/bin/frankenfirmware` | `0755` | `0:0` | 3,267,280 | `0cc60d12bdf18d2b278952a505459f2af8aa88695f1093f11c27959b6f331b15` |

Both hashes exactly match the independently retained copies used for the
offline Frank analysis and readiness review.

The target feature line contains `-SECCOMP`. The seccomp-backed
`RestrictAddressFamilies=`, `LockPersonality=`, and
`RestrictSUIDSGID=` unit directives are therefore inert on this target and
must not be credited as enforcement. They remain useful only if the same
units later run on a systemd build with seccomp support. Network isolation
on this Pod rests on the separately validated Firewalla permanent-MAC
policy.

## Decision

The target `/deviceinfo` is a real, independent tmpfs mount point. It is
not a symlink through `/persistent`, and `/persistent/deviceinfo` does not
exist while p3 is unmounted.

Therefore the reviewed custom unit's two views remain necessary:

```ini
BindPaths=/run/eight-local/persistent:/persistent
BindReadOnlyPaths=/run/eight-local/persistent/deviceinfo:/deviceinfo
```

The first bind supplies Frank's private volatile `/persistent` tree. The
second bind is required to replace the unrelated target tmpfs view at
`/deviceinfo` inside Frank's private mount namespace. No symlink-specific
branch is needed.

The read-only `/deviceinfo` bind is a separate mount view; it must not be
described as making the same directory read-only through
`/persistent/deviceinfo`. The latter remains below the writable
`/persistent` view in the current candidate. Its contents are volatile and
regenerated, and the exact namespace probe must record this property
explicitly.

## Remaining Boundary

This result closes the previously missing target-topology and stock-hash
facts. It does not prove the candidate directives in the exact systemd-247
service namespace, install any candidate file, or authorize Frank startup.

The next bounded gate is a non-actuating target systemd-247 syntax and
namespace validation. Frank must remain stopped until that gate and its
separate owner authorization are complete.
