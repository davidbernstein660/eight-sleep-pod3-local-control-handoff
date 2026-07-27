#!/usr/bin/env bash
# One-shot Pod 3 owner-access convergence for both stock eMMC rootfs slots.
#
# This reviewed runtime accepts no arguments. It is installed and armed only
# by the separately reviewed host-side installer. It never writes eMMC p3,
# either MMC boot region, RPMB, U-Boot environment, partition tables, or MCUs.
set -Eeuo pipefail
umask 077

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
EMMC_P1_START="16384"
EMMC_P1_SECTORS="14235648"
EMMC_P1_BYTES="7288651776"
EMMC_P1_LABEL="A"
EMMC_P1_UUID="3ee3b02d-7858-4c4e-ba41-65e8446e130f"
EMMC_P1_PARTUUID="66a83cf3-01"
EMMC_P2_START="14252032"
EMMC_P2_SECTORS="14235648"
EMMC_P2_BYTES="7288651776"
EMMC_P2_LABEL="B"
EMMC_P2_UUID="8c6db418-6b7b-40f5-ad9b-ced22abe83d2"
EMMC_P2_PARTUUID="66a83cf3-02"
EMMC_P3_START="28487680"
EMMC_P3_SECTORS="2048000"
EMMC_P3_BYTES="1048576000"
EMMC_P3_LABEL="cage"
EMMC_P3_UUID="0be31aa5-6f1e-4ae3-b9bb-f100ddfc82fe"
EMMC_P3_PARTUUID="66a83cf3-03"
EMMC_BOOT_BYTES="4194304"
EMMC_BOOT_SECTORS="8192"

BACKUP_RUN_NAME="20210324T102521Z-a80c14b8"
BACKUP_IMAGE="emmc-stock-20210324T102521Z.img.gz"
BACKUP_IMAGE_SHA256="6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783"
BACKUP_CAGE="emmc-cage-20210324T102521Z.tar.gz"
BACKUP_CAGE_SHA256="8e1932cf6a3f3bc6528d7e5e7a22b08a6439cb9626a98cd48723b2b672e42a8e"

STAGE_A_RUN_NAME="20210324T102521Z-baf9a577"
STAGE_A_EXTCSD_SHA256="55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13"
STAGE_A_BOOT_SHA256="bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8"

OWNER_ROOT="/opt/eight-local/owner-access"
PAYLOAD_DIR="$OWNER_ROOT/payload"
MUTATOR="$OWNER_ROOT/apply_pod3_slot_policy.py"
MASK_FILE="$OWNER_ROOT/mask-units.txt"
ARM_FILE="$OWNER_ROOT/ARMED"
CONSUMED_FILE="$OWNER_ROOT/CONSUMED"
OWNER_UNIT="/etc/systemd/system/pod3-owner-access.service"
OWNER_WANTS="/etc/systemd/system/multi-user.target.wants/pod3-owner-access.service"
OWNER_WANTS_TARGET="../pod3-owner-access.service"
MUTATOR_SHA256="1b482491af85eae913a7f9126ad86e90d71d848cbf582985981044480debd0ac"
MASK_SHA256="002c1d9ce9a8c88584a0dd92029c93b4f0b680556b0494e7157a23dfe38bd301"
OWNER_UNIT_SHA256="a26a2f4fc0f7fae8941f4886a2aa6e91cb1d0ba5ffafbac94fbc9fdfbd4075a1"

OUTPUT_PARENT="eight-pod3-owner-access"
REQUIRED_FREE_BYTES="134217728"
LOG_DIR="/run/pod3-owner-access"
STAGE_MOUNT="/mnt/pod3-stage"
SLOT_A_MOUNT="/run/pod3-owner-access/slot-A"
SLOT_B_MOUNT="/run/pod3-owner-access/slot-B"

OUT_DIR=""
OUT_DIR_CREATED=0
STAGE_PART=""
STAGE_DISK=""
STAGE_MOUNTED=0
EMMC=""
P1=""
P2=""
P3=""
BOOT0=""
BOOT1=""
EMMC_PARENT_RW=0
CURRENT_SLOT=""
CURRENT_PART=""
CURRENT_ROOT=""
CURRENT_MOUNTED=0
BIND_DEV=0
BIND_PROC=0
BIND_RUN=0
ARM_MODE=""
ARM_CONSUMED=0
POLICY_COMMITTED=0
RUN_COMPLETE=0
LOG_CAPTURE_ACTIVE=0
LOG_TEE_PID=""
CLEANUP_FAILED=0
CHANGED_SLOTS=()

mkdir -p "$LOG_DIR"
: > "$LOG_DIR/run.log"
exec 3>&1 4>&2
exec > >(tee -a "$LOG_DIR/run.log" >&3) 2>&1
LOG_TEE_PID="${!:-}"
LOG_CAPTURE_ACTIVE=1

log() {
  echo "[pod3-owner-access] $(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >&2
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
    || fail "resolved parent is not a block device for $part"
  readlink -f "/dev/$parent"
}

partition_number_of() {
  local part="$1"
  local name file value
  name="$(basename "$(readlink -f "$part")")"
  file="/sys/class/block/$name/partition"
  [[ -r "$file" ]] || fail "partition metadata is missing for $part"
  value="$(tr -d '[:space:]' < "$file")"
  [[ "$value" =~ ^[0-9]+$ ]] || fail "invalid partition number for $part"
  printf '%s\n' "$value"
}

partition_sysfs_value() {
  local part="$1"
  local field="$2"
  local name file value
  name="$(basename "$(readlink -f "$part")")"
  file="/sys/class/block/$name/$field"
  [[ -r "$file" ]] || fail "sysfs $field is missing for $part"
  value="$(tr -d '[:space:]' < "$file")"
  [[ "$value" =~ ^[0-9]+$ ]] || fail "invalid sysfs $field for $part"
  printf '%s\n' "$value"
}

