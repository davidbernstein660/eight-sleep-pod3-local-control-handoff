# Pod 3 Stage A Hardware-Region Capture Runbook — 2026-07-27

## Status

**COMPLETE. The first run failed safely at the old parent check; the corrected
retry later completed successfully and passes all local post-hoc criteria.
Do not repeat Stage A.**

The returned clone contains one exact `STATUS_FAILED` run. Independent review
passed the corrected source-only runtime and exact one-file clone-repair path
without changes. The separately authorized repair installed the corrected
runtime and preserved the failed-v1 runtime in its p1 audit. Independent
installed-state review accepted the repair. The separately authorized retry
produced the exact historical failed directory plus one new successful
directory. Its result is recorded in:

```text
notes/emmc-hardware-capture-stage-a-success-result-20260727.md
```

## Purpose and Boundaries

This recovery boot is intended to:

- read the eMMC EXT_CSD register through the fixed read-only CMD8 helper;
- read and independently reread the 4 MiB `boot0` region;
- read and independently reread the 4 MiB `boot1` region;
- verify the eMMC user area, its three partitions, and both boot regions are
  kernel read-only before and after capture; and
- write only the small evidence set and status/log files to clone p4.

It does not mount or write any eMMC filesystem, clear either boot region's
`force_ro`, access RPMB contents, bring up Wi-Fi/IP networking or SSH, or
start a normal Pod boot. Stage A is deliberately blind and IP-network
isolated.

Recovery Bluetooth is a documented exception to the radio-isolation wording:
`variscite-bt.service`, `bluetooth.service`, `bluez-alsa.service`, and
`obex.service` have recovery enablement paths and were not changed by the
reviewed Stage A installer. No eMMC Capybara/vendor BLE daemon runs in this
recovery root, and OBEX requires pairing, so the accepted risk for this short
read-only boot is low. Do not pair with or use Bluetooth during the run.

## Hard Stops

Do not begin unless all are true:

- the owner has explicitly authorized this specific Pod-power operation;
- the corrected runtime—not the failed-v1 runtime—is installed at its exact
  reviewed hash and the historical failed run remains intact;
- the modified clone is the only SD card near the Pod and the original is
  physically separate and labeled;
- the clone was safely unmounted from the laptop and removed only after all
  clone block devices were reconfirmed `RO=1`;
- the J10/CP2102N fixture is completely disconnected;
- the Pod is unpowered and every PSU/control-board LED is dark;
- hydraulic containment is ready and no open water path can damage
  electronics or surroundings; and
- no unexpected heat, smell, smoke, pump movement, or leak is present.

The external `POD3BACKUP` USB drive is not used for this run. Stage A writes
only to p4 on the modified clone.

## Physical Sequence

1. With Pod power disconnected, insert the modified clone and confirm it is
   fully seated and mechanically latched.
2. Confirm the original SD remains separate.
3. Confirm hydraulic containment and visually inspect the open hardware.
4. Identify the rear enclosure **factory-reset** button. Do not use the
   pairing button or the onboard RST/SD/BOOT switches.
5. Press and hold the rear factory-reset button.
6. While holding it, apply Pod power.
7. Continue holding for approximately 10 seconds, then release. Do not exceed
   20 seconds. If the control board powers down while the button is still
   held, release immediately and report the observation.
8. Observe without touching wiring or the board.

## Expected Observation Policy

Wi-Fi, networkd, wpa_supplicant, SSH, and the networkd D-Bus alias are
intentionally masked. Their absence is expected and is not a failure signal.
Bluetooth initialization may still occur and is not a status channel.

This capture reads only about 16 MiB in total plus a 512-byte register, so it
should finish far faster than the earlier 15.6 GB user-area backup. Expected
boot-to-poweroff time is approximately **30–90 seconds**, dominated by kernel
and systemd startup rather than storage reads. A poweroff inside roughly two
minutes is therefore the expected success-path timing, not an early-failure
heuristic. Poweroff alone still does not prove success; the p4 artifacts are
authoritative.

The old **25–70 minute** expectation, **under-two-minute failure** heuristic,
and **120-minute** intervention threshold apply only to the completed full
user-area backup. They do not apply to Stage A.

Report:

- button-release time;
- PSU and control-board LED states at approximately 1 minute;
- any simultaneous LED transition or apparent board poweroff;
- a status update at 2 minutes if the board remains active; and
- an anomaly report at 10 minutes if it still remains active.

Do not infer capture progress from LED color. The previously observed recovery
LED sequence is useful context only, not a success criterion.

Immediate intervention remains limited to physical hazards: smoke, electrical
smell, abnormal heat, leak, or unexpected hydraulic actuation. For a quiet
hang or ambiguous LED state, report before cutting power. Remaining active
past 10 minutes is anomalous, but is not by itself permission for an
unreported power cut.

## Shutdown and Media Return

If all control-board LEDs go dark, report the elapsed time and wait for
instruction before handling media. The PSU LED may remain illuminated merely
because AC power is still connected.

After confirmed shutdown:

1. disconnect Pod power;
2. wait until the PSU and all board LEDs are dark;
3. remove the modified clone;
4. insert it into the laptop;
5. set the whole clone and all partitions kernel read-only before mounting;
6. leave p2 unmounted; and
7. mount p1 and p4 read-only with journal replay disabled.

Do not attempt a normal Pod boot after this run.

## Post-Hoc Acceptance Criteria

Before the retry, exactly one historical directory exists beneath:

```text
eight-pod3-hardware-region-capture/
  20210324T102521Z-118d9cc2/
```

After the retry, require exactly **two total directories**:

1. the exact historical `20210324T102521Z-118d9cc2` directory, still
   byte-identical and carrying `STATUS_FAILED`; and
2. exactly one additional directory carrying `STATUS_SUCCESS`.

The Pod RTC resets, so the new directory may have the same or a nearby 2021
timestamp prefix. Identify it as the sole directory whose complete
timestamp-plus-random-nonce name differs from the pinned historical name.
Do not select it by timestamp, mtime, lexical order, or `ls -t`.

The runtime uses a random nonce and `mkdir` without `-p`; an exact collision
fails rather than overwriting the historical run.

Success requires all of the following in the one new directory:

- `STATUS_SUCCESS` exists;
- `STATUS_IN_PROGRESS` and `STATUS_FAILED` are absent;
- `CAPTURE_COMPLETE` exists;
- `run.log` reports completion rather than an error;
- `ext_csd.bin` is exactly 512 bytes and its checksum passes;
- `boot0.bin` and `boot1.bin` are each exactly 4194304 bytes and their
  checksums pass;
- saved and source-reread hashes match for EXT_CSD, `boot0`, and `boot1`;
- `force_ro=1` is recorded before and after for both boot regions;
- the eMMC user device and all three partitions are recorded `read_only=1`
  before and after;
- the capture service identifies exactly one non-root, non-removable
  A/B/cage eMMC and rejects any eMMC partition 4; and
- p4 was cleanly synced and unmounted before poweroff was requested.

Any `STATUS_FAILED`, leftover `STATUS_IN_PROGRESS`, missing checksum, size
mismatch, ambiguous device identity, or missing post-capture read-only proof is
a hard stop. Do not rerun or proceed to Stage B without review.

Observed result: all criteria above pass for
`20210324T102521Z-baf9a577`. Independent result review passed, and the exact
raw directory now has a verified second copy on `POD3BACKUP`. Stage A is
closed; do not rerun this runbook.
