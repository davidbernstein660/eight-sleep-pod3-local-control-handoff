#!/usr/bin/env bash
# Dry-run-first installer/re-arm tool for the reviewed Pod 3 owner-access boot.
set -Eeuo pipefail
umask 077

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/prepare_pod3_owner_access.sh \
    --target /dev/sdX \
    --mount-a /mnt/podA \
    --cage-mount /mnt/podCage \
    --stage-mount /mnt/podStage \
    --sentinel-token 20260701T084019Z_2a1b2995 \
    --mode initial \
    --owner-public-key /path/to/owner_key.pub \
    --wifi-profile /path/to/private.nmconnection \
    --local-ntp-ipv4-file /path/to/local-ntp.txt

  sudo scripts/prepare_pod3_owner_access.sh ... \
    --execute --i-understand-this-writes-to-clone

Purpose:
  Build a sealed owner credential/network payload and prepare partition A of
  the exact modified recovery clone for one attended owner-access recovery
  boot. The recovery boot is what may later write both Pod eMMC rootfs slots.

Default is dry-run. Execute mode writes only recovery-clone partition 1:
  - installs the reviewed runtime, fixed-path mutator, mask list, unit, and
    sealed payload;
  - disables the completed Stage A capture unit;
  - masks recovery Wi-Fi/network/SSH/Bluetooth entry points;
  - creates a one-use arm record; and
  - enables the owner-access unit as the final activation write.

Mode:
  initial  Requires the exact post-Stage-A, never-armed clone state.
  repair   Requires an exact prior owner-access installation whose arm was
           consumed and whose wants link is absent. It creates a new sealed
           payload and explicit one-use repair arm.

It never writes the Pod eMMC, clone partition table, clone p2/p3/p4, backup
artifacts, U-Boot environment, boot regions, RPMB, or MCU firmware.

Credential values, SSID/PSK, MAC, and local NTP address are never printed.

Options:
  --target DEV
  --mount-a DIR
  --cage-mount DIR
  --stage-mount DIR
  --sentinel-token TOKEN
  --mode initial|repair
  --owner-public-key FILE
  --wifi-profile FILE
  --local-ntp-ipv4-file FILE
  --execute
  --i-understand-this-writes-to-clone
  -h, --help
USAGE
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

log() {
  echo "[prepare-owner-access] $*"
}

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET=""
MOUNT_A="/mnt/podA"
CAGE_MOUNT="/mnt/podCage"
STAGE_MOUNT="/mnt/podStage"
SENTINEL_TOKEN=""
MODE=""
OWNER_PUBLIC_KEY=""
WIFI_PROFILE=""
LOCAL_NTP_FILE=""
EXECUTE=0
ACK=0
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
NONCE=""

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
P4_MIN_FREE_BYTES="268435456"

SAFE_FSTAB_SHA256="9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8"
SECTOR0_SHA256="43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02"
BACKUP_RUNTIME_SHA256="869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579"
BACKUP_UNIT_SHA256="0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969"
CAPTURE_RUNTIME_SHA256="0a6b830a3492094f89c4dc60763e165135ff009d9a459f24d400a7b070d78f40"
EXTCSD_HELPER_SHA256="caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499"
CAPTURE_UNIT_SHA256="4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203"
RECOVERY_BASH_SHA256="2200e70f022352db2acfde2224845af08788f81a241d39547e4e7004c1b31c90"

BACKUP_RUN_NAME="20210324T102521Z-a80c14b8"
BACKUP_IMAGE="emmc-stock-20210324T102521Z.img.gz"
BACKUP_IMAGE_SHA256="6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783"
STAGE_A_RUN_NAME="20210324T102521Z-baf9a577"
STAGE_A_EXTCSD_SHA256="55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13"
STAGE_A_BOOT_SHA256="bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8"

BUILDER_SOURCE="$REPO_ROOT/scripts/build_pod3_owner_payload.py"
RUNTIME_SOURCE="$REPO_ROOT/scripts/run_pod3_owner_access.sh"
MUTATOR_SOURCE="$REPO_ROOT/scripts/apply_pod3_slot_policy.py"
MASK_SOURCE="$REPO_ROOT/payload/owner-access/mask-units.txt"
UNIT_SOURCE="$REPO_ROOT/recovery/pod3-owner-access.service"

BUILDER_SHA256="20a598b67a7b2f97d28d585c344a3f44c6ba61b0aca36af0d5c31e5373d45684"
RUNTIME_SHA256="406aac5c96fcdfceb8f3834360603a9f8dfba4afae30978a776b70f22a61efb5"
MUTATOR_SHA256="84abca14c3366cfc4796945e1471c7e8306417bb1e2048f98c9f617db232c58a"
MASK_SHA256="002c1d9ce9a8c88584a0dd92029c93b4f0b680556b0494e7157a23dfe38bd301"
UNIT_SHA256="a26a2f4fc0f7fae8941f4886a2aa6e91cb1d0ba5ffafbac94fbc9fdfbd4075a1"
STATIC_SSHD_SHA256="0feb6281647c3b3dd047bdceb09882a603be0c6f470d0e5f8439c5c5ebe5d51a"
STATIC_SSHD_RO_SHA256="9fd80628f591c74de685fba3b8ef005f61fd3b7788f3423ff840cf94357fdeb9"
STATIC_NM_SHA256="315f6d982f56bb70c572c5951c246ea3a60533d7f409a5f033d15727a4f5abdd"
STATIC_WPA_SHA256="772b37f639ec2407734966492097a2a06c20adf90aaefa49fa5a0d9544a02686"
STATIC_SUDO_SHA256="903190fe8fff42fccf85040993b0c6147f83c9523ade49f93bee62c6ba90af90"

OWNER_ROOT_REL="/opt/eight-local/owner-access"
OWNER_ROOT=""
OWNER_UNIT_REL="/etc/systemd/system/pod3-owner-access.service"
OWNER_UNIT=""
OWNER_WANTS_REL="/etc/systemd/system/multi-user.target.wants/pod3-owner-access.service"
OWNER_WANTS=""
OWNER_WANTS_TARGET="../pod3-owner-access.service"
CAPTURE_WANTS=""
CAPTURE_WANTS_TARGET="../pod3-emmc-hardware-capture.service"
BACKUP_WANTS=""

declare -A RECOVERY_STOCK_ALIASES=(
  [dbus-org.bluez.service]="/lib/systemd/system/bluetooth.service"
  [dbus-org.freedesktop.resolve1.service]="/lib/systemd/system/systemd-resolved.service"
)
RECOVERY_SYSTEM_MASKS=(
  factory-reset.service
  variscite-wifi.service
  systemd-networkd.service
  systemd-networkd.socket
  dbus-org.freedesktop.network1.service
  wpa_supplicant.service
  sshd.socket
  variscite-bt.service
  bluetooth.service
  bluetooth.target
  dbus-org.bluez.service
  bluez-alsa.service
  obex.service
  systemd-resolved.service
  dbus-org.freedesktop.resolve1.service
)
RECOVERY_USER_MASKS=(
  obex.service
  dbus-org.bluez.obex.service
  bluetooth.target
)
STAGE_A_EXISTING_MASKS=(
  variscite-wifi.service
  systemd-networkd.service
  systemd-networkd.socket
  dbus-org.freedesktop.network1.service
  wpa_supplicant.service
  sshd.socket
)