partition_on_disk_by_number() {
  local disk="$1"
  local wanted="$2"
  local file number part parent
  local matches=()

  for file in /sys/class/block/*/partition; do
    [[ -r "$file" ]] || continue
    number="$(tr -d '[:space:]' < "$file")"
    [[ "$number" == "$wanted" ]] || continue
    part="/dev/$(basename "$(dirname "$file")")"
    [[ -b "$part" ]] || continue
    parent="$(disk_from_part "$part")"
    [[ "$parent" == "$disk" ]] || continue
    matches+=("$part")
  done
  [[ "${#matches[@]}" -le 1 ]] \
    || fail "multiple partition-$wanted children found on $disk"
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
  [[ "$removable" == "0" ]]
}

assert_unmounted() {
  local device="$1"
  local source target
  while read -r source target; do
    [[ -n "$source" ]] || continue
    source="$(readlink -f "$source" 2>/dev/null || printf '%s' "$source")"
    case "$source" in
      "$device"|"$device"p[0-9]*|"$device"boot[01])
        fail "eMMC source is mounted at $target: $source"
        ;;
    esac
  done < <(findmnt -rn -o SOURCE,TARGET 2>/dev/null || true)
}

require_ro() {
  local device="$1"
  [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
    || fail "kernel read-only flag is not set: $device"
}

set_ro() {
  local device="$1"
  [[ -b "$device" ]] || fail "read-only target is not a block device: $device"
  blockdev --setro "$device" || fail "failed to set read-only: $device"
  require_ro "$device"
}

set_rw() {
  local device="$1"
  [[ -b "$device" ]] || fail "writable target is not a block device: $device"
  blockdev --setrw "$device" || fail "failed to set writable: $device"
  [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "0" ]] \
    || fail "kernel writable verification failed: $device"
}

assert_boot_region() {
  local region="$1"
  local suffix="$2"
  local emmc_name region_name emmc_sysfs region_sysfs region_device
  local force_file force_value card_type

  emmc_name="$(basename "$EMMC")"
  region_name="$(basename "$region")"
  [[ "$region_name" == "${emmc_name}${suffix}" ]] \
    || fail "boot-region name does not match selected eMMC"
  emmc_sysfs="$(readlink -f "/sys/block/$emmc_name" 2>/dev/null || true)"
  region_sysfs="$(readlink -f "/sys/block/$region_name" 2>/dev/null || true)"
  region_device="$(
    readlink -f "/sys/block/$region_name/device" 2>/dev/null || true
  )"
  [[ "$region_sysfs" == "$emmc_sysfs/$region_name" ]] \
    || fail "boot region is not nested under selected eMMC"
  [[ "$region_device" == "$emmc_sysfs" ]] \
    || fail "boot-region device link does not resolve to selected eMMC"
  card_type="$(tr -d '[:space:]' < "$emmc_sysfs/device/type")"
  [[ "$card_type" == "MMC" ]] || fail "selected device is not an MMC card"
  force_file="/sys/class/block/$region_name/force_ro"
  [[ -r "$force_file" ]] || fail "boot-region force_ro is unavailable"
  force_value="$(tr -d '[:space:]' < "$force_file")"
  [[ "$force_value" == "1" ]] \
    || fail "$region force_ro is not 1; refusing all writes"
  [[ "$(blockdev --getsize64 "$region")" == "$EMMC_BOOT_BYTES" ]] \
    || fail "$region byte size mismatch"
  [[ "$(blockdev --getsz "$region")" == "$EMMC_BOOT_SECTORS" ]] \
    || fail "$region sector count mismatch"
}

validate_partition() {
  local device="$1"
  local number="$2"
  local start="$3"
  local sectors="$4"
  local bytes="$5"
  local label="$6"
  local uuid="$7"
  local partuuid="$8"

  [[ -b "$device" ]] || fail "required eMMC partition is missing: $device"
  [[ "$(disk_from_part "$device")" == "$EMMC" ]] \
    || fail "$device does not belong to selected eMMC"
  [[ "$(partition_number_of "$device")" == "$number" ]] \
    || fail "$device partition number mismatch"
  [[ "$(partition_sysfs_value "$device" start)" == "$start" ]] \
    || fail "$device start-sector mismatch"
  [[ "$(partition_sysfs_value "$device" size)" == "$sectors" ]] \
    || fail "$device sector-count mismatch"
  [[ "$(blockdev --getsize64 "$device")" == "$bytes" ]] \
    || fail "$device byte-size mismatch"
  [[ "$(blkid -s TYPE -o value "$device" 2>/dev/null || true)" == "ext4" ]] \
    || fail "$device is not ext4"
  [[ "$(label_of "$device")" == "$label" ]] || fail "$device label mismatch"
  [[ "$(uuid_of "$device")" == "$uuid" ]] || fail "$device UUID mismatch"
  [[ "$(partuuid_of "$device")" == "$partuuid" ]] \
    || fail "$device PARTUUID mismatch"
}

mount_stage() {
  local root_source root_disk root_number expected stage_number
  local mounted_source mounted_target options marker_value
  local matches=()

  mapfile -t matches < <(
    blkid -t "UUID=$STAGE_UUID" -o device 2>/dev/null || true
  )
  [[ "${#matches[@]}" -eq 1 ]] \
    || fail "expected exactly one fixed-UUID POD3STAGE partition"
  STAGE_PART="$(readlink -f "${matches[0]}")"
  STAGE_DISK="$(disk_from_part "$STAGE_PART")"
  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  [[ -n "$root_source" ]] || fail "could not resolve recovery root source"
  root_source="$(readlink -f "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  root_number="$(partition_number_of "$root_source")"
  stage_number="$(partition_number_of "$STAGE_PART")"
  [[ "$root_number" == "1" ]] || fail "recovery root is not partition 1"
  [[ "$root_disk" == "$STAGE_DISK" ]] \
    || fail "POD3STAGE is not on the recovery root disk"
  [[ "$stage_number" == "$STAGE_PARTITION_NUMBER" ]] \
    || fail "POD3STAGE is not partition 4"
  [[ "$(partition_sysfs_value "$STAGE_PART" start)" \
    == "$STAGE_PARTITION_START_SECTORS" ]] \
    || fail "POD3STAGE start mismatch"
  [[ "$(partition_sysfs_value "$STAGE_PART" size)" \
    == "$STAGE_PARTITION_SECTORS" ]] \
    || fail "POD3STAGE size mismatch"
  expected="$(
    partition_on_disk_by_number "$root_disk" "$STAGE_PARTITION_NUMBER"
  )" || fail "recovery disk has no partition 4"
  [[ "$expected" == "$STAGE_PART" ]] \
    || fail "fixed-UUID POD3STAGE is not root-disk p4"
  is_triad_disk "$root_disk" || fail "recovery disk lacks A/B/cage triad"
  [[ "$(blockdev --getsize64 "$root_disk")" == "$RECOVERY_DISK_BYTES" ]] \
    || fail "recovery disk byte-size mismatch"
  [[ "$(blockdev --getsize64 "$STAGE_PART")" == "$STAGE_PARTITION_BYTES" ]] \
    || fail "POD3STAGE byte-size mismatch"
  [[ "$(label_of "$STAGE_PART")" == "$STAGE_LABEL" ]] \
    || fail "POD3STAGE label mismatch"
  [[ "$(uuid_of "$STAGE_PART")" == "$STAGE_UUID" ]] \
    || fail "POD3STAGE UUID mismatch"
  [[ "$(partuuid_of "$STAGE_PART")" == "$STAGE_PARTUUID" ]] \
    || fail "POD3STAGE PARTUUID mismatch"
  [[ "$(blkid -s TYPE -o value "$STAGE_PART")" == "ext4" ]] \
    || fail "POD3STAGE is not ext4"

  mounted_target="$(
    findmnt -rn -S "$STAGE_PART" -o TARGET 2>/dev/null | head -n1 || true
  )"
  [[ -z "$mounted_target" || "$mounted_target" == "$STAGE_MOUNT" ]] \
    || fail "POD3STAGE is mounted at an unexpected path"
  mkdir -p "$STAGE_MOUNT"
  if ! mountpoint -q "$STAGE_MOUNT"; then
    mount -o rw,nosuid,nodev,noexec "$STAGE_PART" "$STAGE_MOUNT" \
      || fail "failed to mount POD3STAGE read-write"
  fi
  STAGE_MOUNTED=1
  mounted_source="$(findmnt -n -o SOURCE --target "$STAGE_MOUNT")"
  mounted_source="$(readlink -f "$mounted_source")"
  [[ "$mounted_source" == "$STAGE_PART" ]] \
    || fail "POD3STAGE mount source mismatch"
  options="$(findmnt -n -o OPTIONS --target "$STAGE_MOUNT")"
  [[ ",$options," == *,rw,* ]] || fail "POD3STAGE is not read-write"
  [[ -f "$STAGE_MOUNT/$STAGE_MARKER" ]] || fail "POD3STAGE marker missing"
  marker_value="$(
    awk -F= '$1 == "partition_number" {print $2}' \
      "$STAGE_MOUNT/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_PARTITION_NUMBER" ]] \
    || fail "POD3STAGE marker partition mismatch"
  marker_value="$(
    awk -F= '$1 == "partition_bytes" {print $2}' \
      "$STAGE_MOUNT/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_PARTITION_BYTES" ]] \
    || fail "POD3STAGE marker size mismatch"
  marker_value="$(
    awk -F= '$1 == "uuid" {print $2}' "$STAGE_MOUNT/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_UUID" ]] \
    || fail "POD3STAGE marker UUID mismatch"
  marker_value="$(
    awk -F= '$1 == "partuuid" {print $2}' "$STAGE_MOUNT/$STAGE_MARKER"
  )"
  [[ "$marker_value" == "$STAGE_PARTUUID" ]] \
    || fail "POD3STAGE marker PARTUUID mismatch"
  mkdir -p "$STAGE_MOUNT/$OUTPUT_PARENT"
}

find_and_lock_emmc() {
  local root_source root_disk sysdisk disk unexpected
  local candidates=()

  root_source="$(readlink -f "$(findmnt -n -o SOURCE /)")"
  root_disk="$(disk_from_part "$root_source")"
  for sysdisk in /sys/block/mmcblk*; do
    [[ -e "$sysdisk" ]] || continue
    disk="/dev/$(basename "$sysdisk")"
    [[ -b "$disk" && "$disk" != "$root_disk" ]] || continue
    is_nonremovable_mmc "$disk" || continue
    if is_triad_disk "$disk"; then
      if unexpected="$(partition_on_disk_by_number "$disk" 4)"; then
        fail "eMMC candidate unexpectedly has p4: $unexpected"
      fi
      candidates+=("$disk")
    fi
  done
  [[ "${#candidates[@]}" -eq 1 ]] \
    || fail "expected exactly one non-root non-removable A/B/cage eMMC"
  EMMC="${candidates[0]}"
  [[ "$EMMC" != "$STAGE_DISK" ]] || fail "eMMC equals recovery disk"
  [[ "$(blockdev --getsize64 "$EMMC")" == "$EMMC_USER_BYTES" ]] \
    || fail "eMMC user-area byte size mismatch"
  [[ "$(blockdev --getsz "$EMMC")" == "$EMMC_USER_SECTORS" ]] \
    || fail "eMMC user-area sector count mismatch"
  P1="$(part_path "$EMMC" 1)"
  P2="$(part_path "$EMMC" 2)"
  P3="$(part_path "$EMMC" 3)"
  validate_partition "$P1" 1 "$EMMC_P1_START" "$EMMC_P1_SECTORS" \
    "$EMMC_P1_BYTES" "$EMMC_P1_LABEL" "$EMMC_P1_UUID" "$EMMC_P1_PARTUUID"
  validate_partition "$P2" 2 "$EMMC_P2_START" "$EMMC_P2_SECTORS" \
    "$EMMC_P2_BYTES" "$EMMC_P2_LABEL" "$EMMC_P2_UUID" "$EMMC_P2_PARTUUID"
  validate_partition "$P3" 3 "$EMMC_P3_START" "$EMMC_P3_SECTORS" \
    "$EMMC_P3_BYTES" "$EMMC_P3_LABEL" "$EMMC_P3_UUID" "$EMMC_P3_PARTUUID"
  BOOT0="/dev/$(basename "$EMMC")boot0"
  BOOT1="/dev/$(basename "$EMMC")boot1"
  [[ -b "$BOOT0" && -b "$BOOT1" ]] || fail "eMMC boot regions missing"
  assert_boot_region "$BOOT0" boot0
  assert_boot_region "$BOOT1" boot1
  assert_unmounted "$EMMC"
  for disk in "$EMMC" "$P1" "$P2" "$P3" "$BOOT0" "$BOOT1"; do
    set_ro "$disk"
  done
}

parse_arm() {
  local line key value
  local -A arm=()
  local -A seen=()
  local expected_keys=(
    schema mode payload_manifest_sha256 runtime_sha256
    mutator_sha256 mask_sha256 unit_sha256 arm_nonce
  )

  [[ -f "$ARM_FILE" && ! -L "$ARM_FILE" ]] \
    || fail "owner-access arm file is missing or not regular"
  [[ "$(stat -c %a "$ARM_FILE")" == "600" ]] \
    || fail "owner-access arm file mode is not 0600"
  [[ "$(stat -c %u:%g "$ARM_FILE")" == "0:0" ]] \
    || fail "owner-access arm file ownership mismatch"
  [[ ! -e "$CONSUMED_FILE" && ! -L "$CONSUMED_FILE" ]] \
    || fail "a prior consumed arm record still exists"
  while IFS= read -r line; do
    [[ "$line" == *=* ]] || fail "arm file contains invalid syntax"
    key="${line%%=*}"
    value="${line#*=}"
    [[ -n "$key" && -n "$value" ]] || fail "arm file contains an empty field"
    case "$key" in
      schema|mode|payload_manifest_sha256|runtime_sha256|mutator_sha256|\
mask_sha256|unit_sha256|arm_nonce)
        ;;
      *) fail "arm file contains an unknown field" ;;
    esac
    [[ -z "${seen[$key]:-}" ]] || fail "arm file contains a duplicate field"
    seen["$key"]=1
    arm["$key"]="$value"
  done < "$ARM_FILE"
  [[ "${#arm[@]}" -eq "${#expected_keys[@]}" ]] \
    || fail "arm file field count mismatch"
  for key in "${expected_keys[@]}"; do
    [[ "${seen[$key]:-}" == "1" ]] || fail "arm file is missing field: $key"
  done
  [[ "${arm[schema]}" == "pod3-owner-arm-v1" ]] || fail "arm schema mismatch"
  [[ "${arm[mode]}" == "initial" || "${arm[mode]}" == "repair" ]] \
    || fail "arm mode is invalid"
  ARM_MODE="${arm[mode]}"
  for key in payload_manifest_sha256 runtime_sha256 mutator_sha256 \
    mask_sha256 unit_sha256; do
    [[ "${arm[$key]}" =~ ^[0-9a-f]{64}$ ]] \
      || fail "arm hash field is invalid: $key"
  done
  [[ "${arm[arm_nonce]}" =~ ^[A-Za-z0-9._-]{8,80}$ ]] \
    || fail "arm nonce is invalid"
  [[ "$(sha256sum "$0" | awk '{print $1}')" == "${arm[runtime_sha256]}" ]] \
    || fail "runtime self-hash does not match arm record"
  [[ "$(sha256sum "$MUTATOR" | awk '{print $1}')" == "$MUTATOR_SHA256" \
    && "${arm[mutator_sha256]}" == "$MUTATOR_SHA256" ]] \
    || fail "slot mutator source hash mismatch"
  [[ "$(sha256sum "$MASK_FILE" | awk '{print $1}')" == "$MASK_SHA256" \
    && "${arm[mask_sha256]}" == "$MASK_SHA256" ]] \
    || fail "mask-list source hash mismatch"
  [[ "$(sha256sum "$OWNER_UNIT" | awk '{print $1}')" == "$OWNER_UNIT_SHA256" \
    && "${arm[unit_sha256]}" == "$OWNER_UNIT_SHA256" ]] \
    || fail "owner-access unit source hash mismatch"
  [[ -f "$PAYLOAD_DIR/payload.manifest" \
    && ! -L "$PAYLOAD_DIR/payload.manifest" ]] \
    || fail "sealed payload manifest is missing"
  [[ "$(sha256sum "$PAYLOAD_DIR/payload.manifest" | awk '{print $1}')" \
    == "${arm[payload_manifest_sha256]}" ]] \
    || fail "sealed payload manifest does not match arm record"
  [[ "$(cat "$PAYLOAD_DIR/payload.manifest.sha256")" \
    == "${arm[payload_manifest_sha256]}" ]] \
    || fail "sealed payload manifest checksum file mismatch"
  [[ -x "$MUTATOR" ]] || fail "slot mutator is not executable"
  [[ "$(readlink "$OWNER_WANTS" 2>/dev/null || true)" \
    == "$OWNER_WANTS_TARGET" ]] \
    || fail "owner-access unit is not the exact enabled oneshot"
}

validate_recovery_isolation() {
  local path
  local system_masks=(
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
  local user_masks=(
    obex.service
    dbus-org.bluez.obex.service
    bluetooth.target
  )
  for path in "${system_masks[@]}"; do
    [[ "$(readlink "/etc/systemd/system/$path" 2>/dev/null || true)" \
      == "/dev/null" ]] || fail "recovery system mask is missing: $path"
  done
  for path in "${user_masks[@]}"; do
    [[ "$(readlink "/etc/systemd/user/$path" 2>/dev/null || true)" \
      == "/dev/null" ]] || fail "recovery user mask is missing: $path"
  done
}

consume_arm() {
  cp -p "$ARM_FILE" "$OUT_DIR/ARM_RECORD" \
    || fail "failed to preserve arm record in run evidence"
  rm "$OWNER_WANTS" || fail "failed to disable owner-access oneshot"
  mv -T "$ARM_FILE" "$CONSUMED_FILE" \
    || fail "failed to consume one-shot arm record"
  sync || fail "failed to persist one-shot consumption"
  [[ ! -e "$OWNER_WANTS" && ! -L "$OWNER_WANTS" ]] \
    || fail "owner-access wants link survived one-shot consumption"
  [[ -f "$CONSUMED_FILE" && ! -L "$CONSUMED_FILE" ]] \
    || fail "consumed arm record is missing"
  ARM_CONSUMED=1
}

verify_backup_gate() {
  local backup_dir stage_a_dir
  backup_dir="$STAGE_MOUNT/eight-pod3-backup/$BACKUP_RUN_NAME"
  stage_a_dir="$STAGE_MOUNT/eight-pod3-hardware-region-capture/$STAGE_A_RUN_NAME"
  [[ -f "$backup_dir/STATUS_SUCCESS" \
    && ! -e "$backup_dir/STATUS_FAILED" \
    && ! -e "$backup_dir/STATUS_IN_PROGRESS" ]] \
    || fail "user-area backup status gate failed"
  [[ -f "$backup_dir/$BACKUP_IMAGE" \
    && "$(sha256sum "$backup_dir/$BACKUP_IMAGE" | awk '{print $1}')" \
      == "$BACKUP_IMAGE_SHA256" ]] \
    || fail "user-area backup image checksum mismatch"
  [[ -f "$backup_dir/$BACKUP_CAGE" \
    && "$(sha256sum "$backup_dir/$BACKUP_CAGE" | awk '{print $1}')" \
      == "$BACKUP_CAGE_SHA256" ]] \
    || fail "cage backup checksum mismatch"
  gzip -t "$backup_dir/$BACKUP_IMAGE" \
    || fail "user-area backup gzip integrity failed"
  gzip -t "$backup_dir/$BACKUP_CAGE" \
    || fail "cage backup gzip integrity failed"

  [[ -f "$stage_a_dir/STATUS_SUCCESS" \
    && -f "$stage_a_dir/CAPTURE_COMPLETE" \
    && ! -e "$stage_a_dir/STATUS_FAILED" \
    && ! -e "$stage_a_dir/STATUS_IN_PROGRESS" ]] \
    || fail "Stage A success-marker gate failed"
  (
    cd "$stage_a_dir"
    sha256sum -c ext_csd.bin.sha256
    sha256sum -c boot0.bin.sha256
    sha256sum -c boot1.bin.sha256
  ) > "$OUT_DIR/stage-a-checksums.txt" \
    || fail "Stage A portable checksums failed"
  [[ "$(sha256sum "$stage_a_dir/ext_csd.bin" | awk '{print $1}')" \
    == "$STAGE_A_EXTCSD_SHA256" ]] || fail "Stage A EXT_CSD hash mismatch"
  [[ "$(sha256sum "$stage_a_dir/boot0.bin" | awk '{print $1}')" \
    == "$STAGE_A_BOOT_SHA256" ]] || fail "Stage A boot0 hash mismatch"
  [[ "$(sha256sum "$stage_a_dir/boot1.bin" | awk '{print $1}')" \
    == "$STAGE_A_BOOT_SHA256" ]] || fail "Stage A boot1 hash mismatch"
  grep -qx 'partition_config_hex=0x00' "$stage_a_dir/ext_csd-summary.txt" \
    || fail "Stage A PARTITION_CONFIG is not 0x00"
  grep -qx 'force_ro_verified_before_after=yes' \
    "$stage_a_dir/CAPTURE_COMPLETE" \
    || fail "Stage A force_ro completion evidence missing"
  [[ "$(grep -c 'read_only=1' \
    "$stage_a_dir/emmc-kernel-readonly.txt")" -eq 6 ]] \
    || fail "Stage A pre-read RO evidence count mismatch"
  [[ "$(grep -c 'read_only=1' \
    "$stage_a_dir/emmc-kernel-readonly-after.txt")" -eq 6 ]] \
    || fail "Stage A post-read RO evidence count mismatch"
  [[ "$(grep -c 'force_ro=1' \
    "$stage_a_dir/emmc-kernel-readonly-after.txt")" -eq 2 ]] \
    || fail "Stage A post-read force_ro evidence count mismatch"
  {
    printf 'backup_run=%s\n' "$BACKUP_RUN_NAME"
    printf 'backup_image_sha256=%s\n' "$BACKUP_IMAGE_SHA256"
    printf 'backup_cage_sha256=%s\n' "$BACKUP_CAGE_SHA256"
    printf 'backup_gzip_verified=yes\n'
    printf 'stage_a_run=%s\n' "$STAGE_A_RUN_NAME"
    printf 'stage_a_extcsd_sha256=%s\n' "$STAGE_A_EXTCSD_SHA256"
    printf 'stage_a_boot0_sha256=%s\n' "$STAGE_A_BOOT_SHA256"
    printf 'stage_a_boot1_sha256=%s\n' "$STAGE_A_BOOT_SHA256"
    printf 'stage_a_force_ro_verified=yes\n'
  } > "$OUT_DIR/prerequisite-backups.txt" \
    || fail "failed to persist prerequisite evidence"
}

check_stage_capacity() {
  local available_kib available_bytes
  available_kib="$(df -Pk "$STAGE_MOUNT" | awk 'END {print $4}')"
  [[ "$available_kib" =~ ^[0-9]+$ ]] \
    || fail "could not determine POD3STAGE free space"
  available_bytes=$((available_kib * 1024))
  {
    printf 'required_free_bytes=%s\n' "$REQUIRED_FREE_BYTES"
    printf 'available_bytes=%s\n' "$available_bytes"
  } > "$OUT_DIR/capacity-precheck.txt"
  (( available_bytes >= REQUIRED_FREE_BYTES )) \
    || fail "insufficient POD3STAGE space for rollback evidence"
}

capture_inventory() {
  local prefix="$1"
  if ! lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,RO,MOUNTPOINTS \
    > "$OUT_DIR/$prefix-lsblk.txt" 2>&1; then
    lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,RO,MOUNTPOINT \
      > "$OUT_DIR/$prefix-lsblk.txt" 2>&1 || true
  fi
  blkid > "$OUT_DIR/$prefix-blkid.txt" 2>&1 || true
  findmnt > "$OUT_DIR/$prefix-findmnt.txt" 2>&1 || true
  mount > "$OUT_DIR/$prefix-mount.txt" 2>&1 || true
  cat /proc/cmdline > "$OUT_DIR/$prefix-proc-cmdline.txt" 2>&1 || true
  cat /proc/partitions > "$OUT_DIR/$prefix-proc-partitions.txt" 2>&1 || true
  dmesg > "$OUT_DIR/$prefix-dmesg.txt" 2>&1 || true
}

record_ro_state() {
  local output="$1"
  local device name force_file
  : > "$output"
  for device in "$EMMC" "$P1" "$P2" "$P3" "$BOOT0" "$BOOT1"; do
    printf '%s read_only=%s\n' \
      "$device" "$(blockdev --getro "$device" 2>/dev/null || true)" \
      >> "$output"
  done
  for device in "$BOOT0" "$BOOT1"; do
    name="$(basename "$device")"
    force_file="/sys/class/block/$name/force_ro"
    printf '%s force_ro=%s\n' \
      "$device" "$(tr -d '[:space:]' < "$force_file")" >> "$output"
  done
}

slot_values() {
  local slot="$1"
  case "$slot" in
    A)
      CURRENT_PART="$P1"
      CURRENT_ROOT="$SLOT_A_MOUNT"
      ;;
    B)
      CURRENT_PART="$P2"
      CURRENT_ROOT="$SLOT_B_MOUNT"
      ;;
    *) fail "invalid slot name: $slot" ;;
  esac
  CURRENT_SLOT="$slot"
}

assert_exact_mount() {
  local part="$1"
  local root="$2"
  local expected_mode="$3"
  local source options
  source="$(readlink -f "$(findmnt -n -o SOURCE --target "$root")")"
  [[ "$source" == "$part" ]] || fail "slot mount source mismatch"
  options="$(findmnt -n -o OPTIONS --target "$root")"
  [[ ",$options," == *",$expected_mode,"* ]] \
    || fail "slot mount mode mismatch"
}

mount_slot_readonly() {
  local slot="$1"
  slot_values "$slot"
  mkdir -p "$CURRENT_ROOT"
  mount -o ro,noload,nosuid,nodev,noexec "$CURRENT_PART" "$CURRENT_ROOT" \
    || fail "failed to mount slot $slot read-only"
  CURRENT_MOUNTED=1
  assert_exact_mount "$CURRENT_PART" "$CURRENT_ROOT" ro
}

mount_slot_writable() {
  local slot="$1"
  slot_values "$slot"
  mkdir -p "$CURRENT_ROOT"
  mount -o rw,nosuid,nodev "$CURRENT_PART" "$CURRENT_ROOT" \
    || fail "failed to mount slot $slot read-write"
  CURRENT_MOUNTED=1
  assert_exact_mount "$CURRENT_PART" "$CURRENT_ROOT" rw
}

unmount_validation_binds() {
  local failed=0
  if [[ "$BIND_RUN" -eq 1 ]]; then
    if umount "$CURRENT_ROOT/run"; then
      BIND_RUN=0
    else
      failed=1
    fi
  fi
  if [[ "$BIND_PROC" -eq 1 ]]; then
    if umount "$CURRENT_ROOT/proc"; then
      BIND_PROC=0
    else
      failed=1
    fi
  fi
  if [[ "$BIND_DEV" -eq 1 ]]; then
    if umount "$CURRENT_ROOT/dev"; then
      BIND_DEV=0
    else
      failed=1
    fi
  fi
  return "$failed"
}

unmount_current_slot() {
  unmount_validation_binds \
    || fail "failed to unmount target-validation bind"
  if [[ "$CURRENT_MOUNTED" -eq 1 ]]; then
    sync || fail "sync failed before slot unmount"
    umount "$CURRENT_ROOT" || fail "failed to unmount slot $CURRENT_SLOT"
    CURRENT_MOUNTED=0
  fi
}

snapshot_slot() {
  local slot="$1"
  local slot_dir rollback_dir
  slot_dir="$OUT_DIR/slot-$slot"
  rollback_dir="$slot_dir/rollback"
  mkdir -p "$slot_dir"
  mount_slot_readonly "$slot"
  # Record the slot before invoking the mutator. The mutator has its own
  # rollback, but this ensures the outer finalizer also retries the fixed-path
  # rollback if the mutator is interrupted or cannot verify its own rollback.
  CHANGED_SLOTS+=("$slot")
  "$MUTATOR" \
    --operation snapshot \
    --mode "$ARM_MODE" \
    --slot "$slot" \
    --root "$CURRENT_ROOT" \
    --payload "$PAYLOAD_DIR" \
    --mask-file "$MASK_FILE" \
    --rollback-dir "$rollback_dir" \
    || fail "slot $slot rollback snapshot failed"
  unmount_current_slot
  require_ro "$CURRENT_PART"
}

set_parent_writable() {
  set_rw "$EMMC"
  EMMC_PARENT_RW=1
  set_ro "$P1"
  set_ro "$P2"
  set_ro "$P3"
  set_ro "$BOOT0"
  set_ro "$BOOT1"
  assert_boot_region "$BOOT0" boot0
  assert_boot_region "$BOOT1" boot1
}

prepare_slot_write() {
  local slot="$1"
  local other_part
  slot_values "$slot"
  if [[ "$CURRENT_PART" == "$P1" ]]; then
    other_part="$P2"
  else
    other_part="$P1"
  fi
  [[ "$EMMC_PARENT_RW" -eq 1 ]] || fail "eMMC parent is not writable"
  set_ro "$P1"
  set_ro "$P2"
  set_ro "$P3"
  set_ro "$BOOT0"
  set_ro "$BOOT1"
  set_rw "$CURRENT_PART"
  require_ro "$other_part"
  require_ro "$P3"
  require_ro "$BOOT0"
  require_ro "$BOOT1"
  assert_boot_region "$BOOT0" boot0
  assert_boot_region "$BOOT1" boot1
}

run_preen_fsck() {
  local slot="$1"
  local log_file="$OUT_DIR/slot-$slot/e2fsck-preen.txt"
  local rc
  set +e
  e2fsck -p "$CURRENT_PART" > "$log_file" 2>&1
  rc=$?
  set -e
  case "$rc" in
    0|1) ;;
    *) fail "slot $slot e2fsck -p returned $rc" ;;
  esac
  printf 'exit_code=%s\n' "$rc" >> "$log_file"
}

mount_validation_binds() {
  mkdir -p "$CURRENT_ROOT/dev" "$CURRENT_ROOT/proc" "$CURRENT_ROOT/run"
  mkdir -p /run/sshd
  mount --bind /dev "$CURRENT_ROOT/dev" \
    || fail "failed to bind /dev for target validation"
  BIND_DEV=1
  mount --bind /proc "$CURRENT_ROOT/proc" \
    || fail "failed to bind /proc for target validation"
  BIND_PROC=1
  mount --bind /run "$CURRENT_ROOT/run" \
    || fail "failed to bind /run for target validation"
  BIND_RUN=1
}

require_effective_sshd_value() {
  local file="$1"
  local key="$2"
  local expected="$3"
  local values=()
  mapfile -t values < <(
    awk -v key="$key" '$1 == key {sub($1 FS, ""); print}' "$file"
  )
  [[ "${#values[@]}" -eq 1 && "${values[0]}" == "$expected" ]] \
    || fail "slot $CURRENT_SLOT effective sshd $key mismatch"
}

validate_target_policy() {
  local slot="$1"
  local slot_dir="$OUT_DIR/slot-$slot"
  local effective="$slot_dir/sshd-effective.txt"
  local fingerprint_file="$slot_dir/ssh-host-key-fingerprints.txt"
  local sudo_effective="$slot_dir/sudo-effective-rewt.txt"
  local key

  mount_validation_binds
  chroot "$CURRENT_ROOT" /usr/sbin/visudo -cf /etc/sudoers \
    > "$slot_dir/visudo-check.txt" 2>&1 \
    || fail "slot $slot target visudo validation failed"
  chroot "$CURRENT_ROOT" /usr/bin/sudo -l -U rewt \
    > "$sudo_effective" 2>&1 \
    || fail "slot $slot target sudo effective-policy validation failed"
  grep -Fq '(root) NOPASSWD: ALL' "$sudo_effective" \
    || fail "slot $slot effective rewt root escalation policy mismatch"
  chroot "$CURRENT_ROOT" /usr/sbin/sshd -t -f /etc/ssh/sshd_config \
    > "$slot_dir/sshd-syntax.txt" 2>&1 \
    || fail "slot $slot target sshd syntax validation failed"
  chroot "$CURRENT_ROOT" /usr/sbin/sshd -T \
    -f /etc/ssh/sshd_config \
    -C user=rewt,host=pod3.local,addr=127.0.0.1 \
    > "$effective" 2>&1 \
    || fail "slot $slot target sshd effective-policy validation failed"
  require_effective_sshd_value "$effective" port "8822"
  require_effective_sshd_value "$effective" permitrootlogin "no"
  require_effective_sshd_value "$effective" pubkeyauthentication "yes"
  require_effective_sshd_value "$effective" authenticationmethods "publickey"
  require_effective_sshd_value "$effective" authorizedkeysfile \
    ".ssh/authorized_keys"
  require_effective_sshd_value "$effective" passwordauthentication "no"
  require_effective_sshd_value "$effective" challengeresponseauthentication "no"
  require_effective_sshd_value "$effective" allowtcpforwarding "no"
  require_effective_sshd_value "$effective" allowagentforwarding "no"
  require_effective_sshd_value "$effective" x11forwarding "no"
  require_effective_sshd_value "$effective" permittunnel "no"
  require_effective_sshd_value "$effective" usedns "no"
  grep -qx 'allowusers rewt' "$effective" \
    || fail "slot $slot effective AllowUsers policy mismatch"
  chroot "$CURRENT_ROOT" /usr/sbin/NetworkManager --print-config \
    > "$slot_dir/networkmanager-effective.txt" 2>&1 \
    || fail "slot $slot NetworkManager configuration validation failed"
  grep -q '^dns=none$' "$slot_dir/networkmanager-effective.txt" \
    || fail "slot $slot NetworkManager DNS policy mismatch"
  grep -q '^path=/etc/NetworkManager/system-connections/$' \
    "$slot_dir/networkmanager-effective.txt" \
    || fail "slot $slot NetworkManager keyfile path mismatch"

  : > "$fingerprint_file"
  for key in rsa ecdsa ed25519; do
    [[ -f "$CURRENT_ROOT/etc/ssh/ssh_host_${key}_key" \
      && -f "$CURRENT_ROOT/etc/ssh/ssh_host_${key}_key.pub" ]] \
      || fail "slot $slot host key pair is incomplete: $key"
    [[ "$(stat -c %a "$CURRENT_ROOT/etc/ssh/ssh_host_${key}_key")" == "600" ]] \
      || fail "slot $slot private host-key mode mismatch: $key"
    chroot "$CURRENT_ROOT" /usr/bin/ssh-keygen -l -E sha256 \
      -f "/etc/ssh/ssh_host_${key}_key.pub" \
      >> "$fingerprint_file" \
      || fail "slot $slot host-key fingerprint failed: $key"
  done
  chmod 600 "$fingerprint_file"
  unmount_validation_binds \
    || fail "failed to remove slot $slot validation binds"
}

run_readonly_fsck() {
  local slot="$1"
  local log_file="$OUT_DIR/slot-$slot/e2fsck-post-readonly.txt"
  local rc
  set +e
  e2fsck -f -n "$CURRENT_PART" > "$log_file" 2>&1
  rc=$?
  set -e
  printf 'exit_code=%s\n' "$rc" >> "$log_file"
  [[ "$rc" -eq 0 ]] || fail "slot $slot post-write read-only fsck returned $rc"
}

process_slot() {
  local slot="$1"
  local rollback_dir="$OUT_DIR/slot-$slot/rollback"

  prepare_slot_write "$slot"
  run_preen_fsck "$slot"
  mount_slot_writable "$slot"
  "$MUTATOR" \
    --operation apply \
    --mode "$ARM_MODE" \
    --slot "$slot" \
    --root "$CURRENT_ROOT" \
    --payload "$PAYLOAD_DIR" \
    --mask-file "$MASK_FILE" \
    --rollback-dir "$rollback_dir" \
    || fail "slot $slot fixed-path mutation failed"
  validate_target_policy "$slot"
  "$MUTATOR" \
    --operation verify \
    --mode repair \
    --slot "$slot" \
    --root "$CURRENT_ROOT" \
    --payload "$PAYLOAD_DIR" \
    --mask-file "$MASK_FILE" \
    --rollback-dir "$rollback_dir" \
    || fail "slot $slot fixed-path desired-state verification failed"
  unmount_current_slot
  set_ro "$CURRENT_PART"
  run_readonly_fsck "$slot"
  require_ro "$CURRENT_PART"
}

lock_all_emmc() {
  local device failed=0
  for device in "$P1" "$P2" "$P3" "$BOOT0" "$BOOT1"; do
    [[ -b "$device" ]] || continue
    blockdev --setro "$device" || failed=1
  done
  if [[ -b "$EMMC" ]]; then
    blockdev --setro "$EMMC" || failed=1
  fi
  EMMC_PARENT_RW=0
  for device in "$EMMC" "$P1" "$P2" "$P3" "$BOOT0" "$BOOT1"; do
    [[ -b "$device" ]] || continue
    [[ "$(blockdev --getro "$device" 2>/dev/null || true)" == "1" ]] \
      || failed=1
  done
  if [[ -n "$BOOT0" && -b "$BOOT0" ]]; then
    [[ "$(tr -d '[:space:]' \
      < "/sys/class/block/$(basename "$BOOT0")/force_ro")" == "1" ]] \
      || failed=1
  fi
  if [[ -n "$BOOT1" && -b "$BOOT1" ]]; then
    [[ "$(tr -d '[:space:]' \
      < "/sys/class/block/$(basename "$BOOT1")/force_ro")" == "1" ]] \
      || failed=1
  fi
  return "$failed"
}

rollback_one_best_effort() {
  local slot="$1"
  local rollback_dir="$OUT_DIR/slot-$slot/rollback"
  local rc=0 fsck_rc protected force_file other_part

  log "attempting fixed-path rollback for slot $slot"
  slot_values "$slot"
  if [[ "$CURRENT_PART" == "$P1" ]]; then
    other_part="$P2"
  else
    other_part="$P1"
  fi
  if blockdev --setrw "$EMMC" \
    && [[ "$(blockdev --getro "$EMMC" 2>/dev/null || true)" == "0" ]]; then
    EMMC_PARENT_RW=1
  else
    rc=1
  fi
  if [[ "$rc" -eq 0 ]]; then
    for protected in "$P1" "$P2" "$P3" "$BOOT0" "$BOOT1"; do
      blockdev --setro "$protected" || rc=1
      [[ "$(blockdev --getro "$protected" 2>/dev/null || true)" == "1" ]] \
        || rc=1
    done
  fi
  if [[ "$rc" -eq 0 ]]; then
    blockdev --setrw "$CURRENT_PART" || rc=1
    [[ "$(blockdev --getro "$CURRENT_PART" 2>/dev/null || true)" == "0" ]] \
      || rc=1
    [[ "$(blockdev --getro "$other_part" 2>/dev/null || true)" == "1" ]] \
      || rc=1
    [[ "$(blockdev --getro "$P3" 2>/dev/null || true)" == "1" ]] || rc=1
    for protected in "$BOOT0" "$BOOT1"; do
      [[ "$(blockdev --getro "$protected" 2>/dev/null || true)" == "1" ]] \
        || rc=1
      force_file="/sys/class/block/$(basename "$protected")/force_ro"
      [[ -r "$force_file" \
        && "$(tr -d '[:space:]' < "$force_file")" == "1" ]] || rc=1
    done
  fi
  if [[ "$rc" -eq 0 ]]; then
    e2fsck -p "$CURRENT_PART" \
      > "$OUT_DIR/slot-$slot/e2fsck-rollback-preen.txt" 2>&1
    fsck_rc=$?
    [[ "$fsck_rc" -eq 0 || "$fsck_rc" -eq 1 ]] || rc=1
  fi
  if [[ "$rc" -eq 0 ]]; then
    mkdir -p "$CURRENT_ROOT"
    mount -o rw,nosuid,nodev "$CURRENT_PART" "$CURRENT_ROOT" || rc=1
    [[ "$rc" -ne 0 ]] || CURRENT_MOUNTED=1
  fi
  if [[ "$rc" -eq 0 ]]; then
    "$MUTATOR" \
      --operation rollback \
      --mode repair \
      --slot "$slot" \
      --root "$CURRENT_ROOT" \
      --payload "$PAYLOAD_DIR" \
      --mask-file "$MASK_FILE" \
      --rollback-dir "$rollback_dir" \
      > "$OUT_DIR/slot-$slot/rollback-command.txt" 2>&1 || rc=1
  fi
  sync || rc=1
  if [[ "$CURRENT_MOUNTED" -eq 1 ]]; then
    if umount "$CURRENT_ROOT"; then
      CURRENT_MOUNTED=0
    else
      rc=1
    fi
  fi
  blockdev --setro "$CURRENT_PART" || rc=1
  [[ "$(blockdev --getro "$CURRENT_PART" 2>/dev/null || true)" == "1" ]] \
    || rc=1
  if [[ "$rc" -eq 0 ]]; then
    e2fsck -f -n "$CURRENT_PART" \
      > "$OUT_DIR/slot-$slot/e2fsck-rollback-readonly.txt" 2>&1
    fsck_rc=$?
    printf 'exit_code=%s\n' "$fsck_rc" \
      >> "$OUT_DIR/slot-$slot/e2fsck-rollback-readonly.txt"
    [[ "$fsck_rc" -eq 0 ]] || rc=1
  fi
  if [[ "$rc" -eq 0 ]]; then
    log "slot $slot fixed-path rollback verified"
  else
    log "CRITICAL: slot $slot rollback was not verified"
  fi
  return "$rc"
}

rollback_changed_best_effort() {
  local index slot failed=0
  unmount_validation_binds || failed=1
  if [[ "$CURRENT_MOUNTED" -eq 1 ]]; then
    sync
    if umount "$CURRENT_ROOT"; then
      CURRENT_MOUNTED=0
    else
      failed=1
    fi
  fi
  if [[ "$BIND_DEV" -eq 1 || "$BIND_PROC" -eq 1 || "$BIND_RUN" -eq 1 \
    || "$CURRENT_MOUNTED" -eq 1 ]]; then
    log "CRITICAL: active target mounts prevented fixed-path rollback"
    lock_all_emmc || true
    return 1
  fi
  for ((index=${#CHANGED_SLOTS[@]} - 1; index >= 0; index--)); do
    slot="${CHANGED_SLOTS[$index]}"
    rollback_one_best_effort "$slot" || failed=1
    if [[ "$CURRENT_MOUNTED" -eq 1 ]]; then
      log "CRITICAL: stopping rollback because slot $slot remained mounted"
      break
    fi
  done
  lock_all_emmc || failed=1
  return "$failed"
}

write_status_file() {
  local name="$1"
  local status="$2"
  local exit_code="$3"
  local temp="$OUT_DIR/.$name.tmp.$$"
  [[ -d "$OUT_DIR" ]] || return 1
  {
    printf 'stage=pod3-owner-access\n'
    printf 'status=%s\n' "$status"
    printf 'exit_code=%s\n' "$exit_code"
    printf 'mode=%s\n' "${ARM_MODE:-unresolved}"
    printf 'arm_consumed=%s\n' "$ARM_CONSUMED"
    printf 'policy_committed=%s\n' "$POLICY_COMMITTED"
    printf 'cleanup_failed=%s\n' "$CLEANUP_FAILED"
    printf 'stage_partition=%s\n' "${STAGE_PART:-unresolved}"
    printf 'emmc=%s\n' "${EMMC:-unresolved}"
    printf 'run_directory=%s\n' "$OUT_DIR"
  } > "$temp" || return 1
  mv -f "$temp" "$OUT_DIR/$name"
}

write_completion() {
  {
    printf 'schema=pod3-owner-access-complete-v1\n'
    printf 'mode=%s\n' "$ARM_MODE"
    printf 'slot_a=verified\n'
    printf 'slot_b=verified\n'
    printf 'p3_mounted=no\n'
    printf 'p3_write_attempted=no\n'
    printf 'boot_region_write_attempted=no\n'
    printf 'force_ro_cleared=no\n'
    printf 'raw_device_write_attempted=no\n'
    printf 'partition_table_write_attempted=no\n'
    printf 'uboot_environment_write_attempted=no\n'
    printf 'mcu_write_attempted=no\n'
    printf 'factory_reset_masked=yes\n'
    printf 'owner_action_disarmed=yes\n'
  } > "$OUT_DIR/ACCESS_POLICY_COMPLETE" \
    || fail "failed to write access-policy completion marker"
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
  if [[ "$POLICY_COMMITTED" -ne 1 && "${#CHANGED_SLOTS[@]}" -gt 0 ]]; then
    if ! rollback_changed_best_effort; then
      final_rc=1
      cleanup_note="rollback-unverified"
      CLEANUP_FAILED=1
    fi
  else
    unmount_validation_binds || {
      final_rc=1
      cleanup_note="bind-unmount-failed"
    }
    if [[ "$CURRENT_MOUNTED" -eq 1 ]]; then
      sync
      if umount "$CURRENT_ROOT"; then
        CURRENT_MOUNTED=0
      else
        final_rc=1
        cleanup_note="${cleanup_note:+$cleanup_note,}slot-unmount-failed"
      fi
    fi
    if [[ -n "$EMMC" ]]; then
      lock_all_emmc || {
        final_rc=1
        cleanup_note="${cleanup_note:+$cleanup_note,}emmc-relock-failed"
        CLEANUP_FAILED=1
      }
    fi
  fi

  stop_log_capture
  if [[ "$OUT_DIR_CREATED" -eq 1 && "$STAGE_MOUNTED" -eq 1 \
    && -d "$OUT_DIR" ]]; then
    cp "$LOG_DIR/run.log" "$OUT_DIR/run.log" || {
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}log-copy-failed"
    }
    if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 ]]; then
      if write_status_file STATUS_SUCCESS success 0; then
        rm -f "$OUT_DIR/STATUS_IN_PROGRESS" "$OUT_DIR/STATUS_FAILED"
      else
        final_rc=1
        cleanup_note="${cleanup_note:+$cleanup_note,}success-status-failed"
      fi
    else
      rm -f "$OUT_DIR/STATUS_SUCCESS"
      write_status_file STATUS_FAILED \
        "failed${cleanup_note:+:$cleanup_note}" "$final_rc" || {
          cleanup_note="${cleanup_note:+$cleanup_note,}failure-status-failed"
          final_rc=1
        }
      rm -f "$OUT_DIR/STATUS_IN_PROGRESS"
    fi
    sync || {
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}stage-sync-failed"
    }
  fi
  if [[ "$STAGE_MOUNTED" -eq 1 ]]; then
    if umount "$STAGE_MOUNT"; then
      STAGE_MOUNTED=0
    else
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}stage-unmount-failed"
      if [[ "$OUT_DIR_CREATED" -eq 1 && -d "$OUT_DIR" ]]; then
        rm -f "$OUT_DIR/STATUS_SUCCESS"
        write_status_file STATUS_FAILED \
          "failed${cleanup_note:+:$cleanup_note}" "$final_rc" || true
        sync || true
      fi
      if umount "$STAGE_MOUNT"; then
        STAGE_MOUNTED=0
      fi
    fi
  fi

  if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 ]]; then
    printf '%s\n' \
      "[pod3-owner-access] both slots verified and relocked; requesting poweroff" >&3
  else
    printf '%s\n' \
      "[pod3-owner-access] FAILED; requesting poweroff; inspect returned p4 evidence before any normal boot" >&4
  fi
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --no-block poweroff >&3 2>&4 || {
      printf '%s\n' \
        "[pod3-owner-access] WARNING: poweroff request failed; power may remain on" >&4
    }
  fi
  exit "$final_rc"
}

trap finish EXIT

main() {
  local stamp nonce

  [[ "$#" -eq 0 ]] || fail "fixed owner-access runtime accepts no arguments"
  [[ "$(id -u)" -eq 0 ]] || fail "owner-access runtime must run as root"
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  if [[ -r /proc/sys/kernel/random/uuid ]]; then
    IFS=- read -r nonce _ < /proc/sys/kernel/random/uuid || nonce="pid$$"
  else
    nonce="pid$$"
  fi
  [[ -n "$nonce" ]] || nonce="pid$$"

  log "starting one-shot A/B owner-access convergence"
  parse_arm
  validate_recovery_isolation
  mount_stage
  OUT_DIR="$STAGE_MOUNT/$OUTPUT_PARENT/$stamp-$nonce"
  mkdir -m 700 "$OUT_DIR" || fail "failed to create unique output directory"
  OUT_DIR_CREATED=1
  write_status_file STATUS_IN_PROGRESS in_progress 0 \
    || fail "failed to create in-progress status"
  check_stage_capacity
  consume_arm
  write_status_file STATUS_IN_PROGRESS in_progress:arm-consumed 0 \
    || fail "failed to update in-progress status"

  find_and_lock_emmc
  record_ro_state "$OUT_DIR/emmc-kernel-readonly-before.txt"
  capture_inventory before
  verify_backup_gate
  write_status_file STATUS_IN_PROGRESS in_progress:prerequisites-verified 0 \
    || fail "failed to update prerequisite status"

  log "capturing both fixed-path rollback sets before any eMMC write"
  snapshot_slot A
  snapshot_slot B
  assert_unmounted "$EMMC"
  record_ro_state "$OUT_DIR/emmc-kernel-readonly-before-write.txt"

  log "opening bounded eMMC parent write window"
  set_parent_writable
  process_slot A
  process_slot B
  POLICY_COMMITTED=1

  log "both slots internally and target-tool validated; relocking eMMC"
  lock_all_emmc || fail "final eMMC relock verification failed"
  assert_unmounted "$EMMC"
  record_ro_state "$OUT_DIR/emmc-kernel-readonly-after.txt"
  [[ "$(grep -c 'read_only=1' \
    "$OUT_DIR/emmc-kernel-readonly-after.txt")" -eq 6 ]] \
    || fail "final read-only evidence count mismatch"
  [[ "$(grep -c 'force_ro=1' \
    "$OUT_DIR/emmc-kernel-readonly-after.txt")" -eq 2 ]] \
    || fail "final force_ro evidence count mismatch"
  capture_inventory after
  write_completion
  RUN_COMPLETE=1
}

main "$@"
