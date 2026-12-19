import unittest

from r4 import validate_replay


class ReplayContract(unittest.TestCase):
    def test_rejects_wrong_work_and_out_of_order_times(self):
        row = dict(case="branoc", policy="deadline", first_scene_ms=1, planning_ms=1,
                   peak_bytes=100, misses=0, held_ms=0, pose_ms=2, impact_ms=3,
                   complete_ms=4, next_ready_ms=5)
        self.assertEqual(validate_replay(row, "branoc", "deadline"), row)
        with self.assertRaises(ValueError):
            validate_replay(row, "zhaivra", "deadline")
        with self.assertRaises(ValueError):
            validate_replay({**row, "impact_ms": 1}, "branoc", "deadline")
        with self.assertRaises(ValueError):
            validate_replay({**row, "peak_bytes": float("nan")}, "branoc", "deadline")


if __name__ == "__main__":
    unittest.main()
