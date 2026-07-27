#!/usr/bin/env bash
# Capture the pristine Pod 3 SD U-Boot environment or restore that exact
# 4 KiB block to the reviewed modified recovery clone.
set -Eeuo pipefail
umask 077

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/prepare_pod3_normal_boot_carrier.sh capture \
    --source /dev/sdX

  sudo scripts/prepare_pod3_normal_boot_carrier.sh apply \
    --target /dev/sdX \
    --source-env /run/user/UID/pod3-normal-carrier/original-normal-env.bin \
    --archive-disk /dev/sdY

  sudo scripts/prepare_pod3_normal_boot_carrier.sh apply ... \
    --execute \
    --confirm-target-bytes 63864569856 \
    --confirm-offset-bytes 4194304 \
    --i-understand-this-writes-exactly-4096-bytes-to-the-modified-clone

Modes:
  capture
    Read and validate exactly 4096 bytes at 0x400000 from the untouched
    original Pod SD. The original is forced kernel-read-only first. The block
    is copied only to protected volatile storage under /run/user/UID.

  apply
    Default is a no-write dry run. It validates the protected source block,
    exact modified-clone identity, current recovery environment preimage,
    disarmed/masked recovery state, and exact POD3BACKUP identity.

    Execute mode first archives both 4 KiB blocks on POD3BACKUP, verifies and
    relocks that filesystem, then writes exactly 4096 bytes at 0x400000 on the
    modified clone. The original must be physically absent. The clone's
    parent is opened, p1-p4 are re-locked and verified read-only, and only
    then is the pre-partition environment block written.

This tool never powers the Pod, writes eMMC, changes a partition table,
mounts a clone filesystem read-write, or writes any clone partition.
USAGE
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

log() {
  echo "[normal-boot-carrier] $*"
}

MODE="${1:-}"
if [[ "$MODE" == "capture" || "$MODE" == "apply" ]]; then
  shift
else
  usage >&2
  exit 2
fi

SOURCE=""
TARGET=""
SOURCE_ENV=""
ARCHIVE_DISK=""
EXECUTE=0
ACK=0
CONFIRM_TARGET_BYTES=""
CONFIRM_OFFSET_BYTES=""

ORIGINAL_DISK_BYTES="15931539456"
MODIFIED_DISK_BYTES="63864569856"
DISK_ID="0x51a45943"
SECTOR_BYTES="512"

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

ORIGINAL_SECTOR0_SHA256="b1a8bbfbcfa5f342cd06ac2e77ab64d0958f29d502571b7a35d80c11f78c542b"
MODIFIED_SECTOR0_SHA256="43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02"
NORMAL_ENV_SHA256="080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a"
RECOVERY_ENV_SHA256="bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d"

ENV_OFFSET_BYTES="4194304"
ENV_BLOCK_BYTES="4096"
ENV_SKIP_BLOCKS="1024"
P1_START_BYTES="8388608"

SENTINEL_TOKEN="20260701T084019Z_2a1b2995"
P4_MARKER="POD3_ONCARD_STAGE_TARGET_OK"
OWNER_RUN_NAME="20210324T102521Z-dbd46e2f"

ARCHIVE_DISK_BYTES="30784094208"
ARCHIVE_PART_BYTES="30784077824"
ARCHIVE_LABEL="POD3BACKUP"
ARCHIVE_UUID="426feb3a-3556-4579-875c-9604ca35f604"
ARCHIVE_SUBDIR="pod3-normal-boot-carrier-environments"

P1=""
P2=""
P3=""
P4=""
ARCHIVE_PART=""
WORK_DIR=""
P1_MOUNT=""
P3_MOUNT=""
P4_MOUNT=""
ARCHIVE_MOUNT=""
TARGET_PARENT_RW_BY_US=0
ARCHIVE_PARENT_RW_BY_US=0
ARCHIVE_PART_RW_BY_US=0
ARCHIVE_MOUNTED_BY_US=0
TARGET_MOUNTS_BY_US=()

part_path() {
  local disk="$1" number="$2"
  case "$disk" in
    *[0-9]) printf '%sp%s\n' "$disk" "$number" ;;
    *) printf '%s%s\n' "$disk" "$number" ;;
  esac
}

sha256_file() {
  sha256sum "$1" | awk '{print $1}'
}

