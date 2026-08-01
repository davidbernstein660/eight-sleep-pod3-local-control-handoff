# Pod 3 Frank E-Stop And Failure-Topology Review

Date: 2026-08-01

Reviewed commit: `58c06354c6b7ee0e9f84f2c6bb952d0a8b6658d0`

Disposition: PASS; no blocking defects or findings

## Independently Reproduced

The reviewer independently reproduced:

- 27 focused PCAL, systemd, and verifier tests;
- 17 retained command-14 runner tests;
- 636 full-suite tests;
- 396/396 manifest entries;
- generic systemd-247 verification with exit zero; and
- a clean `git diff --check`.

## Reviewed Properties

The review confirmed that:

- `eight-local-frank-estop.service` has a distinct
  `ENABLE_REVIEWED_FRANK_ESTOP` marker and cannot be enabled by the
  read-only command-14 marker;
- the e-stop has no bridge, Frank, runtime, MQTT, UART, or network dependency,
  runs the unchanged strict reset-hold helper as root, and admits only
  `/dev/i2c-1`;
- the unit suppresses the raw PCAL snapshot, does not retry or automatically
  release reset, and remains active only after a confirmed hold;
- mocked platform validation succeeds with bridge and Frank both absent,
  permits the local Frank process when present, and continues to forbid
  Capybara;
- bridge and Frank mutually `BindsTo=` each other, both use
  `Restart=on-failure`, and both have the explicit three-starts-per-60-seconds
  limit;
- the generic systemd-247 verifier accepts the mutual requirement without an
  ordering cycle; and
- the production command-14 runner and its installed four-unit pin set were
  not changed.

The review reasoned that either paired unit failing should deactivate its
peer, a restart should pull both back together in bridge-before-Frank order,
and repeated failures should end visibly at the explicit start limit.

## Deliberate Limit

That restart behavior is a reviewed repository/systemd-graph property, not a
live target result. The Pod still carries the earlier unit files. No offline
test or `systemd-analyze verify` execution exercised restart propagation
under the Pod's systemd 247.

Before actuation, a separately reviewed attended procedure must install and
pin the units, exercise paired recovery and start-limit failure without
actuation, and leave both units stopped on ambiguity. The independent e-stop
and upstream smart plug must then guard the separate autonomous-expiry test.

## Boundary

- The Pod remained off.
- No SSH, service, UART, I2C, broker, Home Assistant, marker, deployment,
  smart-plug, or backup-drive operation occurred.
- This PASS completes offline Change B. It grants no live or deployment
  authority.
