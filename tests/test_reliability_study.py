import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load_script(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generator = load_script("create_reliability_study", "create-reliability-study.py")
reliability = load_script("reliability_study", "reliability-study.py")


class ReliabilityStudyTests(unittest.TestCase):
    def test_tick_counts_are_validated_and_sorted(self):
        self.assertEqual(generator.parse_tick_counts("50000,10000,25000"), [10000, 25000, 50000])
        with self.assertRaises(ValueError):
            generator.parse_tick_counts("10000")
        with self.assertRaises(ValueError):
            generator.parse_tick_counts("10000,10000")

    def test_scenario_expansion_changes_only_sprint_length(self):
        matrix = {
            "scenarios": [{
                "id": "chunk-generation",
                "domain": "server-tick",
                "benchmark_commands": [
                    "/forceload add -112 -112 112 112",
                    "/tick sprint 10000",
                ],
                "parameters": {"chunks_requested": 225, "synthetic_ticks": 10000},
            }],
            "configurations": [],
        }
        expanded, ids = generator.build_reliability_study(
            matrix, "chunk-generation", [10000, 50000]
        )
        self.assertEqual(ids, ["chunk-generation-ticks-10000", "chunk-generation-ticks-50000"])
        self.assertEqual(
            expanded["scenarios"][1]["benchmark_commands"][1],
            "/tick sprint 50000",
        )
        self.assertEqual(expanded["scenarios"][1]["parameters"]["chunks_requested"], 225)
        self.assertEqual(expanded["scenarios"][1]["parameters"]["synthetic_ticks"], 50000)
        self.assertEqual(matrix["scenarios"][0]["benchmark_commands"][1], "/tick sprint 10000")

    def test_worker_time_sums_every_configuration_in_block(self):
        records = [
            {"tick_count": 10000, "block": 1, "config_id": "baseline", "value": 20.0,
             "ticks_per_cpu_second": 1000.0, "wall_seconds": 2.0, "cpu_seconds": 1.0,
             "runner_wall_seconds": 10.0, "full_process_cpu_seconds": 8.0},
            {"tick_count": 10000, "block": 1, "config_id": "candidate-a", "value": 19.0,
             "ticks_per_cpu_second": 1100.0, "wall_seconds": 2.0, "cpu_seconds": 1.0,
             "runner_wall_seconds": 20.0, "full_process_cpu_seconds": 9.0},
            {"tick_count": 10000, "block": 1, "config_id": "candidate-b", "value": 18.0,
             "ticks_per_cpu_second": 1200.0, "wall_seconds": 2.0, "cpu_seconds": 1.0,
             "runner_wall_seconds": 30.0, "full_process_cpu_seconds": 10.0},
        ]
        paired = reliability.paired_observations(records, "baseline")[10000]
        self.assertEqual(len(paired["observations"]), 2)
        self.assertEqual(
            paired["observations"][0]["all_configuration_block_worker_wall_seconds"],
            60.0,
        )
        self.assertEqual(
            paired["observations"][0]["all_configuration_block_process_cpu_seconds"],
            27.0,
        )

    def test_reliability_analysis_separates_tick_length_from_blocks(self):
        rows = []
        values = {
            10000: [(20.0, 18.0), (20.2, 18.1), (19.8, 17.9)],
            25000: [(20.0, 18.0), (20.05, 18.02), (19.95, 17.98)],
            50000: [(20.0, 18.0), (20.01, 18.00), (19.99, 18.00)],
        }
        for ticks, blocks in values.items():
            for block, (baseline, candidate) in enumerate(blocks, start=1):
                rows.extend([
                    {
                        "tick_count": ticks, "block": block, "config_id": "baseline",
                        "value": baseline, "ticks_per_cpu_second": 1000.0,
                        "wall_seconds": ticks / 5000, "cpu_seconds": ticks / 1000,
                        "runner_wall_seconds": 12.0, "full_process_cpu_seconds": 8.0,
                    },
                    {
                        "tick_count": ticks, "block": block, "config_id": "candidate",
                        "value": candidate, "ticks_per_cpu_second": 1100.0,
                        "wall_seconds": ticks / 5500, "cpu_seconds": ticks / 1100,
                        "runner_wall_seconds": 14.0, "full_process_cpu_seconds": 9.0,
                    },
                ])
        report = reliability.analyze(rows, "baseline", seed=7)
        self.assertEqual(report["tick_counts"], [10000, 25000, 50000])
        self.assertEqual(report["common_paired_block_count"], 3)
        self.assertEqual(len(report["fixed_block_count_comparison_across_tick_lengths"]), 3)
        self.assertEqual(
            [row["paired_blocks"] for row in report["fixed_tick_count_comparison_across_block_counts"]],
            [2, 3],
        )
        self.assertIsNotNone(
            report["fixed_block_count_comparison_across_tick_lengths"][0][
                "bootstrap_95_ci_width_percentage_points"
            ]
        )
        self.assertEqual(
            report["fixed_block_count_comparison_across_tick_lengths"][0][
                "campaign_workload_worker_wall_seconds_total"
            ],
            78.0,
        )
        self.assertEqual(
            report["fixed_block_count_comparison_across_tick_lengths"][0][
                "campaign_workload_process_cpu_seconds_total"
            ],
            51.0,
        )
        self.assertLessEqual(
            report["fixed_tick_count_comparison_across_block_counts"][-1][
                "total_synthetic_ticks_across_paired_runs"
            ],
            10000 * 3 * 2,
        )


if __name__ == "__main__":
    unittest.main()
