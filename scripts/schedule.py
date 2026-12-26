#!/usr/bin/env python3
"""Create deterministic randomized-block benchmark schedules."""
import argparse
import json
import random
from pathlib import Path


def build_schedule(config_ids, repetitions, seed):
    if not config_ids:
        raise ValueError("At least one configuration is required.")
    if len(config_ids) != len(set(config_ids)):
        raise ValueError("Configuration IDs must be unique.")
    if repetitions < 1:
        raise ValueError("Repetitions must be >= 1.")

    rng = random.Random(seed)
    blocks = []
    previous_last = None
    position_counts = {cid: [0] * len(config_ids) for cid in config_ids}

    for block_index in range(repetitions):
        candidates = []
        # Generate several permutations and select one that avoids a repeated
        # boundary and balances positions across configurations.
        for _ in range(300):
            order = list(config_ids)
            rng.shuffle(order)
            boundary_penalty = int(previous_last == order[0])
            imbalance = 0
            for pos, cid in enumerate(order):
                projected = position_counts[cid][pos] + 1
                imbalance += projected * projected
            candidates.append((boundary_penalty, imbalance, rng.random(), order))
        candidates.sort(key=lambda item: (item[0], item[1], item[2]))
        order = candidates[0][3]

        for pos, cid in enumerate(order):
            position_counts[cid][pos] += 1

        blocks.append({
            "block": block_index + 1,
            "order": order
        })
        previous_last = order[-1]

    runs = []
    run_number = 0
    for block in blocks:
        for position, config_id in enumerate(block["order"], start=1):
            run_number += 1
            runs.append({
                "run_id": f"r{run_number:04d}",
                "block": block["block"],
                "position_in_block": position,
                "config_id": config_id
            })

    return {
        "schema_version": 1,
        "seed": seed,
        "repetitions": repetitions,
        "configuration_ids": config_ids,
        "blocks": blocks,
        "runs": runs
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--matrix", required=True)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--scenario", help="Scenario ID to include in the plan.")
    parser.add_argument("--include-interactions", action="store_true", help="Include combinations explicitly marked as requiring interaction testing.")
    parser.add_argument("--output", default="schedule.json")
    args = parser.parse_args()

    matrix = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    configs = matrix.get("configurations", [])
    if args.scenario:
        scenario_ids = {s["id"] for s in matrix.get("scenarios", [])}
        if args.scenario not in scenario_ids:
            raise SystemExit(f"Unknown scenario: {args.scenario}")
        domain = next(s["domain"] for s in matrix["scenarios"] if s["id"] == args.scenario)
        configs = [c for c in configs if domain in c.get("domains", []) and (args.include_interactions or not c.get("requires_explicit_interaction", False))]
    ids = [c["id"] for c in configs]
    if not ids:
        raise SystemExit("No configurations selected for this scenario.")

    result = build_schedule(ids, args.repetitions, args.seed)
    result["scenario_id"] = args.scenario or "all"
    result["minecraft_version"] = matrix.get("minecraft_version")
    result["loader"] = matrix.get("loader")
    result["java_version"] = matrix.get("java_version")
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['runs'])} runs across {args.repetitions} blocks to {args.output}")


if __name__ == "__main__":
    main()
