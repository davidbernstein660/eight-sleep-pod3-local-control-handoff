# Claude Review — `aa19135` Fixed Firmware-Transition Wrapper — 2026-07-28

## Disposition

**PASS — NO BLOCKING CORRECTION.**

Claude ran and mechanically inspected the checkpoint-bound transition
wrapper rather than reviewing it only for plausibility. This review
authorized no execution token, SSH, Pod contact, UART/I2C operation,
firmware transition, reset, prime, pump, target, TEC, or other live action.

## Independently Verified

At reviewed commit `aa19135`:

- `BASE_WRAPPER_SHA256` matched the actual Ping wrapper;
- that base hash was checked before `exec_module`, so drifted inherited code
  could not run during import;
- all four transition helper/checker/test pins matched the exact previously
  reviewed sources;
- the expected boot ID and `tx:33 rx:14486` checkpoint matched the accepted
  post-Ping evidence;
- all 208 Python tests passed; and
- all 218 manifest entries verified.

Claude enumerated every inherited `base.*` reference and confirmed the Ping
wrapper's `execute_once` is unreachable. The transition wrapper defines and
invokes its own sequence. The base wrapper's source allowlist cannot read the
Jump helper; the transition wrapper uses a separate fixed allowlist and
rehashes the Jump helper at use time. Neither pin set mutates the other.

The execution tokens are distinct and mutually rejected:

```text
--execute-one-reviewed-bootloader-ping
--execute-one-reviewed-firmware-transition
```

The 30-second host timeout has adequate headroom over the Jump helper's
fixed ten-second response window. The sequence contains one fixed
`05-transition` slot, with exact `tx:+5`, and no retry or follow-on action.

## RX-Bracket Judgment

The reviewed wrapper originally required:

```text
kernel RX delta == helper-captured response bytes
```

That equality held in T-1c and in every other completed UART evidence
bracket. Claude nevertheless identified a real host-evidence race: the
kernel-counter bracket extends beyond the helper's open-to-close capture.
After a successful transition the application emits a dense continuing
stream, so one or more bytes can be counted after helper close and before
the host reads the post-counter. Exact equality could therefore reject an
otherwise successful transition after the authorization had been consumed.

This is not evidence of device or protocol instability. It is a potential
false-negative in the commissioning wrapper. The selected correction is a
separate focused delta:

- `RX delta < captured bytes`: contradictory, fail;
- `RX delta == captured bytes`: exact reconciliation, pass;
- `RX delta > captured bytes`: pass only after every existing protocol and
  state gate, and record the exact bracket excess.

See
`notes/pod3-transition-wrapper-rx-bracket-delta-review-20260728.md`.

## Deliberate Single-Use Boundary

The boot ID and UART counter pins intentionally make this wrapper disposable
and checkpoint-specific. A reboot or intervening UART traffic invalidates
it before authorization is consumed. Nobody should later loosen or
dynamically update these constants merely to make a failed preflight pass;
a new evidenced checkpoint requires a source change and review.

PCAL, boot ID, and UART counters cannot prove that no complete R-0/R-1 cycle
occurred because reset and release return PCAL to the same state without
touching the Linux boot or UART counters. The procedure therefore forbids
intervening reset actions. This is an explicitly procedural residual, not a
claim the wrapper can measure.

## Failure Semantics

A failed status after `05-transition` never means the state transition did
not occur. Authorization remains consumed, post-bracket operations are
attempted once, and no retry exists. This remained correct in the reviewed
source.

Nothing in this PASS authorizes firmware transition or any other live
action.
