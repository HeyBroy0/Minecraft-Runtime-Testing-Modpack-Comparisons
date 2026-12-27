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
