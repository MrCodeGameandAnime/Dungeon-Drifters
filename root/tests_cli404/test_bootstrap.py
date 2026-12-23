"""Exercise the launchers from an isolated, dependency-free CLI source export."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class BootstrapTests(unittest.TestCase):
    def test_source_export_bootstrap_and_dry_run(self):
        repo = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temporary:
            export = Path(temporary)
            for launcher in ("404", "404.cmd"):
                shutil.copy2(repo / launcher, export / launcher)
            shutil.copytree(repo / "root/tools/cli404", export / "root/tools/cli404",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

            env = os.environ.copy()
            for key in ("PYTHONPATH", "PYTHONHOME", "DD404_CALLER_DIR"):
                env.pop(key, None)
            env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
            env["PYTHONDONTWRITEBYTECODE"] = "1"

            def run(argv, cwd):
                return subprocess.run(argv, cwd=cwd, env=env, capture_output=True,
                                      text=True, timeout=30, check=False)

            help_result = run([sys.executable, "-B", "-S", "-m", "tools.cli404",
                               "build", "--help"], export / "root")
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
            self.assertIn("404 build", help_result.stdout)

            launcher = ([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "404.cmd"]
                        if os.name == "nt" else ["/bin/sh", str(export / "404")])
            plan = run([*launcher, "build", "all", "--m", "--dry-run"], export)
            self.assertEqual(plan.returncode, 0, plan.stderr)
            self.assertIn("Resolved targets: Windows, macOS, Linux, Web", plan.stdout)
            self.assertIn("No operations executed.", plan.stdout)

            invalid = run([*launcher, "build", "-w", "--w"], export)
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertFalse((export / ".404").exists())


if __name__ == "__main__":
    unittest.main()
