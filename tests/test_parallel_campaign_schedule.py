import json
import unittest
from pathlib import Path
from scripts.parallel_campaign_schedule import expand_conditions, summarize

ROOT = Path(__file__).resolve().parents[1]

class ParallelCampaignScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / "configs/parallel-mod-campaign-plan.json").read_text())

    def test_exact_eight_workloads_and_full_design_run_count(self):
        self.assertEqual(sum(len(f["workloads"]) for f in self.plan["campaign_families"]), 8)
        self.assertEqual(len(expand_conditions(self.plan)), 63)
        self.assertEqual(summarize(self.plan)["full_profile_design"]["observations"], 1008)

    def test_standard_runner_only_run_count(self):
        self.assertEqual(len(expand_conditions(self.plan, "4-vcpu")), 27)
        self.assertEqual(summarize(self.plan)["4_vcpu_only_design"]["observations"], 432)

    def test_12_workers_are_assigned_to_16_vcpu_profile(self):
        profile = self.plan["runner_profiles"]["16-vcpu"]
        self.assertEqual(profile["vcpus"], 16)
        self.assertEqual(max(profile["mod_worker_counts"]), 12)
        self.assertIn("not a 12-vCPU", profile["note"])

if __name__ == "__main__":
    unittest.main()
