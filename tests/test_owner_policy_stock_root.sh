#!/usr/bin/env bash
# Optional integration test against a read-only extracted stock Pod rootfs.
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STOCK_ROOT="${1:-${POD3_STOCK_ROOT:-}}"
STOCK_SLOT="${2:-A}"
FIXTURE_ROOT=""
OVERLAY_ROOT=""
BIND_DEV=0
BIND_PROC=0
BIND_RUN=0

cleanup() {
  set +e
  if [[ "$BIND_RUN" -eq 1 ]]; then
    umount "$OVERLAY_ROOT/run"
  fi
  if [[ "$BIND_PROC" -eq 1 ]]; then
    umount "$OVERLAY_ROOT/proc"
  fi
  if [[ "$BIND_DEV" -eq 1 ]]; then
    umount "$OVERLAY_ROOT/dev"
  fi
  if [[ -n "$OVERLAY_ROOT" ]] && mountpoint -q "$OVERLAY_ROOT"; then
    umount "$OVERLAY_ROOT"
  fi
  if [[ -n "$FIXTURE_ROOT" && -d "$FIXTURE_ROOT" ]]; then
    find "$FIXTURE_ROOT" -xdev -depth -delete
  fi
}
trap cleanup EXIT

fail() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

[[ "$EUID" -eq 0 ]] || fail "run as root for the disposable overlay mount"
[[ "$STOCK_SLOT" == "A" || "$STOCK_SLOT" == "B" ]] \
  || fail "stock slot argument must be A or B"
if [[ -z "$STOCK_ROOT" || ! -d "$STOCK_ROOT/etc/systemd/system" ]]; then
  echo "SKIP: pass a mounted read-only stock rootfs to run the integration test"
  exit 0
fi
if ! chroot "$STOCK_ROOT" /bin/bash --version >/dev/null 2>&1; then
  echo "SKIP: aarch64 binfmt execution is unavailable for the stock rootfs"
  exit 0
fi

while read -r expected path; do
  [[ "$(sha256sum "$STOCK_ROOT$path" | awk '{print $1}')" == "$expected" ]] \
    || fail "exact stock target-binary hash mismatch: $path"
done <<'EOF'
09ff64fd669417cf92c5a30e4b8ecdf0e4df104eb21773f788a31319e94f4bf6 /usr/sbin/sshd
353e41d3a636efb14f65c5b0b073f7654e5666876a750a216a3afa1ebfae227e /usr/sbin/visudo
16859fb2667442eefeca9eab165dd0578c78815f3d7956370a74d070d8c4c294 /usr/bin/ssh-keygen
89bba43124a4e866602c5b42452643495a309537cb159bb3b5dfd5228cc52228 /usr/bin/sudo
5480443bc09a3365c39d742eff91852a4b4c4a27102e36d2d0ea48280316c2df /usr/sbin/NetworkManager
EOF

while read -r expected path; do
  [[ "$(sha256sum "$STOCK_ROOT$path" | awk '{print $1}')" == "$expected" ]] \
    || fail "exact stock first-boot evidence hash mismatch: $path"
done <<'EOF'
7841565c573f7f891dc0fa8d5fce8facb9ebaa255ace103c52b26e45704cf2e3 /lib/systemd/system/iptables.service
3fb1cf82cfa6889a630bedaa0a36ab3550247abc0ff5e3fd9af4b12237aa08f4 /lib/systemd/system/ip6tables.service
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 /etc/iptables/iptables.rules
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 /etc/iptables/ip6tables.rules
9a8376a5aeb9127ca5288c46160c56c9b8031b025311ef15ccf3dc042ea75a2c /lib/systemd/system/eight-kernel.service
f8d801e08484fe1811ec53701275a5a49b19038ad10ac59c8d03c516daa4b34b /opt/eight/bin/eight-kernel.sh
766569bd7420fab7af4e601c545311e34f71eb068dde6f94efcab32d8868e183 /lib/systemd/system/NetworkManager-wait-online.service
EOF
[[ ! -s "$STOCK_ROOT/etc/iptables/iptables.rules" \
  && ! -s "$STOCK_ROOT/etc/iptables/ip6tables.rules" ]] \
  || fail "stock firewall restore files are not empty"
grep -Fqx 'dmesg -W' "$STOCK_ROOT/opt/eight/bin/eight-kernel.sh" \
  || fail "eight-kernel action is no longer the reviewed local log stream"
grep -Fqx 'Environment=NM_ONLINE_TIMEOUT=60' \
  "$STOCK_ROOT/lib/systemd/system/NetworkManager-wait-online.service" \
  || fail "NetworkManager wait-online timeout changed"

FIXTURE_ROOT="$(mktemp -d /tmp/pod3-owner-policy-fixture-stock-XXXXXX)"
mkdir -p \
  "$FIXTURE_ROOT/upper" \
  "$FIXTURE_ROOT/work" \
  "$FIXTURE_ROOT/root-$STOCK_SLOT"
OVERLAY_ROOT="$FIXTURE_ROOT/root-$STOCK_SLOT"
mount -t overlay overlay \
  -o "lowerdir=$STOCK_ROOT,upperdir=$FIXTURE_ROOT/upper,workdir=$FIXTURE_ROOT/work" \
  "$OVERLAY_ROOT"

printf 'fixture-only\n' > "$OVERLAY_ROOT/.POD3_OWNER_POLICY_TEST_FIXTURE"
cp "$REPO_ROOT/payload/owner-access/mask-units.txt" \
  "$FIXTURE_ROOT/mask-units.txt"
ssh-keygen -q -t ed25519 -N "" -C "stock-integration@example.invalid" \
  -f "$FIXTURE_ROOT/owner-key"
