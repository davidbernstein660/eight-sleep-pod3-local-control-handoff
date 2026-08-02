#!/bin/sh
set -eu

[ "$#" -eq 1 ] \
    && [ "$1" = "--execute-one-reviewed-installed-command14" ] \
    || exit 64

exec 3>&1 4>&2
exec >/dev/null 2>&1

PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL

EXPECTED_UID=0
EXPECTED_GID=0
EXPECTED_ROOT_SOURCE=/dev/mmcblk2p1
ROOT_TARGET=/
MOUNTINFO=/proc/self/mountinfo
PROC_ROOT=/proc
I2C_DEVICE=/dev/i2c-1
CORE_CANDIDATE=/run/eight-local-core-candidate.py
BRIDGE_CANDIDATE=/run/eight-local-read-only-service-candidate.py
TRANSACTION_PATH=/run/eight-local-command14-once.sh
APP=/opt/eight-local/frank
CORE_PATH=$APP/pod3_frank_local_control.py
BRIDGE_PATH=$APP/run_pod3_frank_read_only_service.py
CORE_TEMP=$APP/.pod3_frank_local_control.py.new
BRIDGE_TEMP=$APP/.run_pod3_frank_read_only_service.py.new
CUSTOM_UNIT_DIR=/etc/systemd/system
STOCK_FRANK_BINARY=/opt/eight/bin/frankenfirmware
MACHINE_CONFIG=/opt/eight/config/machine.json
STOCK_FRANK_UNIT=/lib/systemd/system/frank.service
MARKER=/etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY
OWNER_STATE=/etc/eight-local/owner-access-state
STATUS_PATH=/run/eight-local/frank-status.json
EVIDENCE_PARENT=/etc/eight-local/private
EVIDENCE_DIR=$EVIDENCE_PARENT/command14-evidence
EVIDENCE_FILE=$EVIDENCE_DIR/latest-journal.log
RUNTIME=eight-local-frank-runtime.service
HARDWARE=eight-local-frank-hardware.service
BRIDGE=eight-local-frank-bridge.service
FRANK=eight-local-frank.service
START_TIMEOUT_SECONDS=30
STOP_TIMEOUT_SECONDS=20
SHOW_TIMEOUT_SECONDS=5
JOURNAL_TIMEOUT_SECONDS=10
JOURNAL_MAX_BLOCKS=512
STAGE=preflight
FAILURE=none
START_TIME=
START_MONOTONIC_MS=
ACTIVATION_ARMED=0
ACTIVATION_EVER_ARMED=0
STAGED_INPUTS_OWNED=0
SUCCEEDED=0
STOP_RESULT=not-required
EVIDENCE_RESULT=not-collected
OBSERVED_INACTIVE=no
I2C_DESCRIPTOR_COUNT=unknown
RESPONSE_DIAGNOSTIC=none

fail() {
    FAILURE=$1
    exit 1
}

remove_regular() {
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ ! -f "$path" ] || [ -L "$path" ]; then
            return 1
        fi
        unlink "$path"
    fi
}

require_sha256_one_of() {
    path=$1
    first=$2
    second=$3
    actual=$(sha256sum "$path" | awk '{print $1}') || return 1
    [ "$actual" = "$first" ] || [ "$actual" = "$second" ]
}

unit_value() {
    unit=$1
    property=$2
    timeout "$SHOW_TIMEOUT_SECONDS" \
        systemctl show "$unit" -p "$property" --value
}

require_unit_state() {
    unit=$1
    active=$2
    sub=$3
    [ "$(unit_value "$unit" LoadState)" = loaded ] \
        && [ "$(unit_value "$unit" ActiveState)" = "$active" ] \
        && [ "$(unit_value "$unit" SubState)" = "$sub" ]
}

require_zero_stock_control_processes() {
    frank_count=0
    capybara_count=0
    for executable in "$PROC_ROOT"/[0-9]*/exe; do
        target=$(readlink "$executable" 2>/dev/null || true)
        case "$target" in
            */frankenfirmware) frank_count=$((frank_count + 1)) ;;
            */Eight.Capybara) capybara_count=$((capybara_count + 1)) ;;
        esac
    done
    [ "$frank_count" -eq 0 ] && [ "$capybara_count" -eq 0 ]
}

