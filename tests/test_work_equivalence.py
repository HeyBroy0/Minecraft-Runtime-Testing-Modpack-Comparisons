import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "work-equivalence.py"
SPEC = importlib.util.spec_from_file_location("work_equivalence", SCRIPT)
work_equivalence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(work_equivalence)


class WorkEquivalenceTests(unittest.TestCase):
    def test_equal_work_is_verified_across_a_block(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = [
                {
                    "run_id": f"r{i}",
                    "config_id": config,
                    "scenario_id": "entity-ai",
                    "block": 1,
                    "valid": True,
                    "workload_parameters": {"synthetic_ticks": 10000, "villager_count": 36},
                    "metrics": {
                        "synthetic_ticks_requested": 10000,
                        "synthetic_ticks_completed": 10000,
                        "villagers_summoned_confirmed": 36,
                    },
                }
                for i, config in enumerate(("baseline", "candidate"), start=1)
            ]
            for row in rows:
                (root / f"{row['run_id']}.json").write_text(json.dumps(row), encoding="utf-8")
            report = work_equivalence.analyze(root)
            self.assertEqual(report["scenarios"]["entity-ai"]["work_checks"]["pass"], 2)
            block = report["block_equivalence"][0]
            self.assertTrue(block["work_signatures"]["villagers_summoned_confirmed"]["equivalent_across_configurations"])
            self.assertTrue(block["work_signatures"]["synthetic_ticks_completed"]["equivalent_across_configurations"])

    def test_historical_redstone_setup_failures_are_detected_from_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            log = "\n".join(
                ["System chat: That position is not loaded"] * 24
                + ["System chat: Sprint completed with 1000 ticks per second, or 1.00 ms per tick"]
            )
            (root / "r0001.server.log").write_text(log, encoding="utf-8")
            row = {
                "run_id": "r0001",
                "config_id": "baseline",
                "scenario_id": "redstone-clock",
                "block": 1,
                "valid": True,
                "workload_parameters": {"synthetic_ticks": 10000, "observer_count": 24},
                "benchmark_commands": ["/tick sprint 10000"],
                "metrics": {"average_mspt": 1.0},
            }
            (root / "r0001.json").write_text(json.dumps(row), encoding="utf-8")
            report = work_equivalence.analyze(root)
            result = report["runs"][0]
            self.assertEqual(result["status"], "fail")
            self.assertEqual(result["metrics"]["observer_blocks_placed_confirmed"], 0)
            self.assertEqual(result["metrics"]["observer_placement_failures_not_loaded"], 24)
            self.assertEqual(result["metrics"]["synthetic_ticks_completed"], 10000)


if __name__ == "__main__":
    unittest.main()
