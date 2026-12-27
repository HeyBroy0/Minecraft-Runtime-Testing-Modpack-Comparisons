#!/usr/bin/env python3
"""Validate a committed AI workflow request and export safe GitHub Actions env values."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

CAMPAIGNS = ("lithium-vs-gluon", "suite-vs-gluon", "mod-variability-sweep")
WORKLOADS = ("tick-sprint", "entity-ai", "redstone-clock", "chunk-generation")
SCENARIOS = WORKLOADS
WORKFLOW_FIELDS = {
    "multi-workload": {"workflow", "campaign", "workloads", "repetitions", "seed", "world_seed"},
    "reliability-study": {
        "workflow", "campaign", "scenario", "tick_counts", "repetitions",
        "seed", "world_seed", "enable_jfr",
    },
}
MIN_REPETITIONS = 3
MAX_REPETITIONS = 12
MAX_TICK_COUNT = 1_000_000
MIN_INT64 = -(2**63)
MAX_INT64 = 2**63 - 1


def _require_int(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer from {minimum} through {maximum}.")
    return value


def _parse_world_seed(value):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("world_seed must be a signed 64-bit integer or its decimal string.")
    text = str(value).strip()
    if not re.fullmatch(r"-?[0-9]{1,19}", text):
        raise ValueError("world_seed must be a signed 64-bit integer or its decimal string.")
    number = int(text)
    if not MIN_INT64 <= number <= MAX_INT64:
        raise ValueError("world_seed is outside the signed 64-bit integer range.")
    return str(number)


def _parse_workloads(value):
    if not isinstance(value, str):
        raise ValueError("workloads must be 'all' or a comma-separated string of workload IDs.")
    if value.strip().lower() == "all":
        return "all"
    selected = [part.strip() for part in value.split(",")]
    if not selected or any(not part for part in selected):
        raise ValueError("workloads must contain distinct workload IDs or 'all'.")
    if len(selected) != len(set(selected)):
        raise ValueError("workloads must not contain duplicate IDs.")
    invalid = sorted(set(selected) - set(WORKLOADS))
    if invalid:
        raise ValueError(f"Unknown workload(s): {', '.join(invalid)}.")
    return ",".join(selected)


def _parse_tick_counts(value):
    if not isinstance(value, str):
        raise ValueError("tick_counts must be a comma-separated string of integers.")
    parts = [part.strip() for part in value.split(",")]
    if not parts or any(not re.fullmatch(r"[0-9]+", part) for part in parts):
        raise ValueError("tick_counts must contain only decimal integers.")
    counts = [int(part) for part in parts]
    if len(counts) < 2 or len(counts) != len(set(counts)):
        raise ValueError("tick_counts must contain at least two distinct positive integers.")
    if any(count < 1 or count > MAX_TICK_COUNT for count in counts):
        raise ValueError(f"Each tick count must be from 1 through {MAX_TICK_COUNT}.")
    return ",".join(str(count) for count in sorted(counts))


def load_request(path, workflow):
    """Read and strictly validate one request for the specified workflow kind."""
    try:
        request = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read valid JSON request at {path}: {exc}") from exc
    if not isinstance(request, dict):
        raise ValueError("The AI dispatch request must be a JSON object.")
    expected = WORKFLOW_FIELDS[workflow]
    actual = set(request)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        details = []
        if missing:
            details.append("missing: " + ", ".join(missing))
        if extra:
            details.append("unexpected: " + ", ".join(extra))
        raise ValueError("Invalid request fields (" + "; ".join(details) + ").")
    if request["workflow"] != workflow:
        raise ValueError(f"workflow must be exactly {workflow!r}.")
    campaign = request["campaign"]
    if campaign not in CAMPAIGNS:
        raise ValueError(f"campaign must be one of: {', '.join(CAMPAIGNS)}.")
    repetitions = _require_int(request["repetitions"], "repetitions", MIN_REPETITIONS, MAX_REPETITIONS)
    seed = _require_int(request["seed"], "seed", 0, 2**31 - 1)
    world_seed = _parse_world_seed(request["world_seed"])
    normalized = {
        "workflow": workflow,
        "campaign": campaign,
        "repetitions": repetitions,
        "seed": seed,
        "world_seed": world_seed,
    }
    if workflow == "multi-workload":
        normalized["workloads"] = _parse_workloads(request["workloads"])
    else:
        scenario = request["scenario"]
        if scenario not in SCENARIOS:
            raise ValueError(f"scenario must be one of: {', '.join(SCENARIOS)}.")
        normalized["scenario"] = scenario
        normalized["tick_counts"] = _parse_tick_counts(request["tick_counts"])
        if type(request["enable_jfr"]) is not bool:
            raise ValueError("enable_jfr must be a JSON boolean.")
        normalized["enable_jfr"] = request["enable_jfr"]
    return normalized


def environment_for(request):
    """Return validated MCRT_* values; callers may append them to GITHUB_ENV."""
    campaign = request["campaign"]
    mod_sweep = campaign == "mod-variability-sweep"
    suite = campaign == "suite-vs-gluon" or mod_sweep
    values = {
        "MCRT_CAMPAIGN": campaign,
        "MCRT_REPETITIONS": str(request["repetitions"]),
        "MCRT_SEED": str(request["seed"]),
        "MCRT_WORLD_SEED": request["world_seed"],
        "MCRT_BUILD_CONFIG": ("configs/server-build-mod-variability.json" if mod_sweep else "configs/server-build-suite.json") if suite else "configs/server-build-gluon.json",
        "MCRT_TEMPLATE_MATRIX": "configs/server-matrix-suite.json" if suite else "configs/server-matrix.json",
    }
    if request["workflow"] == "multi-workload":
        values["MCRT_WORKLOADS"] = request["workloads"]
    else:
        values.update({
            "MCRT_SCENARIO": request["scenario"],
            "MCRT_TICK_COUNTS": request["tick_counts"],
            "MCRT_ENABLE_JFR": "true" if request["enable_jfr"] else "false",
        })
    return values


def write_github_environment(path, values):
    """Append only validated single-line KEY=VALUE records to GITHUB_ENV."""
    target = Path(path)
    lines = []
    for key, value in values.items():
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            raise ValueError(f"Invalid environment key: {key!r}.")
        value = str(value)
        if "\n" in value or "\r" in value:
            raise ValueError(f"Environment value for {key} must be a single line.")
        lines.append(f"{key}={value}\n")
    with target.open("a", encoding="utf-8") as stream:
        stream.writelines(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", required=True, choices=tuple(WORKFLOW_FIELDS))
    parser.add_argument("--request", type=Path, default=Path("benchmarks/ai-dispatch-request.json"))
    parser.add_argument("--github-env", type=Path, default=Path(os.environ.get("GITHUB_ENV", "")))
    args = parser.parse_args(argv)
    if str(args.github_env) in ("", "."):
        parser.error("--github-env or the GITHUB_ENV environment variable is required.")
    try:
        request = load_request(args.request, args.workflow)
        write_github_environment(args.github_env, environment_for(request))
    except (ValueError, OSError) as exc:
        print(f"AI dispatch request rejected: {exc}", file=sys.stderr)
        return 2
    print(f"Validated {args.workflow} AI dispatch request.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
