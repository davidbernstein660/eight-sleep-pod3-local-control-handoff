#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../scripts/prepare_oncard_backup_partition.sh
source "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh"

TEST_DIR="$(mktemp -d)"
cleanup_test() {
  rm -f "$TEST_DIR/disk.img" "$TEST_DIR/pre.sfdisk" \
    "$TEST_DIR/post.sfdisk" "$TEST_DIR/mbr-before.bin" \
    "$TEST_DIR/mbr-after.bin" "$TEST_DIR/mbr-bad.bin" \
    "$TEST_DIR/mbr-wrong-start.bin" "$TEST_DIR/diff.txt" \
    "$TEST_DIR/bad-diff.txt" "$TEST_DIR/wrong-start-diff.txt"
  rmdir "$TEST_DIR"
}
trap cleanup_test EXIT

fail_test() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

[[ "$((P4_START_SECTORS * SECTOR_BYTES))" == "$PREFIX_BYTES" ]] \
  || fail_test "prefix byte arithmetic"
[[ "$((PREFIX_BLOCK_BYTES * PREFIX_BLOCK_COUNT))" == "$PREFIX_BYTES" ]] \
  || fail_test "prefix dd block arithmetic"
[[ "$((P4_SIZE_SECTORS * SECTOR_BYTES))" == "$P4_BYTES" ]] \
  || fail_test "partition-4 byte arithmetic"
[[ "$((P4_START_SECTORS + P4_SIZE_SECTORS))" == "$((CLONE_DISK_BYTES / SECTOR_BYTES))" ]] \
  || fail_test "partition-4 end does not equal clone end"

truncate -s "$CLONE_DISK_BYTES" "$TEST_DIR/disk.img"
cat > "$TEST_DIR/pre.sfdisk" <<EOF
label: dos
label-id: $CLONE_MBR_ID
device: $TEST_DIR/disk.img
unit: sectors
sector-size: $SECTOR_BYTES

$TEST_DIR/disk.img1 : start=$P1_START_SECTORS, size=$P1_SIZE_SECTORS, type=83
$TEST_DIR/disk.img2 : start=$P2_START_SECTORS, size=$P2_SIZE_SECTORS, type=83
$TEST_DIR/disk.img3 : start=$P3_START_SECTORS, size=$P3_SIZE_SECTORS, type=83
EOF
sfdisk "$TEST_DIR/disk.img" < "$TEST_DIR/pre.sfdisk" >/dev/null

TARGET="$TEST_DIR/disk.img"
validate_mbr_header
validate_partition_table_shape pre
dd if="$TARGET" of="$TEST_DIR/mbr-before.bin" bs=512 count=1 \
  iflag=fullblock status=none

sfdisk -d "$TARGET" > "$TEST_DIR/post.sfdisk"
printf '%s\n' \
  "$TEST_DIR/disk.img4 : start=$P4_START_SECTORS, size=$P4_SIZE_SECTORS, type=83" \
  >> "$TEST_DIR/post.sfdisk"
sfdisk "$TARGET" < "$TEST_DIR/post.sfdisk" >/dev/null

validate_mbr_header
validate_partition_table_shape post
dd if="$TARGET" of="$TEST_DIR/mbr-after.bin" bs=512 count=1 \
  iflag=fullblock status=none
verify_mbr_change_scope "$TEST_DIR/mbr-before.bin" \
  "$TEST_DIR/mbr-after.bin" "$TEST_DIR/diff.txt"

cp "$TEST_DIR/mbr-after.bin" "$TEST_DIR/mbr-bad.bin"
printf '\001' | dd of="$TEST_DIR/mbr-bad.bin" bs=1 seek=100 \
  conv=notrunc status=none
if (verify_mbr_change_scope "$TEST_DIR/mbr-before.bin" \
  "$TEST_DIR/mbr-bad.bin" "$TEST_DIR/bad-diff.txt" >/dev/null 2>&1); then
  fail_test "out-of-scope MBR mutation was accepted"
fi

cp "$TEST_DIR/mbr-after.bin" "$TEST_DIR/mbr-wrong-start.bin"
printf '\001' | dd of="$TEST_DIR/mbr-wrong-start.bin" bs=1 seek=502 \
  conv=notrunc status=none
if (verify_mbr_change_scope "$TEST_DIR/mbr-before.bin" \
  "$TEST_DIR/mbr-wrong-start.bin" "$TEST_DIR/wrong-start-diff.txt" \
  >/dev/null 2>&1); then
  fail_test "wrong partition-4 start LBA was accepted"
fi

grep -Fq 'validate_prefix_rescue' \
  "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
  || fail_test "create-stage no longer requires prefix validation"
grep -Fq '[[ "$CONFIRM_PARTITION_BYTES" == "$stage_bytes" ]]' \
  "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
  || fail_test "pre-mkfs operator byte confirmation is missing"
grep -Fq 'mkfs.ext4 -F -L "$STAGE_LABEL" -U "$STAGE_UUID" "$stage_part"' \
  "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
  || fail_test "mkfs is not pinned to the resolved stage partition variable"
if grep -Eq 'mkfs\.ext4.*"\$TARGET"' \
  "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh"; then
  fail_test "mkfs can target the whole clone disk"
fi

echo "PASS: on-card backup arithmetic and MBR byte-scope tests"
