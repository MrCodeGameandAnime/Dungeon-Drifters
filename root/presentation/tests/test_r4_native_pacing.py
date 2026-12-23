import json
import unittest

from r4_native_pacing import FRAME_FIELDS, compare, parse_sample, summarize


def sample():
    return {"starter": "branoc", "seed": 431, "seconds": 60, "refresh_hz": 60, "vsync": 1,
            "renderer": "direct3d11", "fallbacks": 0, "frame_fields": list(FRAME_FIELDS),
            "frames": [[16.67, .1, .2, 1, 0]] * 20,
            "actions": [{"intent": {"move_key": "attack"}, "batch": "batch", "terminal_frame": True, "pose_ms": 20,
                         "impact_ms": 100, "complete_ms": 200, "next_ready_ms": 210}]}


class NativePacingTests(unittest.TestCase):
    def test_requires_selected_candidate_and_complete_samples(self):
        log = ("DD_R4|RESOURCE_MODE|deadline|canonical|2-workers\nDD_R4|BUDGET_MIB|256\n"
               "DD_R4|UPLOAD_MODE|one\nDD_R4|PACING_SAMPLE|" + json.dumps(sample()))
        self.assertEqual(parse_sample(log, "deadline", "branoc")["seed"], 431)
        with self.assertRaises(ValueError):
            parse_sample(log.replace("BUDGET_MIB|256", "BUDGET_MIB|768"), "deadline", "branoc")
        with self.assertRaises(ValueError):
            parse_sample(log + "\n" + log, "deadline", "branoc")
        wrong_fields = sample()
        wrong_fields["frame_fields"][1:3] = reversed(wrong_fields["frame_fields"][1:3])
        with self.assertRaises(ValueError):
            parse_sample(log.split("DD_R4|PACING_SAMPLE|", 1)[0] + "DD_R4|PACING_SAMPLE|" +
                         json.dumps(wrong_fields), "deadline", "branoc")

    def test_rejects_mismatched_gameplay_and_resource_gaps(self):
        a, b = sample(), sample()
        self.assertEqual(compare(a, b)["failures"], [])
        b["frames"][0] = [100, .1, .2, 1, 80]
        self.assertIn("resource_gap_count", compare(a, b)["failures"])
        b["actions"][0]["batch"] = "different"
        with self.assertRaises(ValueError):
            compare(a, b)

    def test_enforces_pacing_and_sample_limits(self):
        a, b = sample(), sample()
        b["frames"] = [[30, 1.1, .2, 1, 0]] * 20
        self.assertEqual(set(compare(a, b)["failures"]),
                         {"frame_p95_ms", "frame_p99_ms", "missed_fraction", "sample_bridge_p95_ms"})

    def test_unattributed_render_stall_is_not_a_clean_gap(self):
        row = sample()
        row["frames"][0] = [100, .1, 80, 1, 0]
        self.assertEqual(summarize(row)["ambiguous_gap_count"], 1)

    def test_incomplete_action_boundaries_are_not_a_pass(self):
        a, b = sample(), sample()
        a["actions"][0]["terminal_frame"] = False
        self.assertEqual(len(compare(a, b)["gaps"]), 2)


if __name__ == "__main__":
    unittest.main()
