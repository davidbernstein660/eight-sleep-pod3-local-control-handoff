#!/usr/bin/env python3
"""Run one fixed cold-start-to-bounded-prime D-1 sequence.

This laptop-side wrapper composes already-reviewed, purpose-built helpers:

    owner/privacy snapshot
    -> read exact cold PCAL state
    -> enable only Frozen communications P0_1
    -> prove the exact enabled PCAL state
    -> one literal bootloader Ping
    -> one literal Jump-to-Firmware
    -> prove expected application version/build
    -> one 120-second bounded prime with exact cancel plus reset fallback
    -> prove the PCAL/privacy bracket remained intact

The wrapper accepts one exact execution token, exposes no caller-selected
command, duration, frame, device, address, or retry, and has one global
deadline. Prime stderr is teed live so the owner sees the source-frozen
duration, monotonic deadline, expected UTC cancel time, exact frame hashes,
and independent-stopwatch instruction before the start write.

The prime helper, read-only UART guard, and fixed reset-hold helper are
staged only in a fresh root-owned directory under /run, hash-verified there,
and deleted after use. No persistent Pod filesystem is mounted or written.
This source does not authorize execution.
"""

import base64
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import select
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple


EXECUTE_TOKEN = "--execute-one-reviewed-d1-bounded-prime"

BASE_WRAPPER_RELATIVE = (
    "scripts/run_pod3_bracketed_bootloader_ping_once.py"
)
BASE_WRAPPER_SHA256 = (
    "7341523856f265d3b243092d94bf830c"
    "7e7f04644c31d119089cacefee997daf"
)

# Exact hashes for the current offline D-1 candidate. Focused review and
# separate owner authorization remain mandatory before any live execution.
D1_PINNED_FILES: Dict[str, str] = {
    "scripts/read_pod3_pcal6416a_state_once.py": (
        "0525d892012787c26d9f444c3fc9ee05"
        "f8596a7c585403643661ae6e493335d0"
    ),
    "scripts/check_pod3_pcal6416a_state_read.py": (
        "9484ead1f41e56151f4d0001b7546d7"
        "a3282163f86c3a1ea34c19a1298956d55"
    ),
    "scripts/enable_pod3_frozen_comm_once.py": (
        "8b865f44f86908d0b90afd968e2f425d"
        "9f3d1013a4c303434fc4bd3719d60677"
    ),
    "scripts/check_pod3_frozen_comm_enable.py": (
        "6398aab4df3f0d48416ca56925b50c4b"
        "ee170e1d6743d9f75c9fe4742b024e7e"
    ),
    "scripts/ping_pod3_frozen_mode_once.py": (
        "d1a43d52e9923183f554ebd3328c0373"
        "28f2f81122ffbc6924fb1842d9b9f1be"
    ),
    "scripts/check_pod3_frozen_mode_ping.py": (
        "c8a814c96830c763e19eb07ce20722427"
        "12c5589c260dfeb74541d1ae8cbf481"
    ),
    "scripts/jump_pod3_frozen_to_firmware_once.py": (
        "54c386bdfd3e98562cac25a0f590a2cd"
        "3f99ae12edfa3a163b1e99f49ad1ffc8"
    ),
    "scripts/check_pod3_frozen_firmware_transition.py": (
        "97a2844c4252856c94aa507231810a125"
        "d7583f1dfdb087875dec34bbdfc713a"
    ),
    "scripts/pod3_frozen_uart_read_guard.py": (
        "9118769cb16cc8094702e472958d4b445"
        "d7a0d73285a52301aeda4af82c4513b"
    ),
    "scripts/hold_pod3_frozen_reset_once.py": (
        "41a07294ccb2114ff09a77d94b7843ba6"
        "a469d42db118007d3f78e3a65c4a7dd"
    ),
    "scripts/prime_pod3_frozen_bounded_once.py": (
        "b67c62d671bd309536c82afc78e7e79c"
        "59ff7870f0f955aa41bea1b92f79c173"
    ),
    "scripts/check_pod3_frozen_bounded_prime.py": (
        "e95d1266e22d465268050a1a5c203218"
        "35f7dd98aa149194379534fe0108c1b2"
    ),
    "scripts/check_pod3_frozen_prime_failure.py": (
        "0869e867166aeaf664a782ef970a6b511"
        "59c9a21729dc0eb9f72a76930e562dd"
    ),
    "tests/test_prime_pod3_frozen_bounded_once.py": (
        "d2d406545c3cc8700998c34df4e6e287"
        "62f72235d609dd8c69a635af06c8469c"
    ),
}

# The exact reset-capable helper must remain identical to the ordinary D-1
# source pin. Removing or bypassing this independent interlock is forbidden.
RESET_FALLBACK_PRIME_HELPER_SHA256: str = (
    "b67c62d671bd309536c82afc78e7e79c"
    "59ff7870f0f955aa41bea1b92f79c173"
)

COLD_PCAL_STATE = bytes.fromhex("ff7fff77")
ENABLED_PCAL_STATE = bytes.fromhex("fd7ffd77")
EXPECTED_PING_OUTCOME = "positive-bootloader-pong"
EXPECTED_TRANSITION_OUTCOME = "positive-expected-application-startup"

GLOBAL_DEADLINE_SECONDS = 900.0
PRIME_PROCESS_DEADLINE_SECONDS = 210.0
# Covers the bounded terminal alert plus TERM, KILL, and the final defensive
# wait even if the local SSH process resists both earlier waits.
PRIME_PROCESS_TEARDOWN_SECONDS = 12.0
REMOTE_STAGE_DEADLINE_SECONDS = 30.0
LOCAL_CHECK_DEADLINE_SECONDS = 30.0
OPERATOR_WRITE_DEADLINE_SECONDS = 2.0
EXPECTED_UART_TX_DELTA = 5 + 5 + 5 + 6
PRIME_STAGE_ROOT = "/run/pod3-d1-prime-reviewed"
PRIME_STAGE_GUARD = "pod3_frozen_uart_read_guard.py"
PRIME_STAGE_RESET_HOLD = "hold_pod3_frozen_reset_once.py"
PRIME_STAGE_HELPER = "prime_pod3_frozen_bounded_once.py"
PRIME_STAGE_SUPERVISOR = "supervisor.py"
PRIME_STAGE_EXPECTED_UID = 0
PRIME_STAGE_EXPECTED_GID = 0
PRIME_REMOTE_COMMAND = (
    "sudo -n /usr/bin/python3 -B "
    + PRIME_STAGE_ROOT
    + "/"
    + PRIME_STAGE_SUPERVISOR
)
PRESTART_OFFER_FIXED: Dict[str, str] = {
    "P0B_PRESTART_EVIDENCE_VERSION": "1",
    "P0B_PRESTART_AUTHORIZED_DURATION_SECONDS": "120",
    "P0B_PRESTART_START_FRAME_SHA256": (
        "8e3dddd9ef1b43cb78007ebe1f9da7f23a07dffbe53a02966b7fa166184e4019"
    ),
    "P0B_PRESTART_CANCEL_FRAME_SHA256": (
        "ea92e18ded726c0ff065ef825b51a2dd67b81e8112046c59e55de586212e50c7"
    ),
    "P0B_PRESTART_CANCEL_ARMED": "yes",
    "P0B_PRESTART_OPERATOR_ACK_REQUIRED": "yes",
    "P0B_PRESTART_OWNER_STOPWATCH": (
        "START_NOW_FOR_120_SECONDS_AND_EXPECT_AUTOMATIC_CANCEL"
    ),
    "P0B_PRESTART_RESERVOIR_ABORT_ACTION": (
        "WATCH_CONTINUOUSLY_REMOVE_POD_POWER_NOW_IF_LEVEL_APPROACHES_"
        "PUMP_INLET_TOP_UP_BEFORE_ANY_FURTHER_PRIME"
    ),
    "P0B_PRESTART_READY": "yes",
}
PRESTART_OFFER_DYNAMIC = {
    "P0B_PRESTART_MONOTONIC_DEADLINE_NS",
    "P0B_PRESTART_EXPECTED_CANCEL_UTC",
}

