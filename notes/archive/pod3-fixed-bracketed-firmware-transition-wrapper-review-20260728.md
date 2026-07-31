# Pod 3 Fixed Bracketed Firmware-Transition Wrapper Review — 2026-07-28

> Historical packet: Claude passed the exact `aa19135` sources documented
> here. The current wrapper contains a later narrow RX-bracket
> reconciliation delta and therefore no longer has the hashes below. Do not
> execute either version from this packet. Review
> `notes/claude-review-aa19135-transition-wrapper-disposition-20260728.md`
> and
> `notes/pod3-transition-wrapper-rx-bracket-delta-review-20260728.md`.

## Disposition Requested

Focused offline source review. No SSH, Pod contact, UART/I2C operation,
firmware transition, reset, prime, pump, target, TEC, or other live action is
authorized by this packet.

## Why A Separate Wrapper

The accepted Ping result proved the fixed host wrapper's argv, agent,
evidence, bracket, and no-retry controls under a real transmitting use.
Returning to the older ad-hoc SSH path for Jump would reintroduce the class
that produced BL-0's stray remote command.

The completed Ping wrapper is preserved byte-for-byte. It is not broadened
with a selectable action and no second Ping is chained into Jump. A separate
fixed-capability executable inherits the proven machinery through an exact
hash-pinned import and exposes only one transition token.

## Exact New Sources

```text
e2a53b765e75e80dd621cda850d662fae19097be82eb4fc0057ebb4a5f65142a  scripts/run_pod3_bracketed_firmware_transition_once.py
1455bd6e6b1d86c8ce4775ed50eb700b84b3c7974b6a62cf29f584d477cd6d3c  tests/test_run_pod3_bracketed_firmware_transition_once.py
```

The inherited wrapper is pinned before import:

```text
7341523856f265d3b243092d94bf830c7e7f04644c31d119089cacefee997daf  scripts/run_pod3_bracketed_bootloader_ping_once.py
```

The exact already-reviewed transition sources remain:

```text
54c386bdfd3e98562cac25a0f590a2cd3f99ae12edfa3a163b1e99f49ad1ffc8  scripts/jump_pod3_frozen_to_firmware_once.py
97a2844c4252856c94aa507231810a125d7583f1dfdb087875dec34bbdfc713a  scripts/check_pod3_frozen_firmware_transition.py
1026f8d8666a0650d9a5563647ba934db69db99509837137f37cc41f051d5285  tests/test_jump_pod3_frozen_to_firmware_once.py
b6a5678e8ae4fc2c455a64ecbe05e02171e61f7698dd66c3c009b914e90de34d  tests/test_check_pod3_frozen_firmware_transition.py
```

The four transition files are rehashed in preflight. The root-executed Jump
helper is rehashed again at use, and the load-bearing local checker is
rehashed immediately before execution.

## Inherited Boundary

The new executable verifies the old wrapper hash before importing it. A
modified base therefore cannot execute import-time code.

It then inherits the exact independently passed:

- fixed SSH destination and port;
- `-F /dev/null`, strict host-key file/hash, no proxy/jump/local command,
  forwarding, certificate, or connection sharing;
- `IdentitiesOnly=yes` and external `.pub` selection;
- `ssh-add -T` time-limited-agent signature gate;
- fixed remote-command allowlist and destination-position/cardinality
  assertions;
- per-invocation argv, stdin hash, stdout, stderr, result, and exit evidence;
- mode-`0600`, exclusive evidence writes inside a mode-`0700` volatile
  directory;
- clean `HEAD == origin/main` and full-manifest preflight;
- fixed root-slot, mask, machine configuration, hardware-owner, PCAL, and
  Frozen-UART validations; and
- post-operation evidence finalization and hashing.

The transition wrapper itself contains no SSH subprocess, frame bytes, CRC
function, frame builder, `os.write`, helper-path argument, retry loop, or
Ping helper. Its only root-transmitted novel stdin is the exact hash-pinned
Jump helper.

## Current-Checkpoint Binding

This wrapper is intentionally disposable and checkpoint-specific. Before
authorization is consumed, it requires:

```text
boot_id=f88f4d62-8431-4563-bb1e-44d830a4baf6
Frozen UART tx=33
Frozen UART rx=14486
PCAL=fd 7f fd 77
```

The boot ID and counters are the accepted post-Ping values. A Linux reboot
or any intervening Frozen UART traffic stops before the transition marker
and before the Jump helper is transmitted. The accepted Ping proved
bootloader mode at exactly those counters; BL-0 established that this
communications-enabled bootloader emits no unsolicited bytes.

