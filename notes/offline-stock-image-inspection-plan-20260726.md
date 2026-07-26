# Offline Stock-Image Inspection Plan

## Completion

**COMPLETE — Tier 0/1 only.**

The bounded questions were answered without modifying either backup device.
See `notes/offline-stock-image-inspection-results-20260726.md`,
`notes/emmc-restore-design-20260726.md`, and
`notes/isolated-network-validation-checklist-20260726.md`. No Tier 2 or Tier 3
action is authorized by this plan.

## Authorization and Scope

The owner authorized the next project steps after the stock eMMC backup gained
two independently verified physical copies. This phase is limited to offline
analysis. It does not authorize a Pod boot, a clone change, an eMMC write,
network configuration, credential installation, or STM32 execution/flashing.

The inspection must answer named decisions rather than broadly explore the
image. Anything that does not feed a question below waits for a later scope.

## Risk Tiers

The project will use these tiers going forward:

- **Tier 0 — direct analysis:** read-only inspection of verified backup
  artifacts, sanitized reasoning, and documentation. No independent review is
  required.
- **Tier 1 — disposable development:** writes only to local disposable
  scratch space or sanitized repository files. Source media stay read-only.
  Self-review and reproducible checks are required.
- **Tier 2 — future executable/media change:** any write to the modified
  clone, or any artifact the Pod will execute. Require a bounded procedure,
  independent review, and explicit owner authorization.
- **Tier 3 — physical or irreversible boundary:** Pod power, live network
  admission, thermal actuation, eMMC writes, or MCU writes. Require an
  attended runbook, independent review, explicit owner authorization, and
  applicable physical safety gates.

Tiering reduces ceremony for analysis without weakening the controls around
hardware or persistent state.

## Source and Handling Rules

Authoritative source:

```text
/mnt/podStage/eight-pod3-backup/20210324T102521Z-a80c14b8
```

Verified secondary copy:

```text
/mnt/pod3backup/eight-pod3-emmc-backup-copy-20260726
```

Rules:

- Keep the clone, p4, SanDisk, and SanDisk partition kernel read-only.
- Mount source filesystems only with read-only/no-journal-replay options.
- Never mount an imaged ext4 filesystem read-write.
- Prefer filename listings, small streamed ranges, and targeted extraction.
- Use only disposable local scratch for seekable temporary images. Apply a
  capacity gate first, use sparse files where appropriate, and delete them
  after recording sanitized results.
- Do not print, commit, or paste passwords, password hashes, private keys,
  Wi-Fi PSKs, device tokens, WireGuard keys, provisioning payloads, serial
  numbers, or unique device identity.
- Do not use the historical SanDisk for full-image decompression or sustained
  scratch writes.
- Stop if a source loses read-only status, a source hash fails, a device
  disconnects, or a method would require modifying source media.

## Questions and the Decisions They Feed

### Q1 — Normal Boot Environment and Console

Inspect the captured 8 MiB pre-partition gap and candidate U-Boot environment.
Determine, without changing it:

- environment format, size, and checksum validity;
- normal `bootargs`, `console`, `silent`, and related output policy;
- `mmcdev`, `mmcpart`, `bootcmd`, `altbootcmd`, `bootlimit`,
  `upgrade_available`, and boot-count behavior; and
- whether environment evidence identifies the active slot.

Decision: whether a physical console remains a viable recovery path and what
boot variables must be preserved or deliberately changed in a future plan.

### Q2 — A/B Slot State and Automatic Rollback

Inspect p1 and p2 independently:

- whether each contains a structurally bootable root filesystem;
- OS/build/version identity and material differences;
- which slot the environment selects normally;
- whether the inactive slot retains unhardened networking/vendor services;
  and
- which userspace component writes `bootcount`, `mmcpart`,
  `upgrade_available`, or related state.

Decision: explicitly choose among hardening both slots, neutralizing fallback,
or making the inactive slot unable to violate the privacy boundary. No
hardening design is acceptable until this is decided.

### Q3 — Owner Access Path

Inspect both slots for:

- effective `sshd_config`, include files, port, root policy, and `AllowUsers`;
- authorized-key paths and the presence/count—not contents—of non-owner keys;
- account-lock state and sudo policy without recording hashes;
- whether SSH is enabled and how it is ordered at boot; and
- differences between the two slots.

Decision: compare deterministic offline owner-key injection into normal boot
against a recovery-network modifier or another access path.

### Q4 — Network and Privacy Behavior

Inspect both slots and cage for:

- NetworkManager and `wpa_supplicant` profiles, reporting only profile type,
  autoconnect policy, interface, and whether secret fields exist;
- DHCP/static addressing and DNS behavior;
- public NTP/fallback configuration;
- WireGuard, remote support, cloud endpoints, telemetry, update polling, and
  service enablement;
- ordering among radio initialization, supplicant, network manager/networkd,
  SSH, and vendor daemons; and
- behavior when WAN, DNS, cloud, broker, or time is unavailable.

Decision: define the minimum offline changes and the isolated-network
acceptance tests. The owner will implement and validate the isolated network.

### Q5 — Automatic STM32 Firmware Writes

Trace references to:

```text
frankenfirmware
firmware-frozen.bbin
firmware-sensor.bbin
subsystem_updates
```

Inspect systemd units, shell scripts, configuration, and safely obtainable
binary strings/call relationships. Determine whether a normal boot can
automatically write either STM32, what gates the action, and whether both
slots behave identically.

Decision: whether a normal stock boot is permissible before explicit MCU
write suppression.

### Q6 — Frozen/Sensor Mapping and Control Inputs

Inspect local machine/configuration data for:

- Frozen and Sensor device-node mapping;
- UART speed and service ownership;
- machine/board identity fields with unique values redacted; and
- configuration that links temperature targets, sides, pumps, valves, fans,
  and safety limits to the two subsystems.

Decision: confirm the local transport map needed by the future sidecar/MITM
and avoid relying on contradictory public node assignments.

### Q7 — Thermal Safety, Deadman, and Reboot Behavior

Inspect startup scripts, service definitions, watchdog/recovery logic, and
targeted safe binary metadata for:

- command timeout or deadman behavior;
- bounded behavior when control processes, broker, network, or time fail;
- `defibrillator`, DAC, Frank, and Burrow responsibilities;
- reboot-loop and first-boot/provisioning behavior; and
- any path that can energize pumps, TECs, valves, or fans before owner control
  is established.

Decision: define the safety gates required before normal boot and before Home
Assistant can issue thermal commands. Deep binary reverse engineering, if
needed, becomes a separately scoped analysis task.

### Q8 — Restore Design

Using existing geometry and backup evidence, draft—but do not execute—a
restore design that identifies:

- required recovery media and tools;
- exact source fingerprint and target identity gates;
- whole-device versus per-slot restore options;
- how writes would be kept away from the recovery SD;
- verification after restore; and
- recovery behavior if power or media fails mid-write.

Decision: establish that the backup has a feasible recovery path before any
future persistent hardening.

## Required Outputs

This phase ends with:

1. a sanitized evidence report answering Q1–Q8 with confidence and limits;
2. a named A/B privacy decision;
3. a non-executed restore design;
4. an isolated-network validation checklist for the owner;
5. a comparison of viable owner-access paths; and
6. a hard stop before any Tier 2 or Tier 3 action.