CRITICAL_MASKED_UNITS: Tuple[str, ...] = (
    "bluetooth.service",
    "burrow.service",
    "capybara.service",
    "dac.service",
    "defibrillator.service",
    "frank.service",
    "jetstream-uploader.service",
    "nats-server.service",
    "persistent-manager.service",
    "persistent.mount",
    "swupdate.service",
    "swupdate.socket",
    "vector.service",
)

SNAPSHOT_EXTENSION = b"""\
printf 'p3_read_only='
lsblk -dnro RO /dev/mmcblk2p3
p3_mount_count=$(findmnt -rn -S /dev/mmcblk2p3 | wc -l)
printf 'p3_mount_count=%s\\n' "$p3_mount_count"
[ "$p3_mount_count" -eq 0 ] || exit 1
sensor_owners=0
for fd_link in /proc/[0-9]*/fd/*
do
  target=$(readlink "$fd_link" 2>/dev/null || true)
  if [ "$target" = /dev/ttymxc0 ]
  then
    printf 'unexpected_sensor_owner=%s\\n' "$fd_link"
    sensor_owners=$((sensor_owners + 1))
  fi
done
printf 'sensor_owner_count=%s\\n' "$sensor_owners"
[ "$sensor_owners" -eq 0 ] || exit 1
"""


class D1WrapperError(RuntimeError):
    """The D-1 sequence cannot preserve its fixed reviewed boundary."""


class D1PrimeFailure(D1WrapperError):
    """A verified failed prime with explicit independent stop evidence."""

    def __init__(
        self,
        message: str,
        *,
        stop_confirmed: bool,
        reset_confirmed: bool,
    ):
        super().__init__(message)
        self.stop_confirmed = stop_confirmed
        self.reset_confirmed = reset_confirmed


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


def _require_reviewed_reset_fallback(repo_root: pathlib.Path) -> None:
    """Block all live setup/contact until the reset-capable helper is pinned."""

    relative = "scripts/prime_pod3_frozen_bounded_once.py"
    reviewed = RESET_FALLBACK_PRIME_HELPER_SHA256
    if reviewed is None:
        raise D1WrapperError(
            "D-1 live execution is disabled until the automatic PCAL P0_0 "
            "reset fallback is implemented, tested, reviewed, and hash-pinned"
        )
    expected = D1_PINNED_FILES.get(relative)
    if expected != reviewed:
        raise D1WrapperError(
            "reset-fallback helper hash is not the exact D-1 pinned hash"
        )
    path = repo_root / relative
    if not path.is_file() or _sha256_file(path) != reviewed:
        raise D1WrapperError(
            "reset-fallback helper file does not match its reviewed hash"
        )


def _load_hash_pinned_base(repo_root: pathlib.Path) -> Any:
    path = repo_root / BASE_WRAPPER_RELATIVE
    try:
        info = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise D1WrapperError("base wrapper is unavailable") from exc
    if resolved != path:
        raise D1WrapperError("base wrapper path contains a symlink")
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise D1WrapperError(
            "base wrapper is not a regular non-symlink"
        )
    if _sha256_file(path) != BASE_WRAPPER_SHA256:
        raise D1WrapperError("base wrapper hash mismatch")
    spec = importlib.util.spec_from_file_location(
        "pod3_hash_pinned_d1_base",
        path,
    )
    if spec is None or spec.loader is None:
        raise D1WrapperError("cannot load hash-pinned base wrapper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_d1_pinned_file(
    repo_root: pathlib.Path,
    relative: str,
) -> bytes:
    expected = D1_PINNED_FILES.get(relative)
    if expected is None or expected == "TO_BE_PINNED":
        raise D1WrapperError(
            "D-1 source is not review-pinned: {}".format(relative)
        )
    data = (repo_root / relative).read_bytes()
    if _sha256_bytes(data) != expected:
        raise D1WrapperError(
            "D-1 source changed before use: {}".format(relative)
        )
    return data


def _validate_d1_pins(
    repo_root: pathlib.Path,
    evidence_dir: pathlib.Path,
    base: Any,
) -> None:
    lines = [
        "{}  {}".format(BASE_WRAPPER_SHA256, BASE_WRAPPER_RELATIVE)
    ]
    for relative, expected in sorted(D1_PINNED_FILES.items()):
        if expected == "TO_BE_PINNED":
            raise D1WrapperError(
                "D-1 source pin remains unresolved: {}".format(relative)
            )
        actual = _sha256_file(repo_root / relative)
        lines.append("{}  {}".format(actual, relative))
        if actual != expected:
            raise D1WrapperError(
                "D-1 source pin mismatch: {}".format(relative)
            )
    base._write_text(
        evidence_dir / "local-d1-source-hashes.txt",
        "\n".join(lines) + "\n",
    )


def _make_evidence_dir() -> pathlib.Path:
    runtime_root = pathlib.Path("/run/user/{}".format(os.getuid()))
    if not runtime_root.is_dir():
        raise D1WrapperError("per-user runtime directory is absent")
    path = pathlib.Path(
        tempfile.mkdtemp(
            prefix="pod3-d1-prime-live.",
            dir=str(runtime_root),
        )
    )
    os.chmod(path, 0o700)
    return path


def _remaining(
    global_deadline: float,
    monotonic=time.monotonic,
) -> float:
    remaining = global_deadline - monotonic()
    if remaining <= 0:
        raise D1WrapperError("global D-1 deadline expired")
    return remaining


