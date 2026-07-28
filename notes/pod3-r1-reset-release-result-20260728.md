# Pod 3 R-1 Reset-Release Result — 2026-07-28

## Disposition

**MECHANICAL AND PHYSICAL PASS — EXACTLY ONE R-1 RELEASE COMPLETED AND
STOPPED BEFORE ANY UART OPEN, PING, OR FIRMWARE TRANSITION.**

The R-1 authorization is consumed. Frozen is released into bootloader with
communications enabled. This result authorizes no later step.

## Fresh Physical Gate

Immediately before R-1, the owner reported:

- approximately `6 W`;
- PSU LED on;
- one of four control-board LEDs on, green;
- both fans off;
- no pump or water movement;
- no leak or physical abnormality; and
- `POD3BACKUP` physically removed.

Hydraulics remained connected and the deliberately drained loop remained
unprimed.

## Initial No-Contact Preflight Stop

The first preflight selected strict host-key checking but omitted the
preserved private `UserKnownHostsFile`. The live-session default
`~/.ssh/known_hosts` did not exist, so OpenSSH stopped locally:

```text
No ED25519 host key is known for [192.168.37.49]:8822
Host key verification failed.
```

Exit was `255`; SSH did not authenticate, Python did not run, I2C was not
opened, and R-1 was not attempted. The authorization therefore remained
unconsumed.

The preserved Gate-F known-host file was then resolved from protected
volatile storage. It contains all three presented slot-A host keys and is
mode `0600`, owner `1000:1000`. The strict preflight was repeated with:

```text
StrictHostKeyChecking=yes
UserKnownHostsFile=/run/user/1000/pod3-gate-f/presented-known-hosts
GlobalKnownHostsFile=/dev/null
```

That preflight passed:

```text
owner_uid=1001
sudo_uid=0
boot_id=f88f4d62-8431-4563-bb1e-44d830a4baf6
uptime=59044.99
Frozen UART: tx:28 rx:14479
frank.service=masked
dac.service=masked
capybara.service=masked
defibrillator.service=masked
```

## Exact Reviewed Source

R-1 ran from repository HEAD
`b1a049b172b6edc07779143b9aa5207e28840cef`. No file beneath `scripts/`
or `tests/` had changed since the independently reviewed stop-control
checkpoint `8476d61`.

```text
e277fcf4a107f6371dc5834f648b762245dc8fc18d4eae406a17f5d380a81240
  scripts/release_pod3_frozen_reset_once.py

69ddd9373593353fce14d5a3f163e2f83b59f0b25a28bb9c712472051973e6ec
  scripts/check_pod3_frozen_reset_release.py
```

Both hashes were asserted immediately before the single SSH invocation.

## Exact I2C Result

The helper and checker each exited `0`. The raw 12-byte state chain is:

```text
fc 7f fc 77   held preimage
fc 7f fd 77   P0_0 direction returned to input/high-impedance
fd 7f fd 77   P0_0 latch parked high
```

Whole raw SHA-256:

```text
5d3942653c35b4901b9b39cdbcfd962628ab0aadb3c68e87bbeb8b10016ad01e
```

The helper reported:

```text
R1_STATUS=success
R1_FIXED_WRITE_PAYLOADS=06fd,02fd
R1_DATA_WRITE_TRANSACTIONS=2
R1_DATA_WRITE_TOTAL_BYTES=4
R1_PORT1_REGISTER_DATA_WRITE_BYTES=0
R1_RESET_DIRECTION_CHANGED=yes-output-to-input
R1_RESET_LATCH_FINAL=high
R1_RESET_FINAL=input-high-z-released
R1_COMM_FINAL=output-low-enabled
R1_UNEXPECTED_OWNER_OBSERVED=no
R1_KERNEL_DRIVER_BOUND=no
```

The independent laptop checker reconciled:

```text
R1_ACCEPTANCE=pass
R1_ONLY_P0_0_CHANGED=yes
R1_PORT1_UNCHANGED=yes
R1_RESET_RELEASED=yes
R1_COMM_ENABLED=yes
```

There was no retry. R-1 contains no UART, Ping, firmware-transition, pump,
prime, target, TEC, service-start, or power-control path.

## Independent Host-Side Corroboration

The read-only system snapshot immediately after R-1 established:

```text
boot_id=f88f4d62-8431-4563-bb1e-44d830a4baf6
uptime=59081.89
Frozen UART: tx:28 rx:14479
Sensor UART: tx:0 rx:0
frank.service=masked
dac.service=masked
capybara.service=masked
defibrillator.service=masked
```

Therefore:

- Linux did not reboot;
- R-1 transmitted no Frozen UART byte;
- no Frozen UART byte reached the Linux driver during the immediate
  post-release snapshot;
- Sensor remained untouched; and
- the vendor thermal/update stack remained suppressed.

## Physical Result And LED Interpretation

Immediately after R-1, the owner reported:

- approximately `5 W`;
- PSU LED green;
- two of four control-board LEDs on: the prior green remained on and one
  main blue LED turned on;
- both fans off;
- no pump or water movement; and
- no leak, heat, smell, clicking, or other abnormality.

The LED change was not a hard pre-declared acceptance criterion because the
four indicators are not fully decoded. Its timing is consistent with Frozen
leaving reset and entering bootloader, but this result does not claim which
specific circuit or firmware state drives that blue LED. It is retained as a
useful non-gating bootloader-state observation. The unchanged safe physical
state, exact PCAL readbacks, unchanged boot/UART counters, and absence of
hydraulic or thermal motion are the acceptance evidence.

Independent review sharpened the hypothesis: P1_6 is still configured as an
input at `fd 7f fd 77`, and Port 1 is byte-identical to the
application-running state. The expander therefore cannot explain the LED
change. Blue may be MCU-driven and bootloader-specific. Record whether it
extinguishes at the next firmware transition as a free, non-gating
prediction; see
`notes/claude-review-9bf09be-r1-disposition-20260728.md`.

The application is **not** running. The bottom fan remaining off is expected
in bootloader.

## Protected Evidence

The complete result is in:

```text
/run/user/1000/pod3-r1-live.qAdKA0iW
```

The directory is mode `0700`; all 28 evidence files are mode `0600`.
`evidence-hashes.txt` covers the other 27 files and verifies with zero
failures. The complete tree contains 5,485 regular-file bytes. Evidence may
carry device identity and remains outside Git.

The complete tree now has byte-identical, permission-preserving
second-device custody on `POD3BACKUP`; see
`notes/pod3-r1-second-copy-result-20260728.md`.

## Current State And Next Gate

Current PCAL state:

```text
fd 7f fd 77
```

Frozen is alive in its bootloader with communications enabled; auto-jump is
disabled. There is no telemetry stream and no reason to hurry. Do not repeat
R-1.

Before any later live observation or Ping:

1. independent R-1 result review — complete;
2. preserve the protected R-1 evidence on `POD3BACKUP` — complete;
3. obtain a fresh physical-state report; and
4. obtain explicit authorization for exactly one named next step.

The earlier C-2 result already observed the communications-enabled
bootloader for `60.033` seconds with zero UART bytes, followed by C-3's
bracketed PCAL proof and valid Pong. C-2 did not reread PCAL during its own
window, so a new bracketed receive-only observation can close that narrow
gap. It is selected as an optional conservative step before Ping, using only
unchanged read-only sources and a separate authorization.

Nothing in this result authorizes Ping, firmware transition, R-0/R-1 repeat,
prime, pump, target, TEC, service start, power change, or Home Assistant
control.
