import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CheckFormattingTests(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parents[1]
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy2(
            self.repo_root / "scripts" / "check-formatting.sh",
            scripts / "check-formatting.sh",
        )
        subprocess.run(
            [self.git, "init", "--quiet"],
            cwd=self.root,
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        self.temp.cleanup()

    @property
    def git(self):
        git = shutil.which("git")
        self.assertIsNotNone(git, "git is required to run formatting tests")
        return git

    @property
    def bash(self):
        bash = shutil.which("bash")
        if sys.platform == "win32":
            git_bash = Path(os.environ.get("ProgramFiles", "")) / "Git" / "bin" / "bash.exe"
            if git_bash.is_file():
                bash = str(git_bash)
        self.assertIsNotNone(bash, "bash is required to run check-formatting.sh")
        return bash

    def track_files(self, files):
        for relative_path, content in files.items():
            path = self.root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        subprocess.run(
            [self.git, "add", "--", "."],
            cwd=self.root,
            check=True,
            capture_output=True,
        )

    def run_check_formatting(self):
        return subprocess.run(
            [self.bash, "scripts/check-formatting.sh"],
            cwd=self.root,
            capture_output=True,
            text=True,
        )

    def test_clean_tracked_text_files_pass(self):
        self.track_files(
            {
                "clean.rs": "fn main() {}\n",
                "clean.md": "# Clean\n",
                "clean.toml": "[package]\nname = \"clean\"\n",
                "clean.py": "print('clean')\n",
                "clean.yml": "clean: true\n",
                "clean.sh": "#!/usr/bin/env bash\necho clean\n",
            }
        )

        result = self.run_check_formatting()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Formatting check passed", result.stdout)

    def test_trailing_spaces_or_tabs_report_file_and_line(self):
        self.track_files(
            {
                "trailing.py": "first = 1\nsecond = 2  \n",
                "tabs.sh": "echo one\necho two\t\n",
            }
        )

        result = self.run_check_formatting()

        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn("trailing.py:2: trailing whitespace found", output)
        self.assertIn("tabs.sh:2: trailing whitespace found", output)

    def test_missing_trailing_eof_newline_reports_file(self):
        self.track_files({"missing.md": "# Missing newline"})

        result = self.run_check_formatting()

        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn("missing.md:", output)
        self.assertIn("missing final newline at end of file", output)


if __name__ == "__main__":
    unittest.main()
