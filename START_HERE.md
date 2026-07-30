# Start Here

## Architecture Realignment — 2026-07-30

The Pod is powered off. Two attended direct-UART primes completed and stopped
cleanly. A later source-frozen ten-minute prime was manually stopped at
roughly four minutes with the smart plug after the assistant and operator
lost shared timing context; it had not exceeded its ten-minute deadline.
This was a supervision/coordination failure, not evidence of a missed helper
deadline. The owner reported immediate stop, no leaks, and a clean
post-power-off inspection. No further live action is currently authorized.

The temporary proposal to make Frank the ordinary thermal driver is
deferred. Its stock `dac.sock` path sits under `/persistent`, but accepted
hardening deliberately leaves eMMC p3 unmounted. Its kernel read-only flag
is boot-volatile evidence, not a gate for UART-only work. Making
Frank safe would also require a new no-flash UART proxy, p3 substitute,
Sensor/expander isolation, and telemetry backend rewrite. That is more new
security-critical work than finishing the direct-UART path already merged
and proven.

The immediate architecture therefore remains direct Frozen UART. Frank,
DAC, Capybara, NATS, vendor cloud/update services, Sensor, and p3 remain
masked or inaccessible. The next separately reviewed live work is bounded
hydraulic completion followed by one fixed near-ambient setpoint helper.
Permanent HA control later uses one direct-UART hardware owner with separate
read-only telemetry and command capabilities.

The canonical review-only proposal is:

```text
docs/local-control-architecture-realignment-20260730.md
```

Offline D-1 preparation is now contained in:

```text
notes/pod3-d1-bounded-prime-offline-review-20260730.md
scripts/run_pod3_frozen_d1_bounded_prime_once.py
scripts/prime_pod3_frozen_bounded_once.py
```

It imports the retained 600-second prime source, preserves the exact
start/cancel frames, requires a causal deadline-bound laptop ACK after the
timing handoff is displayed, displays a mandatory continuous-reservoir
abort rule, refreshes privacy/ownership state immediately before prime, and
composes the already-proven cold
PCAL/P0_1/Ping/Jump/application gates into one globally bounded sequence. It
is an offline candidate only: no Pod power, SSH, UART, I2C, or prime
authority exists until review converges and the owner separately authorizes
the exact live packet.

The two bounded reviewer packets are:

```text
notes/direct-uart-realignment-claude-review-packet-20260730.md
notes/direct-uart-realignment-ha-review-packet-20260730.md
```

The accepted eight-topic telemetry contract, direct producer, HA work, and
full-owner UI vision remain applicable. HA PR #2 remains telemetry-only,
draft, and uninstalled. No service, Pod, MQTT, broker, Home Assistant,
merge, installation, or live change is authorized by these documents.

## Prior Checkpoint — 2026-07-29

The Pod is powered on hardened normal eMMC slot A with private owner SSH and
WAN isolation. Hydraulics are reconnected and the reservoir is filled; the
gravity leak check passed, but the deliberately drained loop is unprimed and
not pressure-tested. The Frozen communications gate is enabled at PCAL state
`fd 7f fd 77`. After the accepted R-0/R-1 stop cycle and post-release Ping,
exactly one reviewed transition returned Frozen to application
`1.4.122` / `d5b41de*`. The application is now running. T-1c
passed 39 CRC-valid frames and a five-minute physical watch at approximately
`6 W`, with only the low bottom fan, no pump/water movement, and no leak or
abnormality. Vendor thermal/cloud services remain masked. A-0 is now
complete: its `O_RDONLY` helper captured
`5,981` bytes across `169` CRC-valid frames, transmitted nothing, observed
18 plausible nonzero temperature updates, and retained an exact driver
delta of `tx:+0 rx:+5981`. The firmware reported `0 reads failed out of
1200`; physical state stayed at `6 W` with no hydraulic motion or
abnormality. Exactly one later S-0 two-side thermal-disable run transmitted
the reviewed 18-byte `enabled=0` pair, received one exact acknowledgement per
side, reconciled `tx:+18 rx:+1111` exactly, and passed physical acceptance at
approximately `7 W` with no pump, water movement, leak, heat, smell, or
abnormal sound. No Home Assistant bridge or enable/actuation path exists.

