#!/usr/bin/env python3

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LintScriptTests(unittest.TestCase):
    def run_with_shims(self, script: str, shims: dict[str, str]) -> tuple[
        subprocess.CompletedProcess[str], str
    ]:
        with tempfile.TemporaryDirectory() as directory:
            bindir = Path(directory)
            for name, body in shims.items():
                shim = bindir / name
                shim.write_text(body, encoding="utf-8")
                shim.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{bindir}:{env.get('PATH', '')}"
            env["ARGS_FILE"] = str(bindir / "args")
            result = subprocess.run(
                ["/usr/bin/env", "bash", str(ROOT / "scripts" / script)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            args = (bindir / "args").read_text(encoding="utf-8") if (bindir / "args").exists() else ""
            return result, args

    def test_lint_sh_arguments_and_failure_propagation(self) -> None:
        result, args = self.run_with_shims(
            "lint.sh",
            {
                "cargo": "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"$ARGS_FILE\"\nexit 7\n",
            },
        )
        self.assertEqual(result.returncode, 7)
        self.assertEqual(
            args,
            "clippy --workspace --all-targets --locked -- -D warnings\n",
        )

    def test_lint_python_arguments(self) -> None:
        ruff = """#!/usr/bin/python3
import os
import sys
with open(os.environ["ARGS_FILE"], "a", encoding="utf-8") as handle:
    handle.write(" ".join(sys.argv[1:]) + "\\n")
"""
        result, args = self.run_with_shims(
            "lint-python.sh",
            {"ruff": ruff},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            args,
            "check scripts/ tests/\nformat --check scripts/ tests/\n",
        )


if __name__ == "__main__":
    unittest.main()
