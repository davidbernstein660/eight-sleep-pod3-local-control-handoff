# Pod 3 C-3 Bracketed Post-Enable Ping Result — 2026-07-28

## Disposition

**COMPLETE — MECHANICAL, PROTOCOL, BRACKET, AND PHYSICAL PASS.
CRC-VALID BOOTLOADER PONG OBSERVED. NO FOLLOW-ON ACTION AUTHORIZED.**

Exactly one separately authorized C-3 Ping completed between exact,
read-only proofs that Frozen communications remained enabled.

The raw response was:

```text
7e 03 81 00 42 75 e0
```

Decode:

```text
SOF:          7e
length:       03
payload:      81 00 42
CRC-CCITT:    75 e0
mode byte:    42 ('B')
mode:         bootloader
```

The reviewed checker accepted one complete CRC-valid Pong and classified:

```text
B2_PROTOCOL_OUTCOME=positive-bootloader-pong
B2_FROZEN_MODE=bootloader
B2_VALID_FRAME_COUNT=1
B2_VALID_PONG_COUNT=1
```

This proves the Linux-to-Frozen and Frozen-to-Linux UART path end to end
with the PCAL communications gate enabled. Frozen is alive and reports
bootloader mode.

## Authorization And Physical Gate

Immediately before C-3, the owner reported:

- PSU LED green;
- all four control-board LEDs on;
- nothing abnormal; and
- hydraulics disconnected.

The owner then explicitly authorized exactly one C-3 run. The authorization
covered two read-only PCAL state captures, boot ID/uptime/UART-counter reads,
and one exact Ping.

The one-Ping authorization was consumed once. No retry, second Ping, reset
pulse, power cycle, service start, firmware transition, GetTemperatures, or
actuator action followed.

The immediate post-run physical report was:

- approximately 5 W;
- LEDs normal;
- no sounds; and
- nothing abnormal.

There was no observable physical change. C-3 is physically closed.

## Exact Sources And Preflight

Execution began from clean, synchronized commit:

```text
fdfd463c2e6d6acb2e62ca7b9a03eb1af36b637d
```

The 150-entry manifest verified. All 37 focused tests passed. Exact source
pins:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py

d1a43d52e9923183f554ebd3328c037328f2f81122ffbc6924fb1842d9b9f1be
  scripts/ping_pod3_frozen_mode_once.py

c8a814c96830c763e19eb07ce2072242712c5589c260dfeb74541d1ae8cbf481
  scripts/check_pod3_frozen_mode_ping.py

1cc6533149316554022800e0d6a5ad6a8ecbac1331101955f542ac71eef898fa
  tests/test_ping_pod3_frozen_mode_once.py

38ad22d8413ddd8985bf546d5603d12b55a37be271036c0a414a6dfba8df40bf
  tests/test_check_pod3_frozen_mode_ping.py
```

Strict saved-host-key SSH, the single owner key, and passwordless `sudo`
passed. No source was installed on the Pod.

## Pre-Ping State Proof

Before opening the Frozen UART:

```text
PCAL raw:       fd 7f fd 77
Frozen reset:   input-high-impedance
Frozen comm:    output-low
boot ID:        c7a3e82a-3aa6-495c-ab5b-39582419d37b
uptime:         22648.72 seconds
Frozen counter: tx:10 rx:0
```

The unchanged C-0 state checker passed. The laptop-side exact gate required
raw bytes `fd7ffd77`, so Ping could not run merely because the generic
checker decoded some other valid state.

## One Ping And Response

The unchanged B-2 helper transmitted only:

```text
7e 01 01 dc bd
```

Mechanical metadata:

```text
B2_STATUS=success
B2_PING_TRANSMIT_STATE=one-complete-write
B2_PING_WRITE_CALLS=1
B2_PING_WRITE_BYTES=5
B2_RESPONSE_BYTES=7
B2_ELAPSED_MS=3624
B2_STOP_REASON=timeout
B2_DURING_OWNER_CHECKS=47
B2_UNEXPECTED_OWNER_OBSERVED=no
B2_TERMIOS_RESTORED=yes
```

The termios digests before and after were byte-identical:

```text
af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

The raw seven-byte response SHA-256 was:

```text
de6dc53bed570a896bf8fc7c29da0323e8f8d25c46ec02696c37624a3c7a79ed
```

Driver counters independently corroborated the exact exchange:

```text
before: tx:10 rx:0
after:  tx:15 rx:7
delta:  tx:+5 rx:+7
```

No `fe`, `pe`, `brk`, or `oe` field appeared.

## Post-Ping State And Boot Proof

The planned read-only post-Ping checks all passed:

