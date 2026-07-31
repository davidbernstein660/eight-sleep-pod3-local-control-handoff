#!/bin/sh
# Remote half of the reviewed, non-actuating Frank namespace validation.
#
# This file is uploaded and hash-verified by
# run_pod3_frank_namespace_probe_once.py. It starts only the temporary
# namespace probe, never Frank or a hardware initializer. Every created path
# is below /run, and cleanup uses exact unlink/rmdir operations only.
#
# This source does not authorize target execution.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LC_ALL=C
export PATH LC_ALL

STAGE=/run/eight-local-namespace-probe
RUNTIME=/run/eight-local
FAKE_ROOT=$STAGE/fake-root
PROBE_UNIT=/run/systemd/system/eight-local-frank-namespace-probe.service
PROBE_NAME=eight-local-frank-namespace-probe.service
CLEANUP_FAILED=0
stage='preflight'

remove_file() {
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ -d "$path" ] && [ ! -L "$path" ]; then
            printf 'CLEANUP_REFUSED_DIRECTORY_AS_FILE=%s\n' "$path" >&2
            CLEANUP_FAILED=1
            return
        fi
        if ! unlink "$path"; then
            CLEANUP_FAILED=1
        fi
    fi
}

remove_dir() {
    path=$1
    if [ -e "$path" ] || [ -L "$path" ]; then
        if [ ! -d "$path" ] || [ -L "$path" ]; then
            printf 'CLEANUP_REFUSED_NON_DIRECTORY=%s\n' "$path" >&2
            CLEANUP_FAILED=1
            return
        fi
        if ! rmdir "$path"; then
            CLEANUP_FAILED=1
        fi
    fi
}

require_zero_control_processes() {
    frank_count=0
    capybara_count=0
    for executable in /proc/[0-9]*/exe
    do
        target=$(readlink "$executable" 2>/dev/null || true)
        case "$target" in
            */frankenfirmware) frank_count=$((frank_count + 1)) ;;
            */Eight.Capybara) capybara_count=$((capybara_count + 1)) ;;
        esac
    done
    [ "$frank_count" = 0 ]
    [ "$capybara_count" = 0 ]
}