Independent A-0 and S-0 result reviews and verified second-copy custody are
complete. The next work is status-field decoding, a receive-only telemetry
bridge design, and the first-prime safety path. The exact
R-0 source is reviewed, and a new fixed-source bracketed live procedure now
passed independent review. It separates a non-mutating R0-P C-0/A-0
pre-bracket from the later separately authorized R0-W reset hold and
post-capture. Exactly one R0-P is now complete: exact PCAL state
`fd 7f fd 77`, `5,970` receive-only bytes across `169` valid frames, and
exact kernel reconciliation at `tx:+0 rx:+5970`, with unchanged boot and
physical state. Independent R0-P result review passed with no blocking
correction. Exactly one later R0-W reset hold passed: state `fc 7f fc 77`,
zero UART bytes immediately after reset and through the mandatory
three-minute capture, bottom fan stopped, current draw settled near `6 W`,
and no hydraulic or physical abnormality occurred. Independent R0-W result
review passed with no blocking correction.
Both complete R0-P/R0-W evidence trees now have verified second-copy custody
on unmounted, kernel-read-only `POD3BACKUP`. One later R-1 then passed the
exact `fc 7f fc 77 -> fc 7f fd 77 -> fd 7f fd 77` chain and physical
acceptance at approximately `5 W`, with both fans and hydraulics off.
Independent R-1 result review and verified second-copy evidence custody
passed. The BL-0 bracketed receive-only bootloader procedure passed
independent review with its temporal-scope precision correction
incorporated; see
`notes/claude-review-131081e-bl0-disposition-20260728.md`. A fresh physical
report then identified the historically repeated all-four-indicator
aged-idle baseline; its documentation-only refinement passed independent
review. Exactly one later BL-0 run passed with PCAL `fd 7f fd 77` before and
after, zero bytes across the fixed 180.048-second receive-only capture,
unchanged UART counters, and safe physical state. Independent result review
passed. Evidence custody and a reviewed fix preventing an SSH destination
from entering command position while recording every remote exit were the
next gates. The fixed wrapper passed independent source review, and BL-0
evidence custody is complete. A later offline-only identity delta removes
the literal owner-key fingerprint from the current tree and makes a live
time-limited `ssh-agent` signature for the protected local `.pub` file
mandatory. Focused independent review passed; see
`notes/claude-review-27bbe6a-time-limited-agent-disposition-20260728.md`.
The Pod's `authorized_keys`, not the local `.pub` path, remains the
authoritative remote identity gate. Exactly one later authorized Ping then
returned one CRC-valid bootloader Pong with exact `tx:+5 rx:+7`, unchanged
PCAL/boot/service state, and no physical change. Independent result review
passed; see
`notes/claude-review-0705b45-ping-result-disposition-20260728.md`.
Verified second-copy Ping-evidence custody is complete; see
`notes/pod3-reviewed-bootloader-ping-second-copy-result-20260728.md`.
`POD3BACKUP` is unmounted, kernel read-only, and safe to unplug. A separate
checkpoint-bound fixed transition wrapper and its original 13 tests passed
focused source review at `aa19135`; see
`notes/claude-review-aa19135-transition-wrapper-disposition-20260728.md`.
Claude then identified a possible false failure in exact RX-counter
reconciliation after a successful transition. A narrow offline correction
that rejects a deficit and records positive bracket excess passed focused
review at `0e12b4f`. Claude's non-blocking refinement then identified the
unbounded-excess asymmetry. A final offline ceiling now accepts and records
`0..1,036` excess bytes, rejects anything larger, and passes 17 focused
tests. Focused review passed with no further correction at `a527fcc`; see
`notes/claude-review-a527fcc-transition-rx-ceiling-disposition-20260728.md`.
Exactly one later authorized transition then passed: 37 CRC-valid frames,
one expected Jump acceptance, application version/build observed once,
exact `tx:+5 rx:+1309`, zero RX excess, unchanged PCAL/boot state, and a
stable five-minute physical watch at `6 W` with only the low bottom fan.
See `notes/pod3-reviewed-firmware-transition-result-20260728.md`.
Independent result review passed; see
`notes/claude-review-7e072f7-firmware-transition-result-disposition-20260728.md`.
It surfaced an FDC1004 configuration-write failure followed by cap-water
unavailability, which must be dispositioned before the first prime but does
not block receive-only telemetry. It also confirmed a right-TEC pump
interlock in this startup state, retained as defense in depth rather than a
replacement for owner-side safety gates. Second-copy transition-evidence
custody subsequently passed; see
`notes/pod3-reviewed-firmware-transition-second-copy-result-20260728.md`.
`POD3BACKUP` is unmounted, kernel read-only, and safe to unplug. No repeat
Ping, transition, UART/I2C action, reset, prime, or actuator action is
currently authorized.

The canonical Home Assistant `telemetry_only` contract and strict shared
fixture received final PASS dispositions from both independent reviewers and
were owner-authorized/merged at `4745783`. The independently accepted first
producer foundation was then owner-authorized/merged at `32e75d8`. The
durable long-term owner experience is recorded separately in
`docs/full-owner-home-assistant-experience-vision.md`: a polished dedicated
bed page, complete validated observability, an advanced owner console, and
eventual individually reviewed temperature, actuator, and maintenance
control. That product direction does not expand the current telemetry-only
authority or authorize live action. The current offline review branch adds a
bounded runtime coordinator and inert
service-unit candidate, but runtime, temperature-validity, and numeric
service-identity source gates remain closed. Nothing is installed or enabled;
there is no marker, credential, broker change, HA integration, or deployment
authority. Its first review produced one `PASS` and three concrete
counterexamples. The first correction review produced Claude `PASS` and one
remaining HA link-cadence counterexample; the current narrow cadence delta
added a bounded socket handoff and two-stage admission. Its review found a
thin idle margin, a split handoff/PUBACK timestamp, and multi-cycle bridge
starvation under repeated accepted slow acknowledgements. The current
fairness delta uses one handoff timestamp, a serviceable 3.5-second PUBACK
bound, immutable earliest-deadline status scheduling, and deadline-bounded
idle waits. Its review returned Claude `PASS` and one HA startup-cadence
counterexample. The current startup delta makes link `synchronizing` the
final preamble item and inserts another unavailable synchronizing cadence
barrier when a delayed first frame reaches the protected link tail. All HA
gates remain unavailable, and both immediate and delayed first-frame paths
stay inside the ten-second link cadence; it is awaiting convergence review.
See
`notes/pod3-telemetry-first-implementation-slice-review-20260729.md` and
`notes/pod3-telemetry-runtime-slice-review-20260729.md`, then
`notes/pod3-telemetry-runtime-review-delta-20260729.md` and
`notes/pod3-telemetry-runtime-cadence-review-delta-20260729.md`, followed by
`notes/pod3-telemetry-runtime-fairness-review-delta-20260729.md` and
`notes/pod3-telemetry-runtime-startup-cadence-review-delta-20260729.md`.

## Time-Limited Owner SSH Gate

Grant this laptop access for at most four hours with exactly:

```bash
ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519
```

Enter the passphrase locally and never share it. The wrapper selects only the
matching `.pub` identity and requires the current agent to sign for it before
opening SSH. Expiry, logout, or agent restart makes the wrapper stop locally;
rerun the same command to grant a new window. See
`docs/time-limited-owner-ssh-access.md` for the exact boundary and the
historical-Git limitation.

