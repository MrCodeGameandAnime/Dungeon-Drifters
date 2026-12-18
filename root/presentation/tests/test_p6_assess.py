"""Assessment must not promote missing or mismatched evidence."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from p6 import sha
from p6_assess import assess, verify_raw
from p6_collect import require_adapter, timed


class AssessmentTests(unittest.TestCase):
    def test_raw_files_are_bound_to_the_run_and_immutable(self):
        with TemporaryDirectory() as folder:
            run = Path(folder).resolve()
            raw = run / "results/run/output.txt"
            raw.parent.mkdir(parents=True)
            raw.write_text("measured", encoding="utf-8")
            record = {"raw_directory": "results/run", "raw_files": {"results/run/output.txt": sha(raw)}}
            verify_raw(run, record)
            raw.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Raw evidence changed"):
                verify_raw(run, record)
            with self.assertRaisesRegex(ValueError, "no raw evidence"):
                verify_raw(run, {"raw_directory": "../other", "raw_files": {"file": "hash"}})

    def test_missing_adapter_and_swapped_timed_arms_are_rejected(self):
        with TemporaryDirectory() as folder:
            run = Path(folder).resolve()
            (run / "site/woodland").mkdir(parents=True)
            (run / "site/woodland/catalog.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "staged-resource adapter"):
                require_adapter(run, "browser")
            with patch("p6_collect.execute", return_value=json.dumps({"mode": "proof"})):
                with self.assertRaisesRegex(ValueError, "arm mismatch"):
                    timed(run, "windows", run, 1, 60)

    def test_missing_records_hold_and_mixed_records_fail(self):
        candidate, baseline = {"revision": "candidate"}, {"revision": "baseline"}
        with TemporaryDirectory() as folder, patch("p6_assess.identities", return_value=(candidate, baseline)):
            run = Path(folder)
            self.assertEqual(assess(run, run)["verdict"], "HOLD")
            records = run / "results/qualification"
            records.mkdir(parents=True)
            path = records / "browser.json"
            path.write_text(json.dumps({"schema": 1, "host": "browser", "candidate": {"revision": "other"},
                                        "baseline": baseline}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "identity"):
                assess(run, run)
            path.write_text(json.dumps({"schema": 1, "host": "windows", "candidate": candidate,
                                        "baseline": baseline}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "host mismatch"):
                assess(run, run)


if __name__ == "__main__":
    unittest.main()