stop_custom() {
    stop_failed=0
    timeout "$STOP_TIMEOUT_SECONDS" \
        systemctl stop "$FRANK" "$BRIDGE" "$HARDWARE" "$RUNTIME" \
        >/dev/null 2>&1 || stop_failed=1
    if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
        if [ ! -f "$MARKER" ] || [ -L "$MARKER" ]; then
            stop_failed=1
        else
            unlink "$MARKER" 2>/dev/null || stop_failed=1
        fi
    fi
    for unit in "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK"; do
        active=$(
            timeout "$SHOW_TIMEOUT_SECONDS" \
                systemctl show "$unit" -p ActiveState --value 2>/dev/null
        ) || active=unknown
        sub=$(
            timeout "$SHOW_TIMEOUT_SECONDS" \
                systemctl show "$unit" -p SubState --value 2>/dev/null
        ) || sub=unknown
        [ "$active:$sub" = inactive:dead ] || stop_failed=1
    done
    [ ! -e "$MARKER" ] && [ ! -L "$MARKER" ] || stop_failed=1
    if [ "$stop_failed" -ne 0 ]; then
        STOP_RESULT=failed-power-off-required
        return 1
    fi
    ACTIVATION_ARMED=0
    STOP_RESULT=pass
    return 0
}

collect_journal() {
    temporary=$EVIDENCE_DIR/.latest-journal.log.new
    install -d -o "$EXPECTED_UID" -g "$EXPECTED_GID" -m 0700 \
        "$EVIDENCE_DIR" || return 1
    [ "$(stat -c '%a:%u:%g:%F' "$EVIDENCE_DIR")" \
        = "700:$EXPECTED_UID:$EXPECTED_GID:directory" ] || return 1
    if [ -e "$temporary" ] || [ -L "$temporary" ]; then
        remove_regular "$temporary" || return 1
    fi
    install -o "$EXPECTED_UID" -g "$EXPECTED_GID" -m 0600 \
        /dev/null "$temporary" || return 1
    (
        ulimit -f "$JOURNAL_MAX_BLOCKS"
        timeout "$JOURNAL_TIMEOUT_SECONDS" journalctl \
            -u "$RUNTIME" -u "$HARDWARE" -u "$BRIDGE" -u "$FRANK" \
            --since "$START_TIME" -n 200 --no-pager \
            --output=short-precise
    ) >"$temporary" 2>&1
    journal_status=$?
    [ "$(stat -c '%a:%u:%g:%F' "$temporary")" \
        = "600:$EXPECTED_UID:$EXPECTED_GID:regular file" ] || return 1
    [ "$(wc -c <"$temporary")" -le 262144 ] || return 1
    if [ -e "$EVIDENCE_FILE" ] || [ -L "$EVIDENCE_FILE" ]; then
        remove_regular "$EVIDENCE_FILE" || return 1
    fi
    mv -f "$temporary" "$EVIDENCE_FILE" || return 1
    [ "$(stat -c '%a:%u:%g:%F' "$EVIDENCE_FILE")" \
        = "600:$EXPECTED_UID:$EXPECTED_GID:regular file" ] || return 1
    [ "$journal_status" -eq 0 ] || return 1
    EVIDENCE_RESULT=retained-bounded
    return 0
}

