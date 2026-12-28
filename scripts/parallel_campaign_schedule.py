#!/usr/bin/env python3
"""Expand the eight parallel-mod workloads into reproducible paired observations."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

PAIRED_BLOCKS = 8
ARMS_PER_BLOCK = 2
ESTIMATED_SECONDS_PER_OBSERVATION = 480  # 300s warm-up + 120s measurement + 60s setup/teardown


def expand_conditions(plan: dict[str, Any], profile_filter: str | None = None) -> list[dict[str, Any]]:
    profiles = plan["runner_profiles"]
    conditions: list[dict[str, Any]] = []
    for family in plan["campaign_families"]:
        family_id = family["id"]
        for workload in family["workloads"]:
            workload_id = workload["id"]
            if family_id in {"c2me", "async"}:
                for profile_id, profile in profiles.items():
                    if profile_filter and profile_id != profile_filter:
                        continue
                    for workers in profile["mod_worker_counts"]:
                        conditions.append({
                            "family": family_id,
                            "workload": workload_id,
                            "factor": "mod_worker_count",
                            "level": workers,
                            "runner_profile": profile_id,
                            "runner_label": profile["runner_label"],
                        })
            elif family_id == "worldthreader":
                for dimensions in workload["dimensions"]:
                    if workload_id == "worldthreader-fixed-work-models":
                        for model in workload["work_models"]:
                            conditions.append({
                                "family": family_id,
                                "workload": workload_id,
                                "factor": "dimensions_and_work_model",
                                "level": dimensions,
                                "work_model": model["id"],
                                "runner_profile": "4-vcpu",
                                "runner_label": profiles["4-vcpu"]["runner_label"],
                            })
                    else:
                        conditions.append({
                            "family": family_id,
                            "workload": workload_id,
                            "factor": "active_dimensions",
                            "level": dimensions,
                            "runner_profile": "4-vcpu",
                            "runner_label": profiles["4-vcpu"]["runner_label"],
                        })
            elif family_id == "scalablelux":
                regions = workload.get("fixture", {}).get("independent_regions")
                if not isinstance(regions, list) or not regions:
                    raise ValueError(f"{workload_id} requires explicit independent_regions levels")
                for region_count in regions:
                    conditions.append({
                        "family": family_id,
                        "workload": workload_id,
                        "factor": "independent_light_update_regions",
                        "level": region_count,
                        "runner_profile": "4-vcpu",
                        "runner_label": profiles["4-vcpu"]["runner_label"],
                    })
    return conditions


def _timing(observation_count: int) -> dict[str, Any]:
    seconds = observation_count * ESTIMATED_SECONDS_PER_OBSERVATION
    return {
        "observations": observation_count,
        "estimated_serial_seconds": seconds,
        "estimated_serial_hours": round(seconds / 3600, 2),
        "estimated_serial_days": round(seconds / 86400, 2),
    }


def _family_counts(conditions: list[dict[str, Any]]) -> dict[str, int]:
    return dict(sorted(Counter(row["family"] for row in conditions).items()))


def summarize(plan: dict[str, Any]) -> dict[str, Any]:
    full = expand_conditions(plan)
    standard = expand_conditions(plan, "4-vcpu")
    full_observations = len(full) * PAIRED_BLOCKS * ARMS_PER_BLOCK
    standard_observations = len(standard) * PAIRED_BLOCKS * ARMS_PER_BLOCK
    return {
        "schema_version": 1,
        "campaign_workload_count": sum(len(family["workloads"]) for family in plan["campaign_families"]),
        "paired_blocks_per_condition": PAIRED_BLOCKS,
        "arms_per_block": ARMS_PER_BLOCK,
        "observations_per_condition": PAIRED_BLOCKS * ARMS_PER_BLOCK,
        "estimated_seconds_per_observation": ESTIMATED_SECONDS_PER_OBSERVATION,
        "full_profile_design": {
            "conditions": len(full),
            "paired_comparisons": len(full) * PAIRED_BLOCKS,
            "conditions_by_family": _family_counts(full),
            **_timing(full_observations),
        },
        "4_vcpu_only_design": {
            "conditions": len(standard),
            "paired_comparisons": len(standard) * PAIRED_BLOCKS,
            "conditions_by_family": _family_counts(standard),
            **_timing(standard_observations),
        },
        "conditions": full,
        "estimate_note": (
            "Planning estimate only: 480 seconds per server observation assumes 300 seconds "
            "of warm-up, 120 seconds of post-warm-up measurement, and 60 seconds for setup/"
            "teardown. It excludes first-time pack builds, downloads, runner queueing, retries, "
            "and any longer workload-specific fixture setup. Eight- and 16-vCPU runner labels "
            "must be configured and online before those profiles can run."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    result = summarize(plan)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
