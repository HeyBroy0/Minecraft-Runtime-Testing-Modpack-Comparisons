import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "runner-timing.py"
SPEC = importlib.util.spec_from_file_location("runner_timing", SCRIPT)
runner_timing = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner_timing)


class RunnerTimingTests(unittest.TestCase):
    def test_estimates_more_full_blocks_from_observed_p90_duration(self):
        schedule = {
            "configuration_ids": ["baseline", "candidate-a", "candidate-b"],
            "workload_ids": ["ticks", "entities", "redstone", "chunks"],
            "repetitions": 3,
        }
        records = [
            {"block": 1, "scenario_id": "ticks", "runner_elapsed_seconds": 20},
            {"block": 1, "scenario_id": "entities", "runner_elapsed_seconds": 30},
            {"block": 1, "scenario_id": "redstone", "runner_elapsed_seconds": 25},
            {"block": 1, "scenario_id": "chunks", "runner_elapsed_seconds": 40},
        ]
        report = runner_timing.build_timing_report(
            started_epoch=1000,
            timeout_minutes=60,
            schedule=schedule,
            records=records,
            execution_summary={"elapsed_seconds": 115},
            now_epoch=1300,
        )
        self.assertEqual(report["workflow_elapsed_seconds"], 300)
        self.assertEqual(report["remaining_timeout_seconds"], 3300)
        self.assertEqual(report["runs_per_block"], 12)
        self.assertEqual(report["completed_blocks"], 1)
        self.assertEqual(report["run_duration_summary"]["p90_seconds"], 40)
        self.assertGreater(report["estimated_additional_blocks_p90"], 0)

    def test_no_run_samples_do_not_invent_block_estimate(self):
        report = runner_timing.build_timing_report(
            1000, 60,
            {"configuration_ids": ["baseline"], "workload_ids": ["ticks"]},
            [], now_epoch=1010,
        )
        self.assertIsNone(report["estimated_additional_blocks_mean"])
        self.assertEqual(report["remaining_timeout_seconds"], 3590)


if __name__ == "__main__":
    unittest.main()
