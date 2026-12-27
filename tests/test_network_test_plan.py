import json
import unittest
from pathlib import Path


PLAN = json.loads(
    (Path(__file__).resolve().parents[1] / "configs" / "network-test-plan.json")
    .read_text(encoding="utf-8")
)


class NetworkTestPlanTests(unittest.TestCase):
    def test_run_count_and_workflow_partition(self):
        self.assertEqual(PLAN["client_levels"], [1, 5, 10])
        self.assertEqual(PLAN["paired_blocks_per_level"], 8)
        self.assertEqual(PLAN["observations_per_level"], 16)
        self.assertEqual(PLAN["total_observations"], 48)
        self.assertTrue(PLAN["separate_workflow_per_client_level"])

    def test_warmup_and_measurement_windows_are_fixed(self):
        params = PLAN["parameters"]
        self.assertEqual(params["warmup_seconds"], 300)
        self.assertEqual(params["warmup_window_seconds"], 30)
        self.assertEqual(params["measurement_seconds"], 180)
        self.assertFalse(params["jfr_enabled"])
        self.assertFalse(params["packet_capture_enabled"])

    def test_required_actions_have_completion_counters(self):
        actions = PLAN["client_action_mix"]
        self.assertEqual(len(actions), 3)
        self.assertTrue(all(action.get("required_counter") for action in actions))
        self.assertIn("RTT is measured from protocol-level keepalive request/response samples",
                      PLAN["validity_rules"])


if __name__ == "__main__":
    unittest.main()
