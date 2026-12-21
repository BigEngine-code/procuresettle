"""Local flagship proof dry-run tests.

Issue #369: Offline test coverage for local flagship proof dry-run.
"""
import json
import subprocess
import sys
import tempfile
import os
import unittest
from pathlib import Path

# Provide a tomllib mock for Python < 3.11, since the scripts import it at module level.
_TOMLIB_MOCK_DIR = Path(__file__).resolve().parent.parent / "tmp_tomllib_mock"
if not _TOMLIB_MOCK_DIR.exists():
    _TOMLIB_MOCK_DIR.mkdir(parents=True, exist_ok=True)
    (_TOMLIB_MOCK_DIR / "tomllib.py").write_text(
        "import tomli\nloads = tomli.loads\n"
    )

SCRIPT_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SCRIPT_DIR / "scripts" / "local-flagship-proof.py"


class TestLocalFlagshipProofDryRun(unittest.TestCase):
    """Tests for the local flagship proof dry-run behaviour."""

    def _run_script(self, args: list[str]) -> subprocess.CompletedProcess:
        """Run the flagship proof script with given args and tomllib mock on PYTHONPATH."""
        env = os.environ.copy()
        env["PYTHONPATH"] = str(_TOMLIB_MOCK_DIR) + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, str(SCRIPT)] + args,
            capture_output=True,
            text=True,
            env=env,
        )

    def _parse_dry_run_output(self, stdout: str) -> dict:
        """Parse the dry-run output, skipping the PROCURESETTLE header line."""
        lines = stdout.strip().splitlines()
        # Find the first line that starts with '{' (the JSON object)
        for line in lines:
            line = line.strip()
            if line.startswith("{"):
                return json.loads(line)
        raise ValueError("No JSON output found in dry-run stdout")

    def _parse_dry_run_output(self, stdout: str) -> dict:
        """Parse the dry-run output, skipping the PROCURESETTLE header line.

        The script prints a header line (e.g.
        ``PROCURESETTLE_LOCAL_FLAGSHIP_PROOF_DRY_RUN``) followed by a JSON
        object on the next line.  We locate the opening ``{`` and take everything
        from there to the end of stdout, then parse it as JSON.
        """
        idx = stdout.find("{")
        if idx == -1:
            raise ValueError("No JSON output found in dry-run stdout")
        json_text = stdout[idx:]
        return json.loads(json_text)

    def test_help_exits_0(self) -> None:
        """--help exits with code 0."""
        result = self._run_script(["--help"])
        self.assertEqual(result.returncode, 0)

    def test_dry_run_with_valid_paths_exits_0(self) -> None:
        """--dry-run with temporary config and WASM paths exits with code 0."""
        tmpdir = Path(tempfile.mkdtemp())
        config_dir = tmpdir
        wasm_tmp = tmpdir / "test.wasm"
        wasm_tmp.write_text("")

        result = self._run_script(
            [
                "--config-dir", str(config_dir),
                "--wasm", str(wasm_tmp),
                "--issuer-identity", "test-issuer",
                "--buyer-identity", "test-buyer",
                "--buyer-address", "test-buyer-address",
                "--supplier-identity", "test-supplier",
                "--supplier-address", "test-supplier-address",
                "--sac-id", "test-sac-id",
                "--dry-run",
            ]
        )
        self.assertEqual(result.returncode, 0, f"dry-run failed: stderr={result.stderr}")

    def test_dry_run_output_is_valid_json(self) -> None:
        """Successful dry-run output is valid JSON."""
        tmpdir = Path(tempfile.mkdtemp())
        config_dir = tmpdir
        wasm_tmp = tmpdir / "test.wasm"
        wasm_tmp.write_text("")

        result = self._run_script(
            [
                "--config-dir", str(config_dir),
                "--wasm", str(wasm_tmp),
                "--issuer-identity", "test-issuer",
                "--buyer-identity", "test-buyer",
                "--buyer-address", "test-buyer-address",
                "--supplier-identity", "test-supplier",
                "--supplier-address", "test-supplier-address",
                "--sac-id", "test-sac-id",
                "--dry-run",
            ]
        )
        self.assertEqual(result.returncode, 0)
        data = self._parse_dry_run_output(result.stdout)
        self.assertIsInstance(data, dict)

    def test_dry_run_json_transactions_submitted_0(self) -> None:
        """JSON contains transactions_submitted: 0 and the planned proof flows."""
        tmpdir = Path(tempfile.mkdtemp())
        config_dir = tmpdir
        wasm_tmp = tmpdir / "test.wasm"
        wasm_tmp.write_text("")

        result = self._run_script(
            [
                "--config-dir", str(config_dir),
                "--wasm", str(wasm_tmp),
                "--issuer-identity", "test-issuer",
                "--buyer-identity", "test-buyer",
                "--buyer-address", "test-buyer-address",
                "--supplier-identity", "test-supplier",
                "--supplier-address", "test-supplier-address",
                "--sac-id", "test-sac-id",
                "--dry-run",
            ]
        )
        self.assertEqual(result.returncode, 0)
        data = self._parse_dry_run_output(result.stdout)
        self.assertEqual(data["transactions_submitted"], 0)
        self.assertIn("planned_transactions", data)

    def test_missing_config_dir_in_dry_run_exits_1(self) -> None:
        """Missing --config-dir in dry-run mode exits with code 1."""
        wasm_tmp = Path("/tmp/test.wasm")
        wasm_tmp.touch()

        result = self._run_script(
            ["--wasm", str(wasm_tmp),
             "--issuer-identity", "test-issuer",
             "--buyer-identity", "test-buyer",
             "--buyer-address", "test-buyer-address",
             "--supplier-identity", "test-supplier",
             "--supplier-address", "test-supplier-address",
             "--sac-id", "test-sac-id",
             "--dry-run"]
        )
        # The script's dry_run function returns 1 when --config-dir is missing
        self.assertEqual(result.returncode, 1)

    def test_missing_wasm_in_dry_run_exits_1(self) -> None:
        """Missing --wasm in dry-run mode exits with code 1."""
        config_dir = Path(tempfile.mkdtemp())

        result = self._run_script(
            ["--config-dir", str(config_dir),
             "--issuer-identity", "test-issuer",
             "--buyer-identity", "test-buyer",
             "--buyer-address", "test-buyer-address",
             "--supplier-identity", "test-supplier",
             "--supplier-address", "test-supplier-address",
             "--sac-id", "test-sac-id",
             "--dry-run"]
        )
        # The script's dry_run function returns 1 when --wasm is missing/file is absent
        self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