Read
`notes/pod3-t1c-firmware-transition-result-20260728.md`,
`notes/claude-review-t1c-result-20260728.md`, and
`notes/pod3-a0-passive-application-capture-review-20260728.md`, followed by
`notes/pod3-a0-passive-application-capture-result-20260728.md` and
`notes/claude-review-a0-result-20260728.md`, then
`notes/pod3-a0-second-copy-result-20260728.md`, followed by
`notes/pod3-s0-thermal-disable-result-20260728.md` and
`notes/claude-review-s0-result-20260728.md`, then
`notes/pod3-s0-second-copy-result-20260728.md`, followed by
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md` and
`notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`, then
`notes/pod3-r0p-prebracket-result-20260728.md` and
`notes/claude-review-5d5a927-r0p-disposition-20260728.md`, then
`notes/pod3-r0w-idle-reset-hold-result-20260728.md` and
`notes/claude-review-24bc8fc-r0w-disposition-20260728.md`, then
`notes/pod3-r0p-r0w-second-copy-result-20260728.md`, followed by
`notes/pod3-r1-reset-release-result-20260728.md` and
`notes/claude-review-9bf09be-r1-disposition-20260728.md`, then
`notes/pod3-r1-second-copy-result-20260728.md`.

Give a new agent this instruction:

```text
Read START_HERE.md first, then README.md, SESSION_PAUSE_STATUS.md,
NEXT_PHYSICAL_STEPS.md, docs/privacy-and-update-policy.md,
notes/offline-stock-image-inspection-plan-20260726.md,
notes/offline-stock-image-inspection-results-20260726.md,
notes/claude-review-3133292-disposition-20260727.md,
notes/emmc-hardware-region-capture-design-20260727.md,
notes/emmc-hardware-capture-installer-review-20260727.md,
notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md,
notes/claude-review-17e472f-disposition-20260727.md,
notes/emmc-hardware-capture-parent-fix-install-result-20260727.md,
notes/claude-review-f13e919-disposition-20260727.md,
notes/emmc-hardware-capture-stage-a-success-result-20260727.md,
notes/claude-review-b3d67a7-disposition-20260727.md,
notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md,
notes/emmc-restore-design-20260726.md, and
notes/isolated-network-validation-checklist-20260726.md, and
notes/firewalla-network-state-and-device-gates-20260726.md,
notes/pod3-owner-access-and-repair-design-20260727.md,
notes/pod3-owner-access-physical-runbook-20260727.md, and
notes/pod3-owner-access-review-packet-20260727.md, and
notes/claude-review-4d402f9-disposition-20260727.md, and
notes/claude-review-5495568-disposition-20260727.md, and
notes/pod3-owner-access-actual-input-dry-run-result-20260727.md, and
notes/claude-review-3831b20-disposition-20260727.md, and
notes/pod3-owner-access-gate-c-install-result-20260727.md, and
notes/claude-review-b7e126c-gate-c-disposition-20260727.md, and
notes/pod3-owner-access-gate-d-result-20260727.md, and
notes/claude-review-21e9172-gate-d-disposition-20260727.md, and
notes/pod3-owner-access-gate-d-second-copy-result-20260727.md,
notes/pod3-normal-boot-carrier-correction-result-20260727.md,
notes/gate-f-first-normal-boot-result-20260727.md,
notes/claude-review-22acf55-gate-f-disposition-20260727.md,
notes/pod3-b0-passive-frozen-capture-review-20260727.md,
notes/claude-review-76975c7-b0-disposition-20260727.md,
notes/pod3-b0-first-attempt-import-failure-20260727.md,
notes/claude-review-dd6cba1-b0-portability-disposition-20260727.md,
notes/pod3-b0-passive-frozen-capture-result-20260727.md,
notes/pod3-b1-single-temperature-query-review-20260727.md,
notes/claude-review-50093d6-b1-disposition-20260727.md,
notes/pod3-b1-single-temperature-query-result-20260727.md,
notes/pod3-b2-frozen-mode-ping-result-20260727.md,
notes/current-open-bench-no-hydraulics-state-20260727.md, and
docs/local-control-commissioning-plan.md. Use the older
backup, J10, and recovery notes linked from START_HERE.md only when their
history is needed. The backup-only boot, verified second copy, and bounded
read-only stock inspection are complete. Do not repeat the backup boot, boot
the Pod normally, or write either eMMC slot. The first hardware-region capture
attempt failed safely at an invalid `PKNAME` parent check before reading
EXT_CSD/boot0/boot1. The corrected source and exact one-file clone-repair path
passed independent review with no correction. The separately authorized
one-file repair is complete and independently accepted. The separately
authorized retry then completed successfully: EXT_CSD and both boot regions
were captured and source-reread with eMMC protections intact. Do not repeat
Stage A. Independent result review and verified second-copy custody are
complete. The bounded access-repair and equivalent access-only hardening
source for both A and B is complete and tested. Claude passed the first exact
packet with non-blocking notes. Those notes were resolved read-only and a
narrow consistency/executable-pin delta at exact commit 5495568 subsequently
passed independent review with no blocking defect. The three private inputs
were prepared outside the repository, and the actual-input exact-clone dry
run passed with no write or secret leakage. Independent review cleared Gate
C, and the owner separately authorized it. Gate C then installed the exact
reviewed owner-access payload on clone p1, disarmed Stage A, created the
one-use arm and owner wants link, passed independent local post-write checks,
and returned the whole clone plus p1-p4 to kernel read-only. The Pod remained
off and eMMC was untouched. Independent installed-clone review passed, and
the owner separately authorized Gate D. The attended convergence boot then
returned exactly one clean success: both eMMC rootfs slots have complete
rollback sets, passed internal and stock target-tool validation, and were
relocked; p3, boot regions, raw devices, U-Boot environment, and MCUs were not
written. The clone is back on the laptop with p1/p4 mounted read-only for
inspection. Independent review passed with no blocking correction, closing
Gate D/Gate E and the unhardened-A/B-fallback exposure. The sensitive
per-slot rollback sets now have a byte-verified, permission-preserving second
copy on unmounted, kernel-read-only `POD3BACKUP`. The reviewed modified clone
was then corrected into the normal-boot carrier. Gate F completed on hardened
eMMC slot A: strict host-key matching, owner SSH, passwordless root, permanent
MAC/network isolation, local NTP, p3 suppression, and every reviewed service
mask passed live checks; Frank never started and neither subsystem UART was
opened. Independent Gate F review passed without a blocking correction and
selected B-0 passive Frozen listening before any query frame. No Home
Assistant bridge or actuation exists. The fixed B-0 source and eleven
host-only tests passed independent review with no blocking correction. No
UART opened on the first authorized attempt because target Python rejected
the unavailable `dataclasses` import before defining the UART path. The
dependency-free correction passes host tests and a target import-only probe;
independent delta review also passed. Fresh owner authorization was then
provided, and the retry completed successfully:
60.033 seconds, zero bytes, exact termios restoration, and no physical change.
B-0 is closed. Offline B-1 design has selected exactly one candidate:
Frozen `GetTemperatures` opcode `0x41`, exact frame `7e 01 41 94 79`.
Read-only static analysis of this Pod's bundled Frozen image found the unique
`0x41` handler reading and serializing four temperatures, and retained live
boot output matches the bundled version/build identifiers. The exact helper,
laptop-side acceptance checker, and 25 host fixtures passed independent
review at commit `50093d6` without a blocking correction. The owner then
authorized exactly one execution. It passed mechanically with one five-byte
write, zero received bytes, exact cleanup, a Frozen counter delta of
`tx:0 -> tx:5` with `rx:0 -> rx:0`, and no physical change. B-1 is complete
and closed against retries. Offline follow-up then found the explanation in
the retained J10 boot record: Frozen starts in bootloader command mode,
reports `Auto-jump to FW (DISABLED)`, returns bootloader Pong `81 00 42`, and
transitions only after the stock host's jump-to-firmware exchange. With Frank
masked and the pre-B-1 Linux TX counter still zero, B-1's firmware-only
`0x41` query was almost certainly sent while Frozen remained in its
bootloader. Exact application disassembly further shows `0x01` is only a
mode-reporting Ping, not a session unlock, and that the application receive
path is initialized unconditionally. A separately reviewed one-shot Ping was
the smallest next diagnostic. Its literal-only helper, laptop-side checker,
and 25 host tests passed independent review at exact commit `802bfde`
without a blocking correction. The owner then authorized exactly one
execution. It passed mechanically with one five-byte write, exact cleanup,
Frozen counters `tx:5 -> tx:10` and `rx:0 -> rx:0`, no UART error counters,
zero response bytes, and no physical change. Frozen mode remained
unobserved. B-2 is complete and closed against retry.
The bootloader command set is unknown; the proposal is strictly replay of
this board's exact observed Ping, not arbitrary bootloader access. Targeted
application tracing also finds prime start only behind command `0x52`,
identifies `0x53` as an outbound status heartbeat, and corroborates a
non-actuating stock startup except for a later low bottom-fan state. This
does not authorize `JumpToFirmware`. Wi-Fi power saving is disabled for the
current boot only; the persistent profile remains default and needs a
separately reviewed symmetric A/B correction before long-running control.

