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
    "$TEST_DIR/bad-diff.txt" "$TEST_DIR/wrong-start-diff.txt" \
    "$TEST_DIR/cleanup-failure.txt"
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

# Seed all 440 bootstrap bytes with non-zero data. This makes the mock capable
# of detecting an sfdisk implementation that preserves the table but clobbers
# bootstrap code.
LC_ALL=C dd if=/dev/zero bs=440 count=1 status=none \
  | LC_ALL=C tr '\000' '\245' \
  | dd of="$TEST_DIR/disk.img" bs=440 count=1 iflag=fullblock \
      conv=notrunc status=none

TARGET="$TEST_DIR/disk.img"
validate_mbr_header
validate_partition_table_shape pre
dd if="$TARGET" of="$TEST_DIR/mbr-before.bin" bs=512 count=1 \
  iflag=fullblock status=none
bootstrap_before="$(
  dd if="$TARGET" bs=440 count=1 iflag=fullblock status=none \
    | sha256sum | awk '{print $1}'
)"
nonzero_before="$(
  od -v -An -tu1 -N 440 "$TARGET" \
    | awk '{ for (i = 1; i <= NF; i++) if ($i != 0) n++ } END { print n + 0 }'
)"
[[ "$nonzero_before" == "440" ]] \
  || fail_test "synthetic MBR bootstrap was not seeded with non-zero bytes"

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
bootstrap_after="$(
  dd if="$TARGET" bs=440 count=1 iflag=fullblock status=none \
    | sha256sum | awk '{print $1}'
)"
nonzero_after="$(
  od -v -An -tu1 -N 440 "$TARGET" \
    | awk '{ for (i = 1; i <= NF; i++) if ($i != 0) n++ } END { print n + 0 }'
)"
[[ "$bootstrap_after" == "$bootstrap_before" && "$nonzero_after" == "$nonzero_before" ]] \
  || fail_test "sfdisk changed the non-zero MBR bootstrap"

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

target_relock_line="$(
  grep -nF 'blockdev --setro "$TARGET"' \
    "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
    | tail -n 1 | cut -d: -f1
)"
post_table_gate_line="$(
  grep -nF 'validate_partition_table_shape post' \
    "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
    | head -n 1 | cut -d: -f1
)"
stage_write_line="$(
  grep -nF 'blockdev --setrw "$stage_part"' \
    "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
    | cut -d: -f1
)"
[[ -n "$target_relock_line" && -n "$post_table_gate_line" \
  && "$target_relock_line" -eq "$((post_table_gate_line + 1))" ]] \
  || fail_test "whole clone disk is not re-locked immediately after the table gate"
[[ -n "$stage_write_line" \
  && "$target_relock_line" -lt "$stage_write_line" ]] \
  || fail_test "whole clone disk is not re-locked before partition-4 write access"
grep -Fq 'whole clone disk did not become kernel read-only after the partition-table write' \
  "$REPO_ROOT/scripts/prepare_oncard_backup_partition.sh" \
  || fail_test "whole clone disk read-only verification is missing"

set +e
(
  ARCHIVE_WRITABLE=1
  TARGET_WRITE_ENABLED=1
  STAGE_TEMP_MOUNT=""
  STAGE_TEMP_MOUNTED=0
  archive_end_write() { return 1; }
  set_clone_readonly() { return 1; }
  cleanup
) >"$TEST_DIR/cleanup-failure.txt" 2>&1
cleanup_rc=$?
set -e
[[ "$cleanup_rc" -ne 0 ]] \
  || fail_test "cleanup failures did not force a non-zero exit"
grep -Fq 'CRITICAL: archive cleanup did not return' \
  "$TEST_DIR/cleanup-failure.txt" \
  || fail_test "archive cleanup failure was not reported loudly"
grep -Fq 'CRITICAL: clone cleanup did not return' \
  "$TEST_DIR/cleanup-failure.txt" \
  || fail_test "clone cleanup failure was not reported loudly"

echo "PASS: on-card backup arithmetic and MBR byte-scope tests"
