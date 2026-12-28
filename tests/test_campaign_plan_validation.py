import copy
import json
import unittest
from pathlib import Path

from scripts.validate_campaign_plan import validate_campaign_plan


ROOT = Path(__file__).resolve().parents[1]


class CampaignPlanValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads(
            (ROOT / "configs" / "cpu-scaling-campaign-plan.json").read_text(encoding="utf-8")
        )

    def test_checked_in_pins_and_all_twelve_worker_overlays_validate(self):
        self.assertEqual(validate_campaign_plan(self.plan, ROOT), [])

    def test_rejects_wrong_pinned_version(self):
        changed = copy.deepcopy(self.plan)
        changed["runtime_overlay_specs"]["c2me-cold-generation"]["1"]["expected_version"] = "latest"
        errors = validate_campaign_plan(changed, ROOT)
        self.assertTrue(any("incorrect pinned Fabric mod version" in item for item in errors))

    def test_rejects_worker_overlay_level_mismatch(self):
        changed = copy.deepcopy(self.plan)
        changed["runtime_overlay_specs"]["async-entity-ai"]["3"]["worker_count"] = 2
        errors = validate_campaign_plan(changed, ROOT)
        self.assertTrue(any("worker_count does not match" in item for item in errors))

    def test_random_tick_enablement_is_isolated_from_entity_ai(self):
        changed = copy.deepcopy(self.plan)
        changed["runtime_overlay_specs"]["async-entity-ai"]["2"]["settings"]["enableAsyncRandomTicks"] = True
        errors = validate_campaign_plan(changed, ROOT)
        self.assertTrue(any("random-tick setting is not isolated" in item for item in errors))

    def test_all_workload_gates_remain_blocked_until_bridge_exists(self):
        changed = copy.deepcopy(self.plan)
        changed["workloads"][0]["runtime_status"] = "ready"
        errors = validate_campaign_plan(changed, ROOT)
        self.assertTrue(any("must remain blocked" in item for item in errors))

    def test_redstone_cannot_claim_implemented_without_activation_emitter(self):
        changed = copy.deepcopy(self.plan)
        changed["workload_completion_contracts"]["redstone"]["status"] = "implemented"
        errors = validate_campaign_plan(changed, ROOT)
        self.assertTrue(any("redstone must remain blocked" in item for item in errors))

    def test_all_six_worker_levels_validate_for_each_workload(self):
        for group in self.plan["runtime_overlay_specs"].values():
            self.assertEqual(set(group) - {"modrinth_version_id"}, {"1", "2", "3", "4", "8", "12"})
        self.assertEqual(validate_campaign_plan(self.plan, ROOT), [])


if __name__ == "__main__":
    unittest.main()
