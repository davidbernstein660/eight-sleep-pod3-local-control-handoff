# Pod 3 On-Card Backup-Only Recovery Boot — Physical Runbook

## Disposition

**Completed successfully on 2026-07-26. Do not repeat this boot merely to
reconfirm it.**

The prerequisites now completed are:

1. the owner accepted the exact committed sector-0 rollback basis after the
   external prefix-rescue target proved unreliable;
2. exact clone partition 4 is created, formatted, marked, and verified;
3. the fixed on-card recovery payload is dry-run, reviewed, written to
   partition A, and verified offline; and
4. exact p4 creation and the payload refresh have documented approval.

See `notes/sector0-only-p4-continuation-20260726.md` and
`notes/oncard-backup-payload-refresh-result-20260726.md`.

Post-run evidence and exact laptop-side verification are recorded in
`notes/oncard-emmc-backup-result-20260726.md`.

## Hard physical gates

- Pod power disconnected; every Pod and PSU LED dark.
- Original Eight Sleep SD physically stored separately and labeled.
- Only the verified modified clone is on the work surface.
- Clone identity matches sentinel
  `CLONE_TOKEN_20260701T084019Z_2a1b2995`.
- Clone p4 identity matches:

```text
partition number 4
bytes 50293899264
ext4 label POD3STAGE
UUID 400554cb-10ab-446c-9100-cfcf327df0d9
PARTUUID 51a45943-04
marker POD3_ONCARD_STAGE_TARGET_OK
```

- Updated recovery script and unit pass offline verification.
- `factory-reset.service` remains masked to `/dev/null`, its destructive wants
  link remains absent, and `/dev/mmcblk2p3 /cage` remains
  `noauto,ro,noload 0 0`.
- `POD3BACKUP` remains on the laptop or disconnected. Do **not** connect a USB
  drive to the Pod; the active recovery DTB disables both USB controllers.
- TC2050/Schmalz/CP2102N fixture completely removed.
- Pod is open and drained: known open fluid exits contained, residual-water
  path controlled, and no person or animal can contact moving or electrical
  hardware.
- Upstream power disconnect within immediate reach.
- Run attended.

## Setup and button boot

1. With Pod power disconnected, insert only the verified modified clone.
2. Seat and latch it fully; the earlier clicking/no-boot fault was caused by
   incomplete card seating.
3. Start a timer.
4. Press and hold the **smaller rear factory-reset/recovery button next to the
   power connector**.
5. While holding it, apply Pod power.
6. Continue holding for 10 seconds, then release.
7. Twenty seconds is the absolute maximum. If the board powers down while the
   button is held, release immediately.
8. Do not touch the Pod or SD card while the run is active.

Do not substitute the pairing button or any exposed board switch labeled
`SD`/`SW4`, `RST`, or `BOOT`.

The rear-button path was measured on this exact unit and writes the clone's
raw U-Boot environment, not eMMC. Its current values already select SD; the
button is reused because it is the proven boot path and its assignment is
idempotent.

## Observation policy

Expected duration is **25–70 minutes**. The source is the observed 14.6 GiB
eMMC and the destination is microSD partition 4.

- Automatic poweroff or control LEDs going dark proves only that the recovery
  finalizer ran. It does not prove success.
- Poweroff in under roughly two minutes suggests a handled early failure.
- At about 40 minutes, report elapsed time, PSU LED, both control-board LEDs,
  sound, heat, smell, and hydraulic state if nothing has visibly changed.
- At 70 minutes, continued operation is outside the expected center but still
  below the intervention limit.
- A sustained-write microSD or reader failure can remove both the recovery
  root and p4 during the run. The likely symptom is a hang rather than clean
  poweroff; this does not imply eMMC damage because the runtime locks eMMC
  read-only before imaging. Keep following the 120-minute
  report-before-intervening rule unless a physical-safety event occurs.
- At **120 minutes**, report the same state before intervening. Do not cut
  power solely because the timer reached 120 minutes until that report is
  assessed.
- A physical-safety event—smoke, electrical smell, abnormal heat, leak,
  unexpected pump movement into an open path, or electrical fault—always
  overrides data preservation: remove upstream power immediately.

There is no USB activity light or external-target activity signal in this
design. Live board-indicator observations and the conservative comparison
protocol are recorded in
`notes/oncard-recovery-boot-led-observations-20260726.md`.

## After halt

After automatic halt, wait until the Pod control-board LEDs are dark. Remove
upstream power before touching media. Then:

1. remove the modified clone;
2. return it to the laptop;
3. re-identify the whole disk by exact size and sentinel;
4. kernel-lock it read-only;
5. mount p4 `ro,noload`; and
6. inspect the single new run directory.

Do not perform a normal Pod boot with the modified clone still inserted.

## Required success evidence

Require:

- exactly one new directory under p4 `eight-pod3-backup/`;
- `STATUS_SUCCESS`;
- no `STATUS_IN_PROGRESS` or `STATUS_FAILED`;
- `device-selection.txt` shows the 14.6 GiB non-removable eMMC as source and
  clone p4 as destination;
- `emmc-kernel-readonly.txt` confirms the selected eMMC disk and p1/p2/p3
  received and retained kernel read-only flags;
- `capacity-precheck.txt` passed;
- `sha256sum -c *.sha256` passes;
- `gzip -t` passes for both `emmc-stock-*.img.gz` and
  `emmc-cage-*.tar.gz`; and
- `run.log`, `dmesg.txt`, `proc-cmdline.txt`, and inventory files agree with
  the selection.

Only after this evidence receives review may the verified artifacts be copied
from p4 to `POD3BACKUP`. Do not mount eMMC read-write or choose the SSH/Wi-Fi
access path before the raw image and cage archive pass review.

## Copy-Off Capacity Gate

Do not assume how much space remains on any copy-off destination. Before
copying anything, measure the actual completed run directory and the
destination's current available bytes:

```bash
run_dir=/mnt/podStage/eight-pod3-backup/<timestamp-and-random-suffix>
run_bytes="$(du -sb "$run_dir" | awk '{print $1}')"
archive_available="$(df -B1 --output=avail /mnt/pod3backup | awk 'NR == 2 {print $1}')"
printf 'run_bytes=%s\narchive_available=%s\n' \
  "$run_bytes" "$archive_available"
test "$archive_available" -ge "$((run_bytes + 1073741824))"
```

Also record the individual compressed file sizes:

```bash
ls -l --block-size=1 \
  "$run_dir"/emmc-stock-*.img.gz \
  "$run_dir"/emmc-cage-*.tar.gz
```

The final `test` requires a 1 GiB margin. If it fails, do not partially copy
the run; use a second independently identified external volume with enough
space.

Capacity is not a reliability check. The small SanDisk target disconnected
twice during sustained I/O and must not become the sole off-card copy of the
eMMC image. Obtain a better independently identified external drive before
copy-off; keep the verified p4 copy intact until a second copy and its hashes
verify.
