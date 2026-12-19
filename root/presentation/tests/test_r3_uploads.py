import unittest

from r3 import upload_summary


class UploadSummaryTests(unittest.TestCase):
    def records(self):
        sample = {"first_scene_ms": 100, "upload_ms": 20, "max_work_ms": 10,
                  "max_gap_ms": 18, "queue_age_ms": 50, "startup_ms": 0, "overruns": 0}
        return [{"case": case, "policy": policy, "pair": pair, "sample": dict(sample)}
                for case in ("branoc", "zhaivra", "woodland-rest")
                for policy in ("drain", "one", "adaptive") for pair in range(5)]

    def test_summary_keeps_startup_and_overruns(self):
        records = self.records()
        records[-1]["sample"].update(startup_ms=9, overruns=1)
        result = upload_summary(records)["woodland-rest"]["adaptive"]
        self.assertEqual(result["first_scene_ms"]["ratio"], 1)
        self.assertEqual(result["startup_ms"][-1], 9)
        self.assertEqual(result["overruns"][-1], 1)

    def test_incomplete_and_duplicate_pairs_are_rejected(self):
        records = self.records()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            upload_summary(records[:-1])
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            upload_summary(records + [records[0]])