Read-only post-B-2 inspection then found the missing startup prerequisite.
The exact live Capybara bundle contains the expander implementation. Offline
extraction and decompilation of its embedded vendor assemblies now establish:

- PCAL6416A on I2C bus `1`, address `0x20`;
- P0_0 = Frozen reset, released by input/high-Z and asserted output-low;
- P0_1 = the separate active-low Frozen communications gate;
- output latches `fc 3f` written before directions `fd 31`; and
- a later 100 ms Frozen reset pulse.

Capybara and Frank are both masked, so this path did not run during
B-0/B-1/B-2. Pinned OpenSleep corroborates device identity but its
direction-before-output sequence must not be replayed. Separately authorized
C-0 then completed mechanically and returned `ff 7f ff 77`. Port 0 is exact:
P0_0 reset is input/high-Z and released, while active-low P0_1
communications is input/high-Z and disabled. The two non-default Port-1
outputs are the known RGB and green-debug LED controls, not thermal or
hydraulic actuators. This directly confirms the missing communications-enable
state and strongly explains B-0/B-1/B-2, but it does not yet prove that
enabling P0_1 will restore UART traffic. C-0 is complete and must not be
retried automatically. No I2C state write, UART retry, service start, power
cycle, firmware transition, or reset pulse is authorized.

Read-only follow-up attributes C-0's exact Port-1 bytes to U-Boot:
`led_breath_white` writes `0x7f/0x77`, and `reset_i2c_inputs` restores Port-0
Configuration to `0xff`. No kernel `1-0020` device, pca953x-family gpiochip,
or expander driver is bound. A source-only C-1 packet now structurally limits
the proposed operation to literal writes `02 fd`, then `06 fd`, with exact
preimage, intermediate `fd 7f ff 77`, and final `fd 7f fd 77` gates. P0_0
reset remains input with a high latch; Port 1 is unreachable. Independent
source review passed exact commit `9af6bf8` with no blocking correction.
The reviewed helper remained byte-identical. After a fresh physical report,
the owner authorized exactly one C-1 invocation. It passed mechanically:
`ff 7f ff 77` -> `fd 7f ff 77` -> `fd 7f fd 77`, with only P0_1 changed,
reset safe, Port 1 unchanged, and the communications gate enabled. Frozen
UART counters remained exactly `tx:10 rx:0`; that no-change observation was
pre-committed as uninformative. Post-run state remained approximately 5 W
with normal LEDs, no sounds, and nothing abnormal. C-1 is complete and must
not be retried. Independent result review accepted the complete chain with
no blocking correction. The unchanged, already-reviewed B-0 listener and
B-2 Ping sources can be reused without another source-review cycle, but are
renamed C-2 and C-3. The owner separately authorized C-2. Its unchanged
receive-only helper completed for 60.033 seconds with zero bytes, exact
termios restoration, 258 ownership checks, unchanged `tx:10 rx:0` counters,
and unchanged approximately 5 W physical state. This is the pre-declared
inconclusive passive-silence result. C-2 is complete and must not be
repeated. After a fresh physical report and separate authorization, C-3
completed exactly once. Exact read-only PCAL state was `fd 7f fd 77` before
and after, the boot ID was unchanged, uptime increased monotonically, and
UART counters changed by exactly `tx:+5 rx:+7`. Frozen returned one
CRC-valid Pong `7e 03 81 00 42 75 e0`, proving the end-to-end link and
reporting bootloader mode. Post-run state remained approximately 5 W with
normal LEDs, no sounds, and nothing abnormal. C-3 is complete and must not
be repeated. No firmware transition or actuator action is authorized.

Offline follow-up then decoded the retained J10 `0x84` response without
contacting the Pod. Its 128-byte information block is byte-identical to the
header of the bundled `firmware-frozen.bbin`: it carries application size,
matching CRC32 metadata, version `1.4.122`, and build `d5b41de*`, not the
bootloader's `1.0.0` version. A fresh `0x04` query would re-read
self-reported metadata but would not prove the current application body
byte-for-byte, so it is deliberately omitted from the live critical path.
The more important next design is the complete post-power-cycle startup
sequence: C-1's communications-enable state is volatile, and hydraulic
restoration must not be performed live merely to preserve it.

