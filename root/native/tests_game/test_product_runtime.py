"""Exercise native startup rejection with DD_NATIVE_PRODUCT_TEST_EXE set."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get("DD_NATIVE_PRODUCT_TEST_EXE"), "authored native executable not supplied")
class ProductRuntimeTests(unittest.TestCase):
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
