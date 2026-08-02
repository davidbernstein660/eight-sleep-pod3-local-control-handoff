#!/usr/bin/env python3
"""Executable host checks for the installed command-14 transaction."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_pod3_frank_installed_command14_once.sh"
CORE = ROOT / "scripts" / "pod3_frank_local_control.py"
BRIDGE = ROOT / "scripts" / "run_pod3_frank_read_only_service.py"
TOKEN = "--execute-one-reviewed-installed-command14"
CUSTOM_UNITS = (
    "eight-local-frank-runtime.service",
    "eight-local-frank-hardware.service",
    "eight-local-frank-bridge.service",
    "eight-local-frank.service",
)
RETAINED_UNIT_PINS = {
    "eight-local-frank-runtime.service": (
        "1bf2c94c4bf1faf0b90fc9c2dd29853010afb386df3c47245ffb3800e60c5228"
    ),
    "eight-local-frank-hardware.service": (
        "e293cc7461f2128873ef0df298196556ae311e5a29fb31ad5d0cdf4a10689a38"
    ),
    "eight-local-frank-bridge.service": (
        "fccbe478f914574683924197566d5291333026e96c34a66b82c075a32141b4c4"
    ),
    "eight-local-frank.service": (
        "14a2cdb741b154776d86f1f773efae6ed9005063ba5c11f950db69251fccaf17"
    ),
}
RETAINED_HELPERS = (
    "prepare_pod3_frank_runtime_once.py",
    "pod3_frank_unix_runtime.py",
    "initialize_pod3_frank_hardware_once.py",
    "hold_pod3_frank_frozen_reset_once.py",
)
RETAINED_HELPER_PINS = {
    "prepare_pod3_frank_runtime_once.py": (
        "c2c9622a0dbf6d2d5570af342cc0f34ec5cad635795cd21826ed57054b0fc8ff"
    ),
    "pod3_frank_unix_runtime.py": (
        "c42f849e8016de5c460c5392e34c56a486cbafa1ddbf5675cb8d409887b7842f"
    ),
    "initialize_pod3_frank_hardware_once.py": (
        "2279809f8ac0aac442e93e50363b47fb120505f5484ab8e58642f8ae0e140f1f"
    ),
    "hold_pod3_frank_frozen_reset_once.py": (
        "7647dfba9831286a2c6c7b32f14c173035b600260756b236bee90db991de4820"
    ),
}
OUTPUT_LINE = re.compile(
    r"^FRANK_(?:COMMAND14_[A-Z0-9_]+|HOLD_HELPER_INVOKED)="
    r"[a-z0-9-]+$"
)


FAKE_COMMAND = r"""#!/usr/bin/env python3
import json
import os
import pathlib
import shutil
import sys
import time


name = pathlib.Path(sys.argv[0]).name
mode = os.environ.get("FAKE_MODE", "success")
state_path = pathlib.Path(os.environ["FAKE_STATE"])
log_path = pathlib.Path(os.environ["FAKE_LOG"])


def load_state():
    return json.loads(state_path.read_text(encoding="utf-8"))


def save_state(value):
    temporary = state_path.with_suffix(".new")
    temporary.write_text(json.dumps(value), encoding="utf-8")
    temporary.replace(state_path)


def log_call():
    with log_path.open("a", encoding="utf-8") as stream:
        stream.write("{} {}\n".format(name, " ".join(sys.argv[1:])))


def prepare_process(pid, executable, descriptor_target=None, missing_fd=False):
    process = pathlib.Path(os.environ["FAKE_PROC"]) / str(pid)
    process.mkdir(parents=True, exist_ok=True)
    exe = process / "exe"
    if exe.exists() or exe.is_symlink():
        exe.unlink()
    exe.symlink_to(executable)
    (process / "root").mkdir(exist_ok=True)
    if missing_fd:
        return
    descriptors = process / "fd"
    descriptors.mkdir(exist_ok=True)
    if descriptor_target is not None:
        descriptor = descriptors / "0"
        if descriptor.exists() or descriptor.is_symlink():
            descriptor.unlink()
        descriptor.symlink_to(descriptor_target)