def _stage_timeout(
    global_deadline: float,
    limit: float,
) -> float:
    return min(limit, _remaining(global_deadline))


def _run_remote(
    base: Any,
    evidence_dir: pathlib.Path,
    label: str,
    command_id: str,
    global_deadline: float,
    stdin_data: bytes = b"",
    limit: float = REMOTE_STAGE_DEADLINE_SECONDS,
):
    return base.run_remote(
        evidence_dir,
        label,
        command_id,
        stdin_data,
        timeout_seconds=_stage_timeout(global_deadline, limit),
    )


def _run_local_checker(
    base: Any,
    evidence_dir: pathlib.Path,
    label: str,
    argv: Sequence[str],
    global_deadline: float,
):
    return base.run_local(
        evidence_dir,
        label,
        tuple(argv),
        timeout_seconds=_stage_timeout(
            global_deadline,
            LOCAL_CHECK_DEADLINE_SECONDS,
        ),
    )


def _validate_snapshot(
    base: Any,
    result: Any,
) -> Dict[str, str]:
    values = base._validate_snapshot(result)
    if values.get("p3_read_only") not in ("0", "1"):
        raise D1WrapperError("eMMC p3 read-only observation is invalid")
    if values.get("p3_mount_count") != "0":
        raise D1WrapperError("eMMC p3 is mounted")
    if values.get("sensor_owner_count") != "0":
        raise D1WrapperError("Sensor UART has an owner")
    for unit in CRITICAL_MASKED_UNITS:
        if values.get("unit_{}".format(unit)) != "masked":
            raise D1WrapperError(
                "critical unit is not masked: {}".format(unit)
            )
    return values


def _snapshot_script(base: Any) -> bytes:
    unit_script = [
        "for unit in {}".format(" ".join(CRITICAL_MASKED_UNITS)),
        "do",
        '  state=$(systemctl is-enabled "$unit" 2>&1 || true)',
        '  printf "unit_%s=%s\\\\n" "$unit" "$state"',
        '  [ "$state" = masked ] || exit 1',
        "done",
    ]
    return (
        base.SNAPSHOT_SCRIPT
        + ("\n".join(unit_script) + "\n").encode("ascii")
        + SNAPSHOT_EXTENSION
    )


def _validate_pcal_read(
    repo_root: pathlib.Path,
    base: Any,
    evidence_dir: pathlib.Path,
    result: Any,
    checker_label: str,
    expected: bytes,
    global_deadline: float,
) -> bytes:
    base._require_normal_exit(result)
    checker = _run_local_checker(
        base,
        evidence_dir,
        checker_label,
        (
            sys.executable,
            str(repo_root / "scripts/check_pod3_pcal6416a_state_read.py"),
            str(result.stdout),
            str(result.stderr),
        ),
        global_deadline,
    )
    base._require_normal_exit(checker)
    raw = base._read_bytes(result.stdout)
    if raw != expected:
        raise D1WrapperError(
            "PCAL state mismatch: expected {}, received {}".format(
                expected.hex(),
                raw.hex(),
            )
        )
    metadata = base._parse_key_values(base._read_bytes(result.stderr))
    if metadata.get("C0_REGISTER_DATA_WRITE_BYTES") != "0":
        raise D1WrapperError("read-only PCAL helper reported a write")
    return raw


def _validate_enable(
    repo_root: pathlib.Path,
    base: Any,
    evidence_dir: pathlib.Path,
    result: Any,
    global_deadline: float,
) -> None:
    base._require_normal_exit(result)
    checker = _run_local_checker(
        base,
        evidence_dir,
        "04-enable-checker",
        (
            sys.executable,
            str(repo_root / "scripts/check_pod3_frozen_comm_enable.py"),
            str(result.stdout),
            str(result.stderr),
        ),
        global_deadline,
    )
    base._require_normal_exit(checker)
    report = base._parse_key_values(base._read_bytes(checker.stdout))
    for key in (
        "C1_ONLY_P0_1_CHANGED",
        "C1_PORT1_UNCHANGED",
        "C1_RESET_SAFE",
        "C1_COMM_ENABLED",
    ):
        if report.get(key) != "yes":
            raise D1WrapperError(
                "communications-enable proof failed: {}".format(key)
            )


def _validate_ping(
    repo_root: pathlib.Path,
    base: Any,
    evidence_dir: pathlib.Path,
    result: Any,
    global_deadline: float,
) -> None:
    base._require_normal_exit(result)
    checker = _run_local_checker(
        base,
        evidence_dir,
        "07-ping-checker",
        (
            sys.executable,
            str(repo_root / "scripts/check_pod3_frozen_mode_ping.py"),
            str(result.stderr),
            str(result.stdout),
        ),
        global_deadline,
    )
    base._require_normal_exit(checker)
    report = base._parse_key_values(base._read_bytes(checker.stdout))
    if report.get("B2_PROTOCOL_OUTCOME") != EXPECTED_PING_OUTCOME:
        raise D1WrapperError("Frozen did not prove cold bootloader mode")


def _validate_transition(
    repo_root: pathlib.Path,
    base: Any,
    evidence_dir: pathlib.Path,
    result: Any,
    global_deadline: float,
) -> None:
    base._require_normal_exit(result)
    checker = _run_local_checker(
        base,
        evidence_dir,
        "08-jump-checker",
        (
            sys.executable,
            str(
                repo_root
                / "scripts/check_pod3_frozen_firmware_transition.py"
            ),
            "--metadata",
            str(result.stderr),
            "--raw",
            str(result.stdout),
        ),
        global_deadline,
    )
    base._require_normal_exit(checker)
    report = base._parse_key_values(base._read_bytes(checker.stdout))
    if report.get("T1_PROTOCOL_OUTCOME") != EXPECTED_TRANSITION_OUTCOME:
        raise D1WrapperError("expected Frozen application did not start")
    if report.get("T1_EXPECTED_FW_VERSION_COUNT") != "1":
        raise D1WrapperError("expected firmware version was not unique")
    if report.get("T1_EXPECTED_FW_BUILD_COUNT") != "1":
        raise D1WrapperError("expected firmware build was not unique")
    if report.get("T1_UNEXPECTED_FW_VERSION_COUNT") != "0":
        raise D1WrapperError("unexpected firmware version was observed")
    _validate_exact_application_identity(
        repo_root,
        base,
        evidence_dir,
        base._read_bytes(result.stdout),
    )


