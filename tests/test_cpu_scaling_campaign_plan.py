import json
import unittest
from pathlib import Path


PLAN = json.loads(
    (Path(__file__).resolve().parents[1] / "configs" / "cpu-scaling-campaign-plan.json")
    .read_text(encoding="utf-8")
)


class CpuScalingCampaignPlanTests(unittest.TestCase):
    def test_worker_groups_are_limited_to_four_vcpus(self):
        groups = PLAN["comparison_groups"]
        self.assertEqual([group["worker_count"] for group in groups], [1, 2, 3, 4])
        self.assertEqual(PLAN["platform"]["runner_vcpus"], 4)

    def test_campaign_workflow_totals_are_consistent(self):
        schedule = PLAN["schedule"]
        self.assertEqual(schedule["observations_per_workload"],
                         schedule["paired_blocks_per_workload"] * schedule["configurations_per_block"])
        self.assertEqual(PLAN["campaign_totals"]["workflows"], 3)
        self.assertEqual(PLAN["campaign_totals"]["total_observations"], 96)
        self.assertEqual(
            PLAN["campaign_totals"]["total_observations"],
            len(PLAN["workloads"]) * schedule["observations_per_workload"],
        )

    def test_mod_versions_and_thread_settings_are_pinned(self):
        workloads = {item["id"]: item for item in PLAN["workloads"]}
        c2me = workloads["c2me-cold-generation"]
        self.assertEqual(c2me["modrinth_version_id"], "JlCCrfKD")
        self.assertEqual(c2me["pool_setting"], "globalExecutorParallelism")
        for workload_id in ("async-entity-ai", "async-random-ticks"):
            async_mod = workloads[workload_id]
            self.assertEqual(async_mod["modrinth_version_id"], "5tXWKEUf")
            self.assertEqual(async_mod["pool_setting"], "maxThreads")

    def test_async_workloads_remain_separate_and_have_direct_counters(self):
        workloads = {item["id"]: item for item in PLAN["workloads"]}
        ai = workloads["async-entity-ai"]
        ticks = workloads["async-random-ticks"]
        self.assertNotEqual(ai["id"], ticks["id"])
        self.assertTrue(any("direct" in check for check in ai["required_correctness_checks"]))
        self.assertTrue(any("direct" in check for check in ticks["required_correctness_checks"]))

    def test_full_five_minute_warmup_and_two_minute_measurement(self):
        warmup = PLAN["warmup"]
        self.assertEqual(warmup["duration_seconds"], 300)
        self.assertEqual(warmup["window_seconds"], 30)
        self.assertEqual(warmup["post_warmup_measurement_seconds"], 120)

    def test_extended_runner_profiles_separate_worker_count_from_vcpu_allocation(self):
        profiles = PLAN["runner_profiles"]
        self.assertEqual(profiles["4-vcpu"]["worker_counts"], [1, 2, 3, 4])
        self.assertEqual(profiles["8-vcpu"]["worker_counts"], [1, 2, 4, 8])
        self.assertEqual(profiles["16-vcpu"]["worker_counts"], [1, 2, 4, 8, 12])
        self.assertIn("not a 12-vCPU", profiles["16-vcpu"]["interpretation"])

    def test_all_worker_overlay_templates_include_extended_sizes(self):
        for group in PLAN["runtime_overlay_specs"].values():
            self.assertEqual(set(group) - {"modrinth_version_id"}, {"1", "2", "3", "4", "8", "12"})
            for workers in (8, 12):
                self.assertEqual(group[str(workers)]["worker_count"], workers)


if __name__ == "__main__":
    unittest.main()
