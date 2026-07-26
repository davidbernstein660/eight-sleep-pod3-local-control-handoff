#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/prepare_recovery_sd_first_root.sh \
    --target /dev/sdX \
    --mount-a /mnt/podA \
    --cage-mount /mnt/podCage \
    --backup-mount /mnt/podStage \
    --sentinel-token TOKEN

  sudo scripts/prepare_recovery_sd_first_root.sh ... \
    --owner-key-file /path/to/id_ed25519.pub \
    --serial-tty ttymxc3 \
    --serial-autologin-user root \
    --execute --i-understand-this-writes-to-clone

  Review-only dry-run before sentinel exists:
  sudo scripts/prepare_recovery_sd_first_root.sh ... --review-allow-missing-sentinel

  Refresh only the backup payload and recovery cage-mount policy on an
  already-prepared clone:
  sudo scripts/prepare_recovery_sd_first_root.sh ... \
    --refresh-prepared-backup

  sudo scripts/prepare_recovery_sd_first_root.sh ... \
    --refresh-prepared-backup \
    --execute --i-understand-this-writes-to-clone

Purpose:
  Prepare the cloned Eight Sleep recovery SD for a non-destructive first-root
  boot. The modified SD should boot the recovery Linux environment without
  running factory reset, then run a read-only eMMC backup to an exact,
  explicitly marked fourth partition on the recovery clone before the
  operator makes any eMMC edits.

Default is dry-run. This host-side script writes only to the cloned SD
partition A when --execute is used. It never writes to eMMC.

Required safety model:
  1. mark_clone_sentinel.sh has already written a CLONE_TOKEN_* file.
  2. The original SD is physically absent.
  3. Exactly one A/B/cage triad is attached.
  4. The clone has the reviewed fixed-identity fourth ext4 partition prepared
     by prepare_oncard_backup_partition.sh.

Options:
  --target DEV                         Whole disk target, e.g. /dev/sdb
  --mount-a DIR                        Mounted SD partition A, e.g. /mnt/podA
  --cage-mount DIR                     Mounted cage partition, e.g. /mnt/podCage
  --backup-mount DIR                   Mounted clone partition 4, e.g. /mnt/podStage
  --sentinel-token TOKEN               Existing CLONE_TOKEN_TOKEN in cage
  --owner-key-file FILE                Optional owner SSH public key to append
  --serial-tty TTY                     Recovery serial console TTY (default: ttymxc3)
  --serial-autologin-user USER         Recovery serial autologin user (default: root)
  --no-serial-autologin                Do not install recovery serial autologin
  --execute                            Actually modify cloned SD partition A
  --i-understand-this-writes-to-clone  Required with --execute
  --review-allow-missing-sentinel      Dry-run only; continue validation before sentinel exists
  --refresh-prepared-backup            On an already-prepared clone, update the
                                       recovery backup script/unit and replace
                                       only the /dev/mmcblk2p3 /cage fstab
                                       entry with noauto,ro,noload
  -h, --help                           Show help.
USAGE
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

log() {
  echo "[prepare-recovery-sd] $*"
}

TARGET=""
MOUNT_A="/mnt/podA"
CAGE_MOUNT="/mnt/podCage"
BACKUP_MOUNT="/mnt/podStage"
SENTINEL_TOKEN=""
OWNER_KEY_FILE=""
BACKUP_LABEL="POD3STAGE"
BACKUP_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"
BACKUP_PARTUUID="51a45943-04"
BACKUP_MARKER="POD3_ONCARD_STAGE_TARGET_OK"
BACKUP_PARTITION_START_SECTORS="26505216"
BACKUP_PARTITION_SECTORS="98230272"
BACKUP_PARTITION_BYTES="50293899264"
CLONE_DISK_BYTES="63864569856"
SERIAL_TTY="ttymxc3"
SERIAL_AUTOLOGIN_USER="root"
ENABLE_SERIAL_AUTOLOGIN=1
EXECUTE=0
ACK=0
REVIEW_ALLOW_MISSING_SENTINEL=0
REFRESH_PREPARED_BACKUP=0
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
REMOUNT_A_BACK_TO_RO=0
CAGE_FSTAB_STATE=""
KNOWN_PREPARED_RECOVERY_SCRIPT_SHA256="7127483546129d15ae875abf5c14f5683bd7f6672e2e8efc3298ca46827c043b"
KNOWN_PREPARED_RECOVERY_UNIT_SHA256="330e7448eb42f74f3c678409b120af9cbb2ec9ac785897f4113dfeb76c29bb2f"
KNOWN_EXTERNAL_REFRESHED_RECOVERY_SCRIPT_SHA256="1a240973fd8ab19ce4edd6f6e96fb0059ea9bd8b8d51640634379389edb77d63"
KNOWN_EXTERNAL_REFRESHED_RECOVERY_UNIT_SHA256="0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969"

cleanup() {
  if [[ "${REMOUNT_A_BACK_TO_RO:-0}" -eq 1 ]]; then
    mount -o remount,ro "$MOUNT_A" 2>/dev/null || true
  fi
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
    --backup-mount)
      BACKUP_MOUNT="${2:-}"
      shift 2
      ;;
    --sentinel-token)
      SENTINEL_TOKEN="${2:-}"
      shift 2
      ;;
    --owner-key-file)
      OWNER_KEY_FILE="${2:-}"
      shift 2
      ;;
    --serial-tty)
      SERIAL_TTY="${2:-}"
      shift 2
      ;;
    --serial-autologin-user)
      SERIAL_AUTOLOGIN_USER="${2:-}"
      shift 2
      ;;
    --no-serial-autologin)
      ENABLE_SERIAL_AUTOLOGIN=0
      shift
      ;;
    --backup-label)
      die "--backup-label is retired; the reviewed on-card target identity is fixed as $BACKUP_LABEL"
      ;;
    --execute)
      EXECUTE=1
      shift
      ;;
    --i-understand-this-writes-to-clone)
      ACK=1
      shift
      ;;
    --review-allow-missing-sentinel)
      REVIEW_ALLOW_MISSING_SENTINEL=1
      shift
      ;;
    --refresh-prepared-backup)
      REFRESH_PREPARED_BACKUP=1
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

[[ $EUID -eq 0 ]] || die "run as root so block-device and remount checks are authoritative"
[[ -n "$TARGET" ]] || die "--target is required"
[[ -n "$SENTINEL_TOKEN" ]] || die "--sentinel-token is required"
[[ "$SENTINEL_TOKEN" =~ ^[A-Za-z0-9._-]+$ ]] || die "sentinel token contains unsafe characters"
[[ "$SERIAL_TTY" =~ ^[A-Za-z0-9_.-]+$ ]] || die "serial tty contains unsafe characters"
[[ "$SERIAL_AUTOLOGIN_USER" =~ ^[A-Za-z_][A-Za-z0-9_-]*[$]?$ ]] || die "serial autologin user contains unsafe characters"
[[ -d "$MOUNT_A" ]] || die "partition A mount directory does not exist: $MOUNT_A"
[[ -d "$CAGE_MOUNT" ]] || die "cage mount directory does not exist: $CAGE_MOUNT"
[[ -d "$BACKUP_MOUNT" ]] || die "backup partition mount directory does not exist: $BACKUP_MOUNT"

if [[ -n "$OWNER_KEY_FILE" ]]; then
  [[ -f "$OWNER_KEY_FILE" ]] || die "owner key file not found: $OWNER_KEY_FILE"
  grep -Eq '^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(256|384|521)) ' "$OWNER_KEY_FILE" \
    || die "owner key file does not look like an OpenSSH public key"
fi

TARGET="$(readlink -f "$TARGET")"
[[ -b "$TARGET" ]] || die "target is not a block device: $TARGET"
[[ "$(lsblk -ndo TYPE "$TARGET")" == "disk" ]] || die "target must be a whole disk, not a partition: $TARGET"

