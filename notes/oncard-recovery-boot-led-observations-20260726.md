# On-Card Recovery Boot LED Observations

## Scope

This is a live observational record from the first powered recovery boot using
the verified on-card p4 backup target. It records visible states for later
comparison; it does not assign undocumented circuit functions or determine
backup success from LEDs.

Authoritative success evidence remains the persistent p4 status, logs,
device-selection record, gzip tests, and hashes inspected after shutdown.

## Boot-State Timeline

- Power was applied while holding the smaller rear factory-reset/recovery
  button; the button was released after 10 seconds.
- At approximately `T+1m15s`:
  - PSU LED on;
  - one control-board LED steady blue;
  - one control-board LED steady green;
  - this steady blue-plus-green combination had not been observed by the
    owner during earlier normal power-ups.
- At approximately `T+7m30s`:
  - PSU LED remained on;
  - the blue and green indicators remained visible;
  - two additional tiny yellow-green board indicators were noticed;
  - no sound, pump activity, water movement, abnormal heat, smell, smoke, or
    other physical anomaly was reported.
- Through approximately `T+14m`, no intervention or adverse physical
  condition was reported.
- At approximately `T+15m`, all four visible control-board indicators went
  dark simultaneously. The PSU indicator remained steadily on.
- The control-board indicators remained dark for approximately five minutes.
  Upstream power was then disconnected; the PSU indicator went dark and no
  physical anomaly had occurred.

The smaller indicators may have illuminated earlier and only been noticed at
`T+7m30s`; their turn-on time is therefore unknown.

## Photographic Evidence

The four source photographs remain outside the sanitized repository in the
live session's `~/Downloads`. Their identities are preserved here so later
copies can be matched exactly:

```text
ee7e4a029d9fb3b14c4f524732b50c67d8a21ca1aac0e0b516f1e800bbb2f003  6812C48E-D4A5-4CB1-86AC-954EF25409B3.jpeg  491069 bytes
5ca562841e37bf1020d3a0ace3e58629b1f2ee39264c030737b3430d76810a9b  F958BEFC-FA62-46C0-A310-370B67FE85C0.jpeg  525068 bytes
ef6987fca9b91ad759b078afd4fcf96bf97f4a171a285605ead103773247f9a1  1C6CC403-139D-4E38-A32D-962198E3D170.jpeg  528183 bytes
fcf69c361e2e56a3ecf2565d571d4bc9021c149c5c6734cdb3cb7962ad831fe5  3393DEA4-8023-4525-BCA6-D3E2782CA288.jpeg  691526 bytes
```

Visible placement:

- the blue indicator is immediately beside J10 in U19/STM32 support
  circuitry;
- the larger green indicator is near U35/U36 support circuitry; and
- the two tiny yellow-green indicators are in two similar transistor,
  ferrite/inductor, and power-conversion areas.

An independent visual reviewer provisionally read the designators as
`DL6`, `DL11`/`DL12`, and `DL5`/`DL8`. Those readings and the proposed
MCU-status/rail-present interpretations are placement-based hypotheses only.
No schematic or electrical measurement currently establishes their function.

## Comparison Protocol

During this run:

1. observe from a safe distance whether each indicator is steady, regularly
   blinking, or irregularly flickering;
2. do not touch the board, SD card, or wiring to improve visibility;
3. record the exact elapsed time of any state change or poweroff;
4. if the run halts, photograph the final indicator state only if this can be
   done without touching powered hardware; and
5. correlate every visible transition with the persistent p4 run log and
   status before treating any LED as a progress or completion signal.

A later normal-boot comparison may use the same camera angles and elapsed-time
checkpoints only after the eMMC backup verifies and that separate boot is
reviewed and authorized. Do not perform a normal boot merely to complete this
comparison.

## Post-Run Correlation

The persistent backup log begins at `10:25:21` and records completion at
`10:39:16`, a runtime of approximately 13 minutes 55 seconds. That completion
precedes the observed all-dark control-board transition at about `T+15m` by
roughly one minute.

The p4 run later passed every status, checksum, gzip, exact decompressed-length,
device-selection, and read-only verification gate. For this exact recovery
image and board, simultaneous extinction of all four control-board indicators
is therefore consistent with the requested post-backup halt. It remains an
observational correlation, not a substitute for inspecting persistent status
and hashes on a future run.

See `notes/oncard-emmc-backup-result-20260726.md`.
