#!/usr/bin/env bash
# Read-only Pod 3 eMMC boot0/boot1 and EXT_CSD evidence capture.
#
# This file is a reviewed runtime source, not an installer.  It must not be
# copied to or enabled on the recovery clone until a separate preparation
# operation is reviewed and explicitly authorized.
set -Eeuo pipefail

STAGE_LABEL="POD3STAGE"
STAGE_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"
STAGE_PARTUUID="51a45943-04"
STAGE_MARKER="POD3_ONCARD_STAGE_TARGET_OK"
STAGE_PARTITION_NUMBER="4"
STAGE_PARTITION_START_SECTORS="26505216"
STAGE_PARTITION_SECTORS="98230272"
STAGE_PARTITION_BYTES="50293899264"
RECOVERY_DISK_BYTES="63864569856"
EMMC_USER_BYTES="15634268160"
EMMC_USER_SECTORS="30535680"
EMMC_BOOT_BYTES="4194304"
EMMC_BOOT_SECTORS="8192"
EMMC_RPMB_BYTES="4194304"
CAPTURE_SUBDIR="eight-pod3-hardware-region-capture"
EXTCSD_HELPER="/opt/eight-local/bin/read_mmc_extcsd.py"
EXTCSD_HELPER_SHA256="caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499"
CAPTURE_REQUIRED_FREE_BYTES="33554432"
LOG_DIR="/run/pod3-emmc-hardware-capture"
MOUNT_DIR="/mnt/pod3-stage"

OUT_DIR=""
OUT_DIR_CREATED=0
STAGE_PART=""
STAGE_DISK=""
EMMC=""
BOOT0=""
BOOT1=""
STAGE_MOUNTED=0
RUN_COMPLETE=0
LOG_CAPTURE_ACTIVE=0
LOG_TEE_PID=""

mkdir -p "$LOG_DIR"
: > "$LOG_DIR/run.log"
exec 3>&1 4>&2
exec > >(tee -a "$LOG_DIR/run.log" >&3) 2>&1
LOG_TEE_PID="${!:-}"
LOG_CAPTURE_ACTIVE=1

log() {
  echo "[pod3-emmc-hardware-capture] $(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >&2
}

fail() {
  log "ERROR: $*"
  exit 1
}

stop_log_capture() {
  if [[ "$LOG_CAPTURE_ACTIVE" -eq 1 ]]; then
    exec 1>&3 2>&4
    LOG_CAPTURE_ACTIVE=0
    if [[ -n "$LOG_TEE_PID" ]]; then
      wait "$LOG_TEE_PID" 2>/dev/null || true
    fi
  fi
}

write_status_file() {
  local name="$1"
  local status="$2"
  local exit_code="$3"
  local tmp

  [[ -n "$OUT_DIR" && -d "$OUT_DIR" ]] || return 1
  tmp="$OUT_DIR/.$name.tmp.$$"
  {
    printf 'stage=emmc-hardware-region-capture\n'
    printf 'status=%s\n' "$status"
    printf 'timestamp_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'exit_code=%s\n' "$exit_code"
    printf 'stage_partition=%s\n' "${STAGE_PART:-unknown}"
    printf 'stage_disk=%s\n' "${STAGE_DISK:-unknown}"
    printf 'emmc=%s\n' "${EMMC:-unresolved}"
    printf 'boot0=%s\n' "${BOOT0:-unresolved}"
    printf 'boot1=%s\n' "${BOOT1:-unresolved}"
    printf 'run_directory=%s\n' "${OUT_DIR:-unresolved}"
  } > "$tmp" || return 1
  mv -f "$tmp" "$OUT_DIR/$name" || return 1
}

