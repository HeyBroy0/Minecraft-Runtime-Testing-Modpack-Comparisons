import json
import tempfile
import unittest
from pathlib import Path

from scripts.analyze import analyze, load_results, median_absolute_deviation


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
        self.assertAlmostEqual(paired["median_percent_change_vs_baseline"], -11.8181818182)
        self.assertEqual(len(paired["block_observations"]), 2)
        self.assertEqual(paired["block_observations"][0]["candidate_minus_baseline"], -2)
        self.assertIn("sample_stddev", report["configurations"]["baseline"]["metrics"]["mspt"])

    def test_multiple_workloads_are_analyzed_separately(self):
        rows = [
            {"config_id": "baseline", "scenario_id": "ticks", "block": 1, "metrics": {"average_mspt": 20}},
            {"config_id": "candidate", "scenario_id": "ticks", "block": 1, "metrics": {"average_mspt": 18}},
            {"config_id": "baseline", "scenario_id": "entities", "block": 1, "metrics": {"average_mspt": 50}},
            {"config_id": "candidate", "scenario_id": "entities", "block": 1, "metrics": {"average_mspt": 40}},
        ]
        report = analyze(rows, "baseline")
        self.assertEqual(set(report["scenario_reports"]), {"ticks", "entities"})
        tick_delta = report["scenario_reports"]["ticks"]["paired_differences"]["candidate"]["average_mspt"]["median_candidate_minus_baseline"]
        entity_delta = report["scenario_reports"]["entities"]["paired_differences"]["candidate"]["average_mspt"]["median_candidate_minus_baseline"]
        self.assertEqual(tick_delta, -2)
        self.assertEqual(entity_delta, -10)

    def test_invalid_runs_are_reported_but_excluded_from_statistics(self):
        rows = [
            {"run_id": "r0001", "config_id": "baseline", "block": 1, "metrics": {"mspt": 20}},
            {"run_id": "r0002", "config_id": "candidate", "block": 1, "metrics": {"mspt": 18}},
            {
                "run_id": "r0003",
                "config_id": "candidate",
                "block": 2,
                "valid": False,
                "metrics": {},
                "failure_reason": "server readiness timeout",
            },
        ]
        report = analyze(rows, "baseline")
        self.assertEqual(report["attempted_run_count"], 3)
        self.assertEqual(report["valid_run_count"], 2)
        self.assertEqual(report["invalid_run_count"], 1)
        self.assertEqual(report["configurations"]["candidate"]["valid_runs"], 1)
        self.assertEqual(report["invalid_reason_counts"], {"server readiness timeout": 1})
        self.assertEqual(report["paired_differences"]["candidate"]["mspt"]["paired_blocks"], 1)

    def test_load_results_keeps_invalid_json_visible(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "r0001.json").write_text("{bad json", encoding="utf-8")
            (root / "r0002.json").write_text(
                json.dumps({"run_id": "r0002", "config_id": "a", "valid": False, "metrics": {}, "failure_reason": "timeout"}),
                encoding="utf-8",
            )
            rows = load_results(root)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["valid"] is False for row in rows))


if __name__ == "__main__":
    unittest.main()
