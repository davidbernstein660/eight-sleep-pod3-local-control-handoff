#!/usr/bin/env bash
set -Eeuo pipefail

# This script is intentionally specific to the one verified modified clone and
# the one verified external rescue volume in this project. The literal sizes,
# UUIDs, partition geometry, label, and marker are safety controls.

CLONE_DISK_BYTES=63864569856
CLONE_MBR_ID="0x51a45943"
SECTOR_BYTES=512

P1_START_SECTORS=16384
P1_SIZE_SECTORS=12787712
P2_START_SECTORS=12804096
P2_SIZE_SECTORS=12791808
P3_START_SECTORS=25595904
P3_SIZE_SECTORS=909312
P4_START_SECTORS=26505216
P4_SIZE_SECTORS=98230272
P4_BYTES=50293899264

PREFIX_BYTES=13570670592
PREFIX_BLOCK_BYTES=524288
PREFIX_BLOCK_COUNT=25884

STAGE_LABEL="POD3STAGE"
STAGE_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"
STAGE_PARTUUID="51a45943-04"
STAGE_MARKER="POD3_ONCARD_STAGE_TARGET_OK"

ARCHIVE_LABEL="POD3BACKUP"
ARCHIVE_UUID="426feb3a-3556-4579-875c-9604ca35f604"
ARCHIVE_DISK_BYTES=30784094208
ARCHIVE_MARKER="POD3_BACKUP_TARGET_OK"
ARCHIVE_SUBDIR="pod3-clone-prefix-rescue-20260726"

TARGET=""
MOUNT_A="/mnt/podA"
CAGE_MOUNT="/mnt/podCage"
ARCHIVE_MOUNT="/mnt/pod3backup"
SENTINEL_TOKEN=""
PHASE="plan"
EXECUTE=0
ACK_ARCHIVE=0
ACK_CLONE=0
CONFIRM_PARTITION_BYTES=""

ARCHIVE_PART=""
ARCHIVE_DISK=""
ARCHIVE_WRITABLE=0
TARGET_WRITE_ENABLED=0
STAGE_TEMP_MOUNT=""
STAGE_TEMP_MOUNTED=0

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/prepare_oncard_backup_partition.sh \
    --target /dev/sdX \
    --mount-a /mnt/podA \
    --cage-mount /mnt/podCage \
    --archive-mount /mnt/pod3backup \
    --sentinel-token 20260701T084019Z_2a1b2995

Phases:
  --phase plan
      Default. Validate exact clone and external-archive identities and print
      both pending write phases. Makes no media writes.

  --phase prefix-backup
      Create and independently verify the exact 13,570,670,592-byte clone
      prefix rescue image on POD3BACKUP. The clone remains read-only.
      Execution additionally requires:
        --execute --i-understand-this-writes-to-archive

  --phase create-stage
      Require the verified prefix rescue, add only MBR primary partition 4,
      prove all MBR changes are confined to bytes 494-509, verify the exact
      partition identity and byte size, then format only partition 4 as the
      fixed POD3STAGE ext4 filesystem.
      Execution additionally requires:
        --execute --i-understand-this-writes-to-clone
        --confirm-partition-bytes 50293899264

  --phase verify
      Verify the completed partition-4 identity and marker without writes.

Default is dry-run. No phase performs an eMMC operation.
USAGE
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

log() {
  echo "[prepare-oncard-backup] $*"
}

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

uuid_of() {
  blkid -s UUID -o value "$1" 2>/dev/null || true
}

partuuid_of() {
  blkid -s PARTUUID -o value "$1" 2>/dev/null || true
}

type_of() {
  blkid -s TYPE -o value "$1" 2>/dev/null || true
}

partition_parent_disk() {
  local part="$1"
  local pkname
  local parents=()

  mapfile -t parents < <(
    lsblk -no PKNAME "$part" 2>/dev/null | awk 'NF { print $1 }'
  )
  [[ "${#parents[@]}" -eq 1 ]] \
    || die "expected exactly one parent disk for $part, found ${#parents[@]}"
  pkname="${parents[0]}"
  [[ -b "/dev/$pkname" ]] || die "resolved parent is not a block device: /dev/$pkname"
  readlink -f "/dev/$pkname"
}

partition_number_of() {
  local part="$1"
  local name number_file number

  name="$(basename "$(readlink -f "$part")")"
  number_file="/sys/class/block/$name/partition"
  [[ -r "$number_file" ]] || die "partition-number metadata is missing for $part"
  number="$(tr -d '[:space:]' < "$number_file")"
  [[ "$number" =~ ^[0-9]+$ ]] || die "invalid partition number for $part: $number"
  printf '%s\n' "$number"
}

partition_sysfs_value() {
  local part="$1"
  local field="$2"
  local name value_file value

  name="$(basename "$(readlink -f "$part")")"
  value_file="/sys/class/block/$name/$field"
  [[ -r "$value_file" ]] || die "sysfs $field metadata is missing for $part"
  value="$(tr -d '[:space:]' < "$value_file")"
  [[ "$value" =~ ^[0-9]+$ ]] \
    || die "invalid sysfs $field value for $part: $value"
  printf '%s\n' "$value"
}

