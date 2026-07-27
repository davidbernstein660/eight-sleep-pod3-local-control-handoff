#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/prepare_emmc_hardware_capture.sh \
    --target /dev/sdX \
    --mount-a /mnt/podA \
    --cage-mount /mnt/podCage \
    --stage-mount /mnt/podStage \
    --sentinel-token 20260701T084019Z_2a1b2995

  sudo scripts/prepare_emmc_hardware_capture.sh ... \
    --execute --i-understand-this-writes-to-clone

Purpose:
  Prepare only partition A of the exact modified recovery clone for the
  separately reviewed, read-only eMMC EXT_CSD/boot0/boot1 capture boot, or
  replace only the exact failed-v1 runtime after its reviewed PKNAME failure.

Default is dry-run. The execute mode writes only recovery-clone partition 1:
  - installs the fixed capture runtime, fixed EXT_CSD helper, and service;
  - disables the completed backup service;
  - masks recovery networking, Wi-Fi, and SSH entry points; and
  - enables the capture service.

For the exact reviewed failed-v1 state, execute mode preserves the failure
evidence and replaces only the capture runtime. It does not reinstall or
change the helper, unit, masks, wants links, or fstab.

It never writes the Pod eMMC, clone partition table, clone p2/p3/p4, backup
artifacts, Wi-Fi credentials, or owner SSH material.

Options:
  --target DEV                         Exact whole-disk recovery clone
  --mount-a DIR                        Clone partition A, mounted ro,norecovery
  --cage-mount DIR                     Clone cage, mounted ro,norecovery
  --stage-mount DIR                    Clone p4, mounted ro,norecovery
  --sentinel-token TOKEN               Existing CLONE_TOKEN_TOKEN in cage
  --execute                            Actually modify clone partition A
  --i-understand-this-writes-to-clone  Required with --execute
  -h, --help                           Show help
USAGE
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

log() {
  echo "[prepare-hardware-capture] $*"
}

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET=""
MOUNT_A="/mnt/podA"
CAGE_MOUNT="/mnt/podCage"
STAGE_MOUNT="/mnt/podStage"
SENTINEL_TOKEN=""
EXECUTE=0
ACK=0
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

CLONE_DISK_BYTES="63864569856"
CLONE_DISK_ID="0x51a45943"

P1_START_SECTORS="16384"
P1_SECTORS="12787712"
P1_BYTES="6547308544"
P1_LABEL="A"
P1_UUID="83f23f83-4434-403f-9c23-978a11d92701"
P1_PARTUUID="51a45943-01"

P2_START_SECTORS="12804096"
P2_SECTORS="12791808"
P2_BYTES="6549405696"
P2_LABEL="B"
P2_UUID="87346857-ec71-4c82-a76a-f006435fda24"
P2_PARTUUID="51a45943-02"

P3_START_SECTORS="25595904"
P3_SECTORS="909312"
P3_BYTES="465567744"
P3_LABEL="cage"
P3_UUID="ef342582-9025-463a-ad78-65f588bbbf65"
P3_PARTUUID="51a45943-03"

P4_START_SECTORS="26505216"
P4_SECTORS="98230272"
P4_BYTES="50293899264"
P4_LABEL="POD3STAGE"
P4_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"
P4_PARTUUID="51a45943-04"
P4_MARKER="POD3_ONCARD_STAGE_TARGET_OK"
P4_MIN_FREE_BYTES="33554432"

SAFE_FSTAB_SHA256="9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8"
BACKUP_RUNTIME_SHA256="869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579"
BACKUP_UNIT_SHA256="0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969"

CAPTURE_RUNTIME_SOURCE="$REPO_ROOT/scripts/capture_emmc_hardware_regions.sh"
EXTCSD_HELPER_SOURCE="$REPO_ROOT/scripts/read_mmc_extcsd.py"
CAPTURE_UNIT_SOURCE="$REPO_ROOT/recovery/pod3-emmc-hardware-capture.service"
CAPTURE_RUNTIME_SHA256="0a6b830a3492094f89c4dc60763e165135ff009d9a459f24d400a7b070d78f40"
CAPTURE_RUNTIME_FAILED_V1_SHA256="6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb"
EXTCSD_HELPER_SHA256="caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499"
CAPTURE_UNIT_SHA256="4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203"

FAILED_PARENT_V1_RUN_NAME="20210324T102521Z-118d9cc2"
FAILED_PARENT_V1_STATUS_SHA256="f8056ec50b3773a3d88086420d3b7b0d88979ac24eabe588ab1fcec7282c12c2"
FAILED_PARENT_V1_LOG_SHA256="8f33b7449102e0a61884486bbf1e496b0a5cb6764efe7362e66aef5f1fe8cefa"
FAILED_PARENT_V1_RO_SHA256="4212898b28d4e3553599382b4ea7a650a703d2002f28bd887d7c6c66e3bb84b9"
EMPTY_SHA256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

declare -A STOCK_UNIT_SHA256=(
  [variscite-wifi.service]="0229356f0adabb669440c609072163d9b3518f3cbc91254fc0796eb5d0e0733f"
  [systemd-networkd.service]="61c28e6e2902b6b33c4bdf5fffe41c65c8fe187e58f043d77bba6179956ed426"
  [systemd-networkd.socket]="1008c98aa80cd744917b106c83643fac82c7ce6f8967f30ceae71af7543b643f"
  [wpa_supplicant.service]="f219bada866581b8905bbde0438ddddec1676cba8b394d1d65b43b170a60c603"
  [sshd.socket]="01dd735688fc7f87af4161aeb5205aff38f235e6249448f370ebd05393ab7ba3"
)
MASK_UNITS=(
  variscite-wifi.service
  systemd-networkd.service
  systemd-networkd.socket
  wpa_supplicant.service
  sshd.socket
)
NETWORKD_DBUS_ALIAS="dbus-org.freedesktop.network1.service"
NETWORKD_DBUS_ALIAS_TARGET="/lib/systemd/system/systemd-networkd.service"

P1=""
P2=""
P3=""
P4=""
TARGET_BLOCK_RW_BY_US=0
P1_BLOCK_RW_BY_US=0
P1_MOUNT_RW_BY_US=0

