# Pod 3 D-1 Bounded Prime Offline Review Packet

Date: 2026-07-30 UTC

## Status And Authority

```text
status: historical pre-reset packet; superseded by the 120-second
        reset-fallback candidate; do not execute
Pod power/contact authority: none
SSH/UART/I2C authority: none
prime authority: none
commit/push/merge authority: none
Home Assistant authority: none
```

This packet imports and hardens the previously retained bounded-prime source
and composes the already-proven cold-start helpers into one fixed D-1
operator action. It does not authorize execution. The Pod remains powered
off. `START_HERE.md` is the current source of truth.

The identity-parser correction described below remains valid. The later
reset-capable candidate is documented separately in
`notes/pod3-prime-reset-fallback-offline-review-20260730.md`; this historical
packet neither reviews nor authorizes it.

The first live-preflight attempts stopped before prime authority. One
snapshot proved p3 mount count zero, all critical units masked, and no
unexpected UART owner, but observed the boot-local p3 block-device `RO` flag
as `0`. The correction below keeps the unmounted condition load-bearing and
records `RO` as evidence without gating an unrelated UART-only operation.

A later retry passed the corrected privacy gate and the exact
PCAL/P0_1/Ping/Jump sequence, then stopped before staging, authorization, or
prime. The exact-identity audit had compared the complete diagnostic payload
directly to ASCII even though real Frozen diagnostics use the reviewed
`0x07 | text-length | text` envelope. Captured CRC-valid payloads were:

```text
07 21 46 57 3a 20 46 69 72 6d 77 61 72 65 20 69 6e 69 74 69 61 6c 69 7a 65 64 20 76 31 2e 34 2e 31 32 32
07 0c 46 57 3a 20 64 35 62 34 31 64 65 2a
```

The contained correction validates the diagnostic envelope first, compares
only its text field, preserves exact uniqueness/conflict checks, and rejects
a malformed internal text length. Host tests replay the two captured live
diagnostic payloads inside newly generated CRC-valid frames; the original raw
capture is not retained in this repository. No prime frame was sent.

## Why This Packet Exists

The physical goal is narrow: complete hydraulic circulation and stop cleanly
before any TEC/setpoint test. The prior ten-minute attempt was stopped by
smart-plug power after the helper sent one start, lost application framing,
and sent zero cancel frames. Its cancellation call was reached, but the
write was gated on recovering healthy UART/application evidence. That
precondition failed. This was a software fail-safe defect; the fact that the
source-frozen deadline had not expired is not mitigating because the helper
had already exited with no software stop armed.

The owner now considers the apparent one-side circulation observation likely
to have been a supply/return interpretation while the cover was empty.
Refill/flush still ends with return-flow, reservoir, leak, and confirmed-stop
inspection. No temperature actuation follows the hydraulic operation.

## Retained-Source Provenance

The retained twenty-second helper is:

```text
/tmp/pod3-frank-bridge-core.BwplfX/scripts/prime_pod3_frozen_bounded_once.py
SHA-256 4651b209f6a2e1823d502d8797509e75f8a1d39aebff5f96ce4b075df30dfd98
```

The retained corrected ten-minute helper is:

```text
/tmp/pod3-prime-600s-corrected.w0zmOv/scripts/prime_pod3_frozen_bounded_once.py
SHA-256 3e38f781b914406f3f196cf196ece7f89c6d7130087ba196d82c0ffadf228dc4
```

Those two retained helper files differ only in the source-frozen interval:

```text
PRIME_INTERVAL_SECONDS = 20.0
PRIME_INTERVAL_SECONDS = 600.0
```

The complete retained ten-minute source set was imported byte-for-byte
before hardening:

```text
6c1d1dd8ab3f6dd327b0917b2ad3de9e619fc5eb6baebae1bb7664e965e702d6  scripts/check_pod3_frozen_bounded_prime.py
e433b590d1890b1678d0abaed6aed4015d871c69fab2bf2b53fb091ae18df6ce  scripts/check_pod3_frozen_prime_failure.py
9118769cb16cc8094702e472958d4b445d7a0d73285a52301aeda4af82c4513b  scripts/pod3_frozen_uart_read_guard.py
3e38f781b914406f3f196cf196ece7f89c6d7130087ba196d82c0ffadf228dc4  scripts/prime_pod3_frozen_bounded_once.py
ab0cb534785773283812fc777ee97f1cdadc7ef5de4163ac71e8e229b729f2ca  tests/test_prime_pod3_frozen_bounded_once.py
```

The session record associates the retained source-frozen helpers with the
attended prime work described above. That association is not represented as
a cryptographic live-run evidence tree: no such tree was durably committed.
This packet makes no stronger provenance claim.
The `/tmp` paths are historical lineage references and may disappear after a
reboot. They are not execution dependencies: the repository working-tree
copies are the current review candidates and are pinned by the manifest.

