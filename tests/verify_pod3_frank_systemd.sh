#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PINNED_BASE_ROOT="$REPO_ROOT/tests/fixtures/systemd-247-base"
BASE_ROOT="${1:-${POD3_SYSTEMD_BASE_ROOT:-$PINNED_BASE_ROOT}}"
VERIFY_ROOT=""

cleanup() {
  if [[ -n "$VERIFY_ROOT" && -d "$VERIFY_ROOT" ]]; then
    find "$VERIFY_ROOT" -xdev -depth -delete
  fi
}
trap cleanup EXIT

if [[ ! -d "$BASE_ROOT/lib/systemd/system" ]]; then
  echo \
    "TEST FAILURE: systemd base fixture is unavailable at $BASE_ROOT" >&2
  exit 2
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

cp -a "$BASE_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/lib/systemd/system/"
cp -a "$BASE_ROOT/lib/systemd/system/." \
  "$VERIFY_ROOT/usr/lib/systemd/system/"
if [[ -d "$BASE_ROOT/etc/systemd/system" ]]; then
  cp -a "$BASE_ROOT/etc/systemd/system/." \
    "$VERIFY_ROOT/etc/systemd/system/"
fi

for unit in \
  eight-local-frank-runtime.service \
  eight-local-frank-bridge.service \
  eight-local-frank-hardware.service \
  eight-local-frank-estop.service \
  eight-local-frank-watchdog.service \
  eight-local-frank-mqtt.service \
  eight-local-frank-namespace-probe.service \
  eight-local-frank-control.target \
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
  "$VERIFY_ROOT/opt/eight-local/frank/run_pod3_frank_control_service.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/run_pod3_frank_control_watchdog.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/run_pod3_frank_mqtt_service.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/stop_pod3_frank_control_once.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/initialize_pod3_frank_hardware_once.py" \
  "$VERIFY_ROOT/opt/eight-local/frank/hold_pod3_frank_frozen_reset_once.py" \
  "$VERIFY_ROOT/run/eight-local-namespace-probe/check_pod3_frank_namespace_once.py"
do
  install -m 0755 /bin/true "$path"
done

install -m 0400 /dev/null \
  "$VERIFY_ROOT/run/eight-local-namespace-probe/AUTHORIZED"

# An optional external fixture may retain an absolute alias that does not
# resolve inside host-side systemd-analyze --root.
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
    eight-local-frank-estop.service \
    eight-local-frank-watchdog.service \
    eight-local-frank-mqtt.service \
    eight-local-frank-namespace-probe.service \
    eight-local-frank-control.target \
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

echo \
  "PASS: local Frank units verify against the pinned generic systemd-247 target graph"