cleanup() {
  local rc=$?
  local cleanup_failed=0
  local device options

  trap - EXIT
  set +e

  if [[ "$P1_MOUNT_RW_BY_US" -eq 1 ]] && mountpoint -q "$MOUNT_A"; then
    sync
    if ! mount -o remount,ro,noload "$MOUNT_A"; then
      echo "CRITICAL: failed to remount clone partition A read-only" >&2
      cleanup_failed=1
    fi
    options="$(findmnt -n -o OPTIONS --target "$MOUNT_A" 2>/dev/null || true)"
    if [[ ",$options," != *,ro,* ]]; then
      echo "CRITICAL: clone partition A is not mounted read-only after cleanup" >&2
      cleanup_failed=1
    fi
    P1_MOUNT_RW_BY_US=0
  fi

  if [[ "$P1_BLOCK_RW_BY_US" -eq 1 && -b "$P1" ]]; then
    if ! blockdev --setro "$P1"; then
      echo "CRITICAL: failed to restore clone partition A kernel RO flag" >&2
      cleanup_failed=1
    fi
    if [[ "$(blockdev --getro "$P1" 2>/dev/null || true)" != "1" ]]; then
      echo "CRITICAL: clone partition A kernel RO flag is not set after cleanup" >&2
      cleanup_failed=1
    fi
    P1_BLOCK_RW_BY_US=0
  fi

  if [[ "$TARGET_BLOCK_RW_BY_US" -eq 1 && -b "$TARGET" ]]; then
    for device in "$P1" "$P2" "$P3" "$P4"; do
      [[ -b "$device" ]] || continue
      if ! blockdev --setro "$device"; then
        echo "CRITICAL: failed to restore partition kernel RO flag: $device" >&2
        cleanup_failed=1
      fi
    done
    if ! blockdev --setro "$TARGET"; then
      echo "CRITICAL: failed to restore whole clone disk kernel RO flag" >&2
      cleanup_failed=1
    fi
    if [[ "$(blockdev --getro "$TARGET" 2>/dev/null || true)" != "1" ]]; then
      echo "CRITICAL: whole clone disk kernel RO flag is not set after cleanup" >&2
      cleanup_failed=1
    fi
    for device in "$P1" "$P2" "$P3" "$P4"; do
      [[ -b "$device" ]] || continue
      if [[ "$(blockdev --getro "$device" 2>/dev/null || true)" != "1" ]]; then
        echo "CRITICAL: partition kernel RO flag is not set after cleanup: $device" >&2
        cleanup_failed=1
      fi
    done
    TARGET_BLOCK_RW_BY_US=0
  fi

  if [[ "$cleanup_failed" -ne 0 ]]; then
    rc=1
  fi
  exit "$rc"
}
trap cleanup EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      TARGET="${2:-}"
      shift 2
      ;;
    --mount-a)
      MOUNT_A="${2:-}"
      shift 2
      ;;
    --cage-mount)
      CAGE_MOUNT="${2:-}"
      shift 2
      ;;
    --stage-mount)
      STAGE_MOUNT="${2:-}"
      shift 2
      ;;
    --sentinel-token)
      SENTINEL_TOKEN="${2:-}"
      shift 2
      ;;
    --execute)
      EXECUTE=1
      shift
      ;;
    --i-understand-this-writes-to-clone)
      ACK=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "unknown argument: $1"
      ;;
  esac
done

[[ "$EUID" -eq 0 ]] \
  || die "run as root so mount and block-device checks are authoritative"
[[ -n "$TARGET" ]] || die "--target is required"
[[ -n "$SENTINEL_TOKEN" ]] || die "--sentinel-token is required"
[[ "$SENTINEL_TOKEN" =~ ^[A-Za-z0-9._-]+$ ]] \
  || die "sentinel token contains unsafe characters"
[[ -d "$MOUNT_A" ]] || die "partition-A mount directory is missing: $MOUNT_A"
[[ -d "$CAGE_MOUNT" ]] || die "cage mount directory is missing: $CAGE_MOUNT"
[[ -d "$STAGE_MOUNT" ]] || die "stage mount directory is missing: $STAGE_MOUNT"
if [[ "$EXECUTE" -eq 1 && "$ACK" -ne 1 ]]; then
  die "--execute requires --i-understand-this-writes-to-clone"
fi

TARGET="$(readlink -f "$TARGET")"
[[ -b "$TARGET" ]] || die "target is not a block device: $TARGET"
[[ "$(lsblk -ndo TYPE "$TARGET")" == "disk" ]] \
  || die "target must be a whole disk: $TARGET"

part_path() {
  local disk="$1"
  local number="$2"
  if [[ "$disk" =~ [0-9]$ ]]; then
    printf '%sp%s\n' "$disk" "$number"
  else
    printf '%s%s\n' "$disk" "$number"
  fi
}

sha256_of() {
  sha256sum "$1" | awk '{print $1}'
}

label_of() {
  blkid -s LABEL -o value "$1" 2>/dev/null || true
}

uuid_of() {
  blkid -s UUID -o value "$1" 2>/dev/null || true
}

partuuid_of() {
  blkid -s PARTUUID -o value "$1" 2>/dev/null || true
}

partition_parent_disk() {
  local part="$1"
  local parents=()
  mapfile -t parents < <(
    lsblk -no PKNAME "$part" 2>/dev/null | awk 'NF { print "/dev/" $1 }'
  )
  [[ "${#parents[@]}" -eq 1 ]] \
    || die "expected one parent for $part, found ${#parents[@]}"
  readlink -f "${parents[0]}"
}

partition_number_of() {
  local name file value
  name="$(basename "$(readlink -f "$1")")"
  file="/sys/class/block/$name/partition"
  [[ -r "$file" ]] || die "partition-number metadata is missing for $1"
  value="$(tr -d '[:space:]' < "$file")"
  [[ "$value" =~ ^[0-9]+$ ]] || die "invalid partition number for $1"
  printf '%s\n' "$value"
}

