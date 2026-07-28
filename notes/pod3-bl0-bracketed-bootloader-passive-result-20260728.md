# Pod 3 BL-0 Bracketed Bootloader Passive Result — 2026-07-28

## Disposition

**MECHANICAL AND PHYSICAL SUCCESS — INDEPENDENT RESULT REVIEW PENDING.**

Exactly one authorized BL-0 bracket completed:

```text
PCAL read: fd 7f fd 77
-> 180.048-second receive-only Frozen capture: zero bytes
-> PCAL read: fd 7f fd 77
-> stop
```

No Ping, firmware transition, reset, PCAL register-data write, thermal
command, prime, pump, target, TEC, service start, or Home Assistant action
followed.

## Authorization And Physical State

The owner explicitly authorized one BL-0 run after:

- approximately `5 W`;
- PSU powered normally;
- control-board indicators steady with no cycling;
- both fans off;
- no pump or water movement;
- no leak, heat, smell, clicking, or other abnormality;
- hydraulics connected with the deliberately drained loop still unprimed;
- no known reboot or power cycle; and
- `POD3BACKUP` physically detached.

The exact indicator count and colors were recorded but were not used as
protocol or mode proof.

After the run, the owner reported the same `5 W` draw, steady indicators,
both fans off, no pump/water activity, and no abnormal physical condition.

## Exact Reviewed Sources

Execution used clean synchronized commit:

```text
d33554affc22e08d0b7bb9ed90b8931a72e97124
```

No script or test differed from the independently reviewed sources:

```text
0525d892012787c26d9f444c3fc9ee05f8596a7c585403643661ae6e493335d0
  scripts/read_pod3_pcal6416a_state_once.py

9484ead1f41e56151f4d0001b7546d7a3282163f86c3a1ea34c19a1298956d55
  scripts/check_pod3_pcal6416a_state_read.py

820bf2cf48ea12dd643ae61c132708145d399e33c0e8a54408ea8973d70bd89b
  tests/test_read_pod3_pcal6416a_state_once.py

1fc0dc88a1449b5cef26c2fbc94868de95b3c3d1fde90f076478aab91178a900
  scripts/capture_pod3_frozen_application_passive.py

f59c00c2d952180d9a957cd9d1ea8cfc3c0536cd049e79fd99fce8851a1e9fe2
  scripts/check_pod3_frozen_application_passive.py

5aea4001374f8ec0bd77dac9405b551c76d72a0fb7c422ccf87578814ccebd7d
  tests/test_capture_pod3_frozen_application_passive.py

0ac0c3927c421460731499cf8b8bb9ef99e4fa5a41c898940c1058f63e063b90
  tests/test_check_pod3_frozen_application_passive.py
```

The 202-entry repository manifest verified, all 178 tests passed, and
`git diff -- scripts tests` was empty.

## Fail-Closed Preflight Stops

Two conditions stopped before any I2C or UART access and did not consume the
authorization.

### Unrelated Removable Media

Local inventory found a second nonzero removable device:

```text
/dev/sdc
31,914,983,424 bytes
FAT32 label UBUNTU 24_0
unmounted
kernel RO=1
```

The live system was `/dev/sda`. The owner removed `/dev/sdc`; its empty card
reader subsequently remained as a zero-byte media-less device node. No SSH,
I2C, or UART access preceded the stop.

### Evidence-Shell Umask

The first strict SSH and read-only system snapshot ran inside a protected
`0700` directory, but the shell had not explicitly set `umask 077` and
created files mode `0664`. Directory traversal prevented non-owner access.
No I2C or UART opened, and the authorization remained unconsumed.

Those files were corrected to `0600`, a
`PREFLIGHT_STOPPED` marker was added, and the real run used a fresh `0700`
directory with an explicit per-shell `umask 077`. Its six-file/968-byte
audit remains at:

```text
/run/user/1000/pod3-bl0-live.LcOtUpVX
```

## Pre-State Gates

Strict saved-host-key SSH and passwordless root passed. Before the first
PCAL read:

```text
boot_id=f88f4d62-8431-4563-bb1e-44d830a4baf6
uptime=62781.87
root=/dev/mmcblk2p1
frank.service=masked
dac.service=masked
capybara.service=masked
defibrillator.service=masked
unexpected_owner_count=0
machine_json_sha256=e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470
Frozen UART counter: tx:28 rx:14479
Sensor UART counter: tx:0 rx:0
```

