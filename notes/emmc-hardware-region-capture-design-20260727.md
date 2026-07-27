# eMMC Hardware-Region Capture Design — 2026-07-27

## Status

This note specifies the next two recovery stages. The Stage A payload,
host-side tests, and dry-run-first clone installer source now exist. The
installer has passed one exact-clone dry run without writing media. Review its
separate packet:

```text
notes/emmc-hardware-capture-installer-review-20260727.md
```

Independent review of the installer checkpoint passed with no blocking
correction. The immediate reviewed-source repeat dry run also passed and wrote
nothing. The later authorized clone execution passed as recorded below; Pod
power remains a separate authorization gate.

At the time of this design checkpoint, nothing had been installed on the
recovery clone, enabled as a service, run on the Pod, or used to write eMMC.
The later separately authorized Stage A clone installation is recorded in
`notes/emmc-hardware-capture-stage-a-install-result-20260727.md`. The first
authorized Pod run subsequently failed safely at an invalid `lsblk PKNAME`
parent check before reading EXT_CSD or either boot region. The corrected
source and exact failed-state repair review are recorded in
`notes/emmc-hardware-capture-first-run-failure-and-parent-fix-review-20260727.md`.
Independent review passed without correction in
`notes/claude-review-17e472f-disposition-20260727.md`. The correction was
subsequently installed under separate authorization and passed local
read-only verification; see
`notes/emmc-hardware-capture-parent-fix-install-result-20260727.md`.
Independent installed-state review accepted the repair in
`notes/claude-review-f13e919-disposition-20260727.md`. The separately
authorized corrected retry later completed successfully and passes all local
acceptance checks. See
`notes/emmc-hardware-capture-stage-a-success-result-20260727.md`.
Independent result review passed without blocking correction, and the exact
raw result now has verified two-device custody. See
`notes/claude-review-b3d67a7-disposition-20260727.md` and
`notes/emmc-hardware-capture-stage-a-second-copy-result-20260727.md`. Stage A
must not be repeated.

## Why This Stage Exists

The verified `15634268160`-byte image is complete for `/dev/mmcblk2`, the eMMC
user area. The successful recovery boot separately enumerated:

```text
mmcblk2boot0   4194304 bytes
mmcblk2boot1   4194304 bytes
mmcblk2rpmb    4194304 bytes, authenticated character device
```

The user-area image contains U-Boot/SPL material. The completed Stage A result
now establishes that both conventional boot regions are entirely zero and
EXT_CSD enables neither one. The normal boot material for this unit is
therefore in the captured user area.

RPMB is not an ordinary readable block image. Stage A records the RPMB size
reported by EXT_CSD and explicitly does not attempt to dump it.

## Recovery Tooling Check

The mounted recovery rootfs was inspected read-only before choosing an
implementation:

- no `mmc` executable is present;
- `mmc-utils` is absent from the package database;
- Python 3.9 and every imported standard-library component are present,
  including `argparse`, `ctypes`/`_ctypes`, `hashlib`/`_hashlib`, `pathlib`,
  `re`, `stat`, `typing`, and `fcntl`;
- the recovery kernel enables MMC block support and `CONFIG_DEBUG_FS`;
- the completed recovery boot mounted debugfs; but
- upstream Linux 5.4's MMC card debugfs creates only a `state` entry and does
  not expose a raw `ext_csd` file.

Therefore Stage A does not depend on an unverified debugfs path and does not
install the broad, write-capable `mmc-utils` command set.

## Fixed EXT_CSD Reader

`scripts/read_mmc_extcsd.py` implements one operation:

1. require root;
2. require the input to resolve to a whole `/dev/mmcblkN` block device;
3. open that device with `O_RDONLY|O_CLOEXEC`;
4. verify the Linux `mmc_ioc_cmd` ABI is 72 bytes with `data_ptr` at offset
   64 and `MMC_IOC_CMD == 0xc048b300`;