def _validate_exact_application_identity(
    repo_root: pathlib.Path,
    base: Any,
    evidence_dir: pathlib.Path,
    raw: bytes,
) -> None:
    """Require one exact version/build and no conflicting identity."""

    path = (
        repo_root
        / "scripts"
        / "check_pod3_frozen_firmware_transition.py"
    )
    if _sha256_file(path) != D1_PINNED_FILES[
        "scripts/check_pod3_frozen_firmware_transition.py"
    ]:
        raise D1WrapperError("transition checker changed before identity audit")
    spec = importlib.util.spec_from_file_location(
        "pod3_d1_exact_transition_checker",
        path,
    )
    if spec is None or spec.loader is None:
        raise D1WrapperError("cannot load transition parser for identity audit")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        frames, _trailing = module.parse_framed_prefix(raw)
    except module.ProtocolError as exc:
        raise D1WrapperError(
            "transition stream failed exact identity parsing"
        ) from exc

    expected_version = b"FW: Firmware initialized v1.4.122"
    expected_build = b"FW: d5b41de*"
    diagnostics = []
    for payload in frames:
        if not payload or payload[0] != 0x07:
            continue
        if (
            len(payload) < 3
            or payload[1] != len(payload) - 2
        ):
            raise D1WrapperError(
                "Frozen application diagnostic envelope is malformed"
            )
        diagnostics.append(payload[2:])
    version_candidates = [
        diagnostic
        for diagnostic in diagnostics
        if diagnostic.startswith(b"FW: Firmware initialized v")
    ]
    build_pattern = re.compile(rb"FW: [0-9a-f]{7,40}\*?")
    build_candidates = [
        diagnostic
        for diagnostic in diagnostics
        if build_pattern.fullmatch(diagnostic)
    ]
    exact_version_count = version_candidates.count(expected_version)
    exact_build_count = build_candidates.count(expected_build)
    unexpected_version_count = sum(
        payload != expected_version for payload in version_candidates
    )
    unexpected_build_count = sum(
        payload != expected_build for payload in build_candidates
    )
    if (
        exact_version_count != 1
        or exact_build_count != 1
        or len(version_candidates) != 1
        or len(build_candidates) != 1
        or unexpected_version_count
        or unexpected_build_count
    ):
        raise D1WrapperError(
            "Frozen application identity is absent, duplicated, or conflicting"
        )
    base._write_text(
        evidence_dir / "08-jump-exact-identity",
        (
            "expected_build_count=1\n"
            "expected_version_count=1\n"
            "unexpected_build_count=0\n"
            "unexpected_version_count=0\n"
        ),
    )


def _build_prime_supervisor() -> bytes:
    expected = {
        PRIME_STAGE_GUARD: D1_PINNED_FILES[
            "scripts/pod3_frozen_uart_read_guard.py"
        ],
        PRIME_STAGE_RESET_HOLD: D1_PINNED_FILES[
            "scripts/hold_pod3_frozen_reset_once.py"
        ],
        PRIME_STAGE_HELPER: D1_PINNED_FILES[
            "scripts/prime_pod3_frozen_bounded_once.py"
        ],
    }
    expected_literal = json.dumps(
        expected,
        sort_keys=True,
        separators=(",", ":"),
    )
    source = (
        "import hashlib\n"
        "import json\n"
        "import os\n"
        "import pathlib\n"
        "import runpy\n"
        "import stat\n"
        "import sys\n"
        "ROOT = pathlib.Path({!r})\n".format(PRIME_STAGE_ROOT)
        + "EXPECTED = json.loads({!r})\n".format(expected_literal)
        + "SUPERVISOR = {!r}\n".format(PRIME_STAGE_SUPERVISOR)
        + "EXPECTED_UID = {!r}\n".format(PRIME_STAGE_EXPECTED_UID)
        + "EXPECTED_GID = {!r}\n".format(PRIME_STAGE_EXPECTED_GID)
        + "names = set(os.listdir(ROOT))\n"
        + "if names != set(EXPECTED) | {SUPERVISOR}:\n"
        + "    raise RuntimeError('D-1 staged inventory mismatch')\n"
        + "root_info = ROOT.lstat()\n"
        + "if (not stat.S_ISDIR(root_info.st_mode) or\n"
        + "        stat.S_IMODE(root_info.st_mode) != 0o700 or\n"
        + "        root_info.st_uid != EXPECTED_UID or\n"
        + "        root_info.st_gid != EXPECTED_GID):\n"
        + "    raise RuntimeError('D-1 staged root metadata mismatch')\n"
        + "for name, expected in EXPECTED.items():\n"
        + "    path = ROOT / name\n"
        + "    info = path.lstat()\n"
        + "    if (not stat.S_ISREG(info.st_mode) or\n"
        + "            stat.S_IMODE(info.st_mode) != 0o600 or\n"
        + "            info.st_uid != EXPECTED_UID or\n"
        + "            info.st_gid != EXPECTED_GID):\n"
        + "        raise RuntimeError('D-1 staged file metadata mismatch')\n"
        + "    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:\n"
        + "        raise RuntimeError('D-1 staged file hash mismatch')\n"
        + "supervisor_info = (ROOT / SUPERVISOR).lstat()\n"
        + "if (not stat.S_ISREG(supervisor_info.st_mode) or\n"
        + "        stat.S_IMODE(supervisor_info.st_mode) != 0o600 or\n"
        + "        supervisor_info.st_uid != EXPECTED_UID or\n"
        + "        supervisor_info.st_gid != EXPECTED_GID):\n"
        + "    raise RuntimeError('D-1 supervisor metadata mismatch')\n"
        + "exit_code = 1\n"
        + "try:\n"
        + "    helper = ROOT / {!r}\n".format(PRIME_STAGE_HELPER)
        + "    sys.argv = [str(helper)]\n"
        + "    try:\n"
        + "        runpy.run_path(str(helper), run_name='__main__')\n"
        + "    except SystemExit as exc:\n"
        + "        if exc.code is None:\n"
        + "            exit_code = 0\n"
        + "        elif isinstance(exc.code, int):\n"
        + "            exit_code = exc.code\n"
        + "        else:\n"
        + "            raise\n"
        + "finally:\n"
        + "    cleanup_errors = []\n"
        + "    for name in sorted(set(EXPECTED) | {SUPERVISOR}):\n"
        + "        try:\n"
        + "            (ROOT / name).unlink()\n"
        + "        except BaseException as exc:\n"
        + "            cleanup_errors.append(str(exc))\n"
        + "    try:\n"
        + "        ROOT.rmdir()\n"
        + "    except BaseException as exc:\n"
        + "        cleanup_errors.append(str(exc))\n"
        + "    if cleanup_errors:\n"
        + "        raise RuntimeError('D-1 staged cleanup failed')\n"
        + "raise SystemExit(exit_code)\n"
    )
    return source.encode("ascii")


