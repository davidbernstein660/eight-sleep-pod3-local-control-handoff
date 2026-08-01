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
2. It publishes once to all twenty-three allowed-write topics, followed by
   the four denied-write command topics. The first nonempty payload carries
   a random sixteen-character nonce in the fixed
   `P3ACL1:<nonce>:...` protocol. Nothing prints the nonce.
3. The observer must receive every allowed write, no denied write, and no
   retained probe. It learns the nonce from the first allowed write.
4. Using one publisher connection, the HA side publishes non-retained probes
   to all twenty-three reversed-direction topics first. Discovery probes are
   empty. It then publishes the four allowed-read probes in manifest order:

   ```text
   P3ACL1:<nonce>:R:00
   P3ACL1:<nonce>:R:01
   P3ACL1:<nonce>:R:02
   P3ACL1:<nonce>:R:03:W23-X04-R0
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
