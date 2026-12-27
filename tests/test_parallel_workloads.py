import json
import unittest
from pathlib import Path


SPEC = json.loads(
    (Path(__file__).resolve().parents[1] / "configs" / "parallel-workload-designs.json")
    .read_text(encoding="utf-8")
)


class ParallelWorkloadDesignTests(unittest.TestCase):
    def test_common_runner_and_warmup_budget_are_declared(self):
        common = SPEC["common"]
        self.assertEqual(common["runner_vcpus"], 4)
        self.assertGreaterEqual(common["paired_blocks"], 8)
        self.assertEqual(common["warmup"]["duration_seconds"], 300)
        self.assertEqual(common["warmup"]["window_seconds"], 30)
        self.assertEqual(common["steady_state_measurement_seconds"], 120)

    def test_worldthreader_fixed_total_and_per_dimension_arithmetic(self):
        by_id = {item["id"]: item for item in SPEC["workloads"]}
        fixed_total = by_id["worldthreader-fixed-total-work"]
        self.assertEqual(fixed_total["levels"], [1, 2, 3])
        self.assertTrue(all(
            count * int(level) == fixed_total["total_entities"]
            for level, count in fixed_total["entities_per_dimension_by_level"].items()
        ))
        fixed_per_dimension = by_id["worldthreader-fixed-work-per-dimension"]
        self.assertTrue(all(
            count == fixed_per_dimension["entities_per_dimension"] * int(level)
            for level, count in fixed_per_dimension["total_entities_by_level"].items()
        ))
        self.assertNotIn("worker_threads", fixed_total)

    def test_fabrolia_levels_are_not_misrepresented_as_cpu_count(self):
        fabrolia = [item for item in SPEC["workloads"] if item["mod"] == "Fabrolia"]
        self.assertEqual(len(fabrolia), 2)
        self.assertTrue(all(item["levels"] == [1, 2, 4, 8] for item in fabrolia))
        self.assertTrue(all("blocked" in item["compatibility"] for item in fabrolia))
        fixed_total = next(item for item in fabrolia if item["work_model"] == "fixed_total")
        self.assertTrue(all(
            count * int(level) == fixed_total["total_entities"]
            for level, count in fixed_total["entities_per_island_by_level"].items()
        ))

    def test_scoped_lighting_workload_is_not_a_general_tick_factor(self):
        lighting = next(item for item in SPEC["workloads"] if item["mod"] == "ScalableLux")
        self.assertEqual(lighting["factor"], "simultaneous_light_update_regions")
        self.assertIn("final_light_state_hash_matches_reference", lighting["required_correctness_checks"])
        self.assertEqual(lighting["mod_version"], "0.3.0-alpha.0.7-fabric-mc26.3")
        self.assertIn("9846025", lighting["compatibility"])


if __name__ == "__main__":
    unittest.main()
