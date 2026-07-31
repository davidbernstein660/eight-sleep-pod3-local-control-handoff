# Pod 3 B-0 Passive Frozen Capture — Reviewed Procedure — 2026-07-27

## Disposition

**Complete. The original source passed independent review, its safe pre-open
portability failure was corrected and independently accepted, and the
separately authorized retry completed successfully with zero received
bytes.**

No Pod UART was opened while preparing or testing this candidate. The Pod
remains in the accepted Gate F access-only state, with Frank masked and no
thermal-control process running.

The single question for B-0 is:

> Does the Frozen MCU emit useful autonomous bytes at 38400 baud while Frank
> is absent?

Silence is an admissible result. It will mean that later telemetry needs a
separately reviewed exact query allowlist; it will not trigger a query or
actuation automatically.

The accepted review and bounded interpretation of the 60-second window are
recorded in
`notes/claude-review-76975c7-b0-disposition-20260727.md`.
The safe first-attempt failure and exact correction are recorded in
`notes/pod3-b0-first-attempt-import-failure-20260727.md`.
The correction PASS is recorded in
`notes/claude-review-dd6cba1-b0-portability-disposition-20260727.md`.
The completed result is recorded in
`notes/pod3-b0-passive-frozen-capture-result-20260727.md`.

## Exact Candidate

Production source:

```text
scripts/capture_pod3_frozen_passive.py
SHA256  d90b7e3ebb8306c0c74d53446faf014a4d281468e04c5867ca23f851b9d19a95
```

Host-only tests:

```text
tests/test_capture_pod3_frozen_passive.py
SHA256  ec0df946e7b51913d92a97c4544a00a1d9164014db29eb916ce662b08096d855
```

The production source accepts no arguments. For a reviewed retry it is
streamed over the already authenticated SSH connection to:

```text
sudo -n /usr/bin/python3 -B -
```

It is not installed on the Pod and creates no Pod-side output file.

## Fixed Target And State Gates

Before opening anything, the helper requires all of the following:

- effective UID is root;
- `/proc/cmdline` contains exact root `/dev/mmcblk2p1`;
- `/etc/systemd/system/frank.service` is exactly a symlink to `/dev/null`;
- `/opt/eight/config/machine.json` hashes to the accepted Slot A value;
- that JSON maps `A00.frozenPort` exactly to `/dev/ttymxc2`;
- `/dev/ttymxc2` is a direct character device, not a symlink;
- its device identity is exactly major 207, minor 18;
- its resolved sysfs device is exactly
  `/sys/devices/platform/soc@0/soc@0:bus@30800000/30880000.serial`; and
- its driver resolves exactly to `imx-uart`.

There is no device, baud, duration, size, opcode, mode, or output-path
argument.

## Receive-Only Capability Boundary

The only target-device open is:

```text
os.open(
    "/dev/ttymxc2",
    os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC,
)
```

The helper then verifies through `F_GETFL` that the descriptor is
`O_RDONLY`, and through `F_GETFD` that `FD_CLOEXEC` is set.

The source contains:

- one `os.open` call;
- one `os.read` call;
- one `os.close` call;
- `fcntl.fcntl` only for `F_GETFL` and `F_GETFD`;
- no `O_WRONLY` or `O_RDWR`;
- no UART `os.write`;
- no `fcntl.ioctl`;
- no break operation;
- no `TIOCSTI`, `TIOCMSET`, or generic modem-control operation;
- no subprocess or socket use;
- no generic opcode, frame builder, firmware path, or actuation path; and
- no runtime override or argument parser.

The only output write is `sys.stdout.buffer.write(result.data)`. It executes
after termios has been restored and the UART descriptor has been closed.
That stdout is the SSH transport back to a protected laptop-side file, not
the UART.

This is an absence-of-capability design. It does not rely on recognizing and
rejecting dangerous protocol frames because the program cannot construct or
transmit any frame.

## Fixed Termios Change

The descriptor is configured for raw receive at exactly 38400 baud:

- input flags `0`;
- output flags `0`;
- local flags `0`;
- `CS8 | CREAD | CLOCAL`;
- parity, two-stop-bit mode, `HUPCL`, and `CRTSCTS` cleared;
- input and output speeds both `B38400`; and
- `VMIN=0`, `VTIME=0`.

