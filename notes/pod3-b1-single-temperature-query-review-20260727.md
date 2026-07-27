# Pod 3 B-1 Single Temperature Query — Review Packet — 2026-07-27

## Disposition Requested

Review the exact offline source and procedure only.

No live UART transmission, Pod configuration change, service change,
actuation, or Home Assistant action is authorized by this packet.

## Question

Can one exact, fixed `GetTemperatures` request safely determine whether the
Frozen MCU-to-SoC receive path returns framed data while the Pod remains open
and hydraulically disconnected?

The proposed experiment sends exactly one five-byte frame and then stops:

```text
7e 01 41 94 79
```

There is no ping, wake, retry, target, pump, TEC, fan, valve, vibration,
firmware, bootloader, or arbitrary-opcode path.

## Why This Opcode

### Exact Vendor Payload From This Pod

The strongest semantic evidence is now the Frozen update payload installed on
this Pod's active rootfs:

```text
/opt/eight/lib/subsystem_updates/firmware-frozen.bbin
```

It was copied read-only over the already-proven owner SSH channel into
laptop-side tmpfs. The Pod-side and laptop-side hashes matched:

```text
1fb7fad1f775a3d4558789e6917c7a95ac949bda61d8046a665c8d4004f7f6fd  firmware-frozen.bbin
size: 72628 bytes
```

No UART was opened and no Pod file, service, configuration, or firmware was
changed by that acquisition. The vendor payload itself is not tracked in Git.

The `.bbin` has a 128-byte container header followed by 72,500 bytes of STM32
image data. The header's declared image length is exactly 72,500 bytes. Its
load-address record is `03 04 08 00 a0 00`; mapping container offset zero to
`0x0800a000` places the image vector at `0x0800a080`. That mapping is checked
independently by a valid Cortex-M startup sequence at the reset vector and by
absolute pointers resolving to the embedded strings they reference.

The stripped image hash is:

```text
7e712d8d745cf1526eac5cdd5a71236d76a638b1e32adffa4e21589e45a2d104  firmware-frozen.raw
size: 72500 bytes
```

Static analysis of that exact image found one command dispatcher. Its
`0x40` and `0x41` decision bytes are:

```text
VMA range:  0x0800f206..0x0800f20f
bytes:      40 2a 4f d0 41 2a 00 d1 1d e1
SHA-256:    8b0763518445b9801794cdbffa19af01ef9549af54e99208acac0bf25d634612
```

The decoded control flow is:

```text
cmp r2, #0x40  -> 0x0800f2aa
cmp r2, #0x41  -> 0x0800f44c
```

The `0x41` handler is the 176-byte range
`0x0800f44c..0x0800f4fb`:

```text
c46749c1ae4a5e6b74e344fb7c64fa60a1f0ca8807bfd9171cc27f0ae4527f99
```

That branch:

1. obtains the temperature collection with a pure `r0 += 0x160` accessor;
2. obtains entries `0`, `1`, `2`, and `3` with a pure fixed-stride address
   calculation;
3. reads one 32-bit field at offset `0x0c` from each entry;
4. multiplies each value by the literal floating-point value `100.0`;
5. converts each result to a 16-bit value;
6. serializes marker/value pairs for markers `1`, `2`, `3`, and `4`; and
7. appends success plus that response payload to the protocol transmit buffer.

It does not consume an argument payload, call the adjacent `0x40` target-side
setter, branch into pump/TEC/fan/solenoid/prime/firmware code, or write a
thermal-control field. Its mutations are response construction and the
intended response transmission.

Small helper ranges were checked separately:

```text
ad74de1db13139f7f6de86edce1f06a1f9eb64bf1016ad27e15a59abc80129ee  collection accessor
305c205b2dee0e008cbb4484e516668aff9d6b6c979099f16f067cd09f3ec70c  indexed-entry accessor
1cd77751824f473bb0dd5e7ebc0a6047b70c0b5550b4728baa75bd67cca375c4  big-endian u16 serializer
```

The address mapping and range hashes can be reproduced without retaining an
extracted image:

