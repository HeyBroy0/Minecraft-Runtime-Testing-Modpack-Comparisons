import unittest
from scripts.analyze import analyze, median_absolute_deviation


class AnalysisTests(unittest.TestCase):
    def test_mad(self):
        self.assertEqual(median_absolute_deviation([1, 2, 3]), 1)

    def test_paired_differences_use_matching_blocks(self):
        rows = [
            {"config_id": "baseline", "block": 1, "metrics": {"mspt": 20}},
            {"config_id": "candidate", "block": 1, "metrics": {"mspt": 18}},
            {"config_id": "baseline", "block": 2, "metrics": {"mspt": 22}},
            {"config_id": "candidate", "block": 2, "metrics": {"mspt": 19}},
            {"config_id": "candidate", "block": 3, "metrics": {"mspt": 17}},
        ]
        report = analyze(rows, "baseline")
        paired = report["paired_differences"]["candidate"]["mspt"]
        self.assertEqual(paired["paired_blocks"], 2)
        self.assertEqual(paired["median_candidate_minus_baseline"], -2.5)


if __name__ == "__main__":
    unittest.main()
