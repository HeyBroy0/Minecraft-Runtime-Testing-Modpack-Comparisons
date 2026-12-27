import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

RUN_SCHEDULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "run-schedule.py"
RUN_SCHEDULE_SPEC = importlib.util.spec_from_file_location("run_schedule", RUN_SCHEDULE_PATH)
run_schedule = importlib.util.module_from_spec(RUN_SCHEDULE_SPEC)
RUN_SCHEDULE_SPEC.loader.exec_module(run_schedule)


class RunScheduleTests(unittest.TestCase):

    def test_time_budget_skips_unstarted_runs_and_writes_checkpoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            schedule = root / "schedule.json"
            schedule.write_text(
                json.dumps({
                    "seed": 7,
                    "scenario_id": "smoke",
                    "configuration_ids": ["baseline"],
                    "workload_ids": ["smoke"],
                    "runs": [
                        {"run_id": "r0001", "config_id": "baseline", "block": 1, "position_in_block": 1},
                        {"run_id": "r0002", "config_id": "baseline", "block": 2, "position_in_block": 1},
                    ],
                }),
                encoding="utf-8",
            )
            output = root / "results"
            with patch(
                "sys.argv",
                [
                    "run-schedule.py",
                    "--schedule", str(schedule),
                    "--adapter", f"{sys.executable} -c pass",
                    "--output-dir", str(output),
                    "--stop-starting-at-epoch", "1",
                ],
            ):
                run_schedule.main()

            summary = json.loads((output / "execution-summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["planned_runs"], 2)
            self.assertEqual(summary["attempted_runs"], 0)
            self.assertEqual(summary["successful_runs"], 0)
            self.assertEqual(summary["failed_runs"], 0)
            self.assertEqual(summary["skipped_runs"], 2)
            self.assertTrue(summary["stopped_early"])
            self.assertEqual(summary["next_run_id"], "r0001")
            self.assertEqual(summary["skipped_run_ids"], ["r0001", "r0002"])
            self.assertTrue((output / "host-info.json").is_file())

    def test_failed_adapter_is_saved_as_an_invalid_run_with_work_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            schedule = root / "schedule.json"
            schedule.write_text(
                json.dumps({
                    "seed": 7,
                    "scenario_id": "smoke",
                    "runs": [{
                        "run_id": "r0001",
                        "config_id": "baseline",
                        "block": 1,
                        "position_in_block": 1,
                    }],
                }),
                encoding="utf-8",
            )
            matrix = root / "matrix.json"
            matrix.write_text(
                json.dumps({
                    "scenarios": [{
                        "id": "smoke",
                        "parameters": {"synthetic_ticks": 10000, "entity_count": 4},
                        "benchmark_command": "/tick sprint 10000",
                        "work_metric_expectations": {"entities_confirmed": "entity_count"},
                    }]
                }),
                encoding="utf-8",
            )
            adapter = root / "fail_adapter.py"
            adapter.write_text("raise SystemExit('simulated adapter failure')\n", encoding="utf-8")
            output = root / "results"
            with patch.dict(os.environ, {"MCRT_MATRIX": str(matrix)}, clear=False):
                with patch(
                    "sys.argv",
                    [
                        "run-schedule.py",
                        "--schedule", str(schedule),
                        "--adapter", f"{sys.executable} {adapter}",
                        "--output-dir", str(output),
                    ],
                ):
                    with self.assertRaises(SystemExit) as raised:
                        run_schedule.main()

            self.assertEqual(raised.exception.code, 1)
            record = json.loads((output / "r0001.json").read_text(encoding="utf-8"))
            summary = json.loads((output / "execution-summary.json").read_text(encoding="utf-8"))
            self.assertFalse(record["valid"])
            self.assertTrue(record["failure_reason"])
            self.assertEqual(record["workload_parameters"], {"synthetic_ticks": 10000, "entity_count": 4})
            self.assertEqual(record["benchmark_commands"], ["/tick sprint 10000"])
            self.assertEqual(record["work_metric_expectations"], {"entities_confirmed": "entity_count"})
            self.assertEqual(summary["failed_runs"], 1)
            self.assertEqual(summary["successful_runs"], 0)


if __name__ == "__main__":
    unittest.main()
