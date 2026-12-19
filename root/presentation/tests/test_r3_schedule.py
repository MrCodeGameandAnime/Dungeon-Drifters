import unittest

from r3_schedule import CASES, CONDITIONS, POLICIES, summarize


class ScheduleEvidenceTests(unittest.TestCase):
    def rows(self):
        return [{"name": case, "pair": pair, "policy": policy,
                 "condition": dict(dwell=dwell, speed=speed, wrong=wrong),
                 "result": dict(firstScene=100 + pair, pose=10, impact=20, complete=30,
                                nextReady=40, misses=int(policy == "visible"), heldMs=2, peak=100)}
                for case in CASES for dwell, speed, wrong in
                (CONDITIONS[:1] if case == "woodland-rest" else CONDITIONS)
                for policy in POLICIES for pair in range(3)]

    def test_screen_retains_misses_and_pairs(self):
        result = summarize(self.rows())
        group = result["branoc"]["0/1/False"]["visible"]
        self.assertEqual(group["misses"], 3)
        self.assertEqual(group["firstScene"]["pairs"], 3)

    def test_missing_duplicate_and_invalid_timing_fail(self):
        rows = self.rows()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            summarize(rows[:-1])
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            summarize(rows + [rows[0]])
        rows[0]["result"]["impact"] = 1
        with self.assertRaisesRegex(ValueError, "timing"):
            summarize(rows)
