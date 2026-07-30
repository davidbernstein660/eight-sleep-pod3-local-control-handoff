# Next Physical Steps

## Superseding Checkpoint — 2026-07-30

The chronology below predates hydraulic reconnection and three attended
prime attempts. Do not use its statements that the Pod is powered, the loop
is unprimed, or prime source is absent as current instructions.

Current state: the Pod is powered off; two bounded primes stopped cleanly;
one later 600-second-source run was manually stopped by smart-plug power at
roughly four minutes after shared timing context was lost; the owner found
no leak or post-power-off abnormality; and apparent both-side circulation is
not yet resolved. Later D-1 preflight attempts reached no prime action. They
showed that p3 was unmounted while its boot-volatile kernel read-only flag
was `0`; D-1 now records that flag but gates only on p3 remaining unmounted.
No live action is authorized.

Read, in order:

```text
START_HERE.md
docs/local-control-architecture-realignment-20260730.md
notes/pod3-d1-bounded-prime-offline-review-20260730.md
```

The offline D-1 candidate imports the retained bounded-prime source and
composes the already-proven cold PCAL/P0_1/Ping/Jump/application sequence.
Its operator-visible handoff requires continuous reservoir observation:
remove Pod power immediately if the level approaches the pump inlet, and
top up before any further prime.
It must pass focused review and receive separate owner authorization before
any Pod power, SSH, UART, I2C, or prime action.

The Pod is powered in the accepted hardened normal eMMC slot-A boot, using
the corrected modified clone as its normal-boot carrier. Strict owner SSH is
available. The Pod is open on the bench with the complete hydraulic path
reconnected and the reservoir filled. A five-minute unpowered gravity leak
check passed, but the deliberately drained loop is still unprimed and not
pressure-tested. The Frozen communications gate is enabled. Exactly one R-1
released Frozen from the accepted reset hold and parked the latch at
`fd 7f fd 77`. After the accepted post-release Ping, exactly one reviewed
transition returned Frozen to application `1.4.122` / `d5b41de*`. The
current accepted physical state is approximately `6 W`, with the low bottom
fan on, rear fan off, one large green indicator, no pump/water motion, and
no leak or abnormality. LED state is non-gating. All external debug
fixtures are disconnected. The stock eMMC backup, Stage A capture,
A/B access hardening, and second-copy
custody gates are complete. Read `START_HERE.md`,
`notes/gate-f-first-normal-boot-result-20260727.md`,
`notes/pod3-t1c-firmware-transition-result-20260728.md`, and
`notes/pod3-a0-passive-application-capture-review-20260728.md`, followed by
`notes/pod3-a0-passive-application-capture-result-20260728.md` and
`notes/stop-before-first-actuation-design-20260728.md`, before continuing.
The A-0 and S-0 raw evidence now have verified second-copy custody on
`POD3BACKUP`; that drive is unmounted and kernel read-only. S-0
thermal-disable and separate R-0/R-1 reset hold/release source, checkers, and
host tests now exist only in the repository. Exact implementation commit
`26bddf7` received a deep first-principles PASS; its five non-blocking
findings have been folded into exact commit `8476d61`, which received a
second independent PASS. The separately authorized S-0 run has now passed
mechanical, protocol, kernel-counter, and physical acceptance. Prime-cancel
and prime-start source remain absent. No further physical, UART, I2C, pump,
reset, or Pod-power step is currently authorized.

## Immediate Stop-Before-Actuation Gate

Do not prime yet. The independent S-0/R-0/R-1 source-review gate is closed,
and exactly one idle S-0 run is complete. Read
`notes/pod3-s0-thermal-disable-result-20260728.md` and
`notes/claude-review-s0-result-20260728.md`. Independent result review
passed. Verified second-copy custody also passed; see
`notes/pod3-s0-second-copy-result-20260728.md`.

The exact bracketed R-0 procedure is now
`notes/pod3-r0-idle-reset-hold-procedure-review-20260728.md`. Independent
procedure review passed with no blocking correction; see
`notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`. The
procedure preserves A-0's fixed 180-second, no-argument source: first prove a
fresh application stream, stop for a separate R-0 authorization, then
require exact reset readback and a zero-byte post-reset capture.

Exactly one R0-P pre-bracket is now complete and passed: C-0 returned
`fd 7f fd 77`; A-0 captured `5,970` bytes across `169` valid frames; and the
kernel bracket reconciled exactly at `tx:+0 rx:+5970` with unchanged boot
and zero UART errors. Read
`notes/pod3-r0p-prebracket-result-20260728.md`. R0-P stopped without R-0 and
its authorization is consumed.

R0-P and the later R0-W must remain in the same continuously attended
session. A Pod power/reboot, physical disturbance, owner-link loss,
unattended interval, or significant review delay expires the R0-P baseline
and requires a fresh report, authorization, and R0-P rerun. R0-W is now
complete. Exactly one reset hold reached `fc 7f fc 77`; the UART counter
remained exactly `tx:28 rx:14479` both immediately afterward and through the
mandatory zero-byte 180-second capture. The bottom fan stopped, the rear fan
remained off, the one green LED remained unchanged, wall draw settled from
approximately `7 W` to `6 W`, and no hydraulic or physical abnormality
occurred. Read `notes/pod3-r0w-idle-reset-hold-result-20260728.md`.