finish() {
  local original_rc="$?"
  local final_rc="$original_rc"
  local cleanup_note=""

  trap - EXIT
  set +e

  if [[ "$RUN_COMPLETE" -ne 1 && "$final_rc" -eq 0 ]]; then
    final_rc=1
  fi

  if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 ]]; then
    log "hardware-region capture and source reread hashes complete"
  else
    log "hardware-region capture did not complete cleanly; exit code: $final_rc"
  fi

  stop_log_capture

  if [[ "$OUT_DIR_CREATED" -eq 1 && -n "$OUT_DIR" && -d "$OUT_DIR" \
    && "$STAGE_MOUNTED" -eq 1 ]]; then
    if ! cp "$LOG_DIR/run.log" "$OUT_DIR/run.log"; then
      final_rc=1
      cleanup_note="log-copy-failed"
    fi

    if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 ]]; then
      if write_status_file "STATUS_SUCCESS" "success" "0"; then
        rm -f "$OUT_DIR/STATUS_IN_PROGRESS" "$OUT_DIR/STATUS_FAILED"
      else
        final_rc=1
        cleanup_note="${cleanup_note:+$cleanup_note,}success-marker-failed"
        rm -f "$OUT_DIR/STATUS_SUCCESS"
        write_status_file "STATUS_FAILED" \
          "failed:$cleanup_note" "$final_rc" || true
      fi
    else
      if write_status_file "STATUS_FAILED" \
        "failed${cleanup_note:+:$cleanup_note}" "$final_rc"; then
        rm -f "$OUT_DIR/STATUS_IN_PROGRESS" "$OUT_DIR/STATUS_SUCCESS"
      else
        cleanup_note="${cleanup_note:+$cleanup_note,}failure-marker-failed"
      fi
    fi

    if ! sync; then
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}stage-sync-failed"
      rm -f "$OUT_DIR/STATUS_SUCCESS"
      write_status_file "STATUS_FAILED" \
        "failed:$cleanup_note" "$final_rc" || true
    fi
    if ! umount "$MOUNT_DIR"; then
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}stage-unmount-failed"
      if mountpoint -q "$MOUNT_DIR"; then
        rm -f "$OUT_DIR/STATUS_SUCCESS"
        write_status_file "STATUS_FAILED" \
          "failed:$cleanup_note" "$final_rc" || true
        sync
      fi
    else
      STAGE_MOUNTED=0
    fi
  elif [[ "$STAGE_MOUNTED" -eq 1 ]]; then
    sync
    if umount "$MOUNT_DIR"; then
      STAGE_MOUNTED=0
    else
      final_rc=1
    fi
  fi

  if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 \
    && "$STAGE_MOUNTED" -eq 0 ]]; then
    printf '%s\n' \
      "[pod3-emmc-hardware-capture] capture succeeded; requesting clean poweroff" >&3
  elif [[ "$final_rc" -ne 0 ]]; then
    printf '%s\n' \
      "[pod3-emmc-hardware-capture] FAILED; requesting clean poweroff, then inspect STATUS_FAILED and run.log" >&4
  fi

  if command -v systemctl >/dev/null 2>&1; then
    systemctl --no-block poweroff >&3 2>&4 || {
      printf '%s\n' \
        "[pod3-emmc-hardware-capture] WARNING: clean poweroff request failed; power remains on" >&4
    }
  else
    printf '%s\n' \
      "[pod3-emmc-hardware-capture] WARNING: systemctl unavailable; power remains on" >&4
  fi

  exit "$final_rc"
}

trap finish EXIT

part_path() {
  local disk="$1"
  local number="$2"
  case "$disk" in
    *[0-9]) printf '%sp%s' "$disk" "$number" ;;
    *) printf '%s%s' "$disk" "$number" ;;
  esac
}

label_of() {
  blkid -s LABEL -o value "$1" 2>/dev/null || true
}

disk_from_part() {
  local part="$1"
  local parent
  local parents=()

  mapfile -t parents < <(
    lsblk -no PKNAME "$part" 2>/dev/null | awk 'NF { print $1 }'
  )
  [[ "${#parents[@]}" -eq 1 ]] \
    || fail "expected exactly one parent disk for $part, found ${#parents[@]}"
  parent="${parents[0]}"
  [[ -b "/dev/$parent" ]] \
    || fail "resolved parent is not a block device for $part: /dev/$parent"
  readlink -f "/dev/$parent"
}

partition_number_of() {
  local part="$1"
  local name number_file number

  name="$(basename "$(readlink -f "$part")")"
  number_file="/sys/class/block/$name/partition"
  [[ -r "$number_file" ]] \
    || fail "partition-number metadata is missing for $part"
  number="$(tr -d '[:space:]' < "$number_file")"
  [[ "$number" =~ ^[0-9]+$ ]] \
    || fail "invalid partition number for $part: $number"
  printf '%s\n' "$number"
}

partition_sysfs_value() {
  local part="$1"
  local field="$2"
  local name value_file value

  name="$(basename "$(readlink -f "$part")")"
  value_file="/sys/class/block/$name/$field"
  [[ -r "$value_file" ]] \
    || fail "sysfs $field metadata is missing for $part"
  value="$(tr -d '[:space:]' < "$value_file")"
  [[ "$value" =~ ^[0-9]+$ ]] \
    || fail "invalid sysfs $field value for $part: $value"
  printf '%s\n' "$value"
}