finish() {
    status=$?
    trap - EXIT HUP INT TERM
    set +e
    cleanup_failed=0

    if [ "$ACTIVATION_ARMED" -eq 1 ]; then
        stop_custom || cleanup_failed=1
    fi
    remove_regular "$CORE_TEMP" || cleanup_failed=1
    remove_regular "$BRIDGE_TEMP" || cleanup_failed=1
    if [ "$STAGED_INPUTS_OWNED" -eq 1 ]; then
        remove_regular "$CORE_CANDIDATE" || cleanup_failed=1
        remove_regular "$BRIDGE_CANDIDATE" || cleanup_failed=1
        remove_regular "$TRANSACTION_PATH" || cleanup_failed=1
    fi

    if [ "$ACTIVATION_EVER_ARMED" -eq 1 ]; then
        collect_journal || {
            EVIDENCE_RESULT=failed
            status=1
            if [ "$FAILURE" = none ]; then
                FAILURE=evidence-failed
            fi
        }
    fi
    if [ "$cleanup_failed" -ne 0 ]; then
        status=1
        STOP_RESULT=failed-power-off-required
        if [ "$FAILURE" = none ]; then
            FAILURE=cleanup-failed
        fi
    fi
    if [ "$SUCCEEDED" -eq 1 ] && [ "$status" -eq 0 ]; then
        runner_status=pass
    else
        runner_status=failed
    fi

    printf 'FRANK_COMMAND14_STATUS=%s\n' "$runner_status" >&3
    printf 'FRANK_COMMAND14_LAST_STAGE=%s\n' "$STAGE" >&3
    printf 'FRANK_COMMAND14_FAILURE=%s\n' "$FAILURE" >&3
    printf 'FRANK_COMMAND14_STOP=%s\n' "$STOP_RESULT" >&3
    printf 'FRANK_COMMAND14_EVIDENCE=%s\n' "$EVIDENCE_RESULT" >&3
    printf 'FRANK_COMMAND14_OBSERVED_INACTIVE=%s\n' \
        "$OBSERVED_INACTIVE" >&3
    printf 'FRANK_COMMAND14_I2C_DESCRIPTOR_COUNT=%s\n' \
        "$I2C_DESCRIPTOR_COUNT" >&3
    printf 'FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=%s\n' \
        "$RESPONSE_DIAGNOSTIC" >&3
    printf 'FRANK_HOLD_HELPER_INVOKED=no\n' >&3
    if [ "$ACTIVATION_EVER_ARMED" -eq 1 ]; then
        printf 'FRANK_COMMAND14_RECOVERY=power-off-required\n' >&3
    else
        printf 'FRANK_COMMAND14_RECOVERY=not-required-preactivation\n' >&3
    fi
    if [ "$cleanup_failed" -ne 0 ]; then
        printf 'FRANK_COMMAND14_CLEANUP=failed-power-off-required\n' >&4
        exit 1
    fi
    printf 'FRANK_COMMAND14_CLEANUP=pass\n' >&3
    exit "$status"
}

on_hup() {
    FAILURE=signal-hup
    exit 129
}

on_int() {
    FAILURE=signal-int
    exit 130
}

on_term() {
    FAILURE=signal-term
    exit 143
}

trap finish EXIT
trap on_hup HUP
trap on_int INT
trap on_term TERM

[ "$(id -u)" -eq "$EXPECTED_UID" ] || fail not-root
[ "$0" = "$TRANSACTION_PATH" ] || fail transaction-path
[ ! -L "$TRANSACTION_PATH" ] || fail transaction-symlink
[ "$(stat -c '%a:%u:%g:%F' "$TRANSACTION_PATH")" \
    = "700:$EXPECTED_UID:$EXPECTED_GID:regular file" ] \
    || fail transaction-metadata
[ "$(findmnt -n -o SOURCE --target "$ROOT_TARGET")" \
    = "$EXPECTED_ROOT_SOURCE" ] || fail wrong-root-source
[ "$(findmnt -n -o TARGET --target "$ROOT_TARGET")" \
    = "$ROOT_TARGET" ] || fail wrong-root-target
[ "$(awk '$0 ~ / - / && $0 ~ /\/dev\/mmcblk2p3([[:space:]]|$)/ {count++} END {print count+0}' "$MOUNTINFO")" \
    -eq 0 ] || fail p3-mounted

for path in "$CORE_CANDIDATE" "$BRIDGE_CANDIDATE"; do
    [ ! -L "$path" ] || fail candidate-symlink
    [ "$(stat -c '%a:%u:%g:%F' "$path")" \
        = "600:$EXPECTED_UID:$EXPECTED_GID:regular file" ] \
        || fail candidate-metadata
done
STAGED_INPUTS_OWNED=1
for path in "$CORE_PATH" "$BRIDGE_PATH"; do
    [ ! -L "$path" ] || fail installed-helper-symlink
    [ "$(stat -c '%a:%u:%g:%F' "$path")" \
        = "755:$EXPECTED_UID:$EXPECTED_GID:regular file" ] \
        || fail installed-helper-metadata