R0-W result review passed with no blocking correction; see
`notes/claude-review-24bc8fc-r0w-disposition-20260728.md`.
Both complete R0-P/R0-W evidence trees now have verified,
permission-preserving second-copy custody on unmounted, kernel-read-only
`POD3BACKUP`; see
`notes/pod3-r0p-r0w-second-copy-result-20260728.md`. Exactly one later R-1
passed the reviewed release-and-park chain and stopped in bootloader; see
`notes/pod3-r1-reset-release-result-20260728.md`. Do not repeat R-1.
Independent R-1 result review passed; see
`notes/claude-review-9bf09be-r1-disposition-20260728.md`. R-1's complete
28-file/5,485-byte protected tree now has verified second-copy custody; see
`notes/pod3-r1-second-copy-result-20260728.md`. A fresh physical report and
separately authorized BL-0 bracketed receive-only bootloader observation
subsequently passed: PCAL remained `fd 7f fd 77`, the fixed 180.048-second
capture received zero bytes, UART TX/RX counters were unchanged, and the
physical state remained safe at `5 W`. See
`notes/pod3-bl0-bracketed-bootloader-passive-result-20260728.md`.
Independent result review passed; see
`notes/claude-review-736ead0-bl0-result-disposition-20260728.md`. BL-0
evidence custody is now complete; see
`notes/pod3-bl0-second-copy-result-20260728.md`. The fixed host SSH-wrapper
argument/exit-status correction passed independent source review; see
`notes/pod3-fixed-bracketed-ping-wrapper-review-20260728.md` and
`notes/claude-review-710bd4d-ping-wrapper-disposition-20260728.md`.
A later offline identity delta removes the literal owner-key fingerprint
from the current tree and makes a live time-limited agent signature for the
protected local `.pub` path mandatory. Focused independent review passed;
the Pod's `authorized_keys` remains the authoritative remote identity gate.
See
`notes/claude-review-27bbe6a-time-limited-agent-disposition-20260728.md`.
Run
`ssh-add -t 4h /home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519` when a new
access window is needed. Exactly one later authorized Ping passed with one
CRC-valid bootloader Pong, exact `tx:+5 rx:+7`, unchanged PCAL/boot/service
state, and no physical change. Do not repeat it. Independent result review
passed. Verified second-copy Ping-evidence custody is complete;
`POD3BACKUP` is unmounted, kernel read-only, and safe to unplug. The separate
checkpoint-bound wrapper and its original 13 tests passed focused source
review at `aa19135`. A narrow offline RX-bracket correction now rejects
counter deficits while recording positive timing excess and passed focused
review at `0e12b4f`. A final offline refinement accepts and records at most
`1,036` excess bytes, rejects a larger anomaly, and passes 17 focused tests.
Focused review passed with no further correction at `a527fcc`; see
`notes/claude-review-a527fcc-transition-rx-ceiling-disposition-20260728.md`.
Exactly one later authorized transition passed mechanically and physically:
37 CRC-valid frames, one expected Jump acceptance, exact
`tx:+5 rx:+1309`, zero RX excess, unchanged PCAL/boot state, and a stable
five-minute watch at `6 W` with only the low bottom fan. Read
`notes/pod3-reviewed-firmware-transition-result-20260728.md`. Do not repeat
the transition. Independent result review passed; see
`notes/claude-review-7e072f7-firmware-transition-result-disposition-20260728.md`.
It identified an FDC1004 configuration-write failure followed by cap-water
unavailability. Disposition that condition before the first prime; it does
not block receive-only telemetry. Verified second-copy custody subsequently
passed; see
`notes/pod3-reviewed-firmware-transition-second-copy-result-20260728.md`.
`POD3BACKUP` is unmounted, kernel read-only, and safe to unplug. Any LED
change remains a non-gating observation.

Source-review history:

`notes/claude-review-26bddf7-pre-actuation-stop-controls-disposition-20260728.md`
and
`notes/claude-review-8476d61-pre-actuation-delta-disposition-20260728.md`.
Procedure-review history:
`notes/claude-review-d00ca1f-r0-procedure-disposition-20260728.md`.
Prime cancel remains later offline work. The three distinct controls are:

1. fixed two-side `0x40 enabled=0` thermal disable;
2. fixed `0x52 0x01` prime cancel, first tested while prime is already
   inactive; and
3. separate P0_0 reset-hold and deliberate-release helpers.

Thermal disable does not cancel prime. Reset hold is abrupt and is not a
graceful off command. No live test follows unless the required result review
and evidence-custody gates pass and the owner then supplies a fresh physical
report and a separate authorization for exactly one named step. The S-0
authorization was consumed and does not carry into R-0.

The first S-0 run was the expected physical no-op because both sides were
already disabled. It received one exact acknowledgement per side with
`tx:+18`, exact raw/counter reconciliation, and no physical actuation. Do not
repeat it. Independent raw parsing also proves uninterrupted A-0-to-S-0
counter continuity and that both back-to-back frames were acknowledged.

The later first prime remains behind the explicit operator pump hold and the
FDC1004/cap-water disposition. Tell the owner plainly before the pump is
about to start so the requested observer can come to the bench. After every
fixed interval, positively confirm pump off, conduct the first pressure leak
inspection, and allow reservoir refill before any separately authorized
later interval.

Prime cancel is the normal first-prime stop. R-0 is the emergency subsystem
abort, with the smart plug as physical-hazard backstop. After a successful
cancel plus pressure/refill checkpoint, characterize pump-active R-0 in its
own attended step before any TEC use or unattended control.

## Authoritative Current Gate

The backup-only recovery boot is complete:

- exactly one p4 run contains `STATUS_SUCCESS` and no failure/in-progress
  status;
- eMMC selection and kernel read-only evidence pass;
- both artifact checksums and gzip integrity tests pass;
- the full decompressed image is exactly `15634268160` bytes;
- the raw image has a coherent three-partition MBR ending at the exact device
  byte length; and
- the clone environment sector and sector 0 are unchanged from their verified
  pre-run state.

Coverage result: `dd if=/dev/mmcblk2` captured the complete user area. Stage A
later captured and source-reread both 4 MiB boot regions and EXT_CSD. Both
boot regions are entirely zero and disabled by `PARTITION_CONFIG=0x00`.
Authenticated RPMB remains outside ordinary imaging.

Do not repeat p4 creation, payload refresh, or the backup boot. Independent
review of `notes/oncard-emmc-backup-result-20260726.md` passed. A second copy
of the complete compressed run now exists on `POD3BACKUP` and passed hashes,
gzip tests, and full file-by-file comparison before and after reconnect.