The current artifact hash authority is `MANIFEST.sha256`. This packet does
not duplicate hashes for the evolving wrapper and tests; doing so previously
left a stale record after the fail-closed interlock was added. Validate the
entire current working-tree packet with `sha256sum --check MANIFEST.sha256`.

## Unchanged Actuation Literals

No frame, CRC, opcode, duration argument, side selector, or frame builder was
added.

```text
prime start:
  7e 01 52 b6 2b
  SHA-256 8e3dddd9ef1b43cb78007ebe1f9da7f23a07dffbe53a02966b7fa166184e4019

prime cancel:
  7e 02 52 01 fc 3c
  SHA-256 ea92e18ded726c0ff065ef825b51a2dd67b81e8112046c59e55de586212e50c7
```

The prime helper still has exactly two UART write sites: one literal start
and one literal cancel. The shared UART guard has none.

## Contained Hardening Delta

### 1. Operator-visible pre-start handoff

Immediately before the start write, the helper now:

1. arms the cancellation obligation;
2. emits the fixed authorized duration;
3. emits the monotonic deadline;
4. emits the expected UTC cancel time derived from that deadline;
5. emits both exact frame hashes;
6. states that cancellation is armed;
7. tells the owner to start an independent 600-second stopwatch; and
8. tells the owner to watch the reservoir continuously, remove Pod power
   immediately if the level approaches the pump inlet, and top up before any
   further prime; and
9. flushes the record and waits for one exact deadline-bound laptop ACK.

The laptop reads stderr incrementally, writes the complete record to both
the evidence file and the owner's terminal under a fixed local deadline,
then returns:

```text
P0B_OPERATOR_VISIBLE_ACK=<the exact offered monotonic deadline>
```

The helper records receipt, then rechecks signal state, exclusive ownership,
application mode, inactive prime state, and UART writability. Frames received
during the handoff remain pre-start evidence; they cannot satisfy a later
cancel gate. Only then is the final start boundary set and the literal start
write entered. A display, flush, ACK, revalidation, or signal failure
produces zero start writes and zero cancel writes.

The success checker requires the complete validated pre-start block. The
failure checker distinguishes a complete offered-but-unacknowledged block
from a causally acknowledged block. It requires the latter whenever the
start call was entered. A partial or altered block fails.
The production open path always supplies the real handoff emitter, and a
static test binds that call.

### 2. One fixed cold-start-to-prime wrapper

`scripts/run_pod3_frozen_d1_bounded_prime_once.py` accepts only:

```text
--execute-one-reviewed-d1-bounded-prime
```

It performs, sequentially and without retry:

1. local owner-key/known-host/repository/manifest preflight;
2. strict root-capability check over the pinned owner SSH path;
3. read-only Linux/privacy snapshot;
4. exact cold PCAL read `ff 7f ff 77`;
5. the existing one-shot P0_1-only communications enable;
6. exact enabled PCAL read `fd 7f fd 77`;
7. Frozen UART counter capture;
8. one exact bootloader Ping and expected bootloader Pong;
9. one literal Jump-to-Firmware;
10. exactly one complete application `1.4.122` / `d5b41de*` identity and
    zero conflicting version/build observations;
11. fixed `/run` source staging;
12. a fresh post-Jump privacy/ownership snapshot and unchanged boot ID;
13. the one source-frozen 600-second prime/cancel helper;
14. exact success-checker proof of start acknowledgement, active status,
    cancel acknowledgement, and later inactive status;
15. exact final PCAL read, UART counter, and privacy snapshot; and
16. stop.

The wrapper rechecks immediately before process launch that the complete
660-second prime-process budget plus a fixed twelve-second teardown reserve
remain inside its 900-second global bound.

### 3. Ephemeral source delivery

The prime helper requires its sibling read-only UART guard. A first,
non-actuating SSH process writes the exact guard, helper, and fixed supervisor
to the exact fresh root-owned mode-0700 directory
`/run/pod3-d1-prime-reviewed`. Each file is mode 0600, hash-checked before
delivery, and reread after delivery. An existing path makes staging fail
closed.

A second fixed SSH command executes only the staged supervisor. This keeps
SSH stdin available for the causal operator ACK instead of consuming it as
Python source. Before loading the helper, the supervisor rechecks the exact
three-file inventory, ownership, modes, and guard/helper hashes. It invokes
the helper with no arguments and removes the three exact files and directory
on normal Python unwind.

This is tmpfs staging, not a persistent Pod change. `/persistent`/p3 must
remain unmounted. Its volatile kernel read-only flag is recorded but is not
established or treated as a D-1 gate. No source is installed, no service is
changed, and no vendor binary is unmasked.

Cleanup is not claimed across Pod power loss, kernel death, or an unkillable
SSH process. Any such residue is tmpfs-only. A later run refuses the existing
fixed directory rather than deleting or trusting it; cleanup would require a
separately reviewed action or a Pod reboot.