sha256_sector0() {
  dd if="$1" bs=512 count=1 iflag=fullblock status=none \
    | sha256sum | awk '{print $1}'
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
    lsblk -no PKNAME "$part" 2>/dev/null | awk 'NF {print "/dev/" $1}'
  )
  [[ "${#parents[@]}" -eq 1 ]] \
    || die "expected exactly one parent for $part, found ${#parents[@]}"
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
  local disk="$1" device="$2" number="$3" start="$4" sectors="$5"
  local bytes="$6" label="$7" uuid="$8" partuuid="$9"
  [[ -b "$device" ]] || die "partition is missing: $device"
  [[ "$(partition_parent_disk "$device")" == "$disk" ]] \
    || die "$device parent mismatch"
  [[ "$(partition_number_of "$device")" == "$number" ]] \
    || die "$device partition-number mismatch"
  [[ "$(partition_sysfs_value "$device" start)" == "$start" ]] \
    || die "$device start-sector mismatch"
  [[ "$(partition_sysfs_value "$device" size)" == "$sectors" ]] \
    || die "$device sector-count mismatch"
  [[ "$(blockdev --getsize64 "$device")" == "$bytes" ]] \
    || die "$device byte-size mismatch"
  [[ "$(blkid -s TYPE -o value "$device" 2>/dev/null || true)" == "ext4" ]] \
    || die "$device filesystem type mismatch"
  [[ "$(label_of "$device")" == "$label" ]] || die "$device label mismatch"
  [[ "$(uuid_of "$device")" == "$uuid" ]] || die "$device UUID mismatch"
  [[ "$(partuuid_of "$device")" == "$partuuid" ]] \
    || die "$device PARTUUID mismatch"
}

require_unmounted() {
  local device="$1"
  [[ -z "$(findmnt -rn -S "$device" -o TARGET 2>/dev/null || true)" ]] \
    || die "device must be unmounted: $device"
}

require_disk_unmounted() {
  local disk="$1" device
  while read -r device; do
    [[ -n "$device" ]] || continue
    require_unmounted "$device"
  done < <(lsblk -nrpo NAME "$disk")
}

set_disk_tree_ro() {
  local disk="$1" device
  blockdev --setro "$disk"
  while read -r device; do
    [[ -n "$device" && "$device" != "$disk" ]] || continue
    blockdev --setro "$device"
  done < <(lsblk -nrpo NAME "$disk")
}

