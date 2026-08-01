# P3ACL2 HA Observer Live-Wrapper Correction Review Packet

Status: review-only offline candidate; not authorized for broker use.

## Authority and Range

- Reviewed firmware commit: `3b5b0ef54b39630f9e3d00f9428e02f847bcdad6`
- Protocol: `P3ACL2`
- Canonical manifest hash: `9b1827553663e001f71a7f235cc751f37d1645a1ac417f401f9eb88ee8ca404f`
- Prior observer review head: `4af08ab716d25107cdfa70392a9ba6db55de5f6d`
- Publication branch: `agent/ha-p3acl2-observer-review-20260801`

## Corrected Artifacts

- `observer_p3acl2.py`
  - SHA-256: `a40b2fec37783574569df5eaf83fa2a20d9224fef500781d9591a59c0426615c`
  - 1,141 lines
- `test_observer_p3acl2.py`
  - SHA-256: `2b569fe3ca500d80a2d0637506723b80a95aeb586e07f51dcd3be8fc0f32a431`
  - 554 lines

## Live-Wrapper Corrections

- Rejects every invalid live execution token with exit status 64 before
  changing core limits, checking identity, reading any file, persisting any
  disposition, constructing an MQTT client, or making a network call.
- After the exact valid token, disables and verifies core dumps and requires
  effective UID 0 before persistence.
- Atomically replaces any stale disposition with the default ten-field
  `failed`/`boundary` record before ACL or rollback input loading and before
  any MQTT object or connection.
- Leaves the pre-armed boundary record in place if later session setup or
  final persistence cannot complete.
- Preserves the 900-second pre-run arming window only until the first valid
  ordinary P3ACL2 message establishes the nonce.
- Replaces that arming deadline with an independent 20-second active-run
  deadline, which is shorter than the firmware's 30-second probe window.
- Classifies an active-run expiry without the barrier as `missing` and
  terminates promptly instead of retaining the unused arming time.
- Opens ACL and rollback inputs with `O_NOFOLLOW`, checks metadata on the
  opened descriptor, and requires a root-owned mode-0600 regular file within
  the bounded input size.

The previously reviewed protocol behavior remains unchanged:

- twenty-two ordinary allowed writes precede the barrier;
- responses remain gated on the barrier and quiet-window completion;
- all twenty-three reversed-direction probes precede the four allowed-read
  responses;
- observer publications remain QoS 0 and non-retained;
- exactly ten sanitized disposition fields are emitted and retained.

## Offline Validation

- Python compilation: PASS
- Built-in packet/inert-inventory self-test: PASS
- Focused unit tests: 14 passed
- Diff/whitespace checks: PASS
- Static capability/privacy scan: PASS

The five added boundary regressions prove:

- an invalid execution token causes zero core-limit, identity, persistence,
  input-read, observer-session, network-construction, or output activity;
- an authorized run pre-arms before observer-session work and replaces a
  synthetic stale PASS record;
- a non-root authorized attempt cannot persist or start a session;
- the first valid ordinary message discards the remaining 900-second arming
  window and a missing barrier fails under the independent active deadline;
- a symlinked input is rejected by the no-follow reader.

All nine prior protocol, ordering, counter, retention, failure-persistence,
atomic-write, and wire-option regressions continue to pass.

## Live Isolation

- The live execution token was not used.
- No MQTT connection, broker probe, or retained publication was made.
- Mosquitto customization remains inactive.
- The dedicated account remains absent.
- No Home Assistant configuration, reload, restart, or Pod contact occurred.

## Reviewer Attention

- Confirm that the exact execution token is the correct authorization
  boundary and that exit 64 with no report is preferable for invalid tokens.
- Confirm that pre-arming after verified core/root checks, but before every
  ACL, rollback, credential, and MQTT action, closes the stale-PASS window.
- Confirm that the first schema-valid ordinary nonce-bearing message is the
  correct active-run boundary and that 20 seconds is safely inside the
  firmware's 30-second run.
- Confirm that `missing` is the correct fixed category when an active run
  starts but its barrier never arrives.
- Confirm that root-owned mode-0600 regular-file checks via an opened
  no-follow descriptor satisfy the ACL/rollback input boundary.
