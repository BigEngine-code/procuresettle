#!/usr/bin/env python3

import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "start-quickstart.sh"


class StartQuickstartHelpTests(unittest.TestCase):
    def run_help(self, flag: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(SCRIPT), flag],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_help_long_flag_prints_usage(self) -> None:
        result = self.run_help("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage:", result.stdout)
        self.assertIn("--stop", result.stdout)
        self.assertIn("--help", result.stdout)

    def test_help_short_flag_prints_usage(self) -> None:
        result = self.run_help("-h")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage:", result.stdout)
        self.assertIn("--stop", result.stdout)


if __name__ == "__main__":
    unittest.main()
