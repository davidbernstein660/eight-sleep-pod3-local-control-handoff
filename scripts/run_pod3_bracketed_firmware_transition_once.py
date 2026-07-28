#!/usr/bin/env python3
"""Laptop-side wrapper for one fixed, bracketed Pod 3 firmware transition.

This executable deliberately does not add a Jump mode to the completed Ping
wrapper. It hash-pins and reuses that wrapper's proven SSH, agent, argv,
evidence, snapshot, PCAL, and UART-counter machinery, while exposing one new
fixed execution token and one fixed transition helper.

The current-checkpoint precondition binds execution to the exact accepted
post-Ping Linux boot and Frozen UART counters. No Ping, frame builder, caller
selected helper, retry, or follow-on command exists here.

This source does not authorize execution.
"""

import hashlib
import importlib.util
import os
import pathlib
import stat
import sys
import tempfile
from typing import Any, Dict, List, Tuple


EXECUTE_TOKEN = "--execute-one-reviewed-firmware-transition"

BASE_WRAPPER_RELATIVE = (
    "scripts/run_pod3_bracketed_bootloader_ping_once.py"
)
BASE_WRAPPER_SHA256 = (
    "7341523856f265d3b243092d94bf830c"
    "7e7f04644c31d119089cacefee997daf"
)

TRANSITION_PINNED_FILES: Dict[str, str] = {
    "scripts/jump_pod3_frozen_to_firmware_once.py": (
        "54c386bdfd3e98562cac25a0f590a2cd"
        "3f99ae12edfa3a163b1e99f49ad1ffc8"
    ),
    "scripts/check_pod3_frozen_firmware_transition.py": (
        "97a2844c4252856c94aa507231810a125"
        "d7583f1dfdb087875dec34bbdfc713a"
    ),
    "tests/test_jump_pod3_frozen_to_firmware_once.py": (
        "1026f8d8666a0650d9a5563647ba934d"
        "b69db99509837137f37cc41f051d5285"
    ),
    "tests/test_check_pod3_frozen_firmware_transition.py": (
        "b6a5678e8ae4fc2c455a64ecbe05e021"
        "71e61f7698dd66c3c009b914e90de34d"
    ),
}

# These are deliberate single-use checkpoint pins. Do not loosen or
# dynamically "repair" them: a mismatch requires a newly evidenced state,
# source change, and review.
EXPECTED_BOOT_ID = "f88f4d62-8431-4563-bb1e-44d830a4baf6"
EXPECTED_UART_TX_BEFORE = 33
EXPECTED_UART_RX_BEFORE = 14486
EXPECTED_TRANSITION_TX_BYTES = 5
EXPECTED_PROTOCOL_OUTCOME = "positive-expected-application-startup"

# This is an anomaly ceiling, not a claimed hardware-buffer capacity. One
# protocol frame is at most 259 bytes (SOF, length, 255-byte payload, CRC).
# Four maximum frames tolerate a generous close-boundary backlog while
# refusing a gross helper/kernel accounting divergence.
MAX_RX_BRACKET_EXCESS_BYTES = 4 * 259


class TransitionWrapperError(RuntimeError):
    """The fixed wrapper cannot preserve its reviewed boundary."""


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


def _load_hash_pinned_base(repo_root: pathlib.Path) -> Any:
    base_path = repo_root / BASE_WRAPPER_RELATIVE
    try:
        base_lstat = base_path.lstat()
        resolved = base_path.resolve(strict=True)
    except OSError as exc:
        raise TransitionWrapperError(
            "base wrapper is unavailable"
        ) from exc
    if resolved != base_path:
        raise TransitionWrapperError("base wrapper path contains a symlink")
    if not stat.S_ISREG(base_lstat.st_mode) or stat.S_ISLNK(
        base_lstat.st_mode
    ):
        raise TransitionWrapperError(
            "base wrapper is not a regular non-symlink"
        )
    if _sha256_file(base_path) != BASE_WRAPPER_SHA256:
        raise TransitionWrapperError("base wrapper hash mismatch")

    spec = importlib.util.spec_from_file_location(
        "pod3_hash_pinned_ping_wrapper_base",
        base_path,
    )
    if spec is None or spec.loader is None:
        raise TransitionWrapperError("cannot load hash-pinned base wrapper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_transition_pinned_file(
    repo_root: pathlib.Path,
    relative: str,
) -> bytes:
    expected = TRANSITION_PINNED_FILES.get(relative)
    if expected is None:
        raise TransitionWrapperError(
            "attempted to read an unpinned transition source"
        )
    path = repo_root / relative
    data = path.read_bytes()
    if _sha256_bytes(data) != expected:
        raise TransitionWrapperError(
            "transition source changed before use: {}".format(relative)
        )
    return data


