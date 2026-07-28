#!/usr/bin/env python3
"""Laptop-side wrapper for one fixed, bracketed Pod 3 bootloader Ping.

This is a current-session, device-specific production wrapper. It accepts
exactly one execution token, uses one literal SSH destination, exposes no
caller-controlled remote command, streams only hash-pinned reviewed helpers,
records stdout/stderr and an exit record for every remote invocation, and
never retries.

The fixed live sequence is:

    strict preflight and read-only system snapshot
    -> fixed read-only PCAL helper
    -> Frozen UART counter
    -> fixed one-Ping helper
    -> Frozen UART counter
    -> fixed read-only PCAL helper
    -> read-only system snapshot
    -> stop

This source does not authorize execution.
"""

import datetime
import hashlib
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple


EXECUTE_TOKEN = "--execute-one-reviewed-bootloader-ping"

SSH_EXECUTABLE = "/usr/bin/ssh"
SSH_ADD_EXECUTABLE = "/usr/bin/ssh-add"
LSBLK_EXECUTABLE = "/usr/bin/lsblk"
GIT_EXECUTABLE = "/usr/bin/git"
SSH_DESTINATION = "rewt@192.168.37.49"
SSH_PORT = "8822"
KNOWN_HOSTS = pathlib.Path(
    "/run/user/1000/pod3-gate-f/presented-known-hosts"
)
KNOWN_HOSTS_SHA256 = (
    "6efc14141cc59e638fe8a8b98f26dae5a26eda04b148cf6fb44ec661f00abb25"
)
OWNER_PUBLIC_KEY = pathlib.Path(
    "/home/ubuntu/Downloads/pod3-key/pod3_owner_ed25519.pub"
)

ALLOWED_LIVE_REMOVABLE_DISK = "/dev/sda"
ALLOWED_LIVE_REMOVABLE_BYTES = 61504880640

EXPECTED_PCAL_STATE = b"\xfd\x7f\xfd\x77"
EXPECTED_ROOT_TOKEN = "root=/dev/mmcblk2p1"
EXPECTED_MACHINE_JSON_SHA256 = (
    "e60ec191a56f89a5c8c1b18baa33015b0cebfa9f2e1e3b73c43cffc59d5a3470"
)

SSH_OPTIONS: Tuple[str, ...] = (
    "-F",
    "/dev/null",
    "-T",
    "-p",
    SSH_PORT,
    "-o",
    "BatchMode=yes",
    "-o",
    "PreferredAuthentications=publickey",
    "-o",
    "PasswordAuthentication=no",
    "-o",
    "KbdInteractiveAuthentication=no",
    "-o",
    "IdentitiesOnly=yes",
    "-o",
    "IdentityFile={}".format(OWNER_PUBLIC_KEY),
    "-o",
    "CertificateFile=none",
    "-o",
    "StrictHostKeyChecking=yes",
    "-o",
    "UserKnownHostsFile={}".format(KNOWN_HOSTS),
    "-o",
    "UpdateHostKeys=no",
    "-o",
    "ProxyCommand=none",
    "-o",
    "ProxyJump=none",
    "-o",
    "PermitLocalCommand=no",
    "-o",
    "CanonicalizeHostname=no",
    "-o",
    "ConnectTimeout=10",
    "-o",
    "ServerAliveInterval=5",
    "-o",
    "ServerAliveCountMax=3",
    "-o",
    "ClearAllForwardings=yes",
    "-o",
    "ForwardAgent=no",
    "-o",
    "ForwardX11=no",
    "-o",
    "ControlMaster=no",
    "-o",
    "ControlPath=none",
    "-o",
    "LogLevel=ERROR",
)

REMOTE_COMMANDS: Dict[str, str] = {
    "strict-preflight": "sudo -n /bin/true",
    "snapshot": "sudo -n /bin/sh -s",
    "python-helper": "sudo -n /usr/bin/python3 -B -",
    "uart-counter": (
        "sudo -n /bin/sh -c "
        "'grep \"^2:\" /proc/tty/driver/IMX-uart'"
    ),
}