5. issue only `MMC_SEND_EXT_CSD`/CMD8 with:
   - `write_flag=0`;
   - `is_acmd=0`;
   - `arg=0`;
   - flags `0xb5`;
   - one 512-byte data block;
6. reject all-zero, all-`0xff`, malformed, unknown-revision, reserved
   boot-selection, and zero-size responses;
7. create a new mode-`0600` 512-byte evidence file without replacement; and
8. print only a stable decoded summary.

The helper exposes no opcode argument, no generic ioctl interface, no
`MMC_SWITCH`, no write flag, and no boot-region write-enable operation. Its
reviewed source hash is pinned in the Stage A runtime:

```text
caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499
```

Upstream Linux 5.4 requires `CAP_SYS_RAWIO` and a whole block device for this
ioctl. It dispatches `write_flag=0` as an input/read request and
`MMC_DATA_READ`. The vendor kernel may differ. If it rejects an `O_RDONLY`
ioctl, Stage A fails closed and records failure. Changing to `O_RDWR` is not an
automatic fallback and would require new review.

`O_RDONLY` is **not** the write barrier for `MMC_IOC_CMD`. Upstream Linux 5.4
does not inspect the open mode in this ioctl path; a process with
`CAP_SYS_RAWIO` could still submit a write through an `O_RDONLY` descriptor if
it could construct a write command. The reviewed barrier is instead the
helper's closed command construction: it has no opcode parameter,
`write_flag` is hardcoded to zero, CMD8 is the only opcode, there is no
`MMC_SWITCH` or `force_ro` write path, and the exact helper source hash is
pinned by the runtime. Adding a caller-controlled opcode or write flag
invalidates this review even if the helper continues to open the device
`O_RDONLY`.

## Stage A — Read-Only Capture Boot

Runtime source:

- `scripts/capture_emmc_hardware_regions.sh`
- `scripts/read_mmc_extcsd.py`
- `recovery/pod3-emmc-hardware-capture.service`

Tests:

- `tests/test_emmc_hardware_capture_safety.sh`
- `tests/test_read_mmc_extcsd.py`
- `tests/verify_emmc_hardware_capture_systemd.sh`

The systemd test copies the mounted recovery unit graph into a disposable
temporary root, stages the reviewed unit and runtime there, and runs
`systemd-analyze verify` on the resulting `multi-user.target` transaction. It
does not modify the mounted recovery filesystem. During review, restoring the
two rejected `Before=...socket` edges reproduced `Found ordering cycle`; the
corrected unit verifies with no cycle.

### Identity Gates

The runtime requires:

- recovery root is partition 1;
- staging is partition 4 of that same root disk;
- exact recovery-disk and p4 sizes;
- exact p4 number, start sector, sector count, label, UUID, PARTUUID, and
  marker fields;
- exactly one other non-removable MMC device with A/B/cage labels;
- no partition 4 on that eMMC candidate;
- eMMC is not the recovery/staging disk;
- exact user-area size `15634268160` and sector count `30535680`;
- exact `boot0` and `boot1` size `4194304` and sector count `8192`;
- each boot device resolves back to the selected eMMC parent; and
- no eMMC user partition or boot block device is mounted.

### Write Boundary

The only read-write mount is the already-created `POD3STAGE` p4 on the
recovery microSD. All evidence is written there.

Before reading, the runtime applies and verifies the volatile kernel
read-only flag on:

```text
eMMC user area
eMMC p1
eMMC p2
eMMC p3
eMMC boot0
eMMC boot1
```

For `boot0` and `boot1`, it also requires the existing sysfs `force_ro` value
to equal `1`. The runtime only reads this value. It never clears or writes a
`force_ro` attribute.

The runtime contains no `mkfs`, `wipefs`, `blkdiscard`, `fw_setenv`,
`blockdev --setrw`, or `dd ... of=` operation. The only raw-device `dd`
direction is `if=`.

### Capture and Verification

