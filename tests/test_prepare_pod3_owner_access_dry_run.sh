#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${1:-}"
MOUNT_A="${2:-/mnt/podA}"
CAGE_MOUNT="${3:-/mnt/podCage}"
STAGE_MOUNT="${4:-/mnt/podStage}"
SENTINEL_TOKEN="${5:-}"
TMP_DIR="$(mktemp -d /tmp/pod3-owner-installer-dry-run-XXXXXX)"

cleanup() {
  find "$TMP_DIR" -xdev -depth -delete 2>/dev/null || true
}
trap cleanup EXIT

fail() {
  echo "TEST FAILURE: $*" >&2
  exit 1
}

[[ "$EUID" -eq 0 ]] || fail "run as root"
[[ -b "$TARGET" ]] || fail "first argument must be the exact clone disk"
[[ -n "$SENTINEL_TOKEN" ]] || fail "fifth argument must be the sentinel token"

ssh-keygen -q -t ed25519 -N "" -C "installer-dry-run@example.invalid" \
  -f "$TMP_DIR/owner-key"
cat > "$TMP_DIR/private.nmconnection" <<'EOF'
[connection]
id=installer-dry-run-private
uuid=31f39754-2ab6-4c0d-b7b3-409c3c23c743
type=wifi
interface-name=wlan0

[wifi]
ssid=installer-dry-run-private

[wifi-security]
key-mgmt=wpa-psk
psk=installer-dry-run-private-psk

[ipv4]
method=auto

[ipv6]
method=auto
EOF
chmod 600 "$TMP_DIR/private.nmconnection"
printf '192.168.50.1\n' > "$TMP_DIR/ntp.txt"

sector_before="$(
  dd if="$TARGET" bs=512 count=1 status=none | sha256sum | awk '{print $1}'
)"
fstab_before="$(sha256sum "$MOUNT_A/etc/fstab" | awk '{print $1}')"

set +e
"$REPO_ROOT/scripts/prepare_pod3_owner_access.sh" \
  --target "$TARGET" \
  --mount-a "$MOUNT_A" \
  --cage-mount "$CAGE_MOUNT" \
  --stage-mount "$STAGE_MOUNT" \
  --sentinel-token "$SENTINEL_TOKEN" \
  --mode initial \
  --owner-public-key "$TMP_DIR/owner-key.pub" \
  --wifi-profile "$TMP_DIR/private.nmconnection" \
  --local-ntp-ipv4-file "$TMP_DIR/ntp.txt" \
  > "$TMP_DIR/stdout" 2> "$TMP_DIR/stderr"
installer_rc=$?
set -e
if [[ "$installer_rc" -ne 0 ]]; then
  sed -n '1,160p' "$TMP_DIR/stdout" >&2
  sed -n '1,160p' "$TMP_DIR/stderr" >&2
  fail "owner-access installer dry run returned $installer_rc"
fi

grep -Fq 'dry-run PASS; no files were written' "$TMP_DIR/stdout" \
  || fail "installer did not report a dry-run pass"
if grep -Eq \
  'installer-dry-run-private|installer-dry-run-private-psk|192\\.168\\.50\\.1|installer-dry-run@example' \
  "$TMP_DIR/stdout" "$TMP_DIR/stderr"; then
  fail "installer output disclosed fixture secret material"
fi

sector_after="$(
  dd if="$TARGET" bs=512 count=1 status=none | sha256sum | awk '{print $1}'
)"
fstab_after="$(sha256sum "$MOUNT_A/etc/fstab" | awk '{print $1}')"
[[ "$sector_before" == "$sector_after" ]] \
  || fail "clone sector 0 changed during dry run"
[[ "$fstab_before" == "$fstab_after" ]] \
  || fail "clone fstab changed during dry run"
for device in "$TARGET" "${TARGET}1" "${TARGET}2" "${TARGET}3" "${TARGET}4"; do
  [[ "$(blockdev --getro "$device")" == "1" ]] \
    || fail "clone device lost its kernel read-only flag: $device"
done
options="$(findmnt -n -o OPTIONS --target "$MOUNT_A")"
[[ ",$options," == *,ro,* && ",$options," == *,norecovery,* ]] \
  || fail "clone p1 mount changed during dry run"
[[ ! -e "$MOUNT_A/opt/eight-local/owner-access" \
  && ! -L "$MOUNT_A/opt/eight-local/owner-access" ]] \
  || fail "dry run created the owner-access tree"

echo "PASS: exact-clone owner-access dry run wrote nothing and disclosed no secrets"
