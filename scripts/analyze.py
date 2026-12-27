#!/usr/bin/env python3
"""Summarize raw run JSON files without discarding the underlying observations."""
import argparse
import json
import math
import statistics
from collections import Counter
from pathlib import Path

try:
    from .diagnostics import diagnose
    from .warmup_analysis import derive_warmup_metrics
except ImportError:  # direct execution as python scripts/analyze.py
    from diagnostics import diagnose
    from warmup_analysis import derive_warmup_metrics


def is_finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def numeric_metrics(item):
    metrics = item.get("metrics")
    if not isinstance(metrics, dict):
        metrics = {}
    numeric = {name: float(value) for name, value in metrics.items() if is_finite_number(value)}
    # Warm-up-derived values join the ordinary per-run and paired-block analysis.
    numeric.update(derive_warmup_metrics(item.get("warmup")))
    return numeric


def median_absolute_deviation(values):
    center = statistics.median(values)
    return statistics.median(abs(x - center) for x in values)


def load_results(directory):
    """Load every per-run record, keeping malformed/failed attempts visible."""
    results = []
    for path in sorted(Path(directory).glob("r*.json")):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            results.append({
                "run_id": path.stem,
                "config_id": None,
                "valid": False,
                "metrics": {},
                "failure_reason": f"Could not read result JSON: {exc}",
            })
            continue

        if not isinstance(item, dict):
            results.append({
                "run_id": path.stem,
                "config_id": None,
                "valid": False,
                "metrics": {},
                "failure_reason": "Result JSON must contain an object.",
            })
            continue

        item.setdefault("run_id", path.stem)
        if item.get("valid", True) is True and not numeric_metrics(item):
            item["valid"] = False
            item.setdefault("failure_reason", "No finite numeric metrics were recorded.")
        results.append(item)
    return results


def _analyze_single(results, baseline):
    """Analyze valid observations and report failed attempts separately.

    Historical records without a valid field are treated as valid for
    backwards compatibility, provided they contain finite numeric metrics.
    """
    attempted_by_config = {}
    valid_by_config = {}
    for item in results:
        config = item.get("config_id") or "unknown"
        attempted_by_config.setdefault(config, []).append(item)
        if item.get("valid", True) is True and numeric_metrics(item):
            valid_by_config.setdefault(config, []).append(item)

    valid_rows = [
        item for item in results
        if item.get("valid", True) is True and numeric_metrics(item)
    ]
    invalid_rows = [item for item in results if item not in valid_rows]
    metric_names = sorted({
        name
        for item in valid_rows
        for name, value in numeric_metrics(item).items()
        if is_finite_number(value)
    })

    report = {
        "run_count": len(valid_rows),
        "attempted_run_count": len(results),
        "valid_run_count": len(valid_rows),
        "invalid_run_count": len(invalid_rows),
        "baseline_config": baseline,
        "baseline_present": bool(valid_by_config.get(baseline)),
        "configurations": {},
    }

    global_reasons = Counter()
    invalid_details = []
    for item in invalid_rows:
        reason = str(item.get("failure_reason") or "Run marked invalid.")
        config = item.get("config_id") or "unknown"
        global_reasons[reason] += 1
        invalid_details.append({
            "run_id": item.get("run_id"),
            "config_id": config,
            "failure_reason": reason,
        })

    for config, attempted in sorted(attempted_by_config.items()):
        valid = valid_by_config.get(config, [])
        reasons = Counter(
            str(item.get("failure_reason") or "Run marked invalid.")
            for item in attempted
            if item.get("valid", True) is not True or not numeric_metrics(item)
        )
        metrics = {}
        for name in metric_names:
            values = [
                numeric_metrics(item)[name]
                for item in valid
                if name in numeric_metrics(item)
            ]
            if values:
                metrics[name] = {
                    "n": len(values),
                    "median": statistics.median(values),
                    "mean": statistics.fmean(values),
                    "sample_stddev": statistics.stdev(values) if len(values) > 1 else None,
                    "mad": median_absolute_deviation(values),
                    "coefficient_of_variation_percent": (
                        100.0 * statistics.stdev(values) / abs(statistics.fmean(values))
                        if len(values) > 1 and statistics.fmean(values) != 0 else None
                    ),
                    "min": min(values),
                    "max": max(values),
                }
        report["configurations"][config] = {
            "runs": len(valid),
            "attempted_runs": len(attempted),
            "valid_runs": len(valid),
            "invalid_runs": len(attempted) - len(valid),
            "failure_reasons": dict(sorted(reasons.items())),
            "metrics": metrics,
        }

    # Only valid observations participate in within-block comparisons.
    by_block = {}
    for item in valid_rows:
        block = item.get("block")
        config = item.get("config_id")
        if block is not None and config is not None:
            by_block.setdefault(block, {}).setdefault(config, []).append(item)

    paired = {}
    for config in sorted(valid_by_config):
        if config == baseline:
            continue
        comparisons = {}
        for metric in metric_names:
            deltas = []
            percentages = []
            block_observations = []
            for block, configs in sorted(by_block.items(), key=lambda item: str(item[0])):
                candidate_rows = configs.get(config, [])
                baseline_rows = configs.get(baseline, [])
                if not candidate_rows or not baseline_rows:
                    continue
                # A randomized block should contain one run per configuration.
                # Do not silently pair ambiguous duplicate observations.
                if len(candidate_rows) != 1 or len(baseline_rows) != 1:
                    continue
                candidate = numeric_metrics(candidate_rows[0]).get(metric)
                control = numeric_metrics(baseline_rows[0]).get(metric)
                if candidate is None or control is None:
                    continue
                difference = candidate - control
                deltas.append(difference)
                percent_change = 100.0 * difference / control if control != 0 else None
                if percent_change is not None:
                    percentages.append(percent_change)
                block_observations.append({
                    "block": block,
                    "baseline": control,
                    "candidate": candidate,
                    "candidate_minus_baseline": difference,
                    "percent_change_vs_baseline": percent_change,
                })
            if deltas:
                comparisons[metric] = {
                    "paired_blocks": len(deltas),
                    "median_candidate_minus_baseline": statistics.median(deltas),
                    "mean_candidate_minus_baseline": statistics.fmean(deltas),
                    "sample_stddev_difference": statistics.stdev(deltas) if len(deltas) > 1 else None,
                    "median_absolute_deviation": median_absolute_deviation(deltas),
                    "percentage_paired_blocks": len(percentages),
                    "median_percent_change_vs_baseline": statistics.median(percentages) if percentages else None,
                    "sample_stddev_percent_change": (
                        statistics.stdev(percentages) if len(percentages) > 1 else None
                    ),
                    "mad_percent_change": (
                        median_absolute_deviation(percentages) if percentages else None
                    ),
                    "block_observations": block_observations,
                }
        paired[config] = comparisons

    report["paired_differences"] = paired
    report["invalid_reason_counts"] = dict(sorted(global_reasons.items()))
    report["invalid_run_details"] = invalid_details
    return report