```python
from pathlib import Path
import hashlib

bbin = Path("firmware-frozen.bbin").read_bytes()
assert len(bbin) == 72628
assert int.from_bytes(bbin[0x0c:0x10], "big") == 72500
assert bbin[0x26:0x28] == bytes.fromhex("0304")
assert int.from_bytes(bbin[0x28:0x2c], "big") == 0x0800a000

raw = bbin[0x80:]
assert hashlib.sha256(raw).hexdigest() == (
    "7e712d8d745cf1526eac5cdd5a71236d76a638b1e32adffa4e21589e45a2d104"
)
assert int.from_bytes(raw[0:4], "little") == 0x20008000
assert int.from_bytes(raw[4:8], "little") == 0x080129f5
assert hashlib.sha256(raw[0x5186:0x5190]).hexdigest() == (
    "8b0763518445b9801794cdbffa19af01ef9549af54e99208acac0bf25d634612"
)
assert hashlib.sha256(raw[0x53cc:0x547c]).hexdigest() == (
    "c46749c1ae4a5e6b74e344fb7c64fa60a1f0ca8807bfd9171cc27f0ae4527f99"
)
```

The retained J10 boot capture identifies the running Frozen firmware as:

```text
FW: Firmware initialized v1.4.122
FW: d5b41de*
```

That accepted capture is retained outside Git with:

```text
2f6702fb91d56cb46e0c228163d5d85bf14f99ebaf5877a6329b4589b19dbcdd  terminal5-normal-38400.raw
```

The exact bundled image contains the same version setup
(`r1=1`, `r2=4`, `r3=122`) beside `Firmware initialized v%u.%u.%u`, and the
same `d5b41de*` build identifier. This is strong evidence that the reviewed
payload represents the running build. It is not a cryptographic readback of
the MCU, so byte identity of the live flash is not claimed.

### Pinned Public Implementations

The repository's public-source review also pins:

```text
LiamSnow/opensleep
commit 29ea3f8f51d208a02b5d2691720157c7ce96c292
```

At that exact commit:

- `src/frozen/command.rs` names single-byte payload `0x41`
  `FrozenCommand::GetTemperatures`;
- `src/frozen/packet.rs` names `0xc1` `FrozenPacket::GetTemperature`;
- the parser comment contains an observed `0xc1` response prefix;
- the parser requires a 27-byte payload and fixed index markers
  `00 01 ... 02 ... 03 ... 04 ...`; and
- the common codec defines response framing and CRC-CCITT initialized with
  `0x1d0f`.

Exact reviewed-source hashes:

```text
012a7732c3bf5ed50febbbe374b7ab7199d50d6df9154ffbe89fb78bb561e062  src/frozen/command.rs
9cbe247262dcdf677d0db070ac187e1a63f5792b55c773ad4b90abf800f79d52  src/frozen/packet.rs
c94737c82590f8a4677cbfbfde4f5b6440252e1e8bc30e71ce9166e41c720b16  src/frozen/manager.rs
ea5e9ff84b299b8a952eb5a2677ae5270f62f9e98aab320b5ba6c015fdb75293  src/common/codec.rs
58373e2e0fdbbe6301bd14558afeaa5da3fce2f09d3040e7fe62d9e865b49af7  src/common/checksum.rs
```

A second pinned implementation agrees:

```text
Schluggi/lunaris
commit 8869b325b804d3017af4cf4760b2c1e5cd0c286b
```

It implements a no-argument `get_temperatures_frame()` as payload `0x41`,
tests its CRC wrapping, and parses the same `0xc1` 27-byte response layout:

```text
72d95ea8c355033f7918be0ee9b540d58b91467eac3c4b8f81814fc14fb9efcc  src/frozen_frame.rs
af463748a446f9acaa8b863596085c33481bb0a4768ac2a6ee0b719963d0f3ed  src/frozen_rx.rs
```

Lunaris cites OpenSleep for this protocol, so it is corroborating
implementation evidence rather than a fully independent discovery.

Local J10 captures independently establish the framing family and CRC:

```text
start:    0x7e
length:   one payload-length byte
CRC:      CCITT over payload, initial value 0x1d0f, big-endian on wire
```

The paired accepted capture had:

```text
command direction: 16/16 valid frames; opcodes 0x01 and 0x40
return direction:  52/52 valid frames; opcodes 0x07, 0x41, 0x53,
                   0x54, 0x55, 0x81, and 0xc0
```

It did not contain an outbound `0x41` request or a `0xc1` response. Therefore
local wire evidence validates the transport but does not by itself validate
this query's semantics. The semantic basis is now the exact vendor handler,
the matching live version/build identifiers, and the two pinned public
implementations.

Independent CRC recomputation gives:

```text
payload:     41
CRC:         9479
full frame:  7e 01 41 94 79
```

## Candidate Rejections

The helper deliberately excludes:

- `0x01` Ping: used by public implementations as wake/keepalive traffic;
- `0x02` GetHardwareInfo: read-oriented, but less directly useful and often
  sequenced after Ping;