partition_sysfs_value() {
  local name file value
  name="$(basename "$(readlink -f "$1")")"
  file="/sys/class/block/$name/$2"
  [[ -r "$file" ]] || die "sysfs $2 metadata is missing for $1"
  value="$(tr -d '[:space:]' < "$file")"
  [[ "$value" =~ ^[0-9]+$ ]] || die "invalid sysfs $2 value for $1"
  printf '%s\n' "$value"
}

count_label() {
  blkid -t "LABEL=$1" -o device 2>/dev/null | wc -l
}

triad_count() {
  local count=0
  local sysdisk disk p1 p2 p3

  for sysdisk in /sys/block/*; do
    disk="/dev/$(basename "$sysdisk")"
    [[ -b "$disk" ]] || continue
    case "$(basename "$disk")" in
      loop*|ram*|sr*) continue ;;
    esac
    p1="$(part_path "$disk" 1)"
    p2="$(part_path "$disk" 2)"
    p3="$(part_path "$disk" 3)"
    if [[ -b "$p1" && -b "$p2" && -b "$p3" ]] \
      && [[ "$(label_of "$p1")" == "A" ]] \
      && [[ "$(label_of "$p2")" == "B" ]] \
      && [[ "$(label_of "$p3")" == "cage" ]]; then
      count=$((count + 1))
    fi
  done
  printf '%s\n' "$count"
}

require_hash() {
  local path="$1"
  local expected="$2"
  [[ -f "$path" && ! -L "$path" ]] \
    || die "required regular file is missing: $path"
  [[ "$(sha256_of "$path")" == "$expected" ]] \
    || die "unexpected SHA-256 for $path"
}

require_exact_mount() {
  local device="$1"
  local target="$2"
  local sources=()
  local mounted_source options

  mapfile -t sources < <(
    findmnt -rn -S "$device" -o TARGET 2>/dev/null | awk 'NF'
  )
  [[ "${#sources[@]}" -eq 1 && "${sources[0]}" == "$target" ]] \
    || die "$device must be mounted exactly once at $target"
  mounted_source="$(findmnt -n -o SOURCE --target "$target" 2>/dev/null || true)"
  mounted_source="$(readlink -f "$mounted_source" 2>/dev/null || true)"
  [[ "$mounted_source" == "$device" ]] \
    || die "$target is mounted from $mounted_source, expected $device"
  options="$(findmnt -n -o OPTIONS --target "$target")"
  [[ ",$options," == *,ro,* ]] || die "$target must be mounted read-only"
  [[ ",$options," == *,norecovery,* ]] \
    || die "$target must be mounted with norecovery/noload"
}

require_partition() {
  local device="$1"
  local number="$2"
  local start="$3"
  local sectors="$4"
  local bytes="$5"
  local label="$6"
  local uuid="$7"
  local partuuid="$8"

  [[ -b "$device" ]] || die "partition is missing: $device"
  [[ "$(partition_parent_disk "$device")" == "$TARGET" ]] \
    || die "$device does not belong to $TARGET"
  [[ "$(partition_number_of "$device")" == "$number" ]] \
    || die "$device is not partition $number"
  [[ "$(partition_sysfs_value "$device" start)" == "$start" ]] \
    || die "$device start sector is not $start"
  [[ "$(partition_sysfs_value "$device" size)" == "$sectors" ]] \
    || die "$device sector count is not $sectors"
  [[ "$(blockdev --getsize64 "$device")" == "$bytes" ]] \
    || die "$device byte size is not $bytes"
  [[ "$(blkid -s TYPE -o value "$device" 2>/dev/null || true)" == "ext4" ]] \
    || die "$device is not ext4"
  [[ "$(label_of "$device")" == "$label" ]] \
    || die "$device label is not $label"
  [[ "$(uuid_of "$device")" == "$uuid" ]] \
    || die "$device UUID is not $uuid"
  [[ "$(partuuid_of "$device")" == "$partuuid" ]] \
    || die "$device PARTUUID is not $partuuid"
}

require_kernel_ro() {
  local device
  for device in "$TARGET" "$P1" "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
      || die "kernel read-only flag is not set on $device"
  done
}

validate_target() {
  local target_parts=()
  local mounted_p2 p1_filesystem_state

  P1="$(part_path "$TARGET" 1)"
  P2="$(part_path "$TARGET" 2)"
  P3="$(part_path "$TARGET" 3)"
  P4="$(part_path "$TARGET" 4)"

  [[ "$(blockdev --getsize64 "$TARGET")" == "$CLONE_DISK_BYTES" ]] \
    || die "target byte size is not the exact reviewed clone size"
  [[ "$(sfdisk --disk-id "$TARGET" 2>/dev/null)" == "$CLONE_DISK_ID" ]] \
    || die "target DOS disk ID is not $CLONE_DISK_ID"

  mapfile -t target_parts < <(
    lsblk -nrpo NAME,TYPE "$TARGET" | awk '$2 == "part" { print $1 }'
  )
  [[ "${#target_parts[@]}" -eq 4 ]] \
    || die "target must have exactly four partitions"

  require_partition "$P1" 1 "$P1_START_SECTORS" "$P1_SECTORS" "$P1_BYTES" \
    "$P1_LABEL" "$P1_UUID" "$P1_PARTUUID"
  require_partition "$P2" 2 "$P2_START_SECTORS" "$P2_SECTORS" "$P2_BYTES" \
    "$P2_LABEL" "$P2_UUID" "$P2_PARTUUID"
  require_partition "$P3" 3 "$P3_START_SECTORS" "$P3_SECTORS" "$P3_BYTES" \
    "$P3_LABEL" "$P3_UUID" "$P3_PARTUUID"
  require_partition "$P4" 4 "$P4_START_SECTORS" "$P4_SECTORS" "$P4_BYTES" \
    "$P4_LABEL" "$P4_UUID" "$P4_PARTUUID"

  [[ "$(triad_count)" == "1" ]] \
    || die "expected exactly one attached A/B/cage triad"
  [[ "$(count_label A)" == "1" ]] || die "expected exactly one label A"
  [[ "$(count_label B)" == "1" ]] || die "expected exactly one label B"
  [[ "$(count_label cage)" == "1" ]] || die "expected exactly one label cage"
  [[ "$(count_label POD3STAGE)" == "1" ]] \
    || die "expected exactly one label POD3STAGE"

  require_exact_mount "$P1" "$MOUNT_A"
  require_exact_mount "$P3" "$CAGE_MOUNT"
  require_exact_mount "$P4" "$STAGE_MOUNT"
  mounted_p2="$(findmnt -rn -S "$P2" -o TARGET 2>/dev/null || true)"
  [[ -z "$mounted_p2" ]] || die "clone partition B must remain unmounted"
  p1_filesystem_state="$(
    dumpe2fs -h "$P1" 2>/dev/null \
      | sed -n 's/^Filesystem state:[[:space:]]*//p'
  )"
  [[ "$p1_filesystem_state" == "clean" ]] \
    || die "clone partition A filesystem state is not clean"
  require_kernel_ro
}