PINNED_FILES: Dict[str, str] = {
    "scripts/read_pod3_pcal6416a_state_once.py": (
        "0525d892012787c26d9f444c3fc9ee05"
        "f8596a7c585403643661ae6e493335d0"
    ),
    "scripts/check_pod3_pcal6416a_state_read.py": (
        "9484ead1f41e56151f4d0001b7546d7"
        "a3282163f86c3a1ea34c19a1298956d55"
    ),
    "tests/test_read_pod3_pcal6416a_state_once.py": (
        "820bf2cf48ea12dd643ae61c132708145"
        "d399e33c0e8a54408ea8973d70bd89b"
    ),
    "scripts/ping_pod3_frozen_mode_once.py": (
        "d1a43d52e9923183f554ebd3328c0373"
        "28f2f81122ffbc6924fb1842d9b9f1be"
    ),
    "scripts/check_pod3_frozen_mode_ping.py": (
        "c8a814c96830c763e19eb07ce20722427"
        "12c5589c260dfeb74541d1ae8cbf481"
    ),
    "tests/test_ping_pod3_frozen_mode_once.py": (
        "1cc6533149316554022800e0d6a5ad6a"
        "8ecbac1331101955f542ac71eef898fa"
    ),
    "tests/test_check_pod3_frozen_mode_ping.py": (
        "38ad22d8413ddd8985bf546d5603d12b5"
        "5a37be271036c0a414a6dfba8df40bf"
    ),
}

SNAPSHOT_SCRIPT = b"""\
set -eu
printf 'boot_id='
tr -d '\\n' </proc/sys/kernel/random/boot_id
printf '\\n'
printf 'uptime='
cut -d ' ' -f 1 </proc/uptime
printf 'cmdline='
tr -d '\\n' </proc/cmdline
printf '\\n'
case " $(cat /proc/cmdline) " in
  *" root=/dev/mmcblk2p1 "*) ;;
  *) printf 'ERROR=unexpected_root\\n' >&2; exit 1 ;;
esac
for unit in frank.service dac.service capybara.service defibrillator.service
do
  state=$(systemctl is-enabled "$unit" 2>&1 || true)
  printf 'unit_%s=%s\\n' "$unit" "$state"
  [ "$state" = masked ] || exit 1
done
for path in \
  /etc/systemd/system/frank.service \
  /etc/systemd/system/capybara.service
do
  target=$(readlink "$path" 2>/dev/null || true)
  printf 'mask_%s=%s\\n' "$path" "$target"
  [ "$target" = /dev/null ] || exit 1
done
for exe_link in /proc/[0-9]*/exe
do
  exe=$(readlink "$exe_link" 2>/dev/null || true)
  case "${exe##*/}" in
    Eight.Capybara|frankenfirmware)
      printf 'ERROR=forbidden_process:%s\\n' "$exe" >&2
      exit 1
      ;;
  esac
done
owners=0
for fd_link in /proc/[0-9]*/fd/*
do
  target=$(readlink "$fd_link" 2>/dev/null || true)
  case "$target" in
    /dev/ttymxc2|/dev/i2c-1)
      printf 'unexpected_owner=%s:%s\\n' "$fd_link" "$target"
      owners=$((owners + 1))
      ;;
  esac
done
printf 'unexpected_owner_count=%s\\n' "$owners"
[ "$owners" -eq 0 ] || exit 1
printf 'machine_json_sha256='
sha256sum /opt/eight/config/machine.json | cut -d ' ' -f 1
printf '%s\\n' imx_uart_begin
cat /proc/tty/driver/IMX-uart
printf '%s\\n' imx_uart_end
"""


class WrapperError(RuntimeError):
    """Fail-closed local preflight, transport, or evidence error."""


