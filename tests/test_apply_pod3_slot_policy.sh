#!/usr/bin/env bash
# shellcheck disable=SC2016
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILDER="$REPO_ROOT/scripts/build_pod3_owner_payload.py"
MUTATOR="$REPO_ROOT/scripts/apply_pod3_slot_policy.py"
MASK_SOURCE="$REPO_ROOT/payload/owner-access/mask-units.txt"
ENABLED_SOURCE="$REPO_ROOT/tests/fixtures/pod3-enabled-units.txt"
FIXTURE_ROOT="$(mktemp -d /tmp/pod3-owner-policy-fixture-XXXXXX)"
ROOT="$FIXTURE_ROOT/root-A"
PAYLOAD="$FIXTURE_ROOT/payload"
MASK_FILE="$FIXTURE_ROOT/mask-units.txt"

cleanup() {
  sudo find "$FIXTURE_ROOT" -xdev -depth -delete 2>/dev/null || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

grep -Fqx '    for target, expected_hash in EXECUTABLE_HASHES.items():' \
  "$MUTATOR" \
  || fail "mutator no longer checks the exact target-executable set"
grep -Fqx '            require_hash(root, target, expected_hash)' "$MUTATOR" \
  || fail "production target-executable hash enforcement is missing"
grep -Fqx '        for target, expected_hash in UNCHANGED_FIRST_BOOT_HASHES.items():' \
  "$MUTATOR" \
  || fail "mutator no longer checks the reviewed first-boot evidence set"

run_mutator() {
  sudo "$MUTATOR" \
    --fixture \
    --slot A \
    --root "$ROOT" \
    --payload "$PAYLOAD" \
    --mask-file "$MASK_FILE" \
    "$@"
}

mkdir -p \
  "$ROOT/etc/ssh" \
  "$ROOT/etc/sudoers.d" \
  "$ROOT/etc/NetworkManager/system-connections" \
  "$ROOT/etc/systemd/system" \
  "$ROOT/etc/systemd/user" \
  "$ROOT/etc" \
  "$ROOT/home/rewt" \
  "$ROOT/usr/sbin" \
  "$ROOT/usr/bin"
chmod 755 "$ROOT/etc/NetworkManager/system-connections"
printf 'fixture-only\n' > "$ROOT/.POD3_OWNER_POLICY_TEST_FIXTURE"
printf '056e311771ac0279f4f236aee156fbf32a8c63c8\n' > "$ROOT/etc/rat_version"
cat > "$ROOT/etc/passwd" <<'EOF'
root:x:0:0:root:/home/root:/bin/sh
rewt:x:1001:1001::/home/rewt:/bin/sh
EOF
cat > "$ROOT/etc/group" <<'EOF'
root:x:0:
rewt:x:1001:
EOF
cat > "$ROOT/etc/shadow" <<'EOF'
root:!:19000:0:99999:7:::
rewt:$6$stockfixture$not-a-real-credential:19000:0:99999:7:::
EOF
chmod 640 "$ROOT/etc/shadow"
sudo chown 0:42 "$ROOT/etc/shadow"
cat > "$ROOT/etc/sudoers" <<'EOF'
root ALL=(ALL) ALL
@includedir /etc/sudoers.d
EOF
chmod 440 "$ROOT/etc/sudoers"
printf 'rewt ALL=(ALL) ALL\n' > "$ROOT/etc/sudoers.d/50-rewt"
chmod 644 "$ROOT/etc/sudoers.d/50-rewt"
printf 'stock-sshd\n' > "$ROOT/etc/ssh/sshd_config"
printf 'stock-sshd-readonly\n' > "$ROOT/etc/ssh/sshd_config_readonly"
printf 'stock-network-manager\n' > "$ROOT/etc/NetworkManager/NetworkManager.conf"
printf 'network={ key_mgmt=NONE }\n' > "$ROOT/etc/wpa_supplicant.conf"
chmod 600 "$ROOT/etc/wpa_supplicant.conf"
printf 'stock-timesyncd\n' > "$ROOT/etc/systemd/timesyncd.conf"

for executable in \
  "$ROOT/usr/sbin/sshd" \
  "$ROOT/usr/sbin/visudo" \
  "$ROOT/usr/sbin/NetworkManager" \
  "$ROOT/usr/bin/ssh-keygen" \
  "$ROOT/usr/bin/sudo"; do
  printf '#!/bin/sh\nexit 0\n' > "$executable"
  chmod 755 "$executable"
done

while IFS= read -r line; do
  [[ -n "$line" ]] || continue
  relative="${line%% -> *}"
  target="${line#* -> }"
  mkdir -p "$(dirname "$ROOT/etc/systemd/system/$relative")"
  ln -s "$target" "$ROOT/etc/systemd/system/$relative"
done < "$ENABLED_SOURCE"

ln -s /lib/systemd/system/bluetooth.service \
  "$ROOT/etc/systemd/system/dbus-org.bluez.service"
ln -s /lib/systemd/system/systemd-networkd.service \
  "$ROOT/etc/systemd/system/dbus-org.freedesktop.network1.service"
ln -s /lib/systemd/system/systemd-resolved.service \
  "$ROOT/etc/systemd/system/dbus-org.freedesktop.resolve1.service"
ln -s /lib/systemd/system/systemd-timesyncd.service \
  "$ROOT/etc/systemd/system/dbus-org.freedesktop.timesync1.service"
ln -s /lib/systemd/system/multi-user.target \
  "$ROOT/etc/systemd/system/default.target"

cp "$MASK_SOURCE" "$MASK_FILE"
ssh-keygen -q -t ed25519 -N "" -C "fixture-owner@example.invalid" \
  -f "$FIXTURE_ROOT/owner-key"
cat > "$FIXTURE_ROOT/source.nmconnection" <<'EOF'
[connection]
id=fixture-private-wifi
uuid=31f39754-2ab6-4c0d-b7b3-409c3c23c743
type=wifi
interface-name=wlan0
[wifi]
ssid=fixture-private-ssid
[wifi-security]
key-mgmt=wpa-psk
psk=fixture-private-psk-12345
[ipv4]
method=auto
[ipv6]
method=auto
EOF
chmod 600 "$FIXTURE_ROOT/source.nmconnection"
printf '192.168.50.1\n' > "$FIXTURE_ROOT/ntp.txt"
"$BUILDER" \
  --owner-public-key "$FIXTURE_ROOT/owner-key.pub" \
  --wifi-profile "$FIXTURE_ROOT/source.nmconnection" \
  --local-ntp-ipv4-file "$FIXTURE_ROOT/ntp.txt" \
  --output-dir "$PAYLOAD" >/dev/null

initial_rollback="$FIXTURE_ROOT/initial-rollback"
initial_stdout="$FIXTURE_ROOT/initial.stdout"
initial_stderr="$FIXTURE_ROOT/initial.stderr"
run_mutator \
  --operation snapshot \
  --mode initial \
  --rollback-dir "$initial_rollback" >/dev/null
if ! run_mutator \
  --operation apply \
  --mode initial \
  --rollback-dir "$initial_rollback" \
  >"$initial_stdout" 2>"$initial_stderr"; then
  sed -n '1,120p' "$initial_stderr" >&2
  fail "initial fixture mutation failed"
fi

if ! sudo test -f "$initial_rollback/MUTATION_COMPLETE"; then
  sudo find "$initial_rollback" -maxdepth 2 -printf '%P %y\n' >&2 || true
  sed -n '1,80p' "$initial_stdout" >&2 || true
  sed -n '1,80p' "$initial_stderr" >&2 || true
  fail "initial mutation completion marker is missing"
fi
sudo test -f "$initial_rollback/ROLLBACK_READY" \
  || fail "initial rollback evidence is missing"
sudo test -f "$ROOT/etc/eight-local/owner-access-state" \
  || fail "slot state marker is missing"
[[ "$(sudo stat -c %a "$ROOT/home/rewt/.ssh")" == "700" ]] \
  || fail "rewt .ssh directory mode is wrong"
[[ "$(sudo stat -c %u:%g "$ROOT/home/rewt/.ssh")" == "1001:1001" ]] \
  || fail "rewt .ssh ownership is wrong"
[[ "$(sudo stat -c %a "$ROOT/home/rewt/.ssh/authorized_keys")" == "600" ]] \
  || fail "authorized_keys mode is wrong"
[[ "$(sudo stat -c %u:%g "$ROOT/home/rewt/.ssh/authorized_keys")" == "1001:1001" ]] \
  || fail "authorized_keys ownership is wrong"
[[ "$(sudo stat -c %a "$ROOT/etc/sudoers.d/50-rewt")" == "440" ]] \
  || fail "sudoers rule mode is wrong"
sudo grep -qx 'rewt ALL=(root) NOPASSWD: ALL' "$ROOT/etc/sudoers.d/50-rewt" \
  || fail "sudoers rule content is wrong"
sudo grep -qx 'AuthorizedKeysFile .ssh/authorized_keys' \
  "$ROOT/etc/ssh/sshd_config" \
  || fail "global authorized-key path was not removed"
[[ "$(sudo find "$ROOT/etc/NetworkManager/system-connections" -mindepth 1 -maxdepth 1 \
  -printf '%f\n')" == "owner-wifi.nmconnection" ]] \
  || fail "rootfs does not contain exactly the owner Wi-Fi profile"
sudo grep -qx 'cloned-mac-address=permanent' \
  "$ROOT/etc/NetworkManager/system-connections/owner-wifi.nmconnection" \
  || fail "permanent MAC policy is missing"
if sudo grep -q 'key_mgmt=NONE' "$ROOT/etc/wpa_supplicant.conf"; then
  fail "open wpa_supplicant network survived"
fi
[[ "$(sudo awk -F: '$1 == "rewt" {print $2}' "$ROOT/etc/shadow")" == '$6$'* ]] \
  || fail "rewt historical password was not replaced"

mask_count=0
while read -r namespace unit; do
  [[ -n "$namespace" && "$namespace" != \#* ]] || continue
  if [[ "$namespace" == "system" ]]; then
    mask_path="$ROOT/etc/systemd/system/$unit"
  else
    mask_path="$ROOT/etc/systemd/user/$unit"
  fi
  [[ -L "$mask_path" && "$(readlink "$mask_path")" == "/dev/null" ]] \
    || fail "required mask is missing: $namespace $unit"
  mask_count=$((mask_count + 1))
done < "$MASK_FILE"
[[ "$mask_count" -ge 30 ]] || fail "mask list was unexpectedly short"

run_mutator \
  --operation verify \
  --mode repair \
  --rollback-dir "$FIXTURE_ROOT/verify-output" >/dev/null

if grep -Eq \
  'fixture-private-ssid|fixture-private-psk|192\\.168\\.50\\.1|fixture-owner' \
  "$initial_stdout" "$initial_stderr"; then
  fail "slot mutator output disclosed a secret or owner identity"
fi

printf 'deliberately-broken-managed-sshd\n' \
  | sudo tee "$ROOT/etc/ssh/sshd_config" >/dev/null
repair_rollback="$FIXTURE_ROOT/repair-rollback"
run_mutator \
  --operation snapshot \
  --mode repair \
  --rollback-dir "$repair_rollback" >/dev/null
run_mutator \
  --operation apply \
  --mode repair \
  --rollback-dir "$repair_rollback" >/dev/null
sudo cmp -s \
  "$ROOT/etc/ssh/sshd_config" \
  "$PAYLOAD/files/etc/ssh/sshd_config" \
  || fail "repair did not converge the managed SSH config"

run_mutator \
  --operation rollback \
  --mode repair \
  --rollback-dir "$repair_rollback" >/dev/null
sudo grep -qx 'deliberately-broken-managed-sshd' "$ROOT/etc/ssh/sshd_config" \
  || fail "repair rollback did not restore its exact before state"

run_mutator \
  --operation rollback \
  --mode initial \
  --rollback-dir "$initial_rollback" >/dev/null
sudo grep -qx 'stock-sshd' "$ROOT/etc/ssh/sshd_config" \
  || fail "initial rollback did not restore stock SSH config"
sudo grep -qx 'rewt ALL=(ALL) ALL' "$ROOT/etc/sudoers.d/50-rewt" \
  || fail "initial rollback did not restore stock sudoers rule"
! sudo test -e "$ROOT/home/rewt/.ssh" \
  || fail "initial rollback did not remove created .ssh directory"
! sudo test -e "$ROOT/etc/eight-local" \
  || fail "initial rollback did not remove created state directory"
[[ -L "$ROOT/etc/systemd/system/dbus-org.bluez.service" ]] \
  || fail "initial rollback did not restore stock BlueZ alias"
[[ "$(readlink "$ROOT/etc/systemd/system/dbus-org.bluez.service")" \
  == "/lib/systemd/system/bluetooth.service" ]] \
  || fail "initial rollback restored the wrong BlueZ alias"
[[ ! -e "$ROOT/etc/systemd/system/atd.service" ]] \
  || fail "initial rollback left a created service mask"
connection_dir_mode="$(sudo stat -c %a "$ROOT/etc/NetworkManager/system-connections")"
[[ "$connection_dir_mode" == "755" ]] \
  || fail "initial rollback did not restore stock connection-dir mode: $connection_dir_mode"

PYTHONDONTWRITEBYTECODE=1 python3 - "$MUTATOR" "$FIXTURE_ROOT" <<'PY'
import importlib.util
from pathlib import Path
import sys

source = Path(sys.argv[1])
fixture = Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("pod3_slot_policy", source)
if spec is None or spec.loader is None:
    raise SystemExit("could not import slot mutator")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

shadow_root = fixture / "safe-parent-shadow"
outside_etc = fixture / "outside-etc"
shadow_root.mkdir()
outside_etc.mkdir()
(outside_etc / "shadow").write_text(
    "root:!:19000:0:99999:7:::\n"
    "rewt:$6$old$fixture:19000:0:99999:7:::\n",
    encoding="utf-8",
)
(shadow_root / "etc").symlink_to(outside_etc, target_is_directory=True)
try:
    module.replace_shadow_field(shadow_root, b"$6$new$fixture\n")
except module.PolicyError:
    pass
else:
    raise SystemExit("replace_shadow_field accepted a symlinked parent")

state_root = fixture / "safe-parent-state"
outside_state = fixture / "outside-state"
(state_root / "etc").mkdir(parents=True)
outside_state.mkdir()
(state_root / "etc" / "eight-local").symlink_to(
    outside_state,
    target_is_directory=True,
)
try:
    module.write_state_marker(state_root, "A", "a" * 64, "b" * 64)
except module.PolicyError:
    pass
else:
    raise SystemExit("write_state_marker accepted a symlinked parent")
PY

echo "PASS: fixed-path slot mutation, repair convergence, and rollback checks"
