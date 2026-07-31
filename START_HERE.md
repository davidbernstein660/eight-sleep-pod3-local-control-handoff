Done = Home Assistant displays both side temperatures and can set them, through stock Frank over MQTT.

# Start Here

## Current State — 2026-07-31

- The permanent path is stock Frank connecting to the owner bridge at
  `/run/eight-local/dac.sock`, followed by MQTT and native Home Assistant
  discovery. The direct-UART runtime is retired.
- The target namespace probe passed. The four reviewed units and six helper
  scripts are installed but stopped; the enable marker is absent.
- The bridge-only diagnostic identified the exact startup failure:
  target Python lacks `dataclasses`. It installed the diagnostic bridge,
  captured the exception, and cleaned up without starting hardware or Frank.
- Commit `be40028` replaces both dataclasses with immutable `__slots__`
  records, removes `decimal`, and makes the protocol core accept Frank's
  native integer level. All 558 tests passed and `MANIFEST.sha256` verified
  306/306. The target still has the preceding core until commissioning.
- A subsequent read-only target probe returned `ok` for `enum` and
  `threading`. No marker, file, service, or hardware state changed. The
  complete deployed import surface is now proven.
- The Pod is powered on. Power-cycle it before commissioning so the fixed
  hardware initializer sees its required cold PCAL state.

## Single Next Action

Review the committed candidate
`scripts/run_pod3_frank_installed_command14_once.sh`. It must receive
separate execution authority after review. One attended run will:

1. verify the retained installation and new core by exact SHA-256;
2. replace only the installed protocol core;
3. create the marker and start the four command-14-only units;
4. require a privacy-filtered, fully inactive first status;
5. prove Frank holds no `/dev/i2c-1` descriptor; and
6. leave the read-only services active only on success, otherwise stop them,
   remove the marker, preserve journals, and require a power cycle.

Do not reuse the old bridge-only diagnostic or monolithic installer.

## Remaining Work

- Command-14 commissioning: candidate ready; focused review and fresh live
  authority pending.
- Add a Frank control adapter with bounded setpoints, finite leases,
  command-18 confirmation, bounded prime, and independent reset fallback.
- Add bidirectional MQTT and native Home Assistant discovery for two climate
  entities plus availability/status sensors. Convert HA temperatures at this
  edge; Frank's protocol core remains integer-level only.

## Authority And Safety Boundaries

- This repository grants no Pod power, SSH, service, hardware, broker,
  Home Assistant, installation, or deployment authority.
- No prime, temperature, duration, or other actuator command exists in the
  command-14 commissioning transaction.
- Before command 13 can exist, command 18, positive inactive confirmation,
  and independent PCAL reset fallback must precede teardown.
- If software cannot confirm an inactive actuator state, use the smart plug.

Detailed evidence is in `docs/frank-local-control-plan.md`; operator steps
are in `NEXT_PHYSICAL_STEPS.md`.
