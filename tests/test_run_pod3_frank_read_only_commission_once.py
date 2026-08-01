#!/usr/bin/env python3
"""Tests for the hard-retired monolithic Frank commissioning runner."""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import pathlib
import subprocess
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNNER_PATH = (
    ROOT / "scripts" / "run_pod3_frank_read_only_commission_once.py"
)

SPEC = importlib.util.spec_from_file_location(
    "run_pod3_frank_read_only_commission_once",
    RUNNER_PATH,
)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


class RetiredFrankCommissionRunnerTests(unittest.TestCase):
    def test_runner_parses_as_python39(self) -> None:
        ast.parse(
            RUNNER_PATH.read_text(encoding="utf-8"),
            filename=str(RUNNER_PATH),
            feature_version=(3, 9),
        )

    def test_invalid_arguments_return_only_usage(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            self.assertEqual(runner.main(["runner"]), 64)
        self.assertEqual(
            output.getvalue(),
            "usage: run_pod3_frank_read_only_commission_once.py "
            + runner.EXECUTE_TOKEN
            + "\n",
        )

    def test_historical_token_returns_only_fixed_retirement(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            self.assertEqual(
                runner.main(["runner", runner.EXECUTE_TOKEN]),
                1,
            )
        self.assertEqual(
            output.getvalue(),
            runner.RETIREMENT_STATUS + "\n",
        )

    def test_subprocess_token_cannot_report_success(self) -> None:
        result = subprocess.run(
            [sys.executable, "-B", str(RUNNER_PATH), runner.EXECUTE_TOKEN],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, runner.RETIREMENT_STATUS + "\n")

    def test_source_contains_no_retained_live_implementation(self) -> None:
        tree = ast.parse(RUNNER_PATH.read_text(encoding="utf-8"))
        imported = {
            alias.name.partition(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        } | {
            node.module.partition(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        }
        self.assertEqual(imported, {"__future__", "sys", "typing"})
        public_functions = {
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        self.assertEqual(public_functions, {"main"})


if __name__ == "__main__":
    unittest.main()
