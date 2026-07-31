#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STOCK_ROOT="${1:-${POD3_STOCK_SYSTEMD_ROOT:-/tmp/pod3-stock-systemd-root-B}}"
VERIFY_ROOT=""

cleanup() {
  if [[ -n "$VERIFY_ROOT" && -d "$VERIFY_ROOT" ]]; then
    find "$VERIFY_ROOT" -xdev -depth -delete
  fi
}
trap cleanup EXIT

if [[ ! -d "$STOCK_ROOT/lib/systemd/system" ]]; then
  echo "SKIP: retained Pod 3 systemd graph is unavailable at $STOCK_ROOT"
  exit 0
fi
command -v systemd-analyze >/dev/null 2>&1 || {
  echo "TEST FAILURE: systemd-analyze is unavailable" >&2
  exit 1
}

VERIFY_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/pod3-frank-systemd.XXXXXX")"
mkdir -p \
  "$VERIFY_ROOT/lib/systemd/system" \
  "$VERIFY_ROOT/usr/lib/systemd/system" \
  "$VERIFY_ROOT/etc/systemd/system" \
  "$VERIFY_ROOT/usr/bin" \
  "$VERIFY_ROOT/opt/eight/bin" \
  "$VERIFY_ROOT/opt/eight-local/frank" \
  "$VERIFY_ROOT/run/eight-local-namespace-probe" \
  "$VERIFY_ROOT/run/eight-local/persistent/deviceinfo"

cp -a "$STOCK_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/lib/systemd/system/"
cp -a "$STOCK_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/usr/lib/systemd/system/"
if [[ -d "$STOCK_ROOT/etc/systemd/system" ]]; then
  cp -a "$STOCK_ROOT/etc/systemd/system/." \
    "$VERIFY_ROOT/etc/systemd/system/"
fi

for unit in \
  eight-local-frank-runtime.service \
  eight-local-frank-bridge.service \
  eight-local-frank-hardware.service \
  eight-local-frank-namespace-probe.service \
  eight-local-frank.service
do
  install -m 0644 "$REPO_ROOT/systemd/$unit" \
    "$VERIFY_ROOT/etc/systemd/system/$unit"
done

# Only path existence and mode are relevant to systemd-analyze. All files
# live in the disposable graph and are never executed.
for path in \
  "$VERIFY_ROOT/usr/bin/python3" \
  "$VERIFY_ROOT/usr/bin/test" \
  "$VERIFY_ROOT/opt/eight/bin/frankenfirmware" \
  "$VERIFY_ROOT/opt/eight-local/frank/prepare_pod3_frank_runtime_once.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/run_pod3_frank_read_only_service.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/initialize_pod3_frank_hardware_once.py" \
  "$VERIFY_ROOT/run/eight-local-namespace-probe/check_pod3_frank_namespace_once.py"
do
  install -m 0755 /bin/true "$path"
done

install -m 0400 /dev/null \
  "$VERIFY_ROOT/run/eight-local-namespace-probe/AUTHORIZED"

# This retained absolute alias does not resolve inside host-side
# systemd-analyze --root and is unrelated to the candidate units.
if [[ -L "$VERIFY_ROOT/etc/systemd/system/syslog.service" ]]; then
  unlink "$VERIFY_ROOT/etc/systemd/system/syslog.service"
fi

set +e
verify_output="$(
  systemd-analyze verify \
    --root="$VERIFY_ROOT" \
    eight-local-frank-runtime.service \
    eight-local-frank-bridge.service \
    eight-local-frank-hardware.service \
    eight-local-frank-namespace-probe.service \
    eight-local-frank.service 2>&1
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
if grep -Eqi \
  'unknown (lvalue|key)|ordering cycle|job .* deleted to break ordering cycle' \
  <<<"$verify_output"; then
  echo "TEST FAILURE: Frank units have an unknown directive or cycle" >&2
  exit 1
fi

echo "PASS: local Frank units verify against the retained Pod 3 unit graph"
