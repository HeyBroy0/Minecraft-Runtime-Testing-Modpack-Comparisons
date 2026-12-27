import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dispatch-reliability-study.py"
SPEC = importlib.util.spec_from_file_location("dispatch_reliability_study", SCRIPT)
dispatcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dispatcher)


class ReliabilityDispatcherTests(unittest.TestCase):
    def test_tick_count_parser_sorts_and_deduplicates(self):
        self.assertEqual(dispatcher.parse_tick_counts("50000,10000,25000"), [10000, 25000, 50000])
        with self.assertRaises(Exception):
            dispatcher.parse_tick_counts("10000")
        with self.assertRaises(Exception):
            dispatcher.parse_tick_counts("10000,10000")

    def test_dispatch_always_disables_jfr(self):
        args = dispatcher.build_parser().parse_args([])
        command = dispatcher.dispatch_command(args)
        self.assertIn("enable_jfr=false", command)
        self.assertIn("tick_counts=10000,25000,50000", command)
        self.assertIn("repetitions=12", command)

    def test_scenario_is_selectable_for_workload_validation(self):
        args = dispatcher.build_parser().parse_args(["--scenario", "redstone-clock"])
        self.assertEqual(args.scenario, "redstone-clock")


if __name__ == "__main__":
    unittest.main()
