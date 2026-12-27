#!/usr/bin/env python3
"""Audit whether each recorded Minecraft benchmark run completed the intended work.

This is an evidence report, not a performance analyzer. It distinguishes measured
completion signals from workload-exposure proxies and historical missing telemetry.
"""
import argparse
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path


LOG_PATTERNS = {
    "sprint_completed": re.compile(r"Sprint completed with\s+[0-9.]+\s+ticks per second", re.I),
    "villager_spawned": re.compile(r"Summoned new Villager", re.I),
    "observer_placed": re.compile(r"Block placed", re.I),
    "observer_not_loaded": re.compile(r"That position is not loaded", re.I),
    "entity_selector_empty": re.compile(r"No entity was found", re.I),
    "chunks_force_loaded": re.compile(r"Marked\s+(\d+)\s+chunks in ", re.I),
}


def read_run_log(row, results_dir):
    candidates = []
    supplied = row.get("server_log")
    if supplied:
        candidates.append(Path(supplied))
    run_id = row.get("run_id")
    if run_id:
        candidates.append(results_dir / f"{run_id}.server.log")
    for path in candidates:
        try:
            if path.is_file():
                return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    return ""


def first_number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def audit_run(row, results_dir):
    metrics = row.get("metrics") if isinstance(row.get("metrics"), dict) else {}
    params = row.get("workload_parameters") if isinstance(row.get("workload_parameters"), dict) else {}
    log = read_run_log(row, results_dir)
    scenario = row.get("scenario_id", "unknown")
    run_id = row.get("run_id", "unknown")

    counts = {
        "villager_spawned": len(LOG_PATTERNS["villager_spawned"].findall(log)),
        "observer_placed": len(LOG_PATTERNS["observer_placed"].findall(log)),
        "observer_not_loaded": len(LOG_PATTERNS["observer_not_loaded"].findall(log)),
        "entity_selector_empty": len(LOG_PATTERNS["entity_selector_empty"].findall(log)),
    }
    chunk_matches = LOG_PATTERNS["chunks_force_loaded"].findall(log)
    chunks_from_log = int(chunk_matches[-1]) if chunk_matches else None
    sprint_seen = bool(LOG_PATTERNS["sprint_completed"].search(log))

    requested_ticks = first_number(metrics.get("synthetic_ticks_requested"))
    if requested_ticks is None:
        requested_ticks = first_number(params.get("synthetic_ticks"))
    if requested_ticks is None:
        for command in row.get("benchmark_commands", []):
            match = re.search(r"/tick\s+sprint\s+(\d+)", command)
            if match:
                requested_ticks = int(match.group(1))
                break

    completed_ticks = first_number(metrics.get("synthetic_ticks_completed"))
    if completed_ticks is None and sprint_seen and requested_ticks is not None:
        # Older artifacts lack this field; infer command completion from the
        # server's explicit sprint-completion log line and the recorded command.
        completed_ticks = requested_ticks
    sprint_evidence = (
        "adapter completion field" if first_number(metrics.get("synthetic_ticks_completed")) is not None
        else "server completion log + requested command" if sprint_seen and requested_ticks is not None
        else "missing"
    )

    villagers_expected = first_number(params.get("villager_count"))
    villagers_actual = first_number(metrics.get("villagers_summoned_confirmed"))
    if villagers_actual is None and log:
        villagers_actual = counts["villager_spawned"]

    observers_expected = first_number(params.get("observer_count"))
    observers_actual = first_number(metrics.get("observer_blocks_placed_confirmed"))
    if observers_actual is None and log:
        observers_actual = counts["observer_placed"]

    chunks_expected = first_number(params.get("chunks_requested"))
    chunks_actual = first_number(metrics.get("chunks_force_loaded"))
    if chunks_actual is None:
        chunks_actual = chunks_from_log

    checks = []
    if requested_ticks is not None:
        checks.append({
            "name": "synthetic_ticks",
            "expected": requested_ticks,
            "actual": completed_ticks,
            "passed": completed_ticks == requested_ticks,
            "evidence": sprint_evidence,
        })
    if villagers_expected is not None:
        checks.append({
            "name": "villagers_summoned",
            "expected": villagers_expected,
            "actual": villagers_actual,
            "passed": villagers_actual == villagers_expected and counts["entity_selector_empty"] == 0,
            "evidence": "adapter setup counter" if metrics.get("villagers_summoned_confirmed") is not None else "server log count",
        })
    if observers_expected is not None:
        checks.append({
            "name": "observer_blocks_placed",
            "expected": observers_expected,
            "actual": observers_actual,
            "passed": observers_actual == observers_expected and counts["observer_not_loaded"] == 0,
            "evidence": "adapter setup counter" if metrics.get("observer_blocks_placed_confirmed") is not None else "server log count",
        })
    if chunks_expected is not None:
        checks.append({
            "name": "chunks_force_loaded",
            "expected": chunks_expected,
            "actual": chunks_actual,
            "passed": chunks_actual == chunks_expected,
            "evidence": "adapter metric" if metrics.get("chunks_force_loaded") is not None else "server log count",
        })

    applicable = [check for check in checks if check["expected"] is not None]
    all_passed = bool(applicable) and all(check["passed"] for check in applicable)
    has_missing = any(check["actual"] is None for check in applicable)
    status = "pass" if all_passed else "unverified" if has_missing else "fail"

    return {
        "run_id": run_id,
        "config_id": row.get("config_id", "unknown"),
        "scenario_id": scenario,
        "block": row.get("block"),
        "valid_flag": bool(row.get("valid")),
        "status": status,
        "checks": checks,
        "metrics": {
            "synthetic_ticks_requested": requested_ticks,
            "synthetic_ticks_completed": completed_ticks,
            "villagers_summoned_confirmed": villagers_actual,
            "observer_blocks_placed_confirmed": observers_actual,
            "observer_placement_failures_not_loaded": counts["observer_not_loaded"],
            "empty_entity_selector_messages": counts["entity_selector_empty"],
            "chunks_force_loaded": chunks_actual,
            "newly_persisted_region_chunks": first_number(metrics.get("newly_persisted_region_chunks")),
            "nominal_entity_ticks_proxy": first_number(metrics.get("nominal_entity_ticks")),
            "nominal_observer_block_ticks_proxy": first_number(metrics.get("nominal_observer_block_ticks")),
        },
    }


