# Session Pause Status

## Checkpoint — 2026-07-31

The selected architecture is:

```text
stock Frank --connects--> /run/eight-local/dac.sock <-- owner bridge
                                                         |
                                                         v
                                     MQTT <-> Home Assistant discovery
```

The namespace probe and persistent installation are complete. A real start
proved runtime and hardware preparation, but the bridge failed before Frank
started because target Python lacks `dataclasses`. The reviewed diagnostic
bridge exposed that exact exception and cleaned up.

Commit `be40028` replaces the two dataclasses with immutable `__slots__`
records, removes `decimal`, and narrows control to Frank's native integer
level. Its complete offline suite passed. A later read-only target command:

```sh
python3 -c 'import enum, threading; print("ok")'
```

returned exactly `ok`. It made no file, marker, service, or hardware change.
The deployed import surface is fully resolved.

The four custom units are stopped and their marker is absent. The diagnostic
bridge is installed, while the target protocol core remains the older
`aa0bf275…` build. The reviewed candidate core is `ad16e33b…`.

The only next candidate is
`scripts/run_pod3_frank_installed_command14_once.sh`: verify retained hashes,
install the new core, start the command-14-only stack, require an idle
privacy-filtered status, and prove Frank has no I2C descriptor. It is not yet
authorized. Power-cycle the currently powered-on Pod before executing it so
the initializer starts from cold PCAL state.

After command 14 works, remaining implementation is limited to the Frank
control adapter and bidirectional MQTT/Home Assistant discovery. The
direct-UART runtime and monolithic installer remain retired.