done
for path in "$CORE_TEMP" "$BRIDGE_TEMP"; do
    [ ! -e "$path" ] && [ ! -L "$path" ] || fail install-temp-present
done
[ ! -L "$EVIDENCE_PARENT" ] || fail evidence-parent-symlink
[ "$(stat -c '%a:%u:%g:%F' "$EVIDENCE_PARENT")" \
    = "700:$EXPECTED_UID:$EXPECTED_GID:directory" ] \
    || fail evidence-parent-metadata
if [ -e "$EVIDENCE_DIR" ] || [ -L "$EVIDENCE_DIR" ]; then
    [ ! -L "$EVIDENCE_DIR" ] || fail evidence-directory-symlink
    [ "$(stat -c '%a:%u:%g:%F' "$EVIDENCE_DIR")" \
        = "700:$EXPECTED_UID:$EXPECTED_GID:directory" ] \
        || fail evidence-directory-metadata
fi
if [ -e "$EVIDENCE_FILE" ] || [ -L "$EVIDENCE_FILE" ]; then
    [ ! -L "$EVIDENCE_FILE" ] || fail evidence-file-symlink
    [ "$(stat -c '%a:%u:%g:%F' "$EVIDENCE_FILE")" \
        = "600:$EXPECTED_UID:$EXPECTED_GID:regular file" ] \
        || fail evidence-file-metadata
fi
[ ! -e "$EVIDENCE_DIR/.latest-journal.log.new" ] \
    && [ ! -L "$EVIDENCE_DIR/.latest-journal.log.new" ] \
    || fail evidence-temp-present
if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
    fail marker-present
fi
for unit in "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK"; do
    require_unit_state "$unit" inactive dead \
        || fail custom-unit-not-inactive
    [ "$(unit_value "$unit" FragmentPath)" \
        = "$CUSTOM_UNIT_DIR/$unit" ] || fail custom-unit-fragment
    [ "$(unit_value "$unit" UnitFileState)" = static ] \
        || fail custom-unit-not-static
done
[ "$(unit_value frank.service ActiveState)" = inactive ] \
    || fail stock-frank-active
[ "$(unit_value frank.service UnitFileState)" = masked ] \
    || fail stock-frank-unmasked
[ "$(unit_value capybara.service ActiveState)" = inactive ] \
    || fail stock-capybara-active
[ "$(unit_value capybara.service UnitFileState)" = masked ] \
    || fail stock-capybara-unmasked
require_zero_stock_control_processes || fail unexpected-stock-control-process

STAGE=retained-hashes
require_sha256_one_of \
    "$CORE_PATH" \
    aac38f63ea932989edda576715cf8f878566973a0d76f1cc066e809bbf149da8 \
    b488404033a0a802c95bfa1aa8cbd392758da8eb3a692c4cc511b497eec05285 \
    a28219b84df8046d79511a14a4d5a12a0b10bcd9e09fe4567465ca74c07881f5 \
    || fail installed-core-baseline-hash
require_sha256_one_of \
    "$BRIDGE_PATH" \
    6ae149e9409aa114f019f53360ad7528a9aeac9b9b6f5e14d248fdb4efb80bdb \
    59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155 \
    || fail installed-bridge-baseline-hash
sha256sum -c <<HASHES >/dev/null || fail retained-artifact-hash
c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff  $APP/prepare_pod3_frank_runtime_once.py
c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f  $APP/pod3_frank_unix_runtime.py
2279809f8ac0aac442e93e50363b47fb120505f5484ab8e58642f8ae0e140f1f  $APP/initialize_pod3_frank_hardware_once.py
7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820  $APP/hold_pod3_frank_frozen_reset_once.py
1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228  $CUSTOM_UNIT_DIR/$RUNTIME
e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38  $CUSTOM_UNIT_DIR/$HARDWARE
fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4  $CUSTOM_UNIT_DIR/$BRIDGE
14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17  $CUSTOM_UNIT_DIR/$FRANK
0cc60d12bdf18d2b278952a505459f2af8aa88695f1093f11c27959b6f331b15  $STOCK_FRANK_BINARY
e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470  $MACHINE_CONFIG
72f297c5c4a0a6a22809bded714f3e650b6bc4ffabd02d3641621bae8ba7a367  $STOCK_FRANK_UNIT
HASHES

