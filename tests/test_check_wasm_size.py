#!/usr/bin/env python3
"""Offline CLI tests for the WASM size checker."""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check-wasm-size.py"


class CheckWasmSizeTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.wasm = Path(directory.name) / "sample.wasm"
        self.payload = bytes(range(256)) * 4 + b"abc"
        self.wasm.write_bytes(self.payload)

    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.wasm), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_at_or_below_limit(self) -> None:
        size = len(self.payload)
        digest = hashlib.sha256(self.payload).hexdigest()
        for limit in (size, size + 1):
            with self.subTest(limit=limit):
                result = self.run_script("--max-size", str(limit))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"Size: {size} bytes", result.stdout)
                self.assertIn(f"SHA256: {digest}", result.stdout.splitlines())
                self.assertIn("PASS:", result.stdout)

    def test_exact_byte_overage(self) -> None:
        for flag, limit, excess in (
            ("--max-size", "1020", 7),
            ("--max-size-kb", "1", 3),
            ("--max-size-bytes", "1000", 27),
        ):
            with self.subTest(flag=flag):
                result = self.run_script(flag, limit)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(
                    result.stderr.strip(),
                    f"ERROR: WASM exceeds maximum size by {excess} bytes",
                )

    def test_missing_file(self) -> None:
        self.wasm.unlink()
        result = self.run_script()
        self.assertEqual(result.returncode, 2)
        self.assertIn("ERROR: WASM file not found", result.stderr)

    def test_negative_limit(self) -> None:
        for flag in ("--max-size", "--max-size-kb", "--max-size-bytes"):
            with self.subTest(flag=flag):
                result = self.run_script(flag, "-1")
                self.assertEqual(result.returncode, 2)
                self.assertIn("ERROR: maximum size must not be negative", result.stderr)

    def test_flag_precedence(self) -> None:
        limits = ("--max-size-kb", "2", "--max-size", "1")
        result = self.run_script(*limits)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Maximum: 2048 bytes", result.stdout)

        result = self.run_script("--max-size-bytes", "0", *limits)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Maximum: 0 bytes", result.stdout)


if __name__ == "__main__":
    unittest.main()