validate_sentinel() {
  local sentinel="$CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
  [[ -f "$sentinel" ]] || die "clone sentinel is missing: $sentinel"
  [[ "$(sed -n 's/^token=//p' "$sentinel")" == "$SENTINEL_TOKEN" ]] \
    || die "clone sentinel token mismatch"
  [[ "$(sed -n 's/^target_size_bytes=//p' "$sentinel")" == "$CLONE_DISK_BYTES" ]] \
    || die "clone sentinel disk-size mismatch"
  [[ "$(sed -n 's/^part1_uuid=//p' "$sentinel")" == "$P1_UUID" ]] \
    || die "clone sentinel p1 UUID mismatch"
  [[ "$(sed -n 's/^part2_uuid=//p' "$sentinel")" == "$P2_UUID" ]] \
    || die "clone sentinel p2 UUID mismatch"
  [[ "$(sed -n 's/^part3_uuid=//p' "$sentinel")" == "$P3_UUID" ]] \
    || die "clone sentinel p3 UUID mismatch"
  [[ "$(sed -n 's/^purpose=//p' "$sentinel")" == \
    "identify-byte-identical-working-clone" ]] \
    || die "clone sentinel purpose mismatch"
}

validate_stage_marker() {
  local marker="$STAGE_MOUNT/$P4_MARKER"
  local available

  [[ -f "$marker" ]] || die "stage marker is missing: $marker"
  [[ "$(sed -n 's/^partition_number=//p' "$marker")" == "4" ]] \
    || die "stage marker partition-number mismatch"
  [[ "$(sed -n 's/^partition_bytes=//p' "$marker")" == "$P4_BYTES" ]] \
    || die "stage marker byte-size mismatch"
  [[ "$(sed -n 's/^label=//p' "$marker")" == "$P4_LABEL" ]] \
    || die "stage marker label mismatch"
  [[ "$(sed -n 's/^uuid=//p' "$marker")" == "$P4_UUID" ]] \
    || die "stage marker UUID mismatch"
  [[ "$(sed -n 's/^partuuid=//p' "$marker")" == "$P4_PARTUUID" ]] \
    || die "stage marker PARTUUID mismatch"
  available="$(df -B1 --output=avail "$STAGE_MOUNT" | awk 'NR == 2 {print $1}')"
  [[ "$available" =~ ^[0-9]+$ && "$available" -ge "$P4_MIN_FREE_BYTES" ]] \
    || die "stage partition has less than $P4_MIN_FREE_BYTES bytes free"
  if [[ -d "$STAGE_MOUNT/eight-pod3-hardware-region-capture" ]] \
    && find "$STAGE_MOUNT/eight-pod3-hardware-region-capture" \
      -name STATUS_IN_PROGRESS -print -quit | grep -q .; then
    die "an unfinished Stage A capture directory already exists"
  fi
}

validate_failed_parent_v1_evidence() {
  local parent="$STAGE_MOUNT/eight-pod3-hardware-region-capture"
  local run_dir="$parent/$FAILED_PARENT_V1_RUN_NAME"
  local runs=() entries=()

  [[ -d "$parent" ]] \
    || die "expected failed Stage A capture parent is missing: $parent"
  mapfile -t runs < <(
    find "$parent" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort
  )
  [[ "${#runs[@]}" -eq 1 && "${runs[0]}" == "$FAILED_PARENT_V1_RUN_NAME" ]] \
    || die "failed Stage A evidence set is not the exact reviewed single run"

  mapfile -t entries < <(
    find "$run_dir" -mindepth 1 -maxdepth 1 -printf '%f:%y\n' | sort
  )
  [[ "${#entries[@]}" -eq 4 \
    && "${entries[0]}" == "STATUS_FAILED:f" \
    && "${entries[1]}" == "emmc-hardware-regions.txt:f" \
    && "${entries[2]}" == "emmc-kernel-readonly.txt:f" \
    && "${entries[3]}" == "run.log:f" ]] \
    || die "failed Stage A run does not contain the exact reviewed file set"

  require_hash "$run_dir/STATUS_FAILED" "$FAILED_PARENT_V1_STATUS_SHA256"
  require_hash "$run_dir/run.log" "$FAILED_PARENT_V1_LOG_SHA256"
  require_hash \
    "$run_dir/emmc-kernel-readonly.txt" "$FAILED_PARENT_V1_RO_SHA256"
  require_hash "$run_dir/emmc-hardware-regions.txt" "$EMPTY_SHA256"

  for path in \
    "$run_dir/STATUS_SUCCESS" \
    "$run_dir/STATUS_IN_PROGRESS" \
    "$run_dir/CAPTURE_COMPLETE" \
    "$run_dir/ext_csd.bin" \
    "$run_dir/boot0.bin" \
    "$run_dir/boot1.bin"; do
    [[ ! -e "$path" && ! -L "$path" ]] \
      || die "unexpected artifact exists in reviewed failed Stage A run: $path"
  done
}

