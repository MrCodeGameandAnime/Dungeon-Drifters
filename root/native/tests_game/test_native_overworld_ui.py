"""Opt-in SDL host witnesses against a built smoke executable and staged data."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


EXE = os.environ.get("DD_NATIVE_UI_SMOKE_EXE")
DATA = os.environ.get("DD_NATIVE_UI_SMOKE_DATA")


@unittest.skipUnless(EXE and DATA, "set native UI smoke executable and data paths")
class NativeOverworldUiTests(unittest.TestCase):
    def run_smoke(self, root, *args, timeout=180):
        profile = root / "profile"
        profile.mkdir()
        env = os.environ.copy()
        env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        result = subprocess.run(
            [str(Path(EXE).resolve()), "--data", str(Path(DATA).resolve()),
             "--profile-dir", str(profile), *map(str, args)],
            env=env, capture_output=True, text=True, timeout=timeout, check=False,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output[-12000:])
        return output

    def test_startup(self):
        with tempfile.TemporaryDirectory(prefix="dd-ui-") as temp:
            output = self.run_smoke(Path(temp), "--ui-startup-proof")
            self.assertIn("DD_UI_STARTUP|PASS|", output)

    def test_existing_surface_proof(self):
        with tempfile.TemporaryDirectory(prefix="dd-ui-") as temp:
            root = Path(temp)
            output = self.run_smoke(root, "--ui-proof", root / "evidence")
            self.assertIn("DD_UI_PROOF|PASS|", output)
            self.assertTrue((root / "evidence" / "native-ui-trace.json").is_file())

    def test_overworld_navigation(self):
        with tempfile.TemporaryDirectory(prefix="dd-ui-") as temp:
            output = self.run_smoke(Path(temp), "--ui-overworld-proof")
            self.assertIn("DD_UI_OVERWORLD|PASS|main|actions=4|inspections=1|", output)

    @unittest.skipUnless(os.environ.get("DD_NATIVE_UI_JOURNEY"), "set to run the full journey")
    def test_journey_hub_and_rest(self):
        with tempfile.TemporaryDirectory(prefix="dd-ui-") as temp:
            output = self.run_smoke(Path(temp), "--journey", "branoc", timeout=1200)
            self.assertIn("DD_UI_OVERWORLD|PASS|hub|", output)
            self.assertIn("DD_UI_OVERWORLD|PASS|rest|", output)
            self.assertIn("DD_NATIVE|JOURNEY|branoc|HUB|", output)


if __name__ == "__main__":
    unittest.main()
