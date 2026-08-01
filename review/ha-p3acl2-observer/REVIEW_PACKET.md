# P3ACL2 HA Observer Offline Review Packet

Status: review-only offline candidate; not authorized for broker use.

## Authority

- Reviewed firmware commit: `3b5b0ef54b39630f9e3d00f9428e02f847bcdad6`
- Protocol: `P3ACL2`
- Canonical manifest hash: `9b1827553663e001f71a7f235cc751f37d1645a1ac417f401f9eb88ee8ca404f`

## Artifacts

- `observer_p3acl2.py`
  - SHA-256: `3dc596f08a19c4b06c39aa70dfa944d3ee2542112a50d4cad933cc8702b3263c`
  - 1,044 lines
- `test_observer_p3acl2.py`
  - SHA-256: `ab04bdcd9a5bce1ba936945d8e9cf7a7b7cb78bbe8d40631af6bec7a1b11818c`
  - 309 lines

## Implemented Boundary

- Accepts twenty-two ordinary allowed writes, then the availability barrier
  after the four denied-write attempts.
- Starts the fixed quiet window at the first barrier-topic arrival.
- Cannot publish responses until the quiet-window completion latch is set.
- Publishes all twenty-three reversed-direction probes before the four
  allowed-read responses.
- Uses MQTT 5 QoS 1, No Local, and Retain As Published for subscriptions.
- Every observer publication remains QoS 0 and non-retained.
- Counts unique allowed and denied topic deliveries, retained deliveries,
  and the eight empty Discovery deliveries.
- Continues bounded counter collection after the first failure while
  retaining the first discriminating category.
- Atomically replaces one owner-only disposition file in the existing
  rollback area and reports exactly the reviewed ten fields.
- Retains no nonce, address, credential, topic, payload, client ID, packet,
  or ACL text.

## Offline Validation

- Python compilation: PASS
- Built-in packet/inert-inventory self-test: PASS
- Focused unit tests: 9 passed
- Diff/whitespace checks: PASS
- Static protocol/privacy scan: PASS

Focused coverage includes:

- barrier-before-quiet response refusal;
- post-barrier ordering failure;
- missing delivery after the quiet window;
- all four denied deliveries counted before the barrier;
- exact success counters and outbound batch order;
- duplicate, malformed, retained, timeout, and broker-failure categories;
- partial outbound counter persistence;
- atomic owner-only replacement and unsafe-target rejection;
- exact ten-field output;
- MQTT Retain-As-Published and No-Local subscription bits.

## Live Isolation

- The live execution token was not used.
- No MQTT connection or broker probe was made.
- Mosquitto customization remains inactive.
- The dedicated account remains absent.
- No Home Assistant reload/restart or Pod contact occurred.

## Reviewer Attention

- Confirm that first-failure category latching while later bounded counters
  continue is the desired diagnostic precedence.
- Confirm that a late ordinary write after the barrier is correctly
  classified as `ordering`, while an absent write at quiet-window expiry is
  `missing`.
- Confirm that live readiness should remain orchestration state rather than
  add an eleventh report field.
