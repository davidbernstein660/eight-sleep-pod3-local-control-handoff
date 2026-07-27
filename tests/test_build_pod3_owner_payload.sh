#!/usr/bin/env bash
# shellcheck disable=SC2016
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILDER="$REPO_ROOT/scripts/build_pod3_owner_payload.py"
TMP_DIR="$(mktemp -d /tmp/test-pod3-owner-payload-XXXXXX)"

cleanup() {
  find "$TMP_DIR" -xdev -depth -delete 2>/dev/null || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

assert_mode() {
  local path="$1"
  local expected="$2"
  [[ "$(stat -c %a "$path")" == "$expected" ]] \
    || fail "unexpected mode for $path"
}

ssh-keygen -q -t ed25519 -N "" -C "pod3-owner-fixture@example.invalid" \
  -f "$TMP_DIR/owner-key"

cat > "$TMP_DIR/source.nmconnection" <<'EOF'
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
chmod 600 "$TMP_DIR/source.nmconnection"
printf '192.168.50.1\n' > "$TMP_DIR/ntp.txt"

output="$TMP_DIR/payload"
stdout="$TMP_DIR/stdout"
stderr="$TMP_DIR/stderr"
"$BUILDER" \
  --owner-public-key "$TMP_DIR/owner-key.pub" \
  --wifi-profile "$TMP_DIR/source.nmconnection" \
  --local-ntp-ipv4-file "$TMP_DIR/ntp.txt" \
  --output-dir "$output" >"$stdout" 2>"$stderr"

[[ -d "$output" ]] || fail "payload directory was not created"
[[ -f "$output/PAYLOAD_READY" ]] || fail "PAYLOAD_READY is missing"
[[ -f "$output/payload.manifest" ]] || fail "payload manifest is missing"
[[ "$(awk -F= '$1 == "entry_count" {print $2}' "$output/PAYLOAD_READY")" == "9" ]] \
  || fail "payload entry count is not 9"

manifest_hash="$(sha256sum "$output/payload.manifest" | awk '{print $1}')"
[[ "$(cat "$output/payload.manifest.sha256")" == "$manifest_hash" ]] \
  || fail "payload manifest hash mismatch"
[[ "$(awk -F= '$1 == "manifest_sha256" {print $2}' "$output/PAYLOAD_READY")" \
  == "$manifest_hash" ]] || fail "PAYLOAD_READY manifest hash mismatch"

assert_mode "$output" 700
assert_mode "$output/payload.manifest" 600
assert_mode \
  "$output/files/etc/NetworkManager/system-connections/owner-wifi.nmconnection" \
  600
assert_mode "$output/files/home/rewt/.ssh/authorized_keys" 600
assert_mode "$output/files/etc/sudoers.d/50-rewt" 440
assert_mode "$output/secrets/rewt-shadow-field" 600

profile="$output/files/etc/NetworkManager/system-connections/owner-wifi.nmconnection"
grep -qx 'ssid=fixture-private-ssid' "$profile" \
  || fail "SSID was not preserved"
grep -qx 'psk=fixture-private-psk-12345' "$profile" \
  || fail "PSK was not preserved"
grep -qx 'cloned-mac-address=permanent' "$profile" \
  || fail "permanent MAC policy is missing"
grep -qx 'mac-address-randomization=1' "$profile" \
  || fail "association MAC randomization policy is missing"
grep -qx 'method=disabled' "$profile" \
  || fail "IPv6 disabled policy is missing"
grep -qx 'ignore-auto-dns=true' "$profile" \
  || fail "DHCP DNS suppression is missing"

grep -qx 'NTP=192.168.50.1' \
  "$output/files/etc/systemd/timesyncd.conf" \
  || fail "local NTP address is missing"
grep -qx 'FallbackNTP=' "$output/files/etc/systemd/timesyncd.conf" \
  || fail "public NTP fallback neutralization is missing"
grep -qx 'rewt ALL=(root) NOPASSWD: ALL' \
  "$output/files/etc/sudoers.d/50-rewt" \
  || fail "owner sudo rule is wrong"
grep -q 'pod3-owner-fixture@example.invalid' \
  "$output/files/home/rewt/.ssh/authorized_keys" \
  || fail "owner public key was not installed"

shadow_field="$(cat "$output/secrets/rewt-shadow-field")"
[[ "$shadow_field" == '$6$'* ]] \
  || fail "generated shadow field is not SHA-512 crypt"
[[ "$shadow_field" != *:* && "$shadow_field" != *'!'* ]] \
  || fail "generated shadow field is malformed or locked"

if grep -Eq \
  'fixture-private-ssid|fixture-private-psk|192\\.168\\.50\\.1|pod3-owner-fixture' \
  "$stdout" "$stderr"; then
  fail "builder output disclosed a secret or owner identity"
fi

bad_output="$TMP_DIR/bad-public-ntp"
printf '8.8.8.8\n' > "$TMP_DIR/public-ntp.txt"
if "$BUILDER" \
  --owner-public-key "$TMP_DIR/owner-key.pub" \
  --wifi-profile "$TMP_DIR/source.nmconnection" \
  --local-ntp-ipv4-file "$TMP_DIR/public-ntp.txt" \
  --output-dir "$bad_output" >/dev/null 2>&1; then
  fail "builder accepted a public NTP address"
fi
[[ ! -e "$bad_output" ]] \
  || fail "failed public-NTP build left an output directory"

cat > "$TMP_DIR/open.nmconnection" <<'EOF'
[connection]
id=fixture-open
uuid=ad22c55d-957e-4c6e-9852-a7f40d7b875e
type=wifi
[wifi]
ssid=fixture-open
[wifi-security]
key-mgmt=none
EOF
if "$BUILDER" \
  --owner-public-key "$TMP_DIR/owner-key.pub" \
  --wifi-profile "$TMP_DIR/open.nmconnection" \
  --local-ntp-ipv4-file "$TMP_DIR/ntp.txt" \
  --output-dir "$TMP_DIR/bad-open" >/dev/null 2>&1; then
  fail "builder accepted an open Wi-Fi profile"
fi

{
  cat "$TMP_DIR/owner-key.pub"
  cat "$TMP_DIR/owner-key.pub"
} > "$TMP_DIR/two-keys.pub"
if "$BUILDER" \
  --owner-public-key "$TMP_DIR/two-keys.pub" \
  --wifi-profile "$TMP_DIR/source.nmconnection" \
  --local-ntp-ipv4-file "$TMP_DIR/ntp.txt" \
  --output-dir "$TMP_DIR/bad-keys" >/dev/null 2>&1; then
  fail "builder accepted more than one owner key"
fi

echo "PASS: owner payload builder and secret non-disclosure checks"
