#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RECOVERY_ROOT="${1:-${POD3_RECOVERY_ROOT:-/mnt/podA}}"
UNIT_NAME="pod3-owner-access.service"
VERIFY_ROOT=""

cleanup() {
  if [[ -n "$VERIFY_ROOT" && -d "$VERIFY_ROOT" ]]; then
    find "$VERIFY_ROOT" -xdev -depth -delete
  fi
}
trap cleanup EXIT

if [[ ! -d "$RECOVERY_ROOT/lib/systemd/system" ]]; then
  echo "SKIP: recovery systemd graph is unavailable at $RECOVERY_ROOT"
  exit 0
fi
command -v systemd-analyze >/dev/null 2>&1 || {
  echo "TEST FAILURE: systemd-analyze is unavailable" >&2
  exit 1
}

VERIFY_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/pod3-owner-systemd-verify.XXXXXX")"
mkdir -p \
  "$VERIFY_ROOT/lib/systemd/system" \
  "$VERIFY_ROOT/usr/lib/systemd/system" \
  "$VERIFY_ROOT/usr/bin" \
  "$VERIFY_ROOT/etc/systemd/system/multi-user.target.wants" \
  "$VERIFY_ROOT/opt/eight-local/owner-access"

# All edits occur in this disposable copy. The mounted clone stays untouched.
cp -a "$RECOVERY_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/lib/systemd/system/"
cp -a "$RECOVERY_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/usr/lib/systemd/system/"
if [[ -d "$RECOVERY_ROOT/etc/systemd/system" ]]; then
  cp -a "$RECOVERY_ROOT/etc/systemd/system/." \
    "$VERIFY_ROOT/etc/systemd/system/"
fi

install -m 0644 "$REPO_ROOT/recovery/$UNIT_NAME" \
  "$VERIFY_ROOT/etc/systemd/system/$UNIT_NAME"
install -m 0755 "$RECOVERY_ROOT/usr/bin/sha256sum.coreutils" \
  "$VERIFY_ROOT/usr/bin/sha256sum.coreutils"
ln -s sha256sum.coreutils "$VERIFY_ROOT/usr/bin/sha256sum"
install -m 0755 "$REPO_ROOT/scripts/run_pod3_owner_access.sh" \
  "$VERIFY_ROOT/opt/eight-local/owner-access/run_pod3_owner_access.sh"
install -m 0755 "$REPO_ROOT/scripts/apply_pod3_slot_policy.py" \
  "$VERIFY_ROOT/opt/eight-local/owner-access/apply_pod3_slot_policy.py"
install -m 0644 "$REPO_ROOT/payload/owner-access/mask-units.txt" \
  "$VERIFY_ROOT/opt/eight-local/owner-access/mask-units.txt"
{
  sha256sum \
    "$VERIFY_ROOT/opt/eight-local/owner-access/run_pod3_owner_access.sh" \
    "$VERIFY_ROOT/opt/eight-local/owner-access/apply_pod3_slot_policy.py" \
    "$VERIFY_ROOT/opt/eight-local/owner-access/mask-units.txt" \
    "$VERIFY_ROOT/etc/systemd/system/$UNIT_NAME"
} > "$VERIFY_ROOT/opt/eight-local/owner-access/runtime.sha256"
ln -sfn "../$UNIT_NAME" \
  "$VERIFY_ROOT/etc/systemd/system/multi-user.target.wants/$UNIT_NAME"

# This pre-existing absolute alias does not resolve inside host-side
# systemd-analyze --root and is unrelated to the owner-access unit.
if [[ -L "$VERIFY_ROOT/etc/systemd/system/syslog.service" ]]; then
  unlink "$VERIFY_ROOT/etc/systemd/system/syslog.service"
fi

set +e
verify_output="$(
  systemd-analyze verify \
    --root="$VERIFY_ROOT" \
    "$UNIT_NAME" \
    multi-user.target 2>&1
)"
verify_rc=$?
set -e

if [[ -n "$verify_output" ]]; then
  printf '%s\n' "$verify_output"
fi
[[ "$verify_rc" -eq 0 ]] || {
  echo "TEST FAILURE: systemd-analyze verify returned $verify_rc" >&2
  exit 1
}
if grep -Eqi 'ordering cycle|job .* deleted to break ordering cycle' \
  <<<"$verify_output"; then
  echo "TEST FAILURE: owner-access unit introduces an ordering cycle" >&2
  exit 1
fi

echo "PASS: owner-access unit verifies against disposable recovery graph"