class InvocationResult:
    """Recorded result of exactly one local or remote process invocation."""

    __slots__ = ("label", "returncode", "outcome", "stdout", "stderr")

    def __init__(
        self,
        label: str,
        returncode: Optional[int],
        outcome: str,
        stdout: pathlib.Path,
        stderr: pathlib.Path,
    ):
        self.label = label
        self.returncode = returncode
        self.outcome = outcome
        self.stdout = stdout
        self.stderr = stderr


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _write_exclusive(path: pathlib.Path, data: bytes) -> None:
    descriptor = os.open(
        str(path),
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
        0o600,
    )
    try:
        view = memoryview(data)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise WrapperError("short local evidence write")
            view = view[written:]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_text(path: pathlib.Path, text: str) -> None:
    _write_exclusive(path, text.encode("utf-8"))


def _require_label(label: str) -> None:
    if not re.fullmatch(r"[0-9]{2}-[a-z0-9-]+", label):
        raise WrapperError("invalid fixed invocation label")


def build_ssh_argv(command_id: str) -> Tuple[str, ...]:
    """Build one fixed SSH argv with the destination in exactly one slot."""

    if command_id not in REMOTE_COMMANDS:
        raise WrapperError("unknown fixed remote command")
    remote_command = REMOTE_COMMANDS[command_id]
    if SSH_DESTINATION in remote_command:
        raise WrapperError("destination appeared inside remote command")
    argv = (
        SSH_EXECUTABLE,
        *SSH_OPTIONS,
        SSH_DESTINATION,
        remote_command,
    )
    if argv.count(SSH_DESTINATION) != 1:
        raise WrapperError("SSH destination cardinality mismatch")
    destination_index = argv.index(SSH_DESTINATION)
    if destination_index != len(argv) - 2:
        raise WrapperError("SSH destination is not immediately before command")
    if argv[destination_index + 1] == SSH_DESTINATION:
        raise WrapperError("SSH destination landed in command position")
    return argv


def _record_argv(
    evidence_dir: pathlib.Path,
    label: str,
    argv: Sequence[str],
    stdin_data: bytes,
    remote: bool,
) -> None:
    record = {
        "argv": list(argv),
        "destination_count": (
            list(argv).count(SSH_DESTINATION) if remote else 0
        ),
        "kind": "remote" if remote else "local",
        "recorded_utc": _utc_now(),
        "stdin_bytes": len(stdin_data),
        "stdin_sha256": _sha256_bytes(stdin_data),
    }
    _write_exclusive(
        evidence_dir / "{}.argv.json".format(label),
        (json.dumps(record, sort_keys=True, indent=2) + "\n").encode("utf-8"),
    )


def _run_process(
    evidence_dir: pathlib.Path,
    label: str,
    argv: Sequence[str],
    stdin_data: bytes,
    timeout_seconds: float,
    remote: bool,
) -> InvocationResult:
    _require_label(label)
    if remote:
        if tuple(argv) != build_ssh_argv(_command_id_from_argv(argv)):
            raise WrapperError("remote argv was not built by fixed constructor")
    if any(item == "" for item in argv):
        raise WrapperError("empty process argument")

    _record_argv(evidence_dir, label, argv, stdin_data, remote)
    stdout_path = evidence_dir / "{}.stdout".format(label)
    stderr_path = evidence_dir / "{}.stderr".format(label)
    exit_path = evidence_dir / "{}.exit".format(label)
    result_path = evidence_dir / "{}.result.json".format(label)

    stdout_fd = os.open(
        str(stdout_path),
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
        0o600,
    )
    stderr_fd = os.open(
        str(stderr_path),
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
        0o600,
    )
    started = _utc_now()
    returncode: Optional[int] = None
    outcome = "launch-not-completed"
    try:
        with os.fdopen(stdout_fd, "wb", closefd=True) as stdout_handle:
            stdout_fd = -1
            with os.fdopen(stderr_fd, "wb", closefd=True) as stderr_handle:
                stderr_fd = -1
                try:
                    completed = subprocess.run(
                        list(argv),
                        input=stdin_data,
                        stdout=stdout_handle,
                        stderr=stderr_handle,
                        check=False,
                        timeout=timeout_seconds,
                    )
                except subprocess.TimeoutExpired:
                    outcome = "timeout-exit-unavailable"
                except OSError as exc:
                    outcome = "launch-error-exit-unavailable"
                    stderr_handle.write(
                        "LOCAL_LAUNCH_ERROR={}\n".format(exc).encode("utf-8")
                    )
                else:
                    returncode = completed.returncode
                    outcome = "exited"
                stdout_handle.flush()
                stderr_handle.flush()
                os.fsync(stdout_handle.fileno())
                os.fsync(stderr_handle.fileno())
    finally:
        if stdout_fd >= 0:
            os.close(stdout_fd)
        if stderr_fd >= 0:
            os.close(stderr_fd)

    exit_value = str(returncode) if returncode is not None else outcome
    _write_text(exit_path, exit_value + "\n")
    _write_exclusive(
        result_path,
        (
            json.dumps(
                {
                    "finished_utc": _utc_now(),
                    "outcome": outcome,
                    "returncode": returncode,
                    "started_utc": started,
                },
                sort_keys=True,
                indent=2,
            )
            + "\n"
        ).encode("utf-8"),
    )
    return InvocationResult(
        label,
        returncode,
        outcome,
        stdout_path,
        stderr_path,
    )


