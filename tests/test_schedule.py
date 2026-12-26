import unittest
from scripts.schedule import build_schedule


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

    def test_invalid_repetitions(self):
        with self.assertRaises(ValueError):
            build_schedule(["a"], 0, 1)


if __name__ == "__main__":
    unittest.main()