def analyze(results, baseline, execution_summary=None, runner_timing=None, host_info=None):
    """Analyze each workload independently so unlike scenarios are never pooled."""
    workload_ids = sorted({
        str(item.get("scenario_id") or "unspecified")
        for item in results
    })
    if len(workload_ids) > 1:
        scenario_reports = {}
        for workload_id in workload_ids:
            subset = [
                item for item in results
                if str(item.get("scenario_id") or "unspecified") == workload_id
            ]
            scenario_reports[workload_id] = _analyze_single(subset, baseline)
        report = {
            "run_count": sum(item["run_count"] for item in scenario_reports.values()),
            "attempted_run_count": sum(item["attempted_run_count"] for item in scenario_reports.values()),
            "valid_run_count": sum(item["valid_run_count"] for item in scenario_reports.values()),
            "invalid_run_count": sum(item["invalid_run_count"] for item in scenario_reports.values()),
            "baseline_config": baseline,
            "baseline_present": all(item["baseline_present"] for item in scenario_reports.values()),
            "scenario_ids": workload_ids,
            "scenario_reports": scenario_reports,
            "configurations": {},
            "paired_differences": {},
            "invalid_reason_counts": dict(sorted(Counter(
                reason
                for item in scenario_reports.values()
                for reason, count in item.get("invalid_reason_counts", {}).items()
                for _ in range(count)
            ).items())),
            "invalid_run_details": [
                detail
                for item in scenario_reports.values()
                for detail in item.get("invalid_run_details", [])
            ],
        }
    else:
        report = _analyze_single(results, baseline)
        report["scenario_ids"] = workload_ids

    if execution_summary is not None:
        report["execution_summary"] = execution_summary
    if runner_timing is not None:
        report["runner_timing"] = runner_timing
    report["diagnostics"] = diagnose(results, host_info)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--baseline", default="baseline")
    parser.add_argument("--output", default="analysis.json")
    parser.add_argument("--execution-summary")
    parser.add_argument("--runner-timing")
    args = parser.parse_args()
    results = load_results(args.results)
    if not results:
        raise SystemExit("No run records found.")
    execution_summary = (
        json.loads(Path(args.execution_summary).read_text(encoding="utf-8"))
        if args.execution_summary and Path(args.execution_summary).is_file()
        else None
    )
    runner_timing = (
        json.loads(Path(args.runner_timing).read_text(encoding="utf-8"))
        if args.runner_timing and Path(args.runner_timing).is_file()
        else None
    )
    host_path = Path(args.results) / "host-info.json"
    host_info = (
        json.loads(host_path.read_text(encoding="utf-8"))
        if host_path.is_file() else None
    )
    report = analyze(results, args.baseline, execution_summary, runner_timing, host_info)
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["valid_run_count"]:
        print("No successful observations; wrote a failure-only report.")


if __name__ == "__main__":
    main()
