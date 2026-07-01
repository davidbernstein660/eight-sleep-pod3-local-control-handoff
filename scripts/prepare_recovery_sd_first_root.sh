#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/prepare_recovery_sd_first_root.sh \
    --target /dev/sdX \
    --mount-a /mnt/podA \
    --cage-mount /mnt/podCage \
    --sentinel-token TOKEN

  sudo scripts/prepare_recovery_sd_first_root.sh ... \
    --owner-key-file /path/to/id_ed25519.pub \
    --serial-tty ttymxc3 \
    --serial-autologin-user root \
    --backup-label POD3BACKUP \
    --execute --i-understand-this-writes-to-clone

  Review-only dry-run before sentinel exists:
  sudo scripts/prepare_recovery_sd_first_root.sh ... --review-allow-missing-sentinel

Purpose:
  Prepare the cloned Eight Sleep recovery SD for a non-destructive first-root
  boot. The modified SD should boot the recovery Linux environment without
  running factory reset, then run a read-only eMMC backup to an explicitly
  marked external backup volume before the operator makes any eMMC edits.

Default is dry-run. This host-side script writes only to the cloned SD
partition A when --execute is used. It never writes to eMMC.

Required safety model:
  1. mark_clone_sentinel.sh has already written a CLONE_TOKEN_* file.
  2. The original SD is physically absent.
  3. Exactly one A/B/cage triad is attached.
  4. The full eMMC backup target at recovery boot is an external ext4
     partition labeled POD3BACKUP, containing marker file
     POD3_BACKUP_TARGET_OK.

Options:
  --target DEV                         Whole disk target, e.g. /dev/sdb
  --mount-a DIR                        Mounted SD partition A, e.g. /mnt/podA
  --cage-mount DIR                     Mounted cage partition, e.g. /mnt/podCage
  --sentinel-token TOKEN               Existing CLONE_TOKEN_TOKEN in cage
  --owner-key-file FILE                Optional owner SSH public key to append
  --serial-tty TTY                     Recovery serial console TTY (default: ttymxc3)
  --serial-autologin-user USER         Recovery serial autologin user (default: root)
  --no-serial-autologin                Do not install recovery serial autologin
  --backup-label LABEL                 External backup partition label seen by recovery SD (default: POD3BACKUP)
  --execute                            Actually modify cloned SD partition A
  --i-understand-this-writes-to-clone  Required with --execute
  --review-allow-missing-sentinel      Dry-run only; continue validation before sentinel exists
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
SENTINEL_TOKEN=""
OWNER_KEY_FILE=""
BACKUP_LABEL="POD3BACKUP"
SERIAL_TTY="ttymxc3"
SERIAL_AUTOLOGIN_USER="root"
ENABLE_SERIAL_AUTOLOGIN=1
EXECUTE=0
ACK=0
REVIEW_ALLOW_MISSING_SENTINEL=0
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
REMOUNT_A_BACK_TO_RO=0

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
      BACKUP_LABEL="${2:-}"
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
    --review-allow-missing-sentinel)
      REVIEW_ALLOW_MISSING_SENTINEL=1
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
[[ "$BACKUP_LABEL" =~ ^[A-Za-z0-9._-]+$ ]] || die "backup label contains unsafe characters"
[[ "$SERIAL_TTY" =~ ^[A-Za-z0-9_.-]+$ ]] || die "serial tty contains unsafe characters"
[[ "$SERIAL_AUTOLOGIN_USER" =~ ^[A-Za-z_][A-Za-z0-9_-]*[$]?$ ]] || die "serial autologin user contains unsafe characters"
[[ -d "$MOUNT_A" ]] || die "partition A mount directory does not exist: $MOUNT_A"
[[ -d "$CAGE_MOUNT" ]] || die "cage mount directory does not exist: $CAGE_MOUNT"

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
  local p1 p2 p3 source_a source_cage triads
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
}

