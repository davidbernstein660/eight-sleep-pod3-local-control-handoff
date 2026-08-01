# Frank MQTT / Home Assistant Block 2 Review — 2026-08-01

## Boundary

The Pod is off. This records an offline review and a later offline
real-broker follow-up candidate. It grants no authority to power the Pod,
open SSH, provision production broker credentials or ACLs, install files,
create markers, start services, operate UART/I2C, actuate a side, dispatch
the e-stop, or change Home Assistant.

Reviewed Block-2 work commit:
`14db57594ae0aaf083361092232d8ceb45fbad0c`.

## Independent Review Result

Independent review returned PASS with no blocking defects or findings. The
reviewer reproduced:

- 694 full-suite tests;
- 420/420 manifest entries;
- generic systemd-247 verification;
- a clean `git diff --check`; and
- Python 3.9 grammar plus deferred annotations on all five new target
  sources.

The review traced the bidirectional `SO_PEERCRED` account boundary, root-only
watchdog-tree isolation, fixed privileged lease, confirmed-set-only renewal,
cross-side anti-starvation, loss handling, fixed generic identifier, eight
Home Assistant discovery documents, and non-cascading unprivileged unit
topology. It correctly retained one limitation: the host had no installed
Mosquitto, so the submitted packet tests used a deterministic socket double.

## Real-Broker Follow-up Finding

The limitation was closed offline with an ephemeral extracted Mosquitto
2.0.18 broker and synthetic credentials. No package was installed, no host
service was created or started, and no Pod, Home Assistant, production
broker, production credential, or production ACL was contacted.

The Ubuntu `mosquitto_2.0.18-1build3_amd64.deb` used for the run has
SHA-256:

```text
aa0c041d847a20ba4bc15110e87e6c848a478856d8f6c6bb04610618cfa173ea
```

This matches the package hash in the host's Ubuntu package metadata. Runtime
dependencies were also downloaded from that package source and extracted
under `/tmp`.

The first run against unmodified `14db575` failed deterministically:

```text
AssertionError: broker cleared RETAIN on live retained-command delivery
```

MQTT normally clears the RETAIN bit when forwarding a newly published
retained message to an existing subscription unless the subscription asks
for **Retain As Published**. The submitted subscription requested QoS 1 and
No Local (`0x05`) but not Retain As Published. Consequently, the adapter
could reject a retained command replay after reconnect while accepting the
same retained command once when it was first published live.

## Narrow Candidate Repair

The subscription option is changed from `0x05` to `0x0d`:

```text
QoS 1 | No Local | Retain As Published
```

This does not add a topic, command, duration, device, or service capability.
It preserves the broker's RETAIN bit so the existing application gate
rejects the message on both first delivery and later replay.

The deterministic codec test now decodes every subscription entry and
requires the exact `0x0d` option. A separate explicit integration runner,
`tests/run_pod3_frank_mqtt_mosquitto.py`, uses the production codec and
transport with an ephemeral authenticated Mosquitto and verifies:

- a wrong synthetic password is rejected;
- a retained command remains marked retained on live delivery and replay;
- a fresh non-retained command remains non-retained;
- all eight retained QoS-1 Home Assistant discovery documents replay exactly;
- PING/PINGRESP interoperates; and
- the retained QoS-1 offline Will is delivered exactly.

After the one-byte repair, the same run returned:

```text
MOSQUITTO_AUTH=pass
MOSQUITTO_RETAINED_COMMAND=pass
MOSQUITTO_DISCOVERY_REPLAY=pass
MOSQUITTO_KEEPALIVE=pass
MOSQUITTO_RETAINED_WILL=pass
MOSQUITTO_INTEROP_STATUS=pass
```

This is real-broker wire interoperability with synthetic local inputs. It is
not a production-ACL test, a Home Assistant UI test, a deployment result, or
live authority. The repair and runner require independent review before they
can be incorporated into the later attended-session candidate.
