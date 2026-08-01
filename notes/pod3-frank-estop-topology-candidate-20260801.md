# Pod 3 Frank E-Stop And Failure-Topology Candidate

Date: 2026-08-01

Status: offline Change B candidate; Pod off; no live or actuation authority

## Scope

This is the privileged systemd half of the control-and-safety work:

1. add an independently startable root I2C e-stop unit;
2. prevent either the bridge or Frank from restarting alone;
3. bound both restart loops so repeated failure becomes visible; and
4. preserve the upstream smart plug as the required response to an
   unconfirmed I2C stop.

It does not add MQTT, Home Assistant, lease renewal, automatic e-stop
dispatch, prime, deployment, or a live test.

## Independent E-Stop

`eight-local-frank-estop.service` has its own
`ENABLE_REVIEWED_FRANK_ESTOP` marker. The earlier read-only marker cannot
start it. The unit has no `Requires=`, `Wants=`, `BindsTo=`, `PartOf=`,
`After=`, or `Before=` relationship with the bridge, Frank, runtime, or
hardware initializer.

It runs as root with only `/dev/i2c-1` admitted by its device policy and
executes the already-reviewed
`hold_pod3_frank_frozen_reset_once.py` helper directly. That helper:

- accepts only the exact initialized `fc7ffd75` preimage;
- allows the local `frankenfirmware` process but forbids Capybara;
- expresses one fixed `06fc` register-data write;
- confirms exact `fc7ffc75` reset-hold readback;
- has no caller-controlled bus, address, register, value, retry, UART,
  service, or network surface; and
- leaves reset held.

The service suppresses the helper's eight raw snapshot bytes from the
journal, retains fixed failure metadata on stderr, has no automatic restart,
and remains active after a confirmed hold. A failed or ambiguous helper run
must remain failed; it is not retry authority. The prescribed response is
immediate upstream smart-plug power removal.

Static unit tests prove the e-stop has no stack dependency, UART, MQTT,
network, `ExecStop`, or restart directive. A mocked platform test exercises
the strict helper with both the bridge and Frank absent and accepts the exact
fixed platform without requiring either process.

## Coupled, Bounded Restart Pair

The bridge and Frank now `BindsTo=` each other. The existing bridge-before-
Frank ordering remains unchanged. Both use:

```text
Restart=on-failure
RestartSec=5
StartLimitIntervalSec=60
StartLimitBurst=3
```

Therefore starting or restarting either pulls the other into the same closed
subgraph; either becoming inactive deactivates its peer; and repeated
failure is bounded rather than forming an indefinite five-second loop.
The host graph verifier using the pinned generic systemd-247 target fixture
accepts the mutual binding without an ordering cycle. This is not execution
by the Pod's systemd binary.

The runtime and one-shot hardware initializer remain outside the paired
restart: retaining their prepared state permits a bounded bridge/Frank
recovery attempt without repeating hardware initialization.

## Pinned Artifacts

| Artifact | SHA-256 |
|---|---|
| `systemd/eight-local-frank-estop.service` | `cd330cf6c8f4c43894d4564b64659208f3500fd7206fa6ebf227c6eaeecea3b2` |
| `systemd/eight-local-frank-bridge.service` | `e648cf475dfb1f2129c4b2487fe78a81167840cd91f33605683fd616f118ce89` |
| `systemd/eight-local-frank.service` | `c09fc787787b473e34c6a98ff37aff22569d2dcc1fbe2c8a43d2a6bffcefdd59` |
| unchanged strict reset helper | `7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820` |

## Deliberate Limits

- This diff creates an independent e-stop action but does not yet connect it
  to a control watchdog. The future privileged control service must invoke
  it whenever normal stop cannot be positively confirmed.
- The e-stop does not release reset. Release is a separately reviewed
  recovery action.
- The strict helper does not repair a partial initializer or unexpected PCAL
  state. Ambiguity goes to the smart plug, never an inferred register write.
- Offline systemd verification proves syntax and ordering only. Target
  failure transitions still require an attended, non-actuating lifecycle
  test before actuation.
- The current bridge remains command-14-only and stays behind its read-only
  marker. A future control-capable bridge must not inherit that marker name.
- The completed command-14 runner still pins the four units actually
  installed on the Pod. Its executable test harness now substitutes current
  repository-unit hashes only into the disposable rendered test transaction,
  while a separate assertion preserves every original live pin. The
  production runner was not changed to claim this candidate is installed.

## Verification

- 44 affected PCAL, systemd, verifier, and retained-runner tests, PASS;
- 636 full-suite tests, PASS;
- generic systemd graph verification, PASS;
- candidate systemd tests against the `fa939bb` base: two failures and five
  errors, proving the new unit/topology coverage discriminates;
- production command-14 runner diff: zero; its 17 executable tests, PASS;
- 396/396 manifest entries, PASS;
- `git diff --check`, PASS; and
- independent review pending.

## Boundary

- The Pod remains off.
- No SSH, service, UART, I2C, broker, Home Assistant, smart-plug, deployment,
  or backup-drive operation occurred.
- Adding a marker name to a unit does not create or authorize that marker.
- This candidate grants no live or actuation authority.
