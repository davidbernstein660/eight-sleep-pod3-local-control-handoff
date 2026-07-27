# Post-B-0 Link And UART-Counter Findings — 2026-07-27

## Disposition

Read-only follow-up inspection produced two useful findings:

1. live Wi-Fi power saving is enabled and the active NetworkManager profile
   leaves the setting at its default; and
2. the Frozen UART reports zero transmitted and zero received characters,
   with no nonzero UART error counter shown.

These findings refine the next design gates. They do not authorize a network
configuration change, another UART open, a UART transmission, or actuation.

No configuration was changed, no subsystem UART was opened, and the Pod's
power or physical state was not changed during this inspection.

## Wi-Fi Evidence

The driver-level query returned:

```text
Power save: on
```

The active NetworkManager profile was located without printing its UUID or
credentials. Its configured Wi-Fi power-save value was:

```text
active_profile_uuid_present=yes
configured_wifi_powersave=default
```

This establishes that:

- the running Wi-Fi interface currently uses power saving; and
- the reviewed owner profile does not explicitly disable it.

It does **not** establish that power saving caused the preceding transient
loss of ARP/SSH reachability. One self-recovering event is insufficient to
assign a cause. Other RF, access-point, driver, or network conditions remain
possible.

## UART Counter Evidence

The read-only `/proc/tty/driver/IMX-uart` inventory returned:

```text
serinfo:1.0 driver revision:
0: uart:IMX mmio:0x30860000 irq:31 tx:0 rx:0 DSR|CD
1: uart:IMX mmio:0x30890000 irq:33 tx:0 rx:0 DSR|CD
2: uart:IMX mmio:0x30880000 irq:32 tx:0 rx:0 DSR|CD
3: uart:IMX mmio:0x30A60000 irq:38 tx:8705 rx:0 RTS|DTR|DSR|CD
```

The already established mapping makes line 2 the Frozen UART:

```text
/dev/ttymxc2 -> serial@30880000 -> Frozen
```

The Frozen line therefore reported:

```text
tx:0 rx:0
```

No framing, parity, break, or overrun field was printed for that line. This
is consistent with a cleanly idle input and corroborates that the accepted
B-0 helper did not transmit. It does not prove electrical continuity or prove
that the MCU-to-SoC receive path can deliver a byte. Linux `serial_core`
prints each error field only when its counter is nonzero, so the omitted
fields establish zero framing, parity, break, and overrun counts at this
snapshot.

The console line's nonzero `tx` count is a useful internal contrast: the
driver inventory is capable of reporting traffic on an active UART.

## B-0 Boundary

B-0 remains complete:

- one accepted 60-second receive-only observation;
- zero received bytes;
- no transmitted bytes;
- no automatic longer passive run.

The post-B-0 counters neither weaken nor broaden that result. They narrow the
interpretation to:

```text
Frozen was cleanly silent as observed, but end-to-end Frozen RX delivery
remains unproven.
```

## B-1 Boundary

This section records the historical pre-B-1 boundary. B-1 later ran once and
is closed. Its result and subsequent mode resolution are:

```text
notes/pod3-b1-single-temperature-query-result-20260727.md
notes/post-b1-frozen-mode-and-uart-analysis-20260727.md
```

At this checkpoint, the next possible UART experiment was constrained to an
exact, independently reviewed allowlist of proven non-actuating query frames.

Opcode `0x40` (`SetTargetTemperature`) is excluded in every payload form.
An `enabled=0` or “disabled” argument does not turn an actuator-family opcode
into an admissible dry-bench query. B-1 must not contain:

- opcode `0x40`;
- pump, TEC, target-temperature, solenoid, fan, or vibration commands;
- firmware or bootloader paths;
- arbitrary opcode or arbitrary payload facilities; or
- a generic serial writer.

A proven non-actuating query and a correctly validated response could later
exercise the currently unproven receive path. A no-response result would
still need careful interpretation; it could reflect query semantics, MCU
state, or the receive path.

## Wi-Fi Reliability Decision

Before a long-running local bridge is commissioned, design a separate,
reviewed change that explicitly disables Wi-Fi power saving in the owner
NetworkManager profile and converges the same policy on both A/B slots.

Do not make an ad hoc live `nmcli` mutation. The persistent change must:

1. preserve the sole intended profile, permanent-MAC identity, IPv4/DNS/IPv6
   privacy settings, ownership, and mode;
2. apply symmetrically to both bootable slots;
3. validate against the installed NetworkManager 1.30 behavior;
4. include rollback;
5. receive independent review and owner authorization; and
6. be followed by an attended reachability soak rather than treating one
   successful SSH connection as proof.

Wi-Fi power saving is a reliability issue, not the thermal safety layer.
Future thermal command leases and watchdogs must be enforced locally on the
Pod. Home Assistant or Wi-Fi loss may cause a bounded safe-off, but must
never permit an old command to persist indefinitely. The smart plug remains
an independent last-resort layer, not the response to every transient link
loss.

## Hydraulic Boundary

The current open-bench/no-water/no-tube state permits only structurally
non-actuating protocol work.

The deadman experiment requires an enabled command and therefore cannot run
in the current state. Before any deadman, pump, TEC, fan, valve, vibration,
or temperature-control experiment, the complete hydraulic and physical gate
in `notes/current-open-bench-no-hydraulics-state-20260727.md` must pass.