require_disk_tree_ro() {
  local disk="$1" device
  while read -r device; do
    [[ -n "$device" ]] || continue
    [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
      || die "kernel read-only flag is missing: $device"
  done < <(lsblk -nrpo NAME "$disk")
}

read_env_block() {
  local disk="$1" output="$2"
  dd if="$disk" of="$output" bs="$ENV_BLOCK_BYTES" skip="$ENV_SKIP_BLOCKS" \
    count=1 iflag=fullblock status=none
  [[ "$(stat -c %s "$output")" == "$ENV_BLOCK_BYTES" ]] \
    || die "environment read was not exactly $ENV_BLOCK_BYTES bytes"
}

env_value() {
  local file="$1" key="$2"
  local values=()
  mapfile -t values < <(
    tail -c +5 "$file" | tr '\000' '\n' \
      | awk -F= -v wanted="$key" '$1 == wanted {sub(/^[^=]*=/, ""); print}'
  )
  [[ "${#values[@]}" -eq 1 ]] \
    || die "expected exactly one $key entry in U-Boot environment"
  printf '%s\n' "${values[0]}"
}

require_normal_environment() {
  local file="$1"
  [[ "$(stat -c %s "$file")" == "$ENV_BLOCK_BYTES" ]] \
    || die "normal environment source must be exactly $ENV_BLOCK_BYTES bytes"
  [[ "$(sha256_file "$file")" == "$NORMAL_ENV_SHA256" ]] \
    || die "normal environment source hash mismatch"
  [[ "$(env_value "$file" mmcdev)" == "2" ]] || die "normal mmcdev mismatch"
  [[ "$(env_value "$file" mmcblk)" == "2" ]] || die "normal mmcblk mismatch"
  [[ "$(env_value "$file" mmcpart)" == "1" ]] || die "normal mmcpart mismatch"
  [[ "$(env_value "$file" mmcautodetect)" == "no" ]] \
    || die "normal mmcautodetect mismatch"
  [[ "$(env_value "$file" bootcount)" == "0" ]] \
    || die "normal bootcount mismatch"
  [[ "$(env_value "$file" upgrade_available)" == "0" ]] \
    || die "normal upgrade_available mismatch"
}

count_partitions() {
  lsblk -nrpo TYPE "$1" | awk '$1 == "part" {count++} END {print count+0}'
}

validate_original() {
  local env_copy="$1"
  local source_parts

  [[ -b "$SOURCE" && "$(lsblk -ndo TYPE "$SOURCE")" == "disk" ]] \
    || die "source must be a whole block disk"
  [[ "$(blockdev --getsize64 "$SOURCE")" == "$ORIGINAL_DISK_BYTES" ]] \
    || die "source is not the exact original-card size"
  [[ "$(sfdisk --disk-id "$SOURCE" 2>/dev/null)" == "$DISK_ID" ]] \
    || die "source disk ID mismatch"

  set_disk_tree_ro "$SOURCE"
  require_disk_tree_ro "$SOURCE"
  require_disk_unmounted "$SOURCE"

  [[ "$(sha256_sector0 "$SOURCE")" == "$ORIGINAL_SECTOR0_SHA256" ]] \
    || die "source sector-0 hash mismatch"
  source_parts="$(count_partitions "$SOURCE")"
  [[ "$source_parts" == "3" ]] \
    || die "original source must have exactly three partitions"

  require_partition "$SOURCE" "$(part_path "$SOURCE" 1)" 1 \
    "$P1_START_SECTORS" "$P1_SECTORS" "$P1_BYTES" \
    "$P1_LABEL" "$P1_UUID" "$P1_PARTUUID"
  require_partition "$SOURCE" "$(part_path "$SOURCE" 2)" 2 \
    "$P2_START_SECTORS" "$P2_SECTORS" "$P2_BYTES" \
    "$P2_LABEL" "$P2_UUID" "$P2_PARTUUID"
  require_partition "$SOURCE" "$(part_path "$SOURCE" 3)" 3 \
    "$P3_START_SECTORS" "$P3_SECTORS" "$P3_BYTES" \
    "$P3_LABEL" "$P3_UUID" "$P3_PARTUUID"

  read_env_block "$SOURCE" "$env_copy"
  require_normal_environment "$env_copy"
  require_disk_tree_ro "$SOURCE"
  require_disk_unmounted "$SOURCE"
}

mount_target_ro() {
  local part="$1" target="$2"
  mount -t ext4 -o ro,noload "$part" "$target"
  TARGET_MOUNTS_BY_US+=("$target")
  local options
  options="$(findmnt -n -o OPTIONS --target "$target")"
  [[ ",$options," == *,ro,* \
    && ( ",$options," == *,norecovery,* || ",$options," == *,noload,* ) ]] \
    || die "target validation mount is not ro,noload: $target"
}

unmount_target_validation_mounts() {
  local index target
  for ((index=${#TARGET_MOUNTS_BY_US[@]}-1; index>=0; index--)); do
    target="${TARGET_MOUNTS_BY_US[index]}"
    if mountpoint -q "$target"; then
      umount "$target"
    fi
  done
  TARGET_MOUNTS_BY_US=()
}

require_clone_safety_markers() {
  local sentinel marker owner_run

  mount_target_ro "$P1" "$P1_MOUNT"
  [[ "$(readlink -f "$P1_MOUNT/etc/systemd/system/factory-reset.service")" \
    == "/dev/null" ]] || die "factory-reset.service is not masked"
  [[ -f "$P1_MOUNT/opt/eight-local/owner-access/CONSUMED" \
    && ! -L "$P1_MOUNT/opt/eight-local/owner-access/CONSUMED" ]] \
    || die "owner-access arm is not consumed"
  [[ ! -e "$P1_MOUNT/opt/eight-local/owner-access/ARMED" \
    && ! -L "$P1_MOUNT/opt/eight-local/owner-access/ARMED" ]] \
    || die "owner-access action is still armed"
  [[ ! -e "$P1_MOUNT/etc/systemd/system/multi-user.target.wants/pod3-owner-access.service" \
    && ! -L "$P1_MOUNT/etc/systemd/system/multi-user.target.wants/pod3-owner-access.service" ]] \
    || die "owner-access wants link is still armed"
  [[ ! -e "$P1_MOUNT/etc/systemd/system/multi-user.target.wants/pod3-emmc-hardware-capture.service" \
    && ! -L "$P1_MOUNT/etc/systemd/system/multi-user.target.wants/pod3-emmc-hardware-capture.service" ]] \
    || die "Stage A wants link is still armed"
  [[ ! -e "$P1_MOUNT/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service" \
    && ! -L "$P1_MOUNT/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service" ]] \
    || die "backup wants link is still armed"

  mount_target_ro "$P3" "$P3_MOUNT"
  sentinel="$P3_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
  [[ -f "$sentinel" && ! -L "$sentinel" ]] \
    || die "modified-clone sentinel is missing"
  grep -qx "token=$SENTINEL_TOKEN" "$sentinel" \
    || die "modified-clone sentinel token mismatch"
  grep -qx "target_size_bytes=$MODIFIED_DISK_BYTES" "$sentinel" \
    || die "modified-clone sentinel size mismatch"

  mount_target_ro "$P4" "$P4_MOUNT"
  marker="$P4_MOUNT/$P4_MARKER"
  [[ -f "$marker" && ! -L "$marker" ]] || die "POD3STAGE marker is missing"
  grep -qx 'partition_number=4' "$marker" \
    || die "POD3STAGE marker partition mismatch"
  grep -qx "partition_bytes=$P4_BYTES" "$marker" \
    || die "POD3STAGE marker size mismatch"
  grep -qx "uuid=$P4_UUID" "$marker" \
    || die "POD3STAGE marker UUID mismatch"
  grep -qx "partuuid=$P4_PARTUUID" "$marker" \
    || die "POD3STAGE marker PARTUUID mismatch"

  owner_run="$P4_MOUNT/eight-pod3-owner-access/$OWNER_RUN_NAME"
  [[ -f "$owner_run/STATUS_SUCCESS" \
    && -f "$owner_run/ACCESS_POLICY_COMPLETE" \
    && ! -e "$owner_run/STATUS_FAILED" \
    && ! -e "$owner_run/STATUS_IN_PROGRESS" ]] \
    || die "exact successful Gate D evidence is unavailable"

  unmount_target_validation_mounts
}

validate_target() {
  local expected_env_hash="$1" env_copy="$2"
  local target_parts

  [[ -b "$TARGET" && "$(lsblk -ndo TYPE "$TARGET")" == "disk" ]] \
    || die "target must be a whole block disk"
  [[ "$(blockdev --getsize64 "$TARGET")" == "$MODIFIED_DISK_BYTES" ]] \
    || die "target is not the exact modified-clone size"
  [[ "$(sfdisk --disk-id "$TARGET" 2>/dev/null)" == "$DISK_ID" ]] \
    || die "target disk ID mismatch"

  P1="$(part_path "$TARGET" 1)"
  P2="$(part_path "$TARGET" 2)"
  P3="$(part_path "$TARGET" 3)"
  P4="$(part_path "$TARGET" 4)"

  set_disk_tree_ro "$TARGET"
  require_disk_tree_ro "$TARGET"
  require_disk_unmounted "$TARGET"

  [[ "$(sha256_sector0 "$TARGET")" == "$MODIFIED_SECTOR0_SHA256" ]] \
    || die "target sector-0 hash mismatch"
  target_parts="$(count_partitions "$TARGET")"
  [[ "$target_parts" == "4" ]] \
    || die "modified clone must have exactly four partitions"

  require_partition "$TARGET" "$P1" 1 "$P1_START_SECTORS" "$P1_SECTORS" \
    "$P1_BYTES" "$P1_LABEL" "$P1_UUID" "$P1_PARTUUID"
  require_partition "$TARGET" "$P2" 2 "$P2_START_SECTORS" "$P2_SECTORS" \
    "$P2_BYTES" "$P2_LABEL" "$P2_UUID" "$P2_PARTUUID"
  require_partition "$TARGET" "$P3" 3 "$P3_START_SECTORS" "$P3_SECTORS" \
    "$P3_BYTES" "$P3_LABEL" "$P3_UUID" "$P3_PARTUUID"
  require_partition "$TARGET" "$P4" 4 "$P4_START_SECTORS" "$P4_SECTORS" \
    "$P4_BYTES" "$P4_LABEL" "$P4_UUID" "$P4_PARTUUID"

  read_env_block "$TARGET" "$env_copy"
  [[ "$(sha256_file "$env_copy")" == "$expected_env_hash" ]] \
    || die "target environment preimage/postimage hash mismatch"

  require_clone_safety_markers
  require_disk_unmounted "$TARGET"
  require_disk_tree_ro "$TARGET"
}

validate_archive_disk() {
  local archive_parts

  [[ -b "$ARCHIVE_DISK" && "$(lsblk -ndo TYPE "$ARCHIVE_DISK")" == "disk" ]] \
    || die "archive target must be a whole block disk"
  [[ "$ARCHIVE_DISK" != "$TARGET" ]] \
    || die "archive disk and modified clone must differ"
  [[ "$(blockdev --getsize64 "$ARCHIVE_DISK")" == "$ARCHIVE_DISK_BYTES" ]] \
    || die "archive disk byte-size mismatch"
  archive_parts="$(count_partitions "$ARCHIVE_DISK")"
  [[ "$archive_parts" == "1" ]] \
    || die "POD3BACKUP must have exactly one partition"
  ARCHIVE_PART="$(part_path "$ARCHIVE_DISK" 1)"
  [[ -b "$ARCHIVE_PART" ]] || die "POD3BACKUP partition is missing"
  [[ "$(partition_parent_disk "$ARCHIVE_PART")" == "$ARCHIVE_DISK" ]] \
    || die "POD3BACKUP parent mismatch"
  [[ "$(partition_number_of "$ARCHIVE_PART")" == "1" ]] \
    || die "POD3BACKUP partition-number mismatch"
  [[ "$(blockdev --getsize64 "$ARCHIVE_PART")" == "$ARCHIVE_PART_BYTES" ]] \
    || die "POD3BACKUP partition byte-size mismatch"
  [[ "$(blkid -s TYPE -o value "$ARCHIVE_PART" 2>/dev/null || true)" == "ext4" ]] \
    || die "POD3BACKUP is not ext4"
  [[ "$(label_of "$ARCHIVE_PART")" == "$ARCHIVE_LABEL" ]] \
    || die "POD3BACKUP label mismatch"
  [[ "$(uuid_of "$ARCHIVE_PART")" == "$ARCHIVE_UUID" ]] \
    || die "POD3BACKUP UUID mismatch"

  set_disk_tree_ro "$ARCHIVE_DISK"
  require_disk_tree_ro "$ARCHIVE_DISK"
  require_disk_unmounted "$ARCHIVE_DISK"
}

require_original_absent() {
  local disk size sector_hash
  while read -r disk; do
    [[ -b "$disk" && "$disk" != "$TARGET" && "$disk" != "$ARCHIVE_DISK" ]] \
      || continue
    size="$(blockdev --getsize64 "$disk" 2>/dev/null || true)"
    [[ "$size" == "$ORIGINAL_DISK_BYTES" ]] || continue
    sector_hash="$(sha256_sector0 "$disk" 2>/dev/null || true)"
    [[ "$sector_hash" != "$ORIGINAL_SECTOR0_SHA256" ]] \
      || die "the golden original SD is still attached; remove it before apply"
  done < <(lsblk -dnrpo NAME,TYPE | awk '$2 == "disk" {print $1}')
}

archive_environment_blocks() {
  local source_block="$1" preimage="$2"
  local stamp nonce archive_dir source_hash preimage_hash

  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  if [[ -r /proc/sys/kernel/random/uuid ]]; then
    IFS=- read -r nonce _ < /proc/sys/kernel/random/uuid || nonce="pid$$"
  else
    nonce="pid$$"
  fi
  [[ -n "$nonce" ]] || nonce="pid$$"

  blockdev --setrw "$ARCHIVE_DISK"
  ARCHIVE_PARENT_RW_BY_US=1
  blockdev --setrw "$ARCHIVE_PART"
  ARCHIVE_PART_RW_BY_US=1
  [[ "$(blockdev --getro "$ARCHIVE_DISK")" == "0" \
    && "$(blockdev --getro "$ARCHIVE_PART")" == "0" ]] \
    || die "failed to open the bounded POD3BACKUP write window"

  mount -t ext4 -o rw "$ARCHIVE_PART" "$ARCHIVE_MOUNT"
  ARCHIVE_MOUNTED_BY_US=1
  [[ ",$(findmnt -n -o OPTIONS --target "$ARCHIVE_MOUNT")," == *,rw,* ]] \
    || die "POD3BACKUP did not mount read-write"

  archive_dir="$ARCHIVE_MOUNT/$ARCHIVE_SUBDIR/$stamp-$nonce"
  [[ ! -e "$archive_dir" ]] || die "refusing to overwrite archive directory"
  install -d -m 0700 "$ARCHIVE_MOUNT/$ARCHIVE_SUBDIR" "$archive_dir"
  install -m 0600 "$source_block" "$archive_dir/original-normal-env.bin"
  install -m 0600 "$preimage" "$archive_dir/modified-clone-recovery-env-before.bin"

  source_hash="$(sha256_file "$archive_dir/original-normal-env.bin")"
  preimage_hash="$(sha256_file "$archive_dir/modified-clone-recovery-env-before.bin")"
  [[ "$source_hash" == "$NORMAL_ENV_SHA256" ]] \
    || die "archived normal environment hash mismatch"
  [[ "$preimage_hash" == "$RECOVERY_ENV_SHA256" ]] \
    || die "archived recovery preimage hash mismatch"
  cmp -s "$source_block" "$archive_dir/original-normal-env.bin" \
    || die "archived normal environment differs byte-for-byte"
  cmp -s "$preimage" "$archive_dir/modified-clone-recovery-env-before.bin" \
    || die "archived recovery preimage differs byte-for-byte"

  {
    printf '%s  %s\n' "$NORMAL_ENV_SHA256" original-normal-env.bin
    printf '%s  %s\n' "$RECOVERY_ENV_SHA256" \
      modified-clone-recovery-env-before.bin
  } > "$archive_dir/SHA256SUMS"
  chmod 0600 "$archive_dir/SHA256SUMS"
  {
    printf 'status=preimages-archived-before-carrier-write\n'
    printf 'modified_clone_bytes=%s\n' "$MODIFIED_DISK_BYTES"
    printf 'modified_clone_sector0_sha256=%s\n' "$MODIFIED_SECTOR0_SHA256"
    printf 'environment_offset_bytes=%s\n' "$ENV_OFFSET_BYTES"
    printf 'environment_length_bytes=%s\n' "$ENV_BLOCK_BYTES"
    printf 'normal_environment_sha256=%s\n' "$NORMAL_ENV_SHA256"
    printf 'recovery_preimage_sha256=%s\n' "$RECOVERY_ENV_SHA256"
  } > "$archive_dir/METADATA"
  chmod 0600 "$archive_dir/METADATA"
  (
    cd "$archive_dir"
    sha256sum -c SHA256SUMS
  )
  sync
  umount "$ARCHIVE_MOUNT"
  ARCHIVE_MOUNTED_BY_US=0
  blockdev --setro "$ARCHIVE_PART"
  ARCHIVE_PART_RW_BY_US=0
  blockdev --setro "$ARCHIVE_DISK"
  ARCHIVE_PARENT_RW_BY_US=0
  require_disk_tree_ro "$ARCHIVE_DISK"
  require_disk_unmounted "$ARCHIVE_DISK"

  # Reopen only read-only after the write cache has been synced and the
  # filesystem unmounted. This verifies the persisted bytes, not merely the
  # pre-unmount page-cache view.
  mount -t ext4 -o ro,noload "$ARCHIVE_PART" "$ARCHIVE_MOUNT"
  ARCHIVE_MOUNTED_BY_US=1
  (
    cd "$archive_dir"
    sha256sum -c SHA256SUMS
  )
  cmp -s "$source_block" "$archive_dir/original-normal-env.bin" \
    || die "post-unmount archived normal environment differs"
  cmp -s "$preimage" "$archive_dir/modified-clone-recovery-env-before.bin" \
    || die "post-unmount archived recovery preimage differs"
  umount "$ARCHIVE_MOUNT"
  ARCHIVE_MOUNTED_BY_US=0
  require_disk_tree_ro "$ARCHIVE_DISK"
  require_disk_unmounted "$ARCHIVE_DISK"
  log "both 4 KiB rollback blocks archived and verified on POD3BACKUP"
  log "archive directory: $ARCHIVE_SUBDIR/$stamp-$nonce"
}

write_normal_environment() {
  local immediate_preimage="$1" after="$2" device
  local prefix_before="$WORK_DIR/raw-prefix-before.bin"
  local prefix_after="$WORK_DIR/raw-prefix-after.bin"
  local prefix_bytes="$P1_START_BYTES"
  local tail_offset="$((ENV_OFFSET_BYTES + ENV_BLOCK_BYTES))"

  read_env_block "$TARGET" "$immediate_preimage"
  [[ "$(sha256_file "$immediate_preimage")" == "$RECOVERY_ENV_SHA256" ]] \
    || die "last-moment target preimage check failed before write window"
  dd if="$TARGET" of="$prefix_before" bs=1048576 count=8 \
    iflag=fullblock status=none
  [[ "$(stat -c %s "$prefix_before")" == "$prefix_bytes" ]] \
    || die "pre-write raw-prefix capture has the wrong byte length"

  blockdev --setrw "$TARGET"
  TARGET_PARENT_RW_BY_US=1

  # Opening the parent can release child RO flags. Re-assert and verify every
  # child after the parent is open, before the raw pre-partition write.
  for device in "$P1" "$P2" "$P3" "$P4"; do
    blockdev --setro "$device"
  done
  [[ "$(blockdev --getro "$TARGET")" == "0" ]] \
    || die "modified-clone parent did not enter the intended write window"
  for device in "$P1" "$P2" "$P3" "$P4"; do
    [[ "$(blockdev --getro "$device")" == "1" ]] \
      || die "child partition is not read-only after parent opened: $device"
  done
  require_disk_unmounted "$TARGET"

  dd if="$SOURCE_ENV" of="$TARGET" bs="$ENV_BLOCK_BYTES" \
    seek="$ENV_SKIP_BLOCKS" count=1 iflag=fullblock \
    conv=notrunc,fsync status=none
  blockdev --flushbufs "$TARGET"

  for device in "$P1" "$P2" "$P3" "$P4"; do
    blockdev --setro "$device"
  done
  blockdev --setro "$TARGET"
  for device in "$P1" "$P2" "$P3" "$P4"; do
    blockdev --setro "$device"
  done
  TARGET_PARENT_RW_BY_US=0
  require_disk_tree_ro "$TARGET"
  require_disk_unmounted "$TARGET"

  dd if="$TARGET" of="$prefix_after" bs=1048576 count=8 \
    iflag=fullblock status=none
  [[ "$(stat -c %s "$prefix_after")" == "$prefix_bytes" ]] \
    || die "post-write raw-prefix capture has the wrong byte length"
  cmp -n "$ENV_OFFSET_BYTES" "$prefix_before" "$prefix_after" \
    || die "a byte before the environment range changed unexpectedly"
  cmp -i "$tail_offset:$tail_offset" "$prefix_before" "$prefix_after" \
    || die "a byte after the environment range changed unexpectedly"

  read_env_block "$TARGET" "$after"
  cmp -s "$SOURCE_ENV" "$after" \
    || die "post-write environment reread is not byte-identical to source"
  require_normal_environment "$after"
  [[ "$(sha256_sector0 "$TARGET")" == "$MODIFIED_SECTOR0_SHA256" ]] \
    || die "sector 0 changed unexpectedly"
}

cleanup() {
  local rc=$?
  local cleanup_failed=0 target device

  trap - EXIT
  set +e

  for ((target=${#TARGET_MOUNTS_BY_US[@]}-1; target>=0; target--)); do
    if mountpoint -q "${TARGET_MOUNTS_BY_US[target]}"; then
      umount "${TARGET_MOUNTS_BY_US[target]}" || cleanup_failed=1
    fi
  done
  TARGET_MOUNTS_BY_US=()

  if [[ "$ARCHIVE_MOUNTED_BY_US" -eq 1 ]] && mountpoint -q "$ARCHIVE_MOUNT"; then
    sync
    umount "$ARCHIVE_MOUNT" || cleanup_failed=1
    ARCHIVE_MOUNTED_BY_US=0
  fi
  if [[ "$ARCHIVE_PART_RW_BY_US" -eq 1 && -b "$ARCHIVE_PART" ]]; then
    blockdev --setro "$ARCHIVE_PART" || cleanup_failed=1
    ARCHIVE_PART_RW_BY_US=0
  fi
  if [[ "$ARCHIVE_PARENT_RW_BY_US" -eq 1 && -b "$ARCHIVE_DISK" ]]; then
    blockdev --setro "$ARCHIVE_DISK" || cleanup_failed=1
    ARCHIVE_PARENT_RW_BY_US=0
  fi
  if [[ -n "$ARCHIVE_DISK" && -b "$ARCHIVE_DISK" ]]; then
    while read -r device; do
      [[ -n "$device" ]] || continue
      blockdev --setro "$device" || cleanup_failed=1
      [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
        || cleanup_failed=1
    done < <(lsblk -nrpo NAME "$ARCHIVE_DISK")
  fi

  if [[ "$TARGET_PARENT_RW_BY_US" -eq 1 && -b "$TARGET" ]]; then
    for device in "$P1" "$P2" "$P3" "$P4"; do
      [[ -b "$device" ]] || continue
      blockdev --setro "$device" || cleanup_failed=1
    done
    blockdev --setro "$TARGET" || cleanup_failed=1
    TARGET_PARENT_RW_BY_US=0
  fi
  if [[ -n "$TARGET" && -b "$TARGET" ]]; then
    while read -r device; do
      [[ -n "$device" ]] || continue
      blockdev --setro "$device" || cleanup_failed=1
      [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
        || cleanup_failed=1
    done < <(lsblk -nrpo NAME "$TARGET")
  fi

  if [[ -n "$WORK_DIR" && -d "$WORK_DIR" ]]; then
    find "$WORK_DIR" -xdev -depth -delete 2>/dev/null || cleanup_failed=1
  fi

  if [[ "$cleanup_failed" -ne 0 ]]; then
    echo "CRITICAL: cleanup did not restore every media boundary" >&2
    rc=1
  fi
  exit "$rc"
}
trap cleanup EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --source) SOURCE="${2:-}"; shift 2 ;;
    --target) TARGET="${2:-}"; shift 2 ;;
    --source-env) SOURCE_ENV="${2:-}"; shift 2 ;;
    --archive-disk) ARCHIVE_DISK="${2:-}"; shift 2 ;;
    --execute) EXECUTE=1; shift ;;
    --confirm-target-bytes) CONFIRM_TARGET_BYTES="${2:-}"; shift 2 ;;
    --confirm-offset-bytes) CONFIRM_OFFSET_BYTES="${2:-}"; shift 2 ;;
    --i-understand-this-writes-exactly-4096-bytes-to-the-modified-clone)
      ACK=1
      shift
      ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

[[ "$EUID" -eq 0 ]] || die "run as root for authoritative block-device gates"
for command in awk blkid blockdev cmp dd findmnt grep install lsblk mount \
  mountpoint readlink sfdisk sha256sum stat tail tr umount; do
  command -v "$command" >/dev/null 2>&1 || die "required command missing: $command"
done

[[ "$ENV_OFFSET_BYTES" -eq "$((ENV_SKIP_BLOCKS * ENV_BLOCK_BYTES))" ]] \
  || die "internal environment offset arithmetic mismatch"
[[ "$P1_START_BYTES" -eq "$((P1_START_SECTORS * SECTOR_BYTES))" ]] \
  || die "internal partition-1 offset arithmetic mismatch"
(( ENV_OFFSET_BYTES + ENV_BLOCK_BYTES < P1_START_BYTES )) \
  || die "environment range is not wholly before partition 1"

WORK_DIR="$(mktemp -d /run/pod3-normal-carrier.XXXXXX)"
chmod 0700 "$WORK_DIR"

if [[ "$MODE" == "capture" ]]; then
  [[ -n "$SOURCE" ]] || die "capture requires --source"
  [[ -z "$TARGET" && -z "$SOURCE_ENV" && -z "$ARCHIVE_DISK" ]] \
    || die "capture accepts only --source"
  [[ "$EXECUTE" -eq 0 && "$ACK" -eq 0 ]] \
    || die "capture has no execute mode"
  SOURCE="$(readlink -f "$SOURCE")"

  CALLER_UID="${SUDO_UID:-0}"
  CALLER_GID="${SUDO_GID:-0}"
  [[ "$CALLER_UID" =~ ^[0-9]+$ && "$CALLER_GID" =~ ^[0-9]+$ ]] \
    || die "invalid invoking-user identity"
  CAPTURE_DIR="/run/user/$CALLER_UID/pod3-normal-carrier"
  CAPTURE_FILE="$CAPTURE_DIR/original-normal-env.bin"
  install -d -m 0700 -o "$CALLER_UID" -g "$CALLER_GID" "$CAPTURE_DIR"

  validate_original "$WORK_DIR/original-normal-env.bin"
  if [[ -e "$CAPTURE_FILE" ]]; then
    [[ -f "$CAPTURE_FILE" && ! -L "$CAPTURE_FILE" ]] \
      || die "existing capture path is not a regular file"
    [[ "$(stat -c %u "$CAPTURE_FILE")" == "$CALLER_UID" \
      && $((8#$(stat -c %a "$CAPTURE_FILE") & 8#077)) -eq 0 ]] \
      || die "existing capture file ownership or mode is not private"
    require_normal_environment "$CAPTURE_FILE"
    log "existing protected volatile source already verifies: $CAPTURE_FILE"
  else
    install -m 0600 -o "$CALLER_UID" -g "$CALLER_GID" \
      "$WORK_DIR/original-normal-env.bin" "$CAPTURE_FILE"
    require_normal_environment "$CAPTURE_FILE"
    log "captured exact normal environment to protected volatile storage"
  fi
  log "source hash: $NORMAL_ENV_SHA256"
  log "source disk remains unmounted and kernel read-only"
  log "physically remove the original before any apply-mode run"
  exit 0
fi

[[ -n "$TARGET" ]] || die "apply requires --target"
[[ -n "$SOURCE_ENV" ]] || die "apply requires --source-env"
[[ -n "$ARCHIVE_DISK" ]] || die "apply requires --archive-disk"
[[ -z "$SOURCE" ]] || die "apply does not accept --source"

TARGET="$(readlink -f "$TARGET")"
ARCHIVE_DISK="$(readlink -f "$ARCHIVE_DISK")"
[[ -f "$SOURCE_ENV" && ! -L "$SOURCE_ENV" ]] \
  || die "source environment must be a regular non-symlink file"
SOURCE_ENV="$(readlink -f "$SOURCE_ENV")"
[[ "$SOURCE_ENV" =~ ^/run/user/[0-9]+/pod3-normal-carrier/original-normal-env[.]bin$ ]] \
  || die "source environment must be the protected volatile capture path"
[[ $((8#$(stat -c %a "$SOURCE_ENV") & 8#077)) -eq 0 ]] \
  || die "source environment must not be group/world accessible"
require_normal_environment "$SOURCE_ENV"

P1_MOUNT="$WORK_DIR/p1"
P3_MOUNT="$WORK_DIR/p3"
P4_MOUNT="$WORK_DIR/p4"
ARCHIVE_MOUNT="$WORK_DIR/archive"
install -d -m 0700 "$P1_MOUNT" "$P3_MOUNT" "$P4_MOUNT" "$ARCHIVE_MOUNT"

require_original_absent
validate_target "$RECOVERY_ENV_SHA256" "$WORK_DIR/target-preimage.bin"
validate_archive_disk

if [[ "$EXECUTE" -eq 0 ]]; then
  log "dry-run passed: source, exact modified clone, recovery preimage, safety markers, and POD3BACKUP all verify"
  log "would archive both 4 KiB blocks, then write exactly 4096 bytes at byte offset $ENV_OFFSET_BYTES"
  log "would open parent, re-lock and verify p1-p4, write, flush, relock, and independently reread"
  exit 0
fi

[[ "$ACK" -eq 1 ]] \
  || die "--execute requires the exact 4096-byte write acknowledgement"
[[ "$CONFIRM_TARGET_BYTES" == "$MODIFIED_DISK_BYTES" ]] \
  || die "--confirm-target-bytes must equal $MODIFIED_DISK_BYTES"
[[ "$CONFIRM_OFFSET_BYTES" == "$ENV_OFFSET_BYTES" ]] \
  || die "--confirm-offset-bytes must equal $ENV_OFFSET_BYTES"

archive_environment_blocks "$SOURCE_ENV" "$WORK_DIR/target-preimage.bin"
require_original_absent
validate_target "$RECOVERY_ENV_SHA256" "$WORK_DIR/target-preimage-rechecked.bin"
write_normal_environment "$WORK_DIR/immediate-preimage.bin" "$WORK_DIR/after.bin"
validate_target "$NORMAL_ENV_SHA256" "$WORK_DIR/final-reread.bin"
validate_archive_disk

log "SUCCESS: modified clone now carries the exact normal eMMC-selection environment"
log "verified postimage hash: $NORMAL_ENV_SHA256"
log "modified clone and POD3BACKUP are unmounted and kernel read-only"
log "no Pod power or eMMC access occurred"