Pause state: two-device custody and bounded read-only stock-image inspection
are complete. Source, host-only tests, and a dry-run-first installer now exist
for a separate read-only capture of `boot0`, `boot1`, and relevant EXT_CSD
boot-selection evidence. The exact-clone dry run passed and wrote nothing.
Independent installer review passed with no blocking correction. Stage A has
now been installed on clone p1 under separate authorization and its read-only
post-verification passed. The first authorized blind recovery run then failed
safely before any EXT_CSD or boot-region read because `lsblk` reported no
`PKNAME` for `mmcblk2boot0`. Exact failure evidence is preserved on p4. The
corrected source, fixture tests, and exact one-file repair path pass a
real-clone no-write dry run. Independent correction review passed without
changes. The separately authorized repair has now installed the corrected
runtime, preserved the failed-v1 runtime and first-run evidence, and passed
local read-only verification. Read
`notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`.
The execution record is
`notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`. There is
no currently authorized physical Pod step. Independent review accepted the
repaired installed state and corrected the post-run directory-count rule; see
`notes/claude-review-f13e919-disposition-20260727.md`. The separately
authorized retry then completed successfully and passes local verification.
Independent result review passed without blocking correction, and the exact
successful raw directory now has a verified second copy on `POD3BACKUP`.
Stage A is closed. Do not repeat it or begin a normal Pod boot or any
network/eMMC change.

The owner reports that the Firewalla MAC-scoped Pod policy is already built
and has more than a year of successful block history. Read
`notes/firewalla-network-state-and-device-gates-20260726.md`. Network readiness
does not remove the device-side gates or authorize a boot.

The source-only owner-access milestone is now complete. It contains a
secret-safe payload builder, fixed-path transactional A/B mutator, one-shot
recovery runtime and unit, exact-clone dry-run-first installer/re-arm tool,
dummy and exact-stock tests, and an attended runbook. Both exact stock slots
passed target-binary validation, and the real clone passed a no-write dry run
while fully read-only. Read:

- `notes/pod3-owner-access-and-repair-design-20260727.md`;
- `notes/pod3-owner-access-physical-runbook-20260727.md`; and
- `notes/pod3-owner-access-review-packet-20260727.md`; and
- `notes/claude-review-4d402f9-disposition-20260727.md`; and
- `notes/claude-review-5495568-disposition-20260727.md`; and
- `notes/pod3-owner-access-actual-input-dry-run-result-20260727.md`; and
- `notes/claude-review-3831b20-disposition-20260727.md`; and
- `notes/pod3-owner-access-gate-c-install-result-20260727.md`; and
- `notes/claude-review-b7e126c-gate-c-disposition-20260727.md`; and
- `notes/pod3-owner-access-gate-d-result-20260727.md`; and
- `notes/claude-review-21e9172-gate-d-disposition-20260727.md`; and
- `notes/pod3-owner-access-gate-d-second-copy-result-20260727.md`.

Claude passed exact commit `4d402f9` with non-blocking notes. The firewall,
`eight-kernel`, and wait-online questions were closed from exact A/B images.
The safe-parent calls were made locally consistent, and the five directly
executed target binaries are now individually pinned. Claude then passed the
exact resulting commit `5495568` with no blocking defect.

The three private inputs were prepared outside the repository, and Gate B's
actual-input exact-clone dry run passed with no write or secret leakage.
Independent review confirmed no source change, reverified the untouched
clone and secret boundary, and cleared Gate C for owner authorization. There
was then a separate owner authorization for Gate C, and clone-p1 installation
completed with exit `0`. Independent local checks verify the one-use arm,
exact installed hashes, isolation masks, systemd graph, persistent audit,
unchanged sector 0/fstab, and restored read-only state. The Pod stayed off
and eMMC was untouched. The clone is now armed, so do not insert or boot it.
Independent installed-state review subsequently passed with no blocking
correction, and the owner separately authorized Gate D Pod power plus bounded
eMMC convergence. Gate D then completed with exactly one returned
`STATUS_SUCCESS`/`ACCESS_POLICY_COMPLETE` run. Both slots' rollback,
mutation, desired-state, target-tool, filesystem, and final relock evidence
passes locally; the backups and Stage A prerequisites also reverify. The
returned clone passed final unmounted/kernel-read-only verification and was
then physically removed from the laptop.
Independent Gate D/Gate E review passed with no blocking
correction. Both slots carry the same first-access policy, closing the
unhardened-A/B-fallback exposure. The sensitive rollback sets now have a
byte-identical, permission-preserving second copy on `POD3BACKUP`.
`POD3BACKUP` is unmounted and kernel read-only.

The earlier no-SD Gate F instruction was corrected after this unit again
failed to complete its boot sequence without an SD. The golden original was
identified and preserved read-only. Two independent reviews passed the
bounded carrier correction, and a separately authorized exact 4 KiB write
restored the pristine `mmcdev/mmcblk=2` environment onto the safe modified
clone. Full 8 MiB byte-scope proof and independent post-write verification
passed; both environment blocks have protected custody on `POD3BACKUP`. See
`notes/pod3-normal-boot-carrier-correction-result-20260727.md`.

The modified clone is the reviewed normal-boot carrier. Gate F subsequently
completed on normal eMMC slot A with that clone and no button held. Strict
owner SSH, passwordless root, permanent-MAC isolation, local time, p3
suppression, and the complete reviewed mask set passed live checks. Frank
never started, neither subsystem UART was opened, and the Pod remained
physically idle at approximately 5 W. Independent review passed without a
blocking correction and selected a separately gated B-0 passive Frozen
listener as the next telemetry step. The exact helper and eleven host-only
tests passed independent review with no blocking correction; opening the live
UART was then attempted once but target Python failed on the unavailable
`dataclasses` import before defining or invoking the UART path. Raw output is
empty and the Pod was not touched. The dependency-free correction passes
eleven host tests plus a live target import-only/argument-rejection probe.
Independent delta review passed without a blocking correction. A retry
was then freshly authorized and completed successfully: 60.033 seconds,
zero received bytes, normal timeout, 258 ownership checks, identical
before/after termios, and no physical change at approximately 5 W.
See
`notes/gate-f-first-normal-boot-result-20260727.md` and
`notes/claude-review-22acf55-gate-f-disposition-20260727.md`, then
`notes/pod3-b0-passive-frozen-capture-review-20260727.md` and
`notes/claude-review-76975c7-b0-disposition-20260727.md`, then
`notes/pod3-b0-first-attempt-import-failure-20260727.md` and
`notes/claude-review-dd6cba1-b0-portability-disposition-20260727.md`, then
`notes/pod3-b0-passive-frozen-capture-result-20260727.md`.

