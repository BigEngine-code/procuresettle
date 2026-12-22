import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CheckSizeTests(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parents[1]
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "scripts").mkdir()
        shutil.copy2(
            self.repo_root / "scripts" / "check-size.sh",
            self.root / "scripts" / "check-size.sh",
        )

    def tearDown(self):
        self.temp.cleanup()

    def run_check_size(self):
        bash = shutil.which("bash")
        if sys.platform == "win32":
            git_bash = Path(os.environ.get("ProgramFiles", "")) / "Git" / "bin" / "bash.exe"
            if git_bash.is_file():
                bash = str(git_bash)
        self.assertIsNotNone(bash, "bash is required to run check-size.sh")
        return subprocess.run(
            [bash, "scripts/check-size.sh"],
            cwd=self.root,
            capture_output=True,
            text=True,
        )

    def test_missing_wasm_exits_one_with_error(self):
        result = self.run_check_size()

        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn("Compiled WASM file not found", output)
        self.assertIn(
            "target/wasm32v1-none/release/procuresettle.wasm",
            output,
        )

    def test_wasm_at_threshold_prints_success_and_exits_zero(self):
        wasm = self.root / "target" / "wasm32v1-none" / "release" / "procuresettle.wasm"
        wasm.parent.mkdir(parents=True)
        wasm.write_bytes(b"x" * 45000)

        result = self.run_check_size()

        self.assertEqual(result.returncode, 0)
        self.assertIn("SUCCESS", result.stdout)

    def test_wasm_over_threshold_prints_warning_and_exits_zero(self):
        wasm = self.root / "target" / "wasm32v1-none" / "release" / "procuresettle.wasm"
        wasm.parent.mkdir(parents=True)
        wasm.write_bytes(b"x" * 45001)

        result = self.run_check_size()

        self.assertEqual(result.returncode, 0)
        self.assertIn("WARNING", result.stdout)


if __name__ == "__main__":
    unittest.main()
