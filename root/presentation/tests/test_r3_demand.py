from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from compile_presentation_demand import build_demand, digest


def fixture():
    logical = {"sha256": "a" * 64, "cell": [8, 8], "pivot": [4, 7], "ends": [10, 20]}
    frame = {"rect": [1, 1, 4, 5], "offset": [2, 1]}
    bundle = {"schema": 1, "clips": {"walk": logical},
              "scenes": {"road": {"before": [{"clip": "walk", "offset": 3}], "after": []}},
              "actors": {"hero": {"label": "Hero", "idle": "walk"}},
              "actions": {"strike": {"clip": "walk", "layers": [
                  {"clip": "walk", "offset": 5, "place": "target"},
                  {"clip": "walk", "offset": 30, "place": "actor"}]}}}
    compiled = {"schema": 1, "bundle_sha256": "b" * 64, "clips": {"walk": {
        "source_sha256": "a" * 64, "pivot": [4, 7], "artifact": "c" * 64, "frames": [frame, frame]}},
        "artifacts": {"c" * 64: {"path": "images/page.png", "size": [16, 16], "bytes": 42}}}
    return bundle, compiled


class DemandTests(unittest.TestCase):
    def test_deterministic_conservative_metadata(self):
        bundle, compiled = fixture()
        value = build_demand(bundle, compiled)
        self.assertEqual(value, build_demand(deepcopy(bundle), deepcopy(compiled)))
        self.assertEqual(value["compiled_sha256"], digest(compiled))
        self.assertEqual(value["pages"]["c" * 64]["rgba_bytes"], 1024)
        self.assertEqual(value["pages"]["c" * 64]["sha256"], "c" * 64)
        layer = next(u for u in value["uses"] if u["scope"] == "action-layer")
        self.assertEqual((layer["start_ms"], layer["end_ms"]), (5, 25))
        self.assertEqual(layer["placement"], "target")
        self.assertEqual(len([u for u in value["uses"] if u["scope"] == "action-layer"]), 2)
        scene = next(u for u in value["uses"] if u["scope"] == "scene")
        self.assertEqual((scene["start_ms"], scene["end_ms"], scene["phase_ms"]), (0, None, 3))

    def test_stale_missing_and_invalid_frames_fail_closed(self):
        for change in ("schema", "source", "missing", "bounds", "role", "placement"):
            with self.subTest(change=change):
                bundle, compiled = fixture()
                if change == "schema": compiled["schema"] = 2
                if change == "source": compiled["clips"]["walk"]["source_sha256"] = "d" * 64
                if change == "missing": compiled["artifacts"].clear()
                if change == "bounds": compiled["clips"]["walk"]["frames"][0]["rect"] = [15, 1, 4, 5]
                if change == "role": bundle["actors"]["hero"]["idle"] = "missing"
                if change == "placement": bundle["actions"]["strike"]["layers"][0]["place"] = "other"
                with self.assertRaises(ValueError): build_demand(bundle, compiled)