def _command_id_from_argv(argv: Sequence[str]) -> str:
    if len(argv) < 2 or argv[-2] != SSH_DESTINATION:
        raise WrapperError("remote argv destination position mismatch")
    matches = [
        command_id
        for command_id, command in REMOTE_COMMANDS.items()
        if argv[-1] == command
    ]
    if len(matches) != 1:
        raise WrapperError("remote command is not uniquely fixed")
    return matches[0]


def run_remote(
    evidence_dir: pathlib.Path,
    label: str,
    command_id: str,
    stdin_data: bytes = b"",
    timeout_seconds: float = 30.0,
) -> InvocationResult:
    """Run exactly one enumerated SSH operation and always record its exit."""

    return _run_process(
        evidence_dir,
        label,
        build_ssh_argv(command_id),
        stdin_data,
        timeout_seconds,
        remote=True,
    )


def run_local(
    evidence_dir: pathlib.Path,
    label: str,
    argv: Sequence[str],
    timeout_seconds: float = 30.0,
) -> InvocationResult:
    return _run_process(
        evidence_dir,
        label,
        tuple(argv),
        b"",
        timeout_seconds,
        remote=False,
    )


def _require_normal_exit(result: InvocationResult) -> None:
    if result.outcome != "exited" or result.returncode != 0:
        raise WrapperError(
            "{} did not exit zero ({}, {})".format(
                result.label,
                result.outcome,
                result.returncode,
            )
        )


def _read_bytes(path: pathlib.Path) -> bytes:
    return path.read_bytes()


def _read_pinned_file(repo_root: pathlib.Path, relative: str) -> bytes:
    if relative not in PINNED_FILES:
        raise WrapperError("attempted to read an unpinned source file")
    path = repo_root / relative
    data = path.read_bytes()
    if _sha256_bytes(data) != PINNED_FILES[relative]:
        raise WrapperError("pinned source changed before use: {}".format(relative))
    return data


def _parse_key_values(data: bytes) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for raw_line in data.decode("utf-8").splitlines():
        if "=" not in raw_line:
            continue
        key, value = raw_line.split("=", 1)
        result[key] = value
    return result


def _validate_manifest(repo_root: pathlib.Path) -> int:
    manifest = repo_root / "MANIFEST.sha256"
    count = 0
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        digest, relative = line.split("  ", 1)
        path = repo_root / relative
        if relative == "MANIFEST.sha256" or not path.is_file():
            raise WrapperError("manifest entry is invalid")
        if _sha256_file(path) != digest:
            raise WrapperError("manifest hash mismatch: {}".format(relative))
        count += 1
    return count


def _capture_local(
    argv: Sequence[str],
    cwd: Optional[pathlib.Path] = None,
) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            list(argv),
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=30.0,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WrapperError("local preflight command failed: {}".format(exc))


