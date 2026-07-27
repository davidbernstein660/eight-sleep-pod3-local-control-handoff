#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME="$REPO_ROOT/scripts/capture_emmc_hardware_regions.sh"
HELPER="$REPO_ROOT/scripts/read_mmc_extcsd.py"
UNIT="$REPO_ROOT/recovery/pod3-emmc-hardware-capture.service"

bash -n "$RUNTIME"
python3 -m py_compile "$HELPER"

require_runtime_line() {
  grep -Fqx "$1" "$RUNTIME" || {
    echo "TEST FAILURE: missing runtime invariant: $1" >&2
    exit 1
  }
}

require_runtime_text() {
  grep -Fq "$1" "$RUNTIME" || {
    echo "TEST FAILURE: missing runtime safety text: $1" >&2
    exit 1
  }
}

require_unit_line() {
  grep -Fqx "$1" "$UNIT" || {
    echo "TEST FAILURE: missing unit invariant: $1" >&2
    exit 1
  }
}

line_number() {
  local text="$1"
  local matches=()
  mapfile -t matches < <(grep -Fnx "$text" "$RUNTIME" | cut -d: -f1)
  [[ "${#matches[@]}" -eq 1 ]] || {
    echo "TEST FAILURE: expected one ordered runtime line: $text" >&2
    exit 1
  }
  printf '%s\n' "${matches[0]}"
}

require_order() {
  local earlier="$1"
  local later="$2"
  local earlier_line later_line
  earlier_line="$(line_number "$earlier")"
  later_line="$(line_number "$later")"
  (( earlier_line < later_line )) || {
    echo "TEST FAILURE: runtime order is unsafe: $earlier / $later" >&2
    exit 1
  }
}

require_runtime_line 'STAGE_LABEL="POD3STAGE"'
require_runtime_line 'STAGE_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"'
require_runtime_line 'STAGE_PARTUUID="51a45943-04"'
require_runtime_line 'STAGE_MARKER="POD3_ONCARD_STAGE_TARGET_OK"'
require_runtime_line 'STAGE_PARTITION_NUMBER="4"'
require_runtime_line 'STAGE_PARTITION_START_SECTORS="26505216"'
require_runtime_line 'STAGE_PARTITION_SECTORS="98230272"'
require_runtime_line 'STAGE_PARTITION_BYTES="50293899264"'
require_runtime_line 'RECOVERY_DISK_BYTES="63864569856"'
require_runtime_line 'EMMC_USER_BYTES="15634268160"'
require_runtime_line 'EMMC_USER_SECTORS="30535680"'
require_runtime_line 'EMMC_BOOT_BYTES="4194304"'
require_runtime_line 'EMMC_BOOT_SECTORS="8192"'
require_runtime_line 'EMMC_RPMB_BYTES="4194304"'
require_runtime_line 'EXTCSD_HELPER="/opt/eight-local/bin/read_mmc_extcsd.py"'
require_runtime_line 'EXTCSD_HELPER_SHA256="caa6cb2d31dd95c1a917f372cafabf8ce447c730f57092be05580f663b5c9499"'
require_runtime_line 'CAPTURE_REQUIRED_FREE_BYTES="33554432"'