```text
PCAL raw:       fd 7f fd 77
Frozen reset:   input-high-impedance
Frozen comm:    output-low
boot ID:        c7a3e82a-3aa6-495c-ab5b-39582419d37b
uptime:         22707.73 seconds
```

Therefore:

- PCAL state was byte-identical before and after;
- communications was proven enabled on both sides of Ping;
- reset remained released;
- the boot ID was byte-identical;
- uptime advanced monotonically; and
- no U-Boot replay or reboot occurred across the experiment.

The complete laptop-side bracket acceptance was:

```text
C3_BRACKET_ACCEPTANCE=pass
C3_PCAL_BEFORE=fd7ffd77
C3_PCAL_AFTER=fd7ffd77
C3_BOOT_ID_UNCHANGED=yes
C3_UPTIME_MONOTONIC=yes
C3_TX_DELTA=5
C3_RX_DELTA=7
C3_RESPONSE_HEX=7e0381004275e0
C3_RESPONSE_CRC_VALID=yes
C3_FROZEN_MODE=bootloader
```

## Laptop Checker Argument-Order Incident

The first laptop-only checker call supplied:

```text
RAW META
```

but this older checker documents:

```text
META RAW
```

It exited `1` with `metadata is not ASCII`. This occurred after the sole
Ping had completed and after all post-Ping Pod evidence had been collected.
It did not contact the Pod, open a UART, or consume another authorization.

The mistaken call and stderr were preserved. The checker was then invoked
once with the correct argument order against the same immutable captured
files and returned the positive bootloader-Pong result above. No Ping was
repeated.

## Bounded Conclusion

C-3 establishes:

1. C-1's communications-enable state persisted through C-3.
2. The SoC UART transmitted the exact five-byte Ping.
3. Frozen received and processed the Ping.
4. Frozen transmitted one complete seven-byte Pong.
5. Linux received that Pong without a counted UART error.
6. The response CRC, success prefix, and mode byte are valid.
7. Frozen currently reports bootloader mode.
8. The Pod did not reboot during the bracketed experiment.

This closes the principal causal chain behind B-0, B-1, and B-2: their
silence occurred while the PCAL communications path was disabled; after
enabling that path, the same reviewed Ping received the expected bootloader
Pong.

C-3 does **not** authorize or establish:

- `JumpToFirmware`;
- application-mode telemetry;
- GetTemperatures;
- a reset pulse;
- Capybara or Frank;
- MCU firmware update or recovery;
- any pump, TEC, prime, solenoid, valve, fan, vibration, or other actuator;
  or
- Home Assistant control.

## Hard Stop

C-3 is complete and must not be repeated automatically.

The next work is offline result review and a deliberate decision about
hydraulic restoration and the separately gated firmware transition.
Hydraulics remain disconnected, so every hydraulic and thermal action
remains prohibited.

Subsequent offline follow-up decoded the retained historical `0x84`
response as the exact bundled application header and concluded that a fresh
live GetFirmware query would not materially reduce the remaining risk. See
`notes/post-c3-getfirmware-offline-analysis-20260728.md`.

## Evidence Custody

The complete transient evidence directory is:

```text
/run/user/1000/pod3-c3-live.aYlO0n3j
```

It is mode `0700`; its files are mode `0600`. It contains no private key or
Wi-Fi secret.

Sanitized evidence hashes:

```text
de6dc53bed570a896bf8fc7c29da0323e8f8d25c46ec02696c37624a3c7a79ed  ping.raw
1f586dc1056e36018036342d3aa93dbe54b056c2588b5f2bb12cb35a07dffb5b  ping.meta
2a4825c7af8578e4bd267ad09ad00ac0bbf45bfe5da3a6f8df083c27a9422050  ping.acceptance
80f9dc14e56476ba0c2a713fbf20d23eff2e1c7de10bae0714229c7cfa778394  c3.bracket-acceptance
3dbe6cf5dabf609b1c4e71a969a9710684b5ff0572134f7ac6bb6d25ea90858d  pcal-before.raw
3dbe6cf5dabf609b1c4e71a969a9710684b5ff0572134f7ac6bb6d25ea90858d  pcal-after.raw
d68af7cbb9728938992b4a6981c35ff6582f32d8dea08cf6dfa47e2ab579ad2e  boot-id-before.txt
d68af7cbb9728938992b4a6981c35ff6582f32d8dea08cf6dfa47e2ab579ad2e  boot-id-after.txt
d7e90ce5262762382551b028fce9955f7cc19c8df512768fae421d364fd61793  frozen-counter-before.txt
d1b91f575e8b9f33298c21d9e34a3eab0b048a534aff1b7ad6d124a109caf425  frozen-counter-after.txt
```