def _build_prime_stage_source(repo_root: pathlib.Path) -> bytes:
    files = (
        (
            PRIME_STAGE_GUARD,
            "scripts/pod3_frozen_uart_read_guard.py",
        ),
        (
            PRIME_STAGE_RESET_HOLD,
            "scripts/hold_pod3_frozen_reset_once.py",
        ),
        (
            PRIME_STAGE_HELPER,
            "scripts/prime_pod3_frozen_bounded_once.py",
        ),
    )
    encoded: Dict[str, Tuple[str, str]] = {}
    for name, relative in files:
        raw = _read_d1_pinned_file(repo_root, relative)
        encoded[name] = (
            D1_PINNED_FILES[relative],
            base64.b64encode(raw).decode("ascii"),
        )
    supervisor = _build_prime_supervisor()
    encoded[PRIME_STAGE_SUPERVISOR] = (
        _sha256_bytes(supervisor),
        base64.b64encode(supervisor).decode("ascii"),
    )
    literal = json.dumps(encoded, sort_keys=True, separators=(",", ":"))
    source = """\
import base64
import hashlib
import json
import os
import pathlib
import stat

ROOT = pathlib.Path({root!r})
EXPECTED_UID = {expected_uid!r}
EXPECTED_GID = {expected_gid!r}
SOURCES = json.loads({literal!r})
EXPECTED_NAMES = {{
    {guard!r},
    {reset_hold!r},
    {helper!r},
    {supervisor!r},
}}
if set(SOURCES) != EXPECTED_NAMES:
    raise RuntimeError("D-1 stage source inventory mismatch")
created = False
try:
    ROOT.mkdir(mode=0o700, parents=False, exist_ok=False)
    created = True
    root_info = ROOT.lstat()
    if (
        not stat.S_ISDIR(root_info.st_mode)
        or stat.S_IMODE(root_info.st_mode) != 0o700
        or root_info.st_uid != EXPECTED_UID
        or root_info.st_gid != EXPECTED_GID
    ):
        raise RuntimeError("D-1 stage root metadata mismatch")
    for name in sorted(EXPECTED_NAMES):
        expected, encoded = SOURCES[name]
        data = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError("D-1 staged source hash mismatch")
        path = ROOT / name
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
                    raise RuntimeError("short D-1 staging write")
                view = view[written:]
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        info = path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_uid != EXPECTED_UID
            or info.st_gid != EXPECTED_GID
        ):
            raise RuntimeError("D-1 staged source metadata mismatch")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError("D-1 staged source reread mismatch")
except BaseException:
    if created:
        for name in sorted(EXPECTED_NAMES):
            try:
                (ROOT / name).unlink()
            except FileNotFoundError:
                pass
        ROOT.rmdir()
    raise
""".format(
        root=PRIME_STAGE_ROOT,
        expected_uid=PRIME_STAGE_EXPECTED_UID,
        expected_gid=PRIME_STAGE_EXPECTED_GID,
        literal=literal,
        guard=PRIME_STAGE_GUARD,
        reset_hold=PRIME_STAGE_RESET_HOLD,
        helper=PRIME_STAGE_HELPER,
        supervisor=PRIME_STAGE_SUPERVISOR,
    )
    return source.encode("ascii")


def _build_prime_execute_argv(base: Any) -> Tuple[str, ...]:
    bootstrap = base.build_ssh_argv("python-helper")
    return (*bootstrap[:-1], PRIME_REMOTE_COMMAND)


def _operator_write(data: bytes) -> None:
    """Write to the owner's terminal with a fixed local deadline."""

    try:
        descriptor = sys.stderr.fileno()
    except (AttributeError, OSError, ValueError) as exc:
        raise D1WrapperError("operator stderr has no usable descriptor") from exc
    deadline = time.monotonic() + OPERATOR_WRITE_DEADLINE_SECONDS
    original_blocking = os.get_blocking(descriptor)
    view = memoryview(data)
    try:
        os.set_blocking(descriptor, False)
        while view:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise D1WrapperError("operator stderr write timed out")
            _, writable, _ = select.select(
                [],
                [descriptor],
                [],
                remaining,
            )
            if not writable:
                raise D1WrapperError("operator stderr write timed out")
            try:
                written = os.write(descriptor, view)
            except BlockingIOError:
                continue
            if written <= 0:
                raise D1WrapperError("operator stderr write was short")
            view = view[written:]
    finally:
        os.set_blocking(descriptor, original_blocking)


def _announce_physical_stop() -> None:
    _operator_write(
        b"\nD1_ACTION=REMOVE_POD_POWER_NOW\n"
        b"D1_ACTION_REASON=POST_START_D1_ACCEPTANCE_INCOMPLETE\n\n"
    )


def _operator_ack_from_stderr(data: bytes) -> Optional[bytes]:
    """Return the deadline-bound ACK only for one exact complete offer."""

    complete_lines = data.split(b"\n")
    if not data.endswith(b"\n"):
        complete_lines = complete_lines[:-1]
    metadata: Dict[str, str] = {}
    for raw_line in complete_lines:
        if not raw_line.startswith(b"P0B_PRESTART_"):
            continue
        try:
            line = raw_line.decode("ascii")
        except UnicodeDecodeError as exc:
            raise D1WrapperError("pre-start offer is not ASCII") from exc
        key, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"P0B_PRESTART_[A-Z0-9_]+", key):
            raise D1WrapperError("pre-start offer line is malformed")
        if key == "P0B_PRESTART_OPERATOR_ACK_RECEIVED":
            raise D1WrapperError("remote claimed an ACK before laptop sent it")
        if key in metadata:
            raise D1WrapperError("pre-start offer contains a duplicate key")
        metadata[key] = value

    expected_keys = set(PRESTART_OFFER_FIXED) | PRESTART_OFFER_DYNAMIC
    if "P0B_PRESTART_READY" not in metadata:
        return None
    if set(metadata) != expected_keys:
        raise D1WrapperError("pre-start offer key set mismatch")
    for key, expected in PRESTART_OFFER_FIXED.items():
        if metadata[key] != expected:
            raise D1WrapperError(
                "pre-start offer value mismatch: {}".format(key)
            )
    deadline_ns = metadata["P0B_PRESTART_MONOTONIC_DEADLINE_NS"]
    if not re.fullmatch(r"[1-9][0-9]{8,}", deadline_ns):
        raise D1WrapperError("pre-start monotonic deadline is invalid")
    expected_cancel = metadata["P0B_PRESTART_EXPECTED_CANCEL_UTC"]
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
        r"[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        expected_cancel,
    ):
        raise D1WrapperError("pre-start cancel UTC is invalid")
    return "P0B_OPERATOR_VISIBLE_ACK={}\n".format(deadline_ns).encode(
        "ascii"
    )


