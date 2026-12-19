import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from r3 import browser_rows, native_sample, require_hash
from r3_trace import exclusive_spans, require_fault


class DriverTests(unittest.TestCase):
    def test_swapped_or_missing_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "benchmark.exe"
            with self.assertRaises(ValueError):
                require_hash(path, "0" * 64)
            path.write_bytes(b"other executable")
            with self.assertRaises(ValueError):
                require_hash(path, "0" * 64)

    def test_wrong_native_workload_and_unreported_fault_are_rejected(self):
        sample = {"case": "zhaivra", "mode": "proof", "visible": False,
                  "first_scene_ms": 1, "first_action_ms": 1}
        with patch("r3.command", return_value=json.dumps(sample)):
            with self.assertRaises(ValueError):
                native_sample("benchmark", "data", "branoc")
        sample.update(case="branoc", trace=[{"id": 0, "name": "read", "parent": -1,
                                            "start_ms": 0, "end_ms": 50}])
        with patch("r3.command", return_value=json.dumps(sample)):
            with self.assertRaises(ValueError):
                native_sample("benchmark", "data", "branoc", True, "read")

    def test_hidden_fallback_and_delayed_action_are_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.json"
            path.write_text(json.dumps({"records": [{"rows": [
                {"id": 0, "name": "fallback", "start_ms": 0, "end_ms": 1, "deps": []}
            ], "fault": ""}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                browser_rows(path)
        rows = [{"id": 0, "name": "first-action", "start_ms": 10, "end_ms": 60, "deps": []}]
        require_fault(rows, "first-action")
        with self.assertRaises(ValueError):
            require_fault(rows, "first-action", 51)

    def test_exclusive_time_uses_union_of_overlapping_children(self):
        rows = [
            {"id": 0, "name": "prepare", "start_ms": 0, "end_ms": 100, "deps": []},
            {"id": 1, "name": "read", "start_ms": 10, "end_ms": 60, "parent": 0, "deps": []},
            {"id": 2, "name": "decode", "start_ms": 40, "end_ms": 80, "parent": 0, "deps": []},
        ]
        self.assertEqual(exclusive_spans(rows)[0]["exclusive_ms"], 30)


if __name__ == "__main__":
    unittest.main()
