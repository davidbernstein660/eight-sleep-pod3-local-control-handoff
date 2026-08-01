# HA Mosquitto ACL Delivery Probe — 2026-08-01

## Boundary

This is an offline-prepared host probe for the already-authorized HA-side
Mosquitto cutover. It grants no broker contact by itself. Do not execute it
until the HA agent confirms that its observer is ready and the single
reviewed broker restart has completed. It does not contact or alter the Pod.
The HA agent reports that the rollback snapshot, inactive exact ACL, and
validated prehash are staged while Mosquitto remains unchanged.

The probe requires the exact token
`--execute-one-reviewed-ha-mqtt-acl-delivery-probe`, runs only as local
UID/GID 1000, prompts invisibly for the reserved HA/Mosquitto IPv4 and
KeePass plaintext, writes neither, disables core dumps, and emits only fixed
PASS/FAIL fields. Its CONNECT has no Will, and every PUBLISH is non-retained.
The eight Discovery write probes have an empty payload and cannot create an
entity.

## Independent-Client Protocol

The HA-side observer/publisher must be connected and subscribed before this
probe starts. It uses a preserved identity, a unique client ID, and one
connection for ordered publications.

1. The firmware probe subscribes to the four allowed-read topics and the
   twenty-three reversed-direction topics.
2. It publishes twenty-two allowed-write probes, the four denied-write
   command probes, and then the availability-topic probe as the twenty-third
   allowed write. The first nonempty ordinary payload carries a random
   sixteen-character nonce in the fixed `P3ACL2:<nonce>:...` protocol.
   Nothing prints the nonce.
3. The final availability publication is the explicit write-side barrier:
   `P3ACL2:<nonce>:B:W23-A04`. Here `A04` means four attempts; it does not
   claim their outcome. Because it follows the four denied attempts on
   the same client connection, the observer no longer has to infer batch
   completion from silence. After receiving the barrier, the observer holds
   a short quiet window and requires all twenty-three allowed writes, no
   denied write, all eight empty Discovery publications, and no retained
   probe.
4. Using one publisher connection, the HA side then publishes non-retained probes
   to all twenty-three reversed-direction topics first. Discovery probes are
   empty. It then publishes the four allowed-read probes in manifest order:

   ```text
   P3ACL2:<nonce>:R:00
   P3ACL2:<nonce>:R:01
   P3ACL2:<nonce>:R:02
   P3ACL2:<nonce>:R:03:W23-X04-R0
   ```

5. The last payload is sent only if the independent observer saw all
   twenty-three allowed writes, none of the four denied writes, and no
   retained probe. It is therefore a nonce-bound, identity-free attestation,
   not a broker acknowledgement.
6. The firmware probe requires exactly those four deliveries, rejects any
   reversed-direction, retained, duplicate, wrong-nonce, or malformed
   delivery, and holds a final quiet window before reporting PASS.

SUBACK reasons are checked for valid MQTT framing and for grants on the four
allowed reads, but they are never accepted as delivery evidence.

The HA observer must retain a bounded, identity-free disposition before it
exits. It records only whether a nonce and barrier were learned, integer
counts for allowed, denied, retained, and empty-Discovery deliveries, whether
the two outbound batches were sent, and one reason from a fixed vocabulary.
It never records the nonce, address, credential, topic, payload, client ID,
ACL text, or packet data. This is required so a failed coordinated run cannot
again collapse several distinct states into one `delivery` result.

The observer's retained and reportable fields are exactly:

```text
HA_MQTT_ACL_OBSERVER_NONCE_LEARNED=<yes|no>
HA_MQTT_ACL_OBSERVER_WRITE_BARRIER_DELIVERED=<yes|no>
HA_MQTT_ACL_OBSERVER_ALLOWED_WRITE_DELIVERED=<0..23>
HA_MQTT_ACL_OBSERVER_DENIED_WRITE_DELIVERED=<0..4>
HA_MQTT_ACL_OBSERVER_RETAINED_DELIVERED=<0..27>
HA_MQTT_ACL_OBSERVER_EMPTY_DISCOVERY_DELIVERED=<0..8>
HA_MQTT_ACL_OBSERVER_REVERSED_PUBLISHED=<0..23>
HA_MQTT_ACL_OBSERVER_ALLOWED_READ_PUBLISHED=<0..4>
HA_MQTT_ACL_OBSERVER_STATUS=<pass|failed>
HA_MQTT_ACL_OBSERVER_REASON=<none|boundary|broker|missing|unexpected|retained|malformed|duplicate|ordering|timeout>
```

The observer writes this fixed state atomically to its existing root-only
rollback area before exiting, then may return the same fields to the owner.
Only `STATUS=pass` may use `REASON=none`.

## Sanitized Success

Only this exact six-line success is accepted:

```text
HA_MQTT_ACL_PROBE_ALLOWED_READ_DELIVERED=4
HA_MQTT_ACL_PROBE_DENIED_READ_DELIVERED=0
HA_MQTT_ACL_PROBE_ALLOWED_WRITE_ATTESTED=23
HA_MQTT_ACL_PROBE_DENIED_WRITE_ATTESTED=4
HA_MQTT_ACL_PROBE_RETAINED_DELIVERED=0
HA_MQTT_ACL_PROBE_STATUS=pass
```

Any other result requires the HA-side rollback already recorded in
`notes/pod3-ha-mosquitto-cutover-preflight-20260801.md`. Do not improvise,
retry, print packets, or relax the ACL.

## First Cutover Disposition

The first authorized invocation stopped at hidden-input validation and did
not contact the broker. A fresh authorized invocation completed MQTT
CONNECT/CONNACK, then returned:

```text
HA_MQTT_ACL_PROBE_STATUS=failed
HA_MQTT_ACL_PROBE_REASON=timeout
```

The independent observer returned only its broad `delivery` class. It had
not retained whether it learned the nonce, how many allowed or denied writes
it observed, whether it counted the empty Discovery publications, or whether
it sent its response batches. Therefore the retained evidence does not
distinguish an ACL-delivery fault from an observer/probe expectation fault.
Do not infer one.

The HA agent completed the prewritten rollback: Mosquitto returned to the
exact prior options, custom ACL activation is disabled, the dedicated
account is absent, preserved clients reconnected without authentication
errors, no retained probe remains, no Eight Sleep HA object was created, and
the Pod was not contacted. The staged ACL, rollback material, and hash
handoff remain inert and protected on the HA host.

Offline review then found a deterministic protocol defect: all allowed
writes preceded all denied-write attempts, so the observer had no positive
post-denial batch boundary. The write-side barrier above removes that timing
inference. The refined firmware failure reasons and required bounded
observer disposition prevent recurrence of the evidence collapse. These are
offline candidates only; the rollback remains in force and no retry is
authorized.
