#!/usr/bin/env python3
"""Analyze how sprint length and independent randomized blocks affect precision."""
import argparse
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path


def mad(values):
    if not values:
        return None
    center = statistics.median(values)
    return statistics.median(abs(value - center) for value in values)


def percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def bootstrap_median_interval(values, seed, repetitions=4000):
    """Percentile bootstrap interval for a median; withheld for fewer than 3 pairs."""
    if len(values) < 3:
        return None, None
    rng = random.Random(seed)
    n = len(values)
    medians = [
        statistics.median(rng.choices(values, k=n))
        for _ in range(repetitions)
    ]
    return percentile(medians, 0.025), percentile(medians, 0.975)


def coefficient_of_variation(values):
    if len(values) < 2:
        return None
    mean = statistics.fmean(values)
    if mean == 0:
        return None
    return 100.0 * statistics.stdev(values) / abs(mean)


def load_records(results_dir, metric):
    records = []
    for path in sorted(Path(results_dir).glob("r*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(row, dict) or row.get("valid", True) is not True:
            continue
        metrics = row.get("metrics")
        if not isinstance(metrics, dict):
            continue
        value = metrics.get(metric)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            continue
        params = row.get("workload_parameters") or {}
        ticks = params.get("synthetic_ticks") or metrics.get("synthetic_ticks_requested")
        if not isinstance(ticks, int) or isinstance(ticks, bool) or ticks <= 0:
            continue
        if row.get("block") is None or row.get("config_id") is None:
            continue
        records.append({
            "tick_count": ticks,
            "block": int(row["block"]),
            "config_id": row["config_id"],
            "value": float(value),
            "ticks_per_cpu_second": metrics.get("synthetic_ticks_per_cpu_second"),
            "wall_seconds": metrics.get("benchmark_wall_seconds"),
            "cpu_seconds": metrics.get("benchmark_process_cpu_seconds"),
            "runner_wall_seconds": row.get("runner_elapsed_seconds"),
            "full_process_cpu_seconds": metrics.get("server_process_cpu_seconds"),
            "run_id": row.get("run_id"),
        })
    return records


def paired_observations(records, baseline):
    by_ticks = defaultdict(lambda: defaultdict(dict))
    for row in records:
        by_ticks[row["tick_count"]][row["block"]].setdefault(row["config_id"], []).append(row)
    grouped = {}
    for tick_count, blocks in by_ticks.items():
        observations = []
        config_ids = sorted({
            row["config_id"]
            for block_rows in blocks.values()
            for rows in block_rows.values()
            for row in rows
        })
        worker_time_by_block = {}
        for block, block_configs in blocks.items():
            all_run_rows = [
                rows[0]
                for rows in block_configs.values()
                if len(rows) == 1
            ]
            runner_values = [row.get("runner_wall_seconds") for row in all_run_rows]
            cpu_values = [row.get("full_process_cpu_seconds") for row in all_run_rows]
            complete_block = (
                len(block_configs) == len(config_ids)
                and len(all_run_rows) == len(config_ids)
            )
            worker_time_by_block[block] = {
                "wall_seconds": (
                    sum(runner_values)
                    if complete_block
                    and all(isinstance(value, (int, float)) and value > 0 for value in runner_values)
                    else None
                ),
                "cpu_seconds": (
                    sum(cpu_values)
                    if complete_block
                    and all(isinstance(value, (int, float)) and value > 0 for value in cpu_values)
                    else None
                ),
            }
        candidates = [config for config in config_ids if config != baseline]
        if not candidates:
            continue
        for block, configs in sorted(blocks.items()):
            base_rows = configs.get(baseline, [])
            if len(base_rows) != 1:
                continue
            for candidate in candidates:
                candidate_rows = configs.get(candidate, [])
                if len(candidate_rows) != 1:
                    continue
                base = base_rows[0]
                cand = candidate_rows[0]
                effect = 100.0 * (cand["value"] - base["value"]) / base["value"]
                observations.append({
                    "block": block,
                    "candidate_config": candidate,
                    "baseline_value": base["value"],
                    "candidate_value": cand["value"],
                    "percent_change": effect,
                    "baseline_ticks_per_cpu_second": base["ticks_per_cpu_second"],
                    "candidate_ticks_per_cpu_second": cand["ticks_per_cpu_second"],
                    "baseline_wall_seconds": base["wall_seconds"],
                    "candidate_wall_seconds": cand["wall_seconds"],
                    "baseline_cpu_seconds": base["cpu_seconds"],
                    "candidate_cpu_seconds": cand["cpu_seconds"],
                    "baseline_runner_wall_seconds": base.get("runner_wall_seconds"),
                    "candidate_runner_wall_seconds": cand.get("runner_wall_seconds"),
                    "baseline_full_process_cpu_seconds": base.get("full_process_cpu_seconds"),
                    "candidate_full_process_cpu_seconds": cand.get("full_process_cpu_seconds"),
                    "all_configuration_block_worker_wall_seconds": worker_time_by_block[block]["wall_seconds"],
                    "all_configuration_block_process_cpu_seconds": worker_time_by_block[block]["cpu_seconds"],
                })
        grouped[tick_count] = {
            "observations": observations,
            "candidates": candidates,
            "blocks": sorted({row["block"] for row in observations}),
        }
    return grouped


def summarize_prefix(observations, tick_count, prefix_blocks, seed, full_median):
    selected = [row for row in observations if row["block"] <= prefix_blocks]
    effects = [row["percent_change"] for row in selected]
    baseline_values = [row["baseline_value"] for row in selected]
    candidate_values = [row["candidate_value"] for row in selected]
    baseline_ticks_per_cpu = [
        row["baseline_ticks_per_cpu_second"]
        for row in selected
        if isinstance(row["baseline_ticks_per_cpu_second"], (int, float))
        and row["baseline_ticks_per_cpu_second"] > 0
    ]
    candidate_ticks_per_cpu = [
        row["candidate_ticks_per_cpu_second"]
        for row in selected
        if isinstance(row["candidate_ticks_per_cpu_second"], (int, float))
        and row["candidate_ticks_per_cpu_second"] > 0
    ]
    low, high = bootstrap_median_interval(effects, seed)
    median_effect = statistics.median(effects) if effects else None
    unique_blocks = {row["block"]: row for row in selected}
    all_config_worker_values = [
        row["all_configuration_block_worker_wall_seconds"]
        for row in unique_blocks.values()
    ]
    all_config_cpu_values = [
        row["all_configuration_block_process_cpu_seconds"]
        for row in unique_blocks.values()
    ]
    campaign_worker_wall_total = (
        sum(all_config_worker_values)
        if all_config_worker_values and all(value is not None for value in all_config_worker_values)
        else None
    )
    campaign_process_cpu_total = (
        sum(all_config_cpu_values)
        if all_config_cpu_values and all(value is not None for value in all_config_cpu_values)
        else None
    )
    return {
        "tick_count": tick_count,
        "paired_blocks": len(effects),
        "campaign_workload_worker_wall_seconds_total": campaign_worker_wall_total,
        "campaign_workload_worker_wall_minutes_total": (
            campaign_worker_wall_total / 60.0 if campaign_worker_wall_total is not None else None
        ),
        "campaign_workload_process_cpu_seconds_total": campaign_process_cpu_total,
        "median_candidate_change_percent": median_effect,
        "mean_candidate_change_percent": statistics.fmean(effects) if effects else None,
        "paired_effect_sample_stddev_percentage_points": (
            statistics.stdev(effects) if len(effects) > 1 else None
        ),
        "paired_effect_mad_percentage_points": mad(effects),
        "bootstrap_95_ci_low_percent": low,
        "bootstrap_95_ci_high_percent": high,
        "bootstrap_95_ci_width_percentage_points": (
            high - low if low is not None and high is not None else None
        ),
        "baseline_mspt_cv_percent": coefficient_of_variation(baseline_values),
        "candidate_mspt_cv_percent": coefficient_of_variation(candidate_values),
        "baseline_median_synthetic_ticks_per_cpu_second": (
            statistics.median(baseline_ticks_per_cpu) if baseline_ticks_per_cpu else None
        ),
        "candidate_median_synthetic_ticks_per_cpu_second": (
            statistics.median(candidate_ticks_per_cpu) if candidate_ticks_per_cpu else None
        ),
        "baseline_median_wall_seconds": (
            statistics.median(
                row["baseline_wall_seconds"] for row in selected
                if isinstance(row["baseline_wall_seconds"], (int, float))
                and row["baseline_wall_seconds"] > 0
            ) if any(
                isinstance(row["baseline_wall_seconds"], (int, float))
                and row["baseline_wall_seconds"] > 0 for row in selected
            ) else None
        ),
        "candidate_median_wall_seconds": (
            statistics.median(
                row["candidate_wall_seconds"] for row in selected
                if isinstance(row["candidate_wall_seconds"], (int, float))
                and row["candidate_wall_seconds"] > 0
            ) if any(
                isinstance(row["candidate_wall_seconds"], (int, float))
                and row["candidate_wall_seconds"] > 0 for row in selected
            ) else None
        ),
        "median_effect_distance_from_full_sample_percentage_points": (
            abs(median_effect - full_median)
            if median_effect is not None and full_median is not None
            else None
        ),
        "total_synthetic_ticks_across_paired_runs": len(effects) * tick_count * 2,
    }


def analyze(records, baseline, metric="average_mspt", seed=20261226):
    grouped = paired_observations(records, baseline)
    if not grouped:
        raise ValueError("No complete baseline/candidate block pairs were found.")
    candidates = sorted({
        candidate
        for details in grouped.values()
        for candidate in details["candidates"]
    })
    per_level = {}
    for tick_count, details in sorted(grouped.items()):
        observations = details["observations"]
        candidate_summaries = {}
        for candidate in details["candidates"]:
            candidate_rows = [
                row for row in observations
                if row["candidate_config"] == candidate
            ]
            if not candidate_rows:
                continue
            full_median = statistics.median(
                row["percent_change"] for row in candidate_rows
            )
            max_block = max(row["block"] for row in candidate_rows)
            prefixes = []
            for prefix in range(2, max_block + 1):
                selected_blocks = {
                    row["block"] for row in candidate_rows if row["block"] <= prefix
                }
                if len(selected_blocks) < 2:
                    continue
                summary = summarize_prefix(
                    candidate_rows, tick_count, prefix,
                    seed + tick_count + prefix, full_median
                )
                summary["candidate_config"] = candidate
                prefixes.append(summary)
            candidate_summaries[candidate] = {
                "available_paired_blocks": len(candidate_rows),
                "block_observations": candidate_rows,
                "convergence_by_block_count": prefixes,
            }
        per_level[str(tick_count)] = candidate_summaries

    tick_counts = sorted(grouped)
    common_block_count = min(
        (
            data["available_paired_blocks"]
            for level in per_level.values()
            for data in level.values()
        ),
        default=0,
    )
    fixed_blocks = []
    if common_block_count >= 2:
        for tick_count in tick_counts:
            for candidate, data in per_level[str(tick_count)].items():
                matching = next(
                    (
                        row for row in data["convergence_by_block_count"]
                        if row["paired_blocks"] == common_block_count
                    ),
                    None,
                )
                if matching:
                    fixed_blocks.append(matching)

    min_tick_count = tick_counts[0]
    fixed_ticks = []
    for candidate, data in per_level[str(min_tick_count)].items():
        fixed_ticks.extend(data["convergence_by_block_count"])

    # Express uncertainty reduction against explicit, matched study baselines.
    for candidate in candidates:
        tick_rows = [
            row for row in fixed_blocks
            if row["candidate_config"] == candidate
        ]
        shortest = next(
            (row for row in tick_rows if row["tick_count"] == min_tick_count),
            None,
        )
        base_width = (
            shortest.get("bootstrap_95_ci_width_percentage_points")
            if shortest else None
        )
        for row in tick_rows:
            width = row.get("bootstrap_95_ci_width_percentage_points")
            row["bootstrap_ci_width_reduction_vs_shortest_tick_percent"] = (
                100.0 * (base_width - width) / base_width
                if isinstance(base_width, (int, float)) and base_width > 0
                and isinstance(width, (int, float)) else None
            )

        block_rows = [
            row for row in fixed_ticks
            if row["candidate_config"] == candidate
        ]
        first_ci = next(
            (
                row.get("bootstrap_95_ci_width_percentage_points")
                for row in block_rows
                if isinstance(row.get("bootstrap_95_ci_width_percentage_points"), (int, float))
            ),
            None,
        )
        for row in block_rows:
            width = row.get("bootstrap_95_ci_width_percentage_points")
            row["bootstrap_ci_width_reduction_vs_first_ci_percent"] = (
                100.0 * (first_ci - width) / first_ci
                if isinstance(first_ci, (int, float)) and first_ci > 0
                and isinstance(width, (int, float)) else None
            )

    return {
        "study_type": "tick-count-versus-randomized-block-count",
        "metric": metric,
        "baseline_config": baseline,
        "candidate_configs": candidates,
        "tick_counts": tick_counts,
        "common_paired_block_count": common_block_count,
        "fixed_block_count_comparison_across_tick_lengths": fixed_blocks,
        "fixed_tick_count_comparison_across_block_counts": fixed_ticks,
        "by_tick_count": per_level,
        "interpretation": [
            "Compare tick lengths in fixed_block_count_comparison_across_tick_lengths: the number of paired blocks is held constant.",
            "Compare rows in fixed_tick_count_comparison_across_block_counts: tick length is held constant while paired blocks increase.",
            "Smaller paired-effect standard deviation/MAD and narrower bootstrap intervals indicate more precise repeatability, not greater accuracy against an unknown true value.",
            "The distance-from-full-sample statistic is a convergence diagnostic against this campaign's final estimate, not an independent ground truth.",
            "A bootstrap interval is omitted below three paired blocks and remains approximate with small samples.",
        ],
        "limits": [
            "A larger sprint changes the measurement duration and can change server thermal/GC state; it is not a pure reduction in timing noise.",
            "Each block is a fresh server process and is the independent repetition unit. Ticks within one sprint are correlated, not independent experimental replicates.",
            "This report analyzes the configured metric; choose average_mspt for comparative server cost. Resource throughput fields help explain why a run differs.",
        ],
    }


def fmt(value, digits=4):
    return "n/a" if value is None else f"{value:.{digits}f}"


def render_markdown(report):
    candidates = ", ".join(report["candidate_configs"])
    lines = [
        "# Tick-count versus block-count reliability study",
        "",
        f"- Baseline: {report['baseline_config']}",
        f"- Candidates: {candidates}",
        f"- Sprint tick levels: {', '.join(f'{item:,}' for item in report['tick_counts'])}",
        f"- Common paired-block count: {report['common_paired_block_count']}",
        "",
        "## Effect precision at a fixed number of blocks",
        "",
        "Each row uses the same number of paired blocks; only requested sprint length changes.",
        "",
        "| Ticks/run | Candidate | Pairs | Median change (%) | Paired SD (pp) | Paired MAD (pp) | Bootstrap 95% CI width (pp) | CI width reduction vs 10k (%) | All-config worker run time (min) | All-config process CPU (s) |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["fixed_block_count_comparison_across_tick_lengths"]:
        lines.append(
            f"| {row['tick_count']:,} | {row['candidate_config']} | {row['paired_blocks']} | "
            f"{fmt(row['median_candidate_change_percent'])} | "
            f"{fmt(row['paired_effect_sample_stddev_percentage_points'])} | "
            f"{fmt(row['paired_effect_mad_percentage_points'])} | "
            f"{fmt(row['bootstrap_95_ci_width_percentage_points'])} | "
            f"{fmt(row.get('bootstrap_ci_width_reduction_vs_shortest_tick_percent'))} | "
            f"{fmt(row.get('campaign_workload_worker_wall_minutes_total'))} | "
            f"{fmt(row.get('campaign_workload_process_cpu_seconds_total'))} |"
        )
    lines += [
        "",
        "## Precision as independent blocks increase",
        "",
        f"Tick length is held at {report['tick_counts'][0]:,} per run. Each additional block adds one baseline/candidate pair.",
        "",
        "| Blocks | Candidate | Median change (%) | Paired SD (pp) | Paired MAD (pp) | Bootstrap 95% CI width (pp) | CI width reduction vs first CI (%) | Distance from final median (pp) | All-config worker run time (min) | Ticks/CPU-s B/C | Total ticks across paired runs |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["fixed_tick_count_comparison_across_block_counts"]:
        lines.append(
            f"| {row['paired_blocks']} | {row['candidate_config']} | "
            f"{fmt(row['median_candidate_change_percent'])} | "
            f"{fmt(row['paired_effect_sample_stddev_percentage_points'])} | "
            f"{fmt(row['paired_effect_mad_percentage_points'])} | "
            f"{fmt(row['bootstrap_95_ci_width_percentage_points'])} | "
            f"{fmt(row.get('bootstrap_ci_width_reduction_vs_first_ci_percent'))} | "
            f"{fmt(row['median_effect_distance_from_full_sample_percentage_points'])} | "
            f"{fmt(row.get('campaign_workload_worker_wall_minutes_total'))} | "
            f"{fmt(row.get('baseline_median_synthetic_ticks_per_cpu_second'))}/"
            f"{fmt(row.get('candidate_median_synthetic_ticks_per_cpu_second'))} | "
            f"{row['total_synthetic_ticks_across_paired_runs']:,} |"
        )
    lines += ["", "## Interpretation rules", ""]
    lines.extend(f"- {item}" for item in report["interpretation"])
    lines += ["", "## Limitations", ""]
    lines.extend(f"- {item}" for item in report["limits"])
    lines += [
        "",
        "All-config worker run time is the sum of scheduler-measured run durations for every configuration in the selected workload and included blocks; it excludes pack-build/checkout overhead and other workloads. "
        "The workflow-level timing artifact records the full worker job duration. A result is more repeatable when its paired-effect spread and interval width shrink. "
        "Do not treat the ticks inside one sprint as independent samples: the independent "
        "experimental units are the randomized blocks (fresh server processes).",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="results/raw")
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--metric", default="average_mspt")
    parser.add_argument("--seed", type=int, default=20261226)
    parser.add_argument("--json-output", default="results/reliability-analysis.json")
    parser.add_argument("--markdown-output", default="results/reliability-analysis.md")
    args = parser.parse_args()

    try:
        records = load_records(args.results, args.metric)
        report = analyze(records, args.baseline, args.metric, args.seed)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    Path(args.json_output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json_output).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    Path(args.markdown_output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.markdown_output).write_text(
        render_markdown(report), encoding="utf-8"
    )
    print(render_markdown(report))


if __name__ == "__main__":
    main()