def _validate_transition_pins(
    repo_root: pathlib.Path,
    evidence_dir: pathlib.Path,
    base: Any,
) -> None:
    lines = [
        "{}  {}".format(BASE_WRAPPER_SHA256, BASE_WRAPPER_RELATIVE)
    ]
    for relative, expected in sorted(TRANSITION_PINNED_FILES.items()):
        actual = _sha256_file(repo_root / relative)
        lines.append("{}  {}".format(actual, relative))
        if actual != expected:
            raise TransitionWrapperError(
                "transition source pin mismatch: {}".format(relative)
            )
    base._write_text(
        evidence_dir / "local-transition-source-hashes.txt",
        "\n".join(lines) + "\n",
    )


def _make_evidence_dir() -> pathlib.Path:
    runtime_root = pathlib.Path("/run/user/{}".format(os.getuid()))
    if not runtime_root.is_dir():
        raise TransitionWrapperError(
            "per-user runtime directory is absent"
        )
    path = pathlib.Path(
        tempfile.mkdtemp(
            prefix="pod3-transition-live.",
            dir=str(runtime_root),
        )
    )
    os.chmod(path, 0o700)
    return path


def _require_transition_metadata(
    metadata: Dict[str, str],
) -> None:
    expected = {
        "T1_STATUS": "success",
        "T1_TRANSITION_TRANSMIT_STATE": "one-complete-write",
        "T1_TRANSITION_WRITE_CALLS": "1",
        "T1_TRANSITION_WRITE_BYTES": "5",
        "T1_TERMIOS_RESTORED": "yes",
        "T1_UNEXPECTED_OWNER_OBSERVED": "no",
    }
    for key, value in expected.items():
        if metadata.get(key) != value:
            raise TransitionWrapperError(
                "transition metadata mismatch: {}".format(key)
            )


def _require_transition_acceptance(
    acceptance: Dict[str, str],
) -> None:
    expected = {
        "T1_ACCEPTANCE_STATUS": "mechanical-pass",
        "T1_PROTOCOL_OUTCOME": EXPECTED_PROTOCOL_OUTCOME,
        "T1_JUMP_ACCEPT_COUNT": "1",
        "T1_BL_JUMP_DIAGNOSTIC_COUNT": "1",
        "T1_EXPECTED_FW_VERSION_COUNT": "1",
        "T1_EXPECTED_FW_BUILD_COUNT": "1",
        "T1_UNEXPECTED_FW_VERSION_COUNT": "0",
    }
    for key, value in expected.items():
        if acceptance.get(key) != value:
            raise TransitionWrapperError(
                "transition acceptance mismatch: {}".format(key)
            )