- `0x04` GetFirmware: version/update-adjacent and unnecessary;
- `0x10` JumpToFirmware: explicit MCU mode transition;
- `0x40` SetTargetTemperature in every enabled/disabled form;
- `0x52` Prime;
- every undocumented opcode;
- arbitrary payload construction; and
- every Sensor UART operation.

If the one `0x41` query receives nothing, this packet does not authorize a
Ping, wake sequence, different opcode, or retry.

## Exact Source

Proposed production helper:

```text
scripts/query_pod3_frozen_temperatures_once.py
```

Laptop-side acceptance checker:

```text
scripts/check_pod3_frozen_temperature_query.py
```

Host-only tests:

```text
tests/test_query_pod3_frozen_temperatures_once.py
tests/test_check_pod3_frozen_temperature_query.py
```

Exact review hashes:

```text
96028408c098f5b8f814a8d583496a899a5dfafbc734ff9d677b2891294e187b  scripts/query_pod3_frozen_temperatures_once.py
8b5768e8b8e09f490f8302a087c9abea224dab883eeef017f9f8bdef60e0c2f8  tests/test_query_pod3_frozen_temperatures_once.py
58cd520a7e497193baac019493ab0db2cdaa035ec107ae6d591393d53ee6a29c  scripts/check_pod3_frozen_temperature_query.py
a314c9cdb0e0f16f1fff371479bc173b20d51bfc9a82c4c856557787d5a21629  tests/test_check_pod3_frozen_temperature_query.py
```

Offline validation:

```text
Python unit tests:  25/25 PASS
py_compile:         PASS
git diff --check:   PASS
```

The exact source also passed a live target import-only probe by invoking it
with a deliberately prohibited argument. Target Python imported the complete
file, then the top-level argument gate returned:

```text
exit:                    64
stdout bytes:            0
B1_STATUS:               failed
B1_QUERY_TRANSMIT_STATE: not-sent
B1_QUERY_WRITE_CALLS:    0
B1_QUERY_WRITE_BYTES:    0
```

The helper never reached platform validation or UART open. A subsequent
read-only driver inventory still reported Frozen `tx:0 rx:0`.

The production helper:

1. accepts no arguments;
2. pins slot A, root, Frank mask, `machine.json`, direct device identity,
   sysfs parent, driver, major/minor, baud, and port;
3. rejects every competing/self-duplicate UART owner;
4. opens one `O_RDWR|O_NOCTTY|O_NONBLOCK|O_CLOEXEC` descriptor;
5. configures raw 38400 8N1 with hardware flow control and `HUPCL` disabled;
6. requires a fixed 500 ms quiet pre-query window;
7. performs another zero-time pending-input check immediately before the
   write;
8. performs exactly one `os.write()` call with the literal five-byte frame;
9. rejects a short write and never retries;
10. reads for exactly three seconds or until the 64 KiB cap;
11. restores termios byte-for-byte;
12. closes the descriptor and performs the final owner check;
13. only then writes metadata to stderr and raw response bytes to stdout;
14. reports conservative transmit state on every handled failure; and
15. creates no Pod-side output file.

The descriptor is necessarily transmit-capable. Safety rests on absence of
generic capability: one literal frame, one syntactic write call, no frame
builder, no CRC builder, no runtime parameters, and no retry.

The helper also catches an output-channel exception or handled signal after
the descriptor has been restored and closed, attempts to report
`one-complete-write`, and exits nonzero. If the evidence channel itself is
broken badly enough that even failure metadata cannot be delivered, a
nonzero/abnormal SSH result or incomplete acceptance record still prohibits a
retry. No software can guarantee delivery through a failed output channel.

## Quiet-Window Behavior

If any byte arrives during the 500 ms pre-query window, the helper:

- sends nothing;
- reports a failed precondition;
- restores termios; and
- closes the UART.

This prevents pre-existing/autonomous data from being casually attributed to
the query and gives passive activity priority over transmission.

The helper repeats the same no-data requirement with a zero-time
`select()`/`read()` immediately before `os.write()`. A race can never be
mathematically eliminated on a duplex serial link, but no unrelated blocking
work lies between that final check and the one write.

## Failure and Retry Boundary

Every handled failure reports one of four transmit states:

```text
not-sent
write-outcome-unknown
short-write-returned
one-complete-write
```

It also reports the attempted call count and returned byte count. A write
exception is deliberately classified `write-outcome-unknown`; a cleanup,
close, signal, ownership, SSH, or laptop-output failure after a complete write
is classified `one-complete-write`.

No failure state authorizes an automatic or same-session retry. In
particular, `write-outcome-unknown` must be treated as though the request may
have reached the MCU.

