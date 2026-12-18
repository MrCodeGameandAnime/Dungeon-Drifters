"""Synthetic negative controls for the P6 evidence evaluator, not qualification data."""

import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from p6_evidence import CHECKS, MEMORY, WARM, decision, evaluate_host, read_physical


def synthetic():
    candidate, baseline = {"revision": "candidate"}, {"revision": "baseline"}
    arms = {"historical": ("legacy", "proof"), "identical": ("frozen-proof", "proof"),
            "drift": ("frozen-legacy", "legacy")}
    cold = {kind: [{"order": list(pair if i % 2 == 0 else reversed(pair)),
                    **{arm: {"scene_ms": 100, "interaction_ms": 150} for arm in pair}}
                   for i in range(20)] for kind, pair in arms.items()}
    arm = {**dict.fromkeys(WARM, .1), "seconds": 60, "actions": 20, "missed_fraction": 0,
           "load_gap_intervals": 0, "completion_excess_intervals": 0}
    warm = [{"order": ["legacy", "proof"] if i % 2 == 0 else ["proof", "legacy"],
             "legacy": dict(arm), "proof": dict(arm)} for i in range(5)]
    soak = copy.deepcopy(warm[:3])
    for pair in soak:
        pair["legacy"]["seconds"] = pair["proof"]["seconds"] = 1800
    memory = {"legacy": dict.fromkeys(MEMORY, 100), "proof": dict.fromkeys(MEMORY, 100),
              "cycles_11_20_median": 100, "cycles_last10_median": 100,
              **dict.fromkeys(("scene_pins", "pending_jobs", "subscriptions", "live_packets", "purged_textures"), 0)}
    coverage = dict.fromkeys(("conditions", "visible_launch", "fresh_process", "equal_packet", "resolutions", "actual_layout"), True)
    return {"schema": 1, "host": "windows", "candidate": candidate, "baseline": baseline,
            "checks": dict.fromkeys(CHECKS, True), "cold": cold, "visible_cold": copy.deepcopy(cold), "warm": warm, "soak": soak,
            "memory": memory, "coverage": coverage}


def evaluate(record):
    return evaluate_host(record, {"revision": "candidate"}, {"revision": "baseline"})


class EvidenceTests(unittest.TestCase):
    def test_complete_synthetic_and_missing_hardware(self):
        report = evaluate(synthetic())
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["gaps"], [])
        self.assertEqual(decision([report], {})["verdict"], "HOLD")

    def test_regression_and_negative_controls(self):
        for defect in ("startup", "pin", "delay", "effect"):
            with self.subTest(defect=defect):
                record = synthetic()
                if defect == "startup":
                    for pair in record["cold"]["historical"]:
                        pair["proof"]["scene_ms"] = 111
                elif defect == "pin":
                    record["memory"]["scene_pins"] = 1
                else:
                    record["checks"]["negative_" + defect] = False
                self.assertEqual(decision([evaluate(record)], {})["verdict"], "REVISE")

    def test_swapped_control_and_mixed_candidate_are_invalid(self):
        record = synthetic()
        record["cold"]["historical"][0]["order"].reverse()
        with self.assertRaisesRegex(ValueError, "substituted"):
            evaluate(record)
        record = synthetic()
        record["candidate"]["revision"] = "other"
        with self.assertRaisesRegex(ValueError, "identity"):
            evaluate(record)

    def test_missing_evidence_never_passes(self):
        record = synthetic()
        del record["checks"]["visual"]
        record["soak"] = []
        self.assertTrue(evaluate(record)["gaps"])

    def test_rejects_partial_batches_and_unreported_fallback(self):
        record = synthetic()
        record["cold"]["historical"].pop()
        with self.assertRaisesRegex(ValueError, "20 or 40"):
            evaluate(record)
        record = synthetic()
        record["checks"]["no_unreported_fallback"] = False
        self.assertEqual(decision([evaluate(record)], {})["verdict"], "REVISE")

    def test_emulator_cannot_qualify_as_physical(self):
        with TemporaryDirectory() as folder:
            manifest = {"schema": 1, "host": "android", "physical": False, "calibration": "test",
                        "candidate": {"revision": "candidate"}, "baseline": {"revision": "baseline"}}
            (Path(folder) / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Physical device"):
                read_physical(folder, manifest["candidate"], manifest["baseline"], "android")


if __name__ == "__main__":
    unittest.main()