def _require_local_key_file(
    path: pathlib.Path,
    expected_mode: int,
    description: str,
) -> os.stat_result:
    if not path.is_absolute():
        raise WrapperError("{} path is not absolute".format(description))
    try:
        info = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise WrapperError("{} path is unavailable".format(description)) from exc
    if resolved != path:
        raise WrapperError("{} path contains a symlink".format(description))
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise WrapperError("{} is not a regular non-symlink".format(description))
    if stat.S_IMODE(info.st_mode) != expected_mode:
        raise WrapperError("{} mode mismatch".format(description))
    if info.st_uid != os.getuid() or info.st_gid != os.getgid():
        raise WrapperError("{} ownership mismatch".format(description))
    return info


def _validate_agent_identity(evidence_dir: pathlib.Path) -> None:
    public_info = _require_local_key_file(
        OWNER_PUBLIC_KEY,
        0o644,
        "owner public key",
    )
    agent_test = _capture_local(
        (
            SSH_ADD_EXECUTABLE,
            "-T",
            str(OWNER_PUBLIC_KEY),
        )
    )
    if agent_test.returncode != 0:
        raise WrapperError(
            "SSH agent lacks the matching time-limited owner identity"
        )
    _write_text(
        evidence_dir / "local-agent.txt",
        (
            "agent_key_test=pass\n"
            "public_key_mode={:04o}\n"
            "public_key_uid={}\n"
            "public_key_gid={}\n"
        ).format(
            stat.S_IMODE(public_info.st_mode),
            public_info.st_uid,
            public_info.st_gid,
        ),
    )


def _local_preflight(
    repo_root: pathlib.Path,
    evidence_dir: pathlib.Path,
) -> None:
    if os.getuid() != 1000 or os.geteuid() != 1000:
        raise WrapperError("wrapper requires the reviewed live-session UID")

    source_lines: List[str] = []
    for relative, expected in sorted(PINNED_FILES.items()):
        actual = _sha256_file(repo_root / relative)
        source_lines.append("{}  {}".format(actual, relative))
        if actual != expected:
            raise WrapperError("pinned source mismatch: {}".format(relative))
    _write_text(
        evidence_dir / "local-source-hashes.txt",
        "\n".join(source_lines) + "\n",
    )

    manifest_count = _validate_manifest(repo_root)
    _write_text(
        evidence_dir / "local-manifest-result.txt",
        "status=pass\nentries={}\n".format(manifest_count),
    )

    status = _capture_local(
        (GIT_EXECUTABLE, "status", "--porcelain=v1"),
        repo_root,
    )
    if status.returncode != 0 or status.stdout:
        raise WrapperError("repository is not clean")
    head = _capture_local((GIT_EXECUTABLE, "rev-parse", "HEAD"), repo_root)
    origin = _capture_local(
        (GIT_EXECUTABLE, "rev-parse", "origin/main"),
        repo_root,
    )
    if head.returncode or origin.returncode or head.stdout != origin.stdout:
        raise WrapperError("HEAD and origin/main do not match")
    _write_exclusive(
        evidence_dir / "local-repository-state.txt",
        b"head=" + head.stdout.strip() + b"\norigin=" + origin.stdout.strip() + b"\n",
    )

    known_lstat = KNOWN_HOSTS.lstat()
    if not stat.S_ISREG(known_lstat.st_mode):
        raise WrapperError("known-hosts path is not a regular file")
    if stat.S_ISLNK(known_lstat.st_mode):
        raise WrapperError("known-hosts path is a symlink")
    if stat.S_IMODE(known_lstat.st_mode) != 0o600:
        raise WrapperError("known-hosts mode mismatch")
    if known_lstat.st_uid != os.getuid():
        raise WrapperError("known-hosts owner mismatch")
    if _sha256_file(KNOWN_HOSTS) != KNOWN_HOSTS_SHA256:
        raise WrapperError("known-hosts hash mismatch")
    _write_text(
        evidence_dir / "local-known-hosts-state.txt",
        "sha256={}\nmode=0600\nuid={}\n".format(
            KNOWN_HOSTS_SHA256,
            known_lstat.st_uid,
        ),
    )

    _validate_agent_identity(evidence_dir)

    inventory = _capture_local(
        (
            LSBLK_EXECUTABLE,
            "-b",
            "-d",
            "-n",
            "-r",
            "-o",
            "PATH,SIZE,TYPE,RM",
        )
    )
    if inventory.returncode != 0:
        raise WrapperError("local block inventory failed")
    allowed_seen = False
    for line in inventory.stdout.decode().splitlines():
        fields = line.split()
        if len(fields) != 4:
            raise WrapperError("unexpected lsblk output")
        path, size_text, device_type, removable = fields
        size = int(size_text)
        if device_type != "disk" or removable != "1" or size == 0:
            continue
        if (
            path != ALLOWED_LIVE_REMOVABLE_DISK
            or size != ALLOWED_LIVE_REMOVABLE_BYTES
        ):
            raise WrapperError("unrelated nonzero removable media attached")
        allowed_seen = True
    if not allowed_seen:
        raise WrapperError("reviewed live removable disk not found")
    _write_exclusive(evidence_dir / "local-block-inventory.txt", inventory.stdout)


