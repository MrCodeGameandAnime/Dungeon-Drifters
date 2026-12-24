import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from presentation_frames import CATALOG_MODULE_SOURCE, verify_frames, verify_native_source, verify_sources


class CaptureProvenanceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "Git is required for source binding")
    def test_source_binding_rejects_changed_and_untracked_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            git("init")
            (root / "runtime.cpp").write_text("original", encoding="utf-8")
            git("add", "runtime.cpp")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "baseline")
            sha = git("rev-parse", "HEAD")
            self.assertEqual(verify_native_source(sha, root), git("rev-parse", "HEAD^{tree}"))
            (root / "runtime.cpp").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "differs"):
                verify_native_source(sha, root)
            (root / "runtime.cpp").write_text("original", encoding="utf-8")
            (root / "extra.cpp").write_text("untracked", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "differs"):
                verify_native_source(sha, root)

    def test_rejects_mixed_sources_artwork_and_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, site, build = root / "data", root / "site", root / "build"
            for path in (data / "art", data / "presentation-proof", site / "woodland",
                         site / "assets/woodland", build):
                path.mkdir(parents=True)
            def write(path, value):
                path.write_text(value, encoding="utf-8")
            def sha(value):
                return hashlib.sha256(value.encode()).hexdigest()
            hashes = {}
            resolved = {"clips": {"hero": {"path": "hero.png"}}}
            for key, name in (("scene", "scene.mjs"), ("projection", "projection.mjs"), ("catalog", "catalog.json")):
                value = json.dumps(resolved) if key == "catalog" else key
                write(site / "woodland" / name, value)
                hashes[key] = sha(value)
            bundle = {key + "_sha256": value for key, value in hashes.items()}
            bundle["resolved_catalog_sha256"] = sha(json.dumps(resolved, sort_keys=True, separators=(",", ":")) + "\n")
            module = CATALOG_MODULE_SOURCE.read_bytes()
            (site / "woodland/catalog.mjs").write_bytes(module)
            browser_manifest = {"hashes": hashes, "catalog_module_sha256": hashlib.sha256(module).hexdigest()}
            metadata = {key: {} for key in ("formations", "boss_formation", "actors", "actions", "scenes")}
            bundle.update(metadata, footprints={})
            bundle["clips"] = {"hero": {"sha256": sha("art"), "cell": [1, 1], "pivot": [0, 0], "columns": 1, "ends": [80]}}
            catalog = dict(metadata, catalog_sha256=hashes["catalog"], projection_sha256=hashes["projection"],
                           movementFootprints={}, clips={"hero": {"path": "hero.png", "cell": [1, 1],
                           "pivot": [0, 0], "columns": 1, "times": [80]}})
            write(data / "presentation-proof/bundle.json", json.dumps(bundle))
            write(data / "art/catalog.json", json.dumps(catalog))
            write(data / "art/hero.png", "art")
            write(site / "assets/woodland/hero.png", "art")
            manifest = {p.relative_to(data).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in data.rglob("*") if p.is_file()}
            write(data / "game-manifest.json", json.dumps(manifest))
            cache = build / "CMakeCache.txt"
            write(cache, "CMAKE_BUILD_TYPE:STRING=Release\nDD_PRESENTATION_PROOF:BOOL=OFF\n"
                         "DD_RESOURCE_EXPERIMENT:BOOL=OFF\nDD_AUTHORED_PRESENTATION:BOOL=ON\n")
            exe, product = build / "benchmark.exe", build / "game.exe"
            verify_sources(data, site, browser_manifest, cache, exe, product)
            with self.assertRaisesRegex(ValueError, "source identity"):
                verify_sources(data, site, dict(browser_manifest, hashes=dict(hashes, projection="wrong")), cache, exe, product)
            with self.assertRaisesRegex(ValueError, "build directory"):
                verify_sources(data, site, browser_manifest, cache, exe, root / "game.exe")
            write(site / "woodland/catalog.mjs", "stale")
            with self.assertRaisesRegex(ValueError, "catalog module identity"):
                verify_sources(data, site, dict(browser_manifest, catalog_module_sha256=sha("stale")), cache, exe, product)
            (site / "woodland/catalog.mjs").write_bytes(module)
            write(site / "assets/woodland/hero.png", "stale")
            with self.assertRaisesRegex(ValueError, "browser artwork identity"):
                verify_sources(data, site, browser_manifest, cache, exe, product)
            write(site / "assets/woodland/hero.png", "art")
            write(data / "art/hero.png", "wrong")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verify_sources(data, site, browser_manifest, cache, exe, product)
            manifest["art/hero.png"] = sha("wrong")
            write(data / "game-manifest.json", json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "artwork identity"):
                verify_sources(data, site, browser_manifest, cache, exe, product)

    def test_browser_frames_are_bound_to_the_capture_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frame = root / "case-0.png"
            frame.write_bytes(b"frame")
            manifest = {"captures": [{"name": "case", "frameTimes": [0]}],
                        "frames_sha256": {frame.name: hashlib.sha256(b"frame").hexdigest()}}
            verify_frames(manifest, root)
            frame.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "frame identity"):
                verify_frames(manifest, root)


if __name__ == "__main__":
    unittest.main()