B-0 is closed. Do not repeat it automatically. Offline B-1 design now has one
candidate only: Frozen `GetTemperatures` opcode `0x41`, exact frame
`7e 01 41 94 79`. This Pod's exact bundled Frozen image has a unique `0x41`
handler that reads and serializes four temperature values, and the retained
live boot capture matches its version/build identifiers. A fixed one-write
helper, laptop-side evidence checker, and 25 host-only tests passed
independent review at exact commit `50093d6` with no blocking correction.
The owner separately authorized one execution. It passed mechanically with
one five-byte write, zero response bytes, `tx:0 -> tx:5`,
`rx:0 -> rx:0`, exact cleanup, and no physical change. B-1 is complete and
closed against retries.

Offline follow-up found that Frozen starts in its bootloader, explicitly
reports `Auto-jump to FW (DISABLED)`, and reaches the application only after
the stock host's jump exchange. Because Frank was masked and the pre-B-1
Frozen TX counter was zero, the `0x41` application query was almost certainly
sent to the bootloader. Exact application tracing also shows `0x01` is a
mode-reporting Ping, not a session opener. Do not retry `0x41` and do not
combine Ping with a jump. The smallest next experiment was one exact,
separately reviewed Ping used only to distinguish `81 00 42` bootloader from
`81 00 46` firmware state. The literal-only helper, laptop-side checker, and
25 host tests passed independent review at exact commit `802bfde` with no
blocking correction. The owner then authorized exactly one execution. It
passed mechanically with one five-byte write, exact cleanup,
`tx:5 -> tx:10`, `rx:0 -> rx:0`, no UART error counters, zero response
bytes, and no physical change. Frozen mode was not observed. B-2 is complete
and closed against automatic or same-session retry.

The lower-address bootloader has not been disassembled, so its command set is
unknown. B-2 was justified only as a byte-for-byte replay of the exact
CRC-valid Ping observed from the stock host on this board, with no builder,
parameter, or retry.

Read-only post-B-2 inspection found the more likely cause of all three silent
runs. The exact live Capybara bundle contains the subsystem reset and
I/O-expander implementation. Its embedded vendor assemblies were extracted
and decompiled offline: P0_0 is Frozen reset, P0_1 is the separate active-low
Frozen communications gate, vendor output latches are `fc 3f`, vendor
directions are `fd 31`, and outputs are programmed before directions. Frank
waits for Capybara readiness. With Capybara and Frank masked, that
out-of-band prerequisite never ran during B-0/B-1/B-2.

Separately authorized C-0 then measured the current expander state directly.
The exact four bytes were `ff 7f ff 77`, and the mechanically strict checker
passed. Port 0 is the load-bearing result: P0_0 reset is input/high-Z and
released, while active-low P0_1 communications is input/high-Z and disabled.
The non-default Port-1 outputs are P1_3 RGB LED enable and P1_7 green debug
LED, both active; neither is a thermal or hydraulic actuator. This directly
confirms the missing communications-enable state and strongly explains the
three silent UART experiments. It does not yet prove that enabling P0_1 will
restore traffic.

C-0 is complete and closed against automatic retry. Read-only follow-up
identifies U-Boot's exact `0x7f/0x77` LED writes as the Port-1 source and
proves no kernel expander driver or gpiochip is bound. A source-only C-1
packet now targets only P0_1: exact two-byte write `02 fd`, verify
`fd 7f ff 77`, exact two-byte write `06 fd`, then verify `fd 7f fd 77`.
The reset latch stays high, reset direction stays input, and Port 1 is
structurally unreachable. Its 19 focused tests and target import-only probe
pass. Independent source review passed exact commit `9af6bf8` with no
blocking correction. The reviewed helper remains byte-identical.

The fresh physical gate and separate owner authorization were later
satisfied. Exactly one C-1 run passed:

```text
preimage:    ff 7f ff 77
latch-only:  fd 7f ff 77
final:       fd 7f fd 77
```

The checker confirmed only P0_1 changed, reset stayed safe, Port 1 stayed
unchanged, and communications reached output-low/enabled. Laptop-side
orchestration recorded identical Frozen UART counters before and after:
`tx:10 rx:0`, with no error fields. That no-change result was pre-committed
as uninformative. Post-run physical state remained approximately 5 W with
normal LEDs, no sounds, and nothing abnormal.

C-1 is complete and must not be retried. The immediate next step is offline
result review, not another device action. That independent review now passes
with no blocking correction. The existing B-0 passive helper and B-2 Ping
helper remain byte-identical to their reviewed sources; 36 combined tests
pass. Reuse does not require another source-review cycle.

The new experiment identities are C-2, passive post-enable observation, and
C-3, one post-enable Ping. Each required its own fresh physical report and
explicit authorization. The owner separately authorized C-2, which
completed for 60.033 seconds with zero bytes, exact cleanup, unchanged
`tx:10 rx:0` counters, and unchanged approximately 5 W physical state. C-2
silence is inconclusive, as pre-declared, and C-2 is now complete.

C-3 then received its own fresh physical report and explicit authorization
and completed exactly once. Its bracket proved PCAL state `fd 7f fd 77`
before and after, unchanged boot ID, monotonic uptime, and exact UART
counter deltas `tx:+5 rx:+7`. The response
`7e 03 81 00 42 75 e0` is one CRC-valid Pong reporting bootloader mode.
Post-run state remained approximately 5 W with normal LEDs, no sounds, and
nothing abnormal. C-3 is complete and must not be repeated.

Offline follow-up decoded the retained J10 `0x84` response as a success byte
plus the exact 128-byte application header from the bundled Frozen payload.
That header carries matching application size, CRC32 metadata, version
`1.4.122`, and build `d5b41de*`. It does not report bootloader version
`1.0.0`. A live `0x04` query is omitted because it would only re-read
self-reported metadata and would not prove current application-body bytes.