if [[ $EXECUTE -eq 1 && $ACK -ne 1 ]]; then
  die "--execute requires --i-understand-this-writes-to-clone"
fi
if [[ $EXECUTE -eq 1 && $REVIEW_ALLOW_MISSING_SENTINEL -eq 1 ]]; then
  die "--review-allow-missing-sentinel is only valid for dry-run review"
fi
if [[ $REFRESH_PREPARED_BACKUP -eq 1 && $REVIEW_ALLOW_MISSING_SENTINEL -eq 1 ]]; then
  die "--refresh-prepared-backup requires the real clone sentinel"
fi
if [[ $REFRESH_PREPARED_BACKUP -eq 1 && -n "$OWNER_KEY_FILE" ]]; then
  die "--owner-key-file is not permitted with --refresh-prepared-backup"
fi

part_path() {
  local disk="$1"
  local num="$2"
  if [[ "$disk" =~ [0-9]$ ]]; then
    printf '%sp%s' "$disk" "$num"
  else
    printf '%s%s' "$disk" "$num"
  fi
}

label_of() {
  blkid -s LABEL -o value "$1" 2>/dev/null || true
}

uuid_of() {
  blkid -s UUID -o value "$1" 2>/dev/null || true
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
  local part_name number_file number

  part_name="$(basename "$(readlink -f "$part")")"
  number_file="/sys/class/block/$part_name/partition"
  [[ -r "$number_file" ]] || die "partition-number metadata is missing for $part"
  number="$(tr -d '[:space:]' < "$number_file")"
  [[ "$number" =~ ^[0-9]+$ ]] || die "invalid partition number for $part: $number"
  printf '%s\n' "$number"
}

partition_sysfs_value() {
  local part="$1"
  local field="$2"
  local part_name value_file value

  part_name="$(basename "$(readlink -f "$part")")"
  value_file="/sys/class/block/$part_name/$field"
  [[ -r "$value_file" ]] || die "sysfs $field metadata is missing for $part"
  value="$(tr -d '[:space:]' < "$value_file")"
  [[ "$value" =~ ^[0-9]+$ ]] || die "invalid sysfs $field value for $part: $value"
  printf '%s\n' "$value"
}

count_label() {
  local label="$1"
  blkid -t "LABEL=$label" -o device 2>/dev/null | wc -l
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

validate_target_and_mounts() {
  local p1 p2 p3 source_a source_cage options_a options_cage triads
  p1="$(part_path "$TARGET" 1)"
  p2="$(part_path "$TARGET" 2)"
  p3="$(part_path "$TARGET" 3)"
  [[ -b "$p1" && -b "$p2" && -b "$p3" ]] || die "target does not have partitions 1, 2, and 3"
  [[ "$(label_of "$p1")" == "A" ]] || die "$p1 is not label A"
  [[ "$(label_of "$p2")" == "B" ]] || die "$p2 is not label B"
  [[ "$(label_of "$p3")" == "cage" ]] || die "$p3 is not label cage"

  triads="$(triad_count)"
  [[ "$triads" == "1" ]] || die "expected exactly one A/B/cage triad attached, found $triads"
  [[ "$(count_label A)" == "1" ]] || die "expected exactly one partition labeled A"
  [[ "$(count_label B)" == "1" ]] || die "expected exactly one partition labeled B"
  [[ "$(count_label cage)" == "1" ]] || die "expected exactly one partition labeled cage"

  source_a="$(findmnt -n -o SOURCE --target "$MOUNT_A" 2>/dev/null || true)"
  source_cage="$(findmnt -n -o SOURCE --target "$CAGE_MOUNT" 2>/dev/null || true)"
  [[ -n "$source_a" ]] || die "$MOUNT_A is not a mountpoint"
  [[ -n "$source_cage" ]] || die "$CAGE_MOUNT is not a mountpoint"
  source_a="$(readlink -f "$source_a")"
  source_cage="$(readlink -f "$source_cage")"
  [[ "$source_a" == "$p1" ]] || die "$MOUNT_A is mounted from $source_a, expected $p1"
  [[ "$source_cage" == "$p3" ]] || die "$CAGE_MOUNT is mounted from $source_cage, expected $p3"
  options_a="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  options_cage="$(findmnt -n -o OPTIONS --target "$CAGE_MOUNT")"
  [[ ",$options_a," == *,ro,* ]] || die "partition A must be mounted read-only before validation"
  [[ ",$options_cage," == *,ro,* ]] || die "cage must be mounted read-only before validation"
}

validate_oncard_backup_partition() {
  local p4 parent part_number source options
  local fstype partuuid
  local backup_parts=()

  [[ "$(blockdev --getsize64 "$TARGET")" == "$CLONE_DISK_BYTES" ]] \
    || die "clone disk size is not the reviewed exact value $CLONE_DISK_BYTES"

  mapfile -t backup_parts < <(
    blkid -t "UUID=$BACKUP_UUID" -o device 2>/dev/null || true
  )
  [[ "${#backup_parts[@]}" -eq 1 ]] \
    || die "expected exactly one partition with backup UUID $BACKUP_UUID, found ${#backup_parts[@]}"
  p4="$(readlink -f "${backup_parts[0]}")"
  [[ -b "$p4" ]] || die "fixed-UUID backup target is not a block partition: $p4"
  parent="$(partition_parent_disk "$p4")"
  part_number="$(partition_number_of "$p4")"
  [[ "$parent" == "$TARGET" ]] \
    || die "backup partition parent is $parent, expected $TARGET"
  [[ "$part_number" == "4" ]] \
    || die "backup target must be partition 4, got partition $part_number"
  [[ "$(partition_sysfs_value "$p4" start)" == "$BACKUP_PARTITION_START_SECTORS" ]] \
    || die "backup partition start sector is not $BACKUP_PARTITION_START_SECTORS"
  [[ "$(partition_sysfs_value "$p4" size)" == "$BACKUP_PARTITION_SECTORS" ]] \
    || die "backup partition sector count is not $BACKUP_PARTITION_SECTORS"
  [[ "$(blockdev --getsize64 "$p4")" == "$BACKUP_PARTITION_BYTES" ]] \
    || die "backup partition size is not the reviewed exact value $BACKUP_PARTITION_BYTES"
  [[ "$(label_of "$p4")" == "$BACKUP_LABEL" ]] \
    || die "backup partition label is not $BACKUP_LABEL"
  [[ "$(uuid_of "$p4")" == "$BACKUP_UUID" ]] \
    || die "backup partition UUID is not the reviewed fixed UUID $BACKUP_UUID"
  fstype="$(blkid -s TYPE -o value "$p4" 2>/dev/null || true)"
  [[ "$fstype" == "ext4" ]] || die "backup partition filesystem is not ext4"
  partuuid="$(blkid -s PARTUUID -o value "$p4" 2>/dev/null || true)"
  [[ "$partuuid" == "$BACKUP_PARTUUID" ]] \
    || die "backup partition PARTUUID is $partuuid, expected $BACKUP_PARTUUID"

  source="$(findmnt -n -o SOURCE --target "$BACKUP_MOUNT" 2>/dev/null || true)"
  [[ -n "$source" ]] || die "$BACKUP_MOUNT is not a mountpoint"
  source="$(readlink -f "$source")"
  [[ "$source" == "$p4" ]] \
    || die "$BACKUP_MOUNT is mounted from $source, expected $p4"
  options="$(findmnt -n -o OPTIONS --target "$BACKUP_MOUNT")"
  [[ ",$options," == *,ro,* ]] \
    || die "backup partition must be mounted read-only for offline validation"
  [[ -f "$BACKUP_MOUNT/$BACKUP_MARKER" ]] \
    || die "fixed backup marker is missing: $BACKUP_MOUNT/$BACKUP_MARKER"
}

validate_sentinel() {
  local sentinel="$CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
  local p1 p2 p3
  local recorded_token recorded_size recorded_uuid1 recorded_uuid2 recorded_uuid3
  local recorded_purpose
  if [[ -f "$sentinel" ]]; then
    p1="$(part_path "$TARGET" 1)"
    p2="$(part_path "$TARGET" 2)"
    p3="$(part_path "$TARGET" 3)"
    recorded_token="$(sed -n 's/^token=//p' "$sentinel")"
    recorded_size="$(sed -n 's/^target_size_bytes=//p' "$sentinel")"
    recorded_uuid1="$(sed -n 's/^part1_uuid=//p' "$sentinel")"
    recorded_uuid2="$(sed -n 's/^part2_uuid=//p' "$sentinel")"
    recorded_uuid3="$(sed -n 's/^part3_uuid=//p' "$sentinel")"
    recorded_purpose="$(sed -n 's/^purpose=//p' "$sentinel")"

    [[ "$recorded_token" == "$SENTINEL_TOKEN" ]] \
      || die "clone sentinel token content does not match its expected token"
    [[ "$recorded_size" == "$(blockdev --getsize64 "$TARGET")" ]] \
      || die "clone sentinel size does not match the attached target"
    [[ "$recorded_uuid1" == "$(uuid_of "$p1")" ]] \
      || die "clone sentinel partition-1 UUID does not match the attached target"
    [[ "$recorded_uuid2" == "$(uuid_of "$p2")" ]] \
      || die "clone sentinel partition-2 UUID does not match the attached target"
    [[ "$recorded_uuid3" == "$(uuid_of "$p3")" ]] \
      || die "clone sentinel partition-3 UUID does not match the attached target"
    [[ "$recorded_purpose" == "identify-byte-identical-working-clone" ]] \
      || die "clone sentinel purpose is missing or unexpected"
    return 0
  elif [[ $EXECUTE -eq 0 && $REVIEW_ALLOW_MISSING_SENTINEL -eq 1 ]]; then
    log "WARNING: missing clone sentinel allowed for dry-run review only: $sentinel"
    return 0
  fi
  die "missing required clone sentinel: $sentinel"
}

validate_recovery_cage_fstab() {
  local fstab="$MOUNT_A/etc/fstab"
  local device mountpoint fstype options dump_pass fsck_pass extra
  local count=0

  [[ -f "$fstab" ]] || die "recovery fstab is missing: $fstab"
  CAGE_FSTAB_STATE=""

  while read -r device mountpoint fstype options dump_pass fsck_pass extra; do
    [[ "$device" == "/dev/mmcblk2p3" ]] || continue
    count=$((count + 1))
    [[ "$mountpoint" == "/cage" && "$fstype" == "ext4" && -z "${extra:-}" ]] \
      || die "unexpected /dev/mmcblk2p3 fstab entry shape"

    case "$options:$dump_pass:$fsck_pass" in
      nofail,noatime,discard:0:2)
        CAGE_FSTAB_STATE="stock-auto-rw-fsck"
        ;;
      noauto,ro,noload:0:0)
        CAGE_FSTAB_STATE="backup-safe-noauto-ro-noload"
        ;;
      *)
        die "unexpected /dev/mmcblk2p3 fstab policy: $options $dump_pass $fsck_pass"
        ;;
    esac
  done < "$fstab"

  [[ "$count" -eq 1 ]] \
    || die "expected exactly one /dev/mmcblk2p3 /cage fstab entry, found $count"
}

