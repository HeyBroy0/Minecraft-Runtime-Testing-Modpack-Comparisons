import unittest

from scripts.warmup_analysis import analyze_warmup_run, derive_warmup_metrics, summarize_warmup
from scripts.analyze import analyze
from scripts.report import append_diagnostics


def stable_warmup():
    windows = []
    for index in range(10):
        windows.append({
            "start_seconds": index * 30,
            "duration_seconds": 30,
            "completed_work": 300,
            "throughput_per_second": 10.0 + (0.1 if index % 2 else -0.1),
            "queue_depth_start": 100 - index * 10,
            "queue_depth_end": 90 - index * 10,
            "active_workers_peak": 4,
        })
    return {
        "schema_version": 1,
        "stable_windows_required": 3,
        "stability_tolerance_fraction": 0.05,
        "windows": windows,
        "steady_state_metrics": {"completed_work_per_second": 11.0, "server_mspt_p95": 18.0},
        "post_warmup_metrics": {"completed_work_per_second": 12.0},
    }


class WarmupAnalysisTests(unittest.TestCase):
    def test_stability_and_work_totals_are_derived(self):
        result = analyze_warmup_run(stable_warmup())
        self.assertEqual(result["status"], "stabilized")
        self.assertEqual(result["stable"]["time_seconds"], 90.0)
        self.assertTrue(result["queue_depth_checked"])
        self.assertEqual(result["work_first_60_seconds"], 600.0)
        self.assertEqual(result["work_first_300_seconds"], 3000.0)

    def test_unknown_schema_version_is_rejected_and_metrics_are_not_derived(self):
        warmup = stable_warmup()
        warmup["schema_version"] = 99
        self.assertEqual(analyze_warmup_run(warmup)["status"], "invalid_telemetry")
        self.assertEqual(derive_warmup_metrics(warmup), {})

    def test_queue_growth_prevents_convergence(self):
        warmup = stable_warmup()
        for index, window in enumerate(warmup["windows"]):
            window["queue_depth_start"] = index * 10
            window["queue_depth_end"] = (index + 1) * 10
        self.assertEqual(analyze_warmup_run(warmup)["status"], "not_stabilized")

    def test_noncontiguous_windows_are_invalid(self):
        warmup = stable_warmup()
        warmup["windows"][4]["start_seconds"] += 2
        self.assertEqual(analyze_warmup_run(warmup)["status"], "invalid_telemetry")

    def test_derived_warmup_and_post_warmup_metrics_enter_regular_analysis(self):
        metrics = derive_warmup_metrics(stable_warmup())
        self.assertEqual(metrics["warmup_time_to_steady_state_seconds"], 90.0)
        self.assertEqual(metrics["warmup_completed_work_first_60_seconds"], 600.0)
        self.assertEqual(metrics["steady_state_completed_work_per_second"], 11.0)
        self.assertEqual(metrics["post_warmup_completed_work_per_second"], 12.0)


    def test_warmup_metrics_participate_in_paired_analysis_and_report(self):
        rows = []
        for block in range(1, 4):
            for position, config in enumerate(("base", "candidate"), start=1):
                warmup = stable_warmup()
                multiplier = 1.0 if config == "base" else 1.2
                for window in warmup["windows"]:
                    window["completed_work"] *= multiplier
                    window["throughput_per_second"] *= multiplier
                warmup["post_warmup_metrics"] = {
                    "completed_work_per_second": 10.0 * multiplier
                }
                rows.append({
                    "run_id": f"{block}-{config}",
                    "scenario_id": "chunk-warmup",
                    "config_id": config,
                    "block": block,
                    "position_in_block": position,
                    "valid": True,
                    "metrics": {"average_mspt": 20.0 if config == "base" else 18.0},
                    "warmup": warmup,
                })

        report = analyze(rows, "base")
        paired = report["paired_differences"]["candidate"]
        self.assertEqual(paired["warmup_completed_work_first_60_seconds"]["paired_blocks"], 3)
        self.assertAlmostEqual(
            paired["warmup_completed_work_first_60_seconds"]["median_candidate_minus_baseline"],
            120.0,
        )
        summary = report["diagnostics"]["workloads"]["chunk-warmup"]["warmup"]
        self.assertEqual(summary["by_configuration"]["base"]["stabilized_runs"], 3)
        self.assertEqual(summary["by_configuration"]["candidate"]["stabilized_runs"], 3)
        lines = []
        append_diagnostics(lines, report["diagnostics"])
        rendered = "\\n".join(lines)
        self.assertIn("Warm-up convergence and readiness", rendered)
        self.assertIn("base", rendered)
        self.assertIn("candidate", rendered)

    def test_summary_keeps_configurations_separate(self):
        rows = [
            {"config_id": "base", "valid": True, "warmup": stable_warmup()},
            {"config_id": "candidate", "valid": True, "warmup": stable_warmup()},
            {"config_id": "candidate", "valid": True},
        ]
        summary = summarize_warmup(rows)
        self.assertEqual(summary["by_configuration"]["base"]["stabilized_runs"], 1)
        self.assertEqual(summary["by_configuration"]["candidate"]["not_instrumented_runs"], 1)


if __name__ == "__main__":
    unittest.main()
