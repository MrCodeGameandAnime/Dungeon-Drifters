import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

if Image is not None:
    import r2
    sys.path.insert(0, str(r2.ROOT / "tools"))
    import compile_presentation_assets as compiler


@unittest.skipUnless(Image is not None, "R2 build-time Pillow dependency is not installed")
class AssetInventoryTests(unittest.TestCase):
    def test_grid_bounds_and_references(self):
        with TemporaryDirectory() as directory:
            art = Path(directory)
            image = Image.new("RGBA", (8, 4))
            image.putpixel((1, 2), (255, 0, 0, 255))
            image.putpixel((6, 1), (0, 255, 0, 128))
            image.save(art / "sheet.png")
            catalog = {
                "clips": {"walk": {"path": "sheet.png", "cell": [4, 4], "pivot": [2, 3],
                                   "columns": 2, "times": [10, 20]}},
                "scenes": {"test": ["walk", "walk"]},
            }
            (art / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            record = r2.scan(art)["walk"]
            self.assertEqual(record["rgba_bytes"], 128)
            self.assertEqual(record["static_references"], 2)
            self.assertEqual(record["frames"][0]["alpha_bounds"], (1, 2, 2, 3))
            self.assertEqual(record["frames"][1]["rgba_bounds"], (2, 1, 3, 2))
            catalog["clips"]["walk"]["times"].append(10)
            (art / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Frame outside source"):
                r2.scan(art)

    def test_rejects_path_escape(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Invalid asset path"):
                r2.safe_asset(Path(directory), "../outside.png")

    def test_native_probe_requires_all_spans(self):
        with TemporaryDirectory() as directory:
            keys = Path(directory) / "keys.json"
            keys.write_text('["walk"]', encoding="utf-8")
            incomplete = {"device": "test", "trace": [
                {"name": "read", "resource": "walk", "start_ms": 0, "end_ms": 1, "bytes": 4}
            ]}
            with patch("r2.subprocess.run") as run:
                run.return_value.stdout = json.dumps(incomplete)
                with self.assertRaisesRegex(ValueError, "Missing native spans"):
                    r2.run_probe(Path("bench"), Path(directory), keys, 3)

    def test_packed_frames_reconstruct_and_compile_deterministically(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            art = root / "art"
            art.mkdir()
            image = Image.new("RGBA", (16, 8))
            image.putpixel((2, 3), (255, 0, 0, 255))
            image.putpixel((12, 5), (0, 255, 0, 128))
            image.save(art / "sheet.png")
            spec = {"path": "sheet.png", "cell": [8, 8], "pivot": [4, 6],
                    "columns": 2, "times": [10, 20]}
            (art / "catalog.json").write_text(json.dumps({"clips": {"walk": spec}}), encoding="utf-8")
            for profile in ("trim", "atlas", "raw", "reencode"):
                first, second = root / (profile + "-a"), root / (profile + "-b")
                compiler.compile_assets(art, ["walk"], profile, first)
                compiler.compile_assets(art, ["walk"], profile, second)
                self.assertEqual((first / "manifest.json").read_bytes(), (second / "manifest.json").read_bytes())
                manifest = r2.read(first / "manifest.json")
                self.assertEqual(len(manifest["clips"]["walk"]["frames"]), 2)
                _, entries = r2.artifact_entries(first, r2.scan(art))
                self.assertTrue(Path(entries[0]["path"]).is_file())

    def test_corrupt_artifact_is_rejected(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            image = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
            image.save(root / "sheet.png")
            spec = {"path": "sheet.png", "cell": [2, 2], "pivot": [1, 1], "columns": 1, "times": []}
            (root / "catalog.json").write_text(json.dumps({"clips": {"idle": spec}}), encoding="utf-8")
            compiler.compile_assets(root, ["idle"], "atlas", root / "compiled")
            source = r2.scan(root)
            _, entries = r2.artifact_entries(root / "compiled", source)
            Path(entries[0]["path"]).write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "Invalid candidate artifact"):
                r2.artifact_entries(root / "compiled", source)


if __name__ == "__main__":
    unittest.main()