STAGE=install-candidates
printf '%s  %s\n' \
    a28219b84df8046d79511a14a4d5a12a0b10bcd9e09fe4567465ca74c07881f5 \
    "$CORE_CANDIDATE" | sha256sum -c - >/dev/null \
    || fail core-candidate-hash
printf '%s  %s\n' \
    59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155 \
    "$BRIDGE_CANDIDATE" | sha256sum -c - >/dev/null \
    || fail bridge-candidate-hash
install -o "$EXPECTED_UID" -g "$EXPECTED_GID" -m 0755 \
    "$CORE_CANDIDATE" "$CORE_TEMP" || fail core-copy
printf '%s  %s\n' \
    a28219b84df8046d79511a14a4d5a12a0b10bcd9e09fe4567465ca74c07881f5 \
    "$CORE_TEMP" | sha256sum -c - >/dev/null || fail core-temp-hash
install -o "$EXPECTED_UID" -g "$EXPECTED_GID" -m 0755 \
    "$BRIDGE_CANDIDATE" "$BRIDGE_TEMP" || fail bridge-copy
printf '%s  %s\n' \
    59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155 \
    "$BRIDGE_TEMP" | sha256sum -c - >/dev/null || fail bridge-temp-hash
mv -f "$CORE_TEMP" "$CORE_PATH" || fail core-atomic-rename
printf '%s  %s\n' \
    a28219b84df8046d79511a14a4d5a12a0b10bcd9e09fe4567465ca74c07881f5 \
    "$CORE_PATH" | sha256sum -c - >/dev/null || fail installed-core-hash
mv -f "$BRIDGE_TEMP" "$BRIDGE_PATH" || fail bridge-atomic-rename
printf '%s  %s\n' \
    59bf6295bbef78bbdb065c0a39c0404556917673d25e6092450320e6c51c6155 \
    "$BRIDGE_PATH" | sha256sum -c - >/dev/null \
    || fail installed-bridge-hash

STAGE=start
START_TIME=$(date '+%Y-%m-%d %H:%M:%S')
START_MONOTONIC_MS=$(
    python3 -c 'import time; print(time.monotonic_ns() // 1000000)'
) || fail monotonic-clock
ACTIVATION_ARMED=1
ACTIVATION_EVER_ARMED=1
install -o "$EXPECTED_UID" -g "$EXPECTED_GID" -m 0400 \
    /dev/null "$MARKER" || fail marker-create
timeout "$START_TIMEOUT_SECONDS" \
    systemctl start "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK" \
    || fail systemctl-start
require_unit_state "$RUNTIME" active exited \
    || fail runtime-not-ready
require_unit_state "$HARDWARE" active exited \
    || fail hardware-not-ready
require_unit_state "$BRIDGE" active running \
    || fail bridge-not-ready
require_unit_state "$FRANK" active running \
    || fail frank-not-ready
bridge_pid_at_ready=$(unit_value "$BRIDGE" MainPID) \
    || fail invalid-ready-bridge-pid
case "$bridge_pid_at_ready" in
    ''|0|*[!0-9]*) fail invalid-ready-bridge-pid ;;
esac
kill -0 "$bridge_pid_at_ready" 2>/dev/null \
    || fail dead-ready-bridge-pid

STAGE=first-status
status_fields=
count=0
while [ "$count" -lt 30 ]; do
    if [ -s "$STATUS_PATH" ] && [ ! -L "$STATUS_PATH" ]; then
        status_fields=$(
            python3 - \
                "$STATUS_PATH" \
                "$START_MONOTONIC_MS" \
                "$EXPECTED_UID" \
                "$EXPECTED_GID" <<'PY'
import json
import os
import pathlib
import stat
import sys
import time

path = pathlib.Path(sys.argv[1])
started = int(sys.argv[2], 10)
expected_uid = int(sys.argv[3], 10)
expected_gid = int(sys.argv[4], 10)
descriptor = os.open(
    path,
    os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
)
try:
    metadata = os.fstat(descriptor)
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != expected_uid
        or metadata.st_gid != expected_gid
        or stat.S_IMODE(metadata.st_mode) != 0o600
    ):
        raise SystemExit(1)
    raw = os.read(descriptor, 1025)
