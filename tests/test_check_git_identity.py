import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CheckGitIdentityTests(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parents[1]
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy2(
            self.repo_root / "scripts" / "check-git-identity.sh",
            scripts / "check-git-identity.sh",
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
        self.assertIsNotNone(git, "git is required to run identity tests")
        return git

    @property
    def bash(self):
        bash = shutil.which("bash")
        if sys.platform == "win32":
            git_bash = Path(os.environ.get("ProgramFiles", "")) / "Git" / "bin" / "bash.exe"
            if git_bash.is_file():
                bash = str(git_bash)
        self.assertIsNotNone(bash, "bash is required to run check-git-identity.sh")
        return bash

    @property
    def env(self):
        env = os.environ.copy()
        env["GIT_CONFIG_GLOBAL"] = "/dev/null"
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        return env

    def git_config(self, *args):
        return subprocess.run(
            [self.git, "config", "--local", *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def run_check_identity(self):
        return subprocess.run(
            [self.bash, "scripts/check-git-identity.sh"],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def test_missing_name_exits_one(self):
        self.git_config("user.email", "A-one-tech@users.noreply.github.com")

        result = self.run_check_identity()

        self.assertEqual(result.returncode, 1)
        self.assertIn("git config user.name", result.stdout)

    def test_missing_email_exits_one(self):
        self.git_config("user.name", "A-one-tech")

        result = self.run_check_identity()

        self.assertEqual(result.returncode, 1)
        self.assertIn("git config user.email", result.stdout)

    def test_invalid_email_format_exits_one(self):
        self.git_config("user.name", "A-one-tech")
        self.git_config("user.email", "not-an-email")

        result = self.run_check_identity()

        self.assertEqual(result.returncode, 1)
        self.assertIn("not in a valid email format", result.stdout)

    def test_domain_mismatch_exits_one(self):
        self.git_config("user.name", "A-one-tech")
        self.git_config("user.email", "A-one-tech@example.com")

        result = self.run_check_identity()

        self.assertEqual(result.returncode, 1)
        self.assertIn("does not belong to the expected 'github.com' domain", result.stdout)

    def test_matching_name_and_domain_exit_zero(self):
        self.git_config("user.name", "A-one-tech")
        self.git_config("user.email", "A-one-tech@users.noreply.github.com")

        result = self.run_check_identity()

        self.assertEqual(result.returncode, 0)
        self.assertIn("Git identity OK", result.stdout)

    def test_different_name_warns_and_exits_zero(self):
        self.git_config("user.name", "Another Name")
        self.git_config("user.email", "A-one-tech@users.noreply.github.com")

        result = self.run_check_identity()

        self.assertEqual(result.returncode, 0)
        self.assertIn("Warning:", result.stdout)
        self.assertIn("differs from the expected profile name", result.stdout)


if __name__ == "__main__":
    unittest.main()
