import unittest
from scripts.schedule import build_schedule, select_workloads


class ScheduleTests(unittest.TestCase):
    def test_every_config_once_per_block(self):
        ids = ["a", "b", "c", "d"]
        plan = build_schedule(ids, 5, 1234)
        self.assertEqual(len(plan["blocks"]), 5)
        for block in plan["blocks"]:
            self.assertEqual(set(block["order"]), set(ids))
            self.assertEqual(len(block["order"]), len(ids))

    def test_reproducible_seed(self):
        self.assertEqual(
            build_schedule(["a", "b", "c"], 5, 99),
            build_schedule(["a", "b", "c"], 5, 99)
        )

    def test_no_repeated_boundary_when_avoidable(self):
        plan = build_schedule(["a", "b", "c"], 8, 42)
        for previous, current in zip(plan["blocks"], plan["blocks"][1:]):
            self.assertNotEqual(previous["order"][-1], current["order"][0])

    def test_multi_workload_schedule_runs_every_configuration_per_workload_and_block(self):
        workloads = ["tick-sprint", "entity-ai", "redstone-clock", "chunk-generation"]
        ids = ["baseline", "candidate-a", "candidate-b"]
        plan = build_schedule(ids, 3, 123, workloads)
        self.assertEqual(len(plan["runs"]), 36)
        self.assertEqual(plan["workload_ids"], workloads)
        for block in range(1, 4):
            for workload in workloads:
                selected = [
                    run for run in plan["runs"]
                    if run["block"] == block and run["scenario_id"] == workload
                ]
                self.assertEqual(len(selected), 3)
                self.assertEqual({run["config_id"] for run in selected}, set(ids))

    def test_select_workloads_all_and_subset(self):
        matrix = {
            "baseline_config": "baseline",
            "scenarios": [
                {"id": "ticks", "domain": "server-tick"},
                {"id": "entities", "domain": "server-tick"},
            ],
            "configurations": [
                {"id": "baseline", "domains": ["server-tick"]},
                {"id": "candidate", "domains": ["server-tick"]},
            ],
        }
        all_ids, config_ids = select_workloads(matrix, "all")
        self.assertEqual(all_ids, ["ticks", "entities"])
        self.assertEqual(config_ids, ["baseline", "candidate"])
        chosen, _ = select_workloads(matrix, "entities")
        self.assertEqual(chosen, ["entities"])

    def test_interaction_configurations_require_explicit_opt_in(self):
        matrix = {
            "baseline_config": "baseline",
            "scenarios": [{"id": "ticks", "domain": "server-tick"}],
            "configurations": [
                {"id": "baseline", "domains": ["server-tick"]},
                {"id": "candidate", "domains": ["server-tick"]},
                {
                    "id": "cross-domain-combination",
                    "domains": ["server-tick", "network"],
                    "requires_explicit_interaction": True,
                },
            ],
        }
        _, default_ids = select_workloads(matrix, "ticks")
        _, opted_in_ids = select_workloads(matrix, "ticks", include_interactions=True)
        self.assertEqual(default_ids, ["baseline", "candidate"])
        self.assertEqual(
            opted_in_ids,
            ["baseline", "candidate", "cross-domain-combination"],
        )
    def test_invalid_repetitions(self):
        with self.assertRaises(ValueError):
            build_schedule(["a"], 0, 1)


if __name__ == "__main__":
    unittest.main()
