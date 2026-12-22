#!/usr/bin/env python3
"""Offline tests for the release WASM build wrapper."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build-release.sh"
BASH = shutil.which("bash")
SYSTEM_PATH = os.pathsep.join(path for path in ("/usr/bin", "/bin") if Path(path).exists())


class BuildReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.root = Path(self._temp.name)
        self.scripts_dir = self.root / "scripts"
        self.scripts_dir.mkdir()
        self.script = self.scripts_dir / "build-release.sh"
        shutil.copy2(SCRIPT, self.script)
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        self.wasm = self.root / "target" / "wasm32v1-none" / "release" / "procuresettle.wasm"

    def install_stellar(self) -> None:
        stellar = self.bin_dir / "stellar"
        stellar.write_text(
            "#!/usr/bin/env bash\n"
            'if [[ "${FAKE_STELLAR_CREATE_ARTIFACT:-0}" == "1" ]]; then\n'
            '  mkdir -p target/wasm32v1-none/release\n'
            '  printf \'%s\' "${FAKE_WASM_CONTENT:-}" > target/wasm32v1-none/release/procuresettle.wasm\n'
            "fi\n"
            'exit "${FAKE_STELLAR_STATUS:-0}"\n',
            encoding="utf-8",
        )
        stellar.chmod(0o755)

    def run_script(
        self, *, status: int = 0, create_artifact: bool = False, content: str = "wasm"
    ) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "PATH": f"{self.bin_dir}{os.pathsep}{SYSTEM_PATH}",
            "FAKE_STELLAR_STATUS": str(status),
            "FAKE_STELLAR_CREATE_ARTIFACT": "1" if create_artifact else "0",
            "FAKE_WASM_CONTENT": content,
        }
        if BASH is None:
            self.fail("bash is required to run the release script")
        return subprocess.run(
            [BASH, str(self.script)],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    def test_missing_stellar_exits_one(self) -> None:
        result = self.run_script()

        self.assertEqual(result.returncode, 1)
        self.assertIn("Stellar CLI is not installed", result.stderr)

    def test_failing_stellar_build_exits_one(self) -> None:
        self.install_stellar()

        result = self.run_script(status=9)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Contract release build failed", result.stderr)

    def test_missing_or_empty_wasm_artifact_exits_one(self) -> None:
        self.install_stellar()
        missing_result = self.run_script()
        self.assertEqual(missing_result.returncode, 1)
        self.assertIn("Expected WASM artifact was not generated", missing_result.stdout)

        empty_result = self.run_script(create_artifact=True, content="")
        self.assertEqual(empty_result.returncode, 1)
        self.assertIn("Expected WASM artifact was not generated", empty_result.stdout)

    def test_successful_mock_build_prints_wasm_size(self) -> None:
        self.install_stellar()

        result = self.run_script(create_artifact=True, content="offline-wasm")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("WASM Size: 12 bytes", result.stdout)
        self.assertEqual(self.wasm.stat().st_size, 12)


if __name__ == "__main__":
    unittest.main()