def write_status():
    if mode in {"no_status", "signal_wait"}:
        return
    generated = time.monotonic_ns() // 1_000_000
    sequence = 2
    priming = False
    if mode in {
        "protocol_reason_status",
        "transport_reason_status",
        "arbitrary_reason_status",
    }:
        reason = {
            "protocol_reason_status": "protocol-extension-value-size",
            "transport_reason_status": "transport-failed",
            "arbitrary_reason_status": "private-payload-value",
        }[mode]
        value = {
            "available": False,
            "failure_reason": reason,
            "generated_monotonic_ms": generated,
            "schema": 2,
            "sequence": sequence,
        }
        path = pathlib.Path(os.environ["FAKE_STATUS"])
        path.write_text(
            json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="ascii",
        )
        path.chmod(0o600)
        return
    if mode == "stale_status":
        generated -= 20000
    elif mode == "unsequenced_status":
        sequence = 1
    elif mode == "active_status":
        priming = True
    value = {
        "available": True,
        "current_level_left": 0,
        "current_level_right": 0,
        "generated_monotonic_ms": generated,
        "priming": priming,
        "schema": 2,
        "seconds_remaining_left": 0,
        "seconds_remaining_right": 0,
        "sensor_label_present": True,
        "sequence": sequence,
        "target_level_left": 0,
        "target_level_right": 0,
        "water_level_ok": True,
    }
    path = pathlib.Path(os.environ["FAKE_STATUS"])
    path.write_text(
        json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="ascii",
    )
    path.chmod(0o644 if mode == "status_bad_mode" else 0o600)


log_call()

if name == "findmnt":
    field = sys.argv[sys.argv.index("-o") + 1]
    if field == "SOURCE":
        print(os.environ["FAKE_ROOT_SOURCE"])
    elif field == "TARGET":
        print("/")
    else:
        raise SystemExit(2)
    raise SystemExit(0)

if name == "journalctl":
    if mode == "block_journal":
        time.sleep(60)
    print("RAW_PRIVATE_JOURNAL_EVIDENCE")
    raise SystemExit(0)

if name == "sleep":
    if mode == "signal_wait":
        time.sleep(60)
    raise SystemExit(0)

if name == "install":
    destination = sys.argv[-1]
    if mode == "core_copy_failure" and destination.endswith(
        ".pod3_frank_local_control.py.new"
    ):
        raise SystemExit(1)
    os.execv("/usr/bin/install", ["/usr/bin/install", *sys.argv[1:]])

if name != "systemctl":
    raise SystemExit(2)

state = load_state()
command = sys.argv[1]
if command == "show":
    unit = sys.argv[2]
    prop = sys.argv[sys.argv.index("-p") + 1]
    key = "{}:{}".format(unit, prop)
    state["show_counts"][key] = state["show_counts"].get(key, 0) + 1
    save_state(state)
    value = state["units"][unit][prop]
    if (
        mode == "pid_change"
        and unit == "eight-local-frank.service"
        and prop == "MainPID"
        and state["show_counts"][key] >= 2
    ):
        value = str(int(value) + 100000)
    if (
        mode == "bridge_pid_change"
        and unit == "eight-local-frank-bridge.service"
        and prop == "MainPID"
        and state["show_counts"][key] >= 2
    ):
        value = str(int(value) + 100000)
    print(value)
    raise SystemExit(0)

if command == "start":
    if mode == "start_failure":
        raise SystemExit(1)
    for unit in sys.argv[2:]:
        state["units"][unit]["ActiveState"] = "active"
        if unit in {
            "eight-local-frank-runtime.service",
            "eight-local-frank-hardware.service",
        }:
            state["units"][unit]["SubState"] = "exited"
        else:
            state["units"][unit]["SubState"] = "running"
    save_state(state)
    frank_pid = int(os.environ["FAKE_FRANK_PID"])
    bridge_pid = int(os.environ["FAKE_BRIDGE_PID"])
    if mode == "dead_frank":
        frank_pid = 99999999
        state["units"]["eight-local-frank.service"]["MainPID"] = str(
            frank_pid
        )
        save_state(state)
    descriptor_target = "/dev/null"
    if mode == "i2c_open":
        descriptor_target = os.environ["FAKE_I2C"]
    elif mode == "unreadable_fd":
        descriptor_target = os.environ["FAKE_MISSING_DESCRIPTOR_TARGET"]
    prepare_process(
        frank_pid,
        os.environ["FAKE_STOCK_BINARY"],
        descriptor_target,
        missing_fd=(mode == "missing_fd_directory"),
    )
    if mode == "empty_fd_directory":
        descriptor = (
            pathlib.Path(os.environ["FAKE_PROC"])
            / str(frank_pid)
            / "fd"
            / "0"
        )
        descriptor.unlink()
    prepare_process(bridge_pid, "/usr/bin/python3")
    write_status()
    raise SystemExit(0)

