# Home Assistant MQTT Contract Review Packet — 2026-07-28

## Requested Disposition

Please perform a first-principles source/document review of the exact draft
PR head and return:

```text
PASS
PASS WITH NON-BLOCKING NOTES
BLOCKING CORRECTION REQUIRED
```

This is an offline documentation review only. It authorizes no Pod contact,
MQTT provisioning, broker change, credential creation, UART open, service
installation, persistent A/B write, prime, pump, target, TEC, or other live
action.

The draft PR must remain unmerged until the owner receives both Claude's
review and the HA-box agent's read-only review.

## Base And Scope

Base checkpoint:

```text
fce1c870a47641d2acc6bdc6496e35082c6711ea
```

Primary file:

```text
docs/home-assistant-mqtt-contract.md
SHA-256:
  8f6473f8ac86cafda9fbe75871e9ed9637414b76c6138759ca56da36aaeb74ef
```

Proposed contract:

```text
contract_version: 0.1.0-draft.1
wire_topic_generation: v1
mode: telemetry_only
```

The PR should contain documentation and manifest changes only. Any
executable-source or test delta is out of scope and blocking.

## Context

The Home Assistant plan calls its first telemetry-only rollout “Phase 1.”
The Pod commissioning plan calls the equivalent work “Stage 2.” The contract
maps both to canonical mode `telemetry_only`.

Current verified Pod facts:

- Frozen application `1.4.122` / `d5b41de` is running;
- the autonomous UART stream was captured receive-only across repeated
  180-second runs;
- temperature frames arrive at approximately ten-second cadence;
- valid frame/CRC parsing and `O_RDONLY` capture already executed;
- no owner MQTT bridge or command path exists;
- raw startup output contains hardware identity and remains outside Git;
- one FDC1004 configuration-write failure and cap-water-unavailable
  diagnostic were observed;
- one right-TEC pump-lock diagnostic was observed but is not generalized;
- vendor/cloud/thermal Linux services remain masked; and
- the Pod WAN block remains a separate network layer.

Verified sanitized HA-side facts supplied by the HA-box agent:

- official Home Assistant Mosquitto add-on;
- port 1883 and MQTT v5 currently available;
- port 8883 exposed, but target CA/name/time validation unproven;
- MQTT Discovery enabled with prefix `homeassistant`;
- dedicated login and ACL customization supported but not created/active;
- broker fixed-address reservation not yet confirmed; and
- VLAN/firewall acceptance remains deployment work.

No broker address, VLAN address, credential, token, key, MAC, serial, or
hardware-information value is present in the proposed contract.

## Design Summary

The draft proposes:

- one canonical firmware-side contract;
- exact publish-only topic allowlist;
- no `SUBSCRIBE`, command topic, or UART transmit path;
- one retained Home Assistant device-discovery document, avoiding a
  subscription to HA's birth topic;
- separate bridge and UART-link retained availability;
- per-temperature `expire_after` for telemetry freshness;
- random per-process session ID plus monotonic frame sequence;
- nonretained, nonbuffered telemetry and diagnostic events;
- no replay of pre-reconnect or unacknowledged telemetry;
- a filtered diagnostic-event whitelist;
- deployment-only broker/network values and root-protected credentials;
- TLS as unproven and fail-closed rather than claimed;
- pre-`1.0` exact-commit pinning and compatibility policy; and
- explicit implementation, persistence, and rollback blockers.

## Review Questions

1. Does the authority split leave exactly one canonical MQTT interface
   contract while keeping broker/ACL/VLAN/dashboard implementation on the HA
   side?
2. Is the `Phase 1` / `Stage 2` / `telemetry_only` crosswalk unambiguous?
3. Does the capability boundary structurally exclude MQTT subscriptions,
   command handlers/topics, UART transmit, I2C/GPIO, service control, and
   dormant actuation code?
4. Is the exact topic set minimal and complete for the proposed first
   temperature-and-health deployment?
5. Are bridge availability, UART-link health, and temperature freshness
   genuinely distinct, including the `last_temperature_frame_age_ms` and
   `expire_after` handling?
6. Does publishing retained link `offline` before retained bridge `online`
   close the stale-availability reconnect window?
7. Are QoS 1, retained availability/discovery, and nonretained telemetry
   appropriate? Does the explicit discard of in-flight/queued telemetry
   prevent reconnect replay?
8. Are random `session_id`, `mqtt_connection_seq`, and `frame_seq` useful
   without creating a hardware-derived identifier?
9. Is the temperature payload honest about all-zero startup, identical but
   fresh readings, precision, and the still-unresolved plausibility
   envelope?
10. Does the diagnostic-event whitelist preserve the useful FDC1004,
    cap-water, flow, and right-TEC observations without treating absence as
    healthy or forwarding raw identity?
11. Does the single retained HA device-discovery design remain compatible
    with a no-subscription MQTT client, including mandatory device/origin
    metadata and stable component IDs?
12. Are the stable client/device/discovery identifiers independent of IP,
    MAC, serial, hardware identity, and mutable display name?
13. Are the proposed config/credential paths, modes, strict parsing, no-log
    rules, and root-start/permanent-drop-before-network model sufficient?
    Which exact privilege-drop details belong in implementation review?
14. Is the 1883 commissioning boundary explicit enough about cleartext
    credentials/telemetry, and are the 8883 CA/name/time gates complete
    without assuming target support?
15. Are the reconnect/backoff, clean-session, shutdown, and parser-fault
    behaviors deterministic and fail-closed?
16. Is the semantic-version and exact-commit compatibility policy
    sufficient for coordinated HA/bridge evolution?
17. Are the pending/deferred FW and NET questions classified honestly, with
    no implementation claim smuggled into the contract?
18. Does the rollback section correctly block persistence without
    overclaiming a rollback that has not been implemented?
19. Does any tracked text disclose a secret, deployment address, device
    identity, or raw user telemetry?
20. Is any blocking correction required before the HA-box agent reviews the
    draft PR?

## Mechanical Checks Requested

Please independently:

- hash the primary contract;
- confirm the PR has no `scripts/`, `tests/`, payload, recovery, or
  executable-source delta;
- scan the complete diff for keys, tokens, passwords, broker/VLAN addresses,
  MACs, serials, hardware-information values, and raw frames;
- verify every topic named outside examples belongs to the allowlist or is
  explicitly absent;
- verify no command/control entity is present in discovery;
- trace reconnect ordering and every retained/nonretained choice
  cross-sectionally;
- check every pending answer against the contract rather than accepting its
  disposition table; and
- run the existing repository tests and `MANIFEST.sha256`.

## Known Open Decisions

These are deliberate and should not be converted into assumptions during
review:

- target MQTT library/version;
- target TLS capability and certificate/time behavior;
- temperature numeric plausibility envelope;
- exact dedicated service-account IDs and privilege-drop implementation;
- persistent Wi-Fi power-save correction;
- broker reservation and deployment endpoint;
- final 1883-versus-8883 choice;
- HA ACL activation and regression test for existing clients;
- exact A/B installer, service unit, and rollback;
- future pump/fan/solenoid/valve schemas; and
- any control or actuation contract.

If one of these must be resolved before the contract itself can merge,
identify the exact dependency and why. Otherwise classify it as a bridge
implementation or deployment gate.