The offline startup/transition design is now complete and awaits independent
source review. It deliberately separates cold-state proof, the fixed C-1
communications enable, bootloader Ping, and one literal-only firmware
transition. None is authorized or automatically chained. C-1's
communications state is volatile: the power removal required before
reconnecting hydraulics will lose it. Do not connect hydraulics while
powered merely to preserve state. Do not power-cycle as an experiment,
retry Ping, start Capybara or Frank, issue `JumpToFirmware`, pulse reset,
perform another I2C state write, or send `0x04`. The exact C-3 procedure and
result are
`notes/pod3-c3-bracketed-post-enable-ping-procedure-20260728.md` and
`notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md`; the offline
decode and proportionality decision are
`notes/post-c3-getfirmware-offline-analysis-20260728.md`; and the complete
next-boot/source-review packet is
`notes/post-c3-cold-boot-firmware-transition-design-20260728.md`.

The C-1 failure boundary is intentionally narrow. If execution stops after
the first `02 fd` latch write, P0_0 and P0_1 remain inputs, so the changed
latch is electrically invisible. A full Pod power removal and ordinary boot
is the documented volatile-state revert to `ff 7f ff 77`; a warm reboot is
not claimed as equivalent. See
`notes/pod3-c1-frozen-communications-enable-review-20260728.md` and
`notes/claude-review-9af6bf8-c1-disposition-20260728.md`, followed by
`notes/pod3-c1-frozen-communications-enable-result-20260728.md`,
`notes/claude-review-eaef9b1-c1-result-disposition-20260728.md`, and
`notes/post-c1-communications-enabled-decision-tree-20260728.md`, followed
by `notes/pod3-c2-passive-post-enable-result-20260728.md`,
`notes/claude-review-f739be2-c2-result-disposition-20260728.md`, and
`notes/pod3-c3-bracketed-post-enable-ping-procedure-20260728.md`, followed
by `notes/pod3-c3-bracketed-post-enable-ping-result-20260728.md` and
`notes/post-c3-getfirmware-offline-analysis-20260728.md`.

Separately, exact application tracing finds no auto-prime path, treats `0x53`
as outbound MCU status rather than a host deadman, and the retained stock
jump showed pumps/TECs/valves off while a low bottom fan appeared later.
T-1c has now reproduced that transition once on this owner-controlled boot:
the expected application started, remained at `6 W`, and passed a five-minute
attended physical watch. This does not authorize prime, pump, target, TEC, or
another transition.

P0_1 volatility is a cold-start interlock only. Once communications is
enabled, a bridge crash does not close the gate. Do not use the gate as the
runtime deadman; command-duration/off behavior and the final smart-plug
hazard layer remain separate commissioning work.

The cover and main Pod station were both drained. Before future pump use,
treat the full loop as air-filled. The first reservoir load may be drawn
into the cover/base; the procedure must stop the pump, confirm it is off,
allow an owner refill, inspect for leaks, and only then consider another
bounded prime interval. Never run the pump dry and never enable a TEC before
stable full-loop circulation. See
`notes/hydraulic-restoration-and-first-prime-requirements-20260728.md`.

The firmware transition is complete and independently accepted. The quiet
bottom fan did begin after the ten-second helper and stayed below the
wattmeter's visible resolution, exactly bounding wall power as a high-power
pump/TEC tripwire rather than a sensitive fan detector.

A-0 is complete and must not be repeated automatically. Its fixed
three-minute `O_RDONLY` capture returned `5,981` bytes across `169`
CRC-valid frames with no opening or closing fragment. Driver counters
reconciled exactly at `tx:+0 rx:+5981`; PCAL state and boot ID were
unchanged. Eighteen autonomous temperature updates carried plausible
nonzero values, and the firmware reported `0 reads failed out of 1200`.
The physical state remained `6 W` with the expected low bottom fan and no
pump, water movement, leak, heat, or abnormality.

No new live step follows automatically. Independent A-0 result review is
complete, and its raw evidence has verified second-copy custody on
`POD3BACKUP`. Decode its recurring status families offline and design the
receive-only telemetry parser. Before the first pump command, separately
design and review both the fixed normal off/disable action and P0_0
reset/hold fallback, then the bounded prime procedure.

The raw A-0 capture may contain device identity and must never be committed.
Its complete 33-file evidence tree now has byte-identical,
permission-preserving custody on unmounted, kernel-read-only `POD3BACKUP`,
including a post-unmount read-only reread. See
`notes/pod3-a0-second-copy-result-20260728.md`.

Before any later actuating Stage 3 command, require both a normal fixed
off/disable operation and an independently reviewed P0_0 reset/hold fallback.
A reset pulse is an abrupt MCU restart into bootloader, not yet a proven
graceful stop.

Opcode `0x40` remains excluded in every form, including a disabled payload.
Wi-Fi power saving was disabled at runtime for this boot, but the persistent
profile remains default. Design a reviewed symmetric A/B correction before
long-running control; do not mistake the volatile live setting for a durable
fix. See
`notes/post-b0-link-and-uart-counter-findings-20260727.md` and
`notes/pod3-b1-single-temperature-query-review-20260727.md`, then
`notes/claude-review-50093d6-b1-disposition-20260727.md` and
`notes/pod3-b1-single-temperature-query-result-20260727.md`, followed by
`notes/post-b1-frozen-mode-and-uart-analysis-20260727.md`,
`notes/pod3-b2-frozen-mode-ping-review-20260727.md`, and
`notes/claude-review-802bfde-b2-disposition-20260727.md`, plus
`notes/frozen-application-jump-safety-analysis-20260727.md`, then
`notes/pod3-b2-frozen-mode-ping-result-20260727.md`,
`notes/claude-review-dc59d3a-b2-result-disposition-20260727.md`, and
`notes/post-b2-capybara-subsystem-enable-analysis-20260727.md`, followed by
`notes/claude-review-post-b2-pcal-hazard-disposition-20260728.md` and
`notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`, plus
`notes/claude-review-72395a5-c0-disposition-20260728.md`.

The Pod remains open on the workbench. Hoses and reservoir are now connected
and filled, but the loop remains unprimed and not pressure-tested. This is
still a non-actuating hold: no prime, pump, TEC, target-temperature,
solenoid, vibration, Frank, or other actuator command is authorized. B-0
through B-2, C-0 through C-3, T-1c, and A-0 are complete and are not awaiting
retries. See `notes/pod3-t1c-firmware-transition-result-20260728.md` and
`notes/pod3-a0-passive-application-capture-result-20260728.md`.

