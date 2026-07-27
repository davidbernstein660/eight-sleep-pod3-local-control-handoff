#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME="$REPO_ROOT/scripts/capture_emmc_hardware_regions.sh"
TEST_DIR="$(mktemp -d)"

cleanup() {
  find "$TEST_DIR" -depth -delete
}
trap cleanup EXIT

fail_test() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

function_source="$(
  awk '
    /^assert_mmc_hardware_region_identity\(\) \{$/ { emit=1 }
    emit { print }
    emit && /^}$/ { exit }
  ' "$RUNTIME"
)"
[[ -n "$function_source" ]] \
  || fail_test "could not extract hardware-region identity function"

# The production function calls fail(), whose real implementation exits.
# Preserve that behavior in each isolated fixture test.
fail() {
  echo "fixture rejection: $*" >&2
  exit 97
}
eval "$function_source"

sys_block="$TEST_DIR/sys/block"
card_hw="$TEST_DIR/sys/devices/platform/mmc_host/mmc2/mmc2:0001"
card_disk="$card_hw/block/mmcblk2"
other_hw="$TEST_DIR/sys/devices/platform/mmc_host/mmc3/mmc3:0001"
other_disk="$other_hw/block/mmcblk3"

mkdir -p \
  "$sys_block" \
  "$card_disk/mmcblk2boot0" \
  "$card_disk/mmcblk2boot1" \
  "$other_disk/mmcblk3boot0"
printf '%s\n' "MMC" > "$card_hw/type"
printf '%s\n' "MMC" > "$other_hw/type"

ln -s "$card_disk" "$sys_block/mmcblk2"
ln -s "$card_disk/mmcblk2boot0" "$sys_block/mmcblk2boot0"
ln -s "$card_disk/mmcblk2boot1" "$sys_block/mmcblk2boot1"
ln -s ../.. "$card_disk/device"
ln -s .. "$card_disk/mmcblk2boot0/device"
ln -s .. "$card_disk/mmcblk2boot1/device"

assert_mmc_hardware_region_identity \
  /dev/mmcblk2 /dev/mmcblk2boot0 boot0 "$sys_block"
assert_mmc_hardware_region_identity \
  /dev/mmcblk2 /dev/mmcblk2boot1 boot1 "$sys_block"

expect_rejection() {
  local description="$1"
  shift
  if ( "$@" >/dev/null 2>&1 ); then
    fail_test "unsafe fixture was accepted: $description"
  fi
}

expect_rejection "wrong documented suffix" \
  assert_mmc_hardware_region_identity \
  /dev/mmcblk2 /dev/mmcblk2boot0 boot1 "$sys_block"

unlink "$card_disk/mmcblk2boot0/device"
ln -s "$other_disk" "$card_disk/mmcblk2boot0/device"
expect_rejection "device link resolves to another eMMC" \
  assert_mmc_hardware_region_identity \
  /dev/mmcblk2 /dev/mmcblk2boot0 boot0 "$sys_block"
unlink "$card_disk/mmcblk2boot0/device"
ln -s .. "$card_disk/mmcblk2boot0/device"

unlink "$sys_block/mmcblk2boot0"
ln -s "$other_disk/mmcblk3boot0" "$sys_block/mmcblk2boot0"
expect_rejection "hardware region is not nested under selected eMMC" \
  assert_mmc_hardware_region_identity \
  /dev/mmcblk2 /dev/mmcblk2boot0 boot0 "$sys_block"
unlink "$sys_block/mmcblk2boot0"
ln -s "$card_disk/mmcblk2boot0" "$sys_block/mmcblk2boot0"

printf '%s\n' "SD" > "$card_hw/type"
expect_rejection "selected card type is not MMC" \
  assert_mmc_hardware_region_identity \
  /dev/mmcblk2 /dev/mmcblk2boot0 boot0 "$sys_block"

echo "PASS: MMC hardware-region sysfs identity fixtures"