That cold-boot design subsequently completed as separate, non-chained live
authorizations: exact PCAL cold-state read, fixed P0_1 enable, bootloader
Ping, and one literal-only `JumpToFirmware`. T-1c transmitted only
`7e 01 10 de ad`, received 1,410 bytes across 39 valid frames, and the
application self-identified as `1.4.122` / `d5b41de*`. Its five-minute
attended watch stayed at approximately `6 W`; only the quiet bottom fan ran.
No pump, water motion, leak, TEC/high-power draw, or abnormal condition was
observed. See
`notes/claude-review-26641f6-firmware-transition-disposition-20260728.md`,
`notes/pod3-t1c-firmware-transition-result-20260728.md`, and
`notes/claude-review-t1c-result-20260728.md`.

The volatile P0_1 gate is a cold-start interlock, not a runtime deadman.
Once enabled it remains enabled while power remains present; a bridge crash
does not close it. Persistent startup and all Home Assistant actuation remain
deferred until application telemetry and command-duration/deadman behavior
are measured.

Both the cover and main Pod hydraulic volumes were deliberately drained.
The first prime must therefore assume an air-filled loop and may consume
most or all of the first reservoir fill. Prime, pump-off confirmation,
leak/level inspection, owner refill, and any next bounded prime interval are
separate pause points. No TEC or temperature target is allowed until
circulation is full, bled, stable, and leak-free. See
`notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.

The exact B-2 review and result are
`notes/claude-review-802bfde-b2-disposition-20260727.md` and
`notes/pod3-b2-frozen-mode-ping-result-20260727.md`. The cross-experiment
review and cause analysis are
`notes/claude-review-dc59d3a-b2-result-disposition-20260727.md` and
`notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, then
`notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
`notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
`notes/claude-review-72395a5-c0-disposition-20260728.md` and
`notes/pod3-c0-pcal6416a-state-read-result-20260728.md`, followed by
`notes/pod3-c1-frozen-communications-enable-review-20260728.md` and
`notes/claude-review-9af6bf8-c1-disposition-20260728.md`, then
`notes/pod3-c1-frozen-communications-enable-result-20260728.md`,
`notes/claude-review-eaef9b1-c1-result-disposition-20260728.md`, and
`notes/post-c1-communications-enabled-decision-tree-20260728.md`, followed
by `notes/pod3-c2-passive-post-enable-result-20260728.md`,
`notes/claude-review-f739be2-c2-result-disposition-20260728.md`, and
`notes/pod3-c3-bracketed-post-enable-ping-procedure-20260728.md`, followed
by `notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md` and
`notes/post-c3-getfirmware-offline-analysis-20260728.md`, then
`notes/post-c3-cold-boot-firmware-transition-design-20260728.md`, followed
by `notes/pod3-t1c-firmware-transition-result-20260728.md`,
`notes/claude-review-t1c-result-20260728.md`, and
`notes/pod3-a0-passive-application-capture-review-20260728.md`, followed by
`notes/pod3-a0-passive-application-capture-result-20260728.md` and
`notes/claude-review-a0-result-20260728.md`, then
`notes/pod3-a0-second-copy-result-20260728.md`, followed by
`notes/pod3-s0-thermal-disable-result-20260728.md`,
`notes/claude-review-s0-result-20260728.md`, and
`notes/pod3-s0-second-copy-result-20260728.md`, then
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md` and
`notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`, then
`notes/pod3-r0p-prebracket-result-20260728.md`.
Continue with the telemetry-first commissioning plan. The hydraulic path is
reconnected and filled but remains unprimed and not pressure-tested. A-0 is
complete and must not be repeated automatically. Its result review is also
complete, and its raw evidence has verified second-copy custody. Exactly one
idle S-0 two-side disable is also complete and must not be repeated;
independent result review and verified second-copy custody have passed. The
bracketed idle R-0 procedure passed independent review. Exactly one R0-P
pre-bracket is complete and passed; it must not be repeated automatically.
Independent R0-P result review also passed. Exactly one separately
authorized R0-W later passed, including its mandatory read-only
post-capture. Its evidence custody passed. Exactly one separately authorized
R-1 later released Frozen into bootloader at `fd 7f fd 77`; read
`notes/pod3-r1-reset-release-result-20260728.md`. Independent R-1 result
review and second-copy custody are next. Passive telemetry decoding, the
separately authorized Ping/application-restoration chain, and bounded-prime
path follow. Ping, firmware transition, prime, target enable, pump, TEC,
valve, further reset, service start, and Home Assistant actuation remain
unauthorized. The final system must satisfy docs/privacy-and-update-policy.md.
```

This repository is the durable, sanitized source of truth for resuming the Eight Sleep Pod 3 local-control work if the current Linux live session disappears.

## Current State

- Original Eight Sleep SD card: stored away and must not be modified.
- Working 64 GB clone: sentinel written and recovery partition A prepared.
- Pod internal eMMC: the verified pre-change stock image, cage archive,
  EXT_CSD, and conventional boot-region captures remain intact. Gate D has
  now deliberately converged the reviewed access/privacy policy onto rootfs
  slots A and B only. Returned evidence verifies both slots, complete
  rollback sets, clean filesystems, and final relock. p3, boot0/boot1, raw
  devices, partition table, U-Boot environment, and MCUs were not written.
  RPMB contents were not captured.
- J10 fixture: terminal 3/B3 is Linux-to-Frozen and terminal 5/B1 is
  Frozen-to-Linux at 38400. A corrected, calibrated sweep completed on
  2026-07-25 and found no credible 115200-baud normal-boot console output on
  any unresolved J10 contact. U19's identity and location make an
  STM32/Frozen debug-test role a strong hypothesis, not a completed pin
  assignment.
- Exact DTB evidence routes `ttymxc3` through i.MX8 UART4 on SoM pins 83/85;
  their custom-carrier breakout is not identified.
- The photographed ten-pin `J7` on the removable Variscite SoM is officially
  documented processor JTAG, not UART. Free Sleep's TC2070 procedure targets a
  different 14-contact J7 on a different carrier revision.
- Photos show two four-hole groups near `RST`/`SD`/`SW4`/`BOOT` and J150 on
  the i.MX8 side. They are console candidates, not assigned pinouts.
- Immediate path: the on-card backup-only recovery boot completed. Exactly one
  p4 run contains `STATUS_SUCCESS`; both portable checksums and both
  `gzip -t` checks pass; complete decompression produces exactly
  `15634268160` bytes; and saved selection/read-only evidence identifies
  `/dev/mmcblk2` as the non-removable eMMC source. Review
  `notes/oncard-emmc-backup-result-20260726.md`.