### 4. Live timing tee

The prime subprocess's stderr is read with `select` plus `os.read`, not a
buffered 4096-byte read or background thread. Each chunk is written to the
evidence tree and to the owner's terminal with a fixed two-second local
write bound. Only the complete, exact offer releases the ACK. The stdout raw
stream remains binary evidence and is not mixed with operator text.

The helper's internal bounded cancel remains primary. The wrapper adds a
660-second gross process ceiling and a 900-second whole-sequence ceiling.
If prime was attempted but any part of complete D-1 acceptance is not
accepted—including exact stopped evidence or the final PCAL/UART/privacy
bracket—final status says `physical_stop_required=yes` and the terminal
immediately emits `D1_ACTION=REMOVE_POD_POWER_NOW`. It never claims success
based only on a cancel write return.

## Privacy And Capability Boundary

Before D-1, again after Jump immediately before prime authorization, and
after D-1, the fixed snapshot requires:

- root on the accepted normal slot;
- exact machine identity;
- critical vendor cloud/update/thermal services masked;
- Frank and Capybara processes absent;
- p3 unmounted, with its boot-local kernel `RO` value recorded as `0` or `1`;
- no Frozen, I2C, or Sensor UART owner;
- no Sensor UART open; and
- no boot change across the sequence.

PCAL acceptance proves port 1 is unchanged while only P0_1 changes. The
sequence never touches Sensor P1_1. There is no service start/unmask, mount,
block-read-write, firmware image, update command, temperature target,
automatic power control, or Home Assistant operation.

## Failure Semantics

- Any mismatch before prime means zero prime starts.
- Timing-record output failure means zero prime starts.
- Missing, wrong, late, or unrecorded operator ACK means zero prime starts.
- A signal or state change during the timing handoff is rechecked before
  start and means zero prime starts.
- Start is never retried.
- Cancel is never retried.
- A handled signal shortens the prime interval and enters cancellation.
- Cancellation requires fresh post-start application evidence.
- Exclusive UART ownership is checked again after the cancellation path's
  final drain/parse and immediately before the cancel write; ownership loss
  withholds the ambiguous write and requires physical power removal.
- Loss of known application mode withholds ambiguous UART transmission and
  requires physical power removal.
- Exact later inactive state is required for success.
- Any post-start wrapper/checker/final-bracket ambiguity requires the
  smart-plug stop, even if the helper already proved prime inactive.
- No automatic restart exists.

## Physical Acceptance Still Required

An eventual separately authorized D-1 run remains fully attended. Before it,
the owner must freshly confirm reservoir level, dry fittings, towels,
smart-plug reachability, wattage monitoring, and an independent stopwatch.
Throughout the run, continuously watch the reservoir. Remove Pod power
immediately if its level approaches the pump inlet, and top up before any
further prime.

After it, record:

- leaks;
- reservoir change;
- pump sound;
- peak/settled wattage;
- clear circulation evidence for both sides; and
- exact stop behavior.

If both-side circulation is not positively resolved, stop. Do not proceed to
D-2 temperature actuation.

## Current Validation

```text
Python compilation: PASS
prime helper/checker tests: 49 passed
D-1 wrapper tests: 16 passed
combined D-1 focused tests: 65 passed
complete Python repository suite: 444 passed
MANIFEST.sha256: 271 entries, 0 mismatches
git diff --check: PASS
```

## Reviewer Questions

1. Can the pre-start timing record fail, remain buffered, or lack a causal
   laptop ACK while the start write still occurs?
2. Can any cold-start mismatch reach prime?
3. Do the exact PCAL transitions prove only P0_1 changed and Sensor remained
   untouched?
4. Can Ping/Jump/exact non-conflicting application identity be bypassed or
   overlap another UART owner?
5. Is every process and whole-run wait bounded without shortening the
   helper's internal cancel interval?
6. Can a failed/ambiguous prime be classified as stopped without the exact
   later inactive evidence?
7. Can staging persist across a normal Python unwind, silently reuse residue,
   or touch p3?
8. Is any frame, firmware-update, target, Sensor, service-unmask, mount,
   power-control, MQTT, or HA capability introduced?
9. Are the retained-source lineage and limits stated accurately?

## Disposition Standard

Block only for a concrete path that can:

- start prime before every fixed precondition and timing handoff passes;
- bypass or lose the sole mandatory cancel attempt;
- falsely accept stopped state;
- exceed a stated bound without demanding physical stop;
- touch Sensor, p3, vendor services, firmware update, temperature targets,
  or another unreviewed capability;
- permit overlapping hardware ownership; or
- execute source not bound to the reviewed hashes.

Coverage or wording improvements that do not create one of those paths are
non-blocking, though inexpensive contained improvements should be folded in
before live authorization.
