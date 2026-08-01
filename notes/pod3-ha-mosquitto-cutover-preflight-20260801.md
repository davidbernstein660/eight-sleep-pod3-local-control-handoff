# Home Assistant Mosquitto Cutover Preflight — 2026-08-01

## Boundary

The Home Assistant agent reported PASS from a read-only preflight. No
account, ACL, password, file, broker option, add-on, restart, Home Assistant
state, old Eight Sleep component, or Pod state was changed. This record
grants no broker, Home Assistant, or Pod authority.

The owner confirmed that the HAOS/Mosquitto address has a Firewalla
reservation and that KeePass is the owner-controlled encrypted credential
handoff. Neither the address nor the credential is retained here.

## Sanitized Inventory

- Eclipse Mosquitto 2.1.2 in Home Assistant add-on 7.1.0 is running with
  MQTT 5 on port 1883 and discovery prefix `homeassistant`.
- Custom Mosquitto configuration is supported but inactive. The root-owned
  customization directory is empty, so the proposed filenames do not
  collide.
- The dedicated broker account `eight-local-pod3` is absent.
- Two mandatory internal identities and one currently configured local
  client form the preservation set. One obsolete historical identity is not
  currently configured and must not be re-granted automatically.
- The parked Eight Sleep custom integration remains inactive with no config
  entry or entity.

The exact ACL render preserves the three current identities, gives
`eight-local-pod3` only the four read and twenty-three write topics in
`docs/frank-mqtt-ha-acl-manifest-v1.json`, and contains no Pod wildcard,
broad grant, or unlisted-topic permission. The manifest SHA-256 was
independently rechecked as
`9b1827553663e001f71a7f235cc751f37d1645a1ac417f401f9eb88ee8ca404f`.
QoS and retain behavior remain application-level requirements; the Mosquitto
ACL is not claimed to enforce them.

## Reviewed Future Cutover

A later separately authorized HA-side transaction should:

1. capture the current secret-bearing add-on options in a root-only recovery
   snapshot outside Git;
2. stage the reviewed ACL files root-owned mode `0600` while customization
   remains inactive;
3. derive the broker password hash locally from the KeePass value, store
   only that hash in add-on options, and set
   `password_pre_hashed: true`;
4. append only `eight-local-pod3`, activate the existing `mosquitto`
   customization folder, and restart Mosquitto once;
5. confirm startup and recovery of every preserved client before testing the
   new account; and
6. validate the exact ACL with two independent clients and unique client
   IDs.

ACL evidence must be delivery-based rather than trusting SUBACK or PUBACK
alone. Allowed publishes must reach the observer; allowed subscriptions must
receive an independently published probe; denied publishes must not reach
the observer; and denied subscriptions must not receive an independently
published probe. Every probe must be non-retained. Discovery-topic probes
must be unable to create entities. Final checks must find no retained probe,
new discovery entity/device, or active Eight Sleep custom-integration
entry/entity.

If startup, reconnection, or authorization validation fails, restore the
exact previous options, remove the new account, deactivate customization,
restart once, and prove all preserved clients recover before further
diagnosis. Leave staged ACL files inert until recovery is established.

## Current Disposition

The broker prerequisites and read-only cutover preflight are satisfied as
reported. Provisioning is not authorized. The next step is independent
review and merge of this sanitized record and the canonical manifest. Only
after that may the owner separately decide whether to authorize the single
coordinated HA-side cutover. The Pod remains outside that operation.
