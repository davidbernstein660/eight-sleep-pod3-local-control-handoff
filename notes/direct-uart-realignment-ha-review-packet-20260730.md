# Direct-UART Realignment — Home Assistant Review Packet

Date: 2026-07-30 UTC

## Authority

Read-only interface review. Keep HA PR #2 open/draft at the exact supplied
head. No edit, merge, install, load/reload/restart, MQTT, broker, credential,
Pod, or live HA action is authorized.

Canonical decision:

```text
docs/local-control-architecture-realignment-20260730.md
```

Review the immutable published artifact only. The commit and SHA-256 will be
supplied after owner authorization to publish this documentation.

## Context

The temporary Frank backend proposal is rejected for the immediate path.
The project retains the direct-UART telemetry producer and exact
`pod3.telemetry.v1` eight-topic contract.

HA PR #2 remains telemetry-only and uninstalled. Control is still a future
separate command/acknowledgement contract.

## Questions

### H-1 — PR #2 compatibility

Confirm that retaining the direct-UART producer means PR #2's current field
semantics, identity/cutoff rules, raw-byte subscriptions, freshness,
negative-retained behavior, and non-restoring entities remain applicable.

Identify any current PR assumption that is false even without a Frank
backend.

### H-2 — Near-term order

Review the proposed order:

1. finish hydraulic/first-setpoint commissioning independently of HA;
2. approve and deploy the existing publish-only producer;
3. finish PR #2 review and merge;
4. synchronize/install/configure HA under separate authority; and
5. create a separately reviewed control plane later.

Does any HA lifecycle requirement force a different ordering?

Explicitly verify the two known deployment follow-ups:

- producer `TEMPERATURE_ENVELOPE_APPROVED` and HA
  `TEMPERATURE_DISPLAY_APPROVED` must each receive a reviewed enabling
  change; and
- PR #2's registration-only config flow/no-`config_flow` manifest cannot
  create the deployment entry, so an explicit provisioning slice is
  required before installation.

### H-3 — Permanent command separation

Assess only the interface boundary:

- one direct-UART hardware driver;
- mechanically read-only state feed to a publish-only telemetry process;
- separate MQTT command bridge and broker identity;
- non-retained expiring commands; and
- requested, acknowledged, and observed states represented separately.

Confirm that this can preserve the current telemetry-only component rather
than adding controls to it opportunistically.

Also verify preservation of `node_id`, topic base, and v1 meanings; a fresh
producer session on UART-owner handoff; separate command entity IDs and
broker credentials; and deliberate device-identifier reuse only if both
integrations should attach to one HA device.

### H-4 — UI continuity

Can the current device/config-entry/unique-ID plan remain stable while a
future control integration and polished dashboard are added separately?
Identify concrete migration risks only.

### H-5 — Current PR disposition

Choose:

- continue review of PR #2 unchanged;
- documentation-only clarification later; or
- a concrete code correction required now.

Do not merge or install it during this review.

## Disposition

Return `PASS`, `PASS WITH REQUIRED INTERFACE FOLLOW-UP`, or `BLOCK`. A block
must identify a concrete HA `2026.7.1` incompatibility, false field semantic,
freshness/restore regression, or unavoidable identity migration.

No implementation or live action is authorized.
