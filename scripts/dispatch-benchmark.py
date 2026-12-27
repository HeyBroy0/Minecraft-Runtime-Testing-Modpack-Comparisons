#!/usr/bin/env python3
"""Dispatch and collect a guarded multi-workload Fabric benchmark campaign.

Requires GitHub CLI (gh) authenticated locally with Actions write access. The
repository's parent/legal-guardian Minecraft EULA approval gate is unchanged.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = "HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons"
WORKFLOW = "build-and-benchmark-server.yml"
CAMPAIGNS = ("lithium-vs-gluon", "suite-vs-gluon")
WORKLOADS = ("tick-sprint", "entity-ai", "redstone-clock", "chunk-generation")


def parse_workloads(value):
    if value.strip().lower() == "all":
        return "all"
    selected = [item.strip() for item in value.split(",") if item.strip()]
    invalid = sorted(set(selected) - set(WORKLOADS))
    if invalid:
        raise argparse.ArgumentTypeError(f"Unknown workload(s): {', '.join(invalid)}")
    if not selected or len(selected) != len(set(selected)):
        raise argparse.ArgumentTypeError("Provide distinct workload IDs or 'all'.")
    return ",".join(selected)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=REPO)
    parser.add_argument("--ref", default="main")
    parser.add_argument("--campaign", choices=CAMPAIGNS, default="lithium-vs-gluon")
    parser.add_argument("--workloads", type=parse_workloads, default="redstone-clock")
    parser.add_argument("--repetitions", type=int, default=6)
    parser.add_argument("--seed", type=int, default=20261229)
    parser.add_argument("--world-seed", default="20261229")
    parser.add_argument("--output-dir", type=Path, default=Path("benchmark-artifacts/campaigns"))
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    parser.add_argument("--dispatch-timeout-seconds", type=int, default=180)
    parser.add_argument("--dispatch-only", action="store_true")
    return parser


def gh(args, *, check=True):
    if not shutil.which("gh"):
        raise RuntimeError("GitHub CLI 'gh' was not found. Install it and run 'gh auth login'.")
    result = subprocess.run(["gh", *args], text=True, capture_output=True, check=False)
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"gh {' '.join(args[:3])} failed: {detail}")
    return result


def gh_json(args):
    result = gh(args)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub CLI returned invalid JSON.") from exc


def list_runs(repo, ref):
    return gh_json([
        "run", "list", "--repo", repo, "--workflow", WORKFLOW,
        "--branch", ref, "--event", "workflow_dispatch", "--limit", "50",
        "--json", "databaseId,createdAt,status,conclusion,headBranch,headSha",
    ])


def find_new_run(before_ids, runs, dispatched_at):
    cutoff = dispatched_at - timedelta(seconds=10)
    candidates = [
        row for row in runs
        if int(row["databaseId"]) not in before_ids
        and row.get("createdAt")
        and datetime.fromisoformat(row["createdAt"].replace("Z", "+00:00")) >= cutoff
    ]
    if len(candidates) > 1:
        raise RuntimeError("Multiple workflow runs appeared in the dispatch window. Inspect Actions and choose the intended run.")
    return candidates[0] if candidates else None


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.repetitions < 2:
        raise SystemExit("--repetitions must be at least 2.")
    if args.seed < 0 or args.poll_seconds <= 0 or args.dispatch_timeout_seconds <= 0:
        raise SystemExit("Seed must be non-negative and polling/dispatch timeouts must be positive.")

    try:
        gh(["auth", "status", "--hostname", "github.com"])
        before_ids = {int(row["databaseId"]) for row in list_runs(args.repo, args.ref)}
        dispatched_at = datetime.now(timezone.utc)
        fields = [
            f"campaign={args.campaign}",
            f"workloads={args.workloads}",
            f"repetitions={args.repetitions}",
            f"seed={args.seed}",
            f"world_seed={args.world_seed}",
        ]
        gh(["workflow", "run", WORKFLOW, "--repo", args.repo, "--ref", args.ref,
            *sum((["--field", field] for field in fields), [])])
        deadline = time.monotonic() + args.dispatch_timeout_seconds
        selected = None
        while time.monotonic() < deadline:
            selected = find_new_run(before_ids, list_runs(args.repo, args.ref), dispatched_at)
            if selected:
                break
            time.sleep(args.poll_seconds)
        if not selected:
            raise RuntimeError("Workflow dispatch was accepted, but its run ID was not found.")
        run_id = int(selected["databaseId"])
        run_url = f"https://github.com/{args.repo}/actions/runs/{run_id}"
        print(f"Workflow run: {run_url}")
        print("The parent/legal-guardian EULA approval gate remains in force.")
        if args.dispatch_only:
            return 0

        watched = gh(["run", "watch", str(run_id), "--repo", args.repo, "--exit-status"], check=False)
        if watched.stdout.strip():
            print(watched.stdout.strip())
        destination = args.output_dir / str(run_id)
        destination.mkdir(parents=True, exist_ok=True)
        downloaded = gh(["run", "download", str(run_id), "--repo", args.repo, "--dir", str(destination)], check=False)
        if downloaded.returncode == 0:
            if downloaded.stdout.strip():
                print(downloaded.stdout.strip())
            print(f"Artifacts saved under: {destination.resolve()}")
            reports = list(destination.rglob("analysis.md")) + list(destination.rglob("work-equivalence.md"))
            for report in sorted(set(reports)):
                print(f"Report: {report.resolve()}")
        else:
            print(downloaded.stderr.strip() or "No artifacts were available to download.", file=sys.stderr)

        if watched.returncode != 0:
            print(f"Workflow did not succeed. Inspect its logs and any downloaded artifacts: {run_url}", file=sys.stderr)
            return watched.returncode
        return 0
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
