#!/usr/bin/env bash
set -Eeuo pipefail
shopt -s nullglob

POD_A="/mnt/podA"
POD_B="/mnt/podB"
POD_CAGE="/mnt/podCage"
OUT_DIR=""
EXTRACT_ROOTFS="yes"

usage() {
  cat <<'USAGE'
Usage:
  sudo scripts/inspect_pod3_clone.sh [options]

Options:
  --pod-a PATH          Mounted read-only SD partition A. Default: /mnt/podA
  --pod-b PATH          Mounted read-only SD partition B. Default: /mnt/podB
  --pod-cage PATH       Mounted read-only cage partition. Default: /mnt/podCage
  --out-dir PATH        Output directory. Default: ~/eight-pod3-forensics-<timestamp>
  --no-extract-rootfs   Do not extract rootfs.tar.gz; inventory and hash only
  -h, --help            Show this help

This script is read-only with respect to the Eight Sleep media. It refuses to
continue unless the supplied mount points are already mounted read-only. It does
not mount, remount, unmount, dd, fw_setenv, systemctl, or write to the pod media.

The output directory may contain Wi-Fi credentials, SSH keys, host identity,
device identifiers, and other secrets copied from the clone. Treat the report
as sensitive.

If run with sudo, output files may be owned by root. Prefer reading the report
with sudo until review is complete, so copied ownership metadata is preserved.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pod-a)
      POD_A="${2:?missing value for --pod-a}"
      shift 2
      ;;
    --pod-b)
      POD_B="${2:?missing value for --pod-b}"
      shift 2
      ;;
    --pod-cage)
      POD_CAGE="${2:?missing value for --pod-cage}"
      shift 2
      ;;
    --out-dir)
      OUT_DIR="${2:?missing value for --out-dir}"
      shift 2
      ;;
    --no-extract-rootfs)
      EXTRACT_ROOTFS="no"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with sudo/root so root-owned files like /etc/shadow can be inspected." >&2
  exit 1
fi

if [[ -z "$OUT_DIR" ]]; then
  DEFAULT_HOME="/home/ubuntu"
  if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != "root" ]]; then
    DEFAULT_HOME="$(getent passwd "$SUDO_USER" 2>/dev/null | cut -d: -f6 || true)"
    [[ -n "$DEFAULT_HOME" ]] || DEFAULT_HOME="/home/ubuntu"
  fi
  OUT_DIR="$DEFAULT_HOME/eight-pod3-forensics-$(date -u +%Y%m%d-%H%M%SZ)"
fi

readonly ROOTFS_TAR="$POD_A/opt/images/Yocto/rootfs.tar.gz"
readonly LOG_DIR="$OUT_DIR/logs"
readonly COPY_DIR="$OUT_DIR/copied-files"
readonly EXTRACT_DIR="$OUT_DIR/rootfs-extract"
readonly SUMMARY="$OUT_DIR/SUMMARY.md"

die() {
  echo "ERROR: $*" >&2
  exit 1
}

is_read_only_mount() {
  local path="$1"
  local opts
  opts="$(findmnt -no OPTIONS --target "$path" 2>/dev/null || true)"
  [[ -n "$opts" && ",$opts," == *,ro,* ]]
}

require_ro_mount() {
  local path="$1"
  local target
  [[ -d "$path" ]] || die "missing directory: $path"
  target="$(findmnt -no TARGET --target "$path" 2>/dev/null || true)"
  [[ -n "$target" ]] || die "not under a mounted filesystem: $path"
  [[ "$(readlink -f "$target")" == "$(readlink -f "$path")" ]] || die "not an actual mount point: $path (nearest mount is $target)"
  is_read_only_mount "$path" || die "mount is not read-only: $path"
}

safe_name() {
  local value="$1"
  value="${value#/}"
  value="${value//\//__}"
  value="${value// /_}"
  printf '%s' "$value"
}

run_capture() {
  local name="$1"
  shift
  local file="$LOG_DIR/$(safe_name "$name").txt"
  {
    printf '$'
    printf ' %q' "$@"
    printf '\n\n'
    "$@"
  } >"$file" 2>&1 || true
}