def _send_operator_ack(
    process: subprocess.Popen,
    ack: bytes,
) -> None:
    if process.stdin is None:
        raise D1WrapperError("prime process has no ACK pipe")
    descriptor = process.stdin.fileno()
    deadline = time.monotonic() + OPERATOR_WRITE_DEADLINE_SECONDS
    original_blocking = os.get_blocking(descriptor)
    view = memoryview(ack)
    try:
        os.set_blocking(descriptor, False)
        while view:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise D1WrapperError("operator ACK write timed out")
            _, writable, _ = select.select(
                [],
                [descriptor],
                [],
                remaining,
            )
            if not writable:
                raise D1WrapperError("operator ACK write timed out")
            try:
                written = os.write(descriptor, view)
            except BlockingIOError:
                continue
            if written <= 0:
                raise D1WrapperError("operator ACK write was short")
            view = view[written:]
        process.stdin.close()
    finally:
        if not process.stdin.closed:
            os.set_blocking(descriptor, original_blocking)


def _run_streaming_remote(
    base: Any,
    evidence_dir: pathlib.Path,
    label: str,
    global_deadline: float,
):
    """Run staged prime with a causal terminal-display/remote-start ACK."""

    required_budget = (
        PRIME_PROCESS_DEADLINE_SECONDS
        + PRIME_PROCESS_TEARDOWN_SECONDS
    )
    if _remaining(global_deadline) < required_budget:
        raise D1WrapperError(
            "insufficient global budget remains to start bounded prime"
        )
    argv = _build_prime_execute_argv(base)
    base._require_label(label)
    base._record_argv(
        evidence_dir,
        label,
        argv,
        b"",
        remote=True,
    )
    stdin_path = evidence_dir / "{}.stdin".format(label)
    ack_path = evidence_dir / "{}.operator-ack".format(label)
    stdout_path = evidence_dir / "{}.stdout".format(label)
    stderr_path = evidence_dir / "{}.stderr".format(label)
    exit_path = evidence_dir / "{}.exit".format(label)
    result_path = evidence_dir / "{}.result.json".format(label)
    base._write_exclusive(stdin_path, b"")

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
    started_utc = base._utc_now()
    started_monotonic = time.monotonic()
    timeout = PRIME_PROCESS_DEADLINE_SECONDS
    returncode: Optional[int] = None
    outcome = "launch-not-completed"
    process: Optional[subprocess.Popen] = None
    stderr_capture = bytearray()
    ack_sent = False
    operator_failure: Optional[str] = None
    try:
        with os.fdopen(stdout_fd, "wb", closefd=True) as stdout_handle:
            stdout_fd = -1
            with os.fdopen(
                stderr_fd,
                "wb",
                closefd=True,
            ) as stderr_handle:
                stderr_fd = -1
                # Evidence setup is intentionally complete before this last
                # budget check and before Popen can reach the staged helper.
                if _remaining(global_deadline) < required_budget:
                    raise D1WrapperError(
                        "prime budget expired immediately before launch"
                    )
                try:
                    process = subprocess.Popen(
                        list(argv),
                        stdin=subprocess.PIPE,
                        stdout=stdout_handle,
                        stderr=subprocess.PIPE,
                    )
                except OSError as exc:
                    outcome = "launch-error-exit-unavailable"
                    message = (
                        "LOCAL_LAUNCH_ERROR={}\n".format(exc)
                    ).encode("ascii", errors="backslashreplace")
                    stderr_handle.write(message)
                    try:
                        _operator_write(message)
                    except D1WrapperError as output_exc:
                        operator_failure = str(output_exc)
                else:
                    if process.stderr is None or process.stdin is None:
                        raise D1WrapperError(
                            "prime process lacks a required pipe"
                        )
                    stderr_descriptor = process.stderr.fileno()
                    process_deadline = time.monotonic() + timeout
                    stderr_eof = False
                    while True:
                        now = time.monotonic()
                        if now >= process_deadline:
                            outcome = "timeout-exit-unavailable"
                            try:
                                _announce_physical_stop()
                            except D1WrapperError as output_exc:
                                operator_failure = str(output_exc)
                            break

                        if not stderr_eof:
                            wait = min(0.05, process_deadline - now)
                            readable, _, _ = select.select(
                                [stderr_descriptor],
                                [],
                                [],
                                max(0.0, wait),
                            )
                            if readable:
                                chunk = os.read(stderr_descriptor, 4096)
                                if chunk:
                                    stderr_capture.extend(chunk)
                                    stderr_handle.write(chunk)
                                    stderr_handle.flush()
                                    try:
                                        _operator_write(chunk)
                                    except D1WrapperError as output_exc:
                                        operator_failure = str(output_exc)
                                        outcome = (
                                            "operator-output-failure-"
                                            "exit-unavailable"
                                        )
                                        break
                                    if not ack_sent:
                                        try:
                                            ack = _operator_ack_from_stderr(
                                                bytes(stderr_capture)
                                            )
                                        except D1WrapperError as offer_exc:
                                            operator_failure = str(offer_exc)
                                            outcome = (
                                                "invalid-prestart-offer-"
                                                "exit-unavailable"
                                            )
                                            break
                                        if ack is not None:
                                            # Record first. Failure cannot
                                            # leave an unrecorded start ACK.
                                            base._write_exclusive(
                                                ack_path,
                                                ack,
                                            )
                                            _send_operator_ack(process, ack)
                                            ack_sent = True
                                else:
                                    stderr_eof = True

                        polled = process.poll()
                        if polled is not None and stderr_eof:
                            returncode = polled
                            outcome = "exited"
                            break

                    if outcome != "exited" and process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=3.0)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            try:
                                process.wait(timeout=3.0)
                            except subprocess.TimeoutExpired as exc:
                                raise D1WrapperError(
                                    "prime SSH process survived hard kill"
                                ) from exc
                    if process.stdin is not None and not process.stdin.closed:
                        process.stdin.close()
                    process.stderr.close()
                if operator_failure is not None:
                    stderr_handle.write(
                        (
                            "LOCAL_OPERATOR_OUTPUT_ERROR={}\n".format(
                                operator_failure.replace("\n", " ")
                            )
                        ).encode("ascii", errors="backslashreplace")
                    )
                stdout_handle.flush()
                stderr_handle.flush()
                os.fsync(stdout_handle.fileno())
                os.fsync(stderr_handle.fileno())
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=3.0)
            except subprocess.TimeoutExpired as exc:
                raise D1WrapperError(
                    "prime SSH process survived final hard kill"
                ) from exc
        if stdout_fd >= 0:
            os.close(stdout_fd)
        if stderr_fd >= 0:
            os.close(stderr_fd)

    exit_value = str(returncode) if returncode is not None else outcome
    base._write_text(exit_path, exit_value + "\n")
    base._write_exclusive(
        result_path,
        (
            json.dumps(
                {
                    "elapsed_seconds": round(
                        time.monotonic() - started_monotonic,
                        6,
                    ),
                    "finished_utc": base._utc_now(),
                    "outcome": outcome,
                    "returncode": returncode,
                    "started_utc": started_utc,
                },
                sort_keys=True,
                indent=2,
            )
            + "\n"
        ).encode("utf-8"),
    )
    return base.InvocationResult(
        label,
        returncode,
        outcome,
        stdout_path,
        stderr_path,
    )