The complete pre-open termios structure is retained. On normal completion,
timeout, byte limit, handled signal, owner-check failure, read failure, or
other exception, the helper restores that exact structure and reads it back
for equality before closing the descriptor. Capture bytes are withheld if
restoration fails.

`SIGHUP`, `SIGINT`, and `SIGTERM` are converted to handled exceptions so the
same restoration/close path runs.

## Ownership Checks

The helper scans `/proc/*/fd` against the exact target `st_rdev`:

1. before open, with no self descriptor allowed;
2. immediately after open, allowing only the one descriptor it just created;
3. on every capture-loop poll, at no more than 200 ms intervals; and
4. after close, again allowing no self descriptor.

It rejects:

- any other process holding the device; and
- any inherited or duplicate matching descriptor in its own process.

This is a sequence of fail-closed point-in-time `/proc` observations, not a
kernel-exclusive lock. A foreign process that opened and closed the UART
entirely between scans could evade observation. Frank is masked, Gate F found
no existing UART owner, and the helper has no competing process of its own.

## Bounds And Custody

The fixed bounds are:

```text
duration:  60 seconds
raw bytes: 1,048,576 maximum
read size: 4,096 bytes
poll:      200 ms maximum
```

Raw bytes remain in memory while the UART is open. Only after exact termios
restoration and descriptor close are they emitted over SSH. The laptop stores
them in a fresh mode-0700 directory under `/run/user/1000`, with a restrictive
umask. The maximum new live-session footprint is approximately 1 MiB plus
small metadata, so this does not recreate the earlier RAM-pressure issue.

The raw capture is private evidence and is excluded from Git by
`PUSH_SCOPE.md` and `.gitignore`. Only a sanitized interpretation may later
enter the repository.

This is not a claim that an SSH/sudo session on a normally running,
read-write Linux rootfs causes no incidental system write. Authentication
logs, journal state, or normal filesystem metadata may change. The narrower
and load-bearing claim is that the B-0 helper has no explicit filesystem or
raw-device write, is run with `-B`, is not installed, and streams the capture
directly to the laptop.

## Modem/Reset/Boot-Line Prerequisite

The captured active DTS:

```text
SHA256  d67097d4f9fbff6a12e17efe90114f882f932b2577733e4637591b5790400686
```

maps Frozen `serial2` to `serial@30880000` and to a two-pin `uart3grp`.
Sensor `serial0` similarly maps to `serial@30860000` and a two-pin
`uart1grp`. Neither target node declares hardware flow control or a GPIO for
RTS, CTS, DTR, DSR, reset, or BOOT0. A different node,
`serial@30890000`, declares `uart-has-rtscts`.

A fresh Gate F read of the live device tree, performed without opening a UART,
agreed:

```text
ttymxc0 stat=cf:10
ttymxc0 device=.../30860000.serial
ttymxc0 driver=imx-uart
ttymxc2 stat=cf:12
ttymxc2 device=.../30880000.serial
ttymxc2 driver=imx-uart
```

For both live target nodes, each of these properties was absent:

```text
uart-has-rtscts
rts-gpios
cts-gpios
dtr-gpios
dsr-gpios
reset-gpios
boot0-gpios
```

This closes the device-tree-exposed path by which a serial open or termios
change could drive the Frozen/Sensor reset or boot selection. It does not
claim knowledge of unpublished circuitry beyond the active hardware
description.

## Host-Only Validation

The following passed:

```text
python3 -m py_compile \
  scripts/capture_pod3_frozen_passive.py \
  tests/test_capture_pod3_frozen_passive.py

python3 -m unittest -v tests.test_capture_pod3_frozen_passive

Ran 11 tests
OK
```

The tests cover:

- forbidden transmit/runtime-override source primitives;
- production argument rejection before any platform access;
- exact raw 38400 configuration with flow control and hangup disabled;
- rejection of a read-write descriptor;
- rejection of an unexpected same-process duplicate descriptor;
- the complete fixed-device open, receive, close, and metadata path;
- fail-closed reporting of a descriptor-close failure;
- byte-exact receive behavior without echo;
- exact byte-limit enforcement;
- a valid zero-byte timeout;
- termios restoration on success and byte-limit exit; and
- termios restoration when the repeated owner gate fails.

An AST/source audit found only:

```text
fcntl.fcntl      F_GETFL / F_GETFD
termios.tcsetattr configure / restore
os.read          capture
os.open          fixed Frozen device
os.close         fixed Frozen device
```