validate_factory_reset_chain() {
  local wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/factory-reset.service"
  local unit="$MOUNT_A/lib/systemd/system/factory-reset.service"
  local script="$MOUNT_A/opt/eight/bin/factory-reset.sh"
  local caller allowed_script allowed_installer unexpected=()

  [[ -L "$wants" ]] || die "expected enabled factory-reset symlink not found: $wants"
  [[ -f "$unit" ]] || die "factory-reset unit missing: $unit"
  [[ -f "$script" ]] || die "factory-reset script missing: $script"
  grep -q 'ExecStart=/opt/eight/bin/factory-reset.sh' "$unit" || die "factory-reset unit does not match expected ExecStart"
  grep -q 'install_yocto.sh -u' "$script" || die "factory-reset script does not call expected install_yocto.sh -u"

  allowed_script="$script"
  allowed_installer="$MOUNT_A/usr/bin/install_yocto.sh"
  while IFS= read -r caller; do
    [[ "$caller" == "$allowed_script" ]] && continue
    [[ "$caller" == "$allowed_installer" ]] && continue
    unexpected+=("$caller")
  done < <(grep -RIl 'install_yocto.sh' "$MOUNT_A/etc" "$MOUNT_A/opt" "$MOUNT_A/lib/systemd" "$MOUNT_A/usr/bin" 2>/dev/null || true)

  if [[ "${#unexpected[@]}" -gt 0 ]]; then
    log "WARNING: additional textual install_yocto.sh references found; review before execute:"
    printf '  %s\n' "${unexpected[@]}"
  fi
}

validate_prepared_recovery_state() {
  local factory_wants factory_mask disable_mask recovery_script unit wants_link
  local serial_wants serial_dropin
  local installed_script_hash installed_unit_hash current_script_hash current_unit_hash

  factory_wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/factory-reset.service"
  factory_mask="$MOUNT_A/etc/systemd/system/factory-reset.service"
  disable_mask="$MOUNT_A/etc/systemd/system/disable-serialgetty.service"
  recovery_script="$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh"
  unit="$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service"
  wants_link="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service"
  serial_wants="$MOUNT_A/etc/systemd/system/getty.target.wants/serial-getty@${SERIAL_TTY}.service"
  serial_dropin="$MOUNT_A/etc/systemd/system/serial-getty@${SERIAL_TTY}.service.d/override.conf"

  [[ ! -e "$factory_wants" && ! -L "$factory_wants" ]] \
    || die "factory-reset wants link unexpectedly exists on prepared clone: $factory_wants"
  [[ -L "$factory_mask" && "$(readlink "$factory_mask")" == "/dev/null" ]] \
    || die "factory-reset.service is not masked to /dev/null"
  [[ -L "$disable_mask" && "$(readlink "$disable_mask")" == "/dev/null" ]] \
    || die "disable-serialgetty.service is not masked to /dev/null"
  [[ -f "$recovery_script" ]] || die "installed recovery backup script is missing"
  [[ -f "$unit" ]] || die "installed recovery backup unit is missing"
  [[ -L "$wants_link" && "$(readlink "$wants_link")" == "../pod3-recovery-backup.service" ]] \
    || die "recovery backup unit is not enabled with the expected symlink"
  [[ -L "$serial_wants" ]] || die "recovery serial getty enablement is missing"
  [[ -f "$serial_dropin" ]] || die "recovery serial autologin drop-in is missing"
  bash -n "$recovery_script" || die "installed recovery backup script fails bash syntax validation"
  grep -qx 'ExecStart=/opt/eight-local/bin/pod3-recovery-backup.sh' "$unit" \
    || die "installed recovery backup unit has an unexpected ExecStart"

  installed_script_hash="$(sha256sum "$recovery_script" | awk '{print $1}')"
  installed_unit_hash="$(sha256sum "$unit" | awk '{print $1}')"
  current_script_hash="$(
    recovery_backup_script_template | sha256sum | awk '{print $1}'
  )"
  current_unit_hash="$(recovery_backup_unit_template | sha256sum | awk '{print $1}')"

  [[ "$installed_script_hash" == "$KNOWN_PREPARED_RECOVERY_SCRIPT_SHA256" \
    || "$installed_script_hash" == "$KNOWN_EXTERNAL_REFRESHED_RECOVERY_SCRIPT_SHA256" \
    || "$installed_script_hash" == "$current_script_hash" ]] \
    || die "installed recovery backup script hash is not a recognized prepared/external-refreshed/current payload"
  [[ "$installed_unit_hash" == "$KNOWN_PREPARED_RECOVERY_UNIT_SHA256" \
    || "$installed_unit_hash" == "$KNOWN_EXTERNAL_REFRESHED_RECOVERY_UNIT_SHA256" \
    || "$installed_unit_hash" == "$current_unit_hash" ]] \
    || die "installed recovery backup unit hash is not a recognized prepared/external-refreshed/current unit"
}