No `Eight.Capybara` or `frankenfirmware` process was present.

## PCAL Bracket

Both fixed read-only invocations returned:

```text
fd 7f fd 77
```

Each independently recorded:

```text
C0_STATUS=success
C0_ATTEMPTED_TRANSACTIONS=2
C0_COMPLETED_TRANSACTIONS=2
C0_REGISTER_DATA_WRITE_BYTES=0
C0_READ_BYTES=4
C0_UNEXPECTED_OWNER_OBSERVED=no
C0_ACCEPTANCE=pass
C0_FROZEN_RESET_PIN=input-high-impedance
C0_FROZEN_COMM_PIN=output-low
```

The before and after files are byte-identical:

```text
SHA-256 3dbe6cf5dabf609b1c4e71a969a9710684b5ff0572134f7ac6bb6d25ea90858d
```

Communications remained enabled and reset remained released throughout.
Port 1 was read but never written.

## Receive-Only Observation

The one A-0 helper invocation ran:

```text
capture_started_utc=2026-07-28T20:40:18Z
capture_finished_utc=2026-07-28T20:43:19Z
A0_STATUS=success
A0_STOP_REASON=timeout
A0_ELAPSED_MS=180048
A0_BYTES=0
A0_SHA256=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
A0_UART_OPEN_MODE=O_RDONLY|O_NOCTTY|O_NONBLOCK|O_CLOEXEC
A0_UART_TRANSMIT_PATH=absent
A0_DURING_OWNER_CHECKS=717
A0_UNEXPECTED_OWNER_OBSERVED=no
A0_TERMIOS_RESTORED=yes
A0_PROTOCOL_OUTCOME=negative-no-bytes
```

Termios before and after matched exactly:

```text
af75bbe609e5769a2a51eabf179c95725d409dee6ea3197a1f1f8f2ccdf82ab8
```

The kernel counter independently reconciled the result:

```text
before: tx:28 rx:14479
after:  tx:28 rx:14479
tx delta: 0
rx delta: 0
rx bracket excess: 0
```

No framing, parity, break, or overrun field appeared. The Linux boot ID
remained unchanged, uptime advanced to `63075.60`, the four masks remained,
and the post-run owner count remained zero.

## Wrapper Disclosure

After the second PCAL helper and checker, but before the final read-only
system snapshot, the laptop wrapper made one unintended extra SSH shell
request whose remote command literal was:

```text
rewt@192.168.37.49
```

Its stdout/stderr were suppressed and exit status was not recorded. The
literal request contained:

- no `sudo`;
- no I2C or UART path;
- no helper;
- no service or file mutation command; and
- no retry of PCAL or capture.

The subsequent snapshot proved unchanged boot ID, unchanged Frozen
`tx:28 rx:14479`, Sensor `tx:0 rx:0`, zero unexpected owners, and all masks
held. This is disclosed as a wrapper defect for independent review rather
than omitted or treated as part of BL-0.

## Interpretation

The result confirms:

```text
the aged, communications-enabled Frozen bootloader emitted no unsolicited
UART byte across the fixed 180-second window
```

It does not establish that the bootloader is generally inert. The observed
delayed indicator change remains evidence that some non-UART-visible state
can advance autonomously.

The zero-byte result supports later use of the unchanged reviewed Ping
helper's quiet-input gate. It does not authorize Ping.

## Evidence

The protected main tree is:

```text
/run/user/1000/pod3-bl0-live.rp8HFEou
43 files
15,963 bytes
directory mode 0700
all files mode 0600, owner 1000:1000
```

All 42 files named by `evidence-hashes.txt` verify. Key hashes:

```text
evidence-hashes.txt:
  5e093445985e0f08f16b7670eb5cfdfa61b11fd65bcdeb1fb7b1a06ccb965866

STATUS_SUCCESS:
  30ee0ff5a6a3634182d96005add2d312711af4347b58489368867dc790bccb41
```

Second-copy custody has not yet occurred.

## Boundary

BL-0 is complete and closed against automatic retry. Independent result
review and separately authorized evidence custody come before any later
fresh physical report and separate Ping authorization.

Nothing here authorizes evidence-device attachment or write, Ping, firmware
transition, reset, power change, prime, pump, target, TEC, service start, or
Home Assistant control.
