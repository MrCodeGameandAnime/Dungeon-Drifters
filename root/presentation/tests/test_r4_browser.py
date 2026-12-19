import unittest

from r4 import Incomplete, MeasuredFailure, browser_rows


def sample():
    return {"schema": 1, "records": [{"starter": "branoc", "policy": "deadline", "effective": "deadline",
        "pair": 0, "fallback": 0, "accepted": 1, "outcome": ["hit"], "trace": True,
        "input_at": 10, "ready_at": 100, "next_ready_ms": 90, "events": [
            {"type": "scene-ready", "at": 11}, {"type": "dispatch", "at": 12},
            {"type": "cue", "at": 40}, {"type": "complete", "at": 80},
            {"type": "raf", "at": 20, "time": 20}, {"type": "raf", "at": 40, "time": 40},
            {"type": "raf", "at": 90, "time": 90}]}], "checks": []}


class BrowserEvidence(unittest.TestCase):
    def test_continuous_gaps_include_unheld_stalls(self):
        row = browser_rows(sample())[("branoc", "deadline", 0)]
        self.assertEqual(row["frame_gaps_ms"], [20, 50])
        self.assertEqual(row["frame_p99_ms"], 50)

    def test_rejects_fallback_missing_cues_and_duplicate_arms(self):
        for change in (lambda r: r.update(fallback=1),
                       lambda r: r["events"].remove(next(e for e in r["events"] if e["type"] == "cue"))):
            raw = sample()
            change(raw["records"][0])
            with self.assertRaises(MeasuredFailure):
                browser_rows(raw)
        raw = sample()
        raw["records"].append(raw["records"][0])
        with self.assertRaises(MeasuredFailure):
            browser_rows(raw)

    def test_fault_evidence_is_mandatory(self):
        with self.assertRaises(Incomplete):
            browser_rows(sample(), faults=True)


if __name__ == "__main__":
    unittest.main()