validate_safe_recovery_state() {
  local fstab="$MOUNT_A/etc/fstab"
  local factory_mask="$MOUNT_A/etc/systemd/system/factory-reset.service"
  local factory_wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/factory-reset.service"
  local cage_lines

  require_hash "$fstab" "$SAFE_FSTAB_SHA256"
  cage_lines="$(
    awk '
      $1 == "/dev/mmcblk2p3" {
        count++
        if ($2 == "/cage" && $3 == "ext4" && $4 == "noauto,ro,noload" &&
            $5 == "0" && $6 == "0" && NF == 6) {
          good++
        }
      }
      END { print count ":" good }
    ' "$fstab"
  )"
  [[ "$cage_lines" == "1:1" ]] \
    || die "recovery eMMC cage fstab entry is not exactly noauto,ro,noload 0 0"
  [[ -L "$factory_mask" && "$(readlink "$factory_mask")" == "/dev/null" ]] \
    || die "factory-reset.service is not masked"
  [[ ! -e "$factory_wants" && ! -L "$factory_wants" ]] \
    || die "factory-reset.service wants link unexpectedly exists"
}

validate_reviewed_sources() {
  local unit

  require_hash "$CAPTURE_RUNTIME_SOURCE" "$CAPTURE_RUNTIME_SHA256"
  require_hash "$EXTCSD_HELPER_SOURCE" "$EXTCSD_HELPER_SHA256"
  require_hash "$CAPTURE_UNIT_SOURCE" "$CAPTURE_UNIT_SHA256"
  bash -n "$CAPTURE_RUNTIME_SOURCE" \
    || die "reviewed capture runtime fails bash syntax validation"
  PYTHONDONTWRITEBYTECODE=1 python3 -c \
    'import ast, pathlib, sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), filename=sys.argv[1])' \
    "$EXTCSD_HELPER_SOURCE" \
    || die "reviewed EXT_CSD helper fails Python syntax validation"
  bash "$REPO_ROOT/tests/test_emmc_hardware_capture_safety.sh" \
    || die "capture safety test failed"
  bash "$REPO_ROOT/tests/test_mmc_hardware_region_identity.sh" \
    || die "MMC hardware-region identity fixture tests failed"
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q \
    "$REPO_ROOT/tests/test_read_mmc_extcsd.py" \
    || die "EXT_CSD helper tests failed"
  bash "$REPO_ROOT/tests/verify_emmc_hardware_capture_systemd.sh" "$MOUNT_A" \
    || die "capture unit failed recovery systemd-graph verification"

  for unit in "${MASK_UNITS[@]}"; do
    require_hash "$MOUNT_A/lib/systemd/system/$unit" \
      "${STOCK_UNIT_SHA256[$unit]}"
  done
}

is_exact_dev_null_mask() {
  [[ -L "$1" && "$(readlink "$1")" == "/dev/null" ]]
}

has_mode_owner() {
  [[ -f "$1" && ! -L "$1" && "$(stat -c '%a:%u:%g' "$1")" == "$2" ]]
}

capture_state() {
  local runtime="$MOUNT_A/opt/eight-local/bin/capture_emmc_hardware_regions.sh"
  local helper="$MOUNT_A/opt/eight-local/bin/read_mmc_extcsd.py"
  local unit="$MOUNT_A/etc/systemd/system/pod3-emmc-hardware-capture.service"
  local capture_wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-emmc-hardware-capture.service"
  local backup_runtime="$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh"
  local backup_unit="$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service"
  local backup_wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service"
  local networkd_alias="$MOUNT_A/etc/systemd/system/$NETWORKD_DBUS_ALIAS"
  local path mask_count=0 absent_mask_count=0
  local alias_masked=0 alias_stock=0
  local runtime_identity=0 runtime_failed_v1_identity=0
  local helper_identity=0 unit_identity=0 prepared_common=0
  local backup_links=() backup_text_refs=() capture_links=()

  require_hash "$backup_runtime" "$BACKUP_RUNTIME_SHA256"
  require_hash "$backup_unit" "$BACKUP_UNIT_SHA256"
  mapfile -t backup_links < <(
    find "$MOUNT_A/etc/systemd/system" "$MOUNT_A/lib/systemd/system" \
      -type l -lname '*pod3-recovery-backup.service' -print
  )
  mapfile -t capture_links < <(
    find "$MOUNT_A/etc/systemd/system" "$MOUNT_A/lib/systemd/system" \
      -type l -lname '*pod3-emmc-hardware-capture.service' -print
  )
  mapfile -t backup_text_refs < <(
    find "$MOUNT_A/etc/systemd/system" "$MOUNT_A/lib/systemd/system" \
      -type f -exec grep -Il 'pod3-recovery-backup\.service' {} + 2>/dev/null
  )
  [[ "${#backup_text_refs[@]}" -eq 0 ]] \
    || die "unexpected textual dependency on completed backup unit"

  for path in \
    "$runtime" \
    "$helper" \
    "$unit" \
    "$capture_wants"; do
    if [[ ! -e "$path" && ! -L "$path" ]]; then
      :
    elif [[ "$path" == "$runtime" ]] \
      && [[ -f "$path" && "$(sha256_of "$path")" == "$CAPTURE_RUNTIME_SHA256" ]]; then
      :
    elif [[ "$path" == "$runtime" ]] \
      && [[ -f "$path" \
      && "$(sha256_of "$path")" == "$CAPTURE_RUNTIME_FAILED_V1_SHA256" ]]; then
      :
    elif [[ "$path" == "$helper" ]] \
      && [[ -f "$path" && "$(sha256_of "$path")" == "$EXTCSD_HELPER_SHA256" ]]; then
      :
    elif [[ "$path" == "$unit" ]] \
      && [[ -f "$path" && "$(sha256_of "$path")" == "$CAPTURE_UNIT_SHA256" ]]; then
      :
    elif [[ "$path" == "$capture_wants" ]] \
      && [[ -L "$path" && "$(readlink "$path")" == \
        "../pod3-emmc-hardware-capture.service" ]]; then
      :
    else
      die "unexpected existing Stage A path: $path"
    fi
  done

  for path in "${MASK_UNITS[@]}"; do
    path="$MOUNT_A/etc/systemd/system/$path"
    if is_exact_dev_null_mask "$path"; then
      mask_count=$((mask_count + 1))
    elif [[ ! -e "$path" && ! -L "$path" ]]; then
      absent_mask_count=$((absent_mask_count + 1))
    else
      die "unexpected recovery unit override: $path"
    fi
  done

  if is_exact_dev_null_mask "$networkd_alias"; then
    alias_masked=1
  elif [[ -L "$networkd_alias" \
    && "$(readlink "$networkd_alias")" == "$NETWORKD_DBUS_ALIAS_TARGET" ]]; then
    alias_stock=1
  else
    die "unexpected networkd D-Bus alias state: $networkd_alias"
  fi

  if [[ -f "$runtime" && "$(sha256_of "$runtime")" == "$CAPTURE_RUNTIME_SHA256" ]] \
    && has_mode_owner "$runtime" "755:0:0"; then
    runtime_identity=1
  fi
  if [[ -f "$runtime" \
    && "$(sha256_of "$runtime")" == "$CAPTURE_RUNTIME_FAILED_V1_SHA256" ]] \
    && has_mode_owner "$runtime" "755:0:0"; then
    runtime_failed_v1_identity=1
  fi
  if [[ -f "$helper" && "$(sha256_of "$helper")" == "$EXTCSD_HELPER_SHA256" ]] \
    && has_mode_owner "$helper" "755:0:0"; then
    helper_identity=1
  fi
  if [[ -f "$unit" && "$(sha256_of "$unit")" == "$CAPTURE_UNIT_SHA256" ]] \
    && has_mode_owner "$unit" "644:0:0"; then
    unit_identity=1
  fi

  if [[ ! -e "$runtime" && ! -L "$runtime" \
    && ! -e "$helper" && ! -L "$helper" \
    && ! -e "$unit" && ! -L "$unit" \
    && ! -e "$capture_wants" && ! -L "$capture_wants" \
    && -L "$backup_wants" \
    && "$(readlink "$backup_wants")" == "../pod3-recovery-backup.service" \
    && "${#backup_links[@]}" -eq 1 \
    && "${backup_links[0]}" == "$backup_wants" \
    && "${#capture_links[@]}" -eq 0 \
    && "$absent_mask_count" -eq "${#MASK_UNITS[@]}" \
    && "$alias_stock" -eq 1 ]]; then
    printf '%s\n' "unprepared"
    return 0
  fi

  if [[ "$helper_identity" -eq 1 \
    && "$unit_identity" -eq 1 \
    && -L "$capture_wants" \
    && "$(readlink "$capture_wants")" == \
      "../pod3-emmc-hardware-capture.service" \
    && ! -e "$backup_wants" && ! -L "$backup_wants" \
    && "${#backup_links[@]}" -eq 0 \
    && "${#capture_links[@]}" -eq 1 \
    && "${capture_links[0]}" == "$capture_wants" \
    && "$mask_count" -eq "${#MASK_UNITS[@]}" \
    && "$alias_masked" -eq 1 ]]; then
    prepared_common=1
  fi

  if [[ "$runtime_identity" -eq 1 && "$prepared_common" -eq 1 ]]; then
    printf '%s\n' "prepared"
    return 0
  fi

  if [[ "$runtime_failed_v1_identity" -eq 1 \
    && "$prepared_common" -eq 1 ]]; then
    printf '%s\n' "prepared-parent-v1-failed"
    return 0
  fi

  die "clone is in a mixed Stage A preparation state; stop for review"
}

