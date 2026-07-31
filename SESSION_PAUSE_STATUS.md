# Session Pause Status

## Checkpoint — 2026-07-31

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

Historical live evidence says the namespace probe and persistent installation
completed. A real start prepared runtime and hardware, but the bridge failed
before Frank started because target Python lacks `dataclasses`. The diagnostic
bridge exposed that exception and cleaned up. Commit `be40028` removed
`dataclasses` and `decimal`; a later no-change target probe returned `ok` for
`enum` and `threading`.

The four units were left stopped with no enable marker, and the target retained
the preceding `aa0bf275…` core rather than candidate `ad16e33b…`. Those are
historical target facts, not claims reverified from this live Linux session.

At repository HEAD `c2a250d`, the manifest covers 308 entries and all 567 named
tests pass. Only 74 cover the active Frank path. The nine tests for
`scripts/run_pod3_frank_installed_command14_once.sh` are static assertions,
and the stock-root systemd verifier currently exits zero with `SKIP` because
its temporary fixture is absent.

## Review Disposition

The command-14 runner is **not ready and not authorized**. Independent review
confirmed its cleanup, signal, raw-journal, atomic-install, hash-continuity,
freshness, success-teardown, and executable-test gaps. It also found that the
`/proc/$pid/fd/*` glob can report zero I2C descriptors when the process or
directory is absent, vacuously passing a primary acceptance criterion.

The exact next action is offline code work only:

1. harden the runner and protected evidence path;
2. add bounded bridge error reporting and sequenced/fresh status;
3. replace static runner assertions with executable failure-path tests;
4. rebuild the disposable stock-systemd fixture from a retained stock rootfs;
5. run focused and full verification; and
6. obtain independent review of the exact diff.

Only after that review may the owner consider Firewalla/smart-plug
reconfirmation, a cold power cycle, fresh live authority, and one attended
command-14-only transaction.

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

The current live Linux root is non-persistent. Preserve subsequent reviewed
work in small pushed commits or relocate the working tree before larger work.