copy_if_exists() {
  local src="$1"
  [[ -e "$src" || -L "$src" ]] || return 0
  local rel="${src#/}"
  local dst="$COPY_DIR/$rel"
  if ! mkdir -p "$(dirname "$dst")" 2>>"$LOG_DIR/copy_errors.txt"; then
    printf 'copy parent mkdir failed, continuing: %s\n' "$(dirname "$dst")" >>"$LOG_DIR/copy_errors.txt" || true
    return 0
  fi
  if ! cp -a --no-dereference -- "$src" "$dst" 2>>"$LOG_DIR/copy_errors.txt"; then
    printf 'copy failed, continuing: %s -> %s\n' "$src" "$dst" >>"$LOG_DIR/copy_errors.txt" || true
  fi
}

copy_many_if_exists() {
  local src
  for src in "$@"; do
    copy_if_exists "$src"
  done
}

copy_find_matches() {
  local root="$1"
  shift
  [[ -d "$root" ]] || return 0
  while IFS= read -r -d '' path; do
    copy_if_exists "$path"
  done < <(find "$root" "$@" -print0 2>/dev/null)
}

grep_capture() {
  local name="$1"
  local pattern="$2"
  shift 2
  local file="$LOG_DIR/$(safe_name "$name").txt"
  {
    printf 'Pattern: %s\n\n' "$pattern"
    grep -rInE --binary-files=without-match "$pattern" "$@" 2>/dev/null
  } >"$file" || true
}

find_capture() {
  local name="$1"
  shift
  local file="$LOG_DIR/$(safe_name "$name").txt"
  {
    printf '$'
    printf ' %q' find "$@"
    printf '\n\n'
    find "$@"
  } >"$file" 2>&1 || true
}

mkdir -p "$LOG_DIR" "$COPY_DIR"

require_ro_mount "$POD_A"
require_ro_mount "$POD_B"
require_ro_mount "$POD_CAGE"
[[ -f "$ROOTFS_TAR" ]] || die "rootfs.tar.gz not found at $ROOTFS_TAR"

cat >"$OUT_DIR/SENSITIVE_OUTPUT_WARNING.txt" <<'EOF'
This forensics report may contain secrets copied from the Eight Sleep clone:
- Wi-Fi SSIDs and PSKs
- SSH host keys or authorized keys
- Device identifiers, tokens, certificates, or calibration data
- Hostnames and network configuration

Do not paste the full report into chat or upload it publicly without reviewing
and redacting sensitive values.
EOF

cat >"$SUMMARY" <<EOF
# Eight Sleep Pod 3 Clone Forensics Summary

Generated UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)

Mounts inspected:

- POD_A: $POD_A
- POD_B: $POD_B
- POD_CAGE: $POD_CAGE

This script performed read-only inspection of already-mounted partitions. It
wrote only to this output directory:

\`\`\`text
$OUT_DIR
\`\`\`

High-priority files copied under \`copied-files/\` when present:

- \`$POD_A/usr/bin/install_yocto.sh\`
- Partition-A factory-reset, globals, U-Boot env, boot scripts, and systemd unit trees
- \`$POD_A/etc/fstab\`
- \`$POD_A/etc/ssh/sshd_config\`
- \`$POD_A/etc/ssh/sshd_config_readonly\`
- \`$POD_A/etc/passwd\`, \`shadow\`, \`group\`, \`hostname\`
- \`$POD_A/etc/default/volatiles/99_sshd\`
- \`$POD_A/etc/init.d/read-only-rootfs-hook.sh\`
- \`$POD_A/etc/systemd/system/read-only-rootfs-hook.service\`
- \`$POD_CAGE/8s.txt\`

Review order:

1. \`logs/install_yocto_high_signal.txt\`
2. \`logs/sd_boot_flow_inventory.txt\`
3. \`logs/sd_boot_scripts_inventory.txt\`
4. \`logs/rootfs_extract_status.txt\`
5. \`logs/rootfs_dac_frank_deadman.txt\`
6. \`logs/rootfs_bootcount_watchdog.txt\`
7. \`logs/rootfs_privacy_network.txt\`
8. \`logs/rootfs_network_domains_broad.txt\`
9. \`logs/rootfs_serial_mapping.txt\`
10. \`logs/rootfs_ssh_keys.txt\`
11. \`logs/rootfs_vendor_keys_broad.txt\`
12. \`logs/copy_errors.txt\`, if present

Questions this report is intended to answer:

- Does SD boot automatically run a destructive eMMC install?
- Can the recovery SD be changed into a non-destructive first-root tool?
- Which exact eMMC block device would be written by the installer?
- Is the stock thermal duration/deadman in Linux userland or the STM32?
- What service clears U-Boot bootcount or \`upgrade_available\`, if any?
- Which cloud, update, reverse-connectivity, Wi-Fi, and SSH-key surfaces exist?
EOF

run_capture "environment_id" date -u
run_capture "uname" uname -a
run_capture "id" id
run_capture "findmnt_all" findmnt
run_capture "lsblk" lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,MOUNTPOINTS
run_capture "blkid" blkid
run_capture "podA_listing" ls -lah "$POD_A"
run_capture "podB_listing" ls -lah "$POD_B"
run_capture "podCage_listing" ls -lah "$POD_CAGE"
run_capture "yocto_listing" find "$POD_A/opt/images/Yocto" -maxdepth 4 -printf '%M %u %g %s %TY-%Tm-%Td %TH:%TM %p -> %l\n'
YOCTO_FILES=("$POD_A"/opt/images/Yocto/*)
if [[ "${#YOCTO_FILES[@]}" -gt 0 ]]; then
  run_capture "yocto_hashes" sha256sum "${YOCTO_FILES[@]}"
else
  printf 'No files found under %s\n' "$POD_A/opt/images/Yocto" >"$LOG_DIR/yocto_hashes.txt"
fi
run_capture "rootfs_tar_listing" tar -tzf "$ROOTFS_TAR"
run_capture "sd_boot_flow_inventory" bash -c '
  for d in "$@"; do
    [[ -e "$d" ]] || continue
    printf "\n## %s\n" "$d"
    find "$d" \( -path "*/default.target" -o -path "*/*.wants/*" -o -path "*/*.requires/*" -o -name "*.service" -o -name "*.socket" -o -name "*.timer" -o -name "*.target" \) \
      -printf "%M %u %g %s %TY-%Tm-%Td %TH:%TM %p -> %l\n" 2>/dev/null
  done
' _ "$POD_A/etc/systemd/system" "$POD_A/lib/systemd/system" "$POD_A/usr/lib/systemd/system"
run_capture "sd_boot_scripts_inventory" bash -c '
  for d in "$@"; do
    [[ -e "$d" ]] || continue
    printf "\n## %s\n" "$d"
    find "$d" -maxdepth 3 \( -iname "*factory*" -o -iname "*reset*" -o -iname "*globals*" -o -iname "*install*" -o -iname "*u-boot*" -o -iname "*uboot*" -o -iname "uEnv.txt" -o -iname "extlinux.conf" -o -iname "fw_env.config" \) \
      -printf "%M %u %g %s %TY-%Tm-%Td %TH:%TM %p -> %l\n" 2>/dev/null
  done
' _ "$POD_A" "$POD_A/boot" "$POD_A/etc" "$POD_A/opt" "$POD_A/usr/bin"

copy_many_if_exists \
  "$POD_A/usr/bin/install_yocto.sh" \
  "$POD_A/etc/fstab" \
  "$POD_A/etc/ssh/sshd_config" \
  "$POD_A/etc/ssh/sshd_config_readonly" \
  "$POD_A/etc/passwd" \
  "$POD_A/etc/shadow" \
  "$POD_A/etc/group" \
  "$POD_A/etc/hostname" \
  "$POD_A/etc/default/volatiles/99_sshd" \
  "$POD_A/etc/init.d/read-only-rootfs-hook.sh" \
  "$POD_A/etc/systemd/system/read-only-rootfs-hook.service" \
  "$POD_A/etc/fw_env.config" \
  "$POD_A/etc/u-boot-initial-env"* \
  "$POD_A/boot/uEnv.txt" \
  "$POD_A/boot/extlinux" \
  "$POD_A/etc/systemd/system" \
  "$POD_A/lib/systemd/system" \
  "$POD_A/usr/lib/systemd/system" \
  "$POD_CAGE/8s.txt"

copy_find_matches "$POD_A" -maxdepth 5 \( \
  -iname '*factory*reset*.sh' -o \
  -iname 'factory-reset.sh' -o \
  -iname 'globals.sh' -o \
  -iname '*defibrillator*' -o \
  -iname 'fw_env.config' -o \
  -iname 'u-boot-initial-env*' -o \
  -iname 'uEnv.txt' -o \
  -iname 'extlinux.conf' \
  \)

grep_capture "sd_partition_A_high_signal" \
  "8slp|eight|frank|franken|capybara|dac|defibrillator|swupdate|update|telegraf|vector|sentry|telemetry|api|cloud|remote-connectivity|wifi|wlan|NetworkManager|ssh|authorized_keys|eng@eightsleep|8822|rootfs|Yocto|install_yocto|factory|mmcblk|emmc|bootcount|bootlimit|upgrade_available|fw_setenv|fw_printenv|watchdog|google|microsoft|cloudflare|1\.1\.1\.1|8\.8\.8\.8" \
  "$POD_A/etc" "$POD_A/usr/bin" "$POD_A/opt" "$POD_A/lib/systemd" "$POD_A/usr/lib/systemd"

grep_capture "install_yocto_high_signal" \
  "dd|mkfs|fdisk|parted|sfdisk|tar|rootfs|mmcblk|BLOCK|emmc|install|erase|zero|bootloader|uboot|u-boot|dtb|kernel|cage|factory" \
  "$POD_A/usr/bin/install_yocto.sh"

if [[ "$EXTRACT_ROOTFS" == "yes" ]]; then
  mkdir -p "$EXTRACT_DIR"
  EXTRACT_STATUS=0
  if tar -xzf "$ROOTFS_TAR" -C "$EXTRACT_DIR" >"$LOG_DIR/rootfs_extract_status.txt" 2>&1; then
    printf 'rootfs extraction completed with exit status 0\n' >>"$LOG_DIR/rootfs_extract_status.txt"
  else
    EXTRACT_STATUS=$?
    printf 'rootfs extraction exited with status %s; continuing best-effort with extracted files\n' "$EXTRACT_STATUS" >>"$LOG_DIR/rootfs_extract_status.txt"
  fi

  ROOT_SCOPED_PATHS=()
  for path in \
    "$EXTRACT_DIR/home/dac" \
    "$EXTRACT_DIR/opt/eight" \
    "$EXTRACT_DIR/etc" \
    "$EXTRACT_DIR/usr/bin" \
    "$EXTRACT_DIR/lib/systemd" \
    "$EXTRACT_DIR/usr/lib/systemd"; do
    [[ -e "$path" ]] && ROOT_SCOPED_PATHS+=("$path")
  done
  if [[ "${#ROOT_SCOPED_PATHS[@]}" -eq 0 ]]; then
    ROOT_SCOPED_PATHS=("$EXTRACT_DIR")
  fi

  find_capture "rootfs_key_file_inventory" "$EXTRACT_DIR" \
    \( -iname '*frank*' -o -iname '*franken*' -o -iname '*dac*' -o -iname '*device_protocol*' -o -iname '*message_stream*' -o -iname '*fake_franken*' -o -iname '*machine.json' -o -iname 'pod*.json' -o -iname '*defibrillator*' -o -iname '*swupdate*' -o -iname '*telegraf*' -o -iname '*vector*' -o -iname '*capybara*' -o -iname '*authorized_keys*' -o -iname '*nmconnection' -o -iname 'fw_env.config' -o -iname 'u-boot-initial-env*' -o -iname 'uEnv.txt' -o -iname 'extlinux.conf' \) \
    -print

  grep_capture "rootfs_dac_frank_deadman" \
    "43200|21600|7200|heatTime|TEMP_DURATION|duration|SetTargetTemperature|setpoint|onDuration|heartbeat|deadman|watchdog|LEFT_TEMP_DURATION|RIGHT_TEMP_DURATION|enabled" \
    "${ROOT_SCOPED_PATHS[@]}"

  grep_capture "rootfs_bootcount_watchdog" \
    "fw_setenv|fw_printenv|bootcount|bootlimit|upgrade_available|altbootcmd|mmcpart|current_slot|defibrillator|heartbeat|brain|watchdog|reboot|shutdown" \
    "${ROOT_SCOPED_PATHS[@]}"

  grep_capture "rootfs_privacy_network" \
    "8slp|raw-api-upload|device-api|update-api|remote-connectivity|sentry|telegraf|vector|swupdate|cloud|telemetry|analytics|crash|github|curl|wget|google|microsoft|cloudflare|1\.1\.1\.1|8\.8\.8\.8|FallbackDNS|FallbackNTP|DNS=|NTP=|key_mgmt|psk=" \
    "${ROOT_SCOPED_PATHS[@]}"

  grep_capture "rootfs_network_domains_broad" \
    "8slp|raw-api-upload|device-api|update-api|remote-connectivity|sentry|telegraf|vector|swupdate|FallbackDNS|FallbackNTP|key_mgmt|psk=|1\.1\.1\.1|8\.8\.8\.8" \
    "$EXTRACT_DIR"

  grep_capture "rootfs_serial_mapping" \
    "ttymxc|ttyS|frozenPort|sensorPort|baud|uart|USART|serial|machine\.json|config\.ron" \
    "${ROOT_SCOPED_PATHS[@]}"

  grep_capture "rootfs_ssh_keys" \
    "authorized_keys|eng@eightsleep|PermitRootLogin|PasswordAuthentication|PubkeyAuthentication|Port 8822|8822|ssh-rsa|ssh-ed25519|ssh_host" \
    "${ROOT_SCOPED_PATHS[@]}"

  grep_capture "rootfs_vendor_keys_broad" \
    "authorized_keys|eng@eightsleep" \
    "$EXTRACT_DIR"

  copy_many_if_exists \
    "$EXTRACT_DIR/etc/fstab" \
    "$EXTRACT_DIR/etc/passwd" \
    "$EXTRACT_DIR/etc/shadow" \
    "$EXTRACT_DIR/etc/group" \
    "$EXTRACT_DIR/etc/hostname" \
    "$EXTRACT_DIR/etc/fw_env.config" \
    "$EXTRACT_DIR/etc/u-boot-initial-env"* \
    "$EXTRACT_DIR/boot/uEnv.txt" \
    "$EXTRACT_DIR/boot/extlinux" \
    "$EXTRACT_DIR/etc/ssh/sshd_config" \
    "$EXTRACT_DIR/etc/ssh/sshd_config_readonly" \
    "$EXTRACT_DIR/etc/default/volatiles/99_sshd" \
    "$EXTRACT_DIR/etc/init.d/read-only-rootfs-hook.sh" \
    "$EXTRACT_DIR/etc/systemd/system/read-only-rootfs-hook.service" \
    "$EXTRACT_DIR/etc/systemd/system" \
    "$EXTRACT_DIR/lib/systemd/system" \
    "$EXTRACT_DIR/usr/lib/systemd/system" \
    "$EXTRACT_DIR/opt/eight/config/machine.json" \
    "$EXTRACT_DIR/home/dac/app/src/device_protocol.ts" \
    "$EXTRACT_DIR/home/dac/app/src/franken_server.ts" \
    "$EXTRACT_DIR/home/dac/app/src/fake_franken.ts" \
    "$EXTRACT_DIR/home/dac/app/franken_server.js"

  copy_find_matches "$EXTRACT_DIR" -maxdepth 7 \( \
    -iname '*factory*reset*.sh' -o \
    -iname 'factory-reset.sh' -o \
    -iname 'globals.sh' -o \
    -iname '*defibrillator*' -o \
    -iname '*machine.json' -o \
    -iname '*device_protocol*' -o \
    -iname '*franken_server*' -o \
    -iname '*fake_franken*' -o \
    -iname 'fw_env.config' -o \
    -iname 'u-boot-initial-env*' -o \
    -iname 'uEnv.txt' -o \
    -iname 'extlinux.conf' \
    \)
else
  echo "rootfs extraction disabled by --no-extract-rootfs" >"$LOG_DIR/rootfs_extract_status.txt"
  echo "rootfs extraction disabled by --no-extract-rootfs" >"$LOG_DIR/rootfs_not_extracted.txt"
fi

if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != "root" ]]; then
  cat >"$OUT_DIR/OUTPUT_OWNERSHIP_NOTE.txt" <<EOF
This report was generated under sudo. Some files may be root-owned so copied
ownership and mode metadata remain visible for review.

After review, if you want user ownership for easier browsing:

  sudo chown -R $SUDO_USER:$SUDO_USER "$OUT_DIR"
EOF
fi

cat >>"$SUMMARY" <<EOF

Extraction note:

- Check \`logs/rootfs_extract_status.txt\`. A nonzero tar exit is recorded but does not stop best-effort analysis.
- Check \`logs/copy_errors.txt\` if present. Copy failures are recorded but do not stop the run.

Next manual checks:

- Read \`copied-files/${POD_A#/}/usr/bin/install_yocto.sh\` and \`logs/install_yocto_high_signal.txt\` first.
- If \`rootfs-extract/\` exists, inspect DAC/Frank source before choosing sidecar versus full replacement.
- Do not run any modification script until this report has been reviewed and the first-root method is selected.
EOF

echo "Forensics report written to: $OUT_DIR"
echo "Treat the report as sensitive."
