"""Validate paired report inputs without requiring a GPU or browser."""

import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from p6_cold import needs_extension, windows
from p6 import sha, verify_workload
from p6_report import ARMS, normalize, summarize


def samples(browser):
    result = {}
    for kind, arms in ARMS.items():
        result[kind] = []
        for i in range(20):
            row = {"order": list(arms if i % 2 == 0 else reversed(arms))}
            for arm in arms:
                row[arm] = ({"ready_ms": 100, "first_pose_ms": 20} if browser else
                            {"scene_ms": 100, "interaction_ms": 120, "texture_bytes": 50})
            result[kind].append(row)
    return result


class ReportTests(unittest.TestCase):
    def test_workload_rejects_missing_or_substituted_assets(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            run, baseline = base / "run", base / "baseline"
            for root in (run, baseline):
                (root / "site/woodland").mkdir(parents=True)
                (root / "site/woodland/catalog.json").write_text("{}", encoding="utf-8")
                (root / "site/assets/woodland").mkdir(parents=True)
                (root / "site/assets/woodland/hero.png").write_bytes(b"image")
                (root / "data").mkdir()
                (root / "data/game").write_bytes(b"game")
            assets = {"data/game": sha(baseline / "data/game"),
                      "site/assets/woodland/hero.png": sha(baseline / "site/assets/woodland/hero.png")}
            (baseline / "p6-assets.json").write_text(json.dumps(assets), encoding="utf-8")
            verify_workload(run, baseline)
            (run / "site/assets/woodland/hero.png").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "workload differs"):
                verify_workload(run, baseline)
            (run / "site/assets/woodland/hero.png").unlink()
            with self.assertRaisesRegex(ValueError, "workload differs"):
                verify_workload(run, baseline)

    def test_cold_extension_only_for_crossing_interval(self):
        data = normalize(samples(False))
        for low, high, expected in ((1.02, 1.08, False), (1.05, 1.15, True), (1.12, 1.20, False)):
            with self.subTest(low=low, high=high), patch("p6_cold.paired_ratio", return_value={"low": low, "high": high}):
                self.assertEqual(needs_extension(data), expected)

    def test_windows_collection_keeps_balanced_controls_and_start_index(self):
        def fake(args, output, name):
            mode = args[args.index("--mode") + 1]
            return '{"mode":"%s","first_scene_ms":100,"first_action_ms":20,"texture_bytes":50}' % mode

        with TemporaryDirectory() as folder, patch("p6_cold.execute", side_effect=fake) as execute:
            root = Path(folder)
            data = normalize(windows(root / "run", root / "baseline", root / "logs", start=20, visible=True))
            self.assertEqual(execute.call_count, 120)
            self.assertEqual(data["historical"][1]["order"], ["proof", "legacy"])
            self.assertEqual(execute.call_args.args[2], "drift-39-frozen-legacy")
            self.assertIn("--visible", execute.call_args.args[0])

    def test_browser_and_windows_are_comparable(self):
        web = normalize(samples(True), browser=True)
        native = normalize(samples(False))
        for kind in ARMS:
            for i in range(20):
                for arm in ARMS[kind]:
                    self.assertEqual(web[kind][i][arm]["interaction_ms"], native[kind][i][arm]["interaction_ms"])
        result = summarize(web)
        self.assertEqual(result["historical"]["scene_ms"]["paired"]["ratio"], 1)
        self.assertEqual(result["historical"]["scene_ms"]["paired"]["pairs"], 20)

    def test_fresh_process_launch_metrics_are_preserved(self):
        raw = samples(True)
        for rows in raw.values():
            for row in rows:
                for arm in row["order"]:
                    row[arm].update(launch_to_scene_ms=300, launch_to_interaction_ms=320)
        data = normalize(raw, browser=True)
        self.assertEqual(data["historical"][0]["proof"]["launch_scene_ms"], 300)
        self.assertEqual(data["historical"][0]["proof"]["launch_interaction_ms"], 320)
        with patch("p6_cold.paired_ratio", return_value={"low": 1.05, "high": 1.15}) as ratio:
            self.assertTrue(needs_extension(data, launch=True))
            self.assertTrue(ratio.called)

    def test_rejects_missing_swapped_and_short_controls(self):
        for defect in ("missing", "swapped", "short"):
            with self.subTest(defect=defect):
                raw = samples(True)
                if defect == "missing":
                    del raw["drift"]
                elif defect == "swapped":
                    raw["historical"][0]["order"].reverse()
                else:
                    raw["identical"].pop()
                with self.assertRaises(ValueError):
                    normalize(raw, browser=True)


if __name__ == "__main__":
    unittest.main()
