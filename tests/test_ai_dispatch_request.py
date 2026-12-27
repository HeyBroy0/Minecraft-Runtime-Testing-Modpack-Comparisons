import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ai-dispatch-request.py"
SPEC = importlib.util.spec_from_file_location("ai_dispatch_request", SCRIPT)
dispatcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dispatcher)


class AiDispatchRequestTests(unittest.TestCase):
    def write_request(self, payload):
        temp = tempfile.TemporaryDirectory()
        path = Path(temp.name) / "request.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.addCleanup(temp.cleanup)
        return path

    def test_multi_workload_request_normalizes_values_and_selects_build_inputs(self):
        path = self.write_request({
            "workflow": "multi-workload", "campaign": "suite-vs-gluon",
            "workloads": "chunk-generation,tick-sprint", "repetitions": 4,
            "seed": 17, "world_seed": "-42",
        })
        request = dispatcher.load_request(path, "multi-workload")
        env = dispatcher.environment_for(request)
        self.assertEqual(request["workloads"], "chunk-generation,tick-sprint")
        self.assertEqual(env["MCRT_BUILD_CONFIG"], "configs/server-build-suite.json")
        self.assertEqual(env["MCRT_TEMPLATE_MATRIX"], "configs/server-matrix-suite.json")
        self.assertEqual(env["MCRT_WORLD_SEED"], "-42")

    def test_reliability_request_sorts_tick_counts_and_preserves_jfr_switch(self):
        path = self.write_request({
            "workflow": "reliability-study", "campaign": "lithium-vs-gluon",
            "scenario": "tick-sprint", "tick_counts": "50000,10000,25000",
            "repetitions": 12, "seed": 20261228, "world_seed": 20261228,
            "enable_jfr": False,
        })
        request = dispatcher.load_request(path, "reliability-study")
        env = dispatcher.environment_for(request)
        self.assertEqual(request["tick_counts"], "10000,25000,50000")
        self.assertEqual(env["MCRT_ENABLE_JFR"], "false")
        self.assertEqual(env["MCRT_BUILD_CONFIG"], "configs/server-build-gluon.json")


    def test_mod_variability_sweep_selects_individual_mod_build_config(self):
        path = self.write_request({
            "workflow": "reliability-study", "campaign": "mod-variability-sweep",
            "scenario": "redstone-clock", "tick_counts": "50000,10000,25000",
            "repetitions": 12, "seed": 2026122703, "world_seed": "20261228",
            "enable_jfr": False,
        })
        request = dispatcher.load_request(path, "reliability-study")
        env = dispatcher.environment_for(request)
        self.assertEqual(request["tick_counts"], "10000,25000,50000")
        self.assertEqual(env["MCRT_BUILD_CONFIG"], "configs/server-build-mod-variability.json")
        self.assertEqual(env["MCRT_TEMPLATE_MATRIX"], "configs/server-matrix-suite.json")
        self.assertEqual(env["MCRT_ENABLE_JFR"], "false")

    def test_exact_field_set_and_workflow_kind_are_required(self):
        payload = {
            "workflow": "multi-workload", "campaign": "lithium-vs-gluon",
            "workloads": "all", "repetitions": 3, "seed": 1, "world_seed": "1",
            "extra": "not-allowed",
        }
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(payload), "multi-workload")
        payload.pop("extra")
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(payload), "reliability-study")

    def test_repetitions_and_seeds_are_bounded_integers(self):
        base = {
            "workflow": "multi-workload", "campaign": "lithium-vs-gluon",
            "workloads": "all", "repetitions": 2, "seed": 1, "world_seed": "1",
        }
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(base), "multi-workload")
        base["repetitions"] = True
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(base), "multi-workload")

    def test_unknown_duplicate_or_malformed_workloads_are_rejected(self):
        for workloads in ("nope", "tick-sprint,tick-sprint", "tick-sprint,,entity-ai"):
            payload = {
                "workflow": "multi-workload", "campaign": "lithium-vs-gluon",
                "workloads": workloads, "repetitions": 3, "seed": 1, "world_seed": "1",
            }
            with self.subTest(workloads=workloads), self.assertRaises(ValueError):
                dispatcher.load_request(self.write_request(payload), "multi-workload")

    def test_reliability_tick_counts_require_two_distinct_positive_values(self):
        base = {
            "workflow": "reliability-study", "campaign": "lithium-vs-gluon",
            "scenario": "tick-sprint", "tick_counts": "10000,10000",
            "repetitions": 3, "seed": 1, "world_seed": "1", "enable_jfr": False,
        }
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(base), "reliability-study")
        base["tick_counts"] = "10000"
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(base), "reliability-study")

    def test_jfr_must_be_a_json_boolean(self):
        payload = {
            "workflow": "reliability-study", "campaign": "lithium-vs-gluon",
            "scenario": "tick-sprint", "tick_counts": "10000,25000",
            "repetitions": 3, "seed": 1, "world_seed": "1", "enable_jfr": "false",
        }
        with self.assertRaises(ValueError):
            dispatcher.load_request(self.write_request(payload), "reliability-study")


if __name__ == "__main__":
    unittest.main()
