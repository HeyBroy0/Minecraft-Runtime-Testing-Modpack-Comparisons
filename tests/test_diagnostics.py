import unittest

from scripts.diagnostics import bh, diagnose, perm_p, primary_metric, tau, work_equivalence


class DiagnosticsTests(unittest.TestCase):
    def test_kendall_tau_b_and_ties(self):
        self.assertEqual(tau([1, 2, 3], [3, 4, 5]), 1.0)
        self.assertAlmostEqual(tau([1, 1, 2], [1, 2, 3]), 0.8164965809)

    def test_permutation_is_deterministic_and_bounded(self):
        observed = tau([1, 2, 3], [1, 2, 3])
        one = perm_p(observed, [1, 2, 3], lambda y: tau([1, 2, 3], y), 42)
        two = perm_p(observed, [1, 2, 3], lambda y: tau([1, 2, 3], y), 42)
        self.assertEqual(one, two)
        self.assertGreater(one, 0)
        self.assertLessEqual(one, 1)

    def test_benjamini_hochberg(self):
        q = bh([{"p_value": .01}, {"p_value": .04}, {"p_value": .03}])
        self.assertAlmostEqual(q[0], .03)
        self.assertAlmostEqual(q[1], .04)
        self.assertAlmostEqual(q[2], .04)

    def test_work_checks_flag_failed_and_missing(self):
        rows = [
            {"block": 1, "config_id": "base", "workload_parameters": {"ticks": 10},
             "work_checks": [{"metric": "ticks", "expected": 10, "actual": 10, "passed": True}]},
            {"block": 1, "config_id": "candidate", "workload_parameters": {"ticks": 10},
             "work_checks": [{"metric": "ticks", "expected": 10, "actual": 9, "passed": False}]},
            {"block": 2, "config_id": "base", "workload_parameters": {"ticks": 10}, "work_checks": []},
        ]
        result = work_equivalence(rows)
        self.assertEqual(result["run_check_counts"], {"equivalent": 1, "failed": 1, "unverified": 1})
        self.assertFalse(result["all_complete_blocks_equivalent"])

    def test_small_sample_does_not_emit_inferential_p_values(self):
        rows = []
        for block in range(1, 4):
            for position, config in enumerate(("base", "candidate"), start=1):
                rows.append({
                    "run_id": f"{block}-{config}", "scenario_id": "ticks", "config_id": config,
                    "block": block, "position_in_block": position, "valid": True,
                    "started_at": f"2026-12-27T14:0{block}:00+00:00",
                    "metrics": {"average_mspt": 20.0 + block + position},
                    "workload_parameters": {"ticks": 100},
                    "work_checks": [{"metric": "ticks", "expected": 100, "actual": 100, "passed": True}],
                })
        scenario = diagnose(rows, {"logical_cpu_count": 4})["workloads"]["ticks"]
        self.assertNotIn("p_value", scenario["block_order_drift"])
        self.assertNotIn("p_value", scenario["autocorrelation"])
        self.assertEqual(scenario["false_discovery_families"]["block_order"], 0)

    def test_chunk_metric_prefers_direct_completed_chunks(self):
        rows = [{"metrics": {"average_mspt": 3.0,
                             "newly_persisted_chunks_per_wall_second": 4.0,
                             "chunks_completed_per_second": 5.0}}]
        self.assertEqual(primary_metric("chunk-generation", rows)[0], "chunks_completed_per_second")


if __name__ == "__main__":
    unittest.main()
