Done for release 1 = Home Assistant can set and confirm independent left/right
level-derived effective temperatures through stock Frank over local MQTT, with
availability and renewable finite leases no longer than 900 seconds.

Done for release 2 = Home Assistant replaces those level-derived values with
independently measured left/right temperatures. Command 14 does not provide
that measurement.

# Start Here

## Current State — 2026-08-03

**Release 1 is complete, deployed, and in daily use.** The Pod runs the local
control stack from its own enabled boot target, connects to the owner's
Mosquitto broker, and is operated entirely from Home Assistant. Nothing
contacts Eight Sleep's cloud.

- **Deployed code commit:** `d61e218`. Its ledger record is `c908bde`; no
  file under `scripts/` or `systemd/` differs between them.
- **Verification at this head:** 869 full-suite tests PASS, generic
  systemd-247 verifier PASS, `sha256sum --check MANIFEST.sha256` PASS over
  450 entries, `git diff --check` clean.
- **Broker ACL manifest:** `docs/frank-mqtt-ha-acl-manifest-v1.json`,
  SHA-256 `c10c00eb8f2e07ed74582fbc568742b0cd87a59c5951d0579a2966267181a470`,
  seven exact reads and thirty-one exact writes, no wildcards. The Home
  Assistant side has matched it.

### What works, proven live

- Independent left/right thermal control with the thermoelectric system
  reaching full power: the owner measured a smooth ramp to a settled 247 W at
  maximum demand, with continuous pump operation and load-following fans.
- Autonomous MCU lease expiry: actuation stops on its own if every layer of
  software dies.
- Owned prime (water-loop purge) as a Home Assistant switch, renewal-leased,
  with a non-renewable sixty-minute session cap.
- An independent watchdog and a hardware PCAL/I²C e-stop, both exercised.
- Supervised in-place recovery: a control failure reconciles without losing
  the process, the control socket, or the owner's setpoint.

### Home Assistant entities (stable identities)

Device `eight_local_pod3_local`, "Eight Sleep Pod 3 local control":

| Kind | `unique_id` | Purpose |
|---|---|---|
| climate | `eight_local_pod3_local_left_climate` / `..._right_climate` | Precise target; modes `off`/`auto` |
| number | `..._left_level_step` / `..._right_level_step` | Stock-scale −10…+10; one step = ten native levels; zero stops |
| switch | `eight_local_pod3_local_prime` | Prime water loop |
| binary_sensor | `eight_local_pod3_local_water` | Water level; `problem` class; `low`/`ok` |
| sensor | `..._left_native_level` / `..._right_native_level` | Native effective level |
| sensor | `..._left_lease_remaining` / `..._right_lease_remaining` | Countdown |
| sensor | `..._left_fault` / `..._right_fault` | `none`, `water-level`, `unexpected-prime` |

The displayed temperature is **level-derived**, not measured:
`°F = 82.5 + 0.275 × native_level`. Never present it as a sensor reading.
Any temperature quantizing to native zero (about 82.37–82.63 °F) stops the
side, exactly as a zero level step does.

### Timing contract (all test-enforced)

| Constant | Value |
|---|---|
| MCU lease | 120 s, renewed every 30 s |
| Client liveness deadline | 130 s |
| Thermal operation deadline | 25 s |
| Prime liveness / renewal | 25 s / 10 s |
| Prime session cap / cooldown | 3600 s / 60 s |
| Prime operation deadline | 90 s |
| Recovery deadline / retry | 180 s / 5 s |

Every control operation confirms through a bounded settle, because this
firmware's status document lags an accepted command. Removing a settle, or
adding an operation without one, reintroduces a defect class that has cost
this project several powered sessions.

## The Single Next Action

**There is none pending.** The system is in routine use. Work resumes only
when the owner reports a problem or authorizes a new feature.

- `docs/operations-runbook.md` owns how to run anything against the Pod.
- `NEXT_PHYSICAL_STEPS.md` owns the live-work boundary.
- `PROGRESS_LEDGER.md` owns sequence position and completion history.

## Open Items

None of these is authorized work; each needs the owner to ask.

1. **`-100` fresh-restart readback.** Immediately after a service restart the
   native effective level can read `-100`, which renders as a misleading
   55 °F. Home Assistant recorder evidence over a hundred idle minutes shows
   the value otherwise decays physically toward ambient and never reaches
   `-100`, so it is a first-read artifact, not the commanded-off
   representation. No semantic change was made. A narrow guard that withholds
   the first current-temperature publish is available if it recurs.
2. **Is `heatLevel` actually measured?** The same evidence showed the value
   tracking room ambient while idle, which a pure drive value would not do.
   That challenges but does not overturn the standing conclusion that no
   command-14 field is a measurement. The clean test is to correlate it
   against this repository's passive UART temperature captures — release-2
   investigation, not a relabelling exercise.
3. **Front LED off switch.** The vendor map identifies `P1_3` as the RGB LED
   enable on the same PCAL6416A the e-stop drives, so it is a safety-adjacent
   change needing careful review. The owner is using opaque tape meanwhile.
4. **Bed-tap gestures.** `doubleTap`/`tripleTap`/`quadTap` already arrive in
   command-14 status and are deliberately validated then discarded.
5. **Wake alarms.** Native commands 2/5/6/16 exist in the reference command
   map; their argument formats are unstudied.
6. **Continuous-operation soak tests and health monitoring.** Deferred by the
   owner until routine use settles.
7. **Real measured temperatures (release 2).** Passive receive-only UART tap
   or the local firmware stream; both are new data paths requiring review.

## Standing Boundaries

- Every powered Pod action requires **fresh owner authorization** and a
  confirmed cold power-off beforehand. Authorization is single-use.
- The owner physically powers the Pod on and off. Never assume power state,
  and never ask the owner to power on before the host preconditions in the
  runbook have been verified.
- Raw retained evidence must never be printed to a terminal, pasted into an
  AI, or committed. Only fixed identity-free classifications may cross.
- Deployment inputs under `/home/ubuntu/Downloads/pod3-mqtt-control/` are
  private: never print, commit, or echo their contents.
- A tripped e-stop has no unattended release; recovery is a power cycle or an
  authorized transaction. That is deliberate.
- Stopping Frank or the bridge does not stop an MCU lease or prime.
- The upstream smart plug remains the final fallback whenever software state
  is uncertain.

Design evidence and architecture are in `docs/frank-local-control-plan.md`.
Everything under `docs/` and `notes/` that is not linked from this file is
retained evidence or superseded design history; do not infer current state
from it.