def _validate_prime(
    repo_root: pathlib.Path,
    base: Any,
    evidence_dir: pathlib.Path,
    result: Any,
    global_deadline: float,
) -> None:
    if result.outcome != "exited" or result.returncode != 0:
        failure_checker = _run_local_checker(
            base,
            evidence_dir,
            "11-prime-failure-checker",
            (
                sys.executable,
                str(repo_root / "scripts/check_pod3_frozen_prime_failure.py"),
                "--metadata",
                str(result.stderr),
                "--raw",
                str(result.stdout),
            ),
            global_deadline,
        )
        if (
            failure_checker.outcome == "exited"
            and failure_checker.returncode == 0
        ):
            report = base._parse_key_values(
                base._read_bytes(failure_checker.stdout)
            )
            stop_value = report.get("P0B_FAILURE_STOP_CONFIRMED")
            reset_value = report.get("P0B_FAILURE_RESET_CONFIRMED")
            if stop_value not in ("yes", "no") or reset_value not in (
                "yes",
                "no",
            ):
                raise D1WrapperError(
                    "verified prime failure checker omitted stop state"
                )
            stop_confirmed = stop_value == "yes"
            reset_confirmed = reset_value == "yes"
            if reset_confirmed and not stop_confirmed:
                raise D1WrapperError(
                    "reset confirmation conflicts with failure stop state"
                )
            detail = (
                "automatic reset hold confirmed"
                if reset_confirmed
                else "physical stop remains required"
            )
            raise D1PrimeFailure(
                "bounded prime failed with verified failure evidence; "
                + detail,
                stop_confirmed=stop_confirmed,
                reset_confirmed=reset_confirmed,
            )
        raise D1WrapperError(
            "bounded prime failed without complete verified evidence; "
            "remove Pod power"
        )
    checker = _run_local_checker(
        base,
        evidence_dir,
        "11-prime-checker",
        (
            sys.executable,
            str(repo_root / "scripts/check_pod3_frozen_bounded_prime.py"),
            "--metadata",
            str(result.stderr),
            "--raw",
            str(result.stdout),
        ),
        global_deadline,
    )
    base._require_normal_exit(checker)
    report = base._parse_key_values(base._read_bytes(checker.stdout))
    if report.get("P0B_PROTOCOL_OUTCOME") != (
        "bounded-prime-and-stop-confirmed"
    ):
        raise D1WrapperError("bounded prime stop was not confirmed")


