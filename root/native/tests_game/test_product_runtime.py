"""Exercise native startup rejection with DD_NATIVE_PRODUCT_TEST_EXE set."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipUnless(os.environ.get("DD_NATIVE_PRODUCT_TEST_EXE"), "authored native executable not supplied")
class ProductRuntimeTests(unittest.TestCase):
    def test_profile_directory_is_exclusive_until_the_game_exits(self):
        exe = Path(os.environ["DD_NATIVE_PRODUCT_TEST_EXE"]).resolve()
        data = Path(os.environ.get("DD_NATIVE_PRODUCT_TEST_DATA", exe.parent / "game-data")).resolve()
        if not (data / "native-product.json").is_file():
            self.skipTest("matching authored game data not supplied")
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            profile, other = root / "profile", root / "other"
            profile.mkdir()
            other.mkdir()
            save = profile / "profile.json"
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
            try:
                from app.game.new_game import create_new_game
                from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
                from app.persistence.save_document import build_save_document

                encoded = serialize_profile_envelope(build_profile_envelope(
                    build_save_document(create_new_game("branoc"))))
            finally:
                sys.path.pop(0)
            save.write_bytes(encoded)
            log = root / "first.log"
            base = [str(exe), "--data", str(data)]
            with log.open("wb") as output:
                first = subprocess.Popen([*base, "--profile-dir", str(profile)], env=env,
                                         stdout=output, stderr=subprocess.STDOUT)
                try:
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline and first.poll() is None:
                        if b"DD_NATIVE|PRESENTATION|authored|resource=off" in log.read_bytes():
                            break
                        time.sleep(.05)
                    else:
                        self.fail("first game did not reach authored presentation: " + log.read_text(errors="replace"))
                    blocked = subprocess.run([*base, "--profile-dir", str(profile), "--capture", str(root / "blocked.png")],
                                             env=env, capture_output=True, timeout=30)
                    self.assertNotEqual(blocked.returncode, 0)
                    self.assertIn(b"DD_NATIVE|PROFILE|UNAVAILABLE", blocked.stdout + blocked.stderr)
                    self.assertFalse((root / "blocked.png").exists())
                    self.assertEqual(save.read_bytes(), encoded)
                    independent = subprocess.run([*base, "--profile-dir", str(other), "--capture", str(root / "other.png")],
                                                 env=env, capture_output=True, timeout=30)
                    self.assertEqual(independent.returncode, 0, independent.stdout + independent.stderr)
                    self.assertTrue((root / "other.png").is_file())
                finally:
                    first.terminate()
                    try:
                        first.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        first.kill()
                        first.wait()
            reopened = subprocess.run([*base, "--profile-dir", str(profile), "--capture", str(root / "reopened.png")],
                                      env=env, capture_output=True, timeout=30)
            self.assertEqual(reopened.returncode, 0, reopened.stdout + reopened.stderr)
            self.assertTrue((root / "reopened.png").is_file())
            self.assertEqual(save.read_bytes(), encoded)
            save.write_bytes(b"{")
            invalid = subprocess.run([*base, "--profile-dir", str(profile), "--capture", str(root / "invalid.png")],
                                     env=env, capture_output=True, timeout=30)
            self.assertEqual(invalid.returncode, 0, invalid.stdout + invalid.stderr)
            self.assertEqual(save.read_bytes(), b"{")

    def test_missing_and_mismatched_product_resources_are_rejected(self):
        exe = Path(os.environ["DD_NATIVE_PRODUCT_TEST_EXE"]).resolve()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / "data"
            profile = root / "profile"
            profile.mkdir()
            resources = {
                "catalog_sha256": data / "art/catalog.json",
                "bundle_sha256": data / "presentation-proof/bundle.json",
                "native_assets_sha256": data / "presentation-proof/assets.native.json",
            }
            for key, path in resources.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(key.encode())
            identity = {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in resources.items()}
            identity.update(schema=1, presentation="authored", resource_experiment=False)
            marker = data / "native-product.json"
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
            for failure in ("missing-marker", "schema", *resources):
                with self.subTest(failure=failure):
                    if marker.exists():
                        marker.unlink()
                    if failure != "missing-marker":
                        damaged = dict(identity)
                        damaged[failure] = 0 if failure == "schema" else "0" * 64
                        marker.write_text(json.dumps(damaged), encoding="utf-8")
                    result = subprocess.run([str(exe), "--data", str(data), "--profile-dir", str(profile)],
                                            env=env, capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("DD_NATIVE|PRESENTATION|FAILED|incompatible product data", result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