This is continuity evidence, not a generic mode detector. A separately
authorized I2C reset/release could theoretically return PCAL to the same
state without changing Linux boot ID; the physical procedure therefore
still forbids any intervening reset or power action. No such action is
currently authorized.

## Fixed Sequence

The executable accepts only:

```text
--execute-one-reviewed-firmware-transition
```

The sequence is:

```text
local repository/manifest/host-key/agent/media preflight
01 strict remote preflight
02 read-only pre-snapshot; require exact accepted boot ID
03 C-0 read plus local checker
04 Frozen UART counter; require exact accepted post-Ping counters
write TRANSITION_INVOCATION_STARTED; consume authorization
05 stream exactly one hash-pinned Jump helper
06 Frozen UART counter
07 C-0 read plus local checker
08 read-only post-snapshot
05 local transition checker
finalize and stop
```

There are exactly eight fixed remote invocations and three local checker
invocations. `05-transition` occurs once. No retry or follow-on command
exists. The four post-transition operations are attempted once even when the
remote helper returns nonzero.

## Success Is Deliberately Strict

Wrapper success requires all of:

- helper exit zero;
- checker exit zero;
- one complete five-byte write in one call;
- exact `tx:+5`;
- RX delta exactly equal to captured raw bytes;
- termios restored;
- no unexpected owner;
- one accepted `0x90` Jump response;
- one `BL: Jumping to FW` diagnostic;
- exactly one expected firmware-version and one expected build observation;
- zero unexpected version observations;
- protocol outcome `positive-expected-application-startup`;
- PCAL unchanged;
- boot ID unchanged and uptime advanced; and
- both snapshots passing the inherited root/mask/owner gates.

The checker may report a final partial frame because the application stream
continues beyond the ten-second capture. That already-reviewed boundary is
not weakened here.

## Failure Semantics

A failed wrapper status after `05-transition` does not mean no state change.
The application may already be running even if Wi-Fi, SSH, the agent,
evidence output, a post-bracket, or the checker subsequently fails.
Authorization remains consumed and no retry occurs.

This is why the live procedure still requires:

- running the four-hour `ssh-add -t 4h ...` command immediately before the
  attended gate;
- stable local Wi-Fi;
- hydraulics connected, reservoir filled, and the owner present;
- a wall-power tripwire near `20 W`;
- immediate smart-plug cutoff on power threshold, pump/water motion, leak,
  heat, smoke, smell, dry-pump behavior, or other physical hazard; and
- a five-minute post-transition physical watch rather than treating wrapper
  exit as physical completion.

The expected non-hazardous change is the low bottom fan starting after the
capture window. The blue indicator is recorded before/after as a non-gating
hypothesis test only.

## Tests

All 13 focused transition-wrapper tests pass. They cover:

- every exact source pin and pre-import base verification;
- rejection of a drifted base before its code can execute;
- allowlisted, use-time-rehashed transition source reads;
- absence of Ping, frame-building, and direct transport paths;
- exact boot/counter checkpoint pins;
- one fixed success sequence;
- authorization marker ordering;
- no retry and mandatory post-bracket on a returned nonzero transition;
- pre-authorization stop on counter or boot-ID drift;
- rejection of partial/ambiguous transmit metadata;
- rejection of weaker protocol outcomes; and
- exact execution-token rejection.

The complete Python suite passes: 208 tests, zero failures. All 218 entries
in the refreshed `MANIFEST.sha256` verify.

## Review Questions

1. Is preserving the Ping wrapper and creating a separate hash-pinned
   transition wrapper narrower than adding action selection to the proven
   executable?
2. Does verifying the base hash before import prevent modified inherited
   code from running?
3. Do exact boot ID, UART counters, PCAL, snapshot, and owner gates
   sufficiently bind this one use to the accepted post-Ping checkpoint
   without another Ping?
4. Can any caller input select a helper, frame, target, device, command,
   retry, or follow-on action?
5. Are root-executed and load-bearing local sources rehashed at the correct
   points?
6. Does the fixed sequence guarantee one transition attempt, preserve
   post-bracket attempts, and consume authorization before transmission?
7. Is success strict enough to require the already-observed expected
   application build rather than merely accepting a Jump response?
8. Are failure-after-transmission semantics and the agent/network residuals
   described honestly?
9. Does anything else block source approval before later evidence custody,
   fresh physical reporting, and separate live authorization?

Nothing in this packet authorizes execution.
