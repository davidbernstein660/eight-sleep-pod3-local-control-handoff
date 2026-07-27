# Pod 3 B-0 Passive Frozen Capture Result — 2026-07-27

## Disposition

**PASS. B-0 completed successfully with zero received bytes.**

This is a successful negative observation, not a failed capture:

```text
No Frozen UART bytes were observed during one fixed 60-second steady-state
window with Frank masked.
```

No UART byte was transmitted. This result does not authorize a longer
observation, a query frame, or actuation.

## Accepted Physical State

Immediately before the completed run, the owner reported:

- approximately 5 W wall power;
- PSU LED on;
- all four previously observed control-board LEDs on and unchanged;
- no abnormal heat, odor, sound, pump/water movement, or other physical
  change;
- Pod open on the workbench;
- no water or tubes connected; and
- external debug fixtures disconnected.

Immediately after the run, the owner reported the same approximately 5 W
draw, unchanged LED state, and no physical change.

The open-bench/no-hydraulics actuation prohibition remained in force
throughout.

## Exact Reviewed Source

The capture used:

```text
commit:
72fee23 Record passive capture portability approval

d90b7e3ebb8306c0c74d53446faf014a4d281468e04c5867ca23f851b9d19a95  scripts/capture_pod3_frozen_passive.py
ec0df946e7b51913d92a97c4544a00a1d9164014db29eb916ce662b08096d855  tests/test_capture_pod3_frozen_passive.py
```

Before the run:

- local `HEAD` and GitHub `origin/main` were identical;
- `MANIFEST.sha256` verified;
- `py_compile` passed;
- all eleven host-only tests passed;
- the exact source and test hashes matched;
- the owner key was loaded;
- strict saved-host-key SSH remained enforced; and
- a new laptop-side tmpfs directory was created mode 0700 with files mode
  0600.

The source was streamed over SSH stdin to
`sudo -n /usr/bin/python3 -B -`. It was not installed on the Pod.

## Preceding Network-Only Non-Attempt

One invocation immediately before the accepted run exited `255` after the
fixed 10-second SSH connect timeout:

```text
ssh: connect to host <reserved Pod IPv4> port 8822: Connection timed out
```

That invocation:

- never established TCP/SSH;
- never authenticated;
- never transferred or ran Python;
- never opened the UART; and
- produced an empty raw file.

At that moment the laptop retained its expected address and gateway access,
but the Pod had no responding ARP neighbor. The Pod remained physically
stable at approximately 5 W with its normal hardened-idle LED state.

Without a power cycle or physical intervention, Pod ping and ARP reachability
returned. A strict SSH `true` command then succeeded. The owner provided fresh
authorization before the accepted capture. The network-only non-attempt was
not counted as B-0.

## Mechanical Result

The accepted helper returned exit status `0`:

```text
B0_STATUS=success
B0_DEVICE=/dev/ttymxc2
B0_BAUD=38400
B0_DURATION_REQUESTED_SECONDS=60
B0_ELAPSED_MS=60033
B0_MAX_BYTES=1048576
B0_BYTES=0
B0_STOP_REASON=timeout
B0_DURING_OWNER_CHECKS=258
B0_OWNER_GATES=pre-open,post-open,during-each-poll,post-close
B0_OWNER_SCAN_MAX_INTERVAL_MS=200
B0_UNEXPECTED_OWNER_OBSERVED=no
B0_UART_OPEN_MODE=O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC
B0_UART_TRANSMIT_PATH=absent
B0_TERMIOS_RESTORED=yes
```

Exact before/after termios digest:

```text
af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

Both digests were identical.

Raw result:

```text
size:    0 bytes
SHA256:  e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Protected metadata SHA-256:

```text
20d7b1cb11da53510ed3d635d626860a4a1c3e01887e7cde2aa4e5b5a6fc4401
```

A separate laptop-side acceptance check verified:

- exactly one value per metadata key;
- no `B0_ERROR`;
- exact fixed device, baud, duration, byte cap, open mode, and owner gates;
- raw size equal to `B0_BYTES`;
- independently computed raw hash equal to `B0_SHA256`;
- equal before/after termios hashes;
- positive owner-scan count;
- elapsed time between 60 and 61 seconds;
- normal `timeout` stop; and
- exact source commit still synchronized with GitHub.

## What This Establishes

Established:

- the exact reviewed helper can open the intended Frozen UART on this live
  Slot A system;
- the target identity/platform gates pass;
- no competing UART owner was observed at any gate;
- the descriptor remained structurally receive-only;
- the helper completed its full bound;
- termios restored exactly before close/output;
- Frozen produced no bytes during this steady-state 60-second window with
  Frank masked; and
- the experiment caused no observed physical or power change.

Not established:

- that Frozen can never emit autonomous output;
- that no bytes would appear during a longer window;
- that the MCU-to-SoC receive path can deliver a byte;
- that the RX electrical path is faulty;
- that Frozen will not answer a valid query;
- that any candidate opcode is non-actuating;
- that B-1 is authorized; or
- that physical actuation is safe in the current no-hydraulics configuration.

## Interpretation

The historical J10 return-direction capture occurred while stock Frank was
polling and contained both `0xc0` response-shaped frames and `FW:` diagnostic
text. B-0 shows that none of that traffic appeared autonomously during this
steady-state 60-second window without Frank.

The result cannot distinguish among:

- all observed historical traffic being poll-driven;
- diagnostics being enabled or triggered by a prior command;
- diagnostics being limited to startup or another state; or
- an autonomous cadence longer than the accepted window.

For reliable Home Assistant telemetry, a source that produces nothing during
an accepted one-minute steady-state observation is insufficient by itself.
That practical conclusion does not require claiming permanent MCU silence.

## Read-Only Post-B-0 Follow-Up

A later read-only inspection found:

- live Wi-Fi power saving enabled, with the NetworkManager profile leaving
  the property at its default;
- Frozen `/dev/ttymxc2` represented by the `0x30880000` IMX UART line;
- Frozen UART cumulative counters `tx:0 rx:0`; and
- no nonzero framing, parity, break, or overrun indication printed for that
  line.

This is consistent with clean silence and independently corroborates the
absence of B-0 transmission. It does not prove the Frozen receive path works.
The Wi-Fi finding is also not by itself proof that power saving caused the
preceding self-recovering reachability loss.

See `notes/post-b0-link-and-uart-counter-findings-20260727.md`.

## Next Gate

B-0 is complete. There is no automatic longer run.

The next design question is B-1: can an exact, minimal allowlist of
independently established **non-actuating query frames** obtain required
Frozen state?

Before any B-1 transmission:

1. derive every candidate opcode and argument shape from public source, not
   inference from raw bytes;
2. cross-check each against the retained command/response captures;
3. structurally exclude target-temperature opcode `0x40` in every payload
   form—including an `enabled=0`/disabled payload—plus firmware, bootloader,
   generic opcode, arbitrary payload, and actuator paths;
4. test framing, CRC, timeout, stale-data, and parser behavior entirely
   against fixtures;
5. independently review the exact source and exact frame allowlist;
6. obtain fresh owner authorization; and
7. keep the current open-bench/no-hydraulics prohibition in force.

Home Assistant, MQTT, Sensor UART access, service unmasking, and every
actuator command remain unauthorized.
