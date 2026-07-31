#!/bin/sh
set -eu

[ "$#" -eq 1 ] \
    && [ "$1" = "--execute-one-reviewed-installed-command14" ] \
    || exit 64

PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL

CORE_CANDIDATE=/run/eight-local-core-candidate.py
APP=/opt/eight-local/frank
MARKER=/etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY
OWNER_STATE=/etc/eight-local/owner-access-state
RUNTIME=eight-local-frank-runtime.service
HARDWARE=eight-local-frank-hardware.service
BRIDGE=eight-local-frank-bridge.service
FRANK=eight-local-frank.service
STAGE=preflight
START_TIME=
ACTIVATION_ARMED=0
SUCCEEDED=0
FAILURE=none

unit_evidence() {
    systemctl show "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK" \
        -p Id -p LoadState -p ActiveState -p SubState \
        -p Result -p ExecMainStatus --no-pager || true
}

full_journal() {
    printf 'FRANK_COMMAND14_JOURNAL_BEGIN\n'
    if [ -n "$START_TIME" ]; then
        journalctl -u "$RUNTIME" -u "$HARDWARE" -u "$BRIDGE" -u "$FRANK" \
            --since "$START_TIME" -n 200 --no-pager --output=short-precise \
            || true
    else
        journalctl -u "$RUNTIME" -u "$HARDWARE" -u "$BRIDGE" -u "$FRANK" \
            -b -n 200 --no-pager --output=short-precise || true
    fi
    printf 'FRANK_COMMAND14_JOURNAL_END\n'
}

stop_custom() {
    stopped=0
    systemctl stop "$FRANK" "$BRIDGE" "$HARDWARE" "$RUNTIME" \
        >/dev/null 2>&1 || stopped=1
    if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
        unlink "$MARKER" || stopped=1
    fi
    for unit in "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK"; do
        [ "$(systemctl show "$unit" -p ActiveState --value)" = inactive ] \
            || stopped=1
    done
    [ ! -e "$MARKER" ] && [ ! -L "$MARKER" ] || stopped=1
    return "$stopped"
}

finish() {
    status=$?
    trap - EXIT HUP INT TERM
    set +e
    cleanup_failed=0

    printf 'FRANK_COMMAND14_LAST_STAGE=%s\n' "$STAGE"
    printf 'FRANK_COMMAND14_FAILURE=%s\n' "$FAILURE"
    unit_evidence
    full_journal

    if [ "$ACTIVATION_ARMED" -eq 1 ] && [ "$SUCCEEDED" -eq 0 ]; then
        stop_custom || cleanup_failed=1
        printf 'FRANK_COMMAND14_RECOVERY=power-off-before-retry\n'
    fi
    if [ -e "$CORE_CANDIDATE" ] || [ -L "$CORE_CANDIDATE" ]; then
        unlink "$CORE_CANDIDATE" || cleanup_failed=1
    fi
    if [ "$cleanup_failed" -ne 0 ]; then
        printf 'FRANK_COMMAND14_CLEANUP=failed-power-off-required\n' >&2
        exit 1
    fi
    printf 'FRANK_COMMAND14_CLEANUP=pass\n'
    exit "$status"
}

fail() {
    FAILURE=$1
    exit 1
}

trap finish EXIT HUP INT TERM

[ "$(id -u)" -eq 0 ] || fail not-root
[ "$(findmnt -n -o SOURCE,TARGET /)" = "/dev/mmcblk2p1 /" ] \
    || fail wrong-root
[ "$(awk '$0 ~ / - / && $0 ~ /\/dev\/mmcblk2p3([[:space:]]|$)/ {count++} END {print count+0}' /proc/self/mountinfo)" -eq 0 ] \
    || fail p3-mounted
if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
    fail marker-present
fi
[ ! -L "$CORE_CANDIDATE" ] || fail candidate-symlink
[ "$(stat -c '%a:%u:%g:%F' "$CORE_CANDIDATE")" = "600:0:0:regular file" ] \
    || fail candidate-metadata
[ ! -L "$APP/pod3_frank_local_control.py" ] || fail installed-core-symlink
[ "$(stat -c '%a:%u:%g:%F' "$APP/pod3_frank_local_control.py")" = "755:0:0:regular file" ] \
    || fail installed-core-metadata
for unit in "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK"; do
    [ "$(systemctl show "$unit" -p LoadState --value)" = loaded ] \
        || fail custom-unit-not-loaded
    [ "$(systemctl show "$unit" -p FragmentPath --value)" = "/etc/systemd/system/$unit" ] \
        || fail custom-unit-fragment
    [ "$(systemctl show "$unit" -p ActiveState --value)" = inactive ] \
        || fail custom-unit-active