P1=""
P2=""
P3=""
P4=""
SEALED_PARENT=""
SEALED_PAYLOAD=""
STAGED_OWNER_ROOT=""
AUDIT_DIR=""
TARGET_BLOCK_RW_BY_US=0
P1_BLOCK_RW_BY_US=0
P1_MOUNT_RW_BY_US=0
OWNER_WANTS_CREATED_BY_US=0
INSTALL_COMMITTED=0

cleanup() {
  local rc=$?
  local cleanup_failed=0
  local device options

  trap - EXIT
  set +e

  if [[ "$INSTALL_COMMITTED" -ne 1 && "$OWNER_WANTS_CREATED_BY_US" -eq 1 ]]; then
    if [[ "$P1_MOUNT_RW_BY_US" -eq 1 ]]; then
      if [[ -L "$OWNER_WANTS" \
        && "$(readlink "$OWNER_WANTS" 2>/dev/null || true)" \
          == "$OWNER_WANTS_TARGET" ]]; then
        if ! unlink "$OWNER_WANTS"; then
          echo "CRITICAL: failed to disarm owner-access wants link" >&2
          cleanup_failed=1
        fi
      elif [[ -e "$OWNER_WANTS" || -L "$OWNER_WANTS" ]]; then
        echo "CRITICAL: unexpected owner-access wants path during cleanup" >&2
        cleanup_failed=1
      fi
    else
      echo "CRITICAL: owner wants remains armed after a post-relock failure; do not boot" >&2
      cleanup_failed=1
    fi
  fi

  if [[ "$P1_MOUNT_RW_BY_US" -eq 1 ]] && mountpoint -q "$MOUNT_A"; then
    sync
    if ! mount -o remount,ro,noload "$MOUNT_A"; then
      echo "CRITICAL: failed to remount clone partition A read-only" >&2
      cleanup_failed=1
    fi
    options="$(findmnt -n -o OPTIONS --target "$MOUNT_A" 2>/dev/null || true)"
    if [[ ",$options," != *,ro,* || ",$options," != *,norecovery,* ]]; then
      echo "CRITICAL: clone partition A is not ro,norecovery after cleanup" >&2
      cleanup_failed=1
    fi
    P1_MOUNT_RW_BY_US=0
  fi

  if [[ "$P1_BLOCK_RW_BY_US" -eq 1 && -b "$P1" ]]; then
    blockdev --setro "$P1" || cleanup_failed=1
    [[ "$(blockdev --getro "$P1" 2>/dev/null || true)" == "1" ]] \
      || cleanup_failed=1
    P1_BLOCK_RW_BY_US=0
  fi

  if [[ "$TARGET_BLOCK_RW_BY_US" -eq 1 && -b "$TARGET" ]]; then
    for device in "$P1" "$P2" "$P3" "$P4"; do
      [[ -b "$device" ]] || continue
      blockdev --setro "$device" || cleanup_failed=1
    done
    blockdev --setro "$TARGET" || cleanup_failed=1
    [[ "$(blockdev --getro "$TARGET" 2>/dev/null || true)" == "1" ]] \
      || cleanup_failed=1
    for device in "$P1" "$P2" "$P3" "$P4"; do
      [[ -b "$device" ]] || continue
      [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
        || cleanup_failed=1
    done
    TARGET_BLOCK_RW_BY_US=0
  fi

  if [[ -n "$SEALED_PARENT" && -d "$SEALED_PARENT" ]]; then
    find "$SEALED_PARENT" -xdev -depth -delete 2>/dev/null || cleanup_failed=1
  fi

  if [[ "$cleanup_failed" -ne 0 ]]; then
    echo "CRITICAL: installer cleanup was not fully verified" >&2
    rc=1
  fi
  exit "$rc"
}
trap cleanup EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) TARGET="${2:-}"; shift 2 ;;
    --mount-a) MOUNT_A="${2:-}"; shift 2 ;;
    --cage-mount) CAGE_MOUNT="${2:-}"; shift 2 ;;
    --stage-mount) STAGE_MOUNT="${2:-}"; shift 2 ;;
    --sentinel-token) SENTINEL_TOKEN="${2:-}"; shift 2 ;;
    --mode) MODE="${2:-}"; shift 2 ;;
    --owner-public-key) OWNER_PUBLIC_KEY="${2:-}"; shift 2 ;;
    --wifi-profile) WIFI_PROFILE="${2:-}"; shift 2 ;;
    --local-ntp-ipv4-file) LOCAL_NTP_FILE="${2:-}"; shift 2 ;;
    --execute) EXECUTE=1; shift ;;
    --i-understand-this-writes-to-clone) ACK=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

[[ "$EUID" -eq 0 ]] \
  || die "run as root so mount and block-device checks are authoritative"
[[ -n "$TARGET" ]] || die "--target is required"
[[ -n "$SENTINEL_TOKEN" ]] || die "--sentinel-token is required"
[[ "$SENTINEL_TOKEN" =~ ^[A-Za-z0-9._-]+$ ]] \
  || die "sentinel token contains unsafe characters"
[[ "$MODE" == "initial" || "$MODE" == "repair" ]] \
  || die "--mode must be initial or repair"
[[ -n "$OWNER_PUBLIC_KEY" ]] || die "--owner-public-key is required"
[[ -n "$WIFI_PROFILE" ]] || die "--wifi-profile is required"
[[ -n "$LOCAL_NTP_FILE" ]] || die "--local-ntp-ipv4-file is required"
[[ -d "$MOUNT_A" ]] || die "partition-A mount directory is missing"
[[ -d "$CAGE_MOUNT" ]] || die "cage mount directory is missing"
[[ -d "$STAGE_MOUNT" ]] || die "stage mount directory is missing"
MOUNT_A="$(readlink -f "$MOUNT_A")"
CAGE_MOUNT="$(readlink -f "$CAGE_MOUNT")"
STAGE_MOUNT="$(readlink -f "$STAGE_MOUNT")"
if [[ "$EXECUTE" -eq 1 && "$ACK" -ne 1 ]]; then
  die "--execute requires --i-understand-this-writes-to-clone"
fi
if [[ -r /proc/sys/kernel/random/uuid ]]; then
  IFS=- read -r NONCE _ < /proc/sys/kernel/random/uuid || NONCE="pid$$"
else
  NONCE="pid$$"
fi
[[ -n "$NONCE" ]] || NONCE="pid$$"

OWNER_ROOT="$MOUNT_A$OWNER_ROOT_REL"
OWNER_UNIT="$MOUNT_A$OWNER_UNIT_REL"
OWNER_WANTS="$MOUNT_A$OWNER_WANTS_REL"
CAPTURE_WANTS="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-emmc-hardware-capture.service"
BACKUP_WANTS="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service"

TARGET="$(readlink -f "$TARGET")"
[[ -b "$TARGET" ]] || die "target is not a block device: $TARGET"
[[ "$(lsblk -ndo TYPE "$TARGET")" == "disk" ]] \
  || die "target must be a whole disk"

part_path() {
  local disk="$1"
  local number="$2"
  case "$disk" in
    *[0-9]) printf '%sp%s\n' "$disk" "$number" ;;
    *) printf '%s%s\n' "$disk" "$number" ;;
  esac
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

count_label() {
  blkid -t "LABEL=$1" -o device 2>/dev/null | awk 'NF {count++} END {print count+0}'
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
  [[ -r "$file" ]] || die "partition metadata missing for $1"
  value="$(tr -d '[:space:]' < "$file")"
  [[ "$value" =~ ^[0-9]+$ ]] || die "invalid partition number for $1"
  printf '%s\n' "$value"
}