cleanup() {
    original_status=$?
    trap - EXIT HUP INT TERM
    set +e
    printf 'FNSP_LAST_STAGE=%s\n' "$stage"

    systemctl stop "$PROBE_NAME" >/dev/null 2>&1
    systemctl reset-failed "$PROBE_NAME" >/dev/null 2>&1
    remove_file "$PROBE_UNIT"
    if ! systemctl daemon-reload >/dev/null 2>&1; then
        CLEANUP_FAILED=1
    fi

    remove_file "$RUNTIME/dac.sock"
    remove_file "$RUNTIME/persistent/deviceinfo/device-id"
    remove_file "$RUNTIME/persistent/deviceinfo/device-label"
    remove_file "$RUNTIME/persistent/deviceinfo/capybara.run_info"
    remove_dir "$RUNTIME/persistent/deviceinfo"
    remove_dir "$RUNTIME/persistent"
    remove_dir "$RUNTIME"

    for unit in \
        sysinit.target \
        basic.target \
        shutdown.target \
        local-fs.target \
        local-fs-pre.target \
        swap.target \
        emergency.target \
        emergency.service \
        sockets.target \
        paths.target \
        slices.target \
        timers.target \
        tmp.mount \
        umount.target
    do
        remove_file "$FAKE_ROOT/lib/systemd/system/$unit"
    done

    for unit in \
        eight-local-frank-runtime.service \
        eight-local-frank-bridge.service \
        eight-local-frank-hardware.service \
        eight-local-frank-namespace-probe.service \
        eight-local-frank.service
    do
        remove_file "$FAKE_ROOT/etc/systemd/system/$unit"
    done

    remove_file "$FAKE_ROOT/usr/bin/python3"
    remove_file "$FAKE_ROOT/usr/bin/test"
    remove_file "$FAKE_ROOT/opt/eight/bin/frankenfirmware"
    remove_file \
        "$FAKE_ROOT/opt/eight-local/frank/prepare_pod3_frank_runtime_once.py"
    remove_file \
        "$FAKE_ROOT/opt/eight-local/frank/run_pod3_frank_read_only_service.py"
    remove_file \
        "$FAKE_ROOT/opt/eight-local/frank/initialize_pod3_frank_hardware_once.py"
    remove_file \
        "$FAKE_ROOT/run/eight-local-namespace-probe/check_pod3_frank_namespace_once.py"
    remove_file "$FAKE_ROOT/run/eight-local-namespace-probe/AUTHORIZED"

    remove_dir "$FAKE_ROOT/lib/systemd/system"
    remove_dir "$FAKE_ROOT/lib/systemd"
    remove_dir "$FAKE_ROOT/lib"
    remove_dir "$FAKE_ROOT/etc/systemd/system"
    remove_dir "$FAKE_ROOT/etc/systemd"
    remove_dir "$FAKE_ROOT/etc"
    remove_dir "$FAKE_ROOT/usr/bin"
    remove_dir "$FAKE_ROOT/usr"
    remove_dir "$FAKE_ROOT/opt/eight/bin"
    remove_dir "$FAKE_ROOT/opt/eight"
    remove_dir "$FAKE_ROOT/opt/eight-local/frank"
    remove_dir "$FAKE_ROOT/opt/eight-local"
    remove_dir "$FAKE_ROOT/opt"
    remove_dir "$FAKE_ROOT/run/eight-local/persistent/deviceinfo"
    remove_dir "$FAKE_ROOT/run/eight-local/persistent"
    remove_dir "$FAKE_ROOT/run/eight-local"
    remove_dir "$FAKE_ROOT/run/eight-local-namespace-probe"
    remove_dir "$FAKE_ROOT/run"
    remove_dir "$FAKE_ROOT"

    remove_file "$STAGE/check_pod3_frank_namespace_once.py"
    remove_file "$STAGE/AUTHORIZED"
    remove_file "$STAGE/stdout.txt"
    remove_file "$STAGE/stderr.txt"
    remove_file "$STAGE/scripts/check_pod3_frank_namespace_once.py"
    remove_file "$STAGE/scripts/pod3_frank_namespace_transaction.sh"
    remove_dir "$STAGE/scripts"
    for unit in \
        eight-local-frank-runtime.service \
        eight-local-frank-bridge.service \
        eight-local-frank-hardware.service \
        eight-local-frank-namespace-probe.service \
        eight-local-frank.service
    do
        remove_file "$STAGE/systemd/$unit"
    done
    remove_dir "$STAGE/systemd"
    remove_dir "$STAGE"

    if [ "$CLEANUP_FAILED" -ne 0 ]; then
        printf 'FNSP_TRANSACTION_CLEANUP=failed-power-cycle-required\n' >&2
        exit 1
    fi
    printf 'FNSP_TRANSACTION_CLEANUP=pass\n'
    exit "$original_status"
}

trap cleanup EXIT HUP INT TERM

[ "$(id -u)" = 0 ]
[ "$(stat -c '%a:%u:%g:%F' "$STAGE")" = "700:0:0:directory" ]
[ ! -e "$RUNTIME" ]
[ ! -L "$RUNTIME" ]
[ ! -e "$PROBE_UNIT" ]
[ ! -L "$PROBE_UNIT" ]
[ ! -e "$FAKE_ROOT" ]
[ ! -L "$FAKE_ROOT" ]

stage='stage-inventory'
[ -d "$STAGE/scripts" ]
[ ! -L "$STAGE/scripts" ]
[ -d "$STAGE/systemd" ]
[ ! -L "$STAGE/systemd" ]
[ "$(find "$STAGE" -mindepth 1 -maxdepth 1 -print | wc -l)" = 2 ]
[ "$(find "$STAGE/scripts" -mindepth 1 -maxdepth 1 -print | wc -l)" = 2 ]
[ "$(find "$STAGE/systemd" -mindepth 1 -maxdepth 1 -print | wc -l)" = 5 ]
for path in \
    "$STAGE/scripts/check_pod3_frank_namespace_once.py" \
    "$STAGE/scripts/pod3_frank_namespace_transaction.sh" \
    "$STAGE/systemd/eight-local-frank-runtime.service" \
    "$STAGE/systemd/eight-local-frank-bridge.service" \
    "$STAGE/systemd/eight-local-frank-hardware.service" \
    "$STAGE/systemd/eight-local-frank-namespace-probe.service" \
    "$STAGE/systemd/eight-local-frank.service"
do
    [ -f "$path" ]
    [ ! -L "$path" ]
