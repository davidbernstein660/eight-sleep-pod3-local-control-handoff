# Frank MQTT / Home Assistant Block 2 Candidate — 2026-08-01

## Boundary

This is an offline review candidate. The Pod is off. It grants no authority
to power the Pod, open SSH, create an account, provision broker credentials or
ACLs, install files, create markers, start services, operate UART/I2C, actuate
a side, fire the e-stop, or change Home Assistant.

Base: merged Block 1 at `95d4bf4`.

## Resulting Architecture

```text
Home Assistant
      |
      | four exact MQTT command topics
      v
eight-local-mqtt (unprivileged; AF_INET + AF_UNIX; no devices)
      |
      | /run/eight-local-frank-control.sock
      | root:eight-local-mqtt 0660 + exact SO_PEERCRED
      v
root Frank control bridge (fixed request schema and 30-second lease)
      |
      v
stock Frank ---- sole UART owner

separate root watchdog ----OnFailure----> independent I2C reset-hold e-stop
```

The MQTT process has no lease-duration field, hardware path, service-control
surface, watchdog-state write, prime command, or generic Frank command. The
privileged service accepts only exact root peers or the exact dedicated
`eight-local-mqtt` account and continues to own range, rate, lease, status,
and stop validation.

The root-only `/run/eight-local` tree is unchanged. The client socket moved to
the direct `/run/eight-local-frank-control.sock` path so the MQTT account does
not gain traversal of watchdog state or volatile Pod identity.

## Home Assistant Contract

The candidate publishes eight retained discovery documents:

- left and right native MQTT climate entities;
- left and right native effective-level sensors;
- left and right remaining-lease sensors; and
- left and right fixed-slug fault sensors.

The climate `current_temperature` and target are the documented linear
conversion from native level `-100..100` to `55..110 °F`, centered on
`82.5 °F`. They are explicitly named **level-derived effective
temperatures** and are not physical measurements. Native levels remain
visible separately.

Ordinary state is non-retained. Availability uses the standard retained
online/offline record and retained QoS-1 last will. Discovery is retained
QoS 1. The adapter uses clean MQTT 5 sessions and subscribes to exactly four
non-wildcard command topics.

`off` positively requests and confirms a side stop. `heat` and `cool` mode
messages alone never actuate. A fresh, non-retained, validated temperature
command in the current MQTT session is required to begin a lease.

## Renewal And Failure Behavior

- The adapter sends no duration; the privileged service always chooses 30
  seconds.
- A confirmed set schedules renewal at 10 seconds.
- Status, explicit stop, stop-all, polling, mode hints, malformed commands,
  and retained/replayed commands cannot renew.
- The privileged global five-second limiter remains authoritative.
- New commands overwrite only the pending value for their side.
- Due renewals take precedence over chatter, so one side cannot starve the
  other.
- Broker loss, adapter teardown, or control unavailability clears all renewal
  intent. Broker loss also attempts a confirmed stop-all.
- If that stop cannot be confirmed, non-renewal permits the 30-second MCU
  lease to expire and the independent watchdog dispatches the e-stop at its
  40-second client-liveness deadline.
- A recovered MQTT session starts with no renewal intent. Old broker commands
  are not replayed; a fresh command is required.

## MQTT And Credential Boundary

The adapter accepts only a canonical RFC1918 numeric IPv4 address and port
1883. This deliberately uses the owner-approved Firewalla boundary; TLS is
not claimed. The public MQTT/discovery node is the fixed generic
`pod3_local`; it cannot be supplied from deployment data and therefore cannot
accidentally become a Pod serial or label. Configuration is exact-schema
JSON. The final directory must be
root-owned, group `eight-local-mqtt`, mode 0750; both files must be
root-owned, group `eight-local-mqtt`, mode 0640. Secret values never enter
logs, representations, Git, discovery, or state.

The broker account must be dedicated. Its future ACL should permit:

- subscribe: the four exact command topics only;
- publish: this node's state/availability topics and its eight exact
  discovery topics only; and
- no wildcard publish, no other Pod topic, and no administrative operation.

Stable broker IPv4, the dedicated username/password, target account
availability, and broker ACL creation remain deployment inputs. They are not
invented or committed by this candidate.

## Systemd

`eight-local-frank-mqtt.service`:

- runs as `eight-local-mqtt`, never root;
- has an empty capability bounding set and closed device policy;
- admits only AF_UNIX and AF_INET;
- has no `OnFailure=` safety edge and no dependency that can stop the
  bridge/Frank pair;
- retries broker/control availability inside the adapter without renewing;
- has no `[Install]` section and remains marker-gated; and
- is included in the generic systemd-247 verifier and the closed local unit
  graph.

## Offline Tests

The new tests cover:

- exact level conversion, topics, discovery payloads, state/fault mapping,
  and identity suppression;
- MQTT CONNECT, retained QoS-1 discovery, exact-topic SUBSCRIBE/SUBACK,
  non-retained QoS-0 state, QoS-1 inbound command/PUBACK, packet bounds, and
  protocol/timeout failure;
- root/group/mode/no-follow deployment-file checks and redacted config
  representation;
- confirmed-set-only renewal, ten-second cadence, global five-second
  serialization, latest-only debounce, cross-side anti-starvation,
  non-actuating modes, positive stop, mismatch cancellation, retained and
  QoS-1 duplicate suppression, control-unavailable backoff, and disconnect
  stop-all;
- an unauthorized local peer rejected by `SO_PEERCRED`;
- Python 3.9 grammar and the absence of hardware/service/lease authority; and
- the unprivileged systemd sandbox and generic systemd-247 graph.

The host does not provide a local Mosquitto executable. MQTT wire behavior is
therefore exercised through the real codec/transport against a deterministic
broker socket double, not claimed as a real-broker integration result.

## Later Attended Sequence

After independent review and a separate owner authorization, one combined
session should:

1. run the last known-good non-actuating command-14 preflight before unit
   replacement;
2. verify/create the dedicated account and fixed broker configuration without
   printing secrets;
3. install the reviewed scripts and seven units, but start no actuation;
4. run non-actuating lifecycle, restart-pair, and start-limit checks;
5. prove the e-stop with the stack alive and with bridge/Frank dead;
6. verify MQTT discovery, availability, and non-actuating stop/status paths;
7. only then use the smallest useful level and a 30-second lease, cease
   renewal, observe countdown expiry and confirmed inactive state; and
8. stop everything, remove markers/staging, retain bounded evidence, and
   power off.

Every phase needs pre-written abort criteria. No failure permits improvising
forward into actuation.
