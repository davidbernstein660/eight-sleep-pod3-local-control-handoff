# Claude Review Of `22acf55` / Gate F — 2026-07-27

## Disposition

**PASS. No blocking correction.**

The owner relayed an independent review of commit `22acf55`, the live Gate F
evidence, and the local-control commissioning plan. The review did not
authorize a UART open, service change, MCU command, thermal actuation, or Pod
write.

## Accepted Gate F Evidence

The reviewer accepted that the result note properly distinguishes observed
state from proof of impossibility. In particular:

- the approximately 5 W wall-meter reading is physical evidence consistent
  with no meaningful TEC load, independent of systemd's service view;
- Frank/DAC/Capybara/Defibrillator were observed absent rather than claimed
  impossible;
- neither subsystem UART had an open file descriptor;
- the permanent network identity and external Firewalla controls held; and
- owner access, privilege, local time, p3 suppression, and the complete mask
  set passed.

The physical evidence is layered: low wall power, no pump/water movement, no
unexpected heat, no abnormal sound, and no software or UART owner capable of
commanding the thermal stack.

## Environment Stability Clarification

After the review, Codex reread the modified carrier's raw 4 KiB environment
from live Linux without writing it:

```text
offset:  0x400000
size:    4096 bytes
SHA256:  080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a
```

This is byte-identical to the reviewed pre-boot normal-carrier image. It
proves no net environment-content change across Gate F. It does not prove
that no same-byte physical rewrite occurred.

The decoded post-boot values remain `bootcount=0` and
`upgrade_available=0`. Do not infer solely from this that every
`CONFIG_BOOTCOUNT_LIMIT` build must increment and persist `bootcount`: U-Boot
bootcount backends can condition persistence on update state. The operational
conclusion is narrower and sufficient—the carrier contents remained stable
through the accepted ordinary boot. The rear-button branch still calls
`saveenv` and can restore SD selection.

## LED And Fan Loose Ends

The comparison pair is now:

- recovery execution: mixed blue/green transitions followed by all
  control-board LEDs dark; and
- hardened normal slot-A idle: all four observed control-board LEDs on.

This is useful comparative evidence but does not yet assign each designator a
function.

The owner heard no fan. An earlier J10 capture taken while stock Frank was
running/polling reported a bottom-fan diagnostic near 312 rpm. These are not
necessarily inconsistent: a small fan at that speed may be inaudible. Gate F
did not sample live Frozen telemetry, so it must not claim that the bottom fan
was either stopped or running.

## Controller Decision

The review favored the custom, capability-minimized UART direction over
unmasking stock Frank:

- Frank is a large closed binary with automatic Frozen/Sensor update paths,
  bundled payloads, and no observed command-line no-flash option.
- A custom component can omit generic opcodes, firmware paths, and actuation
  capability by construction.

The selected sequence is:

1. **B-0:** fixed-port passive listener with no UART transmit capability;
2. inspect whether Frozen emits useful autonomous diagnostics while Frank is
   masked; and
3. only if passive data is insufficient, design **B-1**, a separately
   reviewed allowlist of exact, independently established query frames.

The historical J10 capture mixed response frames with human-readable `FW:`
diagnostics while Frank was polling. It does not prove which bytes are
autonomous. B-0 resolves that question without sending a protocol byte.

## Pre-Open Modem-Control Check

The reviewer correctly noted that a nominally read-only serial open can affect
RTS/DTR on UARTs whose modem-control pins are wired to MCU reset or boot
selection. Codex checked this prerequisite without opening either target
UART.

The captured active DTS maps:

```text
serial0 / ttymxc0 / Sensor -> serial@30860000 -> uart1grp
serial2 / ttymxc2 / Frozen -> serial@30880000 -> uart3grp
```

Both target serial nodes:

- are `status = "okay"`;
- have a two-entry pinctrl group;
- lack `uart-has-rtscts`;
- lack `rts-gpios` and `cts-gpios`;
- lack `dtr-gpios` and `dsr-gpios`; and
- lack `reset-gpios` and `boot0-gpios`.

The live `/sys/firmware/devicetree/base` nodes independently report those same
absences. The only active serial node carrying `uart-has-rtscts` in the
captured DTS is `serial@30890000`, a different port.

This closes the device-tree-exposed modem/reset/boot-control concern for the
two target ports. It does not authorize opening either port.

## Boundary

Before B-0 can run live, its exact source and procedure must prove:

- fixed `/dev/ttymxc2` identity for the first Frozen-only capture;
- `O_RDONLY | O_NOCTTY` on the UART file descriptor;
- no `O_WRONLY`, `O_RDWR`, UART `write`, break, modem-set, generic ioctl, or
  opcode path;
- only the minimum fixed termios read configuration;
- exact before/after termios capture and restoration on normal exit and
  handled signals;
- a bounded timeout and byte limit;
- pre/post proof that no other process owns the UART;
- protected laptop-side capture custody with no Pod-side data file; and
- no decoding assumption until raw bytes and hashes are preserved.

Live B-0 remains Tier 2 and needs an independent source/procedure review plus
explicit owner authorization.