- First-root path: two-device custody and bounded read-only stock inspection
  are complete. Both A/p1 and B/p2 are bootable stock systems; A was active at
  capture time with high confidence. The named decision is to harden both
  slots and retain rollback. A complete source-only owner-access packet now
  implements equivalent fixed-path A/B convergence, rollback, a one-use
  recovery arm, key-only `rewt` access, passwordless owner escalation, one
  permanent-MAC Wi-Fi profile, local NTP, p3 suppression, and first-access
  service masks. Its exact-stock A/B integration tests and an exact-clone
  no-write dry run pass. Initial independent review passed with non-blocking
  notes; the exact source-hardening delta at commit `5495568` then passed
  independent review with no blocking defect. The actual-input no-write dry
  run and its independent review passed. Separately authorized Gate C then
  installed and armed the reviewed recovery payload on clone p1 only; the Pod
  remained off and eMMC was untouched. Local post-write verification passes.
  Independent installed-state review subsequently passed, and the owner
  separately authorized the attended Gate D convergence boot. Gate D then
  completed with `STATUS_SUCCESS`, `ACCESS_POLICY_COMPLETE`, both rollback
  sets, both slots' desired-state and target-tool validation, and final
  all-region read-only evidence. Independent result review passed with no
  blocking correction. Both slots now carry the same reviewed first-access
  policy, so automatic A/B fallback cannot expose an unhardened stock slot.
  The sensitive rollback sets now have a byte-verified second private copy on
  `POD3BACKUP`; both copies retain root-only modes.
- Pause point: the read-only `boot0`/`boot1` and EXT_CSD milestone is locally
  complete, followed later by access-only hardening and a bounded
  access-repair payload. The originally reviewed
  helper, unit, and clone-p1 installation remain intact, but the first
  authorized Stage A Pod run failed safely before capture because boot-region
  logical devices have no `lsblk PKNAME` on this recovery kernel. Exact
  failed evidence is preserved. The corrected runtime uses a fail-closed
  name-plus-sysfs identity gate; its tests and exact failed-state repair dry
  run pass. The separately authorized repair installed that corrected runtime,
  preserved the failed-v1 runtime and first-run evidence, and passed local
  read-only verification. Read
  `notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`.
  Independent correction review passed with no required change; see
  `notes/claude-review-17e472f-disposition-20260727.md`. The repair result is
  in `notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`.
  Independent installed-state review accepted the repair in
  `notes/claude-review-f13e919-disposition-20260727.md`. The separately
  authorized retry produced the exact historical failure plus one new
  `STATUS_SUCCESS` run. All hashes, source rereads, RO evidence, and clone
  post-checks pass. Read
  `notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.
  Independent review passed without blocking correction, and the exact raw
  result now has verified second-copy custody on `POD3BACKUP`. Stage A is
  closed.
- Network state: the owner reports that existing Firewalla MAC-scoped rules
  have blocked millions of Eight Sleep requests for more than a year. Gate F
  live-verified the permanent hardware MAC, exactly one active intended
  profile, no IPv6 address or DNS resolver, the reserved local address, and
  synchronized private NTP. The owner confirmed current WAN/vendor blocking
  in Firewalla.
- Because there is no proven physical console, a reviewed
  disabled-by-default access-repair action must be ready before first SSH
  boot. Source for that initial/repair convergence path and its post-review
  hardening delta passed independent review. The initial action has now
  converged both eMMC slots and consumed/disarmed itself; the bounded repair
  mode remains available but unarmed.
- Offline inspection confirms stock `frankenfirmware` can flash Frozen or
  Sensor from bundled local payloads on a version mismatch. No backup of the
  currently running MCU firmware exists. Mask `frank.service` outright in both
  slots for the first owner-access boot.
- Boot #1 must leave eMMC p3 unmounted. Both slots must redirect
  NetworkManager from `/persistent/system-connections/` to a rootfs keyfile
  directory containing exactly one intended permanent-MAC profile.
- Controller direction: retain stock Frank/Frozen/Sensor hardware logic and
  replace cloud DAC with a narrow local `dac.sock` bridge first. Full
  opensleep-style replacement remains a later reference path after safety
  proof.
- Privacy requirement: fully functional with WAN blocked, no vendor telemetry,
  cloud authentication, remote-access tunnel, external data sharing, or
  automatic update polling. Public time fallbacks must be neutralized. The
  recovery SD's vendor keys must never become an accepted network login; the
  stock A/B slots currently contain no authorized-key file. Vendor updates
  are disabled by default; any local software update must use a manually
  approved, locally transferred, hash-pinned workflow. See
  `docs/privacy-and-update-policy.md`.
- Gate F proved live owner SSH and passwordless root on normal eMMC slot A.
  No Home Assistant, MQTT, local controller, or thermal actuation exists yet.
  Frank and all reviewed thermal/update/cloud/Bluetooth paths remain masked.
  Use `docs/local-control-commissioning-plan.md`; telemetry-only design and
  simulation precede any live UART/service change.

## Durable State That Survives The Live Session

- The physical original SD card is the golden master.
- The physical working clone is self-identifying by sentinel:

```text
CLONE_TOKEN_20260701T084019Z_2a1b2995
```

- The working clone also contains its partition-A modification manifest:

```text
/mnt/podA/opt/eight-local/backups/20260701T090039Z/manifest.txt
```

- This private GitHub repository contains sanitized docs and scripts:

```text
https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff
```

## State That Does Not Need To Survive

- The full local forensics report may disappear with the live session:

```text
/home/ubuntu/eight-pod3-forensics-20260701-074825Z
```

That report is sensitive and intentionally not committed. It can be regenerated from the clone using `scripts/inspect_pod3_clone.sh` if needed.

- GitHub CLI credentials under `/home/ubuntu/.config/gh/hosts.yml` are live-session convenience only. Re-authenticate with `gh auth login` if needed in a future session.

## Resume From A Fresh Linux Session

1. Clone this private repo.

This repo is private. Authenticate before cloning, or the clone may fail with a misleading `repository not found` error. Use one of:

- `gh auth login`, then clone over HTTPS.
- A GitHub personal access token with private-repo access.
- An SSH key that has access to the repo.

```bash
gh auth login
git clone https://github.com/davidbernstein660/eight-sleep-pod3-local-control-handoff.git
cd eight-sleep-pod3-local-control-handoff
```

2. Attach only the working clone. Keep the original SD physically stored elsewhere.

3. Identify the block device and mount all three partitions read-only.

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
sudo mkdir -p /mnt/podA /mnt/podB /mnt/podCage
sudo mount -o ro /dev/sdX1 /mnt/podA
sudo mount -o ro /dev/sdX2 /mnt/podB
sudo mount -o ro /dev/sdX3 /mnt/podCage
```

