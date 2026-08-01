# P3ACL2 HA Observer Exact-Topic Run-Start Correction Review Packet

Status: review-only offline candidate; not authorized for broker use.

## Authority and Range

- Reviewed firmware commit: `3b5b0ef54b39630f9e3d00f9428e02f847bcdad6`
- Protocol: `P3ACL2`
- Canonical manifest hash: `9b1827553663e001f71a7f235cc751f37d1645a1ac417f401f9eb88ee8ca404f`
- Prior observer review head: `9c404143ecef5159b904e489077a7fca7a313bc6`
- Publication branch: `agent/ha-p3acl2-observer-review-20260801`

## Corrected Artifacts

- `observer_p3acl2.py`
  - SHA-256: `c03296fb7fefff3d48a868f4500e4c2a6bbed40053e53567b126e6ac2c34d5be`
  - 1,143 lines
- `test_observer_p3acl2.py`
  - SHA-256: `febaae341284931c50ebe8b37b0b9ad9e988c22e12191b6103f2b138b4fa9eb6`
  - 643 lines

## Narrow Correction

- The active run now starts on the first delivery whose topic is any one of
  the four exact read topics or twenty-three exact write topics.
- Topic admission starts the run before retained, direction/category, payload,
  nonce, or Discovery-empty validation.
- Denied-write, malformed, retained, and empty-Discovery evidence therefore
  all discard the remaining 900-second arming window.
- The independent active-run deadline remains 20 seconds, shorter than the
  firmware's 30-second coordinated probe window.
- The observer continues bounded counter and first-failure collection until
  the barrier quiet window wins or the active deadline expires.
- Deliveries outside the exact twenty-seven-topic inventory do not start the
  run.
- The stale-PASS/pre-arm regression now uses an identity-neutral synthetic
  persistence boundary. Production atomic-file behavior remains covered by
  its separate owner/mode/replacement tests.

No other protocol or live-wrapper behavior changed. Exact-token rejection,
core/root gating, pre-armed ten-field boundary failure, root-only no-follow
inputs, non-retained observer publications, response ordering, and atomic
final disposition behavior remain as previously reviewed.

## Exact Delta Against Prior Head

- `observer_p3acl2.py`: 4 insertions, 2 deletions
- `test_observer_p3acl2.py`: 92 insertions, 3 deletions
- `REVIEW_PACKET.md`: documentation-only update to this packet

## Offline Validation

- Python compilation: PASS
- Built-in packet/inert-inventory self-test: PASS
- Complete focused suite as root: 18 passed
- Complete focused suite as numeric UID/GID 1000: 18 passed
- Diff/whitespace checks: PASS
- Static protocol/privacy scan: PASS

The four added timing regressions prove that each of the following first
deliveries replaces the 900-second arming window with the active deadline:

- a denied-write delivery on an exact read topic;
- a malformed payload on an exact allowed-write topic;
- a retained delivery on an exact subscribed topic; and
- an empty Discovery delivery on an exact Discovery write topic.

Each case also verifies its bounded counter and fixed failure-category
semantics. The independently reproduced UID-1000 suite verifies that the
pre-arm ordering test no longer conflates mocked live EUID checks with the
production atomic writer's real filesystem-ownership checks.

## Live Isolation

- The live execution token was not used.
- No MQTT connection, broker probe, or retained publication was made.
- Mosquitto customization remains inactive.
- The dedicated account remains absent.
- No Home Assistant configuration, reload, restart, or Pod contact occurred.

## Reviewer Attention

- Confirm that exact subscribed-topic admission, rather than successful nonce
  validation, is the correct active-run boundary.
- Confirm that the existing first-failure latch plus bounded counters preserves
  useful evidence after malformed, denied, retained, or empty-Discovery run
  starts.
- Confirm that the barrier/quiet window correctly remains able to finish the
  inbound phase before the 20-second active deadline.
- Confirm that the identity-neutral pre-arm ordering test remains distinct
  from the separate production atomic-file security tests.