partition_on_disk_by_number() {
  local disk="$1"
  local wanted="$2"
  local number_file part number parent
  local matches=()

  for number_file in /sys/class/block/*/partition; do
    [[ -r "$number_file" ]] || continue
    number="$(tr -d '[:space:]' < "$number_file")"
    [[ "$number" == "$wanted" ]] || continue
    part="/dev/$(basename "$(dirname "$number_file")")"
    [[ -b "$part" ]] || continue
    parent="$(disk_from_part "$part")"
    [[ "$parent" == "$disk" ]] || continue
    matches+=("$part")
  done

  [[ "${#matches[@]}" -le 1 ]] \
    || fail "found multiple partition-$wanted children of $disk: ${matches[*]}"
  [[ "${#matches[@]}" -eq 1 ]] || return 1
  printf '%s\n' "${matches[0]}"
}

is_triad_disk() {
  local disk="$1"
  [[ -b "$(part_path "$disk" 1)" && -b "$(part_path "$disk" 2)" \
    && -b "$(part_path "$disk" 3)" ]] || return 1
  [[ "$(label_of "$(part_path "$disk" 1)")" == "A" ]] || return 1
  [[ "$(label_of "$(part_path "$disk" 2)")" == "B" ]] || return 1
  [[ "$(label_of "$(part_path "$disk" 3)")" == "cage" ]] || return 1
}

is_nonremovable_mmc() {
  local disk="$1"
  local name removable
  name="$(basename "$disk")"
  [[ "$name" == mmcblk* ]] || return 1
  [[ -r "/sys/block/$name/removable" ]] || return 1
  removable="$(tr -d '[:space:]' < "/sys/block/$name/removable")"
  [[ "$removable" == "0" ]] || return 1
}

mount_stage_target() {
  local root_source root_disk root_part_number expected_stage_part
  local stage_part_number stage_bytes disk_bytes stage_uuid stage_partuuid
  local marker_value mounted_source mounted_target fstype options
  local stage_parts=()

  mapfile -t stage_parts < <(
    blkid -t "UUID=$STAGE_UUID" -o device 2>/dev/null || true
  )
  [[ "${#stage_parts[@]}" -eq 1 ]] \
    || fail "expected exactly one partition with stage UUID $STAGE_UUID, found ${#stage_parts[@]}"
  STAGE_PART="$(readlink -f "${stage_parts[0]}")"
  STAGE_DISK="$(disk_from_part "$STAGE_PART")"
  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  [[ -n "$root_source" ]] || fail "could not determine recovery root source"
  root_source="$(readlink -f "$root_source" 2>/dev/null || printf '%s' "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  root_part_number="$(partition_number_of "$root_source")"
  stage_part_number="$(partition_number_of "$STAGE_PART")"

  [[ "$root_part_number" == "1" ]] \
    || fail "recovery root must be partition 1, got partition $root_part_number"
  [[ "$STAGE_DISK" == "$root_disk" ]] \
    || fail "stage partition is not on the recovery root disk"
  [[ "$stage_part_number" == "$STAGE_PARTITION_NUMBER" ]] \
    || fail "stage target must be partition $STAGE_PARTITION_NUMBER"
  [[ "$(partition_sysfs_value "$STAGE_PART" start)" \
    == "$STAGE_PARTITION_START_SECTORS" ]] \
    || fail "stage partition start sector mismatch"
  [[ "$(partition_sysfs_value "$STAGE_PART" size)" \
    == "$STAGE_PARTITION_SECTORS" ]] \
    || fail "stage partition sector count mismatch"
  expected_stage_part="$(
    partition_on_disk_by_number "$root_disk" "$STAGE_PARTITION_NUMBER"
  )" || fail "recovery root disk has no partition $STAGE_PARTITION_NUMBER"
  [[ "$expected_stage_part" == "$STAGE_PART" ]] \
    || fail "fixed-UUID target is not the recovery disk's partition 4"
  is_triad_disk "$root_disk" \
    || fail "recovery root disk lacks the expected A/B/cage triad"

  disk_bytes="$(blockdev --getsize64 "$root_disk" 2>/dev/null || true)"
  stage_bytes="$(blockdev --getsize64 "$STAGE_PART" 2>/dev/null || true)"
  [[ "$disk_bytes" == "$RECOVERY_DISK_BYTES" ]] \
    || fail "recovery disk size mismatch: $disk_bytes"
  [[ "$stage_bytes" == "$STAGE_PARTITION_BYTES" ]] \
    || fail "stage partition size mismatch: $stage_bytes"
  [[ "$(label_of "$STAGE_PART")" == "$STAGE_LABEL" ]] \
    || fail "stage partition label mismatch"
  stage_uuid="$(blkid -s UUID -o value "$STAGE_PART" 2>/dev/null || true)"
  [[ "$stage_uuid" == "$STAGE_UUID" ]] || fail "stage UUID mismatch"
  stage_partuuid="$(blkid -s PARTUUID -o value "$STAGE_PART" 2>/dev/null || true)"
  [[ "$stage_partuuid" == "$STAGE_PARTUUID" ]] \
    || fail "stage PARTUUID mismatch"
  fstype="$(blkid -s TYPE -o value "$STAGE_PART" 2>/dev/null || true)"
  [[ "$fstype" == "ext4" ]] || fail "stage target is not ext4"

  mounted_target="$(findmnt -rn -S "$STAGE_PART" -o TARGET 2>/dev/null | head -n1 || true)"
  [[ -z "$mounted_target" || "$mounted_target" == "$MOUNT_DIR" ]] \
    || fail "stage target is mounted at unexpected path: $mounted_target"

  mkdir -p "$MOUNT_DIR"
  if ! mountpoint -q "$MOUNT_DIR"; then
    mount -o rw "$STAGE_PART" "$MOUNT_DIR" \
      || fail "failed to mount stage target"
  else
    mounted_source="$(findmnt -n -o SOURCE --target "$MOUNT_DIR" 2>/dev/null || true)"
    mounted_source="$(readlink -f "$mounted_source" 2>/dev/null || printf '%s' "$mounted_source")"
    [[ "$mounted_source" == "$STAGE_PART" ]] \
      || fail "$MOUNT_DIR is mounted from the wrong source"
  fi
  STAGE_MOUNTED=1

  fstype="$(findmnt -n -o FSTYPE --target "$MOUNT_DIR" 2>/dev/null || true)"
  options="$(findmnt -n -o OPTIONS --target "$MOUNT_DIR" 2>/dev/null || true)"
  [[ "$fstype" == "ext4" ]] || fail "mounted stage target is not ext4"
  [[ ",$options," == *,rw,* ]] || fail "stage target is not mounted read-write"
  [[ -f "$MOUNT_DIR/$STAGE_MARKER" ]] \
    || fail "stage marker is missing"

  marker_value="$(
    awk -F= '$1 == "partition_number" { print $2 }' \
      "$MOUNT_DIR/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_PARTITION_NUMBER" ]] \
    || fail "stage marker partition number mismatch"
  marker_value="$(
    awk -F= '$1 == "partition_bytes" { print $2 }' \
      "$MOUNT_DIR/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_PARTITION_BYTES" ]] \
    || fail "stage marker byte size mismatch"
  marker_value="$(
    awk -F= '$1 == "uuid" { print $2 }' "$MOUNT_DIR/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_UUID" ]] || fail "stage marker UUID mismatch"
  marker_value="$(
    awk -F= '$1 == "partuuid" { print $2 }' "$MOUNT_DIR/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_PARTUUID" ]] \
    || fail "stage marker PARTUUID mismatch"

  mkdir -p "$MOUNT_DIR/$CAPTURE_SUBDIR" \
    || fail "failed to create capture parent directory"
  [[ -w "$MOUNT_DIR/$CAPTURE_SUBDIR" ]] \
    || fail "capture parent directory is not writable"
}

find_emmc_candidate() {
  local root_source root_disk root_part_number sysdisk disk unexpected_p4
  local candidates=()

  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  [[ -n "$root_source" ]] || fail "could not determine recovery root source"
  root_source="$(readlink -f "$root_source" 2>/dev/null || printf '%s' "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  root_part_number="$(partition_number_of "$root_source")"
  [[ "$root_part_number" == "1" ]] \
    || fail "recovery root must be partition 1"

  for sysdisk in /sys/block/mmcblk*; do
    [[ -e "$sysdisk" ]] || continue
    disk="/dev/$(basename "$sysdisk")"
    [[ -b "$disk" ]] || continue
    [[ "$disk" == "$root_disk" ]] && continue
    if ! is_nonremovable_mmc "$disk"; then
      log "skipping non-eMMC-like disk: $disk"
      continue
    fi
    if is_triad_disk "$disk"; then
      if unexpected_p4="$(
        partition_on_disk_by_number "$disk" 4
      )"; then
        fail "eMMC candidate unexpectedly has partition 4: $unexpected_p4"
      fi
      candidates+=("$disk")
    fi
  done

  [[ "${#candidates[@]}" -eq 1 ]] \
    || fail "expected exactly one non-root A/B/cage eMMC, found ${#candidates[@]}: ${candidates[*]:-none}"
  EMMC="${candidates[0]}"
  [[ "$EMMC" != "$STAGE_DISK" ]] \
    || fail "selected eMMC is the stage/recovery disk"
}

assert_emmc_unmounted() {
  local emmc="$1"
  local source target

  while read -r source target; do
    [[ -n "$source" ]] || continue
    source="$(readlink -f "$source" 2>/dev/null || printf '%s' "$source")"
    case "$source" in
      "$emmc"|"$emmc"p[0-9]*|"$emmc"boot[01])
        fail "eMMC source is mounted at $target: $source"
        ;;
    esac
  done < <(findmnt -rn -o SOURCE,TARGET 2>/dev/null || true)
}

lock_block_device_readonly() {
  local device="$1"
  local ro

  [[ -b "$device" ]] || fail "read-only target is not a block device: $device"
  blockdev --setro "$device" \
    || fail "failed to set kernel read-only flag on $device"
  ro="$(blockdev --getro "$device" 2>/dev/null || true)"
  [[ "$ro" == "1" ]] \
    || fail "kernel read-only verification failed for $device"
  printf '%s read_only=%s\n' "$device" "$ro" \
    >> "$OUT_DIR/emmc-kernel-readonly.txt" \
    || fail "failed to record eMMC read-only state"
}

assert_mmc_hardware_region_identity() {
  local emmc="$1"
  local region="$2"
  local expected_suffix="$3"
  local sys_block_root="$4"
  local emmc_name region_name emmc_sysfs region_sysfs region_device
  local card_type_file card_type

  [[ "$expected_suffix" == "boot0" || "$expected_suffix" == "boot1" ]] \
    || fail "invalid expected MMC hardware-region suffix: $expected_suffix"

  emmc_name="$(basename "$(readlink -f "$emmc")")"
  region_name="$(basename "$(readlink -f "$region")")"
  [[ "$emmc_name" =~ ^mmcblk[0-9]+$ ]] \
    || fail "selected eMMC has an invalid kernel name: $emmc_name"
  [[ "$region_name" == "${emmc_name}${expected_suffix}" ]] \
    || fail "MMC hardware-region name does not match selected eMMC: $region_name"

  [[ -d "$sys_block_root" ]] \
    || fail "sysfs block root is unavailable: $sys_block_root"
  emmc_sysfs="$(
    readlink -f "$sys_block_root/$emmc_name" 2>/dev/null || true
  )"
  region_sysfs="$(
    readlink -f "$sys_block_root/$region_name" 2>/dev/null || true
  )"
  region_device="$(
    readlink -f "$sys_block_root/$region_name/device" 2>/dev/null || true
  )"
  [[ -n "$emmc_sysfs" && -d "$emmc_sysfs" ]] \
    || fail "selected eMMC sysfs path is unavailable: $emmc_name"
  [[ -n "$region_sysfs" && -d "$region_sysfs" ]] \
    || fail "MMC hardware-region sysfs path is unavailable: $region_name"
  [[ "$region_sysfs" == "$emmc_sysfs/$region_name" ]] \
    || fail "MMC hardware region is not nested under selected eMMC: $region_name"
  [[ "$region_device" == "$emmc_sysfs" ]] \
    || fail "MMC hardware-region device link does not resolve to selected eMMC: $region_name"

  card_type_file="$emmc_sysfs/device/type"
  [[ -r "$card_type_file" ]] \
    || fail "selected eMMC card type is unavailable: $card_type_file"
  card_type="$(tr -d '[:space:]' < "$card_type_file")"
  [[ "$card_type" == "MMC" ]] \
    || fail "selected hardware region does not belong to an MMC card: $card_type"
}

resolve_and_lock_emmc_regions() {
  local emmc_name boot_name expected_suffix force_ro_file force_ro_value
  local size sectors device
  local user_devices=(
    "$EMMC"
    "$(part_path "$EMMC" 1)"
    "$(part_path "$EMMC" 2)"
    "$(part_path "$EMMC" 3)"
  )

  size="$(blockdev --getsize64 "$EMMC" 2>/dev/null || true)"
  sectors="$(blockdev --getsz "$EMMC" 2>/dev/null || true)"
  [[ "$size" == "$EMMC_USER_BYTES" ]] \
    || fail "eMMC user-area size is $size, expected $EMMC_USER_BYTES"
  [[ "$sectors" == "$EMMC_USER_SECTORS" ]] \
    || fail "eMMC user-area sectors are $sectors, expected $EMMC_USER_SECTORS"

  : > "$OUT_DIR/emmc-kernel-readonly.txt" \
    || fail "failed to create read-only evidence"
  for device in "${user_devices[@]}"; do
    lock_block_device_readonly "$device"
  done

  emmc_name="$(basename "$EMMC")"
  BOOT0="/dev/${emmc_name}boot0"
  BOOT1="/dev/${emmc_name}boot1"
  for expected_suffix in boot0 boot1; do
    device="/dev/${emmc_name}${expected_suffix}"
    [[ -b "$device" ]] \
      || fail "expected eMMC hardware boot block device is missing: $device"
    assert_mmc_hardware_region_identity \
      "$EMMC" "$device" "$expected_suffix" "/sys/block"
    boot_name="$(basename "$device")"
    force_ro_file="/sys/class/block/$boot_name/force_ro"
    [[ -r "$force_ro_file" ]] \
      || fail "force_ro state is unavailable for $device"
    force_ro_value="$(tr -d '[:space:]' < "$force_ro_file")"
    [[ "$force_ro_value" == "1" ]] \
      || fail "$device force_ro is not 1; refusing capture"
    size="$(blockdev --getsize64 "$device" 2>/dev/null || true)"
    sectors="$(blockdev --getsz "$device" 2>/dev/null || true)"
    [[ "$size" == "$EMMC_BOOT_BYTES" ]] \
      || fail "$device size is $size, expected $EMMC_BOOT_BYTES"
    [[ "$sectors" == "$EMMC_BOOT_SECTORS" ]] \
      || fail "$device sectors are $sectors, expected $EMMC_BOOT_SECTORS"
    lock_block_device_readonly "$device"
    printf '%s force_ro=%s bytes=%s sectors=%s parent=%s\n' \
      "$device" "$force_ro_value" "$size" "$sectors" "$EMMC" \
      >> "$OUT_DIR/emmc-hardware-regions.txt" \
      || fail "failed to record hardware-region identity"
  done
}

verify_emmc_regions_still_readonly() {
  local device boot_name force_ro_file force_ro_value ro
  local devices=(
    "$EMMC"
    "$(part_path "$EMMC" 1)"
    "$(part_path "$EMMC" 2)"
    "$(part_path "$EMMC" 3)"
    "$BOOT0"
    "$BOOT1"
  )

  : > "$OUT_DIR/emmc-kernel-readonly-after.txt" \
    || fail "failed to create post-capture read-only evidence"
  for device in "${devices[@]}"; do
    ro="$(blockdev --getro "$device" 2>/dev/null || true)"
    [[ "$ro" == "1" ]] \
      || fail "post-capture kernel read-only verification failed: $device"
    printf '%s read_only=%s\n' "$device" "$ro" \
      >> "$OUT_DIR/emmc-kernel-readonly-after.txt" \
      || fail "failed to record post-capture read-only state"
  done

  for device in "$BOOT0" "$BOOT1"; do
    boot_name="$(basename "$device")"
    force_ro_file="/sys/class/block/$boot_name/force_ro"
    [[ -r "$force_ro_file" ]] \
      || fail "post-capture force_ro state is unavailable for $device"
    force_ro_value="$(tr -d '[:space:]' < "$force_ro_file")"
    [[ "$force_ro_value" == "1" ]] \
      || fail "post-capture $device force_ro is not 1"
    printf '%s force_ro=%s\n' "$device" "$force_ro_value" \
      >> "$OUT_DIR/emmc-kernel-readonly-after.txt" \
      || fail "failed to record post-capture force_ro state"
  done
}

write_portable_sha256() {
  local file="$1"
  local directory base tmp

  directory="$(dirname "$file")"
  base="$(basename "$file")"
  tmp="$directory/.$base.sha256.tmp.$$"
  (
    cd "$directory"
    sha256sum "$base"
  ) > "$tmp" || {
    rm -f "$tmp"
    fail "failed to hash $base"
  }
  mv -f "$tmp" "$file.sha256" \
    || fail "failed to publish checksum for $base"
}

summary_value() {
  local key="$1"
  local file="$2"
  local values=()

  mapfile -t values < <(
    awk -F= -v key="$key" '$1 == key { print substr($0, length(key) + 2) }' \
      "$file"
  )
  [[ "${#values[@]}" -eq 1 ]] \
    || fail "expected exactly one $key entry in $file"
  printf '%s\n' "${values[0]}"
}

capture_extcsd() {
  local raw="$OUT_DIR/ext_csd.bin"
  local summary="$OUT_DIR/ext_csd-summary.txt"
  local summary_tmp="$OUT_DIR/.ext_csd-summary.txt.tmp.$$"
  local reread_raw="$OUT_DIR/.ext_csd-reread.bin.$$"
  local reread_summary="$OUT_DIR/.ext_csd-reread-summary.txt.$$"
  local helper_hash raw_hash reread_hash

  [[ -x "$EXTCSD_HELPER" ]] \
    || fail "EXT_CSD helper is missing or not executable: $EXTCSD_HELPER"
  helper_hash="$(sha256sum "$EXTCSD_HELPER" | awk '{print $1}')"
  [[ "$helper_hash" == "$EXTCSD_HELPER_SHA256" ]] \
    || fail "EXT_CSD helper hash mismatch"
  python3 -c 'import ctypes, fcntl' \
    || fail "recovery Python lacks ctypes or fcntl"
  "$EXTCSD_HELPER" --device "$EMMC" --output "$raw" \
    > "$summary_tmp" \
    || fail "fixed read-only EXT_CSD helper failed"
  [[ "$(stat -c %s "$raw" 2>/dev/null || true)" == "512" ]] \
    || fail "EXT_CSD evidence is not exactly 512 bytes"
  mv "$summary_tmp" "$summary" \
    || fail "failed to publish EXT_CSD summary"
  write_portable_sha256 "$raw"

  raw_hash="$(sha256sum "$raw" | awk '{print $1}')"
  [[ "$(summary_value ext_csd_sha256 "$summary")" == "$raw_hash" ]] \
    || fail "EXT_CSD summary hash mismatch"
  [[ "$(summary_value boot_partition_bytes "$summary")" \
    == "$EMMC_BOOT_BYTES" ]] \
    || fail "EXT_CSD boot partition size does not match kernel devices"
  [[ "$(summary_value rpmb_bytes "$summary")" == "$EMMC_RPMB_BYTES" ]] \
    || fail "EXT_CSD RPMB size does not match observed device size"
  [[ "$(summary_value sector_count "$summary")" == "$EMMC_USER_SECTORS" ]] \
    || fail "EXT_CSD sector count does not match the user-area block device"
  [[ "$(summary_value user_area_bytes "$summary")" == "$EMMC_USER_BYTES" ]] \
    || fail "EXT_CSD user-area bytes do not match the block device"

  "$EXTCSD_HELPER" --device "$EMMC" --output "$reread_raw" \
    > "$reread_summary" \
    || fail "fixed read-only EXT_CSD source reread failed"
  [[ "$(stat -c %s "$reread_raw" 2>/dev/null || true)" == "512" ]] \
    || fail "EXT_CSD source reread is not exactly 512 bytes"
  reread_hash="$(sha256sum "$reread_raw" | awk '{print $1}')"
  [[ "$reread_hash" == "$raw_hash" ]] \
    || fail "EXT_CSD source reread hash mismatch"
  cmp -s "$raw" "$reread_raw" \
    || fail "EXT_CSD source reread bytes do not match"
  {
    printf 'saved_sha256=%s\n' "$raw_hash"
    printf 'source_reread_sha256=%s\n' "$reread_hash"
  } > "$OUT_DIR/ext_csd-source-reread.txt" \
    || fail "failed to write EXT_CSD source-reread evidence"
  rm -f "$reread_raw" "$reread_summary" \
    || fail "failed to remove temporary EXT_CSD reread files"
}

capture_boot_region() {
  local device="$1"
  local name="$2"
  local output="$OUT_DIR/$name.bin"
  local tmp="$OUT_DIR/.$name.bin.tmp.$$"
  local output_hash source_hash

  dd if="$device" bs=1M iflag=fullblock count=4 status=none > "$tmp" \
    || fail "failed to read $device"
  [[ "$(stat -c %s "$tmp" 2>/dev/null || true)" == "$EMMC_BOOT_BYTES" ]] \
    || fail "$device capture is not exactly $EMMC_BOOT_BYTES bytes"
  mv "$tmp" "$output" || fail "failed to publish $name capture"
  write_portable_sha256 "$output"
  output_hash="$(sha256sum "$output" | awk '{print $1}')"
  source_hash="$(
    dd if="$device" bs=1M iflag=fullblock count=4 status=none \
      | sha256sum \
      | awk '{print $1}'
  )" || fail "failed to reread/hash $device"
  [[ "$source_hash" == "$output_hash" ]] \
    || fail "$name source reread hash does not match the saved capture"
  {
    printf 'device=%s\n' "$device"
    printf 'bytes=%s\n' "$EMMC_BOOT_BYTES"
    printf 'saved_sha256=%s\n' "$output_hash"
    printf 'source_reread_sha256=%s\n' "$source_hash"
  } > "$OUT_DIR/$name-source-reread.txt" \
    || fail "failed to write $name source-reread evidence"
}

capture_inventory() {
  lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,RO,MOUNTPOINTS \
    > "$OUT_DIR/lsblk.txt" 2>&1 || true
  blkid > "$OUT_DIR/blkid.txt" 2>&1 || true
  findmnt > "$OUT_DIR/findmnt.txt" 2>&1 || true
  mount > "$OUT_DIR/mount.txt" 2>&1 || true
  cat /proc/cmdline > "$OUT_DIR/proc-cmdline.txt" 2>&1 || true
  cat /proc/partitions > "$OUT_DIR/proc-partitions.txt" 2>&1 || true
  dmesg > "$OUT_DIR/dmesg.txt" 2>&1 || true
  ls -l /dev/mmcblk* > "$OUT_DIR/dev-mmc-list.txt" 2>&1 || true
}

check_capture_capacity() {
  local available_kib available_bytes

  available_kib="$(
    df -Pk "$MOUNT_DIR" 2>/dev/null | awk 'END {print $4}'
  )"
  [[ "$available_kib" =~ ^[0-9]+$ ]] \
    || fail "could not determine stage free space"
  available_bytes=$((available_kib * 1024))
  {
    printf 'required_free_bytes=%s\n' "$CAPTURE_REQUIRED_FREE_BYTES"
    printf 'available_bytes=%s\n' "$available_bytes"
  } > "$OUT_DIR/capacity-precheck.txt" \
    || fail "failed to write capacity evidence"
  (( available_bytes >= CAPTURE_REQUIRED_FREE_BYTES )) \
    || fail "insufficient stage space for hardware-region capture"
}

write_completion_manifest() {
  local ext_hash boot0_hash boot1_hash
  ext_hash="$(sha256sum "$OUT_DIR/ext_csd.bin" | awk '{print $1}')"
  boot0_hash="$(sha256sum "$OUT_DIR/boot0.bin" | awk '{print $1}')"
  boot1_hash="$(sha256sum "$OUT_DIR/boot1.bin" | awk '{print $1}')"
  {
    printf 'stage=emmc-hardware-region-capture\n'
    printf 'selected_emmc=%s\n' "$EMMC"
    printf 'emmc_user_bytes=%s\n' "$EMMC_USER_BYTES"
    printf 'boot0_device=%s\n' "$BOOT0"
    printf 'boot1_device=%s\n' "$BOOT1"
    printf 'boot_partition_bytes=%s\n' "$EMMC_BOOT_BYTES"
    printf 'rpmb_bytes=%s\n' "$EMMC_RPMB_BYTES"
    printf 'rpmb_capture=not-attempted-authenticated-region\n'
    printf 'ext_csd_sha256=%s\n' "$ext_hash"
    printf 'boot0_sha256=%s\n' "$boot0_hash"
    printf 'boot1_sha256=%s\n' "$boot1_hash"
    printf 'force_ro_verified_before_after=yes\n'
    printf 'emmc_storage_write_command_present=no\n'
  } > "$OUT_DIR/CAPTURE_COMPLETE" \
    || fail "failed to write completion manifest"
}

main() {
  local stamp run_nonce

  [[ "$#" -eq 0 ]] || fail "this fixed runtime accepts no arguments"
  [[ "$(id -u)" -eq 0 ]] || fail "capture must run as root"
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  if [[ -r /proc/sys/kernel/random/uuid ]]; then
    IFS=- read -r run_nonce _ < /proc/sys/kernel/random/uuid \
      || run_nonce="pid$$"
  else
    run_nonce="pid$$"
  fi
  [[ -n "$run_nonce" ]] || run_nonce="pid$$"

  log "starting read-only eMMC hardware-region capture"
  mount_stage_target
  OUT_DIR="$MOUNT_DIR/$CAPTURE_SUBDIR/$stamp-$run_nonce"
  mkdir "$OUT_DIR" \
    || fail "failed to create unique output directory: $OUT_DIR"
  OUT_DIR_CREATED=1
  write_status_file "STATUS_IN_PROGRESS" "in_progress" "0" \
    || fail "failed to create in-progress status"

  find_emmc_candidate
  assert_emmc_unmounted "$EMMC"
  : > "$OUT_DIR/emmc-hardware-regions.txt" \
    || fail "failed to create hardware-region identity file"
  resolve_and_lock_emmc_regions
  capture_inventory
  check_capture_capacity
  write_status_file "STATUS_IN_PROGRESS" "in_progress:devices-locked" "0" \
    || fail "failed to update in-progress status"

  log "selected eMMC user area: $EMMC"
  log "reading EXT_CSD with fixed CMD8/write_flag=0 helper"
  capture_extcsd
  log "reading and independently rereading $BOOT0"
  capture_boot_region "$BOOT0" "boot0"
  log "reading and independently rereading $BOOT1"
  capture_boot_region "$BOOT1" "boot1"
  verify_emmc_regions_still_readonly
  write_completion_manifest
  capture_inventory

  RUN_COMPLETE=1
}

main "$@"
