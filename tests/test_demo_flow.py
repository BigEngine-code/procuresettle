#!/usr/bin/env python3
"""Offline CLI validation tests for the demo flow script."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "demo-flow.sh"
BASH = shutil.which("bash")


class DemoFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.temp = Path(self._temp.name)
        self.bin_dir = self.temp / "bin"
        self.bin_dir.mkdir()
        cat = self.bin_dir / "cat"
        cat.write_text("#!/bin/bash\nexec /bin/cat \"$@\"\n", encoding="utf-8")
        cat.chmod(0o755)

    def install_binary(self, name: str) -> None:
        binary = self.bin_dir / name
        binary.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
        binary.chmod(0o755)

    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        if BASH is None:
            self.fail("bash is required to run the demo script")
        return subprocess.run(
            [BASH, str(SCRIPT), *args],
            cwd=self.temp,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "PATH": str(self.bin_dir)},
        )

    def test_help_flags_exit_zero_without_prerequisites(self) -> None:
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                result = self.run_script(flag)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Usage:", result.stdout)

    def test_unknown_flags_and_missing_option_values_exit_one(self) -> None:
        cases = (
            ("--unknown",),
            ("--network",),
            ("--config-dir",),
            ("--po-id",),
        )
        for args in cases:
            with self.subTest(args=args):
                result = self.run_script(*args)

                self.assertEqual(result.returncode, 1)
                self.assertIn("error:", result.stderr)

    def test_invalid_po_ids_exit_one(self) -> None:
        for po_id in ("0", "-1", "abc"):
            with self.subTest(po_id=po_id):
                result = self.run_script("--po-id", po_id)

                self.assertEqual(result.returncode, 1)
                self.assertIn("--po-id must be a positive integer", result.stderr)

    def test_missing_stellar_or_docker_exits_one_before_network_use(self) -> None:
        self.install_binary("docker")
        missing_stellar = self.run_script()
        self.assertEqual(missing_stellar.returncode, 1)
        self.assertIn("stellar CLI is not installed", missing_stellar.stderr)

        (self.bin_dir / "docker").unlink()
        self.install_binary("stellar")
        missing_docker = self.run_script()
        self.assertEqual(missing_docker.returncode, 1)
        self.assertIn("Docker is not installed", missing_docker.stderr)
        self.assertFalse((self.temp / ".stellar-demo").exists())


if __name__ == "__main__":
    unittest.main()