The runtime:

1. records device identity and volatile read-only state;
2. reads and saves 512-byte EXT_CSD evidence, then rereads it and requires
   byte-for-byte and hash equality;
3. cross-checks EXT_CSD user, boot, and RPMB sizes against observed geometry;
4. captures exactly 4 MiB from `boot0`;
5. captures exactly 4 MiB from `boot1`;
6. hashes each saved image;
7. independently rereads each source and requires the source hash to equal the
   saved-file hash;
8. re-verifies all six kernel RO flags and both boot-region `force_ro` values
   after the reads;
9. writes `CAPTURE_COMPLETE`, inventories, persistent log, and status;
10. requires a successful sync and unmount of p4; and
11. requests a clean poweroff on either success or failure.

Success requires `STATUS_SUCCESS` and absence of `STATUS_IN_PROGRESS` and
`STATUS_FAILED`. A poweroff alone is not a success signal.

Stage A is intentionally a blind, IP-network-isolated boot. Recovery Wi-Fi,
networkd, wpa_supplicant, `sshd.socket`, and the networkd D-Bus alias are
masked by the installer, so no interactive IP channel is expected. Diagnosis
is entirely post-hoc from the returned clone's p4 status, log, inventories,
and hashes. The physical runbook must say this explicitly and must not use
missing SSH/network presence as a failure signal.

The recovery image also enables Bluetooth setup, BlueZ/BlueZ-ALSA, and OBEX
paths. Stage A does not mask them, so it must not be described as completely
radio-airgapped. This short capture accepts that bounded exposure: Capybara is
not in the recovery root and the operator will not pair with Bluetooth.
Future access-hardening preparation must inventory and suppress the full
Bluetooth/OBEX activation surface unless a reviewed local function requires
it.

Independent review also found recovery `crond` and `atd` enabled with no
crontabs or jobs, and `systemd-resolved` enabled without a usable network
service. No Stage A change is warranted for those inert paths.

Expected Stage A boot-to-poweroff time is roughly 30–90 seconds. Poweroff
inside about two minutes is consistent with success; only returned p4
artifacts prove it. A run still active after roughly 10 minutes is anomalous
and must be reported before intervention. The earlier 25–70/120-minute timing
policy belongs to the full 15.6 GB user-area backup and does not apply here.

Stage A needs no network. The current recovery root enables
`variscite-wifi.service`, `systemd-networkd.service`/socket, and
`sshd.socket`. Service-unit ordering delays the network services but is not a
complete failure-path privacy control. The capture unit intentionally does not
order itself before socket units: socket units' implicit placement before
`sockets.target` can cycle with a normal service's implicit placement after
`basic.target`. The installer must therefore preserve rollback evidence and
mask those exact recovery-only entry points before enabling Stage A; it must
verify the masks after the clone returns read-only. This does not change the
normal eMMC slots.

Expected output is under:

```text
POD3STAGE/eight-pod3-hardware-region-capture/<timestamp>-<nonce>/
```

Core artifacts:

```text
STATUS_SUCCESS
CAPTURE_COMPLETE
ext_csd.bin
ext_csd.bin.sha256
ext_csd-summary.txt
ext_csd-source-reread.txt
boot0.bin
boot0.bin.sha256
boot0-source-reread.txt
boot1.bin
boot1.bin.sha256
boot1-source-reread.txt
emmc-kernel-readonly.txt
emmc-kernel-readonly-after.txt
emmc-hardware-regions.txt
run.log
dmesg.txt
```

## Stage B — First eMMC Hardening Write

Stage B is deliberately not combined with Stage A. It is not implemented or
authorized at this checkpoint.

Before Stage B may make its first eMMC write, it must fail closed unless all
of these hold:

1. Stage A has exactly one reviewed successful run alongside the pinned
   historical failed run. The successful run has `STATUS_SUCCESS`, no
   competing status marker, valid `CAPTURE_COMPLETE`, valid hashes, and
   source-reread matches. Its identity is established by the complete
   nonce-suffixed directory name and contents, not RTC timestamp ordering.