validate_sentinel() {
  local sentinel="$CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
  if [[ -f "$sentinel" ]]; then
    return 0
  fi
  if [[ $EXECUTE -eq 0 && $REVIEW_ALLOW_MISSING_SENTINEL -eq 1 ]]; then
    log "WARNING: missing clone sentinel allowed for dry-run review only: $sentinel"
    return 0
  fi
  die "missing required clone sentinel: $sentinel"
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
set -uo pipefail

BACKUP_LABEL="__BACKUP_LABEL__"
BACKUP_MARKER="POD3_BACKUP_TARGET_OK"
BACKUP_SUBDIR="eight-pod3-backup"
LOG_DIR="/run/pod3-recovery-backup"
MOUNT_DIR="/mnt/pod3-backup"

mkdir -p "$LOG_DIR"
exec > >(tee -a "$LOG_DIR/run.log") 2>&1

log() {
  echo "[pod3-recovery-backup] $(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >&2
}

fail() {
  log "ERROR: $*"
  exit 1
}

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
  local pk base
  pk="$(lsblk -no PKNAME "$part" 2>/dev/null | head -n1 || true)"
  if [[ -n "$pk" ]]; then
    printf '/dev/%s\n' "$pk"
    return 0
  fi
  case "$part" in
    /dev/mmcblk*p[0-9]*) printf '%s\n' "${part%p[0-9]*}" ;;
    /dev/nvme*n*p[0-9]*) printf '%s\n' "${part%p[0-9]*}" ;;
    /dev/*[0-9])
      base="$part"
      while [[ "$base" =~ [0-9]$ ]]; do
        base="${base%?}"
      done
      printf '%s\n' "$base"
      ;;
    *) printf '%s\n' "$part" ;;
  esac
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
  lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,MOUNTPOINTS > "$LOG_DIR/lsblk.txt" 2>&1 || true
  blkid > "$LOG_DIR/blkid.txt" 2>&1 || true
  findmnt > "$LOG_DIR/findmnt.txt" 2>&1 || true
  mount > "$LOG_DIR/mount.txt" 2>&1 || true
  if command -v fw_printenv >/dev/null 2>&1; then
    fw_printenv > "$LOG_DIR/fw_printenv.txt" 2>&1 || true
  fi
}

find_emmc_candidate() {
  local root_source root_disk sysdisk disk candidates=()
  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  [[ -n "$root_source" ]] || fail "could not determine recovery root source"
  root_source="$(readlink -f "$root_source" 2>/dev/null || printf '%s' "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  [[ -b "$root_disk" ]] || fail "could not determine recovery root disk from source: $root_source"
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
      candidates+=("$disk")
    fi
  done

  [[ "${#candidates[@]}" -eq 1 ]] || fail "expected exactly one non-root A/B/cage disk candidate, found ${#candidates[@]}: ${candidates[*]:-none}"
  printf '%s\n' "${candidates[0]}"
}

mount_backup_target() {
  local emmc="$1"
  local backup_part backup_disk root_source root_disk mounted_source fstype
  local backup_parts=()
  mapfile -t backup_parts < <(blkid -t "LABEL=$BACKUP_LABEL" -o device 2>/dev/null || true)
  [[ "${#backup_parts[@]}" -eq 1 ]] || fail "expected exactly one external backup partition labeled $BACKUP_LABEL, found ${#backup_parts[@]}"
  backup_part="${backup_parts[0]}"
  backup_part="$(readlink -f "$backup_part")"
  backup_disk="$(disk_from_part "$backup_part")"
  root_source="$(findmnt -n -o SOURCE / 2>/dev/null || true)"
  root_source="$(readlink -f "$root_source" 2>/dev/null || printf '%s' "$root_source")"
  root_disk="$(disk_from_part "$root_source")"
  [[ "$backup_disk" != "$root_disk" ]] || fail "backup target is on the recovery SD root disk: $backup_disk"
  [[ "$backup_disk" != "$emmc" ]] || fail "backup target is on the eMMC candidate: $backup_disk"

  mkdir -p "$MOUNT_DIR"
  if ! mountpoint -q "$MOUNT_DIR"; then
    mount -o rw "$backup_part" "$MOUNT_DIR" || fail "failed to mount backup target $backup_part at $MOUNT_DIR"
  else
    mounted_source="$(findmnt -n -o SOURCE --target "$MOUNT_DIR" 2>/dev/null || true)"
    mounted_source="$(readlink -f "$mounted_source" 2>/dev/null || printf '%s' "$mounted_source")"
    [[ "$mounted_source" == "$backup_part" ]] || fail "$MOUNT_DIR is already mounted from $mounted_source, expected $backup_part"
  fi
  fstype="$(findmnt -n -o FSTYPE --target "$MOUNT_DIR" 2>/dev/null || true)"
  [[ "$fstype" == "ext4" ]] || fail "backup target must be ext4 for large eMMC images; got: ${fstype:-unknown}"
  [[ -f "$MOUNT_DIR/$BACKUP_MARKER" ]] || fail "backup marker missing: $MOUNT_DIR/$BACKUP_MARKER"
  mkdir -p "$MOUNT_DIR/$BACKUP_SUBDIR" || fail "failed to create backup subdirectory"
  [[ -w "$MOUNT_DIR/$BACKUP_SUBDIR" ]] || fail "backup subdirectory is not writable"
}

backup_cage_readonly() {
  local cage_part="$1"
  local out_dir="$2"
  local stamp="$3"
  local cage_mount="/run/pod3-emmc-cage"

  mkdir -p "$cage_mount"
  mount -o ro,noload "$cage_part" "$cage_mount" || fail "failed to mount eMMC cage read-only with noload"
  if ! tar -C "$cage_mount" -czpf "$out_dir/emmc-cage-$stamp.tar.gz" .; then
    umount "$cage_mount" 2>/dev/null || true
    fail "failed to archive eMMC cage"
  fi
  umount "$cage_mount" || fail "failed to unmount eMMC cage"
  sha256sum "$out_dir/emmc-cage-$stamp.tar.gz" > "$out_dir/emmc-cage-$stamp.tar.gz.sha256"
}

main() {
  local emmc out_dir stamp img cage_part
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"

  log "starting read-only eMMC backup"
  dump_inventory

  emmc="$(find_emmc_candidate)"
  [[ -b "$emmc" ]] || fail "selected eMMC candidate is not a block device: $emmc"
  mount_backup_target "$emmc"
  cage_part="$(part_path "$emmc" 3)"
  out_dir="$MOUNT_DIR/$BACKUP_SUBDIR/$stamp"
  mkdir -p "$out_dir" || fail "failed to create output directory"

  log "selected eMMC candidate: $emmc"
  log "writing backup to: $out_dir"
  cp "$LOG_DIR"/lsblk.txt "$LOG_DIR"/blkid.txt "$LOG_DIR"/findmnt.txt "$LOG_DIR"/mount.txt "$out_dir"/ 2>/dev/null || true
  [[ -f "$LOG_DIR/fw_printenv.txt" ]] && cp "$LOG_DIR/fw_printenv.txt" "$out_dir/" || true

  img="$out_dir/emmc-stock-$stamp.img.gz"
  [[ ! -e "$img" ]] || fail "image already exists: $img"
  dd if="$emmc" bs=4M conv=sync status=progress | gzip -c > "$img" || fail "eMMC dd/gzip failed"
  sha256sum "$img" > "$img.sha256" || fail "failed to hash eMMC image"

  backup_cage_readonly "$cage_part" "$out_dir" "$stamp"

  sync
  touch "$LOG_DIR/DONE"
  log "backup complete; verify hashes before mounting eMMC read-write"
}

main "$@"
RECOVERY_SCRIPT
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

  log "partition A mount options before write: $opts_before"

  if [[ $EXECUTE -eq 0 ]]; then
    log "dry-run only; no files were written"
    log "would remove enabled factory-reset symlink: $wants"
    log "would mask factory-reset unit at: $mask"
    log "would install recovery backup script: $recovery_script"
    log "would install recovery backup unit: $unit"
    log "would enable recovery backup unit: $wants_link"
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
  if [[ "$opts_before" == *ro* ]]; then
    REMOUNT_A_BACK_TO_RO=1
  fi
  mkdir -p "$backup_dir"
  {
    echo "timestamp_utc=$STAMP"
    echo "target=$TARGET"
    echo "mount_a=$MOUNT_A"
    echo "cage_mount=$CAGE_MOUNT"
    echo "sentinel_token=$SENTINEL_TOKEN"
    echo "backup_label=$BACKUP_LABEL"
    echo "serial_autologin_enabled=$ENABLE_SERIAL_AUTOLOGIN"
    echo "serial_tty=$SERIAL_TTY"
    echo "serial_autologin_user=$SERIAL_AUTOLOGIN_USER"
    echo "factory_reset_wants_link=$(readlink "$wants" 2>/dev/null || true)"
  } > "$manifest"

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

  rendered="$(recovery_backup_script_template | sed "s/__BACKUP_LABEL__/$BACKUP_LABEL/g")"
  printf '%s\n' "$rendered" | write_file "$recovery_script" 0755

  write_file "$unit" 0644 <<'UNIT'
[Unit]
Description=Pod3 recovery eMMC backup before local-control edits
Documentation=man:dd(1)
After=local-fs.target systemd-udev-settle.service
Wants=systemd-udev-settle.service

[Service]
Type=oneshot
ExecStart=/opt/eight-local/bin/pod3-recovery-backup.sh
RemainAfterExit=yes
StandardOutput=journal+console
StandardError=journal+console

[Install]
WantedBy=multi-user.target
UNIT

  if [[ -e "$wants_link" || -L "$wants_link" ]]; then
    cp -a --no-dereference "$wants_link" "$backup_dir/pod3-recovery-backup.service.wants.pre-local"
    rm -f "$wants_link"
  fi
  ln -s ../pod3-recovery-backup.service "$wants_link"
  append_owner_key

  find "$MOUNT_A/opt/eight-local" "$MOUNT_A/etc/systemd/system" -maxdepth 4 \
    \( -name 'pod3-recovery-backup*' -o -name 'factory-reset.service' -o -name 'disable-serialgetty.service' -o -name "serial-getty@${SERIAL_TTY}.service" -o -path "*/serial-getty@${SERIAL_TTY}.service.d/*" \) \
    -printf '%M %p -> %l\n' >> "$manifest" 2>/dev/null || true

  sync
  if [[ "$opts_before" == *ro* ]]; then
    mount -o remount,ro "$MOUNT_A"
    REMOUNT_A_BACK_TO_RO=0
  fi
  log "changes written; manifest: $manifest"
}

validate_target_and_mounts
validate_sentinel
validate_factory_reset_chain
validate_recovery_serial_access

log "target: $TARGET"
log "target size: $(blockdev --getsize64 "$TARGET") bytes"
log "partition A mount: $MOUNT_A"
log "cage mount: $CAGE_MOUNT"
log "sentinel: $CAGE_MOUNT/CLONE_TOKEN_$SENTINEL_TOKEN"
log "recovery backup label: $BACKUP_LABEL"
if [[ $ENABLE_SERIAL_AUTOLOGIN -eq 1 ]]; then
  log "recovery serial autologin: ${SERIAL_AUTOLOGIN_USER} on ${SERIAL_TTY}"
else
  log "recovery serial autologin: disabled"
fi
if [[ -n "$OWNER_KEY_FILE" ]]; then
  log "owner SSH key file: $OWNER_KEY_FILE"
else
  log "owner SSH key file: not provided"
fi

apply_changes
