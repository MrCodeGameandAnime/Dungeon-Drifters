import unittest

from r3_amplification import area, page_measure, sparse_control
from r3_atlas_screen import summary


class AmplificationTests(unittest.TestCase):
    def test_union_counts_overlaps_and_duplicates_once(self):
        self.assertEqual(area([(0, 0, 4, 4), (2, 2, 4, 4), (0, 0, 4, 4)]), 28)
        self.assertEqual(area([]), 0)
        with self.assertRaisesRegex(ValueError, "rectangle"):
            area([(0, 0, 0, 2)])

    def test_sparse_page_and_unused_cells_are_distinct(self):
        self.assertEqual(sparse_control()["amplification"], 16384)
        pages = {"a": {"size": [10, 10], "rgba_bytes": 400, "bytes": 20},
                 "b": {"size": [2, 2], "rgba_bytes": 16, "bytes": 5}}
        clips = {"x": {"page": "a", "frames": [{"rect": [0, 0, 2, 2]}, {"rect": [2, 0, 2, 2]}]},
                 "y": {"page": "b", "frames": [{"rect": [0, 0, 2, 2]}]}}
        trace = {"required": ["x", "y"], "frames": {"x": [[0, 0]]}, "horizon_ms": 10,
                 "changes": [[0, [["x", 0]]]], "peak_draws": 1, "draw_ms": 11}
        result = page_measure(trace, {"pages": pages, "clips": clips})
        self.assertEqual((result["needed_bytes"], result["unused_cell_bytes"], result["padding_bytes"]), (16, 32, 368))
        self.assertEqual(result["zero_demand_bytes"], 16)
        trace["frames"]["x"] = [[3, 0]]
        with self.assertRaisesRegex(ValueError, "frame"):
            page_measure(trace, {"pages": pages, "clips": clips})

    def test_replay_cache_counts_reload_and_rejects_oversized_active_set(self):
        pages = {p: {"size": [2, 2], "rgba_bytes": 16, "bytes": 5} for p in "ab"}
        clips = {p: {"page": p, "frames": [{"rect": [0, 0, 2, 2]}]} for p in "ab"}
        trace = {"required": ["a", "b"], "frames": {p: [[0, 0]] for p in "ab"}, "horizon_ms": 2,
                 "changes": [[0, [["a", 0]]], [1, [["b", 0]]], [2, [["a", 0]]]],
                 "peak_draws": 1, "draw_ms": 3}
        result = page_measure(trace, {"pages": pages, "clips": clips}, capacity=16)
        self.assertEqual((result["replay_cache"]["evictions"], result["replay_cache"]["reloads"]), (2, 1))
        trace["changes"] = [[0, [["a", 0], ["b", 0]]]]
        with self.assertRaisesRegex(ValueError, "Active set"):
            page_measure(trace, {"pages": pages, "clips": clips}, capacity=16)

    def test_incomplete_screen_is_not_a_pass(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            summary([], True)
