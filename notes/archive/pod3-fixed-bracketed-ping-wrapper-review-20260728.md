# Pod 3 Fixed Bracketed Ping Host Wrapper Review — 2026-07-28

## Status

**OFFLINE SOURCE-REVIEW PACKET ONLY. THE WRAPPER HAS NOT BEEN EXECUTED
AGAINST THE POD. NO PING OR OTHER LIVE ACCESS IS AUTHORIZED.**

BL-0 passed and independently established that an aged,
communications-enabled Frozen bootloader emitted zero unsolicited UART
bytes for 180 seconds. Its result review also identified a real host-wrapper
defect: an SSH destination could land in remote-command position, and the
exit status of that unintended invocation was not captured.

This packet replaces that ad hoc construction before any later Ping.

## New Exact Sources

```text
43b4c5e8133cbdf5cfaf79ce6db21f44fd8736f05ec143ce9612481727b93be5
  scripts/run_pod3_bracketed_bootloader_ping_once.py

ef6d1f0040e986dce1baa4bb8e285df44fb5769a131a190128ac85ecb8636b6c
  tests/test_run_pod3_bracketed_bootloader_ping_once.py
```

The wrapper is laptop-side, current-session-specific source. It is not
installed on the Pod.

## Unchanged Reviewed Helpers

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

The sole UART transmission available in those sources remains the
previously reviewed literal:

```text
7e 01 01 dc bd
```

It is one bootloader Ping, written by one `os.write` call with no retry.
There is no jump, thermal command, prime command, frame builder, or generic
remote helper path in the new wrapper.

## Fixed SSH Construction

The wrapper has one literal destination:

```text
rewt@192.168.37.49
```

It accepts no host, destination, command, helper path, device, or frame from
the caller. The only remote command IDs are:

```text
strict-preflight
snapshot
python-helper
uart-counter
```

Each maps to one literal command. `build_ssh_argv()` constructs:

```text
/usr/bin/ssh <fixed-options> <one-fixed-destination> <one-fixed-command>
```

It then requires:

- exactly one occurrence of the destination;
- the destination at `len(argv) - 2`;
- exactly one known command after it; and
- reconstruction of the complete argv from the fixed command table before
  process launch.

Unknown command IDs fail before `ssh`. There is no `shell=True`,
`os.system`, `Popen`, or caller-controlled command string.

The SSH argv begins with `-F /dev/null`, preventing user SSH configuration
from changing host handling. It also explicitly disables proxy commands,
proxy jumps, local commands, hostname canonicalization, known-host updates,
disk identity files, and certificate files. `ssh -G` accepts and resolves
the exact fixed options. With one agent identity required by preflight,
another local identity cannot silently replace the reviewed key.

## Complete Invocation Evidence

Every SSH invocation goes through `run_remote()` and creates, before or
after launch as applicable:

```text
<label>.argv.json
<label>.stdout
<label>.stderr
<label>.exit
<label>.result.json
```

The argv record includes destination cardinality plus stdin byte count and
SHA-256. Stdout and stderr are separate mode-`0600` files. A normal process
exit records its numeric status even when either stream is empty.

A launch error or timeout is not assigned an invented exit code. It is
recorded explicitly as:

```text
launch-error-exit-unavailable
timeout-exit-unavailable
```

That is a fail-closed, inspectable outcome. It can never be treated as exit
zero or retried automatically.

## Local Preflight

Before SSH, the wrapper requires:

- live-session UID and EUID exactly `1000`;
- every reused helper and test at its pinned SHA-256;
- every manifest entry valid;
- clean Git state;
- `HEAD` byte-identical to `origin/main`;
- the saved known-hosts file regular, non-symlink, mode `0600`, owned by the
  live user, and at its pinned SHA-256;
- exactly one SSH-agent identity, at the pinned public fingerprint; and
- the only nonzero removable disk to be the reviewed Linux live medium
  `/dev/sda` at exactly `61,504,880,640` bytes.

`POD3BACKUP`, another SD card, or another nonzero removable device therefore
blocks the wrapper before SSH.

Every streamed source is hashed again at use time. A file changed after the
initial preflight cannot be streamed under the earlier result.

## Exact Composite Sequence

After local preflight:

1. fixed strict saved-host-key/passwordless-sudo preflight;
2. read-only pre-snapshot;
3. fixed read-only PCAL capture and unchanged checker;
4. require exact PCAL state `fd 7f fd 77`;
5. Frozen UART counter read;
6. create the local `PING_INVOCATION_STARTED` evidence marker and consume
   the one-run authorization;