Replace `/dev/sdX` with the actual whole-disk device. Do not use labels or UUIDs to select the card.

4. Confirm the sentinel and dry-run identity checks.

```bash
ls -lah /mnt/podCage
sudo sed -n '1,80p' /mnt/podCage/CLONE_TOKEN_20260701T084019Z_2a1b2995
sudo scripts/mark_clone_sentinel.sh \
  --target /dev/sdX \
  --cage-mount /mnt/podCage \
  --token RESUME_DRY_RUN_ONLY
```

The dry-run must report exactly one `A`/`B`/`cage` triad and write nothing.

5. If the old forensics report is missing, regenerate it read-only.

```bash
sudo scripts/inspect_pod3_clone.sh \
  --pod-a /mnt/podA \
  --pod-b /mnt/podB \
  --pod-cage /mnt/podCage \
  --out-dir /home/ubuntu/eight-pod3-forensics-$(date -u +%Y%m%d-%H%M%SZ)
```

Treat the regenerated report as secret material. Do not commit it.

6. Verify the prepared recovery-SD state if desired.

```bash
readlink /mnt/podA/etc/systemd/system/factory-reset.service
readlink /mnt/podA/etc/systemd/system/disable-serialgetty.service
readlink /mnt/podA/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service
readlink /mnt/podA/etc/systemd/system/getty.target.wants/serial-getty@ttymxc3.service
sed -n '1,40p' /mnt/podA/etc/systemd/system/serial-getty@ttymxc3.service.d/override.conf
bash -n /mnt/podA/opt/eight-local/bin/pod3-recovery-backup.sh
```

Expected:

- `factory-reset.service` -> `/dev/null`
- `disable-serialgetty.service` -> `/dev/null`
- backup unit enabled as `../pod3-recovery-backup.service`
- `serial-getty@ttymxc3.service` -> `/lib/systemd/system/serial-getty@.service`
- serial override contains `ExecStart=-/sbin/agetty --autologin root -8 -L %I 115200 $TERM`

## Next Gate

The backup-only physical boot is complete. Do not repeat it. Before any later
normal or recovery boot:

- Read `notes/hardware-bringup-and-j10-findings-20260722.md` in full.
- Read the post-review procedure and unpowered worksheet:
  - `notes/j10-corrected-receive-sweep-results-20260725.md`
  - `notes/j10-powered-receive-sweep-procedure-20260725.md`
  - `notes/j10-measurement-procedure-review-20260725.md`
  - `notes/unpowered-dmm-characterization-worksheet-20260725.md`
- Do not treat either direction of the confirmed 38400 Frozen link as an
  interactive console or connect CP2102N TX to it.
- The corrected calibrated J10 sweep is complete. Do not repeat or extend it,
  use MM420 diode mode, or probe U19/SoM contacts with alligator clips.
- The verified second-copy and read-only inspection gates are complete. Read
  `notes/offline-stock-image-inspection-results-20260726.md` before designing
  access.
- Do not execute a post-backup root-access path until equivalent A/B changes,
  the no-p3/rootfs-NetworkManager first-access policy, vendor-service
  suppression, local-time policy, owner-only access, and bounded recovery
  repair have been independently reviewed.
