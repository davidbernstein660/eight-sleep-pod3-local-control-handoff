#!/usr/bin/env bash
# shellcheck disable=SC1003,SC2016
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOL="$REPO_ROOT/scripts/prepare_pod3_normal_boot_carrier.sh"

fail() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

require_line() {
  grep -Fqx "$1" "$TOOL" || fail "missing invariant: $1"
}

line_number() {
  local text="$1" occurrence="${2:-1}"
  local line
  line="$(
    grep -Fnx "$text" "$TOOL" \
      | sed -n "${occurrence}p" \
      | cut -d: -f1
  )"
  [[ -n "$line" ]] || fail "ordered line not found: $text"
  printf '%s\n' "$line"
}

bash -n "$TOOL"
shellcheck -x "$TOOL"

if grep -Eq '__[A-Z0-9_]+__|TODO|FIXME' "$TOOL"; then
  fail "tool contains an unresolved placeholder"
fi

require_line 'ORIGINAL_DISK_BYTES="15931539456"'
require_line 'MODIFIED_DISK_BYTES="63864569856"'
require_line 'ENV_OFFSET_BYTES="4194304"'
require_line 'ENV_BLOCK_BYTES="4096"'
require_line 'P1_START_BYTES="8388608"'
require_line 'ORIGINAL_SECTOR0_SHA256="b1a8bbfbcfa5f342cd06ac2e77ab64d0958f29d502571b7a35d80c11f78c542b"'
require_line 'MODIFIED_SECTOR0_SHA256="43f5cd106e1e6fe48e2638da755e78ca39b76eec17d00019373a3f343d59eb02"'
require_line 'NORMAL_ENV_SHA256="080ba98f5185cbbae92eb736e974d44f65febfd1730a82a525e991d2f56af92a"'
require_line 'RECOVERY_ENV_SHA256="bb24247e1807b62756068508c5a5bb710a3fe63ce45ea341ebba41796c8c9b4d"'
require_line 'ARCHIVE_UUID="426feb3a-3556-4579-875c-9604ca35f604"'
require_line 'require_original_absent'
require_line '  blockdev --setrw "$TARGET"'
require_line '    blockdev --setro "$device"'
require_line '  dd if="$SOURCE_ENV" of="$TARGET" bs="$ENV_BLOCK_BYTES" \'
require_line '    || die "last-moment target preimage check failed before write window"'
require_line '    || die "a byte before the environment range changed unexpectedly"'
require_line '    || die "a byte after the environment range changed unexpectedly"'
require_line 'archive_environment_blocks "$SOURCE_ENV" "$WORK_DIR/target-preimage.bin"'
require_line 'write_normal_environment "$WORK_DIR/immediate-preimage.bin" "$WORK_DIR/after.bin"'

setrw_target_count="$(
  grep -Fxc '  blockdev --setrw "$TARGET"' "$TOOL"
)"
[[ "$setrw_target_count" -eq 1 ]] \
  || fail "expected exactly one modified-clone parent write-window call"

raw_target_write_count="$(
  grep -Fxc '  dd if="$SOURCE_ENV" of="$TARGET" bs="$ENV_BLOCK_BYTES" \' "$TOOL"
)"
[[ "$raw_target_write_count" -eq 1 ]] \
  || fail "expected exactly one raw modified-clone write"

if grep -Eq \
  '^[[:space:]]*(mkfs([.]|[[:space:]])|wipefs|blkdiscard|fw_setenv|parted|fdisk)([[:space:]]|$)|sfdisk[[:space:]].*(--append|--delete|--move-data)' \
  "$TOOL"; then
  fail "tool contains an out-of-scope destructive primitive"
fi
if grep -Eq 'of="[$](P1|P2|P3|P4|ARCHIVE_DISK|ARCHIVE_PART)"' "$TOOL"; then
  fail "tool contains a raw write to a partition or archive device"
fi
if grep -Eq 'mount[[:space:]].*-o[[:space:]]+rw.*([$]P1|[$]P2|[$]P3|[$]P4)' \
  "$TOOL"; then
  fail "tool can mount a modified-clone filesystem read-write"
fi

preimage_gate_line="$(
  line_number '    || die "last-moment target preimage check failed before write window"'
)"
parent_open_line="$(line_number '  blockdev --setrw "$TARGET"')"
first_child_relock_line="$(
  grep -Fn '    blockdev --setro "$device"' "$TOOL" \
    | awk -F: -v start="$parent_open_line" '$1 > start {print $1; exit}'
)"
first_child_verify_line="$(
  grep -Fn '    [[ "$(blockdev --getro "$device")" == "1" ]] \' "$TOOL" \
    | awk -F: -v start="$parent_open_line" '$1 > start {print $1; exit}'
)"
raw_write_line="$(
  line_number '  dd if="$SOURCE_ENV" of="$TARGET" bs="$ENV_BLOCK_BYTES" \'
)"
[[ "$preimage_gate_line" -lt "$parent_open_line" \
  && "$parent_open_line" -lt "$first_child_relock_line" \
  && "$first_child_relock_line" -lt "$first_child_verify_line" \
  && "$first_child_verify_line" -lt "$raw_write_line" ]] \
  || fail "parent-open / child-relock / child-verify / raw-write order changed"

archive_line="$(
  line_number 'archive_environment_blocks "$SOURCE_ENV" "$WORK_DIR/target-preimage.bin"'
)"
second_original_absent_line="$(
  grep -Fnx 'require_original_absent' "$TOOL" | tail -n1 | cut -d: -f1
)"
write_call_line="$(
  line_number 'write_normal_environment "$WORK_DIR/immediate-preimage.bin" "$WORK_DIR/after.bin"'
)"
[[ "$archive_line" -lt "$second_original_absent_line" \
  && "$second_original_absent_line" -lt "$write_call_line" ]] \
  || fail "archive/original-absence/write ordering changed"

# Exercise the exact dd byte range and the same before/after scope checks on a
# disposable regular file. This does not bypass or invoke any production
# device-identity gate.
TEST_DIR="$(mktemp -d)"
cleanup_test() {
  rm -f "$TEST_DIR/disk-before.bin" "$TEST_DIR/disk-after.bin" \
    "$TEST_DIR/source.bin"
  rmdir "$TEST_DIR"
}
trap cleanup_test EXIT

dd if=/dev/zero of="$TEST_DIR/disk-before.bin" bs=1048576 count=8 status=none
dd if=/dev/zero bs=4096 count=1 status=none \
  | tr '\000' '\245' > "$TEST_DIR/source.bin"
cp "$TEST_DIR/disk-before.bin" "$TEST_DIR/disk-after.bin"
dd if="$TEST_DIR/source.bin" of="$TEST_DIR/disk-after.bin" bs=4096 \
  seek=1024 count=1 iflag=fullblock conv=notrunc,fsync status=none

cmp -n 4194304 "$TEST_DIR/disk-before.bin" "$TEST_DIR/disk-after.bin" \
  || fail "disposable write changed bytes before 0x400000"
cmp -i 4198400:4198400 \
  "$TEST_DIR/disk-before.bin" "$TEST_DIR/disk-after.bin" \
  || fail "disposable write changed bytes after 0x401000"
dd if="$TEST_DIR/disk-after.bin" of="$TEST_DIR/extracted.bin" bs=4096 \
  skip=1024 count=1 iflag=fullblock status=none
cmp -s "$TEST_DIR/source.bin" "$TEST_DIR/extracted.bin" \
  || fail "disposable 4 KiB postimage differs from source"
rm -f "$TEST_DIR/extracted.bin"

echo "PASS: normal-boot carrier exact-range and ordering invariants"
