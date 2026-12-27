import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dispatch-benchmark.py"
SPEC = importlib.util.spec_from_file_location("dispatch_benchmark", SCRIPT)
dispatcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dispatcher)


class BenchmarkDispatcherTests(unittest.TestCase):
    def test_workload_selector_accepts_single_and_multiple_workloads(self):
        self.assertEqual(dispatcher.parse_workloads("redstone-clock"), "redstone-clock")
        self.assertEqual(
            dispatcher.parse_workloads("tick-sprint,entity-ai"),
            "tick-sprint,entity-ai",
        )
        self.assertEqual(dispatcher.parse_workloads("ALL"), "all")

    def test_workload_selector_rejects_unknown_or_duplicate_ids(self):
        with self.assertRaises(Exception):
            dispatcher.parse_workloads("not-a-workload")
        with self.assertRaises(Exception):
            dispatcher.parse_workloads("redstone-clock,redstone-clock")

    def test_default_is_a_six_block_redstone_retest(self):
        args = dispatcher.build_parser().parse_args([])
        self.assertEqual(args.workloads, "redstone-clock")
        self.assertEqual(args.repetitions, 6)


if __name__ == "__main__":
    unittest.main()
