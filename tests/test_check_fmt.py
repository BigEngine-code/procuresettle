"""Formatting script tests.

Issue #366: Offline test coverage for formatting script checks.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = "/home/omotemmy/Documents/drips/procuresettle/scripts/check-fmt.sh"


class TestCheckFmt(unittest.TestCase):
    """Tests for the ``scripts/check-fmt.sh`` formatting script."""

    def setUp(self) -> None:
        self._original_cwd = os.getcwd()
        self._original_path = os.environ.get("PATH", "")

    def _make_tmp_cargo_executable(self, shim_name: str, should_fail: bool = False) -> tuple[Path, Path]:
        """Create a temporary cargo shim that simulates formatting outcomes.

        Returns the shim path and its parent temp directory for cleanup.
        """
        tmpdir = Path(tempfile.mkdtemp())
        shim_path = tmpdir / shim_name
        # Write content first, then make executable
        if should_fail:
            content = (
                '#!/usr/bin/env bash\n'
                'echo "Formatting check failed: one or more Rust files need formatting." >&2\n'
                'exit 1\n'
            )
        else:
            content = (
                '#!/usr/bin/env bash\n'
                'echo "Formatting check passed: all Rust files are formatted."\n'
                'exit 0\n'
            )
        shim_path.write_text(content)
        shim_path.chmod(0o755)
        return shim_path, tmpdir

    def _run_check_fmt_with_shim(self, shim_path: Path, tmpdir: Path) -> subprocess.CompletedProcess:
        """Run check-fmt.sh with a custom cargo shim in PATH."""
        env = os.environ.copy()
        env["PATH"] = str(shim_path.parent) + os.pathsep + self._original_path
        return subprocess.run(
            ["bash", SCRIPT],
            capture_output=True,
            text=True,
            env=env,
            cwd=self._original_cwd,
        )

    def test_formatting_success_exits_0(self) -> None:
        """Formatting success: script exits with code 0 and prints success output."""
        shim_path, tmpdir = self._make_tmp_cargo_executable("cargo_shim_success", should_fail=False)
        try:
            result = self._run_check_fmt_with_shim(shim_path, tmpdir)
            self.assertEqual(result.returncode, 0, f"Expected exit 0, got {result.returncode}\nstderr={result.stderr}\nstdout={result.stdout}")
            self.assertIn("Formatting check passed", result.stdout)
        finally:
            try:
                shim_path.unlink()
            except Exception:
                pass
            try:
                tmpdir.rmdir()
            except Exception:
                pass

    def test_formatting_failure_propagates_exit_code(self) -> None:
        """Formatting failure: script propagates the original exit code from the simulated cargo command."""
        shim_path, tmpdir = self._make_tmp_cargo_executable("cargo_shim_fail", should_fail=True)
        try:
            result = self._run_check_fmt_with_shim(shim_path, tmpdir)
            # The script should propagate cargo's exit code (1)
            self.assertEqual(result.returncode, 1, f"Expected exit 1, got {result.returncode}")
        finally:
            try:
                shim_path.unlink()
            except Exception:
                pass
            try:
                tmpdir.rmdir()
            except Exception:
                pass

    def test_failure_output_includes_remediation_guidance(self) -> None:
        """Failure output includes the expected remediation guidance on stderr."""
        shim_path, tmpdir = self._make_tmp_cargo_executable("cargo_shim_remediate", should_fail=True)
        try:
            result = self._run_check_fmt_with_shim(shim_path, tmpdir)
            self.assertEqual(result.returncode, 1)
            # The script prints remediation guidance to stderr
            self.assertIn("Remediation", result.stderr)
            self.assertIn("cargo fmt", result.stderr)
        finally:
            try:
                shim_path.unlink()
            except Exception:
                pass
            try:
                tmpdir.rmdir()
            except Exception:
                pass

    def test_independence_from_rust_installed(self) -> None:
        """Test is independent of whether Rust or Cargo is installed locally."""
        shim_path, tmpdir = self._make_tmp_cargo_executable("cargo_shim_no_rust", should_fail=False)
        try:
            result = self._run_check_fmt_with_shim(shim_path, tmpdir)
            # Script should still succeed via the shim
            self.assertEqual(result.returncode, 0)
        finally:
            try:
                shim_path.unlink()
            except Exception:
                pass
            try:
                tmpdir.rmdir()
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main()