partition_sysfs_value() {
  local name file value
  name="$(basename "$(readlink -f "$1")")"
  file="/sys/class/block/$name/$2"
  [[ -r "$file" ]] || die "sysfs $2 metadata missing for $1"
  value="$(tr -d '[:space:]' < "$file")"
  [[ "$value" =~ ^[0-9]+$ ]] || die "invalid sysfs $2 for $1"
  printf '%s\n' "$value"
}

require_partition() {
  local device="$1" number="$2" start="$3" sectors="$4" bytes="$5"
  local label="$6" uuid="$7" partuuid="$8"
  [[ -b "$device" ]] || die "partition is missing: $device"
  [[ "$(partition_parent_disk "$device")" == "$TARGET" ]] \
    || die "$device does not belong to target"
  [[ "$(partition_number_of "$device")" == "$number" ]] \
    || die "$device partition number mismatch"
  [[ "$(partition_sysfs_value "$device" start)" == "$start" ]] \
    || die "$device start-sector mismatch"
  [[ "$(partition_sysfs_value "$device" size)" == "$sectors" ]] \
    || die "$device sector-count mismatch"
  [[ "$(blockdev --getsize64 "$device")" == "$bytes" ]] \
    || die "$device byte-size mismatch"
  [[ "$(blkid -s TYPE -o value "$device" 2>/dev/null || true)" == "ext4" ]] \
    || die "$device is not ext4"
  [[ "$(label_of "$device")" == "$label" ]] || die "$device label mismatch"
  [[ "$(uuid_of "$device")" == "$uuid" ]] || die "$device UUID mismatch"
  [[ "$(partuuid_of "$device")" == "$partuuid" ]] \
    || die "$device PARTUUID mismatch"
}

require_exact_ro_mount() {
  local device="$1" target="$2"
  local targets=() source options
  mapfile -t targets < <(
    findmnt -rn -S "$device" -o TARGET 2>/dev/null | awk 'NF'
  )
  [[ "${#targets[@]}" -eq 1 && "${targets[0]}" == "$target" ]] \
    || die "$device must be mounted exactly once at $target"
  source="$(readlink -f "$(findmnt -n -o SOURCE --target "$target")")"
  [[ "$source" == "$device" ]] || die "$target source mismatch"
  options="$(findmnt -n -o OPTIONS --target "$target")"
  [[ ",$options," == *,ro,* && ",$options," == *,norecovery,* ]] \
    || die "$target must be mounted ro,norecovery"
}

require_hash() {
  local path="$1" expected="$2"
  [[ -f "$path" && ! -L "$path" ]] \
    || die "required regular file is missing: $path"
  [[ "$(sha256_of "$path")" == "$expected" ]] \
    || die "unexpected SHA-256 for $path"
}

validate_target() {
  local parts=() mounted_p2 state device
  P1="$(part_path "$TARGET" 1)"
  P2="$(part_path "$TARGET" 2)"
  P3="$(part_path "$TARGET" 3)"
  P4="$(part_path "$TARGET" 4)"

  [[ "$(blockdev --getsize64 "$TARGET")" == "$CLONE_DISK_BYTES" ]] \
    || die "target byte size is not the exact reviewed clone size"
  [[ "$(sfdisk --disk-id "$TARGET" 2>/dev/null)" == "$CLONE_DISK_ID" ]] \
    || die "target DOS disk ID mismatch"
  [[ "$(dd if="$TARGET" bs=512 count=1 status=none | sha256sum | awk '{print $1}')" \
    == "$SECTOR0_SHA256" ]] || die "target sector-0 hash mismatch"
  mapfile -t parts < <(
    lsblk -nrpo NAME,TYPE "$TARGET" | awk '$2 == "part" {print $1}'
  )
  [[ "${#parts[@]}" -eq 4 ]] || die "target must have exactly four partitions"
  [[ "$(count_label A)" == "1" \
    && "$(count_label B)" == "1" \
    && "$(count_label cage)" == "1" \
    && "$(count_label POD3STAGE)" == "1" ]] \
    || die "attached filesystem-label cardinality is ambiguous"
  require_partition "$P1" 1 "$P1_START_SECTORS" "$P1_SECTORS" "$P1_BYTES" \
    "$P1_LABEL" "$P1_UUID" "$P1_PARTUUID"
  require_partition "$P2" 2 "$P2_START_SECTORS" "$P2_SECTORS" "$P2_BYTES" \
    "$P2_LABEL" "$P2_UUID" "$P2_PARTUUID"
  require_partition "$P3" 3 "$P3_START_SECTORS" "$P3_SECTORS" "$P3_BYTES" \
    "$P3_LABEL" "$P3_UUID" "$P3_PARTUUID"
  require_partition "$P4" 4 "$P4_START_SECTORS" "$P4_SECTORS" "$P4_BYTES" \
    "$P4_LABEL" "$P4_UUID" "$P4_PARTUUID"
  require_exact_ro_mount "$P1" "$MOUNT_A"
  require_exact_ro_mount "$P3" "$CAGE_MOUNT"
  require_exact_ro_mount "$P4" "$STAGE_MOUNT"
  mounted_p2="$(findmnt -rn -S "$P2" -o TARGET 2>/dev/null || true)"
  [[ -z "$mounted_p2" ]] || die "clone partition B must remain unmounted"
  state="$(
    dumpe2fs -h "$P1" 2>/dev/null \
      | sed -n 's/^Filesystem state:[[:space:]]*//p'
  )"
  [[ "$state" == "clean" ]] || die "clone partition A is not clean"
  for device in "$TARGET" "$P1" "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
      || die "kernel read-only flag is missing: $device"
  done
}

validate_sentinel_and_stage() {
  local sentinel marker available
  sentinel="$CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
  [[ -f "$sentinel" && ! -L "$sentinel" ]] \
    || die "clone sentinel is missing"
  [[ "$(sed -n 's/^token=//p' "$sentinel")" == "$SENTINEL_TOKEN" ]] \
    || die "clone sentinel token mismatch"
  [[ "$(sed -n 's/^target_size_bytes=//p' "$sentinel")" \
    == "$CLONE_DISK_BYTES" ]] || die "clone sentinel size mismatch"
  [[ "$(sed -n 's/^part1_uuid=//p' "$sentinel")" == "$P1_UUID" ]] \
    || die "clone sentinel p1 UUID mismatch"
  [[ "$(sed -n 's/^part2_uuid=//p' "$sentinel")" == "$P2_UUID" ]] \
    || die "clone sentinel p2 UUID mismatch"
  [[ "$(sed -n 's/^part3_uuid=//p' "$sentinel")" == "$P3_UUID" ]] \
    || die "clone sentinel p3 UUID mismatch"

  marker="$STAGE_MOUNT/$P4_MARKER"
  [[ -f "$marker" && ! -L "$marker" ]] || die "POD3STAGE marker missing"
  [[ "$(sed -n 's/^partition_number=//p' "$marker")" == "4" ]] \
    || die "POD3STAGE marker partition mismatch"
  [[ "$(sed -n 's/^partition_bytes=//p' "$marker")" == "$P4_BYTES" ]] \
    || die "POD3STAGE marker size mismatch"
  [[ "$(sed -n 's/^uuid=//p' "$marker")" == "$P4_UUID" ]] \
    || die "POD3STAGE marker UUID mismatch"
  [[ "$(sed -n 's/^partuuid=//p' "$marker")" == "$P4_PARTUUID" ]] \
    || die "POD3STAGE marker PARTUUID mismatch"
  available="$(df -B1 --output=avail "$STAGE_MOUNT" | awk 'NR == 2 {print $1}')"
  [[ "$available" =~ ^[0-9]+$ && "$available" -ge "$P4_MIN_FREE_BYTES" ]] \
    || die "POD3STAGE lacks rollback-evidence capacity"
}