def _validate_snapshot(result: InvocationResult) -> Dict[str, str]:
    _require_normal_exit(result)
    values = _parse_key_values(_read_bytes(result.stdout))
    if EXPECTED_ROOT_TOKEN not in values.get("cmdline", "").split():
        raise WrapperError("snapshot root token mismatch")
    if values.get("unexpected_owner_count") != "0":
        raise WrapperError("snapshot found an unexpected hardware owner")
    if values.get("machine_json_sha256") != EXPECTED_MACHINE_JSON_SHA256:
        raise WrapperError("snapshot machine.json hash mismatch")
    for unit in (
        "frank.service",
        "dac.service",
        "capybara.service",
        "defibrillator.service",
    ):
        if values.get("unit_{}".format(unit)) != "masked":
            raise WrapperError("snapshot unit mask mismatch")
    return values


def _validate_c0(
    repo_root: pathlib.Path,
    evidence_dir: pathlib.Path,
    helper_result: InvocationResult,
    checker_label: str,
) -> bytes:
    _require_normal_exit(helper_result)
    checker = run_local(
        evidence_dir,
        checker_label,
        (
            sys.executable,
            str(repo_root / "scripts/check_pod3_pcal6416a_state_read.py"),
            str(helper_result.stdout),
            str(helper_result.stderr),
        ),
    )
    _require_normal_exit(checker)
    raw = _read_bytes(helper_result.stdout)
    if raw != EXPECTED_PCAL_STATE:
        raise WrapperError("PCAL state is not exact communications-enabled state")
    metadata = _parse_key_values(_read_bytes(helper_result.stderr))
    if metadata.get("C0_REGISTER_DATA_WRITE_BYTES") != "0":
        raise WrapperError("PCAL helper reported register-data write bytes")
    return raw


def _parse_uart_counter(data: bytes) -> Tuple[int, int]:
    text = data.decode("utf-8").strip()
    match = re.fullmatch(
        r"2: uart:IMX .* tx:([0-9]+) rx:([0-9]+)(?: .*)?",
        text,
    )
    if not match:
        raise WrapperError("Frozen UART counter line is malformed")
    if re.search(r" (?:fe|pe|brk|oe):[1-9][0-9]*", text):
        raise WrapperError("Frozen UART reports a nonzero error counter")
    return int(match.group(1)), int(match.group(2))