## Stage A First Attempt — Closed

The first Stage A run used the reviewed factory-reset-button sequence. All
control-board LEDs went dark at about 20 seconds, no physical hazard occurred,
and the returned clone contains one exact `STATUS_FAILED` run. The runtime
stopped at:

```text
expected exactly one parent disk for /dev/mmcblk2boot0, found 0
```

It had already recorded `RO=1` for `/dev/mmcblk2` and p1-p3. It did not invoke
the EXT_CSD helper or create boot-region images. The failed-v1 runtime is no
longer installed; it is preserved in the p1 repair audit.

Independent review of the correction passed, and the separately authorized
bounded one-file clone-p1 repair is complete. The existing physical runbook
passed repaired installed-state review. At that historical checkpoint it
became eligible only after a new explicit Pod-power authorization. The
completed retry below supersedes that gate.

## Stage A Corrected Retry — Complete

The owner separately authorized the corrected retry. The factory-reset button
was released at 10 seconds; control-board LEDs went dark at approximately 24
seconds; and no physical abnormality occurred.

Returned p4 has exactly:

```text
20210324T102521Z-118d9cc2  STATUS_FAILED (historical, unchanged)
20210324T102521Z-baf9a577  STATUS_SUCCESS + CAPTURE_COMPLETE
```

Every core checksum, source reread, size, before/after RO assertion, clone
sector/environment hash, and pre-existing backup integrity check passes.
Boot0 and boot1 are each 4 MiB of zeros; EXT_CSD reports no enabled hardware
boot partition. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.

Independent review passed. The exact 25-file/8,427,457-byte successful
directory was copied to `POD3BACKUP`, fully compared after a clean unmount and
read-only remount, and both media returned to kernel read-only. See
`notes/claude-review-b3d67a7-disposition-20260727.md` and
`notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`.

Do not repeat Stage A. The access-repair and equivalent A/B owner-access
source packet and its exact post-review delta both passed independent review.
The actual-input Gate B dry run and separately authorized Gate C clone-p1
installation both passed. Stop with the armed clone on the laptop for
independent installed-state review. That review has now passed and Gate D has
separate owner authorization. The attended sequence has now completed with a
local PASS, and independent Gate D/Gate E review passed with no blocking
correction. This historical stop was later superseded by the separately
authorized and locally successful Gate F run.

## Completed Hardware Work

- TC2050-IDC fits J10 without force.
- Every J10 path through the IDC cable and breakout is continuity-mapped.
- A4 maps to breakout terminal 9 and is confirmed ground.
- The series resistor measures `5.07 kOhm`.
- CP2102N receive-only wiring has been exercised with `TXD`, `3V`, and `5V`
  physically disconnected.
- Terminal 3/B3 is the 38400-baud Linux-to-Frozen command direction.
- Terminal 5/B1 is the 38400-baud Frozen-to-Linux return direction; all 52
  captured frames passed CRC validation.
- The CP2102N passed byte-for-byte loopback at 38400, 115200, and 921600.
- A corrected terminal-5 end-to-end control captured 6,405 bytes containing
  215 CRC-valid frames with no invalid or trailing bytes.
- The complete corrected 115200 normal-boot sweep found no credible console
  stream on unresolved J10 terminals 1, 2, 4, 6, 7, 8, or 10.
- The local DTB routes logical recovery console `ttymxc3` through i.MX8 UART4
  on SoM pins 83/85, whose custom carrier breakout remains unidentified.
- The earlier no-boot/clicking condition was resolved by fully reseating the SD
  in the board slot. Normal board LED behavior returned.
- Current photographs identify U19 beside J10 as an `STM32F030CCT6` and show
  two unpopulated four-hole groups near `RST`/`SD`/`SW4`/`BOOT`, plus J150 on
  the i.MX8 side. These are evidence and candidate locations, not pinouts.
- New photographs and the official Variscite datasheet conclusively identify
  the removable SoM's ten-contact `J7` as processor JTAG, including TRST and
  POR reset. It is not a UART header and is not Free Sleep's 14-contact J7.
- The same primary source confirms SoM pin 83 as UART4 RX, pin 85 as UART4 TX,
  and ordinary UART logic as 3.3 V. This improves a future direct-continuity
  fallback but does not make visual carrier-pad guessing safe.

## Next Work: Access-Only Hardened Boot Design

The corrected procedure completed on 2026-07-25. It closed the missing-terminal
gap under a calibrated, metadata-preserving process. J10 did not expose
credible 115200-baud U-Boot or Linux console output during ordinary power-up.
Do not repeat the sweep or connect CP2102N TXD to J10.

The earlier unpowered resistance session produced a complete J10-to-ground
matrix. The photo-dependent candidate-footprint portion was stopped because
the pads could not be identified confidently. Do not resume that work with
alligator clips or uncertain pad locations.

The first external-target recovery boot failed safely because both USB
controllers are disabled. The corrected on-card recovery boot has now
completed successfully. Review `notes/oncard-emmc-backup-result-20260726.md`;
do not repeat either boot.

The external-target refresh completed at `20260726T030546Z`. Its fixed
on-card replacement completed at `20260726T081635Z` and passed offline
verification. See
`notes/oncard-backup-payload-refresh-result-20260726.md`.

The image and cage archive contain secret material. Keep both verified copies
read-only and do not commit or paste their contents. The bounded inspection is
complete; see `notes/offline-stock-image-inspection-results-20260726.md`.

The bounded 619 MB copy to the historical SanDisk completed and independently
reverified after reconnect, satisfying the immediate second-device custody
gate. It does not rehabilitate that device for sustained writes: it
disconnected twice during much larger operations. Never use it as the sole
long-term copy or active decompression workspace.

Use a reliable 64 GB-or-larger external SSD or quality flash device for any
future general decompression and as a preferred additional long-term copy.
Do not format or copy to a new device until its exact identity, capacity,
filesystem, and proposed commands receive a separate dry-run review.

Prefer an encrypted destination because the backup contains credentials,
keys, device identity, and private operational data. Encryption layout,
recovery-secret custody, and filesystem creation must be part of the reviewed
copy-off runbook rather than improvised at attachment time.