validate_prerequisite_artifacts() {
  local backup stage_a
  backup="$STAGE_MOUNT/eight-pod3-backup/$BACKUP_RUN_NAME"
  stage_a="$STAGE_MOUNT/eight-pod3-hardware-region-capture/$STAGE_A_RUN_NAME"
  [[ -f "$backup/STATUS_SUCCESS" \
    && ! -e "$backup/STATUS_FAILED" \
    && ! -e "$backup/STATUS_IN_PROGRESS" ]] \
    || die "exact successful user-area backup is unavailable"
  require_hash "$backup/$BACKUP_IMAGE" "$BACKUP_IMAGE_SHA256"
  [[ -f "$stage_a/STATUS_SUCCESS" \
    && -f "$stage_a/CAPTURE_COMPLETE" \
    && ! -e "$stage_a/STATUS_FAILED" \
    && ! -e "$stage_a/STATUS_IN_PROGRESS" ]] \
    || die "exact successful Stage A capture is unavailable"
  require_hash "$stage_a/ext_csd.bin" "$STAGE_A_EXTCSD_SHA256"
  require_hash "$stage_a/boot0.bin" "$STAGE_A_BOOT_SHA256"
  require_hash "$stage_a/boot1.bin" "$STAGE_A_BOOT_SHA256"
  grep -qx 'partition_config_hex=0x00' "$stage_a/ext_csd-summary.txt" \
    || die "Stage A PARTITION_CONFIG gate failed"
}

validate_safe_recovery_base() {
  local cage_lines
  require_hash "$MOUNT_A/etc/fstab" "$SAFE_FSTAB_SHA256"
  require_hash \
    "$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh" \
    "$BACKUP_RUNTIME_SHA256"
  require_hash \
    "$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service" \
    "$BACKUP_UNIT_SHA256"
  require_hash \
    "$MOUNT_A/opt/eight-local/bin/capture_emmc_hardware_regions.sh" \
    "$CAPTURE_RUNTIME_SHA256"
  require_hash \
    "$MOUNT_A/opt/eight-local/bin/read_mmc_extcsd.py" \
    "$EXTCSD_HELPER_SHA256"
  require_hash \
    "$MOUNT_A/etc/systemd/system/pod3-emmc-hardware-capture.service" \
    "$CAPTURE_UNIT_SHA256"
  [[ ! -e "$BACKUP_WANTS" && ! -L "$BACKUP_WANTS" ]] \
    || die "completed backup service is unexpectedly enabled"
  [[ ! -e "$MOUNT_A/etc/systemd/system/multi-user.target.wants/factory-reset.service" \
    && ! -L "$MOUNT_A/etc/systemd/system/multi-user.target.wants/factory-reset.service" ]] \
    || die "factory-reset wants link unexpectedly exists"
  cage_lines="$(
    awk '
      $1 == "/dev/mmcblk2p3" {
        count++
        if ($2 == "/cage" && $3 == "ext4" && $4 == "noauto,ro,noload" &&
            $5 == "0" && $6 == "0" && NF == 6) good++
      }
      END {print count ":" good}
    ' "$MOUNT_A/etc/fstab"
  )"
  [[ "$cage_lines" == "1:1" ]] \
    || die "recovery eMMC cage fstab line is unsafe"
}

require_unit_link_set() {
  local unit="$1" expected="$2"
  local links=()
  mapfile -t links < <(
    find "$MOUNT_A/etc/systemd/system" "$MOUNT_A/lib/systemd/system" \
      -type l -lname "*$unit" -print | sort
  )
  if [[ -z "$expected" ]]; then
    [[ "${#links[@]}" -eq 0 ]] \
      || die "unexpected activation link exists for $unit"
  else
    [[ "${#links[@]}" -eq 1 && "${links[0]}" == "$expected" ]] \
      || die "activation-link set mismatch for $unit"
  fi
}

is_dev_null_mask() {
  [[ -L "$1" && "$(readlink "$1")" == "/dev/null" ]]
}

validate_recovery_mask_state() {
  local expected="$1" unit path alias
  for unit in "${RECOVERY_SYSTEM_MASKS[@]}"; do
    path="$MOUNT_A/etc/systemd/system/$unit"
    if is_dev_null_mask "$path"; then
      continue
    fi
    [[ "$expected" == "initial" ]] \
      || die "required repair-state recovery mask is missing: $unit"
    alias="${RECOVERY_STOCK_ALIASES[$unit]:-}"
    if [[ -n "$alias" ]]; then
      [[ -L "$path" && "$(readlink "$path")" == "$alias" ]] \
        || die "recovery stock alias mismatch: $unit"
    elif [[ " ${STAGE_A_EXISTING_MASKS[*]} " == *" $unit "* \
      || "$unit" == "factory-reset.service" ]]; then
      die "required existing safety mask is missing: $unit"
    else
      [[ ! -e "$path" && ! -L "$path" ]] \
        || die "unexpected recovery override: $unit"
    fi
  done
  for unit in "${RECOVERY_USER_MASKS[@]}"; do
    path="$MOUNT_A/etc/systemd/user/$unit"
    if is_dev_null_mask "$path"; then
      continue
    fi
    [[ "$expected" == "initial" ]] \
      || die "required repair-state recovery user mask is missing: $unit"
    [[ ! -e "$path" && ! -L "$path" ]] \
      || die "unexpected recovery user override: $unit"
  done
}

