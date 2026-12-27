#!/usr/bin/env python3
"""Create deterministic randomized-block schedules across selected workloads."""
import argparse
import json
import random
from pathlib import Path


def _balanced_order(config_ids, rng, position_counts, previous_last):
    candidates = []
    for _ in range(300):
        order = list(config_ids)
        rng.shuffle(order)
        boundary_penalty = int(previous_last == order[0])
        imbalance = sum((position_counts[cid][pos] + 1) ** 2 for pos, cid in enumerate(order))
        candidates.append((boundary_penalty, imbalance, rng.random(), order))
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    return candidates[0][3]


def build_schedule(config_ids, repetitions, seed, workload_ids=None):
    """Return randomized blocks; legacy callers may omit workload_ids."""
    if not config_ids:
        raise ValueError("At least one configuration is required.")
    if len(config_ids) != len(set(config_ids)):
        raise ValueError("Configuration IDs must be unique.")
    if repetitions < 1:
        raise ValueError("Repetitions must be >= 1.")

    legacy = workload_ids is None
    workloads = ["__legacy__"] if legacy else list(workload_ids)
    if not workloads or len(workloads) != len(set(workloads)):
        raise ValueError("Workload IDs must be a non-empty unique list.")

    rng = random.Random(seed)
    position_counts = {
        workload: {cid: [0] * len(config_ids) for cid in config_ids}
        for workload in workloads
    }
    previous_last = {workload: None for workload in workloads}
    blocks = []
    runs = []
    run_number = 0

    for block_index in range(repetitions):
        workload_order = list(workloads)
        if not legacy:
            rng.shuffle(workload_order)
        workload_blocks = []
        for workload in workload_order:
            order = _balanced_order(
                config_ids,
                rng,
                position_counts[workload],
                previous_last[workload],
            )
            for position, config_id in enumerate(order):
                position_counts[workload][config_id][position] += 1
            previous_last[workload] = order[-1]
            workload_blocks.append({"workload_id": workload, "order": order})

            for position, config_id in enumerate(order, start=1):
                run_number += 1
                run = {
                    "run_id": f"r{run_number:04d}",
                    "block": block_index + 1,
                    "position_in_block": position,
                    "config_id": config_id,
                }
                if not legacy:
                    run["scenario_id"] = workload
                runs.append(run)

        if legacy:
            blocks.append({"block": block_index + 1, "order": workload_blocks[0]["order"]})
        else:
            blocks.append({
                "block": block_index + 1,
                "workload_order": workload_order,
                "workloads": workload_blocks,
            })

    result = {
        "schema_version": 2 if not legacy else 1,
        "seed": seed,
        "repetitions": repetitions,
        "configuration_ids": list(config_ids),
        "blocks": blocks,
        "runs": runs,
    }
    if not legacy:
        result["workload_ids"] = workloads
    return result


def select_workloads(matrix, selector, include_interactions=False):
    scenarios = matrix.get("scenarios", [])
    by_id = {scenario.get("id"): scenario for scenario in scenarios if isinstance(scenario, dict)}
    requested = str(selector or "all").strip()
    if requested.lower() in {"all", "*"}:
        selected_ids = [scenario.get("id") for scenario in scenarios]
    else:
        selected_ids = [item.strip() for item in requested.split(",") if item.strip()]
    if not selected_ids:
        raise ValueError("Select 'all' or at least one comma-separated workload ID.")
    if len(selected_ids) != len(set(selected_ids)):
        raise ValueError("Workload selection contains duplicate IDs.")
    unknown = [item for item in selected_ids if item not in by_id]
    if unknown:
        raise ValueError("Unknown workload ID(s): " + ", ".join(unknown))

    configurations = matrix.get("configurations", [])
    eligible_sets = []
    baseline_id = matrix.get("baseline_config")
    for workload_id in selected_ids:
        domain = by_id[workload_id].get("domain")
        eligible = [
            config.get("id")
            for config in configurations
            if isinstance(config, dict)
            and isinstance(config.get("domains"), list)
            and domain in config["domains"]
            and (include_interactions or not config.get("requires_explicit_interaction", False))
        ]
        if baseline_id not in eligible or len(eligible) < 2:
            raise ValueError(
                f"Workload {workload_id} must select the baseline and at least one candidate."
            )
        eligible_sets.append(set(eligible))

    common_ids = set.intersection(*eligible_sets)
    ordered_ids = [
        config.get("id")
        for config in configurations
        if config.get("id") in common_ids
    ]
    if baseline_id not in ordered_ids or len(ordered_ids) < 2:
        raise ValueError("Selected workloads do not share a common baseline and candidate set.")
    return selected_ids, ordered_ids


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--matrix", required=True)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument(
        "--workloads",
        help="Use 'all' or a comma-separated list of workload IDs (e.g. tick-sprint,entity-ai).",
    )
    parser.add_argument("--scenario", help="Deprecated alias for selecting one workload ID.")
    parser.add_argument(
        "--include-interactions",
        action="store_true",
        help="Explicitly include configurations marked as cross-domain interaction tests.",
    )
    parser.add_argument("--output", default="schedule.json")
    args = parser.parse_args()

    matrix = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    if args.workloads and args.scenario:
        raise SystemExit("Use either --workloads or --scenario, not both.")
    selector = args.workloads or args.scenario or "all"
    try:
        workload_ids, config_ids = select_workloads(
            matrix, selector, include_interactions=args.include_interactions
        )
        result = build_schedule(config_ids, args.repetitions, args.seed, workload_ids)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    result["scenario_id"] = workload_ids[0] if len(workload_ids) == 1 else "all"
    result["minecraft_version"] = matrix.get("minecraft_version")
    result["loader"] = matrix.get("loader")
    result["java_version"] = matrix.get("java_version")
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {len(result['runs'])} runs across {args.repetitions} blocks "
        f"and {len(workload_ids)} workloads to {args.output}"
    )


if __name__ == "__main__":
    main()