validate_recovery_serial_access() {
  local passwd_file securetty_file

  if [[ $ENABLE_SERIAL_AUTOLOGIN -eq 0 ]]; then
    log "WARNING: recovery serial autologin is disabled; prove another post-backup access path before booting this SD"
    return 0
  fi

  passwd_file="$MOUNT_A/etc/passwd"
  securetty_file="$MOUNT_A/etc/securetty"
  [[ -f "$MOUNT_A/lib/systemd/system/serial-getty@.service" ]] || die "serial-getty template missing"
  [[ -f "$MOUNT_A/sbin/agetty" ]] || die "agetty missing"
  grep -aq -- '--autologin' "$MOUNT_A/sbin/agetty" || die "agetty does not appear to support --autologin"
  awk -F: -v user="$SERIAL_AUTOLOGIN_USER" '$1 == user { found=1 } END { exit !found }' "$passwd_file" \
    || die "serial autologin user not found in passwd: $SERIAL_AUTOLOGIN_USER"
  if [[ "$SERIAL_AUTOLOGIN_USER" == "root" ]]; then
    [[ -f "$securetty_file" ]] || die "root serial autologin requested but securetty is missing"
    grep -qx "$SERIAL_TTY" "$securetty_file" || die "root serial autologin requested but $SERIAL_TTY is not listed in securetty"
  fi
}

recovery_backup_script_template() {
  cat <<'RECOVERY_SCRIPT'
#!/usr/bin/env bash
set -Eeuo pipefail

BACKUP_LABEL="POD3STAGE"
BACKUP_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"
BACKUP_PARTUUID="51a45943-04"
BACKUP_MARKER="POD3_ONCARD_STAGE_TARGET_OK"
BACKUP_PARTITION_NUMBER="4"
BACKUP_PARTITION_START_SECTORS="26505216"
BACKUP_PARTITION_SECTORS="98230272"
BACKUP_PARTITION_BYTES="50293899264"
RECOVERY_DISK_BYTES="63864569856"
BACKUP_SUBDIR="eight-pod3-backup"
LOG_DIR="/run/pod3-recovery-backup"
MOUNT_DIR="/mnt/pod3-backup"
CAGE_MOUNT_DIR="/run/pod3-emmc-cage"
CAPACITY_RESERVE_BYTES=536870912

OUT_DIR=""
OUT_DIR_CREATED=0
BACKUP_PART=""
BACKUP_DISK=""
EMMC=""
CAGE_PART=""
BACKUP_MOUNTED=0
CAGE_MOUNTED=0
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
  echo "[pod3-recovery-backup] $(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >&2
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
    printf 'status=%s\n' "$status"
    printf 'timestamp_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'exit_code=%s\n' "$exit_code"
    printf 'backup_partition=%s\n' "${BACKUP_PART:-unknown}"
    printf 'backup_disk=%s\n' "${BACKUP_DISK:-unknown}"
    printf 'emmc=%s\n' "${EMMC:-unresolved}"
    printf 'cage_partition=%s\n' "${CAGE_PART:-unresolved}"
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

  if [[ "$CAGE_MOUNTED" -eq 1 ]]; then
    if umount "$CAGE_MOUNT_DIR"; then
      CAGE_MOUNTED=0
    else
      log "ERROR: failed to unmount read-only eMMC cage mount"
      final_rc=1
      cleanup_note="cage-unmount-failed"
    fi
  fi

  if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 ]]; then
    log "backup payload and hashes complete"
  else
    log "backup did not complete cleanly; exit code: $final_rc"
  fi

  stop_log_capture

  if [[ "$OUT_DIR_CREATED" -eq 1 && -n "$OUT_DIR" && -d "$OUT_DIR" \
    && "$BACKUP_MOUNTED" -eq 1 ]]; then
    if ! cp "$LOG_DIR/run.log" "$OUT_DIR/run.log"; then
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}log-copy-failed"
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

    sync

    if ! umount "$MOUNT_DIR"; then
      final_rc=1
      cleanup_note="${cleanup_note:+$cleanup_note,}backup-unmount-failed"
      if mountpoint -q "$MOUNT_DIR"; then
        rm -f "$OUT_DIR/STATUS_SUCCESS"
        write_status_file "STATUS_FAILED" \
          "failed:$cleanup_note" "$final_rc" || true
        sync
      fi
    else
      BACKUP_MOUNTED=0
    fi
  elif [[ "$BACKUP_MOUNTED" -eq 1 ]]; then
    sync
    if umount "$MOUNT_DIR"; then
      BACKUP_MOUNTED=0
    else
      final_rc=1
    fi
  fi

  if [[ "$RUN_COMPLETE" -eq 1 && "$final_rc" -eq 0 && "$BACKUP_MOUNTED" -eq 0 ]]; then
    printf '%s\n' \
      "[pod3-recovery-backup] backup succeeded and on-card staging is unmounted; requesting clean poweroff" >&3
  elif [[ "$final_rc" -ne 0 ]]; then
    printf '%s\n' \
      "[pod3-recovery-backup] FAILED; requesting clean poweroff, then inspect STATUS_FAILED and run.log" >&4
  fi

  if command -v systemctl >/dev/null 2>&1; then
    systemctl --no-block poweroff >&3 2>&4 || {
      printf '%s\n' \
        "[pod3-recovery-backup] WARNING: clean poweroff request failed; power remains on" >&4
    }
  else
    printf '%s\n' \
      "[pod3-recovery-backup] WARNING: systemctl unavailable; power remains on" >&4
  fi

  exit "$final_rc"
}

trap finish EXIT

part_path() {
  local disk="$1"
  local num="$2"
  case "$disk" in
    *[0-9]) printf '%sp%s' "$disk" "$num" ;;
    *) printf '%s%s' "$disk" "$num" ;;
  esac
}

label_of() {
  blkid -s LABEL -o value "$1" 2>/dev/null || true
}

