import unittest

from r4 import MeasuredFailure, marker


class PageEvidence(unittest.TestCase):
    def test_marker_requires_one_observation(self):
        self.assertEqual(marker("INFO: DD_R4|LIVE_SAMPLE|{}", "DD_R4|LIVE_SAMPLE|"), "{}")
        for log in ("", "DD_R4|LIVE_SAMPLE|{}\nDD_R4|LIVE_SAMPLE|{}"):
            with self.assertRaises(MeasuredFailure):
                marker(log, "DD_R4|LIVE_SAMPLE|")


if __name__ == "__main__":
    unittest.main()