## Response Interpretation

A mechanically successful helper run means only:

- the exact one-call/five-byte write completed;
- the fixed receive window completed;
- cleanup and owner gates passed; and
- raw bytes, including zero bytes, were returned to the laptop.

Protocol acceptance is separate. A positive query/response result requires:

1. at least one complete frame after the query;
2. valid `0x7e` framing;
3. exact payload length;
4. correct CRC-CCITT;
5. response opcode `0xc1`;
6. exactly 27 payload bytes;
7. fixed markers at response indices 1, 2, 5, 8, and 11; and
8. plausible reported temperatures.

The laptop-side checker enforces the complete success-metadata key set,
literal query hash, one-call/five-byte transmit evidence, fixed duration and
byte cap, termios equality, owner gates, raw-byte count/hash, exact framing,
CRC, response opcode, response shape, and unsigned big-endian temperature
decoding. It reports mechanical failure separately from a mechanically valid
but protocol-invalid byte stream.

Its three accepted protocol outcomes are:

```text
positive-valid-c1
negative-no-bytes
negative-no-c1
```

Malformed framing, CRC, marker layout, multiple `0xc1` responses, or values
outside the deliberately broad unsigned `0..12500` centidegree range are
protocol-invalid rather than a positive or negative query result.

An unsolicited CRC-valid `0x41` temperature update would prove the receive
path but would not be treated as the `0xc1` query response.

Zero bytes or no valid `0xc1` is a valid negative experiment. It does not
authorize wake traffic or establish that `0x41` is wrong.

## Current Physical Boundary

The owner has reported:

- Pod open on a workbench;
- no tubes or intended water connected;
- stable approximately 5 W idle power;
- no pump, water movement, sound, heat, smell, or abnormal LED change; and
- all external debug fixtures disconnected.

The proposed opcode is status-only according to the exact vendor handler and
the cited public implementations. Even so, the run remains attended. Stop and
remove power for any physical actuator behavior or other abnormality.

No deadman test can run in this physical configuration. No result from this
query relaxes that constraint.

## Reviewed Live Procedure — Subsequently Executed Once

The reviewed procedure required exact-source independent review and fresh
owner authorization:

1. verify local `HEAD == origin/main`;
2. verify `MANIFEST.sha256`;
3. run the complete host-only test file;
4. verify the exact helper/test hashes reviewed;
5. obtain fresh physical state from the owner;
6. run strict saved-host-key SSH preflight and retain the exact pre-run Frozen
   `/proc/tty/driver/IMX-uart` line;
7. stream the exact helper to `sudo -n /usr/bin/python3 -B -`;
8. retain stdout/stderr only in a fresh mode-0700 laptop tmpfs directory;
9. run the exact laptop-side checker against those two captured files;
10. retain the exact post-run Frozen driver-counter line as supplemental
    evidence;
11. obtain the owner's immediate post-run power/LED/physical report; and
12. stop. Do not transmit another frame.

No Pod-side installation is proposed.

## Independent Review Result

Exact commit `50093d6` received **PASS — no blocking correction**. The
accepted disposition and two bounded adjudications are recorded in:

```text
notes/claude-review-50093d6-b1-disposition-20260727.md
```

The PASS closes review only. It does not authorize the live transmission.

## Subsequent Result

The owner later authorized exactly one execution. It completed mechanically
with one five-byte write, zero response bytes, exact termios restoration, a
Frozen driver-counter delta of `tx:0 -> tx:5` with `rx:0 -> rx:0`, and no
physical change. The checker returned `mechanical-pass` and
`negative-no-bytes`.

B-1 is now complete and closed against retries. See:

```text
notes/pod3-b1-single-temperature-query-result-20260727.md
```

## Review Questions

1. Do the exact vendor handler, matching live version/build identifiers,
   pinned public sources, and captured transport establish `0x41` as
   sufficiently non-actuating for one dry-bench query?
2. Is exact frame `7e 01 41 94 79` correct?
3. Does the production source expose any path to transmit a byte sequence
   other than that one literal frame?
4. Can any path call the write more than once or retry a partial write?
5. Does activity detected in either quiet gate always prevent transmission?
6. Are descriptor identity, ownership, termios restoration, close, and
   post-close output ordering fail-closed?
7. Are the three-second/64-KiB receive bounds adequate?
8. Are the positive/negative response criteria correctly separated from
   mechanical helper success?
9. Is any additional dry-bench safety prerequisite required?
10. Are the failure transmit-state classifications conservative enough to
    prevent an ambiguous retry?
11. Is there any blocking correction before a separately authorized live
    run?