disk_from_part() {
  local part="$1"
  local pkname
  local parents=()

  mapfile -t parents < <(
    lsblk -no PKNAME "$part" 2>/dev/null | awk 'NF { print $1 }'
  )
  [[ "${#parents[@]}" -eq 1 ]] \
    || fail "expected exactly one parent disk for $part, found ${#parents[@]}"
  pkname="${parents[0]}"
  [[ -b "/dev/$pkname" ]] \
    || fail "resolved parent is not a block device for $part: /dev/$pkname"
  readlink -f "/dev/$pkname"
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
  [[ -b "$(part_path "$disk" 1)" && -b "$(part_path "$disk" 2)" && -b "$(part_path "$disk" 3)" ]] || return 1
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

dump_inventory() {
  lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,RO,MOUNTPOINTS > "$LOG_DIR/lsblk.txt" 2>&1 || true
  blkid > "$LOG_DIR/blkid.txt" 2>&1 || true
  findmnt > "$LOG_DIR/findmnt.txt" 2>&1 || true
  mount > "$LOG_DIR/mount.txt" 2>&1 || true
  if command -v fw_printenv >/dev/null 2>&1; then
    fw_printenv > "$LOG_DIR/fw_printenv.txt" 2>&1 || true
  fi
}

find_emmc_candidate() {
  local root_source root_disk root_part_number sysdisk disk unexpected_p4
  local candidates=()
  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  [[ -n "$root_source" ]] || fail "could not determine recovery root source"
  root_source="$(readlink -f "$root_source" 2>/dev/null || printf '%s' "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  [[ -b "$root_disk" ]] || fail "could not determine recovery root disk from source: $root_source"
  root_part_number="$(partition_number_of "$root_source")"
  [[ "$root_part_number" == "1" ]] \
    || fail "recovery root must be partition 1, got partition $root_part_number"
  log "current root source: $root_source"
  log "current root disk: $root_disk"

  for sysdisk in /sys/block/mmcblk* /sys/block/sd*; do
    [[ -e "$sysdisk" ]] || continue
    disk="/dev/$(basename "$sysdisk")"
    [[ -b "$disk" ]] || continue
    [[ "$disk" == "$root_disk" ]] && continue
    if ! is_nonremovable_mmc "$disk"; then
      log "skipping non-eMMC-like disk: $disk"
      continue
    fi
    if is_triad_disk "$disk"; then
      if unexpected_p4="$(partition_on_disk_by_number "$disk" 4)"; then
        fail "eMMC candidate unexpectedly has partition 4: $unexpected_p4"
      fi
      candidates+=("$disk")
    fi
  done

  [[ "${#candidates[@]}" -eq 1 ]] || fail "expected exactly one non-root A/B/cage disk candidate, found ${#candidates[@]}: ${candidates[*]:-none}"
  EMMC="${candidates[0]}"
}

mount_backup_target() {
  local root_source root_disk root_part_number expected_backup_part
  local backup_part_number backup_bytes disk_bytes backup_uuid backup_partuuid
  local mounted_source mounted_target fstype options
  local backup_parts=()
  mapfile -t backup_parts < <(blkid -t "UUID=$BACKUP_UUID" -o device 2>/dev/null || true)
  [[ "${#backup_parts[@]}" -eq 1 ]] \
    || fail "expected exactly one partition with fixed backup UUID $BACKUP_UUID, found ${#backup_parts[@]}"
  BACKUP_PART="${backup_parts[0]}"
  BACKUP_PART="$(readlink -f "$BACKUP_PART")"
  BACKUP_DISK="$(disk_from_part "$BACKUP_PART")"
  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  [[ -n "$root_source" ]] || fail "could not determine recovery root source"
  root_source="$(readlink -f "$root_source" 2>/dev/null || printf '%s' "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  root_part_number="$(partition_number_of "$root_source")"
  backup_part_number="$(partition_number_of "$BACKUP_PART")"

  [[ "$root_part_number" == "1" ]] \
    || fail "recovery root must be partition 1, got partition $root_part_number"
  [[ "$BACKUP_DISK" == "$root_disk" ]] \
    || fail "backup partition is not on the recovery root disk"
  [[ "$backup_part_number" == "$BACKUP_PARTITION_NUMBER" ]] \
    || fail "backup target must be partition $BACKUP_PARTITION_NUMBER, got partition $backup_part_number"
  [[ "$(partition_sysfs_value "$BACKUP_PART" start)" == "$BACKUP_PARTITION_START_SECTORS" ]] \
    || fail "backup partition start sector is not $BACKUP_PARTITION_START_SECTORS"
  [[ "$(partition_sysfs_value "$BACKUP_PART" size)" == "$BACKUP_PARTITION_SECTORS" ]] \
    || fail "backup partition sector count is not $BACKUP_PARTITION_SECTORS"
  expected_backup_part="$(partition_on_disk_by_number "$root_disk" "$BACKUP_PARTITION_NUMBER")" \
    || fail "recovery root disk has no partition $BACKUP_PARTITION_NUMBER"
  [[ "$expected_backup_part" == "$BACKUP_PART" ]] \
    || fail "fixed-UUID target $BACKUP_PART is not the root disk's partition $BACKUP_PARTITION_NUMBER"
  is_triad_disk "$root_disk" \
    || fail "recovery root disk does not have the expected A/B/cage partition triad"

  disk_bytes="$(blockdev --getsize64 "$root_disk" 2>/dev/null || true)"
  backup_bytes="$(blockdev --getsize64 "$BACKUP_PART" 2>/dev/null || true)"
  [[ "$disk_bytes" == "$RECOVERY_DISK_BYTES" ]] \
    || fail "recovery root disk size is $disk_bytes, expected $RECOVERY_DISK_BYTES"
  [[ "$backup_bytes" == "$BACKUP_PARTITION_BYTES" ]] \
    || fail "backup partition size is $backup_bytes, expected $BACKUP_PARTITION_BYTES"
  [[ "$(label_of "$BACKUP_PART")" == "$BACKUP_LABEL" ]] \
    || fail "backup partition label is not $BACKUP_LABEL"
  backup_uuid="$(blkid -s UUID -o value "$BACKUP_PART" 2>/dev/null || true)"
  [[ "$backup_uuid" == "$BACKUP_UUID" ]] \
    || fail "backup partition UUID is $backup_uuid, expected $BACKUP_UUID"
  backup_partuuid="$(blkid -s PARTUUID -o value "$BACKUP_PART" 2>/dev/null || true)"
  [[ "$backup_partuuid" == "$BACKUP_PARTUUID" ]] \
    || fail "backup partition PARTUUID is $backup_partuuid, expected $BACKUP_PARTUUID"
  fstype="$(blkid -s TYPE -o value "$BACKUP_PART" 2>/dev/null || true)"
  [[ "$fstype" == "ext4" ]] \
    || fail "backup target must be ext4; got: ${fstype:-unknown}"

  mounted_target="$(findmnt -rn -S "$BACKUP_PART" -o TARGET 2>/dev/null | head -n1 || true)"
  [[ -z "$mounted_target" || "$mounted_target" == "$MOUNT_DIR" ]] \
    || fail "backup target is already mounted at unexpected path: $mounted_target"

  mkdir -p "$MOUNT_DIR"
  if ! mountpoint -q "$MOUNT_DIR"; then
    mount -o rw "$BACKUP_PART" "$MOUNT_DIR" || fail "failed to mount backup target $BACKUP_PART at $MOUNT_DIR"
  else
    mounted_source="$(findmnt -n -o SOURCE --target "$MOUNT_DIR" 2>/dev/null || true)"
    mounted_source="$(readlink -f "$mounted_source" 2>/dev/null || printf '%s' "$mounted_source")"
    [[ "$mounted_source" == "$BACKUP_PART" ]] || fail "$MOUNT_DIR is already mounted from $mounted_source, expected $BACKUP_PART"
  fi
  BACKUP_MOUNTED=1
  fstype="$(findmnt -n -o FSTYPE --target "$MOUNT_DIR" 2>/dev/null || true)"
  [[ "$fstype" == "ext4" ]] \
    || fail "backup target must be ext4 for large eMMC images; got: ${fstype:-unknown}"
  options="$(findmnt -n -o OPTIONS --target "$MOUNT_DIR" 2>/dev/null || true)"
  [[ ",$options," == *,rw,* ]] || fail "backup target is not mounted read-write"
  [[ -f "$MOUNT_DIR/$BACKUP_MARKER" ]] || fail "backup marker missing: $MOUNT_DIR/$BACKUP_MARKER"
  mkdir -p "$MOUNT_DIR/$BACKUP_SUBDIR" || fail "failed to create backup subdirectory"
  [[ -w "$MOUNT_DIR/$BACKUP_SUBDIR" ]] || fail "backup subdirectory is not writable"
}

backup_cage_readonly() {
  local cage_part="$1"
  local out_dir="$2"
  local stamp="$3"
  local archive

  archive="$out_dir/emmc-cage-$stamp.tar.gz"
  mkdir -p "$CAGE_MOUNT_DIR"
  mount -o ro,noload "$cage_part" "$CAGE_MOUNT_DIR" || fail "failed to mount eMMC cage read-only with noload"
  CAGE_MOUNTED=1
  if ! tar -C "$CAGE_MOUNT_DIR" -czpf "$archive" .; then
    fail "failed to archive eMMC cage"
  fi
  umount "$CAGE_MOUNT_DIR" || fail "failed to unmount eMMC cage"
  CAGE_MOUNTED=0
  gzip -t "$archive" || fail "eMMC cage archive failed gzip integrity test"
  write_portable_sha256 "$archive"
}

assert_emmc_unmounted() {
  local emmc="$1"
  local source target

  while read -r source target; do
    [[ -n "$source" ]] || continue
    source="$(readlink -f "$source" 2>/dev/null || printf '%s' "$source")"
    case "$source" in
      "$emmc"|"$emmc"p[0-9]*)
        fail "refusing raw backup while eMMC is mounted at $target: $source"
        ;;
    esac
  done < <(findmnt -rn -o SOURCE,TARGET 2>/dev/null || true)
}

