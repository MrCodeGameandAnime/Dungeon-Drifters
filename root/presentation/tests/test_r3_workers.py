import unittest

from r3 import worker_summary


class WorkerSummaryTests(unittest.TestCase):
    def records(self):
        return [{"case": case, "workers": count, "pair": pair, "sample": {
            "first_scene_ms": 100 + count, "prepare_ms": 40 + count, "upload_ms": 20,
            "action_timing": {"pose_ms": 10, "impact_ms": 20, "complete_ms": 30, "next_ready_ms": 40}}}
                for case in ("branoc", "zhaivra", "woodland-rest") for count in (0, 1, 2)
                for pair in range(5)]

    def test_paired_summary_includes_launch_work(self):
        summary = worker_summary(self.records(), 5)
        self.assertEqual(summary["branoc"]["2"]["launch_pose_ms"]["candidate_median"], 112)
        self.assertNotIn("launch_pose_ms", summary["woodland-rest"]["1"])

    def test_missing_and_duplicate_pairs_are_rejected(self):
        records = self.records()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            worker_summary(records[:-1], 5)
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            worker_summary(records + [records[0]], 5)