finally:
    os.close(descriptor)
if not raw or len(raw) > 1024 or not raw.endswith(b"\n"):
    raise SystemExit(1)
if raw.count(b"\n") != 1:
    raise SystemExit(1)
value = json.loads(raw.decode("ascii"))
common = {
    "available",
    "generated_monotonic_ms",
    "schema",
    "sequence",
}
failure_expected = common | {"failure_reason"}
available_expected = common | {
    "current_level_left",
    "current_level_right",
    "priming",
    "seconds_remaining_left",
    "seconds_remaining_right",
    "sensor_label_present",
    "target_level_left",
    "target_level_right",
    "water_level_ok",
}
# RESPONSE_FAILURE_REASONS_BEGIN
failure_reasons = {
    "protocol-boolean-format",
    "protocol-extension-value-size",
    "protocol-integer-format",
    "protocol-integer-range",
    "protocol-optional-value-size",
    "protocol-response-bom",
    "protocol-response-forbidden-byte",
    "protocol-response-frame-size",
    "protocol-response-line-count-high",
    "protocol-response-line-empty-interior",
    "protocol-response-line-empty-leading",
    "protocol-response-line-empty-trailing",
    "protocol-response-size",
    "protocol-response-utf8",
    "protocol-sensor-label-shape",
    "protocol-settings-hex",
    "protocol-settings-shape",
    "protocol-status-key-duplicate",
    "protocol-status-key-missing",
    "protocol-status-key-shape",
    "protocol-status-line-delimiter",
    "transport-failed",
}
# RESPONSE_FAILURE_REASONS_END
if type(value) is not dict:
    raise SystemExit(1)
keys = frozenset(value)
if keys not in {
    frozenset(common),
    frozenset(failure_expected),
    frozenset(available_expected),
}:
    raise SystemExit(1)
if value["schema"] != 2 or type(value["available"]) is not bool:
    raise SystemExit(1)
sequence = value["sequence"]
generated = value["generated_monotonic_ms"]
now = time.monotonic_ns() // 1_000_000
if type(sequence) is not int or not 1 <= sequence < 2**64:
    raise SystemExit(1)
if type(generated) is not int or not started <= generated <= now:
    raise SystemExit(1)
if now - generated > 15000:
    raise SystemExit(1)
if keys == common:
    if value["available"] is not False:
        raise SystemExit(1)
    raise SystemExit(0)
if keys == failure_expected:
    if (
        value["available"] is not False
        or sequence < 2
        or type(value["failure_reason"]) is not str
        or value["failure_reason"] not in failure_reasons
    ):
        raise SystemExit(1)
    print("failure {}".format(value["failure_reason"]))
    raise SystemExit(0)
if value["available"] is not True:
    raise SystemExit(1)
for key in ("priming", "sensor_label_present", "water_level_ok"):
    if type(value[key]) is not bool:
        raise SystemExit(1)
for key in (
    "current_level_left",
    "current_level_right",
    "target_level_left",
    "target_level_right",
):
    if type(value[key]) is not int or not -100 <= value[key] <= 100:
        raise SystemExit(1)
for key in ("seconds_remaining_left", "seconds_remaining_right"):
    if type(value[key]) is not int or value[key] != 0:
        raise SystemExit(1)
if sequence < 2 or value["priming"] is not False:
    raise SystemExit(1)
print("status {} {}".format(sequence, generated))
PY
        ) || status_fields=
    fi
    case "$status_fields" in
        "status "*) break ;;
        "failure transport-failed")
            RESPONSE_DIAGNOSTIC=transport-failed
            status_fields=
            ;;
        "failure "*)
            RESPONSE_DIAGNOSTIC=${status_fields#failure }
            fail no-fresh-inactive-command14-status
            ;;
        *) status_fields= ;;
    esac
    count=$((count + 1))
    sleep 1
done
case "$status_fields" in
    "status "*) ;;
    *) fail no-fresh-inactive-command14-status ;;
esac

STAGE=runtime-boundary
frank_pid=$(unit_value "$FRANK" MainPID) || fail invalid-frank-pid
case "$frank_pid" in
    ''|0|*[!0-9]*) fail invalid-frank-pid ;;