lock_emmc_readonly() {
  local emmc="$1"
  local device ro
  local devices=(
    "$emmc"
    "$(part_path "$emmc" 1)"
    "$(part_path "$emmc" 2)"
    "$(part_path "$emmc" 3)"
  )

  : > "$OUT_DIR/emmc-kernel-readonly.txt" \
    || fail "failed to create eMMC read-only evidence file"
  for device in "${devices[@]}"; do
    [[ -b "$device" ]] || fail "eMMC read-only target is not a block device: $device"
    blockdev --setro "$device" \
      || fail "failed to set kernel read-only flag on $device"
    ro="$(blockdev --getro "$device" 2>/dev/null || true)"
    [[ "$ro" == "1" ]] || fail "kernel read-only verification failed for $device"
    printf '%s read_only=%s\n' "$device" "$ro" \
      >> "$OUT_DIR/emmc-kernel-readonly.txt" \
      || fail "failed to record eMMC read-only state"
  done
}

check_backup_capacity() {
  local emmc="$1"
  local cage_part="$2"
  local emmc_bytes cage_bytes available_kib available_bytes required_bytes

  emmc_bytes="$(blockdev --getsize64 "$emmc" 2>/dev/null || true)"
  cage_bytes="$(blockdev --getsize64 "$cage_part" 2>/dev/null || true)"
  available_kib="$(df -Pk "$MOUNT_DIR" 2>/dev/null | awk 'END {print $4}' || true)"

  [[ "$emmc_bytes" =~ ^[0-9]+$ ]] || fail "could not determine eMMC size"
  [[ "$cage_bytes" =~ ^[0-9]+$ ]] || fail "could not determine eMMC cage size"
  [[ "$available_kib" =~ ^[0-9]+$ ]] || fail "could not determine backup free space"

  available_bytes=$((available_kib * 1024))
  required_bytes=$((emmc_bytes + cage_bytes + CAPACITY_RESERVE_BYTES))

  {
    printf 'emmc_bytes=%s\n' "$emmc_bytes"
    printf 'cage_partition_bytes=%s\n' "$cage_bytes"
    printf 'reserve_bytes=%s\n' "$CAPACITY_RESERVE_BYTES"
    printf 'required_free_bytes=%s\n' "$required_bytes"
    printf 'available_bytes=%s\n' "$available_bytes"
  } > "$OUT_DIR/capacity-precheck.txt" || fail "failed to write capacity precheck evidence"

  (( available_bytes >= required_bytes )) \
    || fail "insufficient backup space: need $required_bytes bytes, have $available_bytes"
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
    fail "failed to hash $base"
  }
  mv -f "$tmp" "$file.sha256" || fail "failed to publish checksum for $base"
}

capture_runtime_evidence() {
  local out_dir="$1"

  cp "$LOG_DIR"/lsblk.txt "$LOG_DIR"/blkid.txt "$LOG_DIR"/findmnt.txt \
    "$LOG_DIR"/mount.txt "$out_dir"/ 2>/dev/null || true
  [[ -f "$LOG_DIR/fw_printenv.txt" ]] \
    && cp "$LOG_DIR/fw_printenv.txt" "$out_dir/fw_printenv-recovery-config.txt" \
    || true
  cat /proc/cmdline > "$out_dir/proc-cmdline.txt" 2>&1 || true
  cat /proc/partitions > "$out_dir/proc-partitions.txt" 2>&1 || true
  cat /sys/devices/soc0/machine > "$out_dir/soc-machine.txt" 2>&1 || true
  dmesg > "$out_dir/dmesg.txt" 2>&1 || true
  ls -l /dev/tty* > "$out_dir/dev-tty-list.txt" 2>&1 || true
  systemctl is-enabled factory-reset.service disable-serialgetty.service \
    pod3-recovery-backup.service serial-getty@ttymxc3.service \
    > "$out_dir/recovery-unit-state.txt" 2>&1 || true
}

main() {
  local stamp run_nonce img
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  if [[ -r /proc/sys/kernel/random/uuid ]]; then
    IFS=- read -r run_nonce _ < /proc/sys/kernel/random/uuid \
      || run_nonce="pid$$"
  else
    run_nonce="pid$$"
  fi
  [[ -n "$run_nonce" ]] || run_nonce="pid$$"

  log "starting read-only eMMC backup"
  mount_backup_target
  OUT_DIR="$MOUNT_DIR/$BACKUP_SUBDIR/$stamp-$run_nonce"
  mkdir "$OUT_DIR" || fail "failed to create unique output directory: $OUT_DIR"
  OUT_DIR_CREATED=1
  write_status_file "STATUS_IN_PROGRESS" "in_progress" "0" \
    || fail "failed to write persistent in-progress marker"

  find_emmc_candidate
  [[ -b "$EMMC" ]] || fail "selected eMMC candidate is not a block device: $EMMC"
  [[ "$EMMC" != "$BACKUP_DISK" ]] || fail "selected eMMC is the backup disk"
  CAGE_PART="$(part_path "$EMMC" 3)"
  [[ -b "$CAGE_PART" ]] || fail "selected eMMC cage partition is not a block device: $CAGE_PART"
  assert_emmc_unmounted "$EMMC"
  lock_emmc_readonly "$EMMC"
  dump_inventory
  capture_runtime_evidence "$OUT_DIR"
  check_backup_capacity "$EMMC" "$CAGE_PART"

  {
    printf 'root_source=%s\n' "$(findmnt -n -o SOURCE / 2>/dev/null || true)"
    printf 'backup_partition=%s\n' "$BACKUP_PART"
    printf 'backup_disk=%s\n' "$BACKUP_DISK"
    printf 'selected_emmc=%s\n' "$EMMC"
    printf 'selected_cage_partition=%s\n' "$CAGE_PART"
    printf 'selected_emmc_removable=%s\n' \
      "$(cat "/sys/block/$(basename "$EMMC")/removable" 2>/dev/null || true)"
  } > "$OUT_DIR/device-selection.txt" || fail "failed to write device-selection evidence"
  write_status_file "STATUS_IN_PROGRESS" "in_progress:device-selected" "0" \
    || fail "failed to update persistent in-progress marker"

  log "selected eMMC candidate: $EMMC"
  log "writing backup to: $OUT_DIR"
  img="$OUT_DIR/emmc-stock-$stamp.img.gz"
  [[ ! -e "$img" ]] || fail "image already exists: $img"
  dd if="$EMMC" bs=4M iflag=fullblock status=progress \
    | gzip -c > "$img" || fail "eMMC dd/gzip failed"
  gzip -t "$img" || fail "eMMC image failed gzip integrity test"
  write_portable_sha256 "$img"

  backup_cage_readonly "$CAGE_PART" "$OUT_DIR" "$stamp"

  log "backup complete; verify hashes before mounting eMMC read-write"
  RUN_COMPLETE=1
}

