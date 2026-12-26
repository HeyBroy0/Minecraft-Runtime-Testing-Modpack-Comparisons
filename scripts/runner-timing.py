#!/usr/bin/env python3
"""Estimate workflow timeout headroom from measured server-run durations."""
import argparse
import json
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def summarize(values):
    if not values:
        return {
            "n": 0,
            "mean_seconds": None,
            "median_seconds": None,
            "p90_seconds": None,
            "max_seconds": None,
        }
    return {
        "n": len(values),
        "mean_seconds": statistics.fmean(values),
        "median_seconds": statistics.median(values),
        "p90_seconds": percentile(values, 0.90),
        "max_seconds": max(values),
    }


def build_timing_report(started_epoch, timeout_minutes, schedule, records, execution_summary=None, now_epoch=None):
    now_epoch = now_epoch if now_epoch is not None else datetime.now(timezone.utc).timestamp()
    elapsed = max(0.0, now_epoch - float(started_epoch))
    timeout_seconds = float(timeout_minutes) * 60.0
    remaining = max(0.0, timeout_seconds - elapsed)

    durations = [
        float(row["runner_elapsed_seconds"])
        for row in records
        if isinstance(row, dict)
        and isinstance(row.get("runner_elapsed_seconds"), (int, float))
        and not isinstance(row.get("runner_elapsed_seconds"), bool)
        and math.isfinite(float(row["runner_elapsed_seconds"]))
        and float(row["runner_elapsed_seconds"]) >= 0
    ]
    by_workload = defaultdict(list)
    for row in records:
        value = row.get("runner_elapsed_seconds") if isinstance(row, dict) else None
        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
            and float(value) >= 0
        ):
            by_workload[str(row.get("scenario_id") or "unspecified")].append(float(value))

    config_count = len(schedule.get("configuration_ids", []))
    workload_ids = schedule.get("workload_ids") or [
        schedule.get("scenario_id", "unspecified")
    ]
    workload_count = len(workload_ids)
    runs_per_block = config_count * workload_count
    summary = summarize(durations)
    safety_factor = 1.10
    mean_block_seconds = (
        summary["mean_seconds"] * runs_per_block * safety_factor
        if summary["mean_seconds"] is not None and runs_per_block > 0
        else None
    )
    p90_block_seconds = (
        summary["p90_seconds"] * runs_per_block * safety_factor
        if summary["p90_seconds"] is not None and runs_per_block > 0
        else None
    )

    extra_mean = (
        math.floor(remaining / mean_block_seconds)
        if mean_block_seconds and mean_block_seconds > 0
        else None
    )
    extra_p90 = (
        math.floor(remaining / p90_block_seconds)
        if p90_block_seconds and p90_block_seconds > 0
        else None
    )
    current_blocks = max(
        (int(row.get("block", 0)) for row in records if isinstance(row, dict)),
        default=0,
    )
    execution_elapsed = (
        execution_summary.get("elapsed_seconds")
        if isinstance(execution_summary, dict)
        else None
    )

    return {
        "started_epoch": float(started_epoch),
        "captured_at": datetime.fromtimestamp(now_epoch, timezone.utc).isoformat(),
        "workflow_elapsed_seconds": elapsed,
        "timeout_minutes": float(timeout_minutes),
        "timeout_seconds": timeout_seconds,
        "remaining_timeout_seconds": remaining,
        "execution_elapsed_seconds": execution_elapsed,
        "configuration_count": config_count,
        "workload_count": workload_count,
        "workload_ids": workload_ids,
        "runs_per_block": runs_per_block,
        "completed_blocks": current_blocks,
        "run_duration_summary": summary,
        "workload_duration_summaries": {
            workload: summarize(values)
            for workload, values in sorted(by_workload.items())
        },
        "estimation_safety_factor": safety_factor,
        "estimated_seconds_per_additional_block_mean": mean_block_seconds,
        "estimated_seconds_per_additional_block_p90": p90_block_seconds,
        "estimated_additional_blocks_mean": extra_mean,
        "estimated_additional_blocks_p90": extra_p90,
        "estimated_total_blocks_mean": current_blocks + extra_mean if extra_mean is not None else None,
        "estimated_total_blocks_p90": current_blocks + extra_p90 if extra_p90 is not None else None,
        "estimation_note": (
            "Additional-block estimates use the observed mean or P90 per-server-run duration, "
            "multiply by configurations × workloads per block, then add a 10% margin. "
            "They assume future blocks resemble this run and cannot guarantee against stalls or failures."
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--started-epoch", type=float, required=True)
    parser.add_argument("--timeout-minutes", type=float, default=360)
    parser.add_argument("--schedule", required=True)
    parser.add_argument("--results-dir", default="results/raw")
    parser.add_argument("--execution-summary", default="results/raw/execution-summary.json")
    parser.add_argument("--output", default="results/runner-timing.json")
    args = parser.parse_args()

    schedule = json.loads(Path(args.schedule).read_text(encoding="utf-8"))
    results_dir = Path(args.results_dir)
    records = []
    if results_dir.is_dir():
        for path in sorted(results_dir.glob("r*.json")):
            try:
                item = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(item, dict):
                records.append(item)
    execution_summary = None
    if Path(args.execution_summary).is_file():
        execution_summary = json.loads(Path(args.execution_summary).read_text(encoding="utf-8"))

    report = build_timing_report(
        args.started_epoch,
        args.timeout_minutes,
        schedule,
        records,
        execution_summary,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