done

STAGE=retained-hashes
sha256sum -c <<'HASHES' >/dev/null || fail retained-artifact-hash
c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff  /opt/eight-local/frank/prepare_pod3_frank_runtime_once.py
887f5dae536cdfbd5d7640e7266e396c6cbd3063e79872312137caf889a523a9  /opt/eight-local/frank/run_pod3_frank_read_only_service.py
c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f  /opt/eight-local/frank/pod3_frank_unix_runtime.py
2279809f8ac0aac442e93e50363b47fb120505f5484ab8e58642f8ae0e140f1f  /opt/eight-local/frank/initialize_pod3_frank_hardware_once.py
7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820  /opt/eight-local/frank/hold_pod3_frank_frozen_reset_once.py
1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228  /etc/systemd/system/eight-local-frank-runtime.service
e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38  /etc/systemd/system/eight-local-frank-hardware.service
fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4  /etc/systemd/system/eight-local-frank-bridge.service
14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17  /etc/systemd/system/eight-local-frank.service
HASHES

STAGE=install-core
printf '%s  %s\n' \
    ad16e33bbae71f959bafd4230d484e01edb3822b3321b1dd8ae7d3bc0e343df7 \
    "$CORE_CANDIDATE" | sha256sum -c - >/dev/null \
    || fail candidate-hash
install -o root -g root -m 0755 \
    "$CORE_CANDIDATE" "$APP/pod3_frank_local_control.py"
printf '%s  %s\n' \
    ad16e33bbae71f959bafd4230d484e01edb3822b3321b1dd8ae7d3bc0e343df7 \
    "$APP/pod3_frank_local_control.py" | sha256sum -c - >/dev/null \
    || fail installed-core-hash

STAGE=start
install -o root -g root -m 0400 /dev/null "$MARKER"
ACTIVATION_ARMED=1
START_TIME=$(date '+%Y-%m-%d %H:%M:%S')
systemctl start "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK" \
    || fail systemctl-start
for unit in "$RUNTIME" "$HARDWARE" "$BRIDGE" "$FRANK"; do
    [ "$(systemctl show "$unit" -p ActiveState --value)" = active ] \
        || fail custom-unit-not-active
done

STAGE=first-status
first_status=
count=0
while [ "$count" -lt 30 ]; do
    if [ -s /run/eight-local/frank-status.json ] \
        && grep -Fq '"available":true' /run/eight-local/frank-status.json; then
        first_status=$(sed -n '1p' /run/eight-local/frank-status.json)
        break
    fi
    count=$((count + 1))
    sleep 1
done
[ -n "$first_status" ] || fail no-command14-status
printf '%s\n' "$first_status" | grep -Fq '"priming":false' \
    || fail priming-active
printf '%s\n' "$first_status" | grep -Fq '"seconds_remaining_left":0' \
    || fail left-duration-active
printf '%s\n' "$first_status" | grep -Fq '"seconds_remaining_right":0' \
    || fail right-duration-active

STAGE=runtime-boundary
frank_pid=$(systemctl show "$FRANK" -p MainPID --value)
case "$frank_pid" in
    ''|0|*[!0-9]*) fail invalid-frank-pid ;;
esac
i2c_count=0
for descriptor in /proc/"$frank_pid"/fd/*; do
    target=$(readlink "$descriptor" 2>/dev/null || true)
    [ "$target" != /dev/i2c-1 ] || i2c_count=$((i2c_count + 1))
done
[ "$i2c_count" -eq 0 ] || fail frank-opened-i2c
[ ! -e "/proc/$frank_pid/root$OWNER_STATE" ] \
    || fail frank-can-see-owner-state

bridge_pid=$(systemctl show "$BRIDGE" -p MainPID --value)
case "$bridge_pid" in
    ''|0|*[!0-9]*) fail invalid-bridge-pid ;;
esac
[ ! -e "/proc/$bridge_pid/root$OWNER_STATE" ] \
    || fail bridge-can-see-owner-state

STAGE=pass
printf 'FIRST_COMMAND14_STATUS_BEGIN\n'
printf '%s\n' "$first_status"
printf 'FIRST_COMMAND14_STATUS_END\n'
printf 'FRANK_I2C_DESCRIPTOR_COUNT=%s\n' "$i2c_count"
printf 'FRANK_HOLD_HELPER_INVOKED=no\n'
printf 'FRANK_COMMAND14_STATUS=pass-services-left-active\n'
SUCCEEDED=1