partition_on_disk_by_number() {
  local disk="$1"
  local wanted="$2"
  local number_file number part parent
  local matches=()

  for number_file in /sys/class/block/*/partition; do
    [[ -r "$number_file" ]] || continue
    number="$(tr -d '[:space:]' < "$number_file")"
    [[ "$number" == "$wanted" ]] || continue
    part="/dev/$(basename "$(dirname "$number_file")")"
    [[ -b "$part" ]] || continue
    parent="$(partition_parent_disk "$part")"
    [[ "$parent" == "$disk" ]] || continue
    matches+=("$part")
  done

  [[ "${#matches[@]}" -le 1 ]] \
    || die "found multiple partition-$wanted children of $disk: ${matches[*]}"
  [[ "${#matches[@]}" -eq 1 ]] || return 1
  printf '%s\n' "${matches[0]}"
}

normalized_partition_lines() {
  local disk="$1"
  sfdisk -d "$disk" \
    | awk '$2 == ":" { gsub(/[[:space:]]/, ""); print }'
}

expected_pre_partition_lines() {
  local disk="$1"
  printf '%s\n' \
    "$(part_path "$disk" 1):start=${P1_START_SECTORS},size=${P1_SIZE_SECTORS},type=83" \
    "$(part_path "$disk" 2):start=${P2_START_SECTORS},size=${P2_SIZE_SECTORS},type=83" \
    "$(part_path "$disk" 3):start=${P3_START_SECTORS},size=${P3_SIZE_SECTORS},type=83"
}

expected_post_partition_lines() {
  local disk="$1"
  expected_pre_partition_lines "$disk"
  printf '%s\n' \
    "$(part_path "$disk" 4):start=${P4_START_SECTORS},size=${P4_SIZE_SECTORS},type=83"
}

validate_partition_table_shape() {
  local expected_state="$1"
  local actual expected

  actual="$(normalized_partition_lines "$TARGET")"
  case "$expected_state" in
    pre)
      expected="$(expected_pre_partition_lines "$TARGET")"
      ;;
    post)
      expected="$(expected_post_partition_lines "$TARGET")"
      ;;
    *)
      die "internal error: invalid partition-table state $expected_state"
      ;;
  esac
  [[ "$actual" == "$expected" ]] || {
    printf '%s\n' "Observed normalized partition table:" "$actual" >&2
    printf '%s\n' "Expected normalized partition table:" "$expected" >&2
    die "clone partition table does not match reviewed $expected_state-p4 geometry"
  }
}

validate_mbr_header() {
  local dump disk_id
  dump="$(sfdisk -d "$TARGET")"
  grep -qx 'label: dos' <<< "$dump" || die "clone does not use the reviewed DOS/MBR table"
  disk_id="$(sed -n 's/^label-id: //p' <<< "$dump")"
  [[ "$disk_id" == "$CLONE_MBR_ID" ]] \
    || die "clone MBR ID is $disk_id, expected $CLONE_MBR_ID"
  grep -qx 'sector-size: 512' <<< "$dump" \
    || die "clone logical sector size is not 512 bytes"
}

validate_clone_identity_and_mounts() {
  local p1 p2 p3 source_a source_cage options_a options_cage sentinel
  local recorded_token recorded_size recorded_uuid1 recorded_uuid2 recorded_uuid3
  local recorded_purpose device

  [[ "$(blockdev --getsize64 "$TARGET")" == "$CLONE_DISK_BYTES" ]] \
    || die "target byte size is not the reviewed clone size $CLONE_DISK_BYTES"
  validate_mbr_header

  p1="$(part_path "$TARGET" 1)"
  p2="$(part_path "$TARGET" 2)"
  p3="$(part_path "$TARGET" 3)"
  [[ -b "$p1" && -b "$p2" && -b "$p3" ]] \
    || die "target does not have its three expected source partitions"
  [[ "$(partition_parent_disk "$p1")" == "$TARGET" \
    && "$(partition_number_of "$p1")" == "1" ]] \
    || die "partition A parent/index identity failed"
  [[ "$(partition_parent_disk "$p2")" == "$TARGET" \
    && "$(partition_number_of "$p2")" == "2" ]] \
    || die "partition B parent/index identity failed"
  [[ "$(partition_parent_disk "$p3")" == "$TARGET" \
    && "$(partition_number_of "$p3")" == "3" ]] \
    || die "cage partition parent/index identity failed"
  [[ "$(label_of "$p1")" == "A" ]] || die "$p1 is not label A"
  [[ "$(label_of "$p2")" == "B" ]] || die "$p2 is not label B"
  [[ "$(label_of "$p3")" == "cage" ]] || die "$p3 is not label cage"

  source_a="$(findmnt -n -o SOURCE --target "$MOUNT_A" 2>/dev/null || true)"
  source_cage="$(findmnt -n -o SOURCE --target "$CAGE_MOUNT" 2>/dev/null || true)"
  [[ -n "$source_a" && -n "$source_cage" ]] \
    || die "partition A and cage must be mounted for clone-sentinel validation"
  source_a="$(readlink -f "$source_a")"
  source_cage="$(readlink -f "$source_cage")"
  [[ "$source_a" == "$p1" ]] || die "$MOUNT_A is not mounted from $p1"
  [[ "$source_cage" == "$p3" ]] || die "$CAGE_MOUNT is not mounted from $p3"
  options_a="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  options_cage="$(findmnt -n -o OPTIONS --target "$CAGE_MOUNT")"
  [[ ",$options_a," == *,ro,* ]] || die "partition A must be mounted read-only"
  [[ ",$options_cage," == *,ro,* ]] || die "cage must be mounted read-only"

  sentinel="$CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
  [[ -f "$sentinel" ]] || die "clone sentinel is missing: $sentinel"
  recorded_token="$(sed -n 's/^token=//p' "$sentinel")"
  recorded_size="$(sed -n 's/^target_size_bytes=//p' "$sentinel")"
  recorded_uuid1="$(sed -n 's/^part1_uuid=//p' "$sentinel")"
  recorded_uuid2="$(sed -n 's/^part2_uuid=//p' "$sentinel")"
  recorded_uuid3="$(sed -n 's/^part3_uuid=//p' "$sentinel")"
  recorded_purpose="$(sed -n 's/^purpose=//p' "$sentinel")"
  [[ "$recorded_token" == "$SENTINEL_TOKEN" ]] || die "sentinel token mismatch"
  [[ "$recorded_size" == "$CLONE_DISK_BYTES" ]] || die "sentinel clone-size mismatch"
  [[ "$recorded_uuid1" == "$(uuid_of "$p1")" ]] || die "sentinel partition-1 UUID mismatch"
  [[ "$recorded_uuid2" == "$(uuid_of "$p2")" ]] || die "sentinel partition-2 UUID mismatch"
  [[ "$recorded_uuid3" == "$(uuid_of "$p3")" ]] || die "sentinel partition-3 UUID mismatch"
  [[ "$recorded_purpose" == "identify-byte-identical-working-clone" ]] \
    || die "sentinel purpose mismatch"

  for device in "$TARGET" "$p1" "$p2" "$p3"; do
    [[ "$(blockdev --getro "$device")" == "1" ]] \
      || die "clone source must be kernel read-only before validation: $device"
  done
}

validate_archive_identity() {
  local source parent part_number options uuid_matches

  source="$(findmnt -n -o SOURCE --target "$ARCHIVE_MOUNT" 2>/dev/null || true)"
  [[ -n "$source" ]] || die "$ARCHIVE_MOUNT is not a mountpoint"
  ARCHIVE_PART="$(readlink -f "$source")"
  [[ -b "$ARCHIVE_PART" ]] || die "archive source is not a block partition"
  ARCHIVE_DISK="$(partition_parent_disk "$ARCHIVE_PART")"
  part_number="$(partition_number_of "$ARCHIVE_PART")"
  [[ "$part_number" == "1" ]] || die "archive target must be partition 1"
  [[ "$ARCHIVE_DISK" != "$TARGET" ]] || die "archive target and clone target resolve to the same disk"
  [[ "$(blockdev --getsize64 "$ARCHIVE_DISK")" == "$ARCHIVE_DISK_BYTES" ]] \
    || die "archive disk is not the reviewed exact byte size $ARCHIVE_DISK_BYTES"
  [[ "$(label_of "$ARCHIVE_PART")" == "$ARCHIVE_LABEL" ]] \
    || die "archive label is not $ARCHIVE_LABEL"
  [[ "$(uuid_of "$ARCHIVE_PART")" == "$ARCHIVE_UUID" ]] \
    || die "archive UUID is not the reviewed fixed UUID $ARCHIVE_UUID"
  [[ "$(type_of "$ARCHIVE_PART")" == "ext4" ]] || die "archive filesystem is not ext4"
  uuid_matches="$(blkid -t "UUID=$ARCHIVE_UUID" -o device 2>/dev/null | wc -l)"
  [[ "$uuid_matches" == "1" ]] \
    || die "expected exactly one attached archive UUID, found $uuid_matches"
  [[ -f "$ARCHIVE_MOUNT/$ARCHIVE_MARKER" ]] \
    || die "archive marker is missing: $ARCHIVE_MOUNT/$ARCHIVE_MARKER"
  options="$(findmnt -n -o OPTIONS --target "$ARCHIVE_MOUNT")"
  [[ ",$options," == *,ro,* ]] \
    || die "archive must begin mounted read-only"
}

validate_pre_p4_state() {
  local p4
  validate_partition_table_shape pre
  if p4="$(partition_on_disk_by_number "$TARGET" 4)"; then
    die "target already has partition 4: $p4"
  fi
}

validate_stage_partition_identity() {
  local p4 parent part_number uuid_matches bytes

  p4="$(partition_on_disk_by_number "$TARGET" 4)" \
    || die "target has no partition 4"
  parent="$(partition_parent_disk "$p4")"
  part_number="$(partition_number_of "$p4")"
  bytes="$(blockdev --getsize64 "$p4" 2>/dev/null || true)"
  [[ "$parent" == "$TARGET" ]] || die "stage partition parent is not the clone"
  [[ "$part_number" == "4" ]] || die "stage target is not partition 4"
  [[ "$(partition_sysfs_value "$p4" start)" == "$P4_START_SECTORS" ]] \
    || die "stage partition start sector is not $P4_START_SECTORS"
  [[ "$(partition_sysfs_value "$p4" size)" == "$P4_SIZE_SECTORS" ]] \
    || die "stage partition sector count is not $P4_SIZE_SECTORS"
  [[ "$bytes" == "$P4_BYTES" ]] \
    || die "stage partition byte size is $bytes, expected $P4_BYTES"
  [[ "$(label_of "$p4")" == "$STAGE_LABEL" ]] \
    || die "stage label is not $STAGE_LABEL"
  [[ "$(uuid_of "$p4")" == "$STAGE_UUID" ]] \
    || die "stage UUID is not $STAGE_UUID"
  [[ "$(partuuid_of "$p4")" == "$STAGE_PARTUUID" ]] \
    || die "stage PARTUUID is not $STAGE_PARTUUID"
  [[ "$(type_of "$p4")" == "ext4" ]] || die "stage filesystem is not ext4"
  uuid_matches="$(blkid -t "UUID=$STAGE_UUID" -o device 2>/dev/null | wc -l)"
  [[ "$uuid_matches" == "1" ]] \
    || die "expected exactly one attached stage UUID, found $uuid_matches"
  printf '%s\n' "$p4"
}

archive_begin_write() {
  [[ "$ARCHIVE_WRITABLE" -eq 0 ]] || return 0
  umount "$ARCHIVE_MOUNT" \
    || die "failed to unmount exact archive before enabling writes"
  ARCHIVE_WRITABLE=1
  blockdev --setrw "$ARCHIVE_DISK" \
    || die "failed to enable writes on exact archive disk $ARCHIVE_DISK"
  blockdev --setrw "$ARCHIVE_PART" \
    || die "failed to enable writes on exact archive partition $ARCHIVE_PART"
  mount -o rw "$ARCHIVE_PART" "$ARCHIVE_MOUNT" \
    || die "failed to mount exact archive target read-write"
  [[ ",$(findmnt -n -o OPTIONS --target "$ARCHIVE_MOUNT")," == *,rw,* ]] \
    || die "archive did not become read-write"
}

archive_end_write() {
  local rc=0
  local mounted_source options
  [[ "$ARCHIVE_WRITABLE" -eq 1 ]] || return 0
  sync || rc=1
  if mountpoint -q "$ARCHIVE_MOUNT"; then
    if ! umount "$ARCHIVE_MOUNT"; then
      rc=1
      mount -o remount,ro "$ARCHIVE_MOUNT" || true
    fi
  fi
  if ! mountpoint -q "$ARCHIVE_MOUNT"; then
    mount -o ro,noload "$ARCHIVE_PART" "$ARCHIVE_MOUNT" || rc=1
  fi
  blockdev --setro "$ARCHIVE_PART" || rc=1
  blockdev --setro "$ARCHIVE_DISK" || rc=1
  mounted_source="$(findmnt -n -o SOURCE --target "$ARCHIVE_MOUNT" 2>/dev/null || true)"
  mounted_source="$(readlink -f "$mounted_source" 2>/dev/null || printf '%s' "$mounted_source")"
  [[ "$mounted_source" == "$ARCHIVE_PART" ]] || rc=1
  options="$(findmnt -n -o OPTIONS --target "$ARCHIVE_MOUNT" 2>/dev/null || true)"
  [[ ",$options," == *,ro,* ]] || rc=1
  [[ "$(blockdev --getro "$ARCHIVE_PART" 2>/dev/null || true)" == "1" ]] || rc=1
  [[ "$(blockdev --getro "$ARCHIVE_DISK" 2>/dev/null || true)" == "1" ]] || rc=1
  [[ "$rc" -eq 0 ]] || return 1
  ARCHIVE_WRITABLE=0
}

set_clone_readonly() {
  local number part
  local rc=0
  for number in 1 2 3 4; do
    if part="$(partition_on_disk_by_number "$TARGET" "$number")"; then
      blockdev --setro "$part" 2>/dev/null || rc=1
      [[ "$(blockdev --getro "$part" 2>/dev/null || true)" == "1" ]] || rc=1
    fi
  done
  blockdev --setro "$TARGET" 2>/dev/null || rc=1
  [[ "$(blockdev --getro "$TARGET" 2>/dev/null || true)" == "1" ]] || rc=1
  [[ "$rc" -eq 0 ]] || return 1
  TARGET_WRITE_ENABLED=0
}

cleanup() {
  local rc="$?"
  local cleanup_failed=0
  set +e
  if [[ "$STAGE_TEMP_MOUNTED" -eq 1 && -n "$STAGE_TEMP_MOUNT" ]]; then
    if ! sync; then
      log "CRITICAL: sync failed while cleaning up the stage filesystem" >&2
      cleanup_failed=1
    fi
    if umount "$STAGE_TEMP_MOUNT"; then
      STAGE_TEMP_MOUNTED=0
    else
      log "CRITICAL: failed to unmount stage filesystem during cleanup: $STAGE_TEMP_MOUNT" >&2
      cleanup_failed=1
    fi
  fi
  if [[ "$ARCHIVE_WRITABLE" -eq 1 ]]; then
    if ! archive_end_write; then
      log "CRITICAL: archive cleanup did not return $ARCHIVE_DISK and $ARCHIVE_PART to verified read-only state" >&2
      cleanup_failed=1
    fi
  fi
  if [[ "$TARGET_WRITE_ENABLED" -eq 1 ]]; then
    if ! set_clone_readonly; then
      log "CRITICAL: clone cleanup did not return $TARGET and its partitions to verified read-only state" >&2
      cleanup_failed=1
    fi
  fi
  [[ -z "$STAGE_TEMP_MOUNT" ]] || rmdir "$STAGE_TEMP_MOUNT" 2>/dev/null || true
  if [[ "$cleanup_failed" -eq 1 && "$rc" -eq 0 ]]; then
    rc=1
  fi
  exit "$rc"
}

write_portable_sha256() {
  local file="$1"
  local dir base tmp
  dir="$(dirname "$file")"
  base="$(basename "$file")"
  tmp="$dir/.$base.sha256.tmp.$$"
  (
    cd "$dir"
    sha256sum "$base"
  ) > "$tmp" || {
    rm -f "$tmp"
    die "failed to hash $base"
  }
  mv -f "$tmp" "$file.sha256"
}

hash_live_prefix() {
  dd if="$TARGET" bs="$PREFIX_BLOCK_BYTES" iflag=fullblock \
    count="$PREFIX_BLOCK_COUNT" status=none \
    | sha256sum \
    | awk '{print $1}'
}

validate_prefix_rescue() {
  local rescue_dir image marker expected_hash current_hash current_mbr_hash
  rescue_dir="$ARCHIVE_MOUNT/$ARCHIVE_SUBDIR"
  image="$rescue_dir/clone-prefix-through-p3.img"
  marker="$rescue_dir/PREFIX_BACKUP_VERIFIED"

  [[ -d "$rescue_dir" ]] || die "prefix-rescue directory is missing: $rescue_dir"
  [[ -f "$image" && -f "$image.sha256" \
    && -f "$rescue_dir/mbr-before.bin" \
    && -f "$rescue_dir/mbr-before.bin.sha256" \
    && -f "$rescue_dir/sfdisk-before.txt" \
    && -f "$rescue_dir/sfdisk-before.txt.sha256" \
    && -f "$marker" ]] \
    || die "verified prefix-rescue payload is incomplete"
  [[ "$(stat -c %s "$image")" == "$PREFIX_BYTES" ]] \
    || die "prefix-rescue image does not have exact size $PREFIX_BYTES"
  log "checking the complete $PREFIX_BYTES-byte archived prefix; no progress output is expected until sha256sum finishes"
  (
    cd "$rescue_dir"
    sha256sum -c \
      "$(basename "$image.sha256")" \
      "mbr-before.bin.sha256" \
      "sfdisk-before.txt.sha256"
  ) || die "prefix-rescue checksum verification failed"

  grep -qx "target_size_bytes=$CLONE_DISK_BYTES" "$marker" \
    || die "prefix marker clone-size gate failed"
  grep -qx "prefix_bytes=$PREFIX_BYTES" "$marker" \
    || die "prefix marker range gate failed"
  grep -qx "prefix_block_bytes=$PREFIX_BLOCK_BYTES" "$marker" \
    || die "prefix marker block-size gate failed"
  grep -qx "prefix_block_count=$PREFIX_BLOCK_COUNT" "$marker" \
    || die "prefix marker block-count gate failed"
  expected_hash="$(sed -n 's/^prefix_sha256=//p' "$marker")"
  [[ "$expected_hash" =~ ^[0-9a-f]{64}$ ]] \
    || die "prefix marker has no valid SHA-256"
  [[ "$expected_hash" == "$(awk '{print $1}' "$image.sha256")" ]] \
    || die "prefix marker and checksum file disagree"
  [[ "$(sed -n 's/^mbr_sha256=//p' "$marker")" \
    == "$(awk '{print $1}' "$rescue_dir/mbr-before.bin.sha256")" ]] \
    || die "prefix marker and MBR checksum file disagree"
  grep -qx "part1_uuid=$(uuid_of "$(part_path "$TARGET" 1)")" "$marker" \
    || die "prefix marker partition-1 UUID gate failed"
  grep -qx "part2_uuid=$(uuid_of "$(part_path "$TARGET" 2)")" "$marker" \
    || die "prefix marker partition-2 UUID gate failed"
  grep -qx "part3_uuid=$(uuid_of "$(part_path "$TARGET" 3)")" "$marker" \
    || die "prefix marker partition-3 UUID gate failed"

  current_mbr_hash="$(
    dd if="$TARGET" bs=512 count=1 iflag=fullblock status=none | sha256sum | awk '{print $1}'
  )"
  [[ "$current_mbr_hash" == "$(sed -n 's/^mbr_sha256=//p' "$marker")" ]] \
    || die "current clone MBR no longer matches the rescued pre-p4 MBR"

  log "re-reading and hashing the exact live clone prefix before any clone write"
  current_hash="$(hash_live_prefix)"
  [[ "$current_hash" == "$expected_hash" ]] \
    || die "live clone prefix no longer matches the verified rescue image"
  log "live clone prefix matches verified rescue: $current_hash"
}

unmount_clone_partitions() {
  local number part mount_target
  local targets=()

  for number in 1 2 3; do
    part="$(partition_on_disk_by_number "$TARGET" "$number")" \
      || die "clone partition $number disappeared before unmount"
    mapfile -t targets < <(findmnt -rn -S "$part" -o TARGET 2>/dev/null || true)
    for mount_target in "${targets[@]}"; do
      [[ -n "$mount_target" ]] || continue
      log "unmounting exact clone source $part from $mount_target"
      umount "$mount_target" || die "failed to unmount $part from $mount_target"
    done
  done

  while read -r part mount_target; do
    [[ -n "$part" ]] || continue
    part="$(readlink -f "$part" 2>/dev/null || printf '%s' "$part")"
    [[ -b "$part" ]] || continue
    [[ "$(partition_parent_disk "$part")" != "$TARGET" ]] || \
      die "clone partition remains mounted at $mount_target: $part"
  done < <(findmnt -rn -o SOURCE,TARGET 2>/dev/null || true)
}

u32le_at() {
  local file="$1"
  local offset="$2"
  local b0 b1 b2 b3
  read -r b0 b1 b2 b3 < <(od -An -tu1 -j "$offset" -N 4 "$file")
  printf '%s\n' "$((b0 + (b1 << 8) + (b2 << 16) + (b3 << 24)))"
}

verify_mbr_change_scope() {
  local before="$1"
  local after="$2"
  local diff_file="$3"
  local cmp_rc type_byte start_lba sector_count signature

  [[ "$(stat -c %s "$before")" == "512" && "$(stat -c %s "$after")" == "512" ]] \
    || die "MBR comparison inputs must both be exactly 512 bytes"

  cmp -n 446 "$before" "$after" \
    || die "MBR bytes 0-445 changed"
  cmp -i 446:446 -n 48 "$before" "$after" \
    || die "MBR bytes 446-493 (partition entries 1-3) changed"
  cmp -i 510:510 -n 2 "$before" "$after" \
    || die "MBR signature bytes 510-511 changed"

  set +e
  cmp -l "$before" "$after" > "$diff_file"
  cmp_rc=$?
  set -e
  [[ "$cmp_rc" -eq 1 ]] || die "expected exactly one changed MBR entry; cmp exit was $cmp_rc"
  awk '$1 < 495 || $1 > 510 { bad=1 } END { exit bad }' "$diff_file" \
    || die "an MBR byte outside zero-based range 494-509 changed"

  type_byte="$(od -An -tu1 -j 498 -N 1 "$after" | tr -d '[:space:]')"
  start_lba="$(u32le_at "$after" 502)"
  sector_count="$(u32le_at "$after" 506)"
  signature="$(od -An -tx1 -j 510 -N 2 "$after" | tr -d '[:space:]')"
  [[ "$type_byte" == "131" ]] || die "partition-4 type byte is not Linux type 0x83"
  [[ "$start_lba" == "$P4_START_SECTORS" ]] \
    || die "partition-4 start LBA is $start_lba, expected $P4_START_SECTORS"
  [[ "$sector_count" == "$P4_SIZE_SECTORS" ]] \
    || die "partition-4 sector count is $sector_count, expected $P4_SIZE_SECTORS"
  [[ "$signature" == "55aa" ]] || die "MBR signature is not 0x55aa"
}

run_prefix_backup() {
  local rescue_dir image source_hash image_hash mbr_hash available_bytes
  local p1 p2 p3

  validate_pre_p4_state
  available_bytes="$(
    df -Pk "$ARCHIVE_MOUNT" | awk 'END { printf "%.0f", $4 * 1024 }'
  )"
  (( available_bytes >= PREFIX_BYTES + 1073741824 )) \
    || die "archive needs prefix bytes plus 1 GiB reserve; have $available_bytes"

  if [[ "$EXECUTE" -eq 0 ]]; then
    log "dry-run passed: exact clone, pre-p4 table, sentinel, and archive identities verified"
    log "would write exactly $PREFIX_BYTES source bytes as $PREFIX_BLOCK_COUNT blocks of $PREFIX_BLOCK_BYTES"
    log "would verify archive hash against a fresh exact-range source re-read"
    return 0
  fi

  [[ "$ACK_ARCHIVE" -eq 1 ]] \
    || die "prefix-backup execution requires --i-understand-this-writes-to-archive"
  rescue_dir="$ARCHIVE_MOUNT/$ARCHIVE_SUBDIR"
  [[ ! -e "$rescue_dir" ]] \
    || die "refusing to overwrite existing rescue directory: $rescue_dir"

  archive_begin_write
  mkdir "$rescue_dir"
  image="$rescue_dir/clone-prefix-through-p3.img"
  dd if="$TARGET" of="$image" bs="$PREFIX_BLOCK_BYTES" iflag=fullblock \
    count="$PREFIX_BLOCK_COUNT" status=progress
  [[ "$(stat -c %s "$image")" == "$PREFIX_BYTES" ]] \
    || die "prefix-rescue image has wrong byte length"
  write_portable_sha256 "$image"
  image_hash="$(awk '{print $1}' "$image.sha256")"

  log "re-reading the exact source range for independent comparison"
  source_hash="$(hash_live_prefix)"
  [[ "$source_hash" == "$image_hash" ]] \
    || die "source re-read hash does not match prefix-rescue image"

  dd if="$TARGET" of="$rescue_dir/mbr-before.bin" bs=512 count=1 \
    iflag=fullblock status=none
  sfdisk -d "$TARGET" > "$rescue_dir/sfdisk-before.txt"
  write_portable_sha256 "$rescue_dir/mbr-before.bin"
  write_portable_sha256 "$rescue_dir/sfdisk-before.txt"
  mbr_hash="$(awk '{print $1}' "$rescue_dir/mbr-before.bin.sha256")"
  p1="$(part_path "$TARGET" 1)"
  p2="$(part_path "$TARGET" 2)"
  p3="$(part_path "$TARGET" 3)"

  {
    printf 'status=verified\n'
    printf 'target_size_bytes=%s\n' "$CLONE_DISK_BYTES"
    printf 'prefix_bytes=%s\n' "$PREFIX_BYTES"
    printf 'prefix_block_bytes=%s\n' "$PREFIX_BLOCK_BYTES"
    printf 'prefix_block_count=%s\n' "$PREFIX_BLOCK_COUNT"
    printf 'prefix_sha256=%s\n' "$source_hash"
    printf 'mbr_sha256=%s\n' "$mbr_hash"
    printf 'part1_uuid=%s\n' "$(uuid_of "$p1")"
    printf 'part2_uuid=%s\n' "$(uuid_of "$p2")"
    printf 'part3_uuid=%s\n' "$(uuid_of "$p3")"
    printf 'created_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > "$rescue_dir/PREFIX_BACKUP_VERIFIED"
  sync
  archive_end_write || die "failed to return archive to read-only state"
  log "prefix rescue completed and independently verified: $rescue_dir"
}

write_partition_audit_to_archive() {
  local temp_dir="$1"
  local rescue_dir="$ARCHIVE_MOUNT/$ARCHIVE_SUBDIR"

  archive_begin_write
  [[ -f "$rescue_dir/PREFIX_BACKUP_VERIFIED" ]] \
    || die "prefix verification marker disappeared before audit write"
  install -m 0444 "$temp_dir/mbr-after.bin" "$rescue_dir/mbr-after.bin"
  install -m 0444 "$temp_dir/sfdisk-after.txt" "$rescue_dir/sfdisk-after.txt"
  install -m 0444 "$temp_dir/mbr-byte-differences.txt" \
    "$rescue_dir/mbr-byte-differences.txt"
  write_portable_sha256 "$rescue_dir/mbr-after.bin"
  write_portable_sha256 "$rescue_dir/sfdisk-after.txt"
  {
    printf 'status=created-and-verified\n'
    printf 'partition_number=4\n'
    printf 'partition_bytes=%s\n' "$P4_BYTES"
    printf 'partition_start_sectors=%s\n' "$P4_START_SECTORS"
    printf 'partition_size_sectors=%s\n' "$P4_SIZE_SECTORS"
    printf 'filesystem=ext4\n'
    printf 'label=%s\n' "$STAGE_LABEL"
    printf 'uuid=%s\n' "$STAGE_UUID"
    printf 'partuuid=%s\n' "$STAGE_PARTUUID"
    printf 'marker=%s\n' "$STAGE_MARKER"
    printf 'created_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > "$rescue_dir/PARTITION_STAGE_CREATED"
  sync
  archive_end_write || die "failed to return archive to read-only state"
}

run_create_stage() {
  local temp_dir desired_table mbr_before mbr_after diff_file stage_part
  local stage_bytes

  validate_pre_p4_state
  validate_prefix_rescue

  if [[ "$EXECUTE" -eq 0 ]]; then
    log "dry-run passed: verified rescue matches the exact live clone prefix"
    log "would unmount only clone partitions 1-3, append only primary partition 4, and verify MBR byte scope"
    log "would require exact pre-mkfs partition size confirmation: $P4_BYTES"
    return 0
  fi

  [[ "$ACK_CLONE" -eq 1 ]] \
    || die "create-stage execution requires --i-understand-this-writes-to-clone"
  [[ "$CONFIRM_PARTITION_BYTES" == "$P4_BYTES" ]] \
    || die "type --confirm-partition-bytes $P4_BYTES to authorize formatting only exact partition 4"

  unmount_clone_partitions
  temp_dir="$(mktemp -d)"
  desired_table="$temp_dir/sfdisk-desired.txt"
  mbr_before="$temp_dir/mbr-before.bin"
  mbr_after="$temp_dir/mbr-after.bin"
  diff_file="$temp_dir/mbr-byte-differences.txt"

  dd if="$TARGET" of="$mbr_before" bs=512 count=1 iflag=fullblock status=none
  cmp "$mbr_before" "$ARCHIVE_MOUNT/$ARCHIVE_SUBDIR/mbr-before.bin" \
    || die "last-moment MBR does not match the verified rescue"
  sfdisk -d "$TARGET" > "$desired_table"
  printf '%s\n' \
    "$(part_path "$TARGET" 4) : start=$P4_START_SECTORS, size=$P4_SIZE_SECTORS, type=83" \
    >> "$desired_table"

  blockdev --setrw "$TARGET" || die "failed to enable writes on exact clone disk"
  TARGET_WRITE_ENABLED=1
  log "writing reviewed MBR table with only primary partition 4 appended"
  sfdisk "$TARGET" < "$desired_table" \
    || die "sfdisk failed; stop and use the verified prefix rescue before any retry"
  blockdev --rereadpt "$TARGET" 2>/dev/null || true
  udevadm settle

  dd if="$TARGET" of="$mbr_after" bs=512 count=1 iflag=fullblock status=none
  verify_mbr_change_scope "$mbr_before" "$mbr_after" "$diff_file"
  validate_mbr_header
  validate_partition_table_shape post
  blockdev --setro "$TARGET" \
    || die "failed to re-lock the whole clone disk after the partition-table write"
  [[ "$(blockdev --getro "$TARGET" 2>/dev/null || true)" == "1" ]] \
    || die "whole clone disk did not become kernel read-only after the partition-table write"
  log "whole clone disk re-locked read-only after the single sfdisk write"
  sfdisk -d "$TARGET" > "$temp_dir/sfdisk-after.txt"

  stage_part="$(partition_on_disk_by_number "$TARGET" 4)" \
    || die "partition 4 did not enumerate after table update"
  [[ "$stage_part" != "$TARGET" ]] \
    || die "resolved stage partition unexpectedly equals the whole clone disk"
  [[ "$(partition_parent_disk "$stage_part")" == "$TARGET" ]] \
    || die "enumerated partition 4 has the wrong parent"
  [[ "$(partition_number_of "$stage_part")" == "4" ]] \
    || die "enumerated stage target is not partition 4"
  [[ "$(partition_sysfs_value "$stage_part" start)" == "$P4_START_SECTORS" ]] \
    || die "pre-mkfs start sector is not $P4_START_SECTORS"
  [[ "$(partition_sysfs_value "$stage_part" size)" == "$P4_SIZE_SECTORS" ]] \
    || die "pre-mkfs sector count is not $P4_SIZE_SECTORS"
  stage_bytes="$(blockdev --getsize64 "$stage_part" 2>/dev/null || true)"
  [[ "$stage_bytes" == "$P4_BYTES" ]] \
    || die "pre-mkfs partition size is $stage_bytes, expected exactly $P4_BYTES"
  [[ "$CONFIRM_PARTITION_BYTES" == "$stage_bytes" ]] \
    || die "operator byte confirmation no longer matches the actual partition"
  [[ -z "$(findmnt -rn -S "$stage_part" -o TARGET 2>/dev/null || true)" ]] \
    || die "partition 4 was mounted unexpectedly before mkfs"

  log "pre-mkfs hard gate passed: target=$stage_part bytes=$stage_bytes parent=$TARGET partition=4"
  blockdev --setrw "$stage_part" || die "failed to enable writes on exact partition 4"
  mkfs.ext4 -F -L "$STAGE_LABEL" -U "$STAGE_UUID" "$stage_part"
  udevadm settle
  [[ "$(blockdev --getsize64 "$stage_part")" == "$P4_BYTES" ]] \
    || die "partition size changed unexpectedly after mkfs"
  [[ "$(label_of "$stage_part")" == "$STAGE_LABEL" ]] || die "stage label verification failed"
  [[ "$(uuid_of "$stage_part")" == "$STAGE_UUID" ]] || die "stage UUID verification failed"
  [[ "$(partuuid_of "$stage_part")" == "$STAGE_PARTUUID" ]] \
    || die "stage PARTUUID verification failed"
  [[ "$(type_of "$stage_part")" == "ext4" ]] || die "stage filesystem verification failed"

  STAGE_TEMP_MOUNT="$(mktemp -d)"
  mount -o rw "$stage_part" "$STAGE_TEMP_MOUNT"
  STAGE_TEMP_MOUNTED=1
  {
    printf 'purpose=pod3-oncard-temporary-emmc-backup-target\n'
    printf 'partition_number=4\n'
    printf 'partition_bytes=%s\n' "$P4_BYTES"
    printf 'label=%s\n' "$STAGE_LABEL"
    printf 'uuid=%s\n' "$STAGE_UUID"
    printf 'partuuid=%s\n' "$STAGE_PARTUUID"
    printf 'created_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > "$STAGE_TEMP_MOUNT/$STAGE_MARKER"
  sync
  umount "$STAGE_TEMP_MOUNT"
  STAGE_TEMP_MOUNTED=0
  rmdir "$STAGE_TEMP_MOUNT"
  STAGE_TEMP_MOUNT=""
  e2fsck -fn "$stage_part" \
    || die "new stage filesystem failed read-only e2fsck"

  write_partition_audit_to_archive "$temp_dir"
  set_clone_readonly || die "failed to return clone and partitions to verified kernel read-only state"
  rm -f "$temp_dir/sfdisk-desired.txt" "$temp_dir/mbr-before.bin" \
    "$temp_dir/mbr-after.bin" "$temp_dir/mbr-byte-differences.txt" \
    "$temp_dir/sfdisk-after.txt"
  rmdir "$temp_dir"
  log "partition 4 created, formatted, marked, audited, and returned read-only"
}

run_verify() {
  local stage_part
  validate_mbr_header
  validate_partition_table_shape post
  stage_part="$(validate_stage_partition_identity)"

  STAGE_TEMP_MOUNT="$(mktemp -d)"
  mount -o ro,noload "$stage_part" "$STAGE_TEMP_MOUNT"
  STAGE_TEMP_MOUNTED=1
  [[ -f "$STAGE_TEMP_MOUNT/$STAGE_MARKER" ]] \
    || die "stage marker is missing: $STAGE_MARKER"
  grep -qx "partition_bytes=$P4_BYTES" "$STAGE_TEMP_MOUNT/$STAGE_MARKER" \
    || die "stage marker byte-size gate failed"
  grep -qx "uuid=$STAGE_UUID" "$STAGE_TEMP_MOUNT/$STAGE_MARKER" \
    || die "stage marker UUID gate failed"
  umount "$STAGE_TEMP_MOUNT"
  STAGE_TEMP_MOUNTED=0
  rmdir "$STAGE_TEMP_MOUNT"
  STAGE_TEMP_MOUNT=""
  log "on-card partition-4 identity and marker verify exactly"
}

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
  return 0
fi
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
    --archive-mount)
      ARCHIVE_MOUNT="${2:-}"
      shift 2
      ;;
    --sentinel-token)
      SENTINEL_TOKEN="${2:-}"
      shift 2
      ;;
    --phase)
      PHASE="${2:-}"
      shift 2
      ;;
    --execute)
      EXECUTE=1
      shift
      ;;
    --i-understand-this-writes-to-archive)
      ACK_ARCHIVE=1
      shift
      ;;
    --i-understand-this-writes-to-clone)
      ACK_CLONE=1
      shift
      ;;
    --confirm-partition-bytes)
      CONFIRM_PARTITION_BYTES="${2:-}"
      shift 2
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

[[ $EUID -eq 0 ]] || die "run as root for authoritative block-device gates"
[[ -n "$TARGET" ]] || die "--target is required"
[[ -n "$SENTINEL_TOKEN" ]] || die "--sentinel-token is required"
[[ "$SENTINEL_TOKEN" =~ ^[A-Za-z0-9._-]+$ ]] || die "sentinel token contains unsafe characters"
case "$PHASE" in
  plan|prefix-backup|create-stage|verify) ;;
  *) die "--phase must be plan, prefix-backup, create-stage, or verify" ;;
esac
[[ "$EXECUTE" -eq 1 || "$ACK_ARCHIVE" -eq 0 ]] \
  || die "archive-write acknowledgment is invalid without --execute"
[[ "$EXECUTE" -eq 1 || "$ACK_CLONE" -eq 0 ]] \
  || die "clone-write acknowledgment is invalid without --execute"
[[ "$PHASE" == "prefix-backup" || "$ACK_ARCHIVE" -eq 0 ]] \
  || die "archive-write acknowledgment is valid only for prefix-backup"
[[ "$PHASE" == "create-stage" || "$ACK_CLONE" -eq 0 ]] \
  || die "clone-write acknowledgment is valid only for create-stage"
[[ "$PHASE" == "create-stage" || -z "$CONFIRM_PARTITION_BYTES" ]] \
  || die "--confirm-partition-bytes is valid only for create-stage"

TARGET="$(readlink -f "$TARGET")"
[[ -b "$TARGET" ]] || die "target is not a block device: $TARGET"
[[ "$(lsblk -ndo TYPE "$TARGET")" == "disk" ]] || die "target must be a whole disk"
[[ -d "$MOUNT_A" && -d "$CAGE_MOUNT" && -d "$ARCHIVE_MOUNT" ]] \
  || die "all three supplied mount directories must exist"

validate_clone_identity_and_mounts
validate_archive_identity

case "$PHASE" in
  plan)
    validate_pre_p4_state
    log "plan gate passed; no writes performed"
    log "phase 1: exact $PREFIX_BYTES-byte prefix rescue to fixed archive $ARCHIVE_UUID"
    log "phase 2: exact partition-4 geometry, MBR byte-scope proof, and $P4_BYTES-byte mkfs gate"
    ;;
  prefix-backup)
    run_prefix_backup
    ;;
  create-stage)
    run_create_stage
    ;;
  verify)
    run_verify
    ;;
esac
