"""Regression tests for P6 evidence validation, not performance expectations."""
import unittest

from p6 import exclusive_costs, paired_ratio, percentile, validate_spans


class EvidenceTests(unittest.TestCase):
    def test_nearest_rank_and_paired_bootstrap(self):
        self.assertEqual(percentile(list(range(1, 21)), 95), 19)
        result = paired_ratio([1, 2, 3], [2, 4, 6], samples=200)
        self.assertEqual((result["ratio"], result["low"], result["high"]), (2, 2, 2))
        self.assertEqual(result, paired_ratio([1, 2, 3], [2, 4, 6], samples=200))
        for control, candidate in (([1], []), ([0], [1]), ([1], [float("nan")])):
            with self.subTest(control=control), self.assertRaises(ValueError):
                paired_ratio(control, candidate, samples=2)

    def test_span_boundaries_and_missing_end(self):
        rows = [{"id": 0, "parent": -1, "name": "scene", "start_ms": 1, "end_ms": 10},
                {"id": 1, "parent": 0, "name": "decode", "start_ms": 2, "end_ms": 8}]
        validate_spans(rows)
        self.assertEqual(exclusive_costs(rows), [("decode", 6), ("scene", 3)])
        for bad in ({"id": 1, "parent": 0, "start_ms": 2},
                    {"id": 1, "parent": 0, "start_ms": 2, "end_ms": 11}):
            with self.assertRaises(ValueError):
                validate_spans([rows[0], bad])


if __name__ == "__main__":
    unittest.main()