The read-only inspection established:

- the observed recovery-button U-Boot environment is on removable SD, not at
  the zeroed candidate eMMC user-area range; ordinary eMMC-boot environment
  storage remains unproven;
- A/p1 was active at capture time and B/p2 is a bootable stock fallback;
- both slots must receive equivalent privacy hardening while retaining
  rollback;
- both stock slots have no authorized-key file, use SSH TCP 8822, allow only
  `rewt`, and deny direct root login;
- the p3 profile is WPA-PSK with automatic addressing, has no explicit MAC
  policy, and must remain secret;
- both rootfs slots retain an SSID-less open wpa_supplicant block;
- stock p3 startup can fsck, mount with `discard`, or reformat after an
  unaccepted fsck result;
- stock `frankenfirmware` can locally flash Frozen or Sensor on a version
  mismatch, while no backup of the currently running MCU firmware exists;
- Frozen is `/dev/ttymxc2` and Sensor is `/dev/ttymxc0`; and
- cloud DAC can be replaced later by a narrow local bridge to Frank's
  `/persistent/deviceinfo/dac.sock`.

Before the first modified normal boot, the Tier-2 payload must:

- apply equivalent-policy changes to A and B in one offline pass, with
  per-slot before/after hashes;
- install an owner-only key and the independently reviewed root-capable
  policy;
- mask `persistent-manager.service` and `persistent.mount`, leave p3
  unmounted, and redirect NetworkManager to a rootfs keyfile path in both
  slots;
- set `cloned-mac-address=permanent`, retain exactly one intended WPA-PSK
  profile, and remove the SSID-less open block from both slots;
- mask `frank.service` outright for boot #1;
- neutralize DAC, Capybara, defibrillator, swupdate, Vector,
  jetstream-uploader, public DNS/NTP fallbacks, and any other vendor egress or
  actuation path needed for access-only commissioning;
- use the owner-validated Firewalla policy and local NTP;
- include a reviewed, disabled-by-default bounded recovery action capable of
  repairing only the A/B access/network files if first SSH fails; and
- preserve A/B rollback without permitting fallback to unhardened stock.

The payload and attended runbook now exist and have passed local source,
exact-stock, and exact-clone no-write validation. The exact source and its
post-review delta passed independent review. The actual-input no-write dry run
and separately authorized Gate C media installation also passed. Obtain
independent installed-state review before any Pod use. That review and the
separate Gate D authorization led to a completed local PASS. Stop for
the separate Gate F decision. That gate subsequently passed on slot A with
independent Firewalla confirmation and no actuation. Continue with
`docs/local-control-commissioning-plan.md`; no UART open, Frank unmask, or
thermal command is authorized by Gate F.

The photo-based J10-as-STM32-header interpretation remains a strong hypothesis,
not a complete pinout. It does not authorize STM32 flashing.

Do not attach the CP2102N or TC2070 to the removable SoM's J7. The public
TC2070/921600 procedure applies to a different 14-contact carrier footprint on
a different control-board revision.

Do not perform a powered capture merely because a four-hole group has a
ground/supply/high-impedance-looking resistance pattern. Resume physical UART
work only with suitable fine probes and direct, unpowered continuity from an
accessible carrier pad to SoM pin 85. Ground pin 89 is a useful local
cross-check after connector orientation is known, but it is not unique among
the connector's many ground contacts.

Normal-boot owner-key injection is now preferred over a blind recovery-Wi-Fi
modifier because the saved p3 NetworkManager profile already describes the
unit's working radio path. The owner has implemented Firewalla device/group
isolation. Before the Pod joins it, recheck
`notes/isolated-network-validation-checklist-20260726.md`, explicitly preserve
the permanent MAC, and recreate the temporary TCP 8822 administration allow
if it has expired.

## Offline On-Card Target Gate

The p4 and payload items below are completed historical procedure. Do not
rerun them. Use their retained commands only as audit context.

Before any recovery-button boot:

- The original SD remains physically stored elsewhere.
- The only attached `A`/`B`/`cage` card is the prepared recovery clone
  identified by
  `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- The sentinel's token, whole-card byte size, and three UUIDs match the
  attached card.
- Partition A, cage, and the external evidence archive begin mounted
  read-only.
- `factory-reset.service` resolves to `/dev/null`, and the destructive
  multi-user wants link is absent.
- Independently review
  `notes/oncard-backup-partition-procedure-review-20260726.md`.
- The first authorized Phase-1 execution failed when `POD3BACKUP` disconnected
  during archive hashing. A cooled full-speed read later proved that the image
  bytes exactly match the clone-prefix hash. The authorized journal recovery
  later succeeded, but the mandatory post-repair hash caused a second USB
  disconnect under active cooling. Do not retry that hash. The owner waived
  the full-prefix prerequisite and accepted the committed sector-0 recovery
  basis. Follow `notes/sector0-only-p4-continuation-20260726.md`.
- Dry-run the corrected no-SanDisk p4 operation before any clone MBR write:

```bash
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase create-stage
```

- Only after the failed-target gate, a new explicit authorization, and any
  required follow-up review, add:

```text
--execute --i-understand-this-writes-to-archive
```

- Require the exact 13,570,670,592-byte rescue file, portable hash, independent
  live-source re-read match, MBR/table evidence, and
  `PREFIX_BACKUP_VERIFIED`.
- Only then dry-run, review, and separately execute Phase 2:

```bash
sudo scripts/prepare_oncard_backup_partition.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --archive-mount /mnt/pod3backup \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --phase create-stage
```

- Expect this Phase-2 dry run—and the execute form when later authorized—to
  spend roughly 10–20 minutes reading about 27.14 GB before any table write:
  one complete hash of the archived 13.57 GB prefix plus one fresh hash of the
  same live-clone range. `sha256sum` has no progress display during the first
  read; this is not evidence of a hang.
- The Phase-2 execute command additionally requires the exact literal:

```text
--execute --i-understand-this-writes-to-clone --confirm-partition-bytes 50293899264
```

- If `sfdisk` succeeds but the immediate MBR/table gate fails, stop before
  `mkfs` and report the output. Do not improvise a retry. The separately
  reviewed 512-byte MBR-only recovery sequence is pre-written under
  “Pre-written MBR-only recovery action” in
  `notes/oncard-backup-partition-procedure-review-20260726.md`.
- Verify p4 as exact index 4, byte size `50293899264`, ext4 label
  `POD3STAGE`, UUID `400554cb-10ab-446c-9100-cfcf327df0d9`, PARTUUID
  `51a45943-04`, and marker `POD3_ONCARD_STAGE_TARGET_OK`.
- Mount p4 `ro,noload` at `/mnt/podStage`, then no-write run and review:

```bash
sudo scripts/prepare_recovery_sd_first_root.sh \
  --target /dev/sdX \
  --mount-a /mnt/podA \
  --cage-mount /mnt/podCage \
  --backup-mount /mnt/podStage \
  --sentinel-token 20260701T084019Z_2a1b2995 \
  --refresh-prepared-backup
