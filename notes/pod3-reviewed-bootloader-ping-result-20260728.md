# Pod 3 Reviewed Bootloader Ping Result — 2026-07-28

## Disposition

**LOCAL PASS — AWAITING INDEPENDENT RESULT REVIEW.**

Exactly one separately authorized bootloader Ping ran through the fixed
bracketed wrapper. It returned one CRC-valid bootloader Pong, preserved every
bracketed state, and produced no physical change. The authorization is
consumed. No retry, firmware transition, or actuation followed.

## Authorization And Physical Boundary

Immediately before execution, the owner reported:

- approximately `6 W`;
- all four indicators on and steady;
- both fans off;
- no pump or water movement; and
- nothing abnormal.

The owner then explicitly authorized exactly one Ping.

Immediately after the result, the owner reported the same wattage and
otherwise unchanged physical state, with nothing abnormal. Indicator colors
are preserved only as an observation and are not protocol or mode evidence.
Hydraulics remain connected, filled at the reservoir, deliberately
unprimed, and not pressure-tested.

## Exact Execution Identity

The wrapper ran from clean, pushed repository state:

```text
HEAD=2069cec508f8bbd387b501e91db8cbae6deb71d5
origin/main=2069cec508f8bbd387b501e91db8cbae6deb71d5
manifest_entries=213
```

The time-limited agent preflight passed without recording key material:

```text
agent_key_test=pass
public_key_mode=0644
public_key_uid=1000
public_key_gid=1000
```

The seven streamed helper/checker/test pins matched. The wrapper itself is
the exact independently passed source from commit `27bbe6a`:

```text
7341523856f265d3b243092d94bf830c7e7f04644c31d119089cacefee997daf  scripts/run_pod3_bracketed_bootloader_ping_once.py
```

## Result

The wrapper returned:

```text
PING_WRAPPER_STATUS=success
authorization_consumed=yes
ping_attempted=yes
ping_protocol_outcome=positive-bootloader-pong
```

The exact raw response was:

```text
7e 03 81 00 42 75 e0
```

Independent laptop-side reconstruction confirms:

- SOF `0x7e`;
- declared payload length `3`;
- payload `81 00 42`;
- CRC-CCITT with initial value `0x1d0f` equals `0x75e0`; and
- mode byte `0x42` is the expected bootloader `B`.

The raw response is seven bytes with SHA-256:

```text
de6dc53bed570a896bf8fc7c29da0323e8f8d25c46ec02696c37624a3c7a79ed
```

The fixed helper recorded one complete five-byte write, one write call, no
retry, seven response bytes, exact termios restoration, and no unexpected
UART owner. The checker found exactly one valid frame and one valid Pong.

## Independent Brackets

The Frozen UART driver counters reconcile exactly:

```text
before: tx:28 rx:14479
after:  tx:33 rx:14486
delta:  tx:+5 rx:+7
```

No framing, parity, break, or overrun counter was printed before or after;
under the kernel's conditional counter format, each remained zero.

The PCAL state was byte-identical before and after:

```text
fd 7f fd 77
```

Both C-0 checkers decode that as Frozen communications output-low/enabled
and Frozen reset input/high-impedance/released. Each C-0 helper performed
only two one-byte register-selector writes and four read bytes, with zero
register-data write bytes.

The before/after system snapshots show:

- identical boot ID;
- monotonic uptime;
- root remains `/dev/mmcblk2p1`;
- Frank, DAC, Capybara, and Defibrillator remain masked;
- no unexpected UART/I2C owner;
- Sensor UART remains `tx:0 rx:0`; and
- only Frozen UART changed, by the exact Ping/Pong byte counts.

## Evidence Integrity

Protected evidence remains only in:

```text
/run/user/1000/pod3-ping-live.irwu7nmh
```

The directory is mode `0700`, owner `1000:1000`. It contains 65 files and
occupies 28,378 bytes. Every file is mode `0600`, all recorded command exit
codes are zero, and all 64 entries in `evidence-hashes.txt` verify. The hash
file is the sixty-fifth file and is intentionally not self-hashed.

The exact evidence is not committed because invocation records contain
local device/network details. This note contains no key bytes, fingerprint,
host-key material, or raw hardware identity.

## Meaning And Limits

This run proves, at this checkpoint:

- Frozen is alive and currently in bootloader;
- the communications gate and bidirectional UART path work;
- the reviewed one-Ping wrapper, time-limited agent preflight, and exact
  command/evidence bracket work end to end; and
- the expected Ping/Pong grammar and CRC remain valid.

It does not run or identify application firmware, transition modes, prime
the loop, pressure-test hydraulics, query telemetry, or authorize any
actuation.

## Next Gates

1. Independent result review.
2. Separately authorized second-copy custody of the protected evidence.
3. Only then, a fresh physical report and separate authorization for the
   already reviewed firmware transition.

Nothing here authorizes another Ping or any later step.

## Independent Review Questions

1. Does the raw frame independently reconstruct as exactly one valid
   bootloader Pong?
2. Do the kernel counters independently reconcile to exactly one five-byte
   Ping and one seven-byte response with zero UART errors?
3. Are both PCAL reads byte-identical and correctly decoded as communications
   enabled/reset released?
4. Do the before/after snapshots exclude reboot, service drift, unexpected
   ownership, or Sensor-UART contact?
5. Do all execution records show one invocation, all-zero exits, immutable
   reviewed source, and a consumed authorization with no retry?
6. Is the physical conclusion correctly bounded to “no observed change”?
7. Is any additional check required before evidence custody?