def _finalize_evidence(
    evidence_dir: pathlib.Path,
    status_name: str,
    status: Dict[str, str],
) -> None:
    lines = ["{}={}".format(key, status[key]) for key in sorted(status)]
    _write_text(evidence_dir / status_name, "\n".join(lines) + "\n")

    inventory_lines = []
    for path in sorted(evidence_dir.iterdir(), key=lambda item: item.name):
        if not path.is_file() or path.name == "evidence-inventory.txt":
            continue
        info = path.stat()
        inventory_lines.append(
            "{} {}:{} {} {}".format(
                oct(stat.S_IMODE(info.st_mode))[2:],
                info.st_uid,
                info.st_gid,
                info.st_size,
                path.name,
            )
        )
    _write_text(
        evidence_dir / "evidence-inventory.txt",
        "\n".join(inventory_lines) + "\n",
    )

    hash_lines = []
    for path in sorted(evidence_dir.iterdir(), key=lambda item: item.name):
        if not path.is_file() or path.name == "evidence-hashes.txt":
            continue
        hash_lines.append("{}  {}".format(_sha256_file(path), path.name))
    _write_text(
        evidence_dir / "evidence-hashes.txt",
        "\n".join(hash_lines) + "\n",
    )

    for path in evidence_dir.iterdir():
        if path.is_file():
            info = path.stat()
            if stat.S_IMODE(info.st_mode) != 0o600:
                raise WrapperError("evidence file mode mismatch")
            if info.st_uid != os.getuid() or info.st_gid != os.getgid():
                raise WrapperError("evidence file ownership mismatch")


def _make_evidence_dir() -> pathlib.Path:
    runtime_root = pathlib.Path("/run/user/{}".format(os.getuid()))
    if not runtime_root.is_dir():
        raise WrapperError("per-user runtime directory is absent")
    path = pathlib.Path(
        tempfile.mkdtemp(prefix="pod3-ping-live.", dir=str(runtime_root))
    )
    os.chmod(path, 0o700)
    return path