2. The original user-area image and cage archive on the attached verified
   backup target pass their portable SHA-256 files; the compressed image and
   cage archive pass `gzip -t`.
3. The access-repair recovery payload is already installed, disabled by
   default, independently reviewed, and bounded to the intended access files.
4. The exact owner root-capability policy has been chosen.
5. The owner public key and intended Wi-Fi/NTP inputs are supplied outside
   the repository; no private key, PSK, device image, or device identity is
   committed.
6. p3 remains unmounted and kernel read-only. `persistent-manager.service`
   and `persistent.mount` are suppressed; suppressing only the mount is
   insufficient because `persistent-manager.sh` itself can fsck and reformat
   p3.
7. `boot0`, `boot1`, and every region not intentionally being edited remain
   kernel read-only; `force_ro` is never cleared.
8. A and B are edited and verified in the same offline pass with per-slot
   before/after hashes and rollback files.
9. `frank.service` is masked for first owner-access boot so no unreviewed MCU
   version check can flash Frozen or Sensor.
10. NetworkManager's keyfile path is redirected from p3 to
    `/etc/NetworkManager/system-connections/`, and exactly one intended
    permanent-MAC profile is installed.
11. The SSID-less open wpa_supplicant profile, stock egress/update/
    provisioning services, defibrillator reboot loop, and thermal actuation
    services are neutralized according to the per-slot enablement manifests.

Stage B should mount only one intended rootfs at a time and should restore
kernel read-only state and unmount on every exit path. Its write surface and
rollback operation require their own independent review.

## Remaining Work Before a Capture Boot

1. Independently review the installer, runtime, unit, helper, and tests.
2. Apply and reverify any required correction.
3. Repeat the exact-clone dry run from the reviewed source state.
4. Obtain explicit authorization for the clone write.
5. Prove the installed files are byte-identical to reviewed sources.
6. Prove the completed full-backup unit is disabled and only Stage A enabled.
7. Prove recovery Wi-Fi, networkd, wpa_supplicant, SSH socket, and networkd's
   D-Bus alias are masked with rollback evidence.
8. Recheck factory-reset masking and the recovery fstab cage line.
9. Only after post-write verification, create a physical runbook and request
   separate authorization for Pod power.

## Review Questions

1. Does the Python structure and ioctl request exactly match Linux's
   `mmc_ioc_cmd` ABI on this 64-bit recovery image?
2. Is fixed CMD8 with `write_flag=0`, `arg=0`, flags `0xb5`, and one 512-byte
   block a complete read-only EXT_CSD transaction?
3. Does the helper have any reachable generic/write command surface?
4. Does Stage A identify p4, eMMC, `boot0`, and `boot1` without ambiguous
   suffix-only selection?
5. Can any runtime path mount an eMMC filesystem or make an eMMC region
   writable?
6. Are `force_ro`, size, source-reread, status, unmount, and finalizer checks
   complete on success and failure?
7. Is RPMB correctly bounded as recorded-but-not-imaged?
8. Are the Stage B prerequisites sufficient before the first eMMC write?

## Primary References

- Linux 5.4 MMC ioctl UAPI:
  <https://github.com/torvalds/linux/blob/v5.4/include/uapi/linux/mmc/ioctl.h>
- Linux 5.4 MMC block ioctl path:
  <https://github.com/torvalds/linux/blob/v5.4/drivers/mmc/core/block.c>
- Linux 5.4 MMC debugfs implementation:
  <https://github.com/torvalds/linux/blob/v5.4/drivers/mmc/core/debugfs.c>
- `mmc-utils` reference implementation, locally checked at commit
  `fe403fb97824395c7e02ffb6cdae9dffb03f8a47`:
  <https://git.kernel.org/pub/scm/utils/mmc/mmc-utils.git/>