write_manifest_before() {
  local audit_dir="$1"
  local unit path

  {
    echo "timestamp_utc=$STAMP"
    echo "operation=prepare-read-only-emmc-hardware-capture"
    echo "target=$TARGET"
    echo "target_bytes=$(blockdev --getsize64 "$TARGET")"
    echo "target_disk_id=$(sfdisk --disk-id "$TARGET")"
    echo "mount_a=$MOUNT_A"
    echo "cage_mount=$CAGE_MOUNT"
    echo "stage_mount=$STAGE_MOUNT"
    echo "sentinel_token=$SENTINEL_TOKEN"
    echo "capture_runtime_source_sha256=$CAPTURE_RUNTIME_SHA256"
    echo "extcsd_helper_source_sha256=$EXTCSD_HELPER_SHA256"
    echo "capture_unit_source_sha256=$CAPTURE_UNIT_SHA256"
    echo "fstab_before_sha256=$(sha256_of "$MOUNT_A/etc/fstab")"
    echo "backup_runtime_before_sha256=$(sha256_of "$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh")"
    echo "backup_unit_before_sha256=$(sha256_of "$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service")"
    echo "backup_wants_before=$(readlink "$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service")"
    for unit in "${MASK_UNITS[@]}"; do
      path="$MOUNT_A/etc/systemd/system/$unit"
      if [[ -e "$path" || -L "$path" ]]; then
        echo "override_before_${unit}=$(readlink "$path" 2>/dev/null || echo regular-file)"
      else
        echo "override_before_${unit}=ABSENT"
      fi
    done
    echo "override_before_${NETWORKD_DBUS_ALIAS}=$(readlink "$MOUNT_A/etc/systemd/system/$NETWORKD_DBUS_ALIAS")"
  } > "$audit_dir/manifest.before.txt"
}

write_rollback_note() {
  local audit_dir="$1"
  cat > "$audit_dir/ROLLBACK-NOT-EXECUTABLE.txt" <<'ROLLBACK'
This is evidence, not an executable rollback.

Before another recovery boot, an independently reviewed rollback would:
1. remove only the installed Stage A runtime, helper, unit, and wants link;
2. remove only the six /dev/null masks created by this operation and restore
   the saved networkd D-Bus alias;
3. restore the captured pod3-recovery-backup.service wants symlink; and
4. prove fstab, factory-reset masking, payload hashes, mount state, and all
   clone kernel read-only flags again.

Do not improvise or execute those removals from this note.
ROLLBACK
}