def execute_once(
    repo_root: pathlib.Path,
    base: Any,
) -> Tuple[int, pathlib.Path]:
    evidence_dir = _make_evidence_dir()
    errors: List[str] = []
    authorization_consumed = False
    transition_attempted = False
    status: Dict[str, str] = {
        "authorization_consumed": "no",
        "started_utc": base._utc_now(),
        "status": "failed",
    }

    try:
        base._local_preflight(repo_root, evidence_dir)
        _validate_transition_pins(repo_root, evidence_dir, base)

        strict = base.run_remote(
            evidence_dir,
            "01-strict-preflight",
            "strict-preflight",
        )
        base._require_normal_exit(strict)

        pre_snapshot_result = base.run_remote(
            evidence_dir,
            "02-pre-snapshot",
            "snapshot",
            base.SNAPSHOT_SCRIPT,
        )
        pre_snapshot = base._validate_snapshot(pre_snapshot_result)
        if pre_snapshot.get("boot_id") != EXPECTED_BOOT_ID:
            raise TransitionWrapperError(
                "pre-transition boot ID is not the accepted Ping boot"
            )

        c0_before_result = base.run_remote(
            evidence_dir,
            "03-c0-before",
            "python-helper",
            base._read_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        c0_before = base._validate_c0(
            repo_root,
            evidence_dir,
            c0_before_result,
            "03-c0-before-checker",
        )

        uart_before_result = base.run_remote(
            evidence_dir,
            "04-uart-before",
            "uart-counter",
        )
        base._require_normal_exit(uart_before_result)
        tx_before, rx_before = base._parse_uart_counter(
            base._read_bytes(uart_before_result.stdout)
        )
        if (
            tx_before != EXPECTED_UART_TX_BEFORE
            or rx_before != EXPECTED_UART_RX_BEFORE
        ):
            raise TransitionWrapperError(
                "Frozen UART counters do not continue the accepted Ping"
            )

        base._write_text(
            evidence_dir / "TRANSITION_INVOCATION_STARTED",
            (
                "authorization=one-reviewed-firmware-transition\n"
                "started_utc={}\n"
            ).format(base._utc_now()),
        )
        authorization_consumed = True
        status["authorization_consumed"] = "yes"
        transition_attempted = True

        transition_result = base.run_remote(
            evidence_dir,
            "05-transition",
            "python-helper",
            _read_transition_pinned_file(
                repo_root,
                "scripts/jump_pod3_frozen_to_firmware_once.py",
            ),
            timeout_seconds=30.0,
        )

        # These four post-transition operations are each attempted once.
        uart_after_result = base.run_remote(
            evidence_dir,
            "06-uart-after",
            "uart-counter",
        )
        c0_after_result = base.run_remote(
            evidence_dir,
            "07-c0-after",
            "python-helper",
            base._read_pinned_file(
                repo_root,
                "scripts/read_pod3_pcal6416a_state_once.py",
            ),
        )
        post_snapshot_result = base.run_remote(
            evidence_dir,
            "08-post-snapshot",
            "snapshot",
            base.SNAPSHOT_SCRIPT,
        )

        # Re-hash the local checker at the point of use. It is not streamed to
        # the Pod, but its verdict is load-bearing for wrapper success.
        _read_transition_pinned_file(
            repo_root,
            "scripts/check_pod3_frozen_firmware_transition.py",
        )
        transition_checker = base.run_local(
            evidence_dir,
            "05-transition-checker",
            (
                sys.executable,
                str(
                    repo_root
                    / "scripts/check_pod3_frozen_firmware_transition.py"
                ),
                "--metadata",
                str(transition_result.stderr),
                "--raw",
                str(transition_result.stdout),
            ),
        )
        c0_after = base._validate_c0(
            repo_root,
            evidence_dir,
            c0_after_result,
            "07-c0-after-checker",
        )
        post_snapshot = base._validate_snapshot(post_snapshot_result)

        base._require_normal_exit(transition_result)
        base._require_normal_exit(transition_checker)
        base._require_normal_exit(uart_after_result)
        if c0_after != c0_before:
            raise TransitionWrapperError("PCAL bracket changed")
        if pre_snapshot.get("boot_id") != post_snapshot.get("boot_id"):
            raise TransitionWrapperError("boot ID changed")
        try:
            if float(post_snapshot["uptime"]) <= float(
                pre_snapshot["uptime"]
            ):
                raise TransitionWrapperError("uptime did not advance")
        except (KeyError, ValueError) as exc:
            raise TransitionWrapperError(
                "snapshot uptime is invalid"
            ) from exc

        tx_after, rx_after = base._parse_uart_counter(
            base._read_bytes(uart_after_result.stdout)
        )
        response = base._read_bytes(transition_result.stdout)
        transition_metadata = base._parse_key_values(
            base._read_bytes(transition_result.stderr)
        )
        transition_acceptance = base._parse_key_values(
            base._read_bytes(transition_checker.stdout)
        )

        if tx_after - tx_before != EXPECTED_TRANSITION_TX_BYTES:
            raise TransitionWrapperError(
                "transition UART TX delta is not exactly five"
            )
        # The kernel counter includes bytes accepted while the descriptor was
        # open; helper output includes only bytes read before close. Bytes
        # already counted but unread at close can therefore produce an
        # excess. A deficit is contradictory, and a gross excess remains a
        # stop-and-review condition.
        rx_delta = rx_after - rx_before
        rx_bracket_excess = rx_delta - len(response)
        status.update(
            {
                "uart_rx_after": str(rx_after),
                "uart_rx_before": str(rx_before),
                "uart_rx_bracket_excess": str(rx_bracket_excess),
                "uart_rx_bracket_excess_max": str(
                    MAX_RX_BRACKET_EXCESS_BYTES
                ),
                "uart_rx_delta": str(rx_delta),
            }
        )
        if rx_delta < len(response):
            raise TransitionWrapperError(
                "transition UART RX delta is smaller than raw response"
            )
        if rx_bracket_excess > MAX_RX_BRACKET_EXCESS_BYTES:
            raise TransitionWrapperError(
                "transition UART RX bracket excess exceeds reviewed ceiling"
            )
        _require_transition_metadata(transition_metadata)
        _require_transition_acceptance(transition_acceptance)

        status.update(
            {
                "boot_id_after": post_snapshot["boot_id"],
                "boot_id_before": pre_snapshot["boot_id"],
                "c0_after": c0_after.hex(),
                "c0_before": c0_before.hex(),
                "finished_utc": base._utc_now(),
                "firmware_build_count": transition_acceptance[
                    "T1_EXPECTED_FW_BUILD_COUNT"
                ],
                "firmware_version_count": transition_acceptance[
                    "T1_EXPECTED_FW_VERSION_COUNT"
                ],
                "transition_protocol_outcome": transition_acceptance[
                    "T1_PROTOCOL_OUTCOME"
                ],
                "transition_response_bytes": str(len(response)),
                "transition_response_sha256": _sha256_bytes(response),
                "status": "success",
                "uart_tx_after": str(tx_after),
                "uart_tx_before": str(tx_before),
                "uart_tx_delta": str(tx_after - tx_before),
            }
        )
    except (TransitionWrapperError, base.WrapperError) as exc:
        errors.append(str(exc))
    except BaseException as exc:
        errors.append(
            "unexpected {}: {}".format(type(exc).__name__, str(exc))
        )

    status["authorization_consumed"] = (
        "yes" if authorization_consumed else "no"
    )
    status["transition_attempted"] = (
        "yes" if transition_attempted else "no"
    )
    if errors:
        status["errors"] = " | ".join(
            error.replace("\n", " ") for error in errors
        )
        status["finished_utc"] = base._utc_now()
    status_name = (
        "STATUS_SUCCESS"
        if status.get("status") == "success"
        else "STATUS_FAILED"
    )
    base._finalize_evidence(evidence_dir, status_name, status)
    return (
        0 if status.get("status") == "success" else 1,
        evidence_dir,
    )


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] != EXECUTE_TOKEN:
        print(
            "usage: run_pod3_bracketed_firmware_transition_once.py "
            + EXECUTE_TOKEN,
            file=sys.stderr,
        )
        return 64

    os.umask(0o077)
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    try:
        base = _load_hash_pinned_base(repo_root)
        returncode, evidence_dir = execute_once(repo_root, base)
    except TransitionWrapperError as exc:
        print("TRANSITION_WRAPPER_STATUS=failed", file=sys.stderr)
        print(
            "TRANSITION_WRAPPER_ERROR={}".format(
                str(exc).replace("\n", " ")
            ),
            file=sys.stderr,
        )
        return 1
    print("TRANSITION_WRAPPER_EVIDENCE_DIR={}".format(evidence_dir))
    print(
        "TRANSITION_WRAPPER_STATUS={}".format(
            "success" if returncode == 0 else "failed"
        )
    )
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