cat > "$FIXTURE_ROOT/source.nmconnection" <<'EOF'
[connection]
id=stock-integration-private
uuid=31f39754-2ab6-4c0d-b7b3-409c3c23c743
type=wifi
interface-name=wlan0

[wifi]
ssid=stock-integration-private

[wifi-security]
key-mgmt=wpa-psk
psk=stock-integration-private-psk

[ipv4]
method=auto

[ipv6]
method=auto
EOF
chmod 600 "$FIXTURE_ROOT/source.nmconnection"
printf '192.168.50.1\n' > "$FIXTURE_ROOT/ntp.txt"

"$REPO_ROOT/scripts/build_pod3_owner_payload.py" \
  --owner-public-key "$FIXTURE_ROOT/owner-key.pub" \
  --wifi-profile "$FIXTURE_ROOT/source.nmconnection" \
  --local-ntp-ipv4-file "$FIXTURE_ROOT/ntp.txt" \
  --output-dir "$FIXTURE_ROOT/payload" >/dev/null

common=(
  --fixture
  --slot "$STOCK_SLOT"
  --root "$OVERLAY_ROOT"
  --payload "$FIXTURE_ROOT/payload"
  --mask-file "$FIXTURE_ROOT/mask-units.txt"
  --rollback-dir "$FIXTURE_ROOT/rollback"
)
"$REPO_ROOT/scripts/apply_pod3_slot_policy.py" \
  "${common[@]}" --operation snapshot --mode initial >/dev/null
"$REPO_ROOT/scripts/apply_pod3_slot_policy.py" \
  "${common[@]}" --operation apply --mode initial >/dev/null

mkdir -p "$OVERLAY_ROOT/dev" "$OVERLAY_ROOT/proc" "$OVERLAY_ROOT/run"
mkdir -p /run/sshd
mount --bind /dev "$OVERLAY_ROOT/dev"
BIND_DEV=1
mount --bind /proc "$OVERLAY_ROOT/proc"
BIND_PROC=1
mount --bind /run "$OVERLAY_ROOT/run"
BIND_RUN=1
chroot "$OVERLAY_ROOT" /usr/sbin/visudo -cf /etc/sudoers \
  > "$FIXTURE_ROOT/visudo.txt" 2>&1 \
  || fail "target visudo rejected the installed policy"
chroot "$OVERLAY_ROOT" /usr/bin/sudo -l -U rewt \
  > "$FIXTURE_ROOT/sudo-effective.txt" 2>&1 \
  || fail "target sudo effective-policy check failed"
chroot "$OVERLAY_ROOT" /usr/sbin/sshd -t -f /etc/ssh/sshd_config \
  > "$FIXTURE_ROOT/sshd-syntax.txt" 2>&1 \
  || {
    sed -n '1,80p' "$FIXTURE_ROOT/sshd-syntax.txt" >&2
    fail "target sshd rejected the installed policy"
  }
chroot "$OVERLAY_ROOT" /usr/sbin/sshd -T \
  -f /etc/ssh/sshd_config \
  -C user=rewt,host=pod3.local,addr=127.0.0.1 \
  > "$FIXTURE_ROOT/sshd-effective.txt" 2>&1 \
  || fail "target sshd effective-policy check failed"
chroot "$OVERLAY_ROOT" /usr/sbin/NetworkManager --print-config \
  > "$FIXTURE_ROOT/networkmanager-effective.txt" 2>&1 \
  || fail "target NetworkManager rejected the installed policy"

grep -qx 'port 8822' "$FIXTURE_ROOT/sshd-effective.txt" \
  || fail "target sshd port policy mismatch"
grep -qx 'authenticationmethods publickey' "$FIXTURE_ROOT/sshd-effective.txt" \
  || fail "target sshd authentication policy mismatch"
grep -qx 'allowusers rewt' "$FIXTURE_ROOT/sshd-effective.txt" \
  || fail "target sshd AllowUsers policy mismatch"
grep -Fq '(root) NOPASSWD: ALL' "$FIXTURE_ROOT/sudo-effective.txt" \
  || fail "target sudo root escalation policy mismatch"
grep -qx 'dns=none' "$FIXTURE_ROOT/networkmanager-effective.txt" \
  || fail "target NetworkManager DNS policy mismatch"
grep -qx 'path=/etc/NetworkManager/system-connections/' \
  "$FIXTURE_ROOT/networkmanager-effective.txt" \
  || fail "target NetworkManager keyfile path mismatch"

if command -v systemd-analyze >/dev/null 2>&1; then
  mkdir -p "$OVERLAY_ROOT/usr/lib/systemd/system"
  cp -a "$OVERLAY_ROOT/lib/systemd/system/." \
    "$OVERLAY_ROOT/usr/lib/systemd/system/"
  if [[ -L "$OVERLAY_ROOT/etc/systemd/system/syslog.service" ]]; then
    unlink "$OVERLAY_ROOT/etc/systemd/system/syslog.service"
  fi
  set +e
  systemd_output="$(
    systemd-analyze verify --root="$OVERLAY_ROOT" default.target 2>&1
  )"
  systemd_rc=$?
  set -e
  [[ "$systemd_rc" -eq 0 ]] || {
    printf '%s\n' "$systemd_output" >&2
    fail "masked stock target systemd graph did not verify"
  }
  if grep -Eqi 'ordering cycle|job .* deleted to break ordering cycle' \
    <<<"$systemd_output"; then
    printf '%s\n' "$systemd_output" >&2
    fail "owner policy introduces a stock-slot ordering cycle"
  fi
fi

echo "PASS: exact stock ARM policy and masked systemd graph validate"
