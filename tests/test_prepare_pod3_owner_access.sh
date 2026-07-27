#!/usr/bin/env bash
# shellcheck disable=SC1003,SC2016
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALLER="$REPO_ROOT/scripts/prepare_pod3_owner_access.sh"

fail() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

require_line() {
  grep -Fqx "$1" "$INSTALLER" \
    || fail "missing installer invariant: $1"
}

line_number() {
  local text="$1"
  local matches=()
  mapfile -t matches < <(grep -Fnx "$text" "$INSTALLER" | cut -d: -f1)
  [[ "${#matches[@]}" -eq 1 ]] \
    || fail "expected exactly one ordered installer line: $text"
  printf '%s\n' "${matches[0]}"
}

require_order() {
  local earlier later
  earlier="$(line_number "$1")"
  later="$(line_number "$2")"
  (( earlier < later )) \
    || fail "unsafe installer order: $1 / $2"
}

bash -n "$INSTALLER"
if grep -Eq '__[A-Z0-9_]+__|TODO|FIXME' "$INSTALLER"; then
  fail "installer contains an unresolved placeholder"
fi

require_line 'EXECUTE=0'
require_line 'ACK=0'
require_line 'CLONE_DISK_BYTES="63864569856"'
require_line 'CLONE_DISK_ID="0x51a45943"'
require_line 'P1_UUID="83f23f83-4434-403f-9c23-978a11d92701"'
require_line 'P2_UUID="87346857-ec71-4c82-a76a-f006435fda24"'
require_line 'P3_UUID="ef342582-9025-463a-ad78-65f588bbbf65"'
require_line 'P4_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"'
require_line 'P4_PARTUUID="51a45943-04"'
require_line 'SECTOR0_SHA256="43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02"'
require_line 'SAFE_FSTAB_SHA256="9137dfc5e6039197322e7c2008394f80e4a04ee5668d0edcf51a5565bd2b09b8"'
require_line 'BACKUP_IMAGE_SHA256="6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783"'
require_line 'STAGE_A_EXTCSD_SHA256="55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13"'
require_line 'RECOVERY_BASH_SHA256="2200e70f022352db2acfde2224845af08788f81a241d39547e4e7004c1b31c90"'
require_line '  die "--execute requires --i-understand-this-writes-to-clone"'
require_line '  [[ ",$options," == *,ro,* && ",$options," == *,norecovery,* ]] \'
require_line '  [[ -z "$mounted_p2" ]] || die "clone partition B must remain unmounted"'
require_line '  grep -qx '\''partition_config_hex=0x00'\'' "$stage_a/ext_csd-summary.txt" \'
require_line '  [[ "$(stat -c %a "$WIFI_PROFILE")" =~ ^[0-7]00$ ]] \'
require_line '      echo "CRITICAL: owner wants remains armed after a post-relock failure; do not boot" >&2'
require_line '  validate_owner_top_level "$STAGED_OWNER_ROOT" ARMED'
require_line '  validate_arm_record "$STAGED_OWNER_ROOT/ARMED" "$MODE" "$STAGED_OWNER_ROOT"'
require_line '  ln -s "$OWNER_WANTS_TARGET" "$OWNER_WANTS"'
require_line '  OWNER_WANTS_CREATED_BY_US=1'
require_line '  INSTALL_COMMITTED=1'

for unit in \
  factory-reset.service \
  variscite-wifi.service \
  systemd-networkd.service \
  systemd-networkd.socket \
  dbus-org.freedesktop.network1.service \
  wpa_supplicant.service \
  sshd.socket \
  variscite-bt.service \
  bluetooth.service \
  bluetooth.target \
  dbus-org.bluez.service \
  bluez-alsa.service \
  obex.service \
  systemd-resolved.service \
  dbus-org.freedesktop.resolve1.service; do
  grep -Fqx "  $unit" "$INSTALLER" \
    || fail "missing recovery system mask: $unit"
done