write_parent_fix_manifest_before() {
  local audit_dir="$1"
  local runtime="$MOUNT_A/opt/eight-local/bin/capture_emmc_hardware_regions.sh"
  local helper="$MOUNT_A/opt/eight-local/bin/read_mmc_extcsd.py"
  local unit="$MOUNT_A/etc/systemd/system/pod3-emmc-hardware-capture.service"

  {
    echo "timestamp_utc=$STAMP"
    echo "operation=repair-stage-a-mmc-hardware-region-parent-check"
    echo "target=$TARGET"
    echo "target_bytes=$(blockdev --getsize64 "$TARGET")"
    echo "target_disk_id=$(sfdisk --disk-id "$TARGET")"
    echo "state_before=prepared-parent-v1-failed"
    echo "capture_runtime_before_sha256=$(sha256_of "$runtime")"
    echo "capture_runtime_after_expected_sha256=$CAPTURE_RUNTIME_SHA256"
    echo "extcsd_helper_unchanged_sha256=$(sha256_of "$helper")"
    echo "capture_unit_unchanged_sha256=$(sha256_of "$unit")"
    echo "fstab_unchanged_sha256=$(sha256_of "$MOUNT_A/etc/fstab")"
    echo "failed_run_name=$FAILED_PARENT_V1_RUN_NAME"
    echo "failed_status_sha256=$FAILED_PARENT_V1_STATUS_SHA256"
    echo "failed_log_sha256=$FAILED_PARENT_V1_LOG_SHA256"
    echo "failed_readonly_sha256=$FAILED_PARENT_V1_RO_SHA256"
    echo "failed_empty_hardware_regions_sha256=$EMPTY_SHA256"
    echo "intended_change=replace-only-capture-runtime"
  } > "$audit_dir/manifest.before.txt"
}

write_parent_fix_rollback_note() {
  local audit_dir="$1"
  cat > "$audit_dir/ROLLBACK-NOT-EXECUTABLE.txt" <<'ROLLBACK'
This is evidence, not an executable rollback.

This repair replaces only the exact failed-v1 Stage A runtime. The preserved
before-copy contains the known-invalid lsblk-PKNAME parent check and must not
be restored and booted. Any rollback or removal of Stage A requires a separate
reviewed operation with the same bounded whole-disk write window, p2/p3/p4
locks, p1-only rw mount, and unconditional read-only cleanup.

Do not improvise or execute a rollback from this note.
ROLLBACK
}

install_atomic() {
  local source="$1"
  local destination="$2"
  local mode="$3"
  local temp="${destination}.pod3-new.$$"

  [[ ! -e "$temp" && ! -L "$temp" ]] \
    || die "temporary install path unexpectedly exists: $temp"
  install -m "$mode" -o root -g root "$source" "$temp"
  mv -T "$temp" "$destination"
}

