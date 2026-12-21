#!/usr/bin/env python3
"""Offline tests for the verbose Cargo test runner."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "test-verbose.sh"


class TestVerboseTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.temp = Path(self._temp.name)
        self.bin_dir = self.temp / "bin"
        self.bin_dir.mkdir()
        self.capture = self.temp / "cargo-capture.txt"
        cargo = self.bin_dir / "cargo"
        cargo.write_text(
            "#!/usr/bin/env bash\n"
            'printf \'%s\\n\' "$RUST_BACKTRACE" > "$FAKE_CARGO_CAPTURE"\n'
            'printf \'%s\\n\' "$@" >> "$FAKE_CARGO_CAPTURE"\n'
            'exit "$FAKE_CARGO_STATUS"\n',
            encoding="utf-8",
        )
        cargo.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{self.bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
            "FAKE_CARGO_CAPTURE": str(self.capture),
            "FAKE_CARGO_STATUS": "0",
        }

    def run_script(self, *, status: int = 0) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SCRIPT)],
            cwd=self.temp,
            capture_output=True,
            text=True,
            check=False,
            env={**self.env, "FAKE_CARGO_STATUS": str(status)},
        )

    def test_sets_backtrace_and_forwards_cargo_test_flags(self) -> None:
        result = self.run_script()

        self.assertEqual(result.returncode, 0, result.stderr)
        captured = self.capture.read_text(encoding="utf-8").splitlines()
        self.assertEqual(captured[0], "1")
        self.assertEqual(captured[1:], ["test", "--color", "always", "--", "--nocapture"])

    def test_propagates_cargo_failure_status(self) -> None:
        result = self.run_script(status=17)

        self.assertEqual(result.returncode, 17)


if __name__ == "__main__":
    unittest.main()