def compare_blocks(audited):
    grouped = defaultdict(list)
    for row in audited:
        if row.get("block") is not None:
            grouped[(row["scenario_id"], int(row["block"]))].append(row)

    comparisons = []
    for (scenario, block), rows in sorted(grouped.items()):
        configs = sorted({row["config_id"] for row in rows})
        metric_keys = [
            "synthetic_ticks_completed",
            "villagers_summoned_confirmed",
            "observer_blocks_placed_confirmed",
            "chunks_force_loaded",
        ]
        signatures = {}
        for key in metric_keys:
            values = {row["config_id"]: row["metrics"].get(key) for row in rows}
            present = [v for v in values.values() if v is not None]
            if len(values) >= 2 and len(present) == len(values):
                signatures[key] = {
                    "equivalent_across_configurations": len(set(present)) == 1,
                    "values_by_configuration": values,
                }
        persisted = {
            row["config_id"]: row["metrics"].get("newly_persisted_region_chunks")
            for row in rows
        }
        persisted_present = [v for v in persisted.values() if v is not None]
        persisted_equivalent = (
            len(persisted) >= 2 and len(persisted_present) == len(persisted)
            and len(set(persisted_present)) == 1
        )
        comparisons.append({
            "scenario_id": scenario,
            "block": block,
            "configurations": configs,
            "work_signatures": signatures,
            "persisted_chunk_delta_by_configuration": persisted,
            "persisted_chunk_delta_equivalent": persisted_equivalent if persisted_present else None,
        })
    return comparisons