apply_changes() {
  local state="$1"
  local audit_parent="$MOUNT_A/opt/eight-local/backups"
  local audit_dir=""
  local runtime="$MOUNT_A/opt/eight-local/bin/capture_emmc_hardware_regions.sh"
  local helper="$MOUNT_A/opt/eight-local/bin/read_mmc_extcsd.py"
  local unit="$MOUNT_A/etc/systemd/system/pod3-emmc-hardware-capture.service"
  local capture_wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-emmc-hardware-capture.service"
  local backup_wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service"
  local networkd_alias="$MOUNT_A/etc/systemd/system/$NETWORKD_DBUS_ALIAS"
  local device mask_path source_options unit_name

  case "$state" in
    unprepared)
      audit_dir="$audit_parent/${STAMP}-hardware-capture-install"
      ;;
    prepared-parent-v1-failed)
      audit_dir="$audit_parent/${STAMP}-hardware-capture-parent-fix"
      ;;
    prepared)
      ;;
    *)
      die "unsupported Stage A state at apply boundary: $state"
      ;;
  esac

  if [[ "$state" == "prepared" ]]; then
    log "clone already matches the exact reviewed Stage A prepared state"
    log "no files were written"
    return 0
  fi

  if [[ "$EXECUTE" -eq 0 ]]; then
    log "dry-run PASS; no files were written"
    log "would write rollback evidence under: $audit_dir"
    if [[ "$state" == "prepared-parent-v1-failed" ]]; then
      log "would preserve the exact failed-v1 runtime and replace only: $runtime"
      log "would not alter helper, unit, masks, wants links, fstab, or p2/p3/p4"
      return 0
    fi
    log "would install: $runtime"
    log "would install: $helper"
    log "would install: $unit"
    log "would remove completed backup enablement: $backup_wants"
    for unit_name in "${MASK_UNITS[@]}"; do
      log "would mask recovery entry point: $unit_name"
    done
    log "would mask recovery D-Bus alias: $NETWORKD_DBUS_ALIAS"
    log "would enable: $capture_wants"
    return 0
  fi

  if [[ "$state" == "prepared-parent-v1-failed" ]]; then
    validate_failed_parent_v1_evidence
  fi

  source_options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$source_options," == *,ro,* && ",$source_options," == *,norecovery,* ]] \
    || die "partition A lost its required ro,norecovery state before execute"

  # BLKROSET on a partition cannot override a read-only parent disk. Open the
  # whole-disk flag only for this bounded window, immediately retain RO on
  # p2/p3/p4, and expose write access only through the already-validated p1
  # filesystem mount. This script contains no raw-device write operation.
  TARGET_BLOCK_RW_BY_US=1
  blockdev --setrw "$TARGET"
  [[ "$(blockdev --getro "$TARGET")" == "0" ]] \
    || die "failed to open the bounded whole-clone kernel write window"
  for mask_path in "$P2" "$P3" "$P4"; do
    blockdev --setro "$mask_path"
    [[ "$(blockdev --getro "$mask_path")" == "1" ]] \
      || die "failed to keep non-target clone partition read-only: $mask_path"
  done

  P1_BLOCK_RW_BY_US=1
  blockdev --setrw "$P1"
  [[ "$(blockdev --getro "$P1")" == "0" ]] \
    || die "failed to make only clone partition A kernel-writable"
  for mask_path in "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$mask_path")" == "1" ]] \
      || die "non-target clone partition became kernel-writable: $mask_path"
  done

  P1_MOUNT_RW_BY_US=1
  mount -o remount,rw "$MOUNT_A"
  source_options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$source_options," == *,rw,* ]] \
    || die "partition A did not remount read-write"

  [[ -d "$audit_parent" ]] || die "existing audit parent is missing: $audit_parent"
  mkdir "$audit_dir"
  if [[ "$state" == "unprepared" ]]; then
    write_manifest_before "$audit_dir"
    write_rollback_note "$audit_dir"
    cp -a --no-dereference \
      "$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service" \
      "$audit_dir/pod3-recovery-backup.service.wants.before"
    cp -a \
      "$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service" \
      "$audit_dir/pod3-recovery-backup.service.before"
    cp -a \
      "$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh" \
      "$audit_dir/pod3-recovery-backup.sh.before"
    cp -a "$MOUNT_A/etc/fstab" "$audit_dir/fstab.before"
    cp -a --no-dereference \
      "$networkd_alias" \
      "$audit_dir/${NETWORKD_DBUS_ALIAS}.before"
  else
    write_parent_fix_manifest_before "$audit_dir"
    write_parent_fix_rollback_note "$audit_dir"
    cp -a "$runtime" \
      "$audit_dir/capture_emmc_hardware_regions.sh.failed-v1.before"
  fi

  install_atomic "$CAPTURE_RUNTIME_SOURCE" "$runtime" 0755

  if [[ "$state" == "unprepared" ]]; then
    install_atomic "$EXTCSD_HELPER_SOURCE" "$helper" 0755
    install_atomic "$CAPTURE_UNIT_SOURCE" "$unit" 0644

    [[ -L "$backup_wants" \
      && "$(readlink "$backup_wants")" == "../pod3-recovery-backup.service" ]] \
      || die "backup wants link changed before removal"
    unlink "$backup_wants"

    for unit_name in "${MASK_UNITS[@]}"; do
      mask_path="$MOUNT_A/etc/systemd/system/$unit_name"
      [[ ! -e "$mask_path" && ! -L "$mask_path" ]] \
        || die "refusing to replace existing recovery override: $mask_path"
      ln -s /dev/null "$mask_path"
    done
    [[ -L "$networkd_alias" \
      && "$(readlink "$networkd_alias")" == "$NETWORKD_DBUS_ALIAS_TARGET" ]] \
      || die "networkd D-Bus alias changed before masking"
    unlink "$networkd_alias"
    ln -s /dev/null "$networkd_alias"

    [[ ! -e "$capture_wants" && ! -L "$capture_wants" ]] \
      || die "capture wants path unexpectedly exists"
    ln -s ../pod3-emmc-hardware-capture.service "$capture_wants"
  fi

  [[ "$(capture_state)" == "prepared" ]] \
    || die "post-write Stage A state verification failed"
  require_hash "$MOUNT_A/etc/fstab" "$SAFE_FSTAB_SHA256"

  {
    echo "state_before=$state"
    echo "fstab_after_sha256=$(sha256_of "$MOUNT_A/etc/fstab")"
    echo "capture_runtime_after_sha256=$(sha256_of "$runtime")"
    echo "extcsd_helper_after_sha256=$(sha256_of "$helper")"
    echo "capture_unit_after_sha256=$(sha256_of "$unit")"
    echo "capture_wants_after=$(readlink "$capture_wants")"
    echo "backup_wants_after=ABSENT"
    for unit_name in "${MASK_UNITS[@]}"; do
      echo "mask_after_${unit_name}=$(readlink "$MOUNT_A/etc/systemd/system/$unit_name")"
    done
    echo "mask_after_${NETWORKD_DBUS_ALIAS}=$(readlink "$networkd_alias")"
    if [[ "$state" == "prepared-parent-v1-failed" ]]; then
      echo "failed_v1_runtime_preserved_sha256=$(sha256_of "$audit_dir/capture_emmc_hardware_regions.sh.failed-v1.before")"
      echo "failure_evidence_preserved=yes"
    fi
    echo "content_verification=PASS"
  } > "$audit_dir/manifest.after.txt"
  touch "$audit_dir/CONTENT_VERIFIED_BEFORE_RELOCK"

  sync
  mount -o remount,ro,noload "$MOUNT_A"
  source_options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$source_options," == *,ro,* && ",$source_options," == *,norecovery,* ]] \
    || die "partition A did not return to ro,norecovery"
  P1_MOUNT_RW_BY_US=0
  blockdev --setro "$P1"
  [[ "$(blockdev --getro "$P1")" == "1" ]] \
    || die "partition A kernel RO flag did not relock"
  P1_BLOCK_RW_BY_US=0
  for device in "$P2" "$P3" "$P4"; do
    blockdev --setro "$device"
  done
  blockdev --setro "$TARGET"
  [[ "$(blockdev --getro "$TARGET")" == "1" ]] \
    || die "whole clone disk kernel RO flag did not relock"
  for device in "$P1" "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$device")" == "1" ]] \
      || die "clone partition kernel RO flag did not relock: $device"
  done
  TARGET_BLOCK_RW_BY_US=0

  validate_target
  validate_sentinel
  validate_stage_marker
  validate_safe_recovery_state
  if [[ "$state" == "prepared-parent-v1-failed" ]]; then
    validate_failed_parent_v1_evidence
  fi
  [[ "$(capture_state)" == "prepared" ]] \
    || die "read-only post-install Stage A verification failed"
  bash "$REPO_ROOT/tests/verify_emmc_hardware_capture_systemd.sh" "$MOUNT_A" \
    || die "installed state failed recovery systemd-graph verification"

  log "execute PASS; clone partition A returned to ro,norecovery and kernel RO"
  log "persistent audit: $audit_dir"
}

log "validating exact clone identity and read-only mounts"
validate_target
validate_sentinel
validate_stage_marker
validate_safe_recovery_state
validate_reviewed_sources

STATE="$(capture_state)"
if [[ "$STATE" == "prepared-parent-v1-failed" ]]; then
  validate_failed_parent_v1_evidence
fi
log "current Stage A state: $STATE"
log "target: $TARGET"
log "partition A: $P1 at $MOUNT_A"
log "partition B: $P2 unmounted"
log "cage: $P3 at $CAGE_MOUNT"
log "staging: $P4 at $STAGE_MOUNT"
apply_changes "$STATE"
