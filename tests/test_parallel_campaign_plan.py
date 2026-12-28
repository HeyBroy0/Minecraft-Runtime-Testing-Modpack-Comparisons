import copy
import json
import unittest
from pathlib import Path

from scripts.validate_parallel_campaign_plan import validate_plan
from scripts.validate_modpack_lock import validate_lock

ROOT = Path(__file__).resolve().parents[1]


class ParallelCampaignPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / "configs" / "parallel-mod-campaign-plan.json").read_text(encoding="utf-8"))

    def test_requested_families_and_workloads_are_present(self):
        families = {row["id"]: row for row in self.plan["campaign_families"]}
        self.assertEqual(set(families), {"c2me", "async", "worldthreader", "scalablelux"})
        self.assertEqual({row["id"] for row in families["c2me"]["workloads"]}, {"c2me-cold-generation", "c2me-chunk-loading"})
        self.assertEqual({row["id"] for row in families["async"]["workloads"]}, {"async-entity-ai", "async-random-ticks"})
        self.assertEqual({row["id"] for row in families["worldthreader"]["workloads"]},
                         {"worldthreader-multidimension-entity-block", "worldthreader-fixed-work-models"})
        self.assertEqual(sum(len(family["workloads"]) for family in families.values()), 8)
        self.assertEqual(sum(len(family["workloads"]) for family in families.values()), 8)
        self.assertEqual({row["id"] for row in families["scalablelux"]["workloads"]},
                         {"scalablelux-light-transitions", "scalablelux-lighting-worldgen-interaction"})

    def test_runner_profiles_do_not_confuse_worker_count_with_vcpu_count(self):
        profiles = self.plan["runner_profiles"]
        self.assertEqual(profiles["4-vcpu"]["mod_worker_counts"], [1, 2, 4])
        self.assertEqual(profiles["8-vcpu"]["mod_worker_counts"], [1, 2, 4, 8])
        self.assertEqual(profiles["16-vcpu"]["mod_worker_counts"], [1, 2, 4, 8, 12])
        self.assertIn("not a 12-vCPU", profiles["16-vcpu"]["note"])
        self.assertEqual(validate_plan(self.plan), [])

    def test_every_workload_has_direct_counter_correctness_and_hash_contracts(self):
        for family in self.plan["campaign_families"]:
            for workload in family["workloads"]:
                self.assertTrue(workload["required_counters"])
                self.assertTrue(workload["correctness_checks"])
                self.assertTrue(workload["required_hashes"])

    def test_plan_cannot_claim_execution_ready_while_blockers_remain(self):
        changed = copy.deepcopy(self.plan)
        changed["execution_ready"] = True
        self.assertTrue(any("execution_ready cannot be true" in error for error in validate_plan(changed)))

    def test_missing_work_counter_contract_is_rejected(self):
        changed = copy.deepcopy(self.plan)
        changed["campaign_families"][0]["workloads"][0]["required_counters"] = []
        self.assertTrue(any("required_counters" in error for error in validate_plan(changed)))


class ModpackLockTests(unittest.TestCase):
    def test_rejects_user_blocked_krypton(self):
        lock = {
            "schema_version": 1, "minecraft_version": "26.3", "loader": "fabric", "loader_version": "0.20.1",
            "java_major": 25, "source_pack_sha256": "a" * 64,
            "mods": [{
                "mod_id": "krypton", "name": "Krypton", "version": "0.3.2", "filename": "krypton.jar",
                "sha256": "b" * 64, "side": "server", "source": "modrinth",
                "project_id": "fQEb0iXm", "version_id": "UugdIYJw"
            }]
        }
        self.assertTrue(any("Krypton" in error for error in validate_lock(lock)))

    def test_accepts_an_exact_pinned_modpack_lock_entry(self):
        lock = {
            "schema_version": 1, "minecraft_version": "26.3", "loader": "fabric", "loader_version": "0.20.1",
            "java_major": 25, "source_pack_sha256": "a" * 64,
            "mods": [{
                "mod_id": "fabric-api", "name": "Fabric API", "version": "0.169.4+26.3", "filename": "fabric-api.jar",
                "sha256": "b" * 64, "side": "both", "source": "modrinth",
                "project_id": "P7dR8mSH", "version_id": "wlxCP3za", "required_dependencies": []
            }]
        }
        self.assertEqual(validate_lock(lock), [])


if __name__ == "__main__":
    unittest.main()