rooted_executable() {
  local relative="$1" path target count=0
  [[ "$relative" == /* && "$relative" != *".."* ]] || return 1
  path="$MOUNT_A$relative"
  while [[ -L "$path" ]]; do
    count=$((count + 1))
    (( count <= 8 )) || return 1
    target="$(readlink "$path")"
    if [[ "$target" == /* ]]; then
      path="$MOUNT_A$target"
    else
      path="$(dirname "$path")/$target"
    fi
    path="$(readlink -m "$path")"
    [[ "$path" == "$MOUNT_A"/* ]] || return 1
  done
  [[ -f "$path" && -x "$path" ]]
}

validate_recovery_commands() {
  local command_path
  local paths=(
    /bin/bash
    /usr/bin/awk
    /usr/bin/basename
    /sbin/blkid
    /sbin/blockdev
    /bin/cat
    /bin/chmod
    /usr/sbin/chroot
    /bin/cp
    /bin/date
    /bin/df
    /bin/dmesg
    /sbin/e2fsck
    /usr/bin/findmnt
    /bin/grep
    /bin/gzip
    /usr/bin/head
    /usr/bin/id
    /usr/bin/lsblk
    /bin/mkdir
    /bin/mount
    /bin/mountpoint
    /bin/mv
    /usr/bin/python3
    /usr/bin/readlink
    /bin/rm
    /usr/bin/sha256sum
    /usr/bin/ssh-keygen
    /bin/stat
    /bin/sync
    /bin/systemctl
    /usr/bin/tee
    /usr/bin/tr
    /bin/umount
  )
  for command_path in "${paths[@]}"; do
    rooted_executable "$command_path" \
      || die "recovery command is unavailable: $command_path"
  done
  [[ -L "$MOUNT_A/bin/bash" && "$(readlink "$MOUNT_A/bin/bash")" \
    == "/bin/bash.bash" ]] || die "recovery Bash symlink identity changed"
  require_hash "$MOUNT_A/bin/bash.bash" "$RECOVERY_BASH_SHA256"
}

validate_payload_tree() {
  local payload="$1"
  local manifest="$payload/payload.manifest"
  local ready="$payload/PAYLOAD_READY"
  local line kind relative expected mode uid gid target actual count=0
  local manifest_hash
  local actual_files=()
  local expected_files=(
    PAYLOAD_READY
    files/etc/NetworkManager/NetworkManager.conf
    files/etc/NetworkManager/system-connections/owner-wifi.nmconnection
    files/etc/ssh/sshd_config
    files/etc/ssh/sshd_config_readonly
    files/etc/sudoers.d/50-rewt
    files/etc/systemd/timesyncd.conf
    files/etc/wpa_supplicant.conf
    files/home/rewt/.ssh/authorized_keys
    payload.manifest
    payload.manifest.sha256
    secrets/rewt-shadow-field
  )
  [[ -d "$payload" && ! -L "$payload" \
    && "$(stat -c %a:%u:%g "$payload")" == "700:0:0" ]] \
    || die "sealed payload directory metadata mismatch"
  [[ -f "$manifest" && ! -L "$manifest" ]] \
    || die "sealed payload manifest missing"
  [[ "$(stat -c %a:%u:%g "$manifest")" == "600:0:0" \
    && "$(stat -c %a:%u:%g "$payload/payload.manifest.sha256")" == "600:0:0" \
    && "$(stat -c %a:%u:%g "$ready")" == "600:0:0" ]] \
    || die "sealed payload control-file metadata mismatch"
  [[ -z "$(find "$payload" -type l -print -quit)" ]] \
    || die "sealed payload contains a symlink"
  mapfile -t actual_files < <(
    find "$payload" -type f -printf '%P\n' | sort
  )
  mapfile -t expected_files < <(printf '%s\n' "${expected_files[@]}" | sort)
  [[ "${actual_files[*]}" == "${expected_files[*]}" ]] \
    || die "sealed payload contains an unexpected file set"
  manifest_hash="$(sha256_of "$manifest")"
  [[ "$(cat "$payload/payload.manifest.sha256")" == "$manifest_hash" ]] \
    || die "sealed payload manifest checksum mismatch"
  grep -qx "manifest_sha256=$manifest_hash" "$ready" \
    || die "PAYLOAD_READY manifest mismatch"
  while IFS=$'\t' read -r kind relative expected mode uid gid target; do
    if [[ "$kind" == "schema" ]]; then
      [[ "$relative" == "pod3-owner-payload-v1" ]] \
        || die "sealed payload schema mismatch"
      continue
    fi
    [[ "$kind" == "file" || "$kind" == "secret" ]] \
      || die "sealed payload record type invalid"
    [[ "$relative" != /* && "$relative" != *".."* ]] \
      || die "sealed payload relative path invalid"
    actual="$payload/$relative"
    [[ -f "$actual" && ! -L "$actual" ]] \
      || die "sealed payload source missing"
    [[ "$(sha256_of "$actual")" == "$expected" ]] \
      || die "sealed payload source checksum mismatch"
    [[ "$(stat -c %a "$actual")" == "${mode#0}" ]] \
      || die "sealed payload source mode mismatch"
    [[ "$uid" =~ ^[0-9]+$ && "$gid" =~ ^[0-9]+$ && -n "$target" ]] \
      || die "sealed payload metadata invalid"
    count=$((count + 1))
  done < "$manifest"
  [[ "$count" -eq 9 ]] || die "sealed payload entry count mismatch"
  grep -qx 'entry_count=9' "$ready" || die "PAYLOAD_READY count mismatch"
}

validate_arm_record() {
  local file="$1" expected_mode="$2" root="${3:-$OWNER_ROOT}"
  local key value line count=0
  local -A fields=()
  [[ -f "$file" && ! -L "$file" \
    && "$(stat -c %a:%u:%g "$file")" == "600:0:0" ]] \
    || die "owner arm/consumed record metadata mismatch"
  while IFS= read -r line; do
    [[ "$line" == *=* ]] || die "owner arm record syntax invalid"
    key="${line%%=*}"
    value="${line#*=}"
    case "$key" in
      schema|mode|payload_manifest_sha256|runtime_sha256|mutator_sha256|\
mask_sha256|unit_sha256|arm_nonce)
        ;;
      *) die "owner arm record has an unknown field" ;;
    esac
    [[ -z "${fields[$key]:-}" ]] || die "owner arm record duplicate field"
    fields["$key"]="$value"
    count=$((count + 1))
  done < "$file"
  [[ "$count" -eq 8 ]] || die "owner arm record field count mismatch"
  [[ "${fields[schema]:-}" == "pod3-owner-arm-v1" ]] \
    || die "owner arm schema mismatch"
  [[ "${fields[mode]:-}" == "initial" || "${fields[mode]:-}" == "repair" ]] \
    || die "owner arm contains an invalid mode"
  [[ "${fields[mode]:-}" == "$expected_mode" ]] \
    || die "owner arm mode mismatch"
  [[ "${fields[runtime_sha256]:-}" == "$RUNTIME_SHA256" ]] \
    || die "owner arm runtime hash mismatch"
  [[ "${fields[mutator_sha256]:-}" == "$MUTATOR_SHA256" ]] \
    || die "owner arm mutator hash mismatch"
  [[ "${fields[mask_sha256]:-}" == "$MASK_SHA256" ]] \
    || die "owner arm mask hash mismatch"
  [[ "${fields[unit_sha256]:-}" == "$UNIT_SHA256" ]] \
    || die "owner arm unit hash mismatch"
  [[ "${fields[payload_manifest_sha256]:-}" \
    == "$(sha256_of "$root/payload/payload.manifest")" ]] \
    || die "owner arm payload hash mismatch"
  [[ "${fields[arm_nonce]:-}" =~ ^[A-Za-z0-9._-]{8,80}$ ]] \
    || die "owner arm nonce invalid"
}

validate_runtime_checksum_file() {
  local root="${1:-$OWNER_ROOT}"
  local file="$root/runtime.sha256"
  local expected
  expected="$(
    printf '%s  %s\n' \
      "$RUNTIME_SHA256" "$OWNER_ROOT_REL/run_pod3_owner_access.sh" \
      "$MUTATOR_SHA256" "$OWNER_ROOT_REL/apply_pod3_slot_policy.py" \
      "$MASK_SHA256" "$OWNER_ROOT_REL/mask-units.txt" \
      "$UNIT_SHA256" "$OWNER_UNIT_REL"
  )"
  [[ -f "$file" && ! -L "$file" \
    && "$(stat -c %a:%u:%g "$file")" == "600:0:0" ]] \
    || die "runtime checksum file metadata mismatch"
  [[ "$(cat "$file")" == "$expected" ]] \
    || die "runtime checksum file content mismatch"
}

validate_owner_sources_at() {
  local root="$1"
  [[ -d "$root" && ! -L "$root" \
    && "$(stat -c %a:%u:%g "$root")" == "700:0:0" ]] \
    || die "installed owner root metadata mismatch"
  require_hash "$root/run_pod3_owner_access.sh" "$RUNTIME_SHA256"
  require_hash "$root/apply_pod3_slot_policy.py" "$MUTATOR_SHA256"
  require_hash "$root/mask-units.txt" "$MASK_SHA256"
  [[ "$(stat -c %a:%u:%g "$root/run_pod3_owner_access.sh")" == "755:0:0" ]] \
    || die "installed owner runtime metadata mismatch"
  [[ "$(stat -c %a:%u:%g "$root/apply_pod3_slot_policy.py")" == "755:0:0" ]] \
    || die "installed owner mutator metadata mismatch"
  [[ "$(stat -c %a:%u:%g "$root/mask-units.txt")" == "644:0:0" ]] \
    || die "installed owner mask metadata mismatch"
  validate_payload_tree "$root/payload"
}

validate_owner_top_level() {
  local root="$1" marker="$2"
  local actual=()
  local expected=(
    "$marker"
    apply_pod3_slot_policy.py
    mask-units.txt
    payload
    run_pod3_owner_access.sh
    runtime.sha256
  )
  mapfile -t actual < <(
    find "$root" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort
  )
  mapfile -t expected < <(printf '%s\n' "${expected[@]}" | sort)
  [[ "${actual[*]}" == "${expected[*]}" ]] \
    || die "installed owner root contains an unexpected top-level entry"
}

classify_clone_state() {
  local initial=1 repair=1
  if find "$MOUNT_A/opt/eight-local" -mindepth 1 -maxdepth 1 \
    -name '.owner-access.new-*' -print -quit | grep -q .; then
    die "stale staged owner-access tree exists; stop for review"
  fi
  [[ -L "$CAPTURE_WANTS" \
    && "$(readlink "$CAPTURE_WANTS")" == "$CAPTURE_WANTS_TARGET" ]] \
    || initial=0
  [[ ! -e "$OWNER_ROOT" && ! -L "$OWNER_ROOT" \
    && ! -e "$OWNER_UNIT" && ! -L "$OWNER_UNIT" \
    && ! -e "$OWNER_WANTS" && ! -L "$OWNER_WANTS" ]] || initial=0

  [[ ! -e "$CAPTURE_WANTS" && ! -L "$CAPTURE_WANTS" \
    && -d "$OWNER_ROOT" && ! -L "$OWNER_ROOT" \
    && -f "$OWNER_UNIT" && ! -L "$OWNER_UNIT" \
    && ! -e "$OWNER_WANTS" && ! -L "$OWNER_WANTS" \
    && ! -e "$OWNER_ROOT/ARMED" && ! -L "$OWNER_ROOT/ARMED" \
    && -f "$OWNER_ROOT/CONSUMED" && ! -L "$OWNER_ROOT/CONSUMED" ]] || repair=0

  if [[ "$initial" -eq 1 ]]; then
    validate_recovery_mask_state initial
    require_unit_link_set pod3-recovery-backup.service ""
    require_unit_link_set pod3-emmc-hardware-capture.service "$CAPTURE_WANTS"
    require_unit_link_set pod3-owner-access.service ""
    printf 'initial-ready\n'
    return
  fi
  if [[ "$repair" -eq 1 ]]; then
    validate_recovery_mask_state repair
    require_unit_link_set pod3-recovery-backup.service ""
    require_unit_link_set pod3-emmc-hardware-capture.service ""
    require_unit_link_set pod3-owner-access.service ""
    validate_owner_sources_at "$OWNER_ROOT"
    validate_owner_top_level "$OWNER_ROOT" CONSUMED
    require_hash "$OWNER_UNIT" "$UNIT_SHA256"
    validate_runtime_checksum_file "$OWNER_ROOT"
    validate_arm_record "$OWNER_ROOT/CONSUMED" \
      "$(awk -F= '$1 == "mode" {print $2}' "$OWNER_ROOT/CONSUMED")" \
      "$OWNER_ROOT"
    printf 'repair-ready\n'
    return
  fi
  die "clone is in a mixed owner-access preparation state; stop for review"
}

validate_reviewed_sources() {
  require_hash "$BUILDER_SOURCE" "$BUILDER_SHA256"
  require_hash "$RUNTIME_SOURCE" "$RUNTIME_SHA256"
  require_hash "$MUTATOR_SOURCE" "$MUTATOR_SHA256"
  require_hash "$MASK_SOURCE" "$MASK_SHA256"
  require_hash "$UNIT_SOURCE" "$UNIT_SHA256"
  require_hash "$REPO_ROOT/payload/owner-access/sshd_config" \
    "$STATIC_SSHD_SHA256"
  require_hash "$REPO_ROOT/payload/owner-access/sshd_config_readonly" \
    "$STATIC_SSHD_RO_SHA256"
  require_hash "$REPO_ROOT/payload/owner-access/NetworkManager.conf" \
    "$STATIC_NM_SHA256"
  require_hash "$REPO_ROOT/payload/owner-access/wpa_supplicant.conf" \
    "$STATIC_WPA_SHA256"
  require_hash "$REPO_ROOT/payload/owner-access/sudoers-50-rewt" \
    "$STATIC_SUDO_SHA256"
  bash -n "$RUNTIME_SOURCE"
  PYTHONDONTWRITEBYTECODE=1 python3 -c \
    'import ast,pathlib,sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(), filename=sys.argv[1])' \
    "$BUILDER_SOURCE"
  PYTHONDONTWRITEBYTECODE=1 python3 -c \
    'import ast,pathlib,sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(), filename=sys.argv[1])' \
    "$MUTATOR_SOURCE"
  bash "$REPO_ROOT/tests/test_build_pod3_owner_payload.sh"
  bash "$REPO_ROOT/tests/test_apply_pod3_slot_policy.sh"
  bash "$REPO_ROOT/tests/test_pod3_owner_access_runtime_safety.sh"
  bash "$REPO_ROOT/tests/verify_pod3_owner_access_systemd.sh" "$MOUNT_A"
}

build_sealed_payload() {
  [[ -f "$OWNER_PUBLIC_KEY" && ! -L "$OWNER_PUBLIC_KEY" ]] \
    || die "owner public key input must be a regular non-symlink file"
  [[ -f "$WIFI_PROFILE" && ! -L "$WIFI_PROFILE" ]] \
    || die "Wi-Fi profile input must be a regular non-symlink file"
  [[ "$(stat -c %a "$WIFI_PROFILE")" =~ ^[0-7]00$ ]] \
    || die "Wi-Fi profile input must not be group/world accessible"
  [[ -f "$LOCAL_NTP_FILE" && ! -L "$LOCAL_NTP_FILE" ]] \
    || die "local NTP input must be a regular non-symlink file"
  SEALED_PARENT="$(mktemp -d /tmp/pod3-owner-sealed-XXXXXX)"
  chmod 700 "$SEALED_PARENT"
  SEALED_PAYLOAD="$SEALED_PARENT/payload"
  "$BUILDER_SOURCE" \
    --owner-public-key "$OWNER_PUBLIC_KEY" \
    --wifi-profile "$WIFI_PROFILE" \
    --local-ntp-ipv4-file "$LOCAL_NTP_FILE" \
    --output-dir "$SEALED_PAYLOAD" >/dev/null
  chown -R root:root "$SEALED_PAYLOAD"
  validate_payload_tree "$SEALED_PAYLOAD"
}

install_atomic() {
  local source="$1" destination="$2" mode="$3"
  local temp="${destination}.pod3-new.$$"
  [[ ! -e "$temp" && ! -L "$temp" ]] \
    || die "temporary install path exists: $temp"
  install -m "$mode" -o root -g root "$source" "$temp"
  mv -T "$temp" "$destination"
}

write_runtime_checksums() {
  local root="$1"
  {
    printf '%s  %s\n' \
      "$RUNTIME_SHA256" "$OWNER_ROOT_REL/run_pod3_owner_access.sh"
    printf '%s  %s\n' \
      "$MUTATOR_SHA256" "$OWNER_ROOT_REL/apply_pod3_slot_policy.py"
    printf '%s  %s\n' \
      "$MASK_SHA256" "$OWNER_ROOT_REL/mask-units.txt"
    printf '%s  %s\n' "$UNIT_SHA256" "$OWNER_UNIT_REL"
  } > "$root/runtime.sha256"
  chmod 600 "$root/runtime.sha256"
}

write_arm() {
  local root="$1"
  local payload_hash
  payload_hash="$(sha256_of "$root/payload/payload.manifest")"
  {
    printf 'schema=pod3-owner-arm-v1\n'
    printf 'mode=%s\n' "$MODE"
    printf 'payload_manifest_sha256=%s\n' "$payload_hash"
    printf 'runtime_sha256=%s\n' "$RUNTIME_SHA256"
    printf 'mutator_sha256=%s\n' "$MUTATOR_SHA256"
    printf 'mask_sha256=%s\n' "$MASK_SHA256"
    printf 'unit_sha256=%s\n' "$UNIT_SHA256"
    printf 'arm_nonce=%s\n' "$NONCE"
  } > "$root/ARMED"
  chmod 600 "$root/ARMED"
}

stage_owner_tree() {
  STAGED_OWNER_ROOT="$MOUNT_A/opt/eight-local/.owner-access.new-$NONCE"
  [[ ! -e "$STAGED_OWNER_ROOT" && ! -L "$STAGED_OWNER_ROOT" ]] \
    || die "staged owner root unexpectedly exists"
  mkdir -m 700 "$STAGED_OWNER_ROOT"
  install -m 0755 -o root -g root "$RUNTIME_SOURCE" \
    "$STAGED_OWNER_ROOT/run_pod3_owner_access.sh"
  install -m 0755 -o root -g root "$MUTATOR_SOURCE" \
    "$STAGED_OWNER_ROOT/apply_pod3_slot_policy.py"
  install -m 0644 -o root -g root "$MASK_SOURCE" \
    "$STAGED_OWNER_ROOT/mask-units.txt"
  cp -a "$SEALED_PAYLOAD" "$STAGED_OWNER_ROOT/payload"
  chown -R root:root "$STAGED_OWNER_ROOT/payload"
  write_runtime_checksums "$STAGED_OWNER_ROOT"
  write_arm "$STAGED_OWNER_ROOT"
  validate_owner_sources_at "$STAGED_OWNER_ROOT"
  validate_owner_top_level "$STAGED_OWNER_ROOT" ARMED
  validate_runtime_checksum_file "$STAGED_OWNER_ROOT"
  validate_arm_record "$STAGED_OWNER_ROOT/ARMED" "$MODE" "$STAGED_OWNER_ROOT"
}

record_before_evidence() {
  local state="$1" unit path
  mkdir -m 700 "$AUDIT_DIR"
  {
    printf 'schema=pod3-owner-clone-install-audit-v1\n'
    printf 'timestamp_utc=%s\n' "$STAMP"
    printf 'operation=prepare-pod3-owner-access\n'
    printf 'mode=%s\n' "$MODE"
    printf 'state_before=%s\n' "$state"
    printf 'target=%s\n' "$TARGET"
    printf 'target_bytes=%s\n' "$(blockdev --getsize64 "$TARGET")"
    printf 'target_disk_id=%s\n' "$(sfdisk --disk-id "$TARGET")"
    printf 'sector0_before_sha256=%s\n' \
      "$(dd if="$TARGET" bs=512 count=1 status=none | sha256sum | awk '{print $1}')"
    printf 'fstab_before_sha256=%s\n' "$(sha256_of "$MOUNT_A/etc/fstab")"
    printf 'payload_manifest_sha256=%s\n' \
      "$(sha256_of "$SEALED_PAYLOAD/payload.manifest")"
    printf 'runtime_source_sha256=%s\n' "$RUNTIME_SHA256"
    printf 'mutator_source_sha256=%s\n' "$MUTATOR_SHA256"
    printf 'mask_source_sha256=%s\n' "$MASK_SHA256"
    printf 'unit_source_sha256=%s\n' "$UNIT_SHA256"
    printf 'credential_values_recorded=no\n'
  } > "$AUDIT_DIR/manifest.before.txt"
  cat > "$AUDIT_DIR/ROLLBACK-NOT-EXECUTABLE.txt" <<'ROLLBACK'
This directory is evidence, not an executable rollback.

Before any rollback, keep partition A and the whole clone kernel-read-only,
inspect the exact failed state, and obtain a separate review/authorization.
An initial-state rollback would remove only the owner root, owner unit, owner
wants link, and recovery masks introduced by this operation; restore the
captured Stage A wants link and the exact saved aliases. A repair-state
rollback would restore owner-access.before and the saved unit/mask state.

Do not copy credentials or payload contents into Git, chat, or logs.
Do not improvise a rollback from this note.
ROLLBACK
  if [[ -L "$CAPTURE_WANTS" ]]; then
    cp -a --no-dereference "$CAPTURE_WANTS" \
      "$AUDIT_DIR/pod3-emmc-hardware-capture.service.wants.before"
  else
    printf 'ABSENT\n' \
      > "$AUDIT_DIR/pod3-emmc-hardware-capture.service.wants.before.absent"
  fi
  if [[ "$state" == "repair-ready" ]]; then
    mv -T "$OWNER_ROOT" "$AUDIT_DIR/owner-access.before"
    cp -a "$OWNER_UNIT" "$AUDIT_DIR/pod3-owner-access.service.before"
  fi
  for unit in "${RECOVERY_SYSTEM_MASKS[@]}"; do
    path="$MOUNT_A/etc/systemd/system/$unit"
    if [[ -e "$path" || -L "$path" ]]; then
      cp -a --no-dereference "$path" \
        "$AUDIT_DIR/system-$unit.before"
    else
      printf 'ABSENT\n' > "$AUDIT_DIR/system-$unit.before.absent"
    fi
  done
  for unit in "${RECOVERY_USER_MASKS[@]}"; do
    path="$MOUNT_A/etc/systemd/user/$unit"
    if [[ -e "$path" || -L "$path" ]]; then
      cp -a --no-dereference "$path" \
        "$AUDIT_DIR/user-$unit.before"
    else
      printf 'ABSENT\n' > "$AUDIT_DIR/user-$unit.before.absent"
    fi
  done
}

apply_recovery_masks() {
  local unit path alias
  mkdir -p "$MOUNT_A/etc/systemd/user"
  for unit in "${RECOVERY_SYSTEM_MASKS[@]}"; do
    path="$MOUNT_A/etc/systemd/system/$unit"
    if is_dev_null_mask "$path"; then
      continue
    fi
    alias="${RECOVERY_STOCK_ALIASES[$unit]:-}"
    if [[ -n "$alias" ]]; then
      [[ -L "$path" && "$(readlink "$path")" == "$alias" ]] \
        || die "recovery alias changed before masking: $unit"
      unlink "$path"
    else
      [[ ! -e "$path" && ! -L "$path" ]] \
        || die "refusing to replace recovery override: $unit"
    fi
    ln -s /dev/null "$path"
  done
  for unit in "${RECOVERY_USER_MASKS[@]}"; do
    path="$MOUNT_A/etc/systemd/user/$unit"
    if is_dev_null_mask "$path"; then
      continue
    fi
    [[ ! -e "$path" && ! -L "$path" ]] \
      || die "refusing to replace recovery user override: $unit"
    ln -s /dev/null "$path"
  done
}

validate_installed_state() {
  [[ ! -e "$CAPTURE_WANTS" && ! -L "$CAPTURE_WANTS" ]] \
    || die "Stage A wants link survived owner preparation"
  [[ -L "$OWNER_WANTS" && "$(readlink "$OWNER_WANTS")" \
    == "$OWNER_WANTS_TARGET" ]] \
    || die "owner-access unit is not exactly enabled"
  [[ ! -e "$OWNER_ROOT/CONSUMED" && ! -L "$OWNER_ROOT/CONSUMED" ]] \
    || die "stale consumed arm survived preparation"
  validate_owner_sources_at "$OWNER_ROOT"
  validate_owner_top_level "$OWNER_ROOT" ARMED
  require_hash "$OWNER_UNIT" "$UNIT_SHA256"
  [[ "$(stat -c %a:%u:%g "$OWNER_UNIT")" == "644:0:0" ]] \
    || die "owner unit metadata mismatch"
  validate_runtime_checksum_file "$OWNER_ROOT"
  validate_arm_record "$OWNER_ROOT/ARMED" "$MODE" "$OWNER_ROOT"
  validate_recovery_mask_state repair
  require_unit_link_set pod3-recovery-backup.service ""
  require_unit_link_set pod3-emmc-hardware-capture.service ""
  require_unit_link_set pod3-owner-access.service "$OWNER_WANTS"
  validate_safe_recovery_base
  [[ "$(dd if="$TARGET" bs=512 count=1 status=none | sha256sum | awk '{print $1}')" \
    == "$SECTOR0_SHA256" ]] || die "sector 0 changed during owner preparation"
}

apply_changes() {
  local state="$1"
  local source_options device
  local audit_parent="$MOUNT_A/opt/eight-local/backups"

  if [[ "$EXECUTE" -eq 0 ]]; then
    log "dry-run PASS; no files were written"
    log "validated clone state: $state"
    log "would install a sealed payload without printing credential values"
    log "would disable the completed Stage A wants link"
    log "would mask recovery network, SSH, and Bluetooth entry points"
    log "would arm mode=$MODE and create the owner wants link last"
    return
  fi

  source_options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$source_options," == *,ro,* && ",$source_options," == *,norecovery,* ]] \
    || die "partition A lost ro,norecovery before execute"

  # The parent BLKROSET flag must be opened before p1 can be made writable.
  # p2/p3/p4 are immediately reasserted read-only, and this installer has no
  # raw-device or non-p1 filesystem write primitive.
  TARGET_BLOCK_RW_BY_US=1
  blockdev --setrw "$TARGET"
  [[ "$(blockdev --getro "$TARGET")" == "0" ]] \
    || die "failed to open bounded whole-clone write window"
  for device in "$P2" "$P3" "$P4"; do
    blockdev --setro "$device"
    [[ "$(blockdev --getro "$device")" == "1" ]] \
      || die "failed to retain non-p1 clone read-only: $device"
  done
  P1_BLOCK_RW_BY_US=1
  blockdev --setrw "$P1"
  [[ "$(blockdev --getro "$P1")" == "0" ]] \
    || die "failed to make clone p1 kernel-writable"
  for device in "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$device")" == "1" ]] \
      || die "non-p1 clone partition became writable: $device"
  done
  P1_MOUNT_RW_BY_US=1
  mount -o remount,rw "$MOUNT_A"
  source_options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$source_options," == *,rw,* ]] \
    || die "clone partition A did not remount read-write"

  [[ -d "$audit_parent" && ! -L "$audit_parent" ]] \
    || die "clone audit parent is unavailable"
  AUDIT_DIR="$audit_parent/${STAMP}-owner-access-$MODE-$NONCE"
  record_before_evidence "$state"
  stage_owner_tree

  [[ -L "$CAPTURE_WANTS" \
    && "$(readlink "$CAPTURE_WANTS")" == "$CAPTURE_WANTS_TARGET" ]] \
    || [[ "$state" == "repair-ready" \
      && ! -e "$CAPTURE_WANTS" && ! -L "$CAPTURE_WANTS" ]] \
    || die "Stage A wants state changed before disarm"
  if [[ -L "$CAPTURE_WANTS" ]]; then
    unlink "$CAPTURE_WANTS"
  fi

  apply_recovery_masks
  install_atomic "$UNIT_SOURCE" "$OWNER_UNIT" 0644
  [[ ! -e "$OWNER_ROOT" && ! -L "$OWNER_ROOT" ]] \
    || die "owner root exists at activation boundary"
  mv -T "$STAGED_OWNER_ROOT" "$OWNER_ROOT"
  STAGED_OWNER_ROOT=""

  [[ ! -e "$OWNER_WANTS" && ! -L "$OWNER_WANTS" ]] \
    || die "owner wants path exists before final activation"
  ln -s "$OWNER_WANTS_TARGET" "$OWNER_WANTS"
  OWNER_WANTS_CREATED_BY_US=1

  validate_installed_state
  {
    printf 'schema=pod3-owner-clone-install-audit-v1\n'
    printf 'state_before=%s\n' "$state"
    printf 'mode=%s\n' "$MODE"
    printf 'sector0_after_sha256=%s\n' "$SECTOR0_SHA256"
    printf 'fstab_after_sha256=%s\n' "$SAFE_FSTAB_SHA256"
    printf 'payload_manifest_sha256=%s\n' \
      "$(sha256_of "$OWNER_ROOT/payload/payload.manifest")"
    printf 'owner_wants=%s\n' "$(readlink "$OWNER_WANTS")"
    printf 'stage_a_wants=ABSENT\n'
    printf 'recovery_isolation=verified\n'
    printf 'credential_values_recorded=no\n'
    printf 'content_verification=PASS\n'
  } > "$AUDIT_DIR/manifest.after.txt"
  touch "$AUDIT_DIR/CONTENT_VERIFIED_BEFORE_RELOCK"
  sync

  mount -o remount,ro,noload "$MOUNT_A"
  source_options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$source_options," == *,ro,* && ",$source_options," == *,norecovery,* ]] \
    || die "clone partition A did not return to ro,norecovery"
  P1_MOUNT_RW_BY_US=0
  blockdev --setro "$P1"
  [[ "$(blockdev --getro "$P1")" == "1" ]] \
    || die "clone p1 kernel read-only relock failed"
  P1_BLOCK_RW_BY_US=0
  for device in "$P2" "$P3" "$P4"; do
    blockdev --setro "$device"
  done
  blockdev --setro "$TARGET"
  [[ "$(blockdev --getro "$TARGET")" == "1" ]] \
    || die "whole clone kernel read-only relock failed"
  for device in "$P1" "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$device")" == "1" ]] \
      || die "clone partition relock failed: $device"
  done
  TARGET_BLOCK_RW_BY_US=0

  validate_target
  validate_sentinel_and_stage
  validate_prerequisite_artifacts
  validate_installed_state
  bash "$REPO_ROOT/tests/verify_pod3_owner_access_systemd.sh" "$MOUNT_A"
  INSTALL_COMMITTED=1
  OWNER_WANTS_CREATED_BY_US=0
  log "execute PASS; clone p1 is armed once and returned ro,norecovery"
  log "persistent audit path created without printing secret values"
}

log "validating exact clone, prerequisites, sources, and recovery state"
validate_target
validate_sentinel_and_stage
validate_prerequisite_artifacts
validate_safe_recovery_base
validate_recovery_commands
validate_reviewed_sources
build_sealed_payload

STATE="$(classify_clone_state)"
[[ "$MODE" == "initial" && "$STATE" == "initial-ready" \
  || "$MODE" == "repair" && "$STATE" == "repair-ready" ]] \
  || die "requested mode does not match exact clone state: $STATE"
log "exact clone state: $STATE"
apply_changes "$STATE"
