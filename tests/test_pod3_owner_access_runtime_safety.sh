#!/usr/bin/env bash
# shellcheck disable=SC1003,SC2016
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME="$REPO_ROOT/scripts/run_pod3_owner_access.sh"

fail() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

require_line() {
  grep -Fqx "$1" "$RUNTIME" \
    || fail "missing runtime invariant: $1"
}

line_number() {
  local text="$1"
  local matches=()
  mapfile -t matches < <(grep -Fnx "$text" "$RUNTIME" | cut -d: -f1)
  [[ "${#matches[@]}" -eq 1 ]] \
    || fail "expected exactly one ordered line: $text"
  printf '%s\n' "${matches[0]}"
}

require_order() {
  local earlier later
  earlier="$(line_number "$1")"
  later="$(line_number "$2")"
  (( earlier < later )) \
    || fail "unsafe runtime order: $1 / $2"
}

bash -n "$RUNTIME"

if grep -Eq '__[A-Z0-9_]+__|TODO|FIXME' "$RUNTIME"; then
  fail "runtime contains an unresolved placeholder"
fi

require_line 'STAGE_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"'
require_line 'STAGE_PARTUUID="51a45943-04"'
require_line 'EMMC_USER_BYTES="15634268160"'
require_line 'EMMC_P1_UUID="3ee3b02d-7858-4c4e-ba41-65e8446e130f"'
require_line 'EMMC_P2_UUID="8c6db418-6b7b-40f5-ad9b-ced22abe83d2"'
require_line 'EMMC_P3_UUID="0be31aa5-6f1e-4ae3-b9bb-f100ddfc82fe"'
require_line 'BACKUP_IMAGE_SHA256="6d38ab90499de5e144d5bc1d4839bb5a675791010bf49670c5c2ab0863e46783"'
require_line 'STAGE_A_EXTCSD_SHA256="55cb4a37dd7cb5d851f25399c6c8733aa50657f4035c3cb55a6e43ffcb138d13"'
require_line 'STAGE_A_BOOT_SHA256="bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8"'
require_line "  grep -qx 'partition_config_hex=0x00' \"\$stage_a_dir/ext_csd-summary.txt\" \\"
require_line '  mv -T "$ARM_FILE" "$CONSUMED_FILE" \'
require_line '  rm "$OWNER_WANTS" || fail "failed to disable owner-access oneshot"'
require_line '  set_ro "$P3"'
require_line '  assert_boot_region "$BOOT0" boot0'
require_line '  assert_boot_region "$BOOT1" boot1'
require_line '  CHANGED_SLOTS+=("$slot")'
require_line '  require_effective_sshd_value "$effective" authenticationmethods "publickey"'
require_line "  grep -Fq '(root) NOPASSWD: ALL' \"\$sudo_effective\" \\"
require_line "  grep -q '^path=/etc/NetworkManager/system-connections/\$' \\"
require_line '    printf '\''p3_write_attempted=no\n'\'''
require_line '    printf '\''force_ro_cleared=no\n'\'''
require_line '    printf '\''raw_device_write_attempted=no\n'\'''
require_line '  process_slot A'
require_line '  process_slot B'

if grep -Eq \
  '^[[:space:]]*(mkfs([.]|[[:space:]])|wipefs|blkdiscard|fw_setenv|parted|fdisk|sfdisk)([[:space:]]|$)|dd[[:space:]].*of=' \
  "$RUNTIME"; then
  fail "runtime contains an out-of-scope destructive primitive"
fi

if grep -Eq \
  '(>[[:space:]]*"?[^[:space:]"]*force_ro|tee[[:space:]].*force_ro)' \
  "$RUNTIME"; then
  fail "runtime contains a boot-region force_ro write path"
fi

if grep -Eq \
  '(mount|e2fsck)[^\n]*([$]P3|mmcblk[^[:space:]]*p3)' \
  "$RUNTIME"; then
  fail "runtime contains a mount/fsck path to eMMC p3"
fi

mapfile -t direct_setrw < <(
  grep -E '^[[:space:]]*(if[[:space:]]+)?blockdev[[:space:]]+--setrw' "$RUNTIME"
)
[[ "${#direct_setrw[@]}" -eq 3 ]] \
  || fail "unexpected number of direct BLKROSET write-window calls"
[[ "${direct_setrw[0]}" == '  blockdev --setrw "$device" || fail "failed to set writable: $device"' ]] \
  || fail "generic set_rw helper changed unexpectedly"
[[ "${direct_setrw[1]}" == '  if blockdev --setrw "$EMMC" \' ]] \
  || fail "rollback parent write gate changed unexpectedly"
[[ "${direct_setrw[2]}" == '    blockdev --setrw "$CURRENT_PART" || rc=1' ]] \
  || fail "rollback slot write gate changed unexpectedly"

mapfile -t set_rw_calls < <(
  grep -E '^[[:space:]]*set_rw[[:space:]]' "$RUNTIME"
)
[[ "${#set_rw_calls[@]}" -eq 2 ]] \
  || fail "unexpected number of set_rw helper callers"
[[ "${set_rw_calls[0]}" == '  set_rw "$EMMC"' ]] \
  || fail "normal parent write gate is not the selected eMMC"
[[ "${set_rw_calls[1]}" == '  set_rw "$CURRENT_PART"' ]] \
  || fail "normal slot write gate is not the selected current slot"

require_order '  parse_arm' '  mount_stage'
require_order '  mount_stage' '  consume_arm'
require_order '  consume_arm' '  find_and_lock_emmc'
require_order '  verify_backup_gate' \
  '  log "capturing both fixed-path rollback sets before any eMMC write"'
require_order '  snapshot_slot B' \
  '  log "opening bounded eMMC parent write window"'
require_order '  set_parent_writable' '  process_slot A'
require_order '  process_slot A' '  process_slot B'
require_order '  process_slot B' '  POLICY_COMMITTED=1'
require_order '  POLICY_COMMITTED=1' \
  '  lock_all_emmc || fail "final eMMC relock verification failed"'
require_order '  lock_all_emmc || fail "final eMMC relock verification failed"' \
  '  write_completion'
require_order '  write_completion' '  RUN_COMPLETE=1'

echo "PASS: owner-access runtime write boundaries and ordering invariants"
