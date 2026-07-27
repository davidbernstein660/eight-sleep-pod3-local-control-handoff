#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RECOVERY_ROOT="${1:-${POD3_RECOVERY_ROOT:-/mnt/podA}}"
UNIT_NAME="pod3-emmc-hardware-capture.service"
VERIFY_ROOT=""

cleanup() {
  if [[ -n "$VERIFY_ROOT" && -d "$VERIFY_ROOT" ]]; then
    find "$VERIFY_ROOT" -depth -delete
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

VERIFY_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/pod3-systemd-verify.XXXXXX")"
mkdir -p \
  "$VERIFY_ROOT/lib/systemd/system" \
  "$VERIFY_ROOT/usr/lib/systemd/system" \
  "$VERIFY_ROOT/etc/systemd/system/multi-user.target.wants" \
  "$VERIFY_ROOT/opt/eight-local/bin"

# Work only on a disposable copy. The mounted recovery root remains untouched.
cp -a "$RECOVERY_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/lib/systemd/system/"
cp -a "$RECOVERY_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/usr/lib/systemd/system/"
if [[ -d "$RECOVERY_ROOT/etc/systemd/system" ]]; then
  cp -a "$RECOVERY_ROOT/etc/systemd/system/." \
    "$VERIFY_ROOT/etc/systemd/system/"
fi

install -m 0644 \
  "$REPO_ROOT/recovery/$UNIT_NAME" \
  "$VERIFY_ROOT/etc/systemd/system/$UNIT_NAME"
install -m 0755 \
  "$REPO_ROOT/scripts/capture_emmc_hardware_regions.sh" \
  "$VERIFY_ROOT/opt/eight-local/bin/capture_emmc_hardware_regions.sh"
ln -sfn "../$UNIT_NAME" \
  "$VERIFY_ROOT/etc/systemd/system/multi-user.target.wants/$UNIT_NAME"

# The recovery image's absolute syslog alias is a pre-existing host-verifier
# incompatibility. It is unrelated to this unit and is removed only in the
# disposable graph so it cannot obscure a new diagnostic.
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

if [[ "$verify_rc" -ne 0 ]]; then
  echo "TEST FAILURE: systemd-analyze verify returned $verify_rc" >&2
  exit 1
fi

if grep -Eqi 'ordering cycle|job .* deleted to break ordering cycle' \
  <<<"$verify_output"; then
  echo "TEST FAILURE: Stage A unit introduces a systemd ordering cycle" >&2
  exit 1
fi

echo "PASS: Stage A unit verifies against a disposable recovery systemd graph"