require_runtime_text '[[ "$EMMC" != "$STAGE_DISK" ]]'
require_runtime_text 'eMMC candidate unexpectedly has partition 4'
require_runtime_text 'assert_emmc_unmounted "$EMMC"'
require_runtime_text 'assert_mmc_hardware_region_identity \'
require_runtime_text '"$EMMC" "$device" "$expected_suffix" "/sys/block"'
require_runtime_text '[[ "$region_sysfs" == "$emmc_sysfs/$region_name" ]]'
require_runtime_text '[[ "$region_device" == "$emmc_sysfs" ]]'
require_runtime_text '[[ "$card_type" == "MMC" ]]'
require_runtime_text 'force_ro_value="$(tr -d '\''[:space:]'\'' < "$force_ro_file")"'
require_runtime_text '[[ "$force_ro_value" == "1" ]]'
require_runtime_text 'lock_block_device_readonly "$device"'
require_runtime_text '"$EXTCSD_HELPER" --device "$EMMC" --output "$raw"'
require_runtime_text '[[ "$helper_hash" == "$EXTCSD_HELPER_SHA256" ]]'
require_runtime_text 'EXT_CSD source reread hash mismatch'
require_runtime_text 'cmp -s "$raw" "$reread_raw"'
require_runtime_text 'dd if="$device" bs=1M iflag=fullblock count=4 status=none > "$tmp"'
require_runtime_text 'source_reread_sha256=%s'
require_runtime_text 'rpmb_capture=not-attempted-authenticated-region'
require_runtime_text 'verify_emmc_regions_still_readonly'
require_runtime_text 'force_ro_verified_before_after=yes'
require_runtime_text 'emmc_storage_write_command_present=no'
require_runtime_text 'write_status_file "STATUS_SUCCESS" "success" "0"'

require_order '  mount_stage_target' '  find_emmc_candidate'
require_order '  find_emmc_candidate' '  assert_emmc_unmounted "$EMMC"'
require_order '  assert_emmc_unmounted "$EMMC"' '  resolve_and_lock_emmc_regions'
require_order '    assert_mmc_hardware_region_identity \' \
  '    [[ "$sectors" == "$EMMC_BOOT_SECTORS" ]] \'
require_order '  resolve_and_lock_emmc_regions' '  capture_extcsd'
require_order '  capture_extcsd' '  capture_boot_region "$BOOT0" "boot0"'
require_order '  capture_boot_region "$BOOT1" "boot1"' '  verify_emmc_regions_still_readonly'
require_order '  verify_emmc_regions_still_readonly' '  write_completion_manifest'
require_order '  write_completion_manifest' '  RUN_COMPLETE=1'

if grep -Eq \
  '(^|[[:space:]])(mkfs|wipefs|blkdiscard|fw_setenv)([[:space:]]|$)|dd[[:space:]].*of=|blockdev[[:space:]]+--setrw' \
  "$RUNTIME"; then
  echo "TEST FAILURE: capture runtime contains a forbidden write primitive" >&2
  exit 1
fi

if grep -Eq 'force_ro[^<]*>|>[^\n]*force_ro' "$RUNTIME"; then
  echo "TEST FAILURE: capture runtime may write a force_ro attribute" >&2
  exit 1
fi

rw_mounts="$(grep -Ec 'mount[[:space:]]+-o[[:space:]]+rw' "$RUNTIME")"
if [[ "$rw_mounts" -ne 1 ]]; then
  echo "TEST FAILURE: expected exactly one rw mount, found $rw_mounts" >&2
  exit 1
fi
require_runtime_text 'mount -o rw "$STAGE_PART" "$MOUNT_DIR"'

require_unit_line 'ExecStart=/opt/eight-local/bin/capture_emmc_hardware_regions.sh'
require_unit_line 'TimeoutStartSec=infinity'
require_unit_line 'WantedBy=multi-user.target'
require_unit_line 'Wants=systemd-udev-settle.service network-pre.target'
require_unit_line 'Before=network-pre.target network.target systemd-networkd.service variscite-wifi.service wpa_supplicant.service factory-reset.service'

if grep -Eq '^Before=.*\.socket([[:space:]]|$)' "$UNIT"; then
  echo "TEST FAILURE: capture unit orders itself before a socket unit and may form a default-dependency cycle" >&2
  exit 1
fi

if grep -Eq '^ExecStart=.*(--execute|--write|--setrw)' "$UNIT"; then
  echo "TEST FAILURE: capture unit invokes a write-capable mode" >&2
  exit 1
fi

echo "PASS: hardware-region capture identity and no-eMMC-write invariants"
