# Session Pause Status

## Checkpoint — 2026-08-01

The selected release-1 architecture is:

```text
stock Frank --connects--> owner AF_UNIX bridge
                                  |
                                  v
                    unprivileged MQTT adapter
                                  |
                                  v
                       Home Assistant discovery
```

Stock Frank remains the only long-running owner of the Frozen and Sensor
UARTs. Firewalla is the accepted external network boundary for this hybrid
milestone. No fully open Frank replacement is part of release 1.

The full command-14 offline gate passed independent review. Successive bounded
diagnostics localized the live compatibility failure to a status body over the
old sixteen-line ceiling. The reviewed bounded-extension repair was merged at
`99b2843`; one authorized transaction then accepted a fresh inactive status,
observed zero Frank `/dev/i2c-1` descriptors at the reviewed boundary, and
completed stop, protected evidence retention, marker removal, staging cleanup,
and host validation. The owner confirmed final power-off.

`START_HERE.md` owns the current repository verification state and exact
offline action. `NEXT_PHYSICAL_STEPS.md` owns the complete exit gate.

## Review Disposition

The read-only command-14 baseline is complete. Its runner is reviewed, but the
successful one-use authority is consumed and grants no further Pod action.

Control-core Change A passed independent review and was merged at `fa939bb`.
Change B passed independent review and was merged at `58c0635`: the
distinct-marker root-I2C e-stop is stack-independent, and bridge/Frank form a
mutually bound, explicitly rate-limited restart pair. Those unit files remain
undeployed and their target restart behavior has not run. The exact next
action is independent offline review of privileged control/watchdog Block 1.
It uses a fixed 30-second MCU lease, separate 40-second liveness deadline,
arm-before-control state, and systemd `OnFailure=` e-stop dispatch from an
independent no-control watchdog process. The local client socket remains
root-only pending Block 2's separate unprivileged identity boundary. The MCU
countdown is not yet proven to enforce autonomous expiry. MQTT and Home
Assistant remain downstream. Any later powered or actuator-affecting step
requires fresh owner authority.

## Release Scope

Command 14 supplies native current/effective and target levels, not physical
temperature measurements. Release 1 will use the owner-selected level-derived
Home Assistant display, label it explicitly, expose the native effective
level, and use liveness-renewed leases no longer than 900 seconds.

Measured display-only temperatures are release 2. The retained A-0 capture
proved autonomous opcode-`0x41` left/right/heatsink measurements, and J10
terminal 5 is a proven receive-only 38400-baud tap candidate. A local Frank
raw-stream sink also remains a research candidate: current ninesleep source
accepts plain TCP on port 1337 and parses `frzTemp` and `bedTemp`, contrary to
the review claim that TLS interception is necessarily required. Neither path
is selected or authorized yet, and neither blocks release 1.