esac
kill -0 "$frank_pid" 2>/dev/null || fail dead-frank-pid
[ -d "$PROC_ROOT/$frank_pid/fd" ] || fail missing-frank-fd-directory
[ "$(readlink "$PROC_ROOT/$frank_pid/exe" 2>/dev/null)" \
    = "$STOCK_FRANK_BINARY" ] || fail wrong-frank-executable
i2c_identity=$(stat -Lc '%F:%t:%T' "$I2C_DEVICE") \
    || fail i2c-device-identity
case "$i2c_identity" in
    "character special file:"*) ;;
    *) fail i2c-device-not-character ;;
esac
descriptor_count=0
i2c_count=0
for descriptor in "$PROC_ROOT/$frank_pid/fd"/*; do
    if [ ! -e "$descriptor" ] && [ ! -L "$descriptor" ]; then
        continue
    fi
    descriptor_identity=$(stat -Lc '%F:%t:%T' "$descriptor") \
        || fail unreadable-frank-descriptor
    descriptor_count=$((descriptor_count + 1))
    if [ "$descriptor_identity" = "$i2c_identity" ]; then
        i2c_count=$((i2c_count + 1))
    fi
done
[ "$descriptor_count" -gt 0 ] || fail empty-frank-descriptor-scan
[ "$i2c_count" -eq 0 ] || fail frank-opened-i2c
[ -d "$PROC_ROOT/$frank_pid/root" ] || fail missing-frank-root-view
[ ! -e "$PROC_ROOT/$frank_pid/root$OWNER_STATE" ] \
    || fail frank-can-see-owner-state
require_unit_state "$FRANK" active running \
    || fail frank-not-ready-after-scan
[ "$(unit_value "$FRANK" MainPID)" = "$frank_pid" ] \
    || fail frank-pid-changed-after-scan
kill -0 "$frank_pid" 2>/dev/null || fail frank-died-after-scan
[ "$(readlink "$PROC_ROOT/$frank_pid/exe" 2>/dev/null)" \
    = "$STOCK_FRANK_BINARY" ] || fail frank-executable-changed-after-scan

bridge_pid=$(unit_value "$BRIDGE" MainPID) || fail invalid-bridge-pid
case "$bridge_pid" in
    ''|0|*[!0-9]*) fail invalid-bridge-pid ;;
esac
[ "$bridge_pid" = "$bridge_pid_at_ready" ] \
    || fail bridge-pid-changed-before-scan
kill -0 "$bridge_pid" 2>/dev/null || fail dead-bridge-pid
[ -d "$PROC_ROOT/$bridge_pid" ] || fail missing-bridge-process
[ -d "$PROC_ROOT/$bridge_pid/root" ] || fail missing-bridge-root-view
[ ! -e "$PROC_ROOT/$bridge_pid/root$OWNER_STATE" ] \
    || fail bridge-can-see-owner-state
require_unit_state "$RUNTIME" active exited \
    || fail runtime-not-ready-after-scan
require_unit_state "$HARDWARE" active exited \
    || fail hardware-not-ready-after-scan
require_unit_state "$BRIDGE" active running \
    || fail bridge-not-ready-after-scan
[ "$(unit_value "$BRIDGE" MainPID)" = "$bridge_pid" ] \
    || fail bridge-pid-changed-after-scan
kill -0 "$bridge_pid" 2>/dev/null || fail bridge-died-after-scan
require_unit_state "$FRANK" active running \
    || fail frank-not-ready-after-bridge-scan
[ "$(unit_value "$FRANK" MainPID)" = "$frank_pid" ] \
    || fail frank-pid-changed-after-bridge-scan
kill -0 "$frank_pid" 2>/dev/null || fail frank-died-after-bridge-scan
[ "$(readlink "$PROC_ROOT/$frank_pid/exe" 2>/dev/null)" \
    = "$STOCK_FRANK_BINARY" ] \
    || fail frank-executable-changed-after-bridge-scan

STAGE=pass
OBSERVED_INACTIVE=yes
I2C_DESCRIPTOR_COUNT=0
SUCCEEDED=1
