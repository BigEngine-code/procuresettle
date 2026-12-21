#!/usr/bin/env python3
"""Offline tests for the event-output parser script."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "parse-events.sh"


class ParseEventsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.temp = Path(self._temp.name)
        self.bin_dir = self.temp / "bin"
        self.bin_dir.mkdir()
        cargo = self.bin_dir / "cargo"
        cargo.write_text(
            "#!/usr/bin/env bash\n"
            'printf \'%s\\n\' "$FAKE_CARGO_OUTPUT"\n'
            'exit "$FAKE_CARGO_STATUS"\n',
            encoding="utf-8",
        )
        cargo.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{self.bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
            "FAKE_CARGO_OUTPUT": "",
            "FAKE_CARGO_STATUS": "0",
        }

    def run_script(self, *, output: str = "", status: int = 0) -> subprocess.CompletedProcess[str]:
        env = {
            **self.env,
            "FAKE_CARGO_OUTPUT": output,
            "FAKE_CARGO_STATUS": str(status),
        }
        return subprocess.run(
            ["bash", str(SCRIPT)],
            cwd=self.temp,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    def test_matching_event_lines_are_printed_on_success(self) -> None:
        event_lines = "Event: ReceiptSettled\ncontract event: PoClosed"
        result = self.run_script(
            output=f"running 2 tests\n{event_lines}\ntest result: ok"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        for line in event_lines.splitlines():
            self.assertIn(line, result.stdout)
        self.assertNotIn("running 2 tests", result.stdout)
        self.assertNotIn("test result: ok", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_no_matching_lines_prints_fallback_message(self) -> None:
        result = self.run_script(output="running 1 test\ntest result: ok")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No event-related console output was found.", result.stdout)

    def test_cargo_failure_propagates_status_and_full_output_to_stderr(self) -> None:
        full_output = "running 1 test\nerror: test failed\nbacktrace line"
        result = self.run_script(output=full_output, status=23)

        self.assertEqual(result.returncode, 23)
        self.assertIn("Workspace tests failed. Full output follows:", result.stderr)
        self.assertIn(full_output, result.stderr)
        self.assertNotIn("error: test failed", result.stdout)


if __name__ == "__main__":
    unittest.main()