def analyze(results_dir):
    paths = sorted(results_dir.glob("r*.json"))
    rows = []
    for path in paths:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(raw, dict) and "run_id" in raw and "metrics" in raw:
            rows.append(audit_run(raw, results_dir))

    comparisons = compare_blocks(rows)
    by_scenario = defaultdict(list)
    for row in rows:
        by_scenario[row["scenario_id"]].append(row)

    scenarios = {}
    for scenario, scenario_rows in sorted(by_scenario.items()):
        counts = {status: sum(row["status"] == status for row in scenario_rows) for status in ("pass", "fail", "unverified")}
        scenarios[scenario] = {
            "runs": len(scenario_rows),
            "valid_flag_runs": sum(row["valid_flag"] for row in scenario_rows),
            "work_checks": counts,
            "persisted_chunk_deltas": [
                row["metrics"]["newly_persisted_region_chunks"]
                for row in scenario_rows
                if row["metrics"]["newly_persisted_region_chunks"] is not None
            ],
        }
    return {
        "runs_audited": len(rows),
        "scenario_count": len(scenarios),
        "scenarios": scenarios,
        "runs": rows,
        "block_equivalence": comparisons,
        "interpretation_limits": [
            "A sprint-completion log is command-level evidence that the requested sprint returned; it is not an independent tick-by-tick counter.",
            "Villager summon acknowledgements verify created entities, not the number of AI/pathfinding decisions performed.",
            "Observer placement acknowledgements verify block setup, not the number of redstone updates executed.",
            "Persisted terrain-chunk deltas are post-shutdown output proxies, not live generation-event counters.",
            "Missing legacy counters are reported as unverified rather than inferred from performance values.",
        ],
    }


def render_markdown(report):
    lines = [
        "# Work-equivalence audit",
        "",
        f"- Runs audited: {report['runs_audited']}",
        f"- Workload types: {report['scenario_count']}",
        "",
        "## Per-workload verification",
        "",
        "| Workload | Runs | Passed | Failed | Unverified | Persisted chunk delta range |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for scenario, data in report["scenarios"].items():
        deltas = data["persisted_chunk_deltas"]
        delta_text = f"{min(deltas)}–{max(deltas)}" if deltas else "not recorded"
        lines.append(
            f"| {scenario} | {data['runs']} | {data['work_checks']['pass']} | "
            f"{data['work_checks']['fail']} | {data['work_checks']['unverified']} | {delta_text} |"
        )
    lines.extend([
        "",
        "## Block-level cross-configuration comparison",
        "",
        "| Workload | Block | Work-unit signatures | Persisted chunk deltas |",
        "|---|---:|---|---|",
    ])
    for item in report["block_equivalence"]:
        signatures = []
        for key, result in item["work_signatures"].items():
            signatures.append(f"{key}: {'same' if result['equivalent_across_configurations'] else 'DIFFERENT'}")
        if not signatures:
            signatures_text = "insufficient counters"
        else:
            signatures_text = "; ".join(signatures)
        deltas = item["persisted_chunk_delta_by_configuration"]
        delta_text = ", ".join(f"{key}={value}" for key, value in deltas.items()) if any(v is not None for v in deltas.values()) else "not recorded"
        lines.append(f"| {item['scenario_id']} | {item['block']} | {signatures_text} | {delta_text} |")
    lines.extend(["", "## Interpretation limits", ""])
    lines.extend(f"- {item}" for item in report["interpretation_limits"])
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", required=True, type=Path, help="Directory containing r*.json and server logs.")
    parser.add_argument("--output-json", required=True, type=Path)
    parser.add_argument("--output-markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.results)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    args.output_markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"Audited {report['runs_audited']} runs across {report['scenario_count']} workload(s).")
    for scenario, data in report["scenarios"].items():
        print(f"{scenario}: {data['work_checks']}")


if __name__ == "__main__":
    main()
