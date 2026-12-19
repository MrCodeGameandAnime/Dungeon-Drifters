import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import r2_host

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import package_presentation_assets as package


class PackageTests(unittest.TestCase):
    def fixture(self, root):
        compiled, bundle = root / "compiled", root / "bundle"
        compiled.mkdir()
        bundle.mkdir()
        pixels = b"test pixels"
        digest = hashlib.sha256(pixels).hexdigest()
        (compiled / "image.png").write_bytes(pixels)
        logical = {"sha256": "a" * 64, "cell": [4, 4], "pivot": [2, 3], "ends": [20]}
        for name, value in (("bundle.json", {"schema": 1, "clips": {"idle": logical}}),
                            ("assets.browser.json", {"idle": {"sha256": "a" * 64}})):
            (bundle / name).write_text(json.dumps(value), encoding="utf-8")
        manifest = {"schema": 1, "profile": "atlas", "clips": {"idle": {
            "source_sha256": "a" * 64, "logical_cell": [4, 4], "pivot": [2, 3], "artifact": digest,
            "frames": [{"rect": [0, 0, 2, 2], "offset": [1, 1]}]}}, "artifacts": {digest: {
                "path": "image.png", "format": "png", "bytes": len(pixels), "size": [2, 2]}}}
        (compiled / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return compiled, bundle, manifest, digest

    def test_projection_preserves_logical_identity_and_rejects_corruption(self):
        with TemporaryDirectory() as directory:
            compiled, bundle, manifest, digest = self.fixture(Path(directory))
            projected, files = package.project(compiled, bundle)
            self.assertEqual(projected["clips"]["idle"]["frames"], [{"rect": [0, 0, 2, 2], "offset": [1, 1]}])
            self.assertEqual(set(files), {"images/" + digest + ".png"})
            (compiled / "image.png").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Invalid artifact"):
                package.project(compiled, bundle)

    def test_invalid_bounds_and_source_are_rejected(self):
        with TemporaryDirectory() as directory:
            compiled, bundle, manifest, _ = self.fixture(Path(directory))
            manifest["clips"]["idle"]["frames"][0]["offset"] = [3, 1]
            (compiled / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid frame"):
                package.project(compiled, bundle)
            manifest["clips"]["idle"]["source_sha256"] = "b" * 64
            (compiled / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Source identity"):
                package.project(compiled, bundle)

    def test_paired_evaluation_keeps_interaction_separate(self):
        rows = [{"control": {"scene_ms": 100, "interaction_ms": 200},
                 "candidate": {"scene_ms": 90, "interaction_ms": 240}} for _ in range(20)]
        with patch("r2_host.paired_ratio", side_effect=lambda a, b: {"ratio": b[0] / a[0]}):
            result = r2_host.evaluate(rows)
        self.assertEqual(result["scene_ms"]["ratio"], 0.9)
        self.assertEqual(result["interaction_ms"]["ratio"], 1.2)
