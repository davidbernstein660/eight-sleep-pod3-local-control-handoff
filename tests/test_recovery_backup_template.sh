#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_SCRIPT="$REPO_ROOT/scripts/prepare_recovery_sd_first_root.sh"
RENDERED="$(mktemp)"
trap 'rm -f "$RENDERED"' EXIT

awk '
  /^  cat <<'\''RECOVERY_SCRIPT'\''$/ { emit=1; next }
  /^RECOVERY_SCRIPT$/ { emit=0 }
  emit
' "$SOURCE_SCRIPT" > "$RENDERED"

bash -n "$RENDERED"

require_line() {
  grep -Fqx "$1" "$RENDERED" || {
    echo "TEST FAILURE: missing runtime invariant: $1" >&2
    exit 1
  }
}

require_text() {
  grep -Fq "$1" "$RENDERED" || {
    echo "TEST FAILURE: missing runtime safety text: $1" >&2
    exit 1
  }
}

require_line 'BACKUP_LABEL="POD3STAGE"'
require_line 'BACKUP_UUID="400554cb-10ab-446c-9100-cfcf327df0d9"'
require_line 'BACKUP_PARTUUID="51a45943-04"'
require_line 'BACKUP_MARKER="POD3_ONCARD_STAGE_TARGET_OK"'
require_line 'BACKUP_PARTITION_NUMBER="4"'
require_line 'BACKUP_PARTITION_START_SECTORS="26505216"'
require_line 'BACKUP_PARTITION_SECTORS="98230272"'
require_line 'BACKUP_PARTITION_BYTES="50293899264"'
require_line 'RECOVERY_DISK_BYTES="63864569856"'
require_text '[[ "$BACKUP_DISK" == "$root_disk" ]]'
require_text '[[ "$EMMC" != "$BACKUP_DISK" ]]'
require_text 'eMMC candidate unexpectedly has partition 4'
require_text 'partition_number_of "$BACKUP_PART"'
require_text 'partition_sysfs_value "$BACKUP_PART" start'
require_text 'partition_sysfs_value "$BACKUP_PART" size'
require_text 'partition_on_disk_by_number "$root_disk" "$BACKUP_PARTITION_NUMBER"'

if grep -Eq '(^|[[:space:]])(mkfs|wipefs|blkdiscard|fw_setenv)([[:space:]]|$)|dd[[:space:]].*of=|blockdev[[:space:]]+--setrw' "$RENDERED"; then
  echo "TEST FAILURE: rendered recovery payload contains a forbidden write primitive" >&2
  exit 1
fi

if grep -Fq '__BACKUP_' "$RENDERED"; then
  echo "TEST FAILURE: rendered recovery payload still contains a backup placeholder" >&2
  exit 1
fi

echo "PASS: rendered recovery backup identity and no-eMMC-write invariants"
