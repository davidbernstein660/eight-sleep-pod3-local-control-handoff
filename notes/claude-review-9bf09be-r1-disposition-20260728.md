# Claude Review — `9bf09be` R-1 Result — 2026-07-28

## Disposition

**PASS — R-1 IS COMPLETE AND CORRECT.**

Claude independently parsed the protected raw evidence and verified:

```text
fc 7f fc 77
fc 7f fd 77
fd 7f fd 77
```

This is the reviewed direction-before-latch release order. P0_0 returned to
input/high-impedance before its latch was parked high, so reset was never
actively driven high.

The checker independently established:

```text
R1_ONLY_P0_0_CHANGED=yes
R1_PORT1_UNCHANGED=yes
R1_RESET_RELEASED=yes
R1_COMM_ENABLED=yes
```

The post-run Frozen counter remained exactly `tx:28 rx:14479`, byte-identical
to R0-W. Linux boot ID was unchanged, `frank.service` remained masked, and
Sensor `ttymxc0` remained `tx:0 rx:0`. No Ping, firmware transition, or
Sensor access occurred.

## Fail-Closed Host-Key Preflight

The initial exit `255` is accepted as a security control working:

- strict host-key checking found no default live-session known-host entry;
- OpenSSH stopped before authentication or Pod contact;
- no helper, Python, I2C, or UART action occurred; and
- the later preflight used the protected pinned Gate-F known-host file and
  exited `0`.

The failed local preflight did not consume R-1 authorization.

## Blue LED Finding

At final PCAL state `fd 7f fd 77`, Configuration Port 1 remains `0x77`.
P1_6—the vendor-mapped blue debug LED line—is input/high-impedance, and the
complete Port-1 state is byte-identical to the prior application-running
state. Therefore the PCAL expander does not explain why blue appeared after
R-1.

Observed state comparison:

| State | Frozen | PCAL | Visible control LEDs |
|---|---|---|---|
| before R-0 | application | `fd 7f fd 77` | one green |
| R-0 hold | halted | `fc 7f fc 77` | one green |
| R-1 release | bootloader | `fd 7f fd 77` | green plus blue |

The bounded hypothesis is that blue is MCU-driven and indicates bootloader
mode rather than merely MCU power. It remains non-gating because the LED
circuit is not fully decoded.

The next firmware transition has a free falsifiable prediction:

```text
bootloader -> application should extinguish the blue LED
```

Record the LED before and after the transition. Agreement would strengthen
the mode-indicator interpretation; disagreement would reject it without
affecting protocol acceptance.

## Passive Bootloader Observation

The review suggested a passive capture before Ping. The complete historical
record adds an important qualification:

- C-1 established communications-enabled state `fd 7f fd 77`;
- C-2 then listened receive-only for `60.033` seconds and captured zero
  bytes; and
- C-3 subsequently bracketed the PCAL state and received a valid bootloader
  Pong.

C-2 did not reread the volatile PCAL state during its own window, so it is
strong evidence of bootloader silence rather than a conclusive
current-R-1-state proof. A new current-state passive observation is not a
safety prerequisite for Ping, but it can close that narrow evidence gap at
very low risk.

The selected conservative sequence is:

```text
R-1 result PASS
-> R-1 evidence custody (complete)
-> separately authorized bracketed receive-only bootloader observation
-> separately authorized Ping
-> separately authorized firmware transition
```

The observation must reuse existing hash-pinned read-only sources, prove
PCAL `fd 7f fd 77` before and after, reconcile UART counters, transmit
nothing, and stop. It must not carry authorization into Ping.

## Boundary

The idle stop-control ladder is now proven:

```text
S-0 thermal disable
-> R-0 reset hold
-> R-1 reset release
```

No result here generalizes the fan’s reset behavior to a loaded pump or TEC
bridge. Loaded-stop commissioning remains separate.

This review authorizes no evidence copy, I2C/UART open, passive capture,
Ping, firmware transition, power change, prime, pump, target, TEC, service
start, or Home Assistant control.

The separately authorized R-1 custody copy subsequently passed; see
`notes/pod3-r1-second-copy-result-20260728.md`. That closure does not alter
this review's live-action boundary.