def execute_once(
    repo_root: pathlib.Path,
    base: Any,
) -> Tuple[int, pathlib.Path, bool]:
    # Protect direct import/call use as well as the command-line entry point.
    # This must precede evidence creation and every possible device contact.
    _require_reviewed_reset_fallback(repo_root)
    evidence_dir = _make_evidence_dir()
    started = time.monotonic()
    global_deadline = started + GLOBAL_DEADLINE_SECONDS
    errors: List[str] = []
    authorization_consumed = False
    prime_attempted = False
    prime_confirmed_stopped = False
    reset_hold_confirmed = False
    physical_stop_announced = False
    status: Dict[str, str] = {
        "authorization_consumed": "no",
        "physical_stop_required": "no",
        "prime_attempted": "no",
        "prime_confirmed_stopped": "no",
        "reset_hold_confirmed": "no",
        "started_utc": base._utc_now(),
        "status": "failed",
    }

    try:
        base._local_preflight(repo_root, evidence_dir)
        _validate_d1_pins(repo_root, evidence_dir, base)
        snapshot_source = _snapshot_script(base)

        strict = _run_remote(
            base,
            evidence_dir,
            "01-strict-preflight",
            "strict-preflight",
            global_deadline,
        )
        base._require_normal_exit(strict)

        pre_snapshot_result = _run_remote(
            base,
            evidence_dir,
            "02-pre-snapshot",
            "snapshot",
            global_deadline,
            snapshot_source,
        )
        pre_snapshot = _validate_snapshot(base, pre_snapshot_result)

        cold_result = _run_remote(
            base,
            evidence_dir,
            "03-c0-cold",
            "python-helper",
            global_deadline,
            _read_d1_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        _validate_pcal_read(
            repo_root,
            base,
            evidence_dir,
            cold_result,
            "03-c0-cold-checker",
            COLD_PCAL_STATE,
            global_deadline,
        )

        enable_result = _run_remote(
            base,
            evidence_dir,
            "04-enable",
            "python-helper",
            global_deadline,
            _read_d1_pinned_file(
                repo_root,
                "scripts/enable_pod3_frozen_comm_once.py",
            ),
        )
        _validate_enable(
            repo_root,
            base,
            evidence_dir,
            enable_result,
            global_deadline,
        )

        enabled_result = _run_remote(
            base,
            evidence_dir,
            "05-c0-enabled",
            "python-helper",
            global_deadline,
            _read_d1_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        _validate_pcal_read(
            repo_root,
            base,
            evidence_dir,
            enabled_result,
            "05-c0-enabled-checker",
            ENABLED_PCAL_STATE,
            global_deadline,
        )

        uart_before = _run_remote(
            base,
            evidence_dir,
            "06-uart-before",
            "uart-counter",
            global_deadline,
        )
        base._require_normal_exit(uart_before)
        tx_before, rx_before = base._parse_uart_counter(
            base._read_bytes(uart_before.stdout)
        )

        ping_result = _run_remote(
            base,
            evidence_dir,
            "07-ping",
            "python-helper",
            global_deadline,
            _read_d1_pinned_file(
                repo_root,
                "scripts/ping_pod3_frozen_mode_once.py",
            ),
            limit=20.0,
        )
        _validate_ping(
            repo_root,
            base,
            evidence_dir,
            ping_result,
            global_deadline,
        )

        jump_result = _run_remote(
            base,
            evidence_dir,
            "08-jump",
            "python-helper",
            global_deadline,
            _read_d1_pinned_file(
                repo_root,
                "scripts/jump_pod3_frozen_to_firmware_once.py",
            ),
            limit=25.0,
        )
        _validate_transition(
            repo_root,
            base,
            evidence_dir,
            jump_result,
            global_deadline,
        )

        stage_result = _run_remote(
            base,
            evidence_dir,
            "09-prime-stage",
            "python-helper",
            global_deadline,
            _build_prime_stage_source(repo_root),
            limit=REMOTE_STAGE_DEADLINE_SECONDS,
        )
        base._require_normal_exit(stage_result)

        # Refresh every privacy and ownership gate after the mode transition
        # and staging, immediately before authorization can be consumed.
        preprime_snapshot_result = _run_remote(
            base,
            evidence_dir,
            "10-pre-prime-snapshot",
            "snapshot",
            global_deadline,
            snapshot_source,
        )
        preprime_snapshot = _validate_snapshot(
            base,
            preprime_snapshot_result,
        )
        if pre_snapshot.get("boot_id") != preprime_snapshot.get("boot_id"):
            raise D1WrapperError("Linux boot ID changed before D-1 prime")

        # Authorization is consumed only after every non-actuating cold-start
        # gate and application-identity proof has passed.
        if _remaining(global_deadline) < (
            PRIME_PROCESS_DEADLINE_SECONDS
            + PRIME_PROCESS_TEARDOWN_SECONDS
        ):
            raise D1WrapperError(
                "cold-start stages consumed the prime safety budget"
            )
        base._write_text(
            evidence_dir / "D1_PRIME_INVOCATION_STARTED",
            (
                "authorization=one-reviewed-d1-bounded-prime\n"
                "duration_seconds=120\n"
                "smart_plug_required=yes\n"
                "started_utc={}\n"
            ).format(base._utc_now()),
        )
        authorization_consumed = True
        prime_attempted = True
        prime_result = _run_streaming_remote(
            base,
            evidence_dir,
            "11-prime",
            global_deadline,
        )
        try:
            _validate_prime(
                repo_root,
                base,
                evidence_dir,
                prime_result,
                global_deadline,
            )
        except D1PrimeFailure as exc:
            prime_confirmed_stopped = exc.stop_confirmed
            reset_hold_confirmed = exc.reset_confirmed
            raise
        prime_confirmed_stopped = True

        post_pcal_result = _run_remote(
            base,
            evidence_dir,
            "12-c0-post",
            "python-helper",
            global_deadline,
            _read_d1_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        _validate_pcal_read(
            repo_root,
            base,
            evidence_dir,
            post_pcal_result,
            "12-c0-post-checker",
            ENABLED_PCAL_STATE,
            global_deadline,
        )

        uart_after = _run_remote(
            base,
            evidence_dir,
            "13-uart-after",
            "uart-counter",
            global_deadline,
        )
        base._require_normal_exit(uart_after)
        tx_after, rx_after = base._parse_uart_counter(
            base._read_bytes(uart_after.stdout)
        )
        if tx_after - tx_before != EXPECTED_UART_TX_DELTA:
            raise D1WrapperError("Frozen UART TX delta is not exactly 21")
        if rx_after < rx_before:
            raise D1WrapperError("Frozen UART RX counter regressed")

        post_snapshot_result = _run_remote(
            base,
            evidence_dir,
            "14-post-snapshot",
            "snapshot",
            global_deadline,
            snapshot_source,
        )
        post_snapshot = _validate_snapshot(base, post_snapshot_result)
        if pre_snapshot.get("boot_id") != post_snapshot.get("boot_id"):
            raise D1WrapperError("Linux boot ID changed during D-1")

        status.update(
            {
                "boot_id": post_snapshot["boot_id"],
                "elapsed_seconds": "{:.3f}".format(
                    time.monotonic() - started
                ),
                "finished_utc": base._utc_now(),
                "pcal_cold": COLD_PCAL_STATE.hex(),
                "pcal_final": ENABLED_PCAL_STATE.hex(),
                "status": "success",
                "uart_rx_after": str(rx_after),
                "uart_rx_before": str(rx_before),
                "uart_tx_after": str(tx_after),
                "uart_tx_before": str(tx_before),
                "uart_tx_delta": str(tx_after - tx_before),
            }
        )
    except (D1WrapperError, base.WrapperError) as exc:
        errors.append(str(exc))
    except BaseException as exc:
        errors.append(
            "unexpected {}: {}".format(type(exc).__name__, exc)
        )

    physical_stop_required = prime_attempted and (
        not prime_confirmed_stopped
        or (bool(errors) and not reset_hold_confirmed)
    )
    if physical_stop_required:
        try:
            _announce_physical_stop()
            physical_stop_announced = True
        except D1WrapperError as exc:
            errors.append(
                "operator physical-stop announcement failed: {}".format(exc)
            )

    status["authorization_consumed"] = (
        "yes" if authorization_consumed else "no"
    )
    status["prime_attempted"] = "yes" if prime_attempted else "no"
    status["prime_confirmed_stopped"] = (
        "yes" if prime_confirmed_stopped else "no"
    )
    status["reset_hold_confirmed"] = (
        "yes" if reset_hold_confirmed else "no"
    )
    status["physical_stop_required"] = (
        "yes" if physical_stop_required else "no"
    )
    status["physical_stop_announced"] = (
        "yes" if physical_stop_announced else "no"
    )
    if errors:
        status["errors"] = " | ".join(
            error.replace("\n", " ") for error in errors
        )
        status["finished_utc"] = base._utc_now()
        status["elapsed_seconds"] = "{:.3f}".format(
            time.monotonic() - started
        )
    status_name = (
        "STATUS_SUCCESS"
        if status.get("status") == "success"
        else "STATUS_FAILED"
    )
    base._finalize_evidence(evidence_dir, status_name, status)
    return (
        0 if status.get("status") == "success" else 1,
        evidence_dir,
        physical_stop_required,
    )


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] != EXECUTE_TOKEN:
        print(
            "usage: run_pod3_frozen_d1_bounded_prime_once.py "
            + EXECUTE_TOKEN,
            file=sys.stderr,
        )
        return 64
    os.umask(0o077)
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    try:
        _require_reviewed_reset_fallback(repo_root)
        base = _load_hash_pinned_base(repo_root)
        returncode, evidence_dir, physical_stop_required = execute_once(
            repo_root,
            base,
        )
    except D1WrapperError as exc:
        print("D1_WRAPPER_STATUS=failed", file=sys.stderr)
        print(
            "D1_WRAPPER_ERROR={}".format(str(exc).replace("\n", " ")),
            file=sys.stderr,
        )
        return 1
    if physical_stop_required:
        try:
            _announce_physical_stop()
        except D1WrapperError as exc:
            print(
                "D1_OPERATOR_ALERT_ERROR={}".format(
                    str(exc).replace("\n", " ")
                ),
                file=sys.stderr,
            )
    print("D1_WRAPPER_EVIDENCE_DIR={}".format(evidence_dir))
    print(
        "D1_WRAPPER_STATUS={}".format(
            "success" if returncode == 0 else "failed"
        )
    )
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