done

printf '%s  %s\n' \
    5b9f24ca97316b9e1cc8338df20ff639ca641f4323172e33fb5eb3b13e5a2152 \
    "$STAGE/scripts/check_pod3_frank_namespace_once.py" \
    1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228 \
    "$STAGE/systemd/eight-local-frank-runtime.service" \
    ff0742f69fd5200e04ef4d72ed8cb2399f5efbeadf22d4c1b1a8607b9d73c2e8 \
    "$STAGE/systemd/eight-local-frank-bridge.service" \
    9e6d41aaf627a9942d6821f630332459bef7cbe3e5a5bbd7079ffbe44097d8ee \
    "$STAGE/systemd/eight-local-frank-hardware.service" \
    a324e0d497f76187c1d0448f2b91494c6578f4ee1c8d072454926ff3ad2346a3 \
    "$STAGE/systemd/eight-local-frank-namespace-probe.service" \
    9946c84b7a290af5f2425daadd0120b4f64866997ff7157305acf022e73de20a \
    "$STAGE/systemd/eight-local-frank.service" \
    | sha256sum -c - >/dev/null

stage='target-state'
[ "$(findmnt -n -o SOURCE,TARGET /)" = "/dev/mmcblk2p1 /" ]
[ "$(awk '$0 ~ / - / && $0 ~ /\/dev\/mmcblk2p3([[:space:]]|$)/ {count++} END {print count+0}' /proc/self/mountinfo)" = 0 ]
[ "$(systemctl show frank.service -p ActiveState --value)" = inactive ]
[ "$(systemctl show frank.service -p UnitFileState --value)" = masked ]
[ "$(systemctl show capybara.service -p ActiveState --value)" = inactive ]
[ "$(systemctl show capybara.service -p UnitFileState --value)" = masked ]

stage='control-scan-pre'
require_zero_control_processes

stage='fake-root-build'
install -d -m 0700 \
    "$FAKE_ROOT/lib/systemd/system" \
    "$FAKE_ROOT/etc/systemd/system" \
    "$FAKE_ROOT/usr/bin" \
    "$FAKE_ROOT/opt/eight/bin" \
    "$FAKE_ROOT/opt/eight-local/frank" \
    "$FAKE_ROOT/run/eight-local-namespace-probe" \
    "$FAKE_ROOT/run/eight-local/persistent/deviceinfo"

for unit in \
    sysinit.target \
    basic.target \
    shutdown.target \
    local-fs.target \
    local-fs-pre.target \
    swap.target \
    emergency.target \
    emergency.service \
    sockets.target \
    paths.target \
    slices.target \
    timers.target \
    tmp.mount \
    umount.target
do
    source_path=$(systemctl show "$unit" -p FragmentPath --value)
    [ "$source_path" = "/lib/systemd/system/$unit" ]
    cp -a "$source_path" "$FAKE_ROOT/lib/systemd/system/$unit"
done

stage='unit-staging'
for unit in \
    eight-local-frank-runtime.service \
    eight-local-frank-bridge.service \
    eight-local-frank-hardware.service \
    eight-local-frank-namespace-probe.service \
    eight-local-frank.service
do
    install -m 0644 \
        "$STAGE/systemd/$unit" \
        "$FAKE_ROOT/etc/systemd/system/$unit"
done

for path in \
    "$FAKE_ROOT/usr/bin/python3" \
    "$FAKE_ROOT/usr/bin/test" \
    "$FAKE_ROOT/opt/eight/bin/frankenfirmware" \
    "$FAKE_ROOT/opt/eight-local/frank/prepare_pod3_frank_runtime_once.py" \
    "$FAKE_ROOT/opt/eight-local/frank/run_pod3_frank_read_only_service.py" \
    "$FAKE_ROOT/opt/eight-local/frank/initialize_pod3_frank_hardware_once.py" \
    "$FAKE_ROOT/run/eight-local-namespace-probe/check_pod3_frank_namespace_once.py"
do
    install -m 0755 /bin/true "$path"
done
install -m 0400 /dev/null \
    "$FAKE_ROOT/run/eight-local-namespace-probe/AUTHORIZED"

