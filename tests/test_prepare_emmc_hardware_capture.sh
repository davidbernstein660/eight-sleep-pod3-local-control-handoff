#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALLER="$REPO_ROOT/scripts/prepare_emmc_hardware_capture.sh"

bash -n "$INSTALLER"

require_line() {
  grep -Fqx "$1" "$INSTALLER" || {
    echo "TEST FAILURE: missing installer invariant: $1" >&2
    exit 1
  }
}

line_number() {
  local text="$1"
  local matches=()
  mapfile -t matches < <(grep -Fnx "$text" "$INSTALLER" | cut -d: -f1)
  [[ "${#matches[@]}" -eq 1 ]] || {
    echo "TEST FAILURE: expected one ordered installer line: $text" >&2
    exit 1
  }
  printf '%s\n' "${matches[0]}"
}

require_order() {
  local earlier later
  earlier="$(line_number "$1")"
  later="$(line_number "$2")"
  (( earlier < later )) || {
    echo "TEST FAILURE: unsafe installer order: $1 / $2" >&2
    exit 1
  }
}

require_line 'EXECUTE=0'
require_line 'ACK=0'
require_line 'CLONE_DISK_BYTES="63864569856"'
require_line 'CLONE_DISK_ID="0x51a45943"'
require_line 'P1_UUID="83f23f83-4434-403f-9c23-978a11d92701"'
require_line 'P2_UUID="87346857-ec71-4c82-a76a-f006435fda24"'
require_line 'P3_UUID="ef342582-9025-463a-ad78-65f588bbbf65"'
require_line 'P4_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"'
require_line 'P4_PARTUUID="51a45943-04"'
require_line 'P4_MARKER="POD3_ONCARD_STAGE_TARGET_OK"'
require_line 'SAFE_FSTAB_SHA256="9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8"'
require_line 'BACKUP_RUNTIME_SHA256="869a7b3acc8735eacb5a90ea43b15c531b36836745ec22ff919992c505b6e579"'
require_line 'BACKUP_UNIT_SHA256="0cbe4dbdc0866f4dafbe3790508047c76a74255f7cf91a0d0e5939a9b43b5969"'
require_line 'CAPTURE_RUNTIME_SHA256="6ae55829b9e13bdeb312a31f785629b211438111ce266bd99c78cad1e9b876fb"'
require_line 'EXTCSD_HELPER_SHA256="caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499"'
require_line 'CAPTURE_UNIT_SHA256="4f82616afebe6e609115422f1f045243590c295acc7ce3bc8e04d4796f2da203"'
require_line 'NETWORKD_DBUS_ALIAS="dbus-org.freedesktop.network1.service"'
require_line 'NETWORKD_DBUS_ALIAS_TARGET="/lib/systemd/system/systemd-networkd.service"'

for unit in \
  variscite-wifi.service \
  systemd-networkd.service \
  systemd-networkd.socket \
  wpa_supplicant.service \
  sshd.socket; do
  grep -Fqx "  $unit" "$INSTALLER" || {
    echo "TEST FAILURE: missing recovery mask target: $unit" >&2
    exit 1
  }
done

require_line '  die "--execute requires --i-understand-this-writes-to-clone"'
require_line '  [[ ",$options," == *,norecovery,* ]] \'
require_line '  [[ -z "$mounted_p2" ]] || die "clone partition B must remain unmounted"'
require_line '    || die "clone partition A filesystem state is not clean"'
require_line '      || die "kernel read-only flag is not set on $device"'
require_line '    || die "recovery eMMC cage fstab entry is not exactly noauto,ro,noload 0 0"'
require_line '    || die "factory-reset.service is not masked"'
require_line '  die "clone is in a mixed Stage A preparation state; stop for review"'
require_line '  touch "$audit_dir/CONTENT_VERIFIED_BEFORE_RELOCK"'

mapfile -t setrw_lines < <(
  grep -E '^[[:space:]]*blockdev[[:space:]]+--setrw' "$INSTALLER"
)
[[ "${#setrw_lines[@]}" -eq 2 ]] || {
  echo "TEST FAILURE: expected exactly two bounded BLKROSET write-window calls" >&2
  printf '%s\n' "${setrw_lines[@]}" >&2
  exit 1
}
[[ "${setrw_lines[0]}" == '  blockdev --setrw "$TARGET"' ]] \
  || { echo "TEST FAILURE: first setrw is not the exact whole-clone gate" >&2; exit 1; }
[[ "${setrw_lines[1]}" == '  blockdev --setrw "$P1"' ]] \
  || { echo "TEST FAILURE: second setrw is not exact partition A" >&2; exit 1; }

rw_mounts="$(
  grep -Ec '^[[:space:]]*mount[[:space:]]+-o[[:space:]]+remount,rw[[:space:]]+"[$]MOUNT_A"$' \
    "$INSTALLER"
)"
[[ "$rw_mounts" -eq 1 ]] || {
  echo "TEST FAILURE: expected exactly one partition-A rw remount" >&2
  exit 1
}

if grep -Eq \
  '^[[:space:]]*(mkfs|wipefs|blkdiscard|fw_setenv|parted|fdisk)([[:space:]]|$)|dd[[:space:]].*of=|sfdisk[[:space:]].*(--append|--delete|--move-data)' \
  "$INSTALLER"; then
  echo "TEST FAILURE: installer contains an out-of-scope destructive primitive" >&2
  exit 1
fi

if grep -Eq \
  'mount[[:space:]].*remount,rw.*([$]P2|[$]P3|[$]P4|CAGE_MOUNT|STAGE_MOUNT)' \
  "$INSTALLER"; then
  echo "TEST FAILURE: installer can remount a non-p1 clone filesystem rw" >&2
  exit 1
fi

require_order '  blockdev --setrw "$TARGET"' \
  '    blockdev --setro "$mask_path"'
require_order '    blockdev --setro "$mask_path"' \
  '  blockdev --setrw "$P1"'
require_order '  blockdev --setrw "$P1"' \
  '  mount -o remount,rw "$MOUNT_A"'
require_order '  mount -o remount,rw "$MOUNT_A"' \
  '  install_atomic "$CAPTURE_RUNTIME_SOURCE" "$runtime" 0755'
require_order '  install_atomic "$CAPTURE_UNIT_SOURCE" "$unit" 0644' \
  '  unlink "$backup_wants"'
require_order '  unlink "$backup_wants"' \
  '  ln -s ../pod3-emmc-hardware-capture.service "$capture_wants"'
require_order '  touch "$audit_dir/CONTENT_VERIFIED_BEFORE_RELOCK"' \
  '  mount -o remount,ro,noload "$MOUNT_A"'
require_order '  mount -o remount,ro,noload "$MOUNT_A"' \
  '  blockdev --setro "$P1"'
require_order '  blockdev --setro "$P1"' \
  '  blockdev --setro "$TARGET"'
require_order '  blockdev --setro "$TARGET"' \
  '  validate_target'

echo "PASS: Stage A installer clone identity and bounded-write invariants"
