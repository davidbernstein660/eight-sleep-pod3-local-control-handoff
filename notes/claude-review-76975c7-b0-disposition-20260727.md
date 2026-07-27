# Claude Review Of `76975c7` / B-0 — 2026-07-27

## Disposition

**PASS. No blocking correction.**

The owner relayed an independent review of commit `76975c7`, specifically:

- `scripts/capture_pod3_frozen_passive.py`;
- `tests/test_capture_pod3_frozen_passive.py`; and
- `notes/pod3-b0-passive-frozen-capture-review-20260727.md`.

The review did not authorize opening a UART. Live B-0 still requires separate
owner authorization.

## Transmit-Capability Finding

The reviewer accepted two independent barriers:

1. the source contains no UART write, transmit ioctl, modem-control setter,
   break operation, flow-control transmitter, frame builder, opcode, or
   runtime target override; and
2. the one target descriptor is opened `O_RDONLY`, so a hypothetical
   descriptor write would also be rejected by the kernel.

The no-argument production interface fixes device, baud, duration, and byte
cap. Raw stdout is structurally reachable only after the internal capture
function has restored termios and closed the UART descriptor.

## Device Identity And Modem-Control Finding

The reviewer accepted the complete target binding:

- literal `/dev/ttymxc2`;
- direct non-symlink character device;
- exact `st_rdev` major 207, minor 18;
- exact sysfs realpath to `30880000.serial`;
- exact `imx-uart` driver;
- hash-pinned Slot A `machine.json`; and
- vendor mapping `A00.frozenPort=/dev/ttymxc2`.

The modem/reset/boot concern is closed by the captured active DTS and live
device tree. Frozen has a two-pin RX/TX pinctrl group and no RTS, CTS, DTR,
DSR, reset, or BOOT0 property. A different UART node explicitly declares
`uart-has-rtscts`, demonstrating that the active hardware description
represents modem control when present.

Setting `CLOCAL`, clearing `HUPCL`, and clearing `CRTSCTS` are therefore
defense in depth over a Frozen node with no described modem-control pins.

## Cleanup And Custody Finding

The reviewer accepted:

- exact before/after termios digests and byte-for-byte restoration;
- fail-closed restoration, close, signal, and other error paths;
- no stdout raw-data write on an error path;
- point-in-time ownership scanning honestly bounded rather than presented as
  a kernel lock;
- raw bytes streamed to the protected laptop destination rather than a
  Pod-side output file; and
- the disclosed boundary that normal SSH/sudo/Linux logging or filesystem
  metadata can still create ordinary OS writes.

All eleven tests passed. The reviewer identified no missing test that should
block one attended capture; actual MCU behavior is the experiment's subject,
not something a PTY fixture can establish.

## Zero-Byte Interpretation

The review emphasized that a zero-byte output is a mechanically successful
B-0 run. The review packet already states this in its disposition and
procedure. It means only:

```text
no Frozen bytes were observed during this fixed passive window
```

It does not mean that the helper failed, the UART is electrically broken, or
the MCU can never emit autonomous data.

## Sixty-Second Window

The reviewer noted that an empty 60-second run can be ambiguous if Frozen has
a slower autonomous cadence.

The retained 180-second J10 terminal-5 metadata was re-read without changing
the B-0 source:

```text
first received chunk after capture start: 36.506097 s
largest later inter-chunk gap:            12.435493 s
```

That historical capture began before the owner applied Pod power. Its initial
36.5-second delay therefore includes the unpowered interval, board boot, and
stock-service startup; it is not an observed steady-state diagnostic period.
After traffic began under stock Frank polling, 60 seconds exceeded the
largest observed gap by approximately 4.8 times.

B-0 will begin on an already-booted Pod, so the reviewed 60-second window is a
reasonable first observation. Frank's absence can change the cadence
completely, however. A zero result remains bounded to the window. There is no
automatic second run: a longer passive observation or B-1 query design would
require a new recorded decision and authorization.

## Answers Accepted

The reviewer answered all nine packet questions:

1. no UART transmit/modem/break/generic-ioctl/runtime-override path;
2. sufficient binding to the intended Frozen UART;
3. correctly implemented and honestly described ownership scans;
4. no described reset, BOOT0, or modem-control line affected by termios;
5. fail-closed normal/error/signal/restoration/close control flow;
6. structurally post-close-only raw stdout;
7. laptop-side raw custody with the normal-OS write caveat;
8. no test gap blocking one attended 60-second run; and
9. no blocking correction.

## Boundary

This PASS closes independent source/procedure review only. It does not
authorize:

- a live UART open;
- a second or longer capture;
- Sensor UART access;
- a query frame;
- Frank unmasking;
- MCU access;
- Home Assistant/MQTT integration;
- thermal actuation; or
- a Pod power change.

The next gate is explicit owner authorization for one attended, fixed
60-second B-0 run.