stage='verify'
set +e
verify_output=$(
    systemd-analyze verify \
        --root="$FAKE_ROOT" \
        eight-local-frank-runtime.service \
        eight-local-frank-bridge.service \
        eight-local-frank-hardware.service \
        eight-local-frank-namespace-probe.service \
        eight-local-frank.service 2>&1
)
verify_status=$?
set -e
printf 'FNSP_TARGET_VERIFY_RC=%s\n' "$verify_status"
if [ -n "$verify_output" ]; then
    printf '%s\n' "$verify_output"
fi
[ "$verify_status" = 0 ]
if printf '%s\n' "$verify_output" | grep -Eqi \
    'unknown (lvalue|key)|ordering cycle|job .* deleted to break ordering cycle|not found|failed to load'
then
    exit 1
fi

stage='runtime-inputs'
install -d -m 0700 \
    "$RUNTIME" \
    "$RUNTIME/persistent" \
    "$RUNTIME/persistent/deviceinfo"
dd if=/dev/zero of="$RUNTIME/persistent/deviceinfo/device-id" \
    bs=1 count=40 2>/dev/null
dd if=/dev/zero of="$RUNTIME/persistent/deviceinfo/device-label" \
    bs=1 count=23 2>/dev/null
printf '\357\273\277{"mode":"capybara","metaData":{}}' \
    >"$RUNTIME/persistent/deviceinfo/capybara.run_info"
chmod 0400 \
    "$RUNTIME/persistent/deviceinfo/device-id" \
    "$RUNTIME/persistent/deviceinfo/device-label" \
    "$RUNTIME/persistent/deviceinfo/capybara.run_info"

/usr/bin/python3 -B - <<'PY'
import socket

path = "/run/eight-local/dac.sock"
listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
try:
    listener.bind(path)
finally:
    listener.close()
PY

stage='probe-start'
install -m 0755 \
    "$STAGE/scripts/check_pod3_frank_namespace_once.py" \
    "$STAGE/check_pod3_frank_namespace_once.py"
install -m 0400 /dev/null "$STAGE/AUTHORIZED"
install -m 0644 \
    "$STAGE/systemd/eight-local-frank-namespace-probe.service" \
    "$PROBE_UNIT"
systemctl daemon-reload

if ! systemctl start "$PROBE_NAME"; then
    if [ -f "$STAGE/stderr.txt" ]; then
        sed -n '1,80p' "$STAGE/stderr.txt" >&2
    fi
    exit 1
fi

stage='evidence'
[ "$(systemctl show "$PROBE_NAME" -p Result --value)" = success ]
[ "$(systemctl show "$PROBE_NAME" -p ExecMainStatus --value)" = 0 ]
[ "$(wc -l <"$STAGE/stdout.txt")" = 19 ]
[ ! -s "$STAGE/stderr.txt" ]

for line in \
    FNSP_SCHEMA=1 \
    FNSP_STATUS=pass \
    FNSP_P3_UNMOUNTED=yes \
    FNSP_PERSISTENT_BIND_EXACT=yes \
    FNSP_DEVICEINFO_BIND_EXACT=yes \
    FNSP_DEVICEINFO_READ_ONLY=yes \
    FNSP_PERSISTENT_DEVICEINFO_READ_WRITE=yes \
    FNSP_RUNTIME_INPUTS_EXACT=yes \
    FNSP_MACHINE_CONFIG_EXACT=yes \
    FNSP_CAP_SYS_ADMIN=absent \
    FNSP_NO_NEW_PRIVILEGES=yes \
    FNSP_UART_DEVICE_CGROUP=read-write \
    FNSP_I2C_DEVICE_CGROUP=denied \
    FNSP_HARDWARE_DESCRIPTORS_OPENED=0 \
    FNSP_SYSTEMD_VERSION=247 \
    FNSP_SYSTEMD_SECCOMP_BUILD=-SECCOMP \
    FNSP_AF_INET_SOCKET_CREATE=allowed-unconnected \
    FNSP_NETWORK_ISOLATION_CREDIT=external-firewalla-only
do
    [ "$(grep -Fxc "$line" "$STAGE/stdout.txt")" = 1 ]
done
[ "$(grep -Ec '^FNSP_UPDATE_DIRECTORY=(empty|denied)$' "$STAGE/stdout.txt")" = 1 ]

stage='control-scan-post'
require_zero_control_processes

stage='complete'
printf 'FNSP_TRANSACTION_STATUS=pass\n'
cat "$STAGE/stdout.txt"