def execute_once(repo_root: pathlib.Path) -> Tuple[int, pathlib.Path]:
    evidence_dir = _make_evidence_dir()
    errors: List[str] = []
    authorization_consumed = False
    ping_attempted = False
    status: Dict[str, str] = {
        "authorization_consumed": "no",
        "started_utc": _utc_now(),
        "status": "failed",
    }

    try:
        _local_preflight(repo_root, evidence_dir)
        strict = run_remote(
            evidence_dir,
            "01-strict-preflight",
            "strict-preflight",
        )
        _require_normal_exit(strict)
        pre_snapshot_result = run_remote(
            evidence_dir,
            "02-pre-snapshot",
            "snapshot",
            SNAPSHOT_SCRIPT,
        )
        pre_snapshot = _validate_snapshot(pre_snapshot_result)

        c0_before_result = run_remote(
            evidence_dir,
            "03-c0-before",
            "python-helper",
            _read_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        c0_before = _validate_c0(
            repo_root,
            evidence_dir,
            c0_before_result,
            "03-c0-before-checker",
        )

        uart_before_result = run_remote(
            evidence_dir,
            "04-uart-before",
            "uart-counter",
        )
        _require_normal_exit(uart_before_result)
        tx_before, rx_before = _parse_uart_counter(
            _read_bytes(uart_before_result.stdout)
        )

        _write_text(
            evidence_dir / "PING_INVOCATION_STARTED",
            "authorization=one-reviewed-ping\nstarted_utc={}\n".format(
                _utc_now()
            ),
        )
        authorization_consumed = True
        status["authorization_consumed"] = "yes"
        ping_attempted = True
        ping_result = run_remote(
            evidence_dir,
            "05-ping",
            "python-helper",
            _read_pinned_file(
                repo_root,
                "scripts/ping_pod3_frozen_mode_once.py",
            ),
            timeout_seconds=20.0,
        )

        # These four post-Ping operations are each attempted exactly once.
        uart_after_result = run_remote(
            evidence_dir,
            "06-uart-after",
            "uart-counter",
        )
        c0_after_result = run_remote(
            evidence_dir,
            "07-c0-after",
            "python-helper",
            _read_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        post_snapshot_result = run_remote(
            evidence_dir,
            "08-post-snapshot",
            "snapshot",
            SNAPSHOT_SCRIPT,
        )

        ping_checker = run_local(
            evidence_dir,
            "05-ping-checker",
            (
                sys.executable,
                str(repo_root / "scripts/check_pod3_frozen_mode_ping.py"),
                str(ping_result.stderr),
                str(ping_result.stdout),
            ),
        )
        c0_after = _validate_c0(
            repo_root,
            evidence_dir,
            c0_after_result,
            "07-c0-after-checker",
        )
        post_snapshot = _validate_snapshot(post_snapshot_result)

        _require_normal_exit(ping_result)
        _require_normal_exit(ping_checker)
        _require_normal_exit(uart_after_result)
        if c0_after != c0_before:
            raise WrapperError("PCAL bracket changed")
        if pre_snapshot.get("boot_id") != post_snapshot.get("boot_id"):
            raise WrapperError("boot ID changed")
        try:
            if float(post_snapshot["uptime"]) <= float(pre_snapshot["uptime"]):
                raise WrapperError("uptime did not advance")
        except (KeyError, ValueError) as exc:
            raise WrapperError("snapshot uptime is invalid") from exc

        tx_after, rx_after = _parse_uart_counter(
            _read_bytes(uart_after_result.stdout)
        )
        response = _read_bytes(ping_result.stdout)
        ping_metadata = _parse_key_values(_read_bytes(ping_result.stderr))
        ping_acceptance = _parse_key_values(_read_bytes(ping_checker.stdout))

        if tx_after - tx_before != 5:
            raise WrapperError("Ping UART TX delta is not exactly five")
        if rx_after - rx_before != len(response):
            raise WrapperError("Ping UART RX delta does not equal raw response")
        if ping_metadata.get("B2_PING_TRANSMIT_STATE") != "one-complete-write":
            raise WrapperError("Ping transmit state is not one complete write")
        if ping_metadata.get("B2_PING_WRITE_CALLS") != "1":
            raise WrapperError("Ping write-call count mismatch")
        if ping_metadata.get("B2_PING_WRITE_BYTES") != "5":
            raise WrapperError("Ping write-byte count mismatch")
        outcome = ping_acceptance.get("B2_PROTOCOL_OUTCOME", "")
        if outcome not in (
            "positive-bootloader-pong",
            "positive-firmware-pong",
        ):
            raise WrapperError("Ping did not return one accepted Pong")

        status.update(
            {
                "boot_id_after": post_snapshot["boot_id"],
                "boot_id_before": pre_snapshot["boot_id"],
                "c0_after": c0_after.hex(),
                "c0_before": c0_before.hex(),
                "finished_utc": _utc_now(),
                "ping_protocol_outcome": outcome,
                "ping_response_bytes": str(len(response)),
                "ping_response_sha256": _sha256_bytes(response),
                "status": "success",
                "uart_rx_after": str(rx_after),
                "uart_rx_before": str(rx_before),
                "uart_rx_delta": str(rx_after - rx_before),
                "uart_tx_after": str(tx_after),
                "uart_tx_before": str(tx_before),
                "uart_tx_delta": str(tx_after - tx_before),
            }
        )
    except WrapperError as exc:
        errors.append(str(exc))
    except BaseException as exc:
        errors.append(
            "unexpected {}: {}".format(type(exc).__name__, str(exc))
        )

    status["authorization_consumed"] = (
        "yes" if authorization_consumed else "no"
    )
    status["ping_attempted"] = "yes" if ping_attempted else "no"
    if errors:
        status["errors"] = " | ".join(error.replace("\n", " ") for error in errors)
        status["finished_utc"] = _utc_now()
    status_name = (
        "STATUS_SUCCESS" if status.get("status") == "success" else "STATUS_FAILED"
    )
    _finalize_evidence(evidence_dir, status_name, status)
    return (0 if status.get("status") == "success" else 1), evidence_dir


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] != EXECUTE_TOKEN:
        print(
            "usage: run_pod3_bracketed_bootloader_ping_once.py "
            + EXECUTE_TOKEN,
            file=sys.stderr,
        )
        return 64

    os.umask(0o077)
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    try:
        returncode, evidence_dir = execute_once(repo_root)
    except WrapperError as exc:
        print("PING_WRAPPER_STATUS=failed", file=sys.stderr)
        print(
            "PING_WRAPPER_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    print("PING_WRAPPER_EVIDENCE_DIR={}".format(evidence_dir))
    print(
        "PING_WRAPPER_STATUS={}".format(
            "success" if returncode == 0 else "failed"
        )
    )
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
