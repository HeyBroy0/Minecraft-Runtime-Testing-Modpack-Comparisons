#!/usr/bin/env python3
"""Summarize raw run JSON files without discarding the underlying observations."""
import argparse
import json
import math
import statistics
from pathlib import Path


def median_absolute_deviation(values):
    center = statistics.median(values)
    return statistics.median(abs(x - center) for x in values)


def load_results(directory):
    results = []
    for path in sorted(Path(directory).glob("r*.json")):
        if path.name == "execution-summary.json":
            continue
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(item.get("metrics"), dict):
            results.append(item)
    return results


def analyze(results, baseline):
    grouped = {}
    for item in results:
        config = item.get("config_id")
        block = item.get("block")
        grouped.setdefault(config, []).append(item)

    metric_names = sorted({name for item in results for name, value in item["metrics"].items()
                           if isinstance(value, (int, float)) and not isinstance(value, bool)
                           and math.isfinite(value)})
    report = {"run_count": len(results), "baseline_config": baseline, "configurations": {}}
    for config, items in sorted(grouped.items()):
        metrics = {}
        for name in metric_names:
            values = [float(x["metrics"][name]) for x in items
                      if isinstance(x["metrics"].get(name), (int, float))
                      and not isinstance(x["metrics"].get(name), bool)
                      and math.isfinite(x["metrics"][name])]
            if values:
                metrics[name] = {
                    "n": len(values),
                    "median": statistics.median(values),
                    "mad": median_absolute_deviation(values),
                    "min": min(values),
                    "max": max(values),
                }
        report["configurations"][config] = {"runs": len(items), "metrics": metrics}

    paired = {}
    by_block = {}
    for item in results:
        if item.get("block") is not None:
            by_block.setdefault(item["block"], {})[item.get("config_id")] = item
    for config in sorted(grouped):
        if config == baseline:
            continue
        comparisons = {}
        for metric in metric_names:
            deltas = []
            for block, configs in by_block.items():
                candidate = configs.get(config, {}).get("metrics", {}).get(metric)
                control = configs.get(baseline, {}).get("metrics", {}).get(metric)
                if (isinstance(candidate, (int, float)) and not isinstance(candidate, bool)
                        and isinstance(control, (int, float)) and not isinstance(control, bool)
                        and math.isfinite(candidate) and math.isfinite(control)):
                    deltas.append(float(candidate) - float(control))
            if deltas:
                comparisons[metric] = {
                    "paired_blocks": len(deltas),
                    "median_candidate_minus_baseline": statistics.median(deltas),
                    "median_absolute_deviation": median_absolute_deviation(deltas),
                }
        paired[config] = comparisons
    report["paired_differences"] = paired
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--baseline", default="baseline")
    parser.add_argument("--output", default="analysis.json")
    args = parser.parse_args()
    results = load_results(args.results)
    if not results:
        raise SystemExit("No valid result JSON files found.")
    report = analyze(results, args.baseline)
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
