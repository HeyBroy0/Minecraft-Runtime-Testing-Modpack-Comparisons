#!/usr/bin/env python3
"""Render a human-readable benchmark report without hiding raw JSON precision."""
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


def render(report):
    lines = [
        "# Benchmark analysis",
        "",
        f"- Baseline configuration: `{report.get('baseline_config', 'unknown')}`",
        f"- Attempted runs: {report.get('attempted_run_count', 0)}",
        f"- Valid runs: {report.get('valid_run_count', 0)}",
        f"- Invalid runs: {report.get('invalid_run_count', 0)}",
        "",
        "## Per-configuration measurements",
        "",
        "| Configuration | Metric | n | Median | Mean | Sample SD | MAD | Min | Max |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for config, details in sorted(report.get("configurations", {}).items()):
        for metric, stats in sorted(details.get("metrics", {}).items()):
            lines.append(
                f"| {config} | {metric} | {stats.get('n', 0)} | "
                f"{fmt(stats.get('median'))} | {fmt(stats.get('mean'))} | "
                f"{fmt(stats.get('sample_stddev'))} | {fmt(stats.get('mad'))} | "
                f"{fmt(stats.get('min'))} | {fmt(stats.get('max'))} |"
            )
    lines += ["", "## Paired block comparisons", ""]
    paired = report.get("paired_differences", {})
    if not paired:
        lines.append("No paired comparisons were available.")
    for config, metrics in sorted(paired.items()):
        lines += [f"### {config}", ""]
        if not metrics:
            lines.append("No complete block pairs.")
            lines.append("")
        for metric, stats in sorted(metrics.items()):
            lines += [
                f"**{metric}** — {stats.get('paired_blocks', 0)} paired blocks; "
                f"median difference {fmt(stats.get('median_candidate_minus_baseline'))}; "
                f"median percentage change {fmt(stats.get('median_percent_change_vs_baseline'))}%.",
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
        lines += ["## Invalid-run reasons", ""]
        lines += [f"- {reason}: {count}" for reason, count in sorted(invalid.items())]
        lines.append("")
    lines += [
        "## Precision note",
        "",
        "Values are displayed to six decimal places where applicable. Decimal display precision is not "
        "the same as instrument accuracy. For the tick-sprint scenario, MSPT is calculated as 1000 "
        "divided by the integer ticks-per-second value emitted by the server; the server's two-decimal "
        "MSPT text is retained separately for audit. Other timing and resource metrics are reported at "
        "the precision available from host/runtime counters.",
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