if command == "stop":
    if mode == "block_stop":
        time.sleep(60)
    if mode == "cleanup_failure":
        raise SystemExit(1)
    for unit in sys.argv[2:]:
        state["units"][unit]["ActiveState"] = "inactive"
        state["units"][unit]["SubState"] = "dead"
    save_state(state)
    for variable in ("FAKE_FRANK_PID", "FAKE_BRIDGE_PID"):
        shutil.rmtree(
            pathlib.Path(os.environ["FAKE_PROC"]) / os.environ[variable],
            ignore_errors=True,
        )
    raise SystemExit(0)

raise SystemExit(2)
"""


class TransactionHarness:
    def __init__(self, mode: str = "success") -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temporary.name)
        self.mode = mode
        self.uid = os.geteuid()
        self.gid = os.getegid()
        self.app = self.root / "opt/eight-local/frank"
        self.unit_dir = self.root / "etc/systemd/system"
        self.run_dir = self.root / "run"
        self.status = self.run_dir / "eight-local/frank-status.json"
        self.marker = (
            self.root
            / "etc/eight-local/ENABLE_REVIEWED_FRANK_READ_ONLY"
        )
        self.owner_state = self.root / "etc/eight-local/owner-access-state"
        self.evidence_dir = (
            self.root / "etc/eight-local/private/command14-evidence"
        )
        self.evidence_parent = self.evidence_dir.parent
        self.core_candidate = (
            self.run_dir / "eight-local-core-candidate.py"
        )
        self.bridge_candidate = (
            self.run_dir / "eight-local-read-only-service-candidate.py"
        )
        self.transaction = self.run_dir / "eight-local-command14-once.sh"
        self.stock_binary = self.root / "opt/eight/bin/frankenfirmware"
        self.machine = self.root / "opt/eight/config/machine.json"
        self.stock_unit = self.root / "lib/systemd/system/frank.service"
        self.proc = self.root / "proc"
        self.mountinfo = self.proc / "self/mountinfo"
        self.state_path = self.root / "systemd-state.json"
        self.log_path = self.root / "command.log"
        self.fakebin = self.root / "fakebin"
        self.frank_process = subprocess.Popen(
            ["/bin/sleep", "300"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.bridge_process = subprocess.Popen(
            ["/bin/sleep", "300"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._prepare_files()
        self._prepare_fake_commands()
        self._prepare_transaction()

    def close(self) -> None:
        for process in (self.frank_process, self.bridge_process):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
        self.temporary.cleanup()

    def _write(self, path: pathlib.Path, data: bytes, mode: int) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)

    def _copy(self, source: pathlib.Path, target: pathlib.Path, mode: int) -> None:
        self._write(target, source.read_bytes(), mode)

    def _prepare_files(self) -> None:
        self.app.mkdir(parents=True)
        self.unit_dir.mkdir(parents=True)
        self.status.parent.mkdir(parents=True, mode=0o700)
        self.status.parent.chmod(0o700)
        self.owner_state.parent.mkdir(parents=True, exist_ok=True)
        self._write(self.owner_state, b"owner-state", 0o600)
        self.evidence_parent.mkdir(parents=True, mode=0o700)
        self.evidence_parent.chmod(0o700)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.proc.mkdir(parents=True)
        self.mountinfo.parent.mkdir(parents=True)
        self.mountinfo.write_text("", encoding="ascii")

        self._write(self.app / CORE.name, b"previous-core", 0o755)
        self._write(self.app / BRIDGE.name, b"previous-bridge", 0o755)
        for name in RETAINED_HELPERS:
            self._copy(ROOT / "scripts" / name, self.app / name, 0o755)
        for name in CUSTOM_UNITS:
            self._copy(ROOT / "systemd" / name, self.unit_dir / name, 0o644)
        self._copy(CORE, self.core_candidate, 0o600)
        self._copy(BRIDGE, self.bridge_candidate, 0o600)

        self._write(self.stock_binary, b"synthetic-stock-frank", 0o755)
        self._write(self.machine, b'{"synthetic":"machine"}\n', 0o644)
        self._write(self.stock_unit, b"[Service]\nType=notify\n", 0o644)

        units = {}
        for name in CUSTOM_UNITS:
            units[name] = {
                "ActiveState": "inactive",
                "FragmentPath": str(self.unit_dir / name),
                "LoadState": "loaded",
                "MainPID": "0",
                "SubState": "dead",
                "UnitFileState": "static",
            }
        units["eight-local-frank.service"]["MainPID"] = str(
            self.frank_process.pid
        )
        units["eight-local-frank-bridge.service"]["MainPID"] = str(
            self.bridge_process.pid
        )
        for name in ("frank.service", "capybara.service"):
            units[name] = {
                "ActiveState": "inactive",
                "FragmentPath": "/dev/null",
                "LoadState": "masked",
                "MainPID": "0",
                "SubState": "dead",
                "UnitFileState": "masked",
            }
        self.state_path.write_text(
            json.dumps({"show_counts": {}, "units": units}),
            encoding="utf-8",
        )
        self.log_path.write_text("", encoding="utf-8")

    def _prepare_fake_commands(self) -> None:
        self.fakebin.mkdir()
        implementation = self.fakebin / "fake-command"
        implementation.write_text(FAKE_COMMAND, encoding="utf-8")
        implementation.chmod(0o755)
        for name in (
            "findmnt",
            "install",
            "journalctl",
            "sleep",
            "systemctl",
        ):
            (self.fakebin / name).symlink_to(implementation.name)

    def _replace_once(self, text: str, old: str, new: str) -> str:
        if text.count(old) != 1:
            raise AssertionError(
                "test rendering expected one {!r}, got {}".format(
                    old,
                    text.count(old),
                )
            )
        return text.replace(old, new)

    def _prepare_transaction(self) -> None:
        text = SCRIPT.read_text(encoding="ascii")
        replacements = {
            "PATH=/usr/sbin:/usr/bin:/sbin:/bin": (
                "PATH={}:/usr/bin:/bin".format(self.fakebin)
            ),
            "EXPECTED_UID=0": "EXPECTED_UID={}".format(self.uid),
            "EXPECTED_GID=0": "EXPECTED_GID={}".format(self.gid),
            "EXPECTED_ROOT_SOURCE=/dev/mmcblk2p1": (
                "EXPECTED_ROOT_SOURCE=synthetic-root"
            ),
            "MOUNTINFO=/proc/self/mountinfo": (
                "MOUNTINFO={}".format(self.mountinfo)
            ),
            "PROC_ROOT=/proc": "PROC_ROOT={}".format(self.proc),
            "I2C_DEVICE=/dev/i2c-1": "I2C_DEVICE=/dev/zero",
            "CORE_CANDIDATE=/run/eight-local-core-candidate.py": (
                "CORE_CANDIDATE={}".format(self.core_candidate)
            ),
            (
                "BRIDGE_CANDIDATE="
                "/run/eight-local-read-only-service-candidate.py"
            ): "BRIDGE_CANDIDATE={}".format(self.bridge_candidate),
            "TRANSACTION_PATH=/run/eight-local-command14-once.sh": (
                "TRANSACTION_PATH={}".format(self.transaction)
            ),
            "APP=/opt/eight-local/frank": "APP={}".format(self.app),
            "CUSTOM_UNIT_DIR=/etc/systemd/system": (
                "CUSTOM_UNIT_DIR={}".format(self.unit_dir)
            ),
            "STOCK_FRANK_BINARY=/opt/eight/bin/frankenfirmware": (
                "STOCK_FRANK_BINARY={}".format(self.stock_binary)
            ),
            "MACHINE_CONFIG=/opt/eight/config/machine.json": (
                "MACHINE_CONFIG={}".format(self.machine)
            ),
            "STOCK_FRANK_UNIT=/lib/systemd/system/frank.service": (
                "STOCK_FRANK_UNIT={}".format(self.stock_unit)
            ),
            (
                "MARKER=/etc/eight-local/"
                "ENABLE_REVIEWED_FRANK_READ_ONLY"
            ): "MARKER={}".format(self.marker),
            "OWNER_STATE=/etc/eight-local/owner-access-state": (
                "OWNER_STATE={}".format(self.owner_state)
            ),
            "STATUS_PATH=/run/eight-local/frank-status.json": (
                "STATUS_PATH={}".format(self.status)
            ),
            "EVIDENCE_PARENT=/etc/eight-local/private": (
                "EVIDENCE_PARENT={}".format(self.evidence_parent)
            ),
            "START_TIMEOUT_SECONDS=30": "START_TIMEOUT_SECONDS=2",
            "STOP_TIMEOUT_SECONDS=20": "STOP_TIMEOUT_SECONDS=1",
            "SHOW_TIMEOUT_SECONDS=5": "SHOW_TIMEOUT_SECONDS=1",
            "JOURNAL_TIMEOUT_SECONDS=10": "JOURNAL_TIMEOUT_SECONDS=1",
        }
        for old, new in replacements.items():
            text = self._replace_once(text, old, new)

        synthetic_hashes = {
            (
                "aac38f63ea932989edda576715cf8f878"
                "566973a0d76f1cc066e809bbf149da8"
            ): hashlib.sha256(
                (self.app / CORE.name).read_bytes()
            ).hexdigest(),
            (
                "6ae149e9409aa114f019f53360ad7528"
                "a9aeac9b9b6f5e14d248fdb4efb80bdb"
            ): hashlib.sha256(
                (self.app / BRIDGE.name).read_bytes()
            ).hexdigest(),
            (
                "0cc60d12bdf18d2b278952a505459f2a"
                "f8aa88695f1093f11c27959b6f331b15"
            ): hashlib.sha256(self.stock_binary.read_bytes()).hexdigest(),
            (
                "e60ec191a56f89a5c8c1b18baa33015b"
                "0cebfa9f2e1e3b73c43cffc59d5a3470"
            ): hashlib.sha256(self.machine.read_bytes()).hexdigest(),
            (
                "72f297c5c4a0a6a22809bded714f3e650"
                "b6bc4ffabd02d3641621bae8ba7a367"
            ): hashlib.sha256(self.stock_unit.read_bytes()).hexdigest(),
        }
        for name, retained_digest in RETAINED_UNIT_PINS.items():
            synthetic_hashes[retained_digest] = hashlib.sha256(
                (self.unit_dir / name).read_bytes()
            ).hexdigest()
        for name, retained_digest in RETAINED_HELPER_PINS.items():
            synthetic_hashes[retained_digest] = hashlib.sha256(
                (self.app / name).read_bytes()
            ).hexdigest()
        for old, new in synthetic_hashes.items():
            text = self._replace_once(text, old, new)

        self.transaction.write_text(text, encoding="ascii")
        self.transaction.chmod(0o700)

    @property
    def env(self) -> dict[str, str]:
        return {
            **os.environ,
            "FAKE_MODE": self.mode,
            "FAKE_STATE": str(self.state_path),
            "FAKE_LOG": str(self.log_path),
            "FAKE_PROC": str(self.proc),
            "FAKE_STATUS": str(self.status),
            "FAKE_ROOT_SOURCE": "synthetic-root",
            "FAKE_FRANK_PID": str(self.frank_process.pid),
            "FAKE_BRIDGE_PID": str(self.bridge_process.pid),
            "FAKE_STOCK_BINARY": str(self.stock_binary),
            "FAKE_I2C": "/dev/zero",
            "FAKE_MISSING_DESCRIPTOR_TARGET": str(
                self.root / "missing-descriptor-target"
            ),
        }

    def run(self, timeout: float = 8.0) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(self.transaction), TOKEN],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
            timeout=timeout,
            env=self.env,
        )

    def popen(self) -> subprocess.Popen[str]:
        return subprocess.Popen(
            [str(self.transaction), TOKEN],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self.env,
            start_new_session=True,
        )

    def state(self) -> dict:
        return json.loads(self.state_path.read_text(encoding="utf-8"))


class FrankInstalledCommand14Tests(unittest.TestCase):
    def assert_allowlisted_output(
        self,
        result: subprocess.CompletedProcess[str],
    ) -> None:
        for line in (result.stdout + result.stderr).splitlines():
            self.assertRegex(line, OUTPUT_LINE)
        self.assertNotIn("RAW_PRIVATE_JOURNAL_EVIDENCE", result.stdout)
        self.assertNotIn("RAW_PRIVATE_JOURNAL_EVIDENCE", result.stderr)
        self.assertNotIn("FIRST_COMMAND14_STATUS", result.stdout)

    def run_case(self, mode: str = "success") -> tuple[
        TransactionHarness,
        subprocess.CompletedProcess[str],
    ]:
        harness = TransactionHarness(mode)
        self.addCleanup(harness.close)
        return harness, harness.run()

    def test_transaction_failure_reason_set_tracks_protocol_core(self) -> None:
        core_tree = ast.parse(
            CORE.read_text(encoding="utf-8"),
            filename=str(CORE),
        )
        core_assignments = [
            node
            for node in core_tree.body
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "PROTOCOL_ERROR_REASONS"
        ]
        self.assertEqual(len(core_assignments), 1)
        core_value = core_assignments[0].value
        self.assertIsInstance(core_value, ast.Call)
        assert isinstance(core_value, ast.Call)
        self.assertIsInstance(core_value.func, ast.Name)
        assert isinstance(core_value.func, ast.Name)
        self.assertEqual(core_value.func.id, "frozenset")
        self.assertEqual(len(core_value.args), 1)
        protocol_reasons = frozenset(ast.literal_eval(core_value.args[0]))

        text = SCRIPT.read_text(encoding="ascii")
        begin = "# RESPONSE_FAILURE_REASONS_BEGIN\n"
        end = "# RESPONSE_FAILURE_REASONS_END\n"
        self.assertEqual(text.count(begin), 1)
        self.assertEqual(text.count(end), 1)
        assignment_text = text.split(begin, 1)[1].split(end, 1)[0]
        assignment_tree = ast.parse(assignment_text)
        self.assertEqual(len(assignment_tree.body), 1)
        assignment = assignment_tree.body[0]
        self.assertIsInstance(assignment, ast.Assign)
        assert isinstance(assignment, ast.Assign)
        self.assertEqual(len(assignment.targets), 1)
        self.assertIsInstance(assignment.targets[0], ast.Name)
        assert isinstance(assignment.targets[0], ast.Name)
        self.assertEqual(assignment.targets[0].id, "failure_reasons")
        transaction_reasons = frozenset(ast.literal_eval(assignment.value))

        expected = {
            "protocol-{}".format(reason) for reason in protocol_reasons
        } | {"transport-failed"}
        self.assertEqual(transaction_reasons, expected)

    def test_shell_syntax_token_gate_and_fixed_live_pins(self) -> None:
        syntax = subprocess.run(
            ["/bin/sh", "-n", str(SCRIPT)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            text=True,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        text = SCRIPT.read_text(encoding="ascii")
        self.assertIn(TOKEN, text)
        self.assertEqual(set(RETAINED_UNIT_PINS), set(CUSTOM_UNITS))
        for digest in (
            hashlib.sha256(CORE.read_bytes()).hexdigest(),
            hashlib.sha256(BRIDGE.read_bytes()).hexdigest(),
            "0cc60d12bdf18d2b278952a505459f2a"
            "f8aa88695f1093f11c27959b6f331b15",
            "e60ec191a56f89a5c8c1b18baa33015b"
            "0cebfa9f2e1e3b73c43cffc59d5a3470",
            "72f297c5c4a0a6a22809bded714f3e650"
            "b6bc4ffabd02d3641621bae8ba7a367",
            *RETAINED_UNIT_PINS.values(),
        ):
            self.assertIn(digest, text)
        self.assertIn("mv -f \"$CORE_TEMP\" \"$CORE_PATH\"", text)
        self.assertIn("mv -f \"$BRIDGE_TEMP\" \"$BRIDGE_PATH\"", text)

    def test_success_is_inactive_bounded_and_identity_free(self) -> None:
        harness, result = self.run_case()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_allowlisted_output(result)
        self.assertIn("FRANK_COMMAND14_STATUS=pass\n", result.stdout)
        self.assertIn("FRANK_COMMAND14_STOP=pass\n", result.stdout)
        self.assertIn(
            "FRANK_COMMAND14_OBSERVED_INACTIVE=yes\n",
            result.stdout,
        )
        self.assertIn(
            "FRANK_COMMAND14_EVIDENCE=retained-bounded\n",
            result.stdout,
        )
        self.assertIn(
            "FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none\n",
            result.stdout,
        )
        calls = harness.log_path.read_text(encoding="utf-8")
        self.assertLess(
            calls.index("systemctl stop"),
            calls.index("journalctl "),
        )
        self.assertFalse(harness.marker.exists())
        self.assertFalse(harness.transaction.exists())
        self.assertFalse(harness.core_candidate.exists())
        self.assertFalse(harness.bridge_candidate.exists())
        self.assertEqual((harness.app / CORE.name).read_bytes(), CORE.read_bytes())
        self.assertEqual(
            (harness.app / BRIDGE.name).read_bytes(),
            BRIDGE.read_bytes(),
        )
        evidence = harness.evidence_dir / "latest-journal.log"
        self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)
        self.assertIn(b"RAW_PRIVATE_JOURNAL_EVIDENCE", evidence.read_bytes())
        for unit in CUSTOM_UNITS:
            self.assertEqual(
                harness.state()["units"][unit]["ActiveState"],
                "inactive",
            )

    def test_preflight_and_retained_hash_failures_do_not_activate(self) -> None:
        for mutation, expected in (
            ("marker", "marker-present"),
            ("retained", "retained-artifact-hash"),
        ):
            harness = TransactionHarness()
            self.addCleanup(harness.close)
            if mutation == "marker":
                harness._write(harness.marker, b"", 0o400)
            else:
                (harness.app / RETAINED_HELPERS[0]).write_bytes(b"tampered")
            result = harness.run()
            with self.subTest(mutation=mutation):
                self.assertEqual(result.returncode, 1)
                self.assert_allowlisted_output(result)
                self.assertIn(
                    "FRANK_COMMAND14_FAILURE={}\n".format(expected),
                    result.stdout,
                )
                self.assertIn(
                    "FRANK_COMMAND14_RECOVERY=not-required-preactivation\n",
                    result.stdout,
                )
                self.assertNotIn(
                    "systemctl start",
                    harness.log_path.read_text(encoding="utf-8"),
                )

    def test_core_copy_failure_is_before_activation(self) -> None:
        harness, result = self.run_case("core_copy_failure")
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn("FRANK_COMMAND14_FAILURE=core-copy\n", result.stdout)
        self.assertFalse(harness.marker.exists())

    def test_unsafe_evidence_parent_is_rejected_before_activation(self) -> None:
        harness = TransactionHarness()
        self.addCleanup(harness.close)
        harness.evidence_parent.chmod(0o755)
        result = harness.run()
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn(
            "FRANK_COMMAND14_FAILURE=evidence-parent-metadata\n",
            result.stdout,
        )
        self.assertIn(
            "FRANK_COMMAND14_RECOVERY=not-required-preactivation\n",
            result.stdout,
        )
        self.assertNotIn(
            "systemctl start",
            harness.log_path.read_text(encoding="utf-8"),
        )

    def test_start_and_status_failures_teardown(self) -> None:
        for mode, expected in (
            ("start_failure", "systemctl-start"),
            ("no_status", "no-fresh-inactive-command14-status"),
            ("stale_status", "no-fresh-inactive-command14-status"),
            ("unsequenced_status", "no-fresh-inactive-command14-status"),
            ("active_status", "no-fresh-inactive-command14-status"),
            ("status_bad_mode", "no-fresh-inactive-command14-status"),
        ):
            harness = TransactionHarness(mode)
            self.addCleanup(harness.close)
            result = harness.run()
            with self.subTest(mode=mode):
                self.assertEqual(result.returncode, 1)
                self.assert_allowlisted_output(result)
                self.assertIn(
                    "FRANK_COMMAND14_FAILURE={}\n".format(expected),
                    result.stdout,
                )
                self.assertIn("FRANK_COMMAND14_STOP=pass\n", result.stdout)
                self.assertFalse(harness.marker.exists())

    def test_fixed_protocol_reason_fails_closed_in_the_same_run(self) -> None:
        harness, result = self.run_case("protocol_reason_status")
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn(
            "FRANK_COMMAND14_FAILURE=no-fresh-inactive-command14-status\n",
            result.stdout,
        )
        self.assertIn(
            "FRANK_COMMAND14_RESPONSE_DIAGNOSTIC="
            "protocol-extension-value-size\n",
            result.stdout,
        )
        self.assertIn("FRANK_COMMAND14_STOP=pass\n", result.stdout)
        self.assertFalse(harness.marker.exists())

    def test_unallowlisted_protocol_reason_cannot_cross_output(self) -> None:
        harness, result = self.run_case("arbitrary_reason_status")
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn(
            "FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=none\n",
            result.stdout,
        )
        self.assertNotIn("private-payload-value", result.stdout)
        self.assertNotIn("private-payload-value", result.stderr)

    def test_transport_reason_remains_retryable_until_deadline(self) -> None:
        harness, result = self.run_case("transport_reason_status")
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn(
            "FRANK_COMMAND14_RESPONSE_DIAGNOSTIC=transport-failed\n",
            result.stdout,
        )
        sleep_calls = [
            line
            for line in harness.log_path.read_text(encoding="utf-8").splitlines()
            if line.startswith("sleep ")
        ]
        self.assertEqual(len(sleep_calls), 30)

    def test_process_and_descriptor_failures_are_nonvacuous(self) -> None:
        for mode, expected in (
            ("dead_frank", "dead-frank-pid"),
            ("missing_fd_directory", "missing-frank-fd-directory"),
            ("empty_fd_directory", "empty-frank-descriptor-scan"),
            ("unreadable_fd", "unreadable-frank-descriptor"),
            ("i2c_open", "frank-opened-i2c"),
            ("pid_change", "frank-pid-changed-after-scan"),
            (
                "bridge_pid_change",
                "bridge-pid-changed-before-scan",
            ),
        ):
            harness = TransactionHarness(mode)
            self.addCleanup(harness.close)
            result = harness.run()
            with self.subTest(mode=mode):
                self.assertEqual(result.returncode, 1)
                self.assert_allowlisted_output(result)
                self.assertIn(
                    "FRANK_COMMAND14_FAILURE={}\n".format(expected),
                    result.stdout,
                )
                self.assertFalse(harness.marker.exists())

    def test_each_signal_after_marker_returns_signal_status_and_tears_down(
        self,
    ) -> None:
        for delivered, expected_status, expected_reason in (
            (signal.SIGHUP, 129, "signal-hup"),
            (signal.SIGINT, 130, "signal-int"),
            (signal.SIGTERM, 143, "signal-term"),
        ):
            harness = TransactionHarness("signal_wait")
            self.addCleanup(harness.close)
            process = harness.popen()
            deadline = time.monotonic() + 4
            while (
                not harness.marker.exists()
                and time.monotonic() < deadline
            ):
                time.sleep(0.01)
            with self.subTest(signal=delivered):
                self.assertTrue(harness.marker.exists())
                os.killpg(process.pid, delivered)
                stdout, stderr = process.communicate(timeout=5)
                result = subprocess.CompletedProcess(
                    process.args,
                    process.returncode,
                    stdout,
                    stderr,
                )
                self.assertEqual(result.returncode, expected_status)
                self.assert_allowlisted_output(result)
                self.assertIn(
                    "FRANK_COMMAND14_FAILURE={}\n".format(
                        expected_reason
                    ),
                    stdout,
                )
                self.assertIn("FRANK_COMMAND14_STOP=pass\n", stdout)
                self.assertFalse(harness.marker.exists())

    def test_blocked_evidence_is_bounded_after_successful_teardown(self) -> None:
        started = time.monotonic()
        harness, result = self.run_case("block_journal")
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 7.5)
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn("FRANK_COMMAND14_FAILURE=evidence-failed\n", result.stdout)
        self.assertIn("FRANK_COMMAND14_STOP=pass\n", result.stdout)
        self.assertFalse(harness.marker.exists())

    def test_nonregular_evidence_destination_fails_after_teardown(self) -> None:
        harness = TransactionHarness()
        self.addCleanup(harness.close)
        destination = harness.evidence_dir / "latest-journal.log"
        destination.mkdir(parents=True)
        harness.evidence_dir.chmod(0o700)
        result = harness.run()
        self.assertEqual(result.returncode, 1)
        self.assert_allowlisted_output(result)
        self.assertIn(
            "FRANK_COMMAND14_FAILURE=evidence-file-metadata\n",
            result.stdout,
        )
        self.assertIn("FRANK_COMMAND14_STOP=not-required\n", result.stdout)
        self.assertIn(
            "FRANK_COMMAND14_RECOVERY=not-required-preactivation\n",
            result.stdout,
        )
        self.assertTrue(destination.is_dir())
        self.assertFalse(harness.marker.exists())

    def test_blocked_or_failed_stop_cannot_report_success(self) -> None:
        for mode in ("block_stop", "cleanup_failure"):
            harness = TransactionHarness(mode)
            self.addCleanup(harness.close)
            started = time.monotonic()
            result = harness.run()
            with self.subTest(mode=mode):
                self.assertLess(time.monotonic() - started, 7.5)
                self.assertEqual(result.returncode, 1)
                self.assert_allowlisted_output(result)
                self.assertIn(
                    "FRANK_COMMAND14_STOP=failed-power-off-required\n",
                    result.stdout,
                )
                self.assertIn(
                    "FRANK_COMMAND14_CLEANUP=failed-power-off-required\n",
                    result.stderr,
                )
                self.assertFalse(harness.marker.exists())

    def test_reviewed_installed_state_is_retryable_after_teardown(self) -> None:
        harness = TransactionHarness()
        self.addCleanup(harness.close)
        first = harness.run()
        self.assertEqual(first.returncode, 0, first.stderr)
        harness._copy(CORE, harness.core_candidate, 0o600)
        harness._copy(BRIDGE, harness.bridge_candidate, 0o600)
        harness._prepare_transaction()
        second = harness.run()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assert_allowlisted_output(second)
        self.assertFalse(harness.marker.exists())

    def test_invalid_cli_does_not_touch_the_fixture(self) -> None:
        harness = TransactionHarness()
        self.addCleanup(harness.close)
        before = harness.state_path.read_bytes()
        result = subprocess.run(
            [str(harness.transaction), "--wrong"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
            env=harness.env,
        )
        self.assertEqual(result.returncode, 64)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        self.assertEqual(harness.state_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
