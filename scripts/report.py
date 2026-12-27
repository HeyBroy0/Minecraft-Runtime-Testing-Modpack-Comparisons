#!/usr/bin/env python3
"""Render a human-readable multi-workload benchmark report."""
import argparse
import json
from pathlib import Path


def fmt(value):
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return f"{value:.6f}"
    return str(value)


def append_measurements(lines, report):
    lines += [
        "| Configuration | Metric | n | Median | Mean | Sample SD | MAD | CV (%) | Min | Max |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for config, details in sorted(report.get("configurations", {}).items()):
        for metric, stats in sorted(details.get("metrics", {}).items()):
            lines.append(
                f"| {config} | {metric} | {stats.get('n', 0)} | "
                f"{fmt(stats.get('median'))} | {fmt(stats.get('mean'))} | "
                f"{fmt(stats.get('sample_stddev'))} | {fmt(stats.get('mad'))} | "
                f"{fmt(stats.get('coefficient_of_variation_percent'))} | "
                f"{fmt(stats.get('min'))} | {fmt(stats.get('max'))} |"
            )
    lines += ["", "### Paired block comparisons", ""]
    paired = report.get("paired_differences", {})
    if not paired:
        lines.append("No paired comparisons were available.")
    for config, metrics in sorted(paired.items()):
        lines += [f"#### {config}", ""]
        if not metrics:
            lines += ["No complete block pairs.", ""]
        for metric, stats in sorted(metrics.items()):
            lines += [
                f"**{metric}** — {stats.get('paired_blocks', 0)} paired blocks; "
                f"median difference {fmt(stats.get('median_candidate_minus_baseline'))}; "
                f"paired-difference SD {fmt(stats.get('sample_stddev_difference'))}; "
                f"paired-difference MAD {fmt(stats.get('median_absolute_deviation'))}; "
                f"median percentage change {fmt(stats.get('median_percent_change_vs_baseline'))}%; "
                f"percentage-change SD {fmt(stats.get('sample_stddev_percent_change'))}; "
                f"percentage-change MAD {fmt(stats.get('mad_percent_change'))}.",
                "",
                "| Block | Baseline | Candidate | Difference | Change (%) |",
                "|---:|---:|---:|---:|---:|",
            ]
            for row in stats.get("block_observations", []):
                lines.append(
                    f"| {row.get('block')} | {fmt(row.get('baseline'))} | "
                    f"{fmt(row.get('candidate'))} | {fmt(row.get('candidate_minus_baseline'))} | "
                    f"{fmt(row.get('percent_change_vs_baseline'))} |"
                )
            lines.append("")
    invalid = report.get("invalid_reason_counts", {})
    if invalid:
        lines += ["### Invalid-run reasons", ""]
        lines += [f"- {reason}: {count}" for reason, count in sorted(invalid.items())]
        lines.append("")



def append_diagnostics(lines, diagnostics):
    if not diagnostics:
        return
    lines += [
        "## Automated drift, dependence, resource, and workload diagnostics",
        "",
        diagnostics.get("method", ""),
        "",
        f"- Minimum independent blocks for inferential tests: {diagnostics.get('minimum_inferential_blocks', 'n/a')}",
        f"- Multiple-testing policy: {diagnostics.get('fdr', 'n/a')}",
        "",
    ]
    host = diagnostics.get("host_fingerprint") or {}
    if host:
        lines += ["### Runner fingerprint", ""]
        for key in ("runner_os", "os", "kernel", "cpu_model", "logical_cpu_count",
                    "total_memory_bytes", "java_version", "github_runner"):
            if host.get(key) is not None:
                lines.append(f"- {key}: {host[key]}")
        lines.append("")

    for workload, item in sorted(diagnostics.get("workloads", {}).items()):
        lines += [f"### {workload}", ""]
        metric = item.get("primary_metric")
        lines.append(f"- Preselected primary metric: {metric}" if metric else
                     "- Primary metric: not available; inferential outcome tests suppressed")
        if item.get("primary_metric_note"):
            lines.append(f"- Metric interpretation: {item['primary_metric_note']}")
        work = item.get("work_equivalence") or {}
        counts = work.get("run_check_counts") or {}
        lines.append(
            "- Declared work checks: "
            f"{counts.get('equivalent', 0)} equivalent, {counts.get('failed', 0)} failed, "
            f"{counts.get('unverified', 0)} unverified; complete randomized blocks equivalent: "
            f"{work.get('all_complete_blocks_equivalent')}"
        )
        lines.append(f"- Work-equivalence scope: {work.get('interpretation', '')}")
        lines.append(f"- Complete blocks used for inference: {item.get('complete_blocks_used', 0)}; incomplete blocks excluded: {item.get('incomplete_blocks_excluded', 0)}")
        lines.append("")

        warmup = item.get("warmup") or {}
        warmup_configs = warmup.get("by_configuration") or {}
        lines += ["**Warm-up convergence and readiness**", ""]
        if warmup_configs:
            lines += [
                "| Configuration | Instrumented | Stabilized | Not stabilized | Queue checked | Median time to steady state (s) | Work in first 60 s | Work in first 300 s |",
                "|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
            for config, stats in sorted(warmup_configs.items()):
                lines.append(
                    f"| {config} | {stats.get('instrumented_runs', 0)} | "
                    f"{stats.get('stabilized_runs', 0)} | {stats.get('not_stabilized_runs', 0)} | "
                    f"{stats.get('queue_depth_checked_runs', 0)} | "
                    f"{fmt(stats.get('median_time_to_steady_state_seconds'))} | "
                    f"{fmt(stats.get('median_work_first_60_seconds'))} | "
                    f"{fmt(stats.get('median_work_first_300_seconds'))} |"
                )
            lines += ["", warmup.get("stability_rule", ""), ""]
        else:
            lines += [
                "No warm-up windows were recorded. Warm-up metrics are not inferred from startup time or server-ready markers.",
                "",
            ]

        order = item.get("block_order_drift") or {}
        lines += ["**Block-order / temporal drift**", "",
                  f"- Status: {order.get('status', 'not tested')}",
                  f"- Kendall tau-b across block order: {fmt(order.get('kendall_tau_b'))}; "
                  f"permutation p: {fmt(order.get('p_value'))}; campaign-wide BH q: {fmt(order.get('q_value_bh_across_campaign_family'))}",
                  f"- Theil-Sen slope: {fmt(order.get('percent_cost_change_per_block'))}% cost per block "
                  f"(log-cost slope {fmt(order.get('theil_sen_log_cost_per_block'))}); "
                  f"bootstrap 95% CI (log scale): {order.get('bootstrap_95_ci_log_slope')}",
                  ""]
        elapsed = order.get("elapsed_time_slope") or {}
        minutes = elapsed.get("elapsed_minutes") or []
        span = max(minutes) if minutes else None
        lines += ["**Elapsed-time trend**", "",
                  f"- Blocks with usable timestamps: {elapsed.get('blocks_with_timestamps', 0)}; "
                  f"elapsed span: {fmt(span)} minutes",
                  f"- Descriptive Theil-Sen estimate: {fmt(elapsed.get('percent_cost_change_per_hour'))}% cost/hour; "
                  f"log-cost/hour slope: {fmt(elapsed.get('theil_sen_log_cost_per_hour'))}; "
                  f"bootstrap 95% CI: {elapsed.get('bootstrap_95_ci_log_cost_per_hour')}",
                  "- Elapsed-time slope describes the same temporal sequence; it is not an additional independent significance test.",
                  ""]

        position = item.get("block_position_effect") or {}
        lines += ["**Within-block position effect**", "",
                  f"- Status: {position.get('status', 'not tested')}; blocks: {position.get('blocks', 0)}; "
                  f"mean within-block Spearman rho: {fmt(position.get('mean_within_block_spearman_rho'))}; "
                  f"randomization p: {fmt(position.get('p_value'))}; BH q: {fmt(position.get('q_value_bh_across_campaign_family'))}",
                  ""]
        acf = item.get("autocorrelation") or {}
        lines += ["**Block-level autocorrelation**", "",
                  f"- Status: {acf.get('status', 'not tested')}; ACF lags 1-3: {acf.get('acf_lags_1_to_3', [])}; "
                  f"Ljung-Box Q: {fmt(acf.get('ljung_box_q'))}; df: {acf.get('degrees_of_freedom', 'n/a')}; "
                  f"p: {fmt(acf.get('p_value'))}; BH q: {fmt(acf.get('q_value_bh_across_campaign_family'))}",
                  ""]

        config_trends = item.get("configuration_trends") or []
        if config_trends:
            lines += ["**Configuration-specific trends**", "",
                      "| Configuration | Blocks | Kendall tau-b | p | Campaign BH q | Status |",
                      "|---|---:|---:|---:|---:|---|"]
            for row in config_trends:
                lines.append(f"| {row.get('configuration')} | {row.get('blocks')} | "
                             f"{fmt(row.get('kendall_tau_b'))} | {fmt(row.get('p_value'))} | "
                             f"{fmt(row.get('q_value_bh_across_campaign_family'))} | {row.get('status')} |")
            lines.append("")

        resources = item.get("host_resource_summary") or {}
        if resources:
            lines += ["**Host-resource summary**", "",
                      "| Resource metric | n | Min | Median | Max | Non-zero runs | Distinct values |",
                      "|---|---:|---:|---:|---:|---:|---:|"]
            for key, row in sorted(resources.items()):
                lines.append(f"| {key} | {row.get('n_runs')} | {fmt(row.get('min'))} | "
                             f"{fmt(row.get('median'))} | {fmt(row.get('max'))} | "
                             f"{row.get('nonzero_runs')} | {row.get('distinct_values')} |")
            lines.append("")

        trends = item.get("host_resource_trends") or []
        if trends:
            lines += ["**Host-resource time trends**", "",
                      "| Resource | Blocks | Kendall tau-b | p | Campaign BH q |",
                      "|---|---:|---:|---:|---:|"]
            for row in trends:
                lines.append(f"| {row.get('metric')} | {row.get('blocks')} | "
                             f"{fmt(row.get('kendall_tau_b'))} | {fmt(row.get('p_value'))} | "
                             f"{fmt(row.get('q_value_bh_across_campaign_family'))} |")
            lines.append("")

        associations = item.get("resource_performance_associations") or []
        if associations:
            lines += ["**Exploratory resource/performance associations**", "",
                      "| Resource | Blocks | Kendall tau-b | p | BH q |",
                      "|---|---:|---:|---:|---:|"]
            for row in associations:
                lines.append(f"| {row.get('resource_metric')} | {row.get('blocks')} | "
                             f"{fmt(row.get('kendall_tau_b'))} | {fmt(row.get('p_value'))} | "
                             f"{fmt(row.get('q_value_bh_across_campaign_family'))} |")
            lines.append("")
        lines += ["**Diagnostic cautions**", ""]
        lines += [f"- {warning}" for warning in item.get("caveats", [])]
        lines.append("")


def render(report):
    lines = [
        "# Benchmark analysis",
        "",
        f"- Baseline configuration: `{report.get('baseline_config', 'unknown')}`",
        f"- Attempted runs: {report.get('attempted_run_count', 0)}",
        f"- Valid runs: {report.get('valid_run_count', 0)}",
        f"- Invalid runs: {report.get('invalid_run_count', 0)}",
    ]

    execution = report.get("execution_summary") or {}
    if execution:
        lines += [
            f"- Workloads: {', '.join(execution.get('workload_ids', []))}",
            f"- Blocks: {execution.get('repetitions', 'n/a')}",
            f"- Planned server runs: {execution.get('planned_runs', 'n/a')}",
            f"- Benchmark execution-loop time: {fmt(execution.get('elapsed_seconds'))} seconds",
        ]

    timing = report.get("runner_timing") or {}
    if timing:
        lines += [
            "",
            "## Runner time and timeout headroom",
            "",
            f"- Workflow time at timing capture: {fmt(timing.get('workflow_elapsed_seconds'))} seconds",
            f"- Execution-loop time: {fmt(timing.get('execution_elapsed_seconds'))} seconds",
            f"- Configured workflow timeout: {fmt(timing.get('timeout_seconds'))} seconds",
            f"- Remaining timeout at capture: {fmt(timing.get('remaining_timeout_seconds'))} seconds",
            f"- Mean server-run duration: {fmt((timing.get('run_duration_summary') or {}).get('mean_seconds'))} seconds",
            f"- P90 server-run duration: {fmt((timing.get('run_duration_summary') or {}).get('p90_seconds'))} seconds",
            f"- Runs per additional full block: {fmt(timing.get('runs_per_block'))}",
            f"- Estimated additional full blocks at mean duration (10% margin): {fmt(timing.get('estimated_additional_blocks_mean'))}",
            f"- Estimated additional full blocks at P90 duration (10% margin): {fmt(timing.get('estimated_additional_blocks_p90'))}",
            "",
            "These are extrapolations from this runner's observed durations, not guarantees. The P90 estimate is the more conservative planning figure; unusually slow chunk generation or a failed/hung server can change the result.",
        ]

    scenario_reports = report.get("scenario_reports")
    if scenario_reports:
        for workload_id, workload_report in sorted(scenario_reports.items()):
            lines += [
                "",
                f"## Workload: {workload_id}",
                "",
                f"- Valid runs: {workload_report.get('valid_run_count', 0)}",
                f"- Invalid runs: {workload_report.get('invalid_run_count', 0)}",
                "",
            ]
            append_measurements(lines, workload_report)
    else:
        lines += ["", "## Measurements", ""]
        append_measurements(lines, report)

    append_diagnostics(lines, report.get("diagnostics"))

    lines += [
        "## Precision note",
        "",
        "Values are displayed to six decimal places where applicable. Decimal display precision is not "
        "the same as instrument accuracy. For tick-sprint-derived MSPT, the source TPS value is an integer "
        "and MSPT is calculated as 1000 divided by that value. Workload setup time, benchmark-command time, "
        "server startup time, process CPU, peak RSS, and runner wall time are recorded separately.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--output", default="analysis.md")
    args = parser.parse_args()
    report = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    rendered = render(report)
    Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
