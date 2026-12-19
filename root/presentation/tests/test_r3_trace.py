import unittest

from r3_trace import critical_path, validate_trace


class TraceTests(unittest.TestCase):
    def test_parallel_dependencies_are_not_double_counted(self):
        rows = [
            {"id": 0, "name": "fetch", "start_ms": 0, "end_ms": 30, "deps": []},
            {"id": 1, "name": "compile", "start_ms": 0, "end_ms": 20, "deps": []},
            {"id": 2, "name": "decode", "start_ms": 30, "end_ms": 45, "deps": [0, 1]},
        ]
        validate_trace(rows)
        self.assertEqual(critical_path(rows, 2)["ids"], [0, 2])
        self.assertEqual(critical_path(rows, 2)["elapsed_ms"], 45)

    def test_missing_or_overlapping_dependency_is_rejected(self):
        row = {"id": 0, "name": "decode", "start_ms": 0, "end_ms": 5, "deps": [1]}
        with self.assertRaises(ValueError):
            validate_trace([row])
        rows = [dict(row, deps=[]), {"id": 1, "name": "upload", "start_ms": 4, "end_ms": 7, "deps": [0]}]
        with self.assertRaises(ValueError):
            validate_trace(rows)

    def test_fault_and_fallback_cannot_be_hidden(self):
        with self.assertRaises(ValueError):
            validate_trace([{"id": 0, "name": "fallback", "start_ms": 0, "end_ms": 1, "deps": []}])
        with self.assertRaises(ValueError):
            critical_path([], 0)


if __name__ == "__main__":
    unittest.main()
