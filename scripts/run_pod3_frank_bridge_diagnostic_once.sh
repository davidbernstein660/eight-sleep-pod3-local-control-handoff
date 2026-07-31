#!/bin/sh
set -eu
[ "$#" -eq 1 ] && [ "$1" = "--execute-one-reviewed-bridge-diagnostic" ] || exit 64
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL
CANDIDATE=/run/eight-local-bridge-candidate.py
APP=/opt/eight-local/frank
MARKER=/etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY
BRIDGE=eight-local-frank-bridge.service
RUNTIME=eight-local-frank-runtime.service
HARDWARE=eight-local-frank-hardware.service
FRANK=eight-local-frank.service
STAGE=preflight
START_TIME=
ARMED=0
finish() {
    status=$?
    trap - EXIT HUP INT TERM
    set +e
    failed=0
    printf 'BRIDGE_DIAGNOSTIC_LAST_STAGE=%s\n' "$STAGE"
    systemctl show "$RUNTIME" "$BRIDGE" "$HARDWARE" "$FRANK" -p Id -p LoadState \
        -p ActiveState -p SubState -p Result -p ExecMainStatus --no-pager || true
    printf 'BRIDGE_DIAGNOSTIC_JOURNAL_BEGIN\n'
    if [ -n "$START_TIME" ]; then
        journalctl -u "$RUNTIME" -u "$BRIDGE" --since "$START_TIME" --no-pager --output=short-precise || true
    else
        journalctl -u "$RUNTIME" -u "$BRIDGE" -b --no-pager --output=short-precise || true
    fi
    printf 'BRIDGE_DIAGNOSTIC_JOURNAL_END\n'
    if [ "$ARMED" -eq 1 ]; then
        systemctl stop "$BRIDGE" "$RUNTIME" >/dev/null 2>&1 || failed=1
        if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
            unlink "$MARKER" || failed=1
        fi
    fi
    if [ -e "$CANDIDATE" ] || [ -L "$CANDIDATE" ]; then
        unlink "$CANDIDATE" || failed=1
    fi
    for unit in "$RUNTIME" "$BRIDGE" "$HARDWARE" "$FRANK"; do
        [ "$(systemctl show "$unit" -p ActiveState --value)" = inactive ] \
            || failed=1
    done
    [ ! -e "$MARKER" ] && [ ! -L "$MARKER" ] || failed=1
    if [ "$failed" -ne 0 ]; then
        printf 'BRIDGE_DIAGNOSTIC_CLEANUP=failed-manual-service-cleanup-required\n' >&2
        exit 1
    fi
    printf 'BRIDGE_DIAGNOSTIC_CLEANUP=pass\n'
    exit "$status"
}
trap finish EXIT HUP INT TERM
[ "$(id -u)" -eq 0 ]
[ ! -e "$MARKER" ] && [ ! -L "$MARKER" ]
[ ! -L "$CANDIDATE" ]
[ "$(stat -c '%a:%u:%g:%F' "$CANDIDATE")" = "600:0:0:regular file" ]
for unit in "$RUNTIME" "$BRIDGE" "$HARDWARE" "$FRANK"; do
    [ "$(systemctl show "$unit" -p ActiveState --value)" = inactive ]
done
STAGE=installed-hashes
sha256sum -c <<'HASHES'
c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff  /opt/eight-local/frank/prepare_pod3_frank_runtime_once.py
598b3e00a328b002062feda3c7fe154b06ee3a865af62bd7c3cec64002c1d5dc  /opt/eight-local/frank/run_pod3_frank_read_only_service.py
aa0bf275a9ed64015fafadcde108f331e3fdc55d40bae4dd6f7d49c103839194  /opt/eight-local/frank/pod3_frank_local_control.py
c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f  /opt/eight-local/frank/pod3_frank_unix_runtime.py
2279809f8ac0aac442e93e50363b47fb120505f5484ab8e58642f8ae0e140f1f  /opt/eight-local/frank/initialize_pod3_frank_hardware_once.py
7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820  /opt/eight-local/frank/hold_pod3_frank_frozen_reset_once.py
1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228  /etc/systemd/system/eight-local-frank-runtime.service
e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38  /etc/systemd/system/eight-local-frank-hardware.service
fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4  /etc/systemd/system/eight-local-frank-bridge.service
14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17  /etc/systemd/system/eight-local-frank.service
HASHES
STAGE=install
echo '887f5dae536cdfbd5d7640e7266e396c6cbd3063e79872312137caf889a523a9  /run/eight-local-bridge-candidate.py' | sha256sum -c -
install -o root -g root -m 0755 "$CANDIDATE" "$APP/run_pod3_frank_read_only_service.py"
echo '887f5dae536cdfbd5d7640e7266e396c6cbd3063e79872312137caf889a523a9  /opt/eight-local/frank/run_pod3_frank_read_only_service.py' | sha256sum -c -
ARMED=1
install -o root -g root -m 0400 /dev/null "$MARKER"
STAGE=start
START_TIME=$(date '+%Y-%m-%d %H:%M:%S')
systemctl start "$BRIDGE"
if journalctl -u "$BRIDGE" --since "$START_TIME" --no-pager | grep -Fq 'Condition check resulted in'; then
    exit 1
fi
[ "$(systemctl show "$BRIDGE" -p ActiveState --value)" = active ]
[ "$(systemctl show "$BRIDGE" -p SubState --value)" = running ]
[ "$(systemctl show "$RUNTIME" -p ActiveState --value)" = active ]
[ "$(systemctl show "$RUNTIME" -p SubState --value)" = exited ]
[ "$(systemctl show "$HARDWARE" -p ActiveState --value)" = inactive ]
[ "$(systemctl show "$FRANK" -p ActiveState --value)" = inactive ]
STAGE=pass
printf 'BRIDGE_DIAGNOSTIC_STATUS=pass\n'