```

- Only after approval, add:

```text
--execute --i-understand-this-writes-to-clone
```

- Verify the resulting refresh manifest, installed script syntax,
  `TimeoutStartSec=infinity`, pre-network/networkd/Variscite-Wi-Fi/factory-reset
  ordering, factory-reset mask, backup-service enablement, and read-only mount
  state.
- Verify `/etc/fstab` contains exactly:

```text
/dev/mmcblk2p3   /cage   ext4   noauto,ro,noload   0 0
```

  and that the audit directory contains `fstab.before`. The observed stock
  entry (`nofail,noatime,discard 0 2`) must not remain, because it can fsck or
  mount eMMC cage before the backup script applies its kernel read-only lock.
- Leave `POD3BACKUP` on the laptop or disconnect it. Do not attach it to the
  Pod under the current disabled-USB DTB.
- The complete J10/CP2102N fixture is removed.
- Bed is unoccupied, thermal state is idle/off, and upstream power kill is
  reachable.
- Follow `notes/pod3-oncard-backup-physical-runbook-20260726.md`: use the
  proven smaller rear factory-reset/recovery button for 10 seconds. The
  historical 25–70-minute expectation and 120-minute intervention threshold
  in that runbook apply only to the completed 15.6 GB backup and must not be
  reused for Stage A. For Stage A, follow
  `notes/pod3-emmc-hardware-capture-physical-runbook-20260727.md`: expect
  roughly 30–90 seconds, treat a poweroff inside two minutes as plausible
  success-path timing, and report a run still active at 10 minutes.

## Backup-Only Recovery Boot — first attempt closed

The 2026-07-26 first attempt is complete and must not be repeated unchanged.
The historical procedure below is retained as an audit record:

1. Insert the prepared recovery clone, never the original.
2. Attach the verified `POD3BACKUP` drive.
3. Hold the smaller rear button next to the power connector, apply power while
   holding it, continue holding for 10 seconds, and then release. Twenty
   seconds is the absolute maximum; release immediately if the board powers
   down while it is held. Partition A
   has already been modified so the destructive factory-reset service is
   masked.
4. Let `pod3-recovery-backup.service` image eMMC read-only, integrity-check both
   compressed artifacts, persist its status and log, sync and unmount the
   external drive, and request a clean poweroff.

Do not substitute a board switch labeled `BOOT`, `RST`, or `SD` by appearance.
Do not infer a missed boot or safe shutdown from USB-drive silence alone.

The rear-button U-Boot branch called `saveenv`. The exact recovery-SD range at
offset `0x400000` changed and decoded to `mmcdev/mmcblk=1`; this proves
`saveenv` wrote the clone in the first physical attempt. Remove the clone
before any later normal Pod boot, and do not describe the entire recovery
event as write-free—only the controlled Linux-side eMMC path.

LEDs and drive activity are useful observations, not proof of success.
Embedded poweroff may halt Linux without removing every power rail.

The Linux backup payload has no media-write path to eMMC and applies a
temporary kernel read-only lock before imaging. The recovery fstab must first
be changed to prevent its old automatic eMMC-cage fsck/mount. The lock begins
only after U-Boot and Linux start; the image is therefore the earliest
controlled post-recovery-boot image.

## Laptop-Side Verification

After the Pod has halted under the reviewed procedure, return the modified
clone to the laptop, re-identify it, kernel-lock it read-only, and mount p4
`ro,noload` at `/mnt/podStage`. Require exactly one new run directory, then:

```bash
find /mnt/podStage/eight-pod3-backup -maxdepth 2 -type f -print
cd /mnt/podStage/eight-pod3-backup/<timestamp-and-random-suffix>
test -f STATUS_SUCCESS
test ! -e STATUS_IN_PROGRESS
test ! -e STATUS_FAILED
sed -n '1,260p' run.log
cat device-selection.txt
cat emmc-kernel-readonly.txt
cat capacity-precheck.txt
sha256sum -c *.sha256
gzip -t emmc-stock-*.img.gz
gzip -t emmc-cage-*.tar.gz
ls -lh emmc-stock-*.img.gz emmc-cage-*.tar.gz
```

Before copying this directory to `POD3BACKUP`, compare its actual `du -sb`
size with `df -B1 --output=avail /mnt/pod3backup` and require at least 1 GiB
additional margin. Phase 1 is expected to leave only about 13.4 GB free, so
keep a second external volume available rather than assuming the compressed
backup fits.

Review `proc-cmdline.txt`, `soc-machine.txt`, `dmesg.txt`,
`fw_printenv-recovery-config.txt`, and the raw eMMC image before choosing an
access path. The recovery-config `fw_printenv` output may describe the SD
environment; do not assume it is the eMMC environment without checking its
configured device and raw-image evidence.

Reinsert the clone read-only and hash 4 KiB at byte offset `0x400000`; compare
it with pre-boot SHA-256
`080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a`.
Partition A begins at `0x800000`, so ordinary writable-root filesystem changes
cannot alter this range. The clone as a whole will not remain byte-identical,
because partition A is the writable recovery root and may undergo expected
fsck/journal and runtime changes.

Do not run `mount -o rw`, `dd of=`, `mkfs`, `fdisk`, `parted`, `fw_setenv`, or
service masking against eMMC until backup hashes and logs have been reviewed.