main "$@"
RECOVERY_SCRIPT
}

recovery_backup_unit_template() {
  cat <<'UNIT'
[Unit]
Description=Pod3 recovery eMMC backup before local-control edits
Documentation=man:dd(1)
After=local-fs.target systemd-udev-settle.service
Wants=systemd-udev-settle.service network-pre.target
Before=network-pre.target network.target systemd-networkd.service variscite-wifi.service factory-reset.service

[Service]
Type=oneshot
ExecStart=/opt/eight-local/bin/pod3-recovery-backup.sh
TimeoutStartSec=infinity
RemainAfterExit=yes
StandardOutput=journal+console
StandardError=journal+console

[Install]
WantedBy=multi-user.target
UNIT
}

write_file() {
  local path="$1"
  local mode="$2"
  local tmp

  if [[ $EXECUTE -eq 0 ]]; then
    log "would write $path"
    return 0
  fi

  mkdir -p "$(dirname "$path")"
  tmp="$(mktemp)"
  cat > "$tmp"
  install -m "$mode" "$tmp" "$path"
  rm -f "$tmp"
}

write_backup_safe_recovery_fstab() {
  local fstab="$MOUNT_A/etc/fstab"

  awk '
    $1 == "/dev/mmcblk2p3" && $2 == "/cage" {
      print "/dev/mmcblk2p3   /cage        ext4   noauto,ro,noload                 0 0"
      next
    }
    { print }
  ' "$fstab" | write_file "$fstab" 0644
}

append_owner_key() {
  local auth="$MOUNT_A/etc/ssh/authorized_keys"
  local key_line marker
  [[ -n "$OWNER_KEY_FILE" ]] || return 0
  key_line="$(tr -d '\r\n' < "$OWNER_KEY_FILE")"
  marker="pod3-local-owner-key-$STAMP"

  if [[ $EXECUTE -eq 0 ]]; then
    log "would append owner SSH key to $auth with marker $marker"
    return 0
  fi

  grep -qxF "$key_line" "$auth" 2>/dev/null && {
    log "owner key already present in $auth"
    return 0
  }
  {
    echo ""
    echo "# $marker"
    echo "$key_line"
  } >> "$auth"
}

apply_changes() {
  local opts_before backup_dir wants mask recovery_script unit wants_link manifest rendered
  local fstab
  local disable_serial_wants disable_serial_mask serial_wants serial_dropin

  opts_before="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  backup_dir="$MOUNT_A/opt/eight-local/backups/$STAMP"
  wants="$MOUNT_A/etc/systemd/system/multi-user.target.wants/factory-reset.service"
  mask="$MOUNT_A/etc/systemd/system/factory-reset.service"
  recovery_script="$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh"
  unit="$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service"
  wants_link="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service"
  manifest="$backup_dir/manifest.txt"
  disable_serial_wants="$MOUNT_A/etc/systemd/system/sysinit.target.wants/disable-serialgetty.service"
  disable_serial_mask="$MOUNT_A/etc/systemd/system/disable-serialgetty.service"
  serial_wants="$MOUNT_A/etc/systemd/system/getty.target.wants/serial-getty@${SERIAL_TTY}.service"
  serial_dropin="$MOUNT_A/etc/systemd/system/serial-getty@${SERIAL_TTY}.service.d/override.conf"
  fstab="$MOUNT_A/etc/fstab"

  log "partition A mount options before write: $opts_before"

  if [[ $EXECUTE -eq 0 ]]; then
    log "dry-run only; no files were written"
    log "would remove enabled factory-reset symlink: $wants"
    log "would mask factory-reset unit at: $mask"
    log "would install recovery backup script: $recovery_script"
    log "would install recovery backup unit: $unit"
    log "would enable recovery backup unit: $wants_link"
    log "would back up $fstab and replace only its /dev/mmcblk2p3 /cage entry with noauto,ro,noload and fsck pass 0"
    if [[ $ENABLE_SERIAL_AUTOLOGIN -eq 1 ]]; then
      log "would mask disable-serialgetty service at: $disable_serial_mask"
      log "would remove disable-serialgetty wants link if present: $disable_serial_wants"
      log "would enable serial getty: $serial_wants"
      log "would install serial autologin drop-in for ${SERIAL_AUTOLOGIN_USER} on ${SERIAL_TTY}: $serial_dropin"
    else
      log "would not install recovery serial autologin"
    fi
    append_owner_key
    return 0
  fi

  mount -o remount,rw "$MOUNT_A"
  if [[ ",$opts_before," == *,ro,* ]]; then
    REMOUNT_A_BACK_TO_RO=1
  fi
  mkdir -p "$backup_dir"
  {
    echo "timestamp_utc=$STAMP"
    echo "target=$TARGET"
    echo "mount_a=$MOUNT_A"
    echo "cage_mount=$CAGE_MOUNT"
    echo "backup_mount=$BACKUP_MOUNT"
    echo "sentinel_token=$SENTINEL_TOKEN"
    echo "backup_label=$BACKUP_LABEL"
    echo "backup_uuid=$BACKUP_UUID"
    echo "backup_marker=$BACKUP_MARKER"
    echo "backup_partition_bytes=$BACKUP_PARTITION_BYTES"
    echo "serial_autologin_enabled=$ENABLE_SERIAL_AUTOLOGIN"
    echo "serial_tty=$SERIAL_TTY"
    echo "serial_autologin_user=$SERIAL_AUTOLOGIN_USER"
    echo "factory_reset_wants_link=$(readlink "$wants" 2>/dev/null || true)"
    echo "cage_fstab_state_before=$CAGE_FSTAB_STATE"
    sha256sum "$fstab"
  } > "$manifest"

  cp -a --no-dereference "$fstab" "$backup_dir/fstab.before"
  write_backup_safe_recovery_fstab
  validate_recovery_cage_fstab
  [[ "$CAGE_FSTAB_STATE" == "backup-safe-noauto-ro-noload" ]] \
    || die "recovery cage fstab policy was not made backup-safe"

  if [[ -e "$wants" || -L "$wants" ]]; then
    cp -a --no-dereference "$wants" "$backup_dir/factory-reset.service.wants.symlink"
    rm -f "$wants"
  fi

  if [[ -e "$mask" || -L "$mask" ]]; then
    cp -a --no-dereference "$mask" "$backup_dir/factory-reset.service.etc.pre-local"
    rm -f "$mask"
  fi
  ln -s /dev/null "$mask"

  if [[ $ENABLE_SERIAL_AUTOLOGIN -eq 1 ]]; then
    if [[ -e "$disable_serial_wants" || -L "$disable_serial_wants" ]]; then
      cp -a --no-dereference "$disable_serial_wants" "$backup_dir/disable-serialgetty.service.wants.symlink"
      rm -f "$disable_serial_wants"
    fi

    if [[ -e "$disable_serial_mask" || -L "$disable_serial_mask" ]]; then
      cp -a --no-dereference "$disable_serial_mask" "$backup_dir/disable-serialgetty.service.etc.pre-local"
      rm -f "$disable_serial_mask"
    fi
    ln -s /dev/null "$disable_serial_mask"

    mkdir -p "$(dirname "$serial_wants")"
    if [[ -e "$serial_wants" || -L "$serial_wants" ]]; then
      cp -a --no-dereference "$serial_wants" "$backup_dir/serial-getty@${SERIAL_TTY}.service.wants.pre-local"
      rm -f "$serial_wants"
    fi
    ln -s /lib/systemd/system/serial-getty@.service "$serial_wants"

    write_file "$serial_dropin" 0644 <<SERIAL_UNIT
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin $SERIAL_AUTOLOGIN_USER -8 -L %I 115200 \$TERM
SERIAL_UNIT
  fi

  rendered="$(recovery_backup_script_template)"
  printf '%s\n' "$rendered" | write_file "$recovery_script" 0755

  recovery_backup_unit_template | write_file "$unit" 0644

  if [[ -e "$wants_link" || -L "$wants_link" ]]; then
    cp -a --no-dereference "$wants_link" "$backup_dir/pod3-recovery-backup.service.wants.pre-local"
    rm -f "$wants_link"
  fi
  ln -s ../pod3-recovery-backup.service "$wants_link"
  append_owner_key

  find "$MOUNT_A/opt/eight-local" "$MOUNT_A/etc/systemd/system" -maxdepth 4 \
    \( -name 'pod3-recovery-backup*' -o -name 'factory-reset.service' -o -name 'disable-serialgetty.service' -o -name "serial-getty@${SERIAL_TTY}.service" -o -path "*/serial-getty@${SERIAL_TTY}.service.d/*" \) \
    -printf '%M %p -> %l\n' >> "$manifest" 2>/dev/null || true
  {
    echo "cage_fstab_state_after=$CAGE_FSTAB_STATE"
    sha256sum "$fstab"
  } >> "$manifest"

  sync
  if [[ ",$opts_before," == *,ro,* ]]; then
    mount -o remount,ro "$MOUNT_A"
    REMOUNT_A_BACK_TO_RO=0
  fi
  log "changes written; manifest: $manifest"
}

