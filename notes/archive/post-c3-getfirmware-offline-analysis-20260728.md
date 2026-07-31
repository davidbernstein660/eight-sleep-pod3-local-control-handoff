# Post-C-3 GetFirmware Offline Analysis — 2026-07-28

## Disposition

**OFFLINE DECODE COMPLETE. THE RETAINED `0x84` RESPONSE REPORTS THE
APPLICATION UPDATE HEADER, NOT THE BOOTLOADER VERSION. DO NOT ADD A LIVE
`0x04` QUERY TO THE CRITICAL PATH. NO POD ACTION IS AUTHORIZED.**

The historical response is substantially more informative than an opaque
version reply, but a fresh query would not verify the currently flashed
application body byte for byte. It therefore does not materially reduce the
risk of the next decision.

## Scope And Evidence Handling

This analysis did not contact the Pod, open a UART, change PCAL state, or
transmit any protocol byte.

`POD3BACKUP` was already attached, unmounted, and kernel read-only. It was
mounted only as:

```text
ro,noload,noatime
```

Both J10 evidence checksum inventories passed. Only the corrected
terminal-5 raw capture and its metadata were copied into a mode-`0700`
directory in `/run/user/1000`; both copied files are mode `0600`.
`POD3BACKUP` was then unmounted and both its disk and partition were
re-confirmed kernel read-only.

The analyzed capture is:

```text
2f6702fb91d56cb46e0c228163d5d85bf14f99ebaf5877a6329b4589b19dbcdd
  terminal5-normal-38400.raw
```

The exact bundled artifacts are:

```text
1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd
  firmware-frozen.bbin

7e712d8d745cf1526eac5cdd5a71236d76a638b1e32adffa4e21589e45a2d104
  72,500-byte application image
```

Raw response bytes and device-specific header contents remain outside Git.

## Capture Parse

The 6,405-byte capture parses as 215 complete CRC-valid frames with no
trailing byte. It contains exactly one `0x84` response:

```text
frame index:          11
stream offset:        425
protocol payload:     130 bytes
response status:      0x00
returned information: 128 bytes
```

Sanitized hashes:

```text
1e67bc90f813b1935c2a54fa424b258302534d512d212ed06412e97015b01d29
  complete framed 0x84 response

836a44ba805093e3137ae8754dda6f438aa98d89c63c673efc129c8fd5449cb1
  protocol payload: 0x84 + status + information

99eb651cfd731debfd6ff940be95cd87716c5b968a1795f50240a4c866d00a46
  returned 128-byte information block
```

The returned information block is byte-identical to bytes `[0,128)` of
the exact bundled `firmware-frozen.bbin`.

The bundled file has this exact decomposition:

```text
128-byte header + 72,500-byte application body = 72,628 bytes
```

## Header Meaning

The matched 128-byte header contains:

- the application-body size, big-endian, at header offset 12;
- the standard CRC32 of the complete 72,500-byte application body,
  big-endian, at offset 16;
- the application version triple `1.4.122` at offset 29; and
- the raw build-identifier prefix matching `d5b41de*` at offset 34.

It does not contain ASCII `1.0.0`, the binary bootloader version triple
`1,0,0`, or any other evidence that `0x84` is reporting the bootloader's
own version.

The nearby retained frames independently show:

```text
frame 4:  BL: Bootloader initialized v1.0.0
frame 8:  BL: Bootloader initialized v1.0.0
frame 11: 0x84 response carrying the application update header
frame 13: BL: Jumping to FW
frame 29: FW: Firmware initialized v1.4.122
```

The answer to the load-bearing offline question is therefore:

> Bootloader `0x84` returns metadata for the stored application image.
> It does not return the bootloader's `1.0.0` version.

Pinned OpenSleep source independently fixes the request to
`7e 01 04 8c 18` and maps response opcode `0x84` to `GetFirmware`, but
intentionally leaves the response body opaque:

```text
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/command.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/frozen/packet.rs
```

## What The Match Establishes

At the time of the retained J10 capture:

1. this exact MCU self-reported the same 128-byte application header that
   appears in the Pod's bundled Frozen update payload;
2. that header named application version `1.4.122` and build
   `d5b41de*`;
3. its stored body size and CRC32 metadata matched the bundled 72,500-byte
   application body; and
4. the immediately following jump succeeded and the application itself
   printed the matching version.

This materially strengthens the connection between the disassembled
bundled application and the application observed running on this board.

## Honest Limits

The result is not a cryptographic readback of MCU application flash:

- CRC32 is an accidental-corruption check, not a cryptographic hash;
- the bootloader itself has not been captured or disassembled;
- it is not established whether `GetFirmware` merely returns the stored
  header or recomputes/verifies the body CRC before replying; and
- an unchanged header alone cannot exclude a changed or corrupted body.

A fresh `0x04` reply matching the old frame would therefore prove that the
MCU's self-reported header is unchanged. It would not independently prove
that every current application byte equals the bundled payload.

## Full-Path Decision

Do not build or run a live `0x04` query merely to reconfirm this header.

Reasons:

1. The retained response already answers whether `0x84` describes the
   bootloader or application.
2. No MCU-flash-capable action has occurred since that capture. Frank's
   automatic updater remained masked, and the later owner experiments sent
   only one fixed `0x41` query and fixed `0x01` Pings. C-1 changed only the
   external PCAL communications gate.
3. A fresh header match would not close the remaining application-body
   integrity limit.
4. The proposed query would add another bootloader transaction and another
   review/authorization cycle without changing the next safe decision.

This is a proportionality decision, not a claim that `0x04` is dangerous.
The exact request is directly observed and non-actuating. It is simply not
the best use of another live experiment.

## Checker Interface Correction

The C-3 checker has no internal documentation/implementation mismatch. It
documents and implements:

```text
META RAW
```

The papercut is inter-helper inconsistency: C-0 and C-1 use `RAW META`.
Do not alter the completed, hash-pinned C-3 checker. Use one explicit,
consistent convention—or named options—for the next checker.

## Consequence For The Next Phase

C-1's `fd 7f fd 77` communications-enabled state is volatile. Full Pod
power removal restores the expander's power-on state, and U-Boot leaves
Frozen communications disabled.

Therefore:

- do not connect or fill hydraulics while the Pod is powered merely to
  preserve C-1 state;
- power removal for hydraulic restoration is expected to lose that state;
- do not repeat C-1 as another experiment in the current boot;
- treat its exact latch-before-direction operation as a now-proven
  initialization primitive; and
- before the next powered commissioning session, design and review the
  complete startup sequence that re-enables communications, verifies
  bootloader mode, performs one separately authorized firmware transition,
  and begins telemetry without exposing an actuator command surface.

The next useful work is that startup/transition design plus a deliberate
hydraulic restoration plan. `JumpToFirmware`, hydraulic work, telemetry
queries, and all actuation remain separately gated and unauthorized here.