if grep -Eq \
  '^[[:space:]]*(mkfs([.]|[[:space:]])|wipefs|blkdiscard|fw_setenv|parted|fdisk)([[:space:]]|$)|dd[[:space:]].*of=|sfdisk[[:space:]].*(--append|--delete|--move-data)' \
  "$INSTALLER"; then
  fail "installer contains an out-of-scope destructive primitive"
fi

mapfile -t setrw_lines < <(
  grep -E '^[[:space:]]*blockdev[[:space:]]+--setrw' "$INSTALLER"
)
[[ "${#setrw_lines[@]}" -eq 2 ]] \
  || fail "unexpected number of clone write-window calls"
[[ "${setrw_lines[0]}" == '  blockdev --setrw "$TARGET"' ]] \
  || fail "whole-clone write gate changed"
[[ "${setrw_lines[1]}" == '  blockdev --setrw "$P1"' ]] \
  || fail "partition write gate is not exact clone p1"

rw_mounts="$(
  grep -Ec '^[[:space:]]*mount[[:space:]]+-o[[:space:]]+remount,rw[[:space:]]+"[$]MOUNT_A"$' \
    "$INSTALLER"
)"
[[ "$rw_mounts" -eq 1 ]] \
  || fail "installer does not have exactly one p1 rw remount"
if grep -Eq \
  'mount[[:space:]].*remount,rw.*([$]P2|[$]P3|[$]P4|CAGE_MOUNT|STAGE_MOUNT)' \
  "$INSTALLER"; then
  fail "installer can remount a non-p1 clone filesystem writable"
fi

require_order '  blockdev --setrw "$P1"' \
  '  mount -o remount,rw "$MOUNT_A"'
require_order '  record_before_evidence "$state"' \
  '  stage_owner_tree'
require_order '    unlink "$CAPTURE_WANTS"' \
  '  apply_recovery_masks'
require_order '  apply_recovery_masks' \
  '  install_atomic "$UNIT_SOURCE" "$OWNER_UNIT" 0644'
require_order '  mv -T "$STAGED_OWNER_ROOT" "$OWNER_ROOT"' \
  '  ln -s "$OWNER_WANTS_TARGET" "$OWNER_WANTS"'
require_order '  touch "$AUDIT_DIR/CONTENT_VERIFIED_BEFORE_RELOCK"' \
  '  mount -o remount,ro,noload "$MOUNT_A"'
require_order 'validate_prerequisite_artifacts' 'apply_changes "$STATE"'

target_rw_line="$(line_number '  blockdev --setrw "$TARGET"')"
p1_rw_line="$(line_number '  blockdev --setrw "$P1"')"
first_protected_lock="$(
  grep -Fnx '    blockdev --setro "$device"' "$INSTALLER" \
    | head -n1 | cut -d: -f1
)"
[[ "$target_rw_line" -lt "$first_protected_lock" \
  && "$first_protected_lock" -lt "$p1_rw_line" ]] \
  || fail "non-p1 locks do not bound the parent/p1 write-window opening"

activation_line="$(line_number '  ln -s "$OWNER_WANTS_TARGET" "$OWNER_WANTS"')"
first_installed_validation="$(
  grep -Fnx '  validate_installed_state' "$INSTALLER" \
    | head -n1 | cut -d: -f1
)"
[[ "$activation_line" -lt "$first_installed_validation" ]] \
  || fail "activation is not followed by installed-state validation"

final_p1_lock="$(line_number '  blockdev --setro "$P1"')"
final_parent_lock="$(line_number '  blockdev --setro "$TARGET"')"
[[ "$final_p1_lock" -lt "$final_parent_lock" ]] \
  || fail "clone p1 is not relocked before the whole disk"
last_installed_validation="$(
  grep -Fnx '  validate_installed_state' "$INSTALLER" \
    | tail -n1 | cut -d: -f1
)"
commit_line="$(line_number '  INSTALL_COMMITTED=1')"
[[ "$last_installed_validation" -lt "$commit_line" ]] \
  || fail "installer marks committed before final read-only validation"

echo "PASS: owner-access installer identity, disarm, and p1-only write invariants"
