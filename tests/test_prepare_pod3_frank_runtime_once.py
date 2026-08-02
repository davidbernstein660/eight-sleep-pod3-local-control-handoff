#!/usr/bin/env python3
"""Host-only tests for Frank's private volatile compatibility tree."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "prepare_pod3_frank_runtime_once.py"
SPEC = importlib.util.spec_from_file_location(
    "prepare_pod3_frank_runtime_once",
    MODULE_PATH,
)
assert SPEC is not None and SPEC.loader is not None
runtime = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runtime
SPEC.loader.exec_module(runtime)


DEVICE_ID = b"d" * 40
DEVICE_LABEL = b"l" * 23


class FrankRuntimePreparationTests(unittest.TestCase):
    def _fixture(self, base: pathlib.Path):
        private_root = base / "private-root"
        source = private_root / "private" / "deviceinfo"
        runtime_root = base / "runtime"
        source.mkdir(parents=True, mode=0o700)
        runtime_root.mkdir(mode=0o700)
        for directory in (
            private_root,
            private_root / "private",
            source,
            runtime_root,
        ):
            os.chmod(directory, 0o700)
        for name, data in (
            (runtime.DEVICE_ID_NAME, DEVICE_ID),
            (runtime.DEVICE_LABEL_NAME, DEVICE_LABEL),
        ):
            path = source / name
            path.write_bytes(data)
            os.chmod(path, runtime.SOURCE_FILE_MODE)
        return private_root, source, runtime_root

    def _prepare(
        self,
        source: pathlib.Path,
        private_root: pathlib.Path,
        runtime_root: pathlib.Path,
    ):
        return runtime._prepare_runtime(
            source,
            private_root,
            runtime_root,
            expected_uid=os.geteuid(),
            expected_gid=os.getegid(),
        )

    def test_exact_files_modes_and_run_info(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            private_root, source, runtime_root = self._fixture(base)
            result = self._prepare(source, private_root, runtime_root)

            deviceinfo = runtime_root / "persistent" / "deviceinfo"
            self.assertEqual(
                (deviceinfo / runtime.DEVICE_ID_NAME).read_bytes(),
                DEVICE_ID,
            )
            self.assertEqual(
                (deviceinfo / runtime.DEVICE_LABEL_NAME).read_bytes(),
                DEVICE_LABEL,
            )
            self.assertEqual(
                (deviceinfo / runtime.RUN_INFO_NAME).read_bytes(),
                runtime.RUN_INFO_BYTES,
            )
            self.assertEqual(len(runtime.RUN_INFO_BYTES), 36)
            self.assertEqual(
                hashlib.sha256(runtime.RUN_INFO_BYTES).hexdigest(),
                runtime.RUN_INFO_SHA256,
            )
            self.assertEqual(
                stat.S_IMODE(os.lstat(deviceinfo).st_mode),
                0o700,
            )
            for name in (
                runtime.DEVICE_ID_NAME,
                runtime.DEVICE_LABEL_NAME,
                runtime.RUN_INFO_NAME,
            ):
                info = os.lstat(deviceinfo / name)
                self.assertTrue(stat.S_ISREG(info.st_mode))
                self.assertEqual(stat.S_IMODE(info.st_mode), 0o400)
            self.assertEqual(
                result,
                {
                    "status": "ready",
                    "identity_files": "2",
                    "run_info_sha256": runtime.RUN_INFO_SHA256,
                },
            )

    def test_idempotent_rebuild_replaces_only_known_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            private_root, source, runtime_root = self._fixture(base)
            self._prepare(source, private_root, runtime_root)
            deviceinfo = runtime_root / "persistent" / "deviceinfo"
            before = {
                name: os.lstat(deviceinfo / name).st_ino
                for name in (
                    runtime.DEVICE_ID_NAME,
                    runtime.DEVICE_LABEL_NAME,
                    runtime.RUN_INFO_NAME,
                )
            }
            self._prepare(source, private_root, runtime_root)
            after = {
                name: os.lstat(deviceinfo / name).st_ino
                for name in before
            }
            self.assertTrue(all(before[name] != after[name] for name in before))
            self.assertEqual(
                sorted(path.name for path in deviceinfo.iterdir()),
                sorted(
                    (
                        runtime.DEVICE_ID_NAME,
                        runtime.DEVICE_LABEL_NAME,
                        runtime.RUN_INFO_NAME,
                    )
                ),
            )

    def test_source_symlink_or_wrong_metadata_is_rejected_before_copy(self) -> None:
        for mutation in ("symlink", "mode", "size"):
            with self.subTest(mutation=mutation):
                with tempfile.TemporaryDirectory() as temporary:
                    base = pathlib.Path(temporary)
                    private_root, source, runtime_root = self._fixture(base)
                    target = source / runtime.DEVICE_ID_NAME
                    if mutation == "symlink":
                        target.unlink()
                        target.symlink_to(source / runtime.DEVICE_LABEL_NAME)
                    elif mutation == "mode":
                        os.chmod(target, 0o644)
                    else:
                        target.write_bytes(b"x")
                        os.chmod(target, runtime.SOURCE_FILE_MODE)
                    with self.assertRaises(
                        runtime.FrankRuntimePreparationError
                    ):
                        self._prepare(source, private_root, runtime_root)
                    self.assertFalse((runtime_root / "persistent").exists())

    def test_unexpected_runtime_entry_is_never_removed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            private_root, source, runtime_root = self._fixture(base)
            deviceinfo = runtime_root / "persistent" / "deviceinfo"
            deviceinfo.mkdir(parents=True, mode=0o700)
            os.chmod(runtime_root / "persistent", 0o700)
            os.chmod(deviceinfo, 0o700)
            unexpected = deviceinfo / "keep-me"
            unexpected.write_bytes(b"untouched")
            with self.assertRaises(runtime.FrankRuntimePreparationError):
                self._prepare(source, private_root, runtime_root)
            self.assertEqual(unexpected.read_bytes(), b"untouched")

    def test_shared_control_directory_is_empty_and_group_traversable(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "shared-control"
            path.mkdir(mode=0o700)
            os.chmod(path, 0o700)
            runtime._prepare_shared_control_directory(
                path,
                expected_uid=os.geteuid(),
                initial_gid=os.getegid(),
                mqtt_gid=os.getegid(),
            )
            info = os.lstat(path)
            self.assertEqual(
                stat.S_IMODE(info.st_mode),
                runtime.SHARED_CONTROL_DIRECTORY_MODE,
            )
            self.assertEqual(list(path.iterdir()), [])

    def test_shared_control_directory_rejects_existing_content(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "shared-control"
            path.mkdir(mode=0o700)
            os.chmod(path, 0o700)
            (path / "unexpected").write_bytes(b"x")
            with self.assertRaises(runtime.FrankRuntimePreparationError):
                runtime._prepare_shared_control_directory(
                    path,
                    expected_uid=os.geteuid(),
                    initial_gid=os.getegid(),
                    mqtt_gid=os.getegid(),
                )

    def test_destination_symlink_is_refused_and_survives(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = pathlib.Path(temporary)
            private_root, source, runtime_root = self._fixture(base)
            deviceinfo = runtime_root / "persistent" / "deviceinfo"
            deviceinfo.mkdir(parents=True, mode=0o700)
            os.chmod(runtime_root / "persistent", 0o700)
            os.chmod(deviceinfo, 0o700)
            external = base / "external"
            external.write_bytes(b"outside")
            link = deviceinfo / runtime.DEVICE_ID_NAME
            link.symlink_to(external)
            with self.assertRaises(runtime.FrankRuntimePreparationError):
                self._prepare(source, private_root, runtime_root)
            self.assertTrue(link.is_symlink())
            self.assertEqual(external.read_bytes(), b"outside")

    def test_production_cli_rejects_arguments_before_path_access(self) -> None:
        result = subprocess.run(
            [sys.executable, os.fspath(MODULE_PATH), "--not-allowed"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(result.returncode, 64)
        self.assertEqual(result.stdout, "")
        self.assertIn("accepts no arguments", result.stderr)

    def test_source_does_not_emit_identity_values_or_hashes(self) -> None:
        text = MODULE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("sha256(identities", text)
        self.assertNotIn("decode(", text)
        self.assertNotIn("DEVICE_ID=", text)
        self.assertNotIn("DEVICE_LABEL=", text)


if __name__ == "__main__":
    unittest.main()