No forbidden source primitive matched.

## Proposed Attended Live Procedure

This historical procedure and its portability correction passed independent
review. The separately authorized retry is complete. It does not authorize a
repeat or B-1.

1. Keep the Pod in the current successful Gate F boot. Do not press either
   button and do not power-cycle.
2. Confirm the smart-plug reading remains near the accepted approximately
   5 W idle value, with no pump/water movement, unexpected heat, odor, sound,
   or reboot-like LED cycling.
3. Reconfirm the exact source hash above and rerun the eleven host-only tests.
4. Create a new randomly named directory under `/run/user/1000` with mode
   0700 and set `umask 077`.
5. Use the accepted owner key and the already pinned strict host-key file.
   Force `ssh -T`, batch mode, `IdentitiesOnly`, and strict host-key checking.
6. Execute one command of this shape, substituting only the already verified
   reserved Pod address:

   ```text
   ssh -T [accepted strict SSH options] rewt@<reserved Pod IPv4> \
     'sudo -n /usr/bin/python3 -B -' \
     < scripts/capture_pod3_frozen_passive.py \
     > <protected-dir>/frozen-passive.raw \
     2> <protected-dir>/frozen-passive.meta
   ```

7. Observe the Pod and wall power during the fixed 60-second interval. Do not
   issue any second command and do not open Sensor.
8. Preserve the SSH exit status, source hash, raw byte count/hash, and
   metadata before interpreting any bytes.
9. Accept the transport/capture mechanically only if all of these agree:

   - SSH/helper exit status is `0`;
   - exactly one `B0_STATUS=success` and no `B0_ERROR`;
   - device `/dev/ttymxc2`, baud `38400`, duration `60`, and maximum
     `1048576`;
   - raw file size equals `B0_BYTES`;
   - independently computed raw SHA-256 equals `B0_SHA256`;
   - before and after termios hashes are identical;
   - `B0_TERMIOS_RESTORED=yes`;
   - the owner-gate list and a positive during-scan count are present;
   - `B0_UNEXPECTED_OWNER_OBSERVED=no`; and
   - stop reason is exactly `timeout` or `byte_limit`.

10. Reconfirm the approximately 5 W physical idle state. A byte-limit result
    is preserved but treated as unexpectedly high-volume; it is not repeated
    automatically.
11. If the raw size is zero, record a valid negative B-0 result and stop.
    If it is nonzero, preserve it first and decode a copy offline. Neither
    result authorizes B-1, Home Assistant, or actuation.

If any helper or acceptance check fails, do not rerun automatically. Preserve
the metadata, confirm the physical idle state, and review the exact failure.
If an abnormal physical condition appears, the external smart plug remains
the emergency power-removal layer; ordinary SSH or telemetry failure alone is
not a reason for a hard power cut.

## Review Questions

1. Does the exact production source structurally lack every UART transmit,
   modem-control, break, generic ioctl, and runtime-override path?
2. Are the fixed root, mask, machine mapping, character-device, sysfs, and
   driver gates sufficient to bind the one intended Frozen UART?
3. Is the self/other-process descriptor scan correctly bounded and honestly
   described?
4. Given the captured and live device-tree evidence, can the fixed termios
   operation affect a reset, BOOT0, or modem-control line?
5. Do normal, signal, owner-failure, read-failure, restoration-failure, and
   close-failure paths fail closed?
6. Is it conclusive from control flow that raw stdout emission occurs only
   after restoration and close?
7. Does the SSH procedure keep raw data off the Pod and preserve failure
   evidence without the helper creating a Pod-side capture or raw-device
   write, subject to the stated normal-OS logging/metadata boundary?
8. Do the tests leave any load-bearing path unexercised that should block a
   single attended 60-second passive run?
9. Is there any blocking correction before a separate live authorization?

## Authorization Boundary

Reviewing, committing, or pushing this candidate does not authorize:

- opening `/dev/ttymxc2` or `/dev/ttymxc0`;
- changing live UART termios;
- transmitting a query or any other protocol byte;
- unmasking Frank or another vendor service;
- MCU firmware access;
- Home Assistant/MQTT integration;
- thermal actuation; or
- Pod power changes.

After an independent PASS, the owner must separately authorize the single
attended B-0 live capture.
