import unittest

from scripts.warmup_analysis import analyze_warmup_run, derive_warmup_metrics, summarize_warmup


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

    def test_unknown_schema_version_is_rejected(self):
        warmup = stable_warmup()
        warmup["schema_version"] = 99
        self.assertEqual(analyze_warmup_run(warmup)["status"], "invalid_telemetry")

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
