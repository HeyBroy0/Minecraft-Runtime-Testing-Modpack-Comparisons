#!/usr/bin/env python3
"""Create a randomized factorial study of sprint length versus block count."""
import argparse
import copy
import json
import re
from pathlib import Path

from schedule import build_schedule, select_workloads


SPRINT_PATTERN = re.compile(r"(/tick\s+sprint\s+)\d+", re.IGNORECASE)


def parse_tick_counts(value):
    try:
        counts = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise ValueError("Tick counts must be comma-separated positive integers.") from exc
    if len(counts) < 2:
        raise ValueError("Provide at least two tick-count levels to compare.")
    if any(count < 100 for count in counts):
        raise ValueError("Each tick-count level must be at least 100.")
    if len(counts) != len(set(counts)):
        raise ValueError("Tick-count levels must be unique.")
    return sorted(counts)


def replace_sprint_count(command, tick_count):
    updated, replacements = SPRINT_PATTERN.subn(
        lambda match: match.group(1) + str(tick_count), command
    )
    return updated, replacements


def build_reliability_study(matrix, source_scenario_id, tick_counts):
    scenarios = matrix.get("scenarios", [])
    source = next(
        (scenario for scenario in scenarios if scenario.get("id") == source_scenario_id),
        None,
    )
    if source is None:
        raise ValueError(f"Unknown scenario ID: {source_scenario_id}")

    expanded = []
    for tick_count in tick_counts:
        scenario = copy.deepcopy(source)
        scenario_id = f"{source_scenario_id}-ticks-{tick_count}"
        scenario["id"] = scenario_id
        scenario["description"] = (
            f"{source.get('description', source_scenario_id)} "
            f"Reliability study level: {tick_count} synthetic ticks."
        )
        replacements = 0
        if isinstance(scenario.get("benchmark_command"), str):
            command, count = replace_sprint_count(scenario["benchmark_command"], tick_count)
            scenario["benchmark_command"] = command
            replacements += count
        if isinstance(scenario.get("benchmark_commands"), list):
            commands = []
            for command in scenario["benchmark_commands"]:
                updated, count = replace_sprint_count(command, tick_count)
                commands.append(updated)
                replacements += count
            scenario["benchmark_commands"] = commands
        if replacements != 1:
            raise ValueError(
                f"Scenario {source_scenario_id} must contain exactly one '/tick sprint N' "
                f"command; found {replacements}."
            )
        parameters = dict(scenario.get("parameters") or {})
        parameters["synthetic_ticks"] = tick_count
        scenario["parameters"] = parameters
        expanded.append(scenario)

    study_matrix = copy.deepcopy(matrix)
    study_matrix["scenarios"] = expanded
    return study_matrix, [scenario["id"] for scenario in expanded]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--matrix", required=True)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--tick-counts", default="10000,25000,50000")
    parser.add_argument("--repetitions", type=int, default=12)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output-matrix", default="configs/reliability-study-matrix.json")
    parser.add_argument("--output-schedule", default="schedule.json")
    args = parser.parse_args()

    try:
        if args.repetitions < 3:
            raise ValueError(
                "Reliability study requires at least 3 randomized blocks to calculate bootstrap intervals."
            )
        tick_counts = parse_tick_counts(args.tick_counts)
        source_path = Path(args.matrix).resolve()
        output_matrix = Path(args.output_matrix).resolve()
        if source_path.parent != output_matrix.parent:
            raise ValueError(
                "Generated matrix must be beside the source matrix so relative server-pack paths remain valid."
            )
        matrix = json.loads(source_path.read_text(encoding="utf-8"))
        study_matrix, scenario_ids = build_reliability_study(
            matrix, args.scenario, tick_counts
        )
        selected_ids, config_ids = select_workloads(
            study_matrix, ",".join(scenario_ids)
        )
        schedule = build_schedule(
            config_ids, args.repetitions, args.seed, selected_ids
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    study = {
        "source_scenario": args.scenario,
        "tick_counts": tick_counts,
        "repetitions": args.repetitions,
        "configurations": config_ids,
        "study_type": "tick-count-versus-randomized-block-count",
        "interpretation": (
            "At fixed block count, compare tick-count levels. At fixed tick count, "
            "compare prefixes with increasing paired blocks. Smaller paired-effect "
            "spread and narrower confidence intervals indicate greater precision."
        ),
    }
    schedule.update({
        "scenario_id": "reliability-study",
        "minecraft_version": matrix.get("minecraft_version"),
        "loader": matrix.get("loader"),
        "java_version": matrix.get("java_version"),
        "reliability_study": study,
    })

    output_matrix.parent.mkdir(parents=True, exist_ok=True)
    output_matrix.write_text(
        json.dumps(study_matrix, indent=2) + "\n", encoding="utf-8"
    )
    schedule_path = Path(args.output_schedule)
    schedule_path.parent.mkdir(parents=True, exist_ok=True)
    schedule_path.write_text(
        json.dumps(schedule, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {len(schedule['runs'])} runs: {len(config_ids)} configurations × "
        f"{len(tick_counts)} tick levels × {args.repetitions} randomized blocks."
    )
    print("Tick levels: " + ", ".join(map(str, tick_counts)))
    print("Configuration IDs: " + ", ".join(config_ids))


if __name__ == "__main__":
    main()