7. stream the unchanged exact Ping helper once;
8. Frozen UART counter read;
9. fixed read-only PCAL capture;
10. read-only post-snapshot;
11. unchanged Ping and PCAL laptop-side checkers;
12. exact bracket validation; and
13. stop.

Authorization is not marked consumed by local preflight, SSH preflight,
snapshot, C-0, or the pre-Ping UART counter. It is consumed immediately
before the sole Ping attempt. A precondition failure therefore cannot
silently spend a transmit authorization.

The three remote post-Ping observations are attempted after every ordinary
helper exit, including nonzero, timeout, or ambiguous outcomes. They are
not a retry and cannot transmit a UART byte. An exceptional local evidence
failure can still prevent a later observation; that is reported as failure,
never reconstructed as a successful bracket.

## Remote State Gates

Both snapshots require:

- normal root `root=/dev/mmcblk2p1`;
- `frank`, `dac`, `capybara`, and `defibrillator` masked;
- the Frank and Capybara mask symlinks resolving to `/dev/null`;
- no `Eight.Capybara` or `frankenfirmware` process;
- no unexpected owner of `/dev/ttymxc2` or `/dev/i2c-1`; and
- exact `machine.json` SHA-256.

The bracket then requires:

- PCAL `fd 7f fd 77` before and after, byte-identical;
- unchanged boot ID and monotonic uptime;
- Ping helper exit zero and unchanged checker pass;
- transmit state `one-complete-write`;
- helper write calls exactly `1`;
- helper write bytes exactly `5`;
- kernel UART TX delta exactly `+5`;
- kernel UART RX delta exactly equal to captured raw response bytes;
- no nonzero framing, parity, break, or overrun counter; and
- exactly one CRC-valid Bootloader or Firmware Pong.

The expected current result is Bootloader Pong `81 00 42`. A valid Firmware
Pong `81 00 46` is retained as a possible observation, but neither result
chains into a firmware transition.

## Evidence Boundary

The evidence directory is a unique mode-`0700` directory under
`/run/user/1000`. Every evidence file is created exclusively at mode
`0600`, flushed, inventoried, and hashed. A success or failure status records:

- whether authorization was consumed;
- whether Ping was attempted;
- the exact protocol outcome if accepted;
- PCAL bracket;
- boot identity; and
- UART counter deltas.

The wrapper sets its own `umask(077)`; it does not inherit the BL-0 shell
mistake.

## Tests

The focused host suite covers:

- destination cardinality and position for every command;
- unknown-command rejection;
- uniqueness of the fixed command table;
- nonzero exit capture with both streams;
- explicit timeout-without-exit recording;
- absence of direct or shell-mediated SSH launch;
- exact execution token;
- helper/test hash pins and use-time rehash;
- one Ping label and no jump source;
- read-only snapshot forbidden-primitive scan; and
- a mocked complete composite proving the exact eight-call remote sequence,
  one Ping, checker ordering, authorization consumption, and exact
  `tx:+5/rx:+7` acceptance.

The focused suite passes 14 tests. Repository-wide discovery passes 192
Python tests with zero failures. `py_compile` passes.

## Deliberate Limits

- This wrapper is pinned to the present live session, host key, agent
  identity, removable-media layout, Pod address, and reviewed repository
  state. It must not be generalized or reused after those assumptions
  change.
- SSH transport loss after a complete remote write can make the local
  outcome ambiguous. No ambiguity permits a retry.
- The script still requires a fresh physical report, a completed BL-0
  evidence custody copy, independent source review, and a new explicit
  authorization before execution.
- LEDs are non-gating observations. Exact PCAL, boot identity, raw Pong,
  helper metadata, and kernel counters carry acceptance.
- A passing Ping does not authorize firmware transition, prime, pump,
  thermal control, reset, power change, service start, or Home Assistant
  action.

## Review Questions

1. Can the fixed destination land in remote-command position on any
   reachable path?
2. Can any remote invocation launch without separate stdout, stderr, argv,
   outcome, and exit-status evidence?
3. Can a caller select a remote command, destination, helper, frame, device,
   or retry?
4. Are reused sources both preflight-pinned and hashed again at use time?
5. Is exactly one Ping reachable, only after the complete precondition
   bracket?
6. Do nonzero, timeout, ambiguous, and malformed results fail closed without
   retry or transition?
7. Are the PCAL, boot-instance, process-owner, UART-counter, and protocol
   acceptance gates jointly conclusive for this one operation?
8. Does the wrapper remain source only, with no live authorization conveyed
   by this packet?

Nothing here authorizes evidence-media writes, SSH, I2C, UART access, Ping,
firmware transition, reset, power change, prime, pump, target, TEC, service
start, or Home Assistant action.