- Before that recovery repair writes eMMC, use the independently accepted
  `boot0`/`boot1` and EXT_CSD result and its verified second copy. The
  reviewed-source checkpoint is
  `notes/emmc-hardware-region-capture-design-20260727.md`; the installer review
  packet is `notes/emmc-hardware-capture-installer-review-20260727.md`. The
  original install passed, but the first Pod run failed safely at the
  boot-region parent check. The correction review packet is
  `notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`.
  Independent review passed without correction in
  `notes/claude-review-17e472f-disposition-20260727.md`. The corrected runtime
  is installed and locally verified under separate authorization; see
  `notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`.
  Independent installed-state review accepted the repair in
  `notes/claude-review-f13e919-disposition-20260727.md`. The later Pod retry
  completed successfully under separate authorization; see
  `notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.
  Independent acceptance and second-copy custody are recorded in
  `notes/claude-review-b3d67a7-disposition-20260727.md` and
  `notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`. Do not
  repeat Stage A.
- The first modified normal boot is Tier 3: it requires explicit owner
  authorization, the owner-managed isolated network to pass
  `notes/isolated-network-validation-checklist-20260726.md`, and an attended
  physical runbook.
- Exact p4 creation and the updated clone-only payload refresh are complete.
  Do not rerun either host write.
- Treat `notes/pod3-oncard-backup-physical-runbook-20260726.md` as completed
  historical procedure.
- The refresh must replace the recovery SD's old automatic
  `/dev/mmcblk2p3 /cage` entry with exactly
  `noauto,ro,noload 0 0`; otherwise local-fs can fsck or mount eMMC cage
  before the backup script's kernel read-only lock.
- `POD3BACKUP` is used on the laptop for the exact prefix rescue and audit
  evidence. Do not connect it to the Pod again under the current DTB.
- Clone p4 is exact ext4 label `POD3STAGE`, UUID
  `400554cb-10ab-446c-9100-cfcf327df0d9`, size `50293899264`, with marker
  `POD3_ONCARD_STAGE_TARGET_OK`.
- The modified clone is currently attached to the laptop, kernel read-only,
  with p1 and p4 mounted `ro,norecovery`; p2 and p3 are unmounted.
- `POD3BACKUP` is also attached, unmounted, and kernel read-only. Its verified
  stock-backup, Stage A, and Gate D rollback copies are documented in
  `notes/sandisk-secondary-backup-copy-result-20260726.md` and
  `notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`, and
  `notes/pod3-owner-access-gate-d-second-copy-result-20260727.md`.

Then follow the post-backup gate in `NEXT_PHYSICAL_STEPS.md`.

## First Recovery Boot Result

- **PASS; independent review complete.** One new backup directory contains
  `STATUS_SUCCESS`, persistent `run.log`,
  device-selection evidence, and no `STATUS_IN_PROGRESS` or `STATUS_FAILED`.
- Saved `/sys/devices/soc0/machine` output confirms the board identity.
- `pod3-recovery-backup.service` completed and cleanly unmounted clone
  partition 4.
- The backup selected the 14.6 GiB internal eMMC, not the approximately 64 GB
  recovery SD.
- `sha256sum -c *.sha256` passes for the eMMC image and cage archive.
- `gzip -t` passes for both compressed artifacts.
- Full decompression of the stock image is exactly `15634268160` bytes.

Root access, recovery Wi-Fi, and Home Assistant control are explicitly later
milestones.

Do not mount eMMC or its image read-write. See
`notes/oncard-emmc-backup-result-20260726.md`.

## Files To Read

- `README.md` - high-level summary and file map.
- `SESSION_PAUSE_STATUS.md` - exact pause state and GitHub state.
- `NEXT_PHYSICAL_STEPS.md` - physical first-boot checklist.
- `docs/privacy-and-update-policy.md` - non-negotiable local-only network,
  data, authentication, update, and acceptance-test requirements.
- `notes/offline-stock-image-inspection-plan-20260726.md` - bounded questions,
  evidence rules, and risk tiers for the completed offline phase.
- `notes/offline-stock-image-inspection-results-20260726.md` - authoritative
  A/B, access, network, MCU-update, mapping, and local-control findings.
- `notes/claude-review-3133292-disposition-20260727.md` - checked disposition
  of the latest independent review and corrected first-access gate.
- `notes/emmc-hardware-region-capture-design-20260727.md` - fixed read-only
  EXT_CSD/boot-region payload, write boundary, and Stage B prerequisites.
- `notes/emmc-hardware-capture-installer-review-20260727.md` - exact-clone
  installer gates, bounded p1 write window, dry-run result, and review
  questions.
- `notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`
  - first Pod-run evidence, safe failure boundary, corrected MMC sysfs
  identity, exact one-file repair path, and historical correction gate.
- `notes/claude-review-17e472f-disposition-20260727.md` - independent PASS on
  the correction, validated Linux 5.4 sysfs relationship, and remaining
  historical pre-repair authorization gate.
- `notes/emmc-hardware-capture-parent-fix-install-result-20260727.md` -
  bounded repair execution, installed identities, persistent audit, preserved
  failed-run evidence, and the completed independent-review gate.
- `notes/claude-review-f13e919-disposition-20260727.md` - independent
  installed-state acceptance and the exact failed-plus-new-success directory
  rule for interpreting the retry.
- `notes/emmc-hardware-capture-stage-a-success-result-20260727.md` -
  successful retry evidence, hashes, EXT_CSD configuration, all-zero boot
  regions, and restore-scope conclusion.
- `notes/claude-review-b3d67a7-disposition-20260727.md` - independent Stage A
  PASS and the state-specific restore condition.
- `notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md` -
  verified 8.43 MB two-device custody result and final media state.
- `notes/emmc-restore-design-20260726.md` - non-executed user-area restore
  design, hardware-region limitation, and SD-environment boundary.
- `notes/isolated-network-validation-checklist-20260726.md` - acceptance gate
  for the owner-managed WAN-blocked network.
- `notes/firewalla-network-state-and-device-gates-20260726.md` - reported
  existing Firewalla policy, permanent-MAC dependency, open-profile removal,
  SSH boundary, and first-networked-boot checks.
- `notes/oncard-emmc-backup-result-20260726.md` - authoritative completed
  backup evidence, exact artifact verification, and next safety boundary.
- `notes/backup-first-recovery-procedure-review-20260726.md` - independent
  audit and historical external-target hardening.
- `notes/oncard-backup-partition-procedure-review-20260726.md` - current exact
  clone-prefix rescue, p4 creation, runtime identity gates, no-write results,
  and review questions.
- `notes/phase1-prefix-backup-attempt-20260726.md` - failed authorized
  Phase-1 attempt, USB reset evidence, source reference hash, and safe pause.
- `notes/oncard-backup-payload-refresh-result-20260726.md` - completed
  fixed-target payload refresh and exact offline verification.
- `notes/pod3-oncard-backup-physical-runbook-20260726.md` - completed
  second-boot media, button, timing, observation, shutdown, and
  success-evidence procedure.
- `notes/j10-physical-access-20260714.md` - baseline J10 audit, coordinates,
  voltage measurements, and Wi-Fi alternative.
- `notes/hardware-bringup-and-j10-findings-20260722.md` - current fixture map,
  power troubleshooting, receive-only capture matrix, and confirmed Frozen link.
- `notes/j10-corrected-receive-sweep-results-20260725.md` - calibrated sweep
  result, evidence limits, safe end state, and next-path decision.
- `notes/j7-variscite-jtag-identification-20260726.md` - conclusive SoM J7
  identification and the board-revision distinction from Free Sleep.
- `notes/j10-measurement-procedure-review-20260725.md` - post-review evidence
  gates, photo findings, retired powered work, and console-versus-Wi-Fi decision.
- `notes/unpowered-dmm-characterization-worksheet-20260725.md` - bounded
  no-power resistance worksheet for J10 and the console-candidate footprints.
- `docs/eight-sleep-pod3-local-control-plan.md` - full plan and reasoning.
- `notes/pod3-forensics-findings-20260701.md` - redacted local forensics findings.
- `PUSH_SCOPE.md` - what may and may not be committed.

## Files Not In This Repo

Do not expect the full forensics report, SD/eMMC images, SSH keys, Wi-Fi credentials, WireGuard configs, NetworkManager profiles, or provisioning archives to be present. They are intentionally excluded.

## Optional Offline Copy

GitHub is the durable digital copy, but it is still an online dependency. For extra resilience, copy this whole sanitized handoff repo to an offline USB drive after cloning or before shutting down the live session.

The future `POD3BACKUP` drive is a good place for this sanitized repo copy, as long as the full forensics report, eMMC images, SSH keys, Wi-Fi credentials, WireGuard configs, and provisioning material remain excluded.