apply_prepared_backup_refresh() {
  local opts_before opts_after backup_dir recovery_script unit manifest rendered
  local fstab
  local factory_mask wants_link

  opts_before="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  backup_dir="$MOUNT_A/opt/eight-local/backups/${STAMP}-backup-refresh"
  recovery_script="$MOUNT_A/opt/eight-local/bin/pod3-recovery-backup.sh"
  unit="$MOUNT_A/etc/systemd/system/pod3-recovery-backup.service"
  manifest="$backup_dir/manifest.txt"
  factory_mask="$MOUNT_A/etc/systemd/system/factory-reset.service"
  wants_link="$MOUNT_A/etc/systemd/system/multi-user.target.wants/pod3-recovery-backup.service"
  fstab="$MOUNT_A/etc/fstab"
  rendered="$(recovery_backup_script_template)"

  if ! bash -n <(printf '%s\n' "$rendered"); then
    die "rendered recovery backup script fails bash syntax validation"
  fi

  log "partition A mount options before refresh: $opts_before"

  if [[ $EXECUTE -eq 0 ]]; then
    log "dry-run only; no files were written"
    log "prepared-state validation passed"
    log "would back up and replace only: $recovery_script"
    log "would back up and replace only: $unit"
    log "would back up $fstab and replace only its /dev/mmcblk2p3 /cage entry with noauto,ro,noload and fsck pass 0"
    log "would not alter factory-reset masks, serial configuration, SSH, Wi-Fi, or eMMC"
    return 0
  fi

  mount -o remount,rw "$MOUNT_A"
  if [[ ",$opts_before," == *,ro,* ]]; then
    REMOUNT_A_BACK_TO_RO=1
  fi

  mkdir -p "$(dirname "$backup_dir")"
  mkdir "$backup_dir"
  cp -a --no-dereference "$recovery_script" "$backup_dir/pod3-recovery-backup.sh.before"
  cp -a --no-dereference "$unit" "$backup_dir/pod3-recovery-backup.service.before"
  cp -a --no-dereference "$fstab" "$backup_dir/fstab.before"

  {
    echo "timestamp_utc=$STAMP"
    echo "operation=refresh-prepared-backup"
    echo "target=$TARGET"
    echo "mount_a=$MOUNT_A"
    echo "cage_mount=$CAGE_MOUNT"
    echo "backup_mount=$BACKUP_MOUNT"
    echo "sentinel_token=$SENTINEL_TOKEN"
    echo "backup_label=$BACKUP_LABEL"
    echo "backup_uuid=$BACKUP_UUID"
    echo "backup_marker=$BACKUP_MARKER"
    echo "backup_partition_bytes=$BACKUP_PARTITION_BYTES"
    echo "factory_reset_mask=$(readlink "$factory_mask")"
    echo "backup_wants_link=$(readlink "$wants_link")"
    echo "cage_fstab_state_before=$CAGE_FSTAB_STATE"
    echo
    echo "[before]"
    sha256sum "$recovery_script" "$unit" "$fstab"
  } > "$manifest"

  printf '%s\n' "$rendered" | write_file "$recovery_script" 0755
  recovery_backup_unit_template | write_file "$unit" 0644
  write_backup_safe_recovery_fstab

  bash -n "$recovery_script" \
    || die "installed refreshed recovery backup script fails bash syntax validation"
  grep -qx 'TimeoutStartSec=infinity' "$unit" \
    || die "refreshed recovery backup unit is missing TimeoutStartSec=infinity"
  grep -qx 'Wants=systemd-udev-settle.service network-pre.target' "$unit" \
    || die "refreshed recovery backup unit is missing the network-pre target dependency"
  grep -qx 'Before=network-pre.target network.target systemd-networkd.service variscite-wifi.service factory-reset.service' "$unit" \
    || die "refreshed recovery backup unit is missing pre-network ordering"
  validate_recovery_cage_fstab
  [[ "$CAGE_FSTAB_STATE" == "backup-safe-noauto-ro-noload" ]] \
    || die "recovery cage fstab policy was not made backup-safe"
  [[ -L "$factory_mask" && "$(readlink "$factory_mask")" == "/dev/null" ]] \
    || die "factory-reset mask changed unexpectedly during refresh"
  [[ -L "$wants_link" && "$(readlink "$wants_link")" == "../pod3-recovery-backup.service" ]] \
    || die "backup-unit enablement changed unexpectedly during refresh"

  {
    echo
    echo "[after]"
    echo "cage_fstab_state_after=$CAGE_FSTAB_STATE"
    sha256sum "$recovery_script" "$unit" "$fstab"
  } >> "$manifest"

  sync
  if [[ ",$opts_before," == *,ro,* ]]; then
    mount -o remount,ro "$MOUNT_A"
    REMOUNT_A_BACK_TO_RO=0
  fi
  opts_after="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
  [[ ",$opts_after," == *,ro,* ]] \
    || die "partition A is not read-only after prepared-backup refresh"
  log "prepared backup payload refreshed; manifest: $manifest"
}

validate_target_and_mounts
validate_sentinel
validate_oncard_backup_partition
validate_recovery_cage_fstab
if [[ $REFRESH_PREPARED_BACKUP -eq 1 ]]; then
  validate_prepared_recovery_state
else
  validate_factory_reset_chain
  validate_recovery_serial_access
fi

log "target: $TARGET"
log "target size: $(blockdev --getsize64 "$TARGET") bytes"
log "partition A mount: $MOUNT_A"
log "cage mount: $CAGE_MOUNT"
log "on-card backup mount: $BACKUP_MOUNT"
log "sentinel: $CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
log "recovery backup identity: label=$BACKUP_LABEL uuid=$BACKUP_UUID partition_bytes=$BACKUP_PARTITION_BYTES"
if [[ $REFRESH_PREPARED_BACKUP -eq 1 ]]; then
  log "operation: refresh prepared recovery backup payload only"
elif [[ $ENABLE_SERIAL_AUTOLOGIN -eq 1 ]]; then
  log "recovery serial autologin: ${SERIAL_AUTOLOGIN_USER} on ${SERIAL_TTY}"
else
  log "recovery serial autologin: disabled"
fi
if [[ -n "$OWNER_KEY_FILE" ]]; then
  log "owner SSH key file: $OWNER_KEY_FILE"
else
  log "owner SSH key file: not provided"
fi

if [[ $REFRESH_PREPARED_BACKUP -eq 1 ]]; then
  apply_prepared_backup_refresh
else
  apply_changes
fi
