import json
import unittest
from pathlib import Path

from scripts.parallel_campaign_schedule import expand_conditions, summarize

ROOT = Path(__file__).resolve().parents[1]


class ParallelCampaignScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / "configs/parallel-mod-campaign-plan.json").read_text(encoding="utf-8"))

    def test_campaign_contains_exactly_eight_requested_workloads(self):
        self.assertEqual(
            [len(family["workloads"]) for family in self.plan["campaign_families"]],
            [2, 2, 2, 2],
        )
        self.assertEqual(summarize(self.plan)["campaign_workload_count"], 8)

    def test_full_three_profile_design_run_count_and_estimate(self):
        report = summarize(self.plan)["full_profile_design"]
        self.assertEqual(report["conditions"], 63)
        self.assertEqual(report["paired_comparisons"], 504)
        self.assertEqual(report["observations"], 1008)
        self.assertEqual(report["estimated_serial_hours"], 134.4)

    def test_standard_runner_only_run_count_and_estimate(self):
        report = summarize(self.plan)["4_vcpu_only_design"]
        self.assertEqual(report["conditions"], 27)
        self.assertEqual(report["paired_comparisons"], 216)
        self.assertEqual(report["observations"], 432)
        self.assertEqual(report["estimated_serial_hours"], 57.6)

    def test_twelve_workers_are_on_sixteen_vcpu_runner(self):
        profile = self.plan["runner_profiles"]["16-vcpu"]
        self.assertEqual(profile["vcpus"], 16)
        self.assertIn(12, profile["mod_worker_counts"])
        self.assertIn("not a 12-vCPU", profile["note"])


if __name__ == "__main__":
    unittest.main()
