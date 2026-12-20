import unittest
from types import SimpleNamespace

from r4_gates import ARMS, STARTERS, cold_gate, disposition, integrity, screen
from r4_stages import screen as run_screen


def observations(host):
    rows, rests = [], []
    for starter in STARTERS:
        for arm in ARMS:
            for pair in range(5):
                pose = {"full": 95, "visible": 75, "deadline": 75}.get(arm, 100)
                rows.append({"starter": starter, "arm": arm, "pair": pair, "effective": "original" if arm == "original-drift" else arm,
                    "accepted": 1, "fallback": 0, "intent": "attack", "refresh_hz": 60, "refresh_ms": 16.7,
                    "active_holds": [], "first_scene_ms": 100, "scene_ready_ms": 100, "dispatch_ms": 100,
                    "pose_ms": pose, "first_pose_ms": pose, "impact_ms": 100, "cue_ms": 100, "complete_ms": 100,
                    "next_ready_ms": 100, "peak_texture_bytes": 100, "process_peak_bytes": 100,
                    "frame_p95_ms": 16.7, "frame_p99_ms": 16.7})
                rests.append({"starter": starter, "arm": arm, "pair": pair, "rest_ready_ms": 100, "recovered": True})
    return rows, rests


class ScreenTests(unittest.TestCase):
    def test_campaign_screen_requires_explicit_opt_in(self):
        class Incomplete(Exception):
            pass
        with self.assertRaisesRegex(Incomplete, "isolated development checks"):
            run_screen(SimpleNamespace(full_screen=False), SimpleNamespace(Incomplete=Incomplete))

    def test_balanced_screens_and_invalid_observations(self):
        for host in ("windows", "browser"):
            rows, rests = observations(host)
            result = screen(host, rows, rests, 5)
            self.assertEqual(result["candidates"]["deadline"]["status"], "screened")
            with self.assertRaises(ValueError):
                screen(host, rows + rows[:1], rests, 5)
            with self.assertRaises(ValueError):
                screen(host, rows[:-1], rests, 5)
            rows[0]["fallback"] = 1
            with self.assertRaises(ValueError):
                screen(host, rows, rests, 5)

    def test_regression_and_active_holds_reject(self):
        rows, rests = observations("browser")
        for row in rows:
            if row["arm"] == "deadline":
                row["frame_p95_ms"] = 18.6
                row["active_holds"] = [100]
        result = screen("browser", rows, rests, 5)["candidates"]["deadline"]
        self.assertEqual(result["status"], "rejected")
        self.assertTrue(any("1.10" in r for r in result["reasons"]))
        self.assertTrue(any("two refreshes" in r for r in result["reasons"]))

    def test_cold_and_disposition(self):
        self.assertEqual(cold_gate([100]*20, [111]*20)["status"], "fail")
        self.assertEqual(cold_gate([100]*19, [100]*19)["status"], "incomplete")
        self.assertEqual(cold_gate([100]*20, [100]*20)["status"], "pass")
        self.assertEqual(disposition({"pacing": "fail"}, linked=True, finalist=True), "REVISE")
        self.assertEqual(disposition({"correctness": "pass"}, linked=True, finalist=True), "HOLD")
        with self.assertRaises(ValueError):
            disposition({}, linked=False, finalist=True)

    def test_hard_invariants(self):
        valid = dict(revision="revision", artifact="digest", fallbacks=0, duplicate_uploads=0,
                     leaked_leases=0, missing_cues=0, max_unexplained_gap_ms=16, refresh_ms=16.7, worst_ratio=1.0)
        self.assertEqual(integrity(valid), "pass")
        self.assertEqual(integrity({}), "incomplete")
        for field, value in (("fallbacks", 1), ("duplicate_uploads", 1), ("leaked_leases", 1),
                             ("missing_cues", 1), ("max_unexplained_gap_ms", 100), ("worst_ratio", 1.11)):
            self.assertEqual(integrity({**valid, field: value}), "fail", field)


if __name__ == "__main__":
    unittest.main()
