#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/mark_clone_sentinel.sh --target /dev/sdX --cage-mount /mnt/podCage [--token TOKEN]
  sudo scripts/mark_clone_sentinel.sh --target /dev/sdX --cage-mount /mnt/podCage --execute --i-understand-this-writes-to-clone

Purpose:
  First intentional write to the cloned Eight Sleep SD card. Writes one
  CLONE_TOKEN_* file to the clone's cage partition after validating that:
    - an explicit whole-disk target was provided,
    - exactly one A/B/cage triad is attached,
    - the selected target owns A/B/cage partitions,
    - the cage mount belongs to the selected target's cage partition.

Default is dry-run. This script never writes to eMMC and never writes outside
the selected cage mount.

Options:
  --target DEV                         Whole disk target, e.g. /dev/sdb
  --cage-mount DIR                     Mounted cage partition, e.g. /mnt/podCage
  --token TOKEN                        Optional token suffix. If omitted, one is generated.
  --execute                            Actually write the sentinel file.
  --i-understand-this-writes-to-clone  Required with --execute.
  -h, --help                           Show help.
USAGE
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

log() {
  echo "[mark-clone-sentinel] $*"
}

TARGET=""
CAGE_MOUNT="/mnt/podCage"
TOKEN=""
EXECUTE=0
ACK=0
REMOUNT_CAGE_BACK_TO_RO=0

cleanup() {
  if [[ "${REMOUNT_CAGE_BACK_TO_RO:-0}" -eq 1 ]]; then
    mount -o remount,ro "$CAGE_MOUNT" 2>/dev/null || true
  fi
}
trap cleanup EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      TARGET="${2:-}"
      shift 2
      ;;
    --cage-mount)
      CAGE_MOUNT="${2:-}"
      shift 2
      ;;
    --token)
      TOKEN="${2:-}"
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

[[ $EUID -eq 0 ]] || die "run as root so block-device and remount checks are authoritative"
[[ -n "$TARGET" ]] || die "--target is required"
[[ -d "$CAGE_MOUNT" ]] || die "cage mount directory does not exist: $CAGE_MOUNT"

TARGET="$(readlink -f "$TARGET")"
[[ -b "$TARGET" ]] || die "target is not a block device: $TARGET"
[[ "$(lsblk -ndo TYPE "$TARGET")" == "disk" ]] || die "target must be a whole disk, not a partition: $TARGET"

if [[ $EXECUTE -eq 1 && $ACK -ne 1 ]]; then
  die "--execute requires --i-understand-this-writes-to-clone"
fi

if [[ -z "$TOKEN" ]]; then
  if [[ -r /proc/sys/kernel/random/uuid ]]; then
    TOKEN="$(date -u +%Y%m%dT%H%M%SZ)_$(cut -c1-8 /proc/sys/kernel/random/uuid)"
  else
    TOKEN="$(date -u +%Y%m%dT%H%M%SZ)_$$"
  fi
fi

[[ "$TOKEN" =~ ^[A-Za-z0-9._-]+$ ]] || die "token may contain only letters, digits, dot, underscore, and dash"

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

validate_selected_target() {
  local p1 p2 p3
  p1="$(part_path "$TARGET" 1)"
  p2="$(part_path "$TARGET" 2)"
  p3="$(part_path "$TARGET" 3)"
  [[ -b "$p1" && -b "$p2" && -b "$p3" ]] || die "target does not have partitions 1, 2, and 3"
  [[ "$(label_of "$p1")" == "A" ]] || die "$p1 is not label A"
  [[ "$(label_of "$p2")" == "B" ]] || die "$p2 is not label B"
  [[ "$(label_of "$p3")" == "cage" ]] || die "$p3 is not label cage"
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

validate_no_ambiguity() {
  local triads
  triads="$(triad_count)"
  [[ "$triads" == "1" ]] || die "expected exactly one A/B/cage triad attached, found $triads"

  [[ "$(count_label A)" == "1" ]] || die "expected exactly one partition labeled A"
  [[ "$(count_label B)" == "1" ]] || die "expected exactly one partition labeled B"
  [[ "$(count_label cage)" == "1" ]] || die "expected exactly one partition labeled cage"
}

validate_mount() {
  local cage_part mounted_source
  cage_part="$(part_path "$TARGET" 3)"
  mounted_source="$(findmnt -n -o SOURCE --target "$CAGE_MOUNT" 2>/dev/null || true)"
  [[ -n "$mounted_source" ]] || die "$CAGE_MOUNT is not a mountpoint"
  mounted_source="$(readlink -f "$mounted_source")"
  [[ "$mounted_source" == "$cage_part" ]] || die "$CAGE_MOUNT is mounted from $mounted_source, expected $cage_part"
}

write_sentinel() {
  local sentinel="$CAGE_MOUNT/CLONE_TOKEN_$TOKEN"
  local mode_before

  if compgen -G "$CAGE_MOUNT/CLONE_TOKEN_*" >/dev/null; then
    log "existing clone token(s):"
    find "$CAGE_MOUNT" -maxdepth 1 -type f -name 'CLONE_TOKEN_*' -printf '  %f\n'
  fi

  [[ ! -e "$sentinel" ]] || die "sentinel already exists: $sentinel"

  mode_before="$(findmnt -n -o OPTIONS --target "$CAGE_MOUNT")"
  log "cage mount options before write: $mode_before"

  mount -o remount,rw "$CAGE_MOUNT"
  if [[ "$mode_before" == *ro* ]]; then
    REMOUNT_CAGE_BACK_TO_RO=1
  fi
  {
    echo "token=$TOKEN"
    echo "created_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "target=$TARGET"
    echo "target_size_bytes=$(blockdev --getsize64 "$TARGET")"
    echo "part1_uuid=$(uuid_of "$(part_path "$TARGET" 1)")"
    echo "part2_uuid=$(uuid_of "$(part_path "$TARGET" 2)")"
    echo "part3_uuid=$(uuid_of "$(part_path "$TARGET" 3)")"
    echo "purpose=identify-byte-identical-working-clone"
  } > "$sentinel"
  sync "$sentinel"

  if [[ "$mode_before" == *ro* ]]; then
    mount -o remount,ro "$CAGE_MOUNT"
    REMOUNT_CAGE_BACK_TO_RO=0
  fi
  log "wrote $sentinel"
}

validate_selected_target
validate_no_ambiguity
validate_mount

log "target: $TARGET"
log "target size: $(blockdev --getsize64 "$TARGET") bytes"
log "cage mount: $CAGE_MOUNT"
log "token: $TOKEN"

if [[ $EXECUTE -eq 0 ]]; then
  log "dry-run only; no files were written"
  log "would write: $CAGE_MOUNT/CLONE_TOKEN_$TOKEN"
  exit 0
fi

write_sentinel
